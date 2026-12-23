import asyncio
import io

import httpx
from PIL import Image

from ledwall.immich import ImmichClient, PhotoSource


def jpeg():
    buf = io.BytesIO()
    Image.new("RGB", (40, 30), (10, 20, 30)).save(buf, "JPEG")
    return buf.getvalue()


def make_transport(album_has_assets=True):
    seen = []

    def handler(request: httpx.Request):
        seen.append((request.method, request.url.path))
        assert request.headers["x-api-key"] == "test-key"
        path = request.url.path
        if path == "/api/albums":
            return httpx.Response(200, json=[{"id": "a1", "albumName": "LED wall"},
                                             {"id": "a2", "albumName": "Other"}])
        if path == "/api/albums/a1":
            assets = [{"id": "p1", "type": "IMAGE"}, {"id": "v1", "type": "VIDEO"},
                      {"id": "p2", "type": "IMAGE"}]
            return httpx.Response(200, json={"assetCount": 3,
                                             "assets": assets if album_has_assets else []})
        if path == "/api/search/metadata":
            return httpx.Response(200, json={"assets": {"items": [{"id": "p9"}], "nextPage": None}})
        if path.endswith("/thumbnail"):
            assert request.url.params["size"] == "preview"
            return httpx.Response(200, content=jpeg())
        return httpx.Response(404)

    return httpx.MockTransport(handler), seen


def run(coro):
    return asyncio.run(coro)


def test_album_photos_in_order_skip_videos_and_cache(tmp_path):
    transport, seen = make_transport()

    async def go():
        async with httpx.AsyncClient(transport=transport) as http:
            client = ImmichClient("http://immich.local:2283/", "test-key", http)
            source = PhotoSource(client, "LED wall", "in_order", cache_dir=tmp_path)
            first = await source.next_image()
            second = await source.next_image()
            return first, second

    first, second = run(go())
    assert first.size == (40, 30) and second.size == (40, 30)
    thumbs = [p for _, p in seen if p.endswith("/thumbnail")]
    assert thumbs == ["/api/assets/p1/thumbnail", "/api/assets/p2/thumbnail"]
    assert (tmp_path / "p1.jpg").exists()


def test_falls_back_to_search_when_album_lists_no_assets(tmp_path):
    transport, seen = make_transport(album_has_assets=False)

    async def go():
        async with httpx.AsyncClient(transport=transport) as http:
            client = ImmichClient("http://immich.local:2283", "test-key", http)
            return await client.album_image_ids(await client.find_album_id("LED wall"))

    assert run(go()) == ["p9"]
    assert ("POST", "/api/search/metadata") in seen


def test_missing_album_is_a_clear_error():
    transport, _ = make_transport()

    async def go():
        async with httpx.AsyncClient(transport=transport) as http:
            await ImmichClient("http://immich.local", "test-key", http).find_album_id("Nope")

    try:
        run(go())
    except LookupError as exc:
        assert "Nope" in str(exc)
    else:
        raise AssertionError("expected LookupError")
