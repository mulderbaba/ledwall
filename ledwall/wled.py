"""Talks to WLED's JSON API: power, brightness, presets and playlists."""

from __future__ import annotations

import httpx


class WledClient:
    def __init__(self, host: str, http: httpx.AsyncClient):
        self._url = f"http://{host}/json/state"
        self._http = http

    async def set_state(self, **state) -> None:
        resp = await self._http.post(self._url, json=state)
        resp.raise_for_status()

    async def power(self, on: bool, brightness: int | None = None) -> None:
        state: dict = {"on": on}
        if brightness is not None:
            state["bri"] = brightness
        await self.set_state(**state)

    async def play(self, preset: int, brightness: int | None = None) -> None:
        """Leave live mode and run a WLED preset or playlist by number."""
        state: dict = {"on": True, "live": False, "ps": preset}
        if brightness is not None:
            state["bri"] = brightness
        await self.set_state(**state)

    async def sleep(self) -> None:
        await self.set_state(on=False, live=False)
