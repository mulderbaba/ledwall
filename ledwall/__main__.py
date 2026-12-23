"""Entry point: python -m ledwall

Reads the settings file named by LEDWALL_CONFIG (default /config/config.yaml),
then runs the web page and one loop that keeps every panel fed.
"""

from __future__ import annotations

import asyncio
import logging
import os
from datetime import datetime
from zoneinfo import ZoneInfo

import httpx
import uvicorn

from . import __version__
from .config import Settings, load_settings
from .ddp import DdpSender
from .immich import ImmichClient, PhotoSource
from .panel import Panel
from .spotify import MusicState, SpotifyClient, watch
from .web import create_app
from .wled import WledClient

log = logging.getLogger("ledwall")
TICK = 0.25


async def run(settings: Settings) -> None:
    async with httpx.AsyncClient(timeout=20) as http:
        immich = ImmichClient(settings.immich.url, settings.immich.api_key, http)
        photos = PhotoSource(immich, settings.immich.album, settings.immich.order,
                             cache_dir=settings.cache_dir)
        sender = DdpSender()
        zone = ZoneInfo(settings.timezone)
        panels = {
            name: Panel(name, p, settings.qr, photos, sender, WledClient(p.host, http),
                        interval=settings.immich.interval, alerts=settings.alerts,
                        spotify=settings.spotify, local_now=lambda: datetime.now(zone))
            for name, p in settings.panels.items()
        }

        async def feed() -> None:
            while True:
                results = await asyncio.gather(*(p.tick() for p in panels.values()),
                                               return_exceptions=True)
                for panel, result in zip(panels.values(), results):
                    if isinstance(result, Exception):
                        log.exception("panel %s failed", panel.name, exc_info=result)
                await asyncio.sleep(TICK)

        tasks = [feed()]
        sp = settings.spotify
        if sp.enabled:
            client = SpotifyClient(sp.client_id, sp.client_secret, sp.token_file, http)
            tasks.append(watch(client, MusicState(sp.stop_after), panels.values(), sp.check_every))

        server = uvicorn.Server(uvicorn.Config(create_app(panels), host=settings.web.host,
                                               port=settings.web.port, log_level="info"))
        await asyncio.gather(server.serve(), *tasks)


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    path = os.environ.get("LEDWALL_CONFIG", "/config/config.yaml")
    log.info("ledwall %s reading %s", __version__, path)
    asyncio.run(run(load_settings(path)))


if __name__ == "__main__":
    main()
