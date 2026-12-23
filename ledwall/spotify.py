"""Watches Spotify and tells the panels when music is playing.

Uses a refresh token saved once by `python -m ledwall.spotify_login`. The token
file and the app's client secret stay on the NAS; neither goes into the repo.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from pathlib import Path

import httpx

log = logging.getLogger(__name__)

TOKEN_URL = "https://accounts.spotify.com/api/token"
PLAYING_URL = "https://api.spotify.com/v1/me/player/currently-playing"


class SpotifyClient:
    def __init__(self, client_id: str, client_secret: str, token_file: str | Path,
                 http: httpx.AsyncClient, clock=time.time):
        self._id = client_id
        self._secret = client_secret
        self._file = Path(token_file)
        self._http = http
        self._clock = clock
        self._access: str | None = None
        self._expires_at = 0.0

    def _refresh_token(self) -> str:
        if not self._file.exists():
            raise FileNotFoundError(f"no Spotify token at {self._file}; run the sign-in helper once")
        return json.loads(self._file.read_text())["refresh_token"]

    async def _token(self) -> str:
        if self._access and self._clock() < self._expires_at - 30:
            return self._access
        resp = await self._http.post(TOKEN_URL, auth=(self._id, self._secret), data={
            "grant_type": "refresh_token", "refresh_token": self._refresh_token()})
        resp.raise_for_status()
        data = resp.json()
        self._access = data["access_token"]
        self._expires_at = self._clock() + float(data.get("expires_in", 3600))
        if data.get("refresh_token"):  # Spotify may hand out a new one
            self._file.write_text(json.dumps({"refresh_token": data["refresh_token"]}))
        return self._access

    async def is_playing(self) -> bool:
        token = await self._token()
        resp = await self._http.get(PLAYING_URL, headers={"Authorization": f"Bearer {token}"})
        if resp.status_code == 204:
            return False
        if resp.status_code == 401:  # token went stale early; try once more next round
            self._access = None
            return False
        resp.raise_for_status()
        return bool(resp.json().get("is_playing"))


class MusicState:
    """Turns raw 'playing right now' checks into a steady on/off.

    Music counts as on as soon as a song plays, and off only after it has been
    quiet for `stop_after` seconds, so a pause between songs doesn't flip the panel.
    """

    def __init__(self, stop_after: float, clock=time.monotonic):
        self._stop_after = stop_after
        self._clock = clock
        self._last_playing: float | None = None

    def update(self, playing: bool) -> bool:
        now = self._clock()
        if playing:
            self._last_playing = now
        return self.active

    @property
    def active(self) -> bool:
        return self._last_playing is not None and self._clock() - self._last_playing < self._stop_after


async def watch(client: SpotifyClient, state: MusicState, panels, every: float) -> None:
    """Check Spotify forever and pass the result to every panel that reacts to music."""
    while True:
        try:
            state.update(await client.is_playing())
        except Exception as exc:
            log.warning("Spotify check failed: %s", exc)
        for panel in panels:
            if panel.settings.react_to_spotify:
                panel.set_music(state.active)
        await asyncio.sleep(every)
