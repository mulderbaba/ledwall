"""Talks to WLED's JSON API: power and brightness for now."""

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
