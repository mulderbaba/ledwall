"""Reads photos from one Immich album with a read-only API key."""

from __future__ import annotations

import io
import logging
import random
import time
from pathlib import Path

import httpx
from PIL import Image

log = logging.getLogger(__name__)


class ImmichClient:
    def __init__(self, url: str, api_key: str, http: httpx.AsyncClient):
        self._url = url.rstrip("/")
        self._headers = {"x-api-key": api_key, "Accept": "application/json"}
        self._http = http

    async def _get(self, path: str, **kwargs) -> httpx.Response:
        resp = await self._http.get(f"{self._url}{path}", headers=self._headers, **kwargs)
        resp.raise_for_status()
        return resp

    async def find_album_id(self, name: str) -> str:
        albums = (await self._get("/api/albums")).json()
        for album in albums:
            if album.get("albumName") == name:
                return album["id"]
        raise LookupError(f"no Immich album named {name!r}")

    async def album_image_ids(self, album_id: str) -> list[str]:
        album = (await self._get(f"/api/albums/{album_id}")).json()
        ids = [a["id"] for a in album.get("assets") or [] if a.get("type", "IMAGE") == "IMAGE"]
        if ids or not album.get("assetCount"):
            return ids
        # Newer Immich versions may leave the album's assets out; search instead.
        return await self._search_album(album_id)

    async def _search_album(self, album_id: str) -> list[str]:
        ids: list[str] = []
        page: int | None = 1
        while page:
            resp = await self._http.post(
                f"{self._url}/api/search/metadata",
                headers=self._headers,
                json={"albumIds": [album_id], "type": "IMAGE", "page": page, "size": 250},
            )
            resp.raise_for_status()
            assets = resp.json().get("assets", {})
            ids += [a["id"] for a in assets.get("items", [])]
            next_page = assets.get("nextPage")
            page = int(next_page) if next_page else None
        return ids

    async def preview(self, asset_id: str) -> bytes:
        resp = await self._get(f"/api/assets/{asset_id}/thumbnail", params={"size": "preview"})
        return resp.content


class PhotoSource:
    """Hands out album photos one at a time, shuffled or in order.

    Previews are cached on disk, so the slideshow keeps going if Immich is down.
    """

    REFRESH_EVERY = 15 * 60

    def __init__(self, client: ImmichClient, album: str, order: str = "shuffle",
                 cache_dir: str | Path | None = None, clock=time.monotonic, rng=None):
        self._client = client
        self._album = album
        self._order = order
        self._cache = Path(cache_dir) if cache_dir else None
        self._clock = clock
        self._rng = rng or random.Random()
        self._queue: list[str] = []
        self._refreshed_at: float | None = None

    async def _refresh(self) -> None:
        album_id = await self._client.find_album_id(self._album)
        ids = await self._client.album_image_ids(album_id)
        if not ids:
            raise LookupError(f"Immich album {self._album!r} has no photos")
        if self._order == "shuffle":
            self._rng.shuffle(ids)
        self._queue = ids
        self._refreshed_at = self._clock()
        log.info("loaded %d photos from album %r", len(ids), self._album)

    async def next_image(self) -> Image.Image:
        stale = self._refreshed_at is None or self._clock() - self._refreshed_at > self.REFRESH_EVERY
        if not self._queue or stale:
            await self._refresh()
        asset_id = self._queue.pop(0)
        data = await self._load(asset_id)
        return Image.open(io.BytesIO(data))

    async def _load(self, asset_id: str) -> bytes:
        cached = self._cache / f"{asset_id}.jpg" if self._cache else None
        if cached and cached.exists():
            return cached.read_bytes()
        data = await self._client.preview(asset_id)
        if cached:
            cached.parent.mkdir(parents=True, exist_ok=True)
            cached.write_bytes(data)
        return data
