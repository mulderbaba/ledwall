"""One panel: decides what it shows and keeps WLED fed with frames.

First version: a photo slideshow, with the guest Wi-Fi QR shown on request for a
set time. The QR wins while it is up; then the slideshow picks up again.
"""

from __future__ import annotations

import logging
import time

from .config import PanelSettings, QrSettings
from .imaging import fit_to_panel, to_rgb_bytes
from .qr import wifi_qr_frame

log = logging.getLogger(__name__)

RESEND_EVERY = 1.0   # WLED drops a live stream after a few quiet seconds
RETRY_AFTER = 30.0   # wait before trying Immich again after a failure


class Panel:
    def __init__(self, name: str, settings: PanelSettings, qr: QrSettings, photos,
                 sender, wled, interval: float, clock=time.monotonic):
        self.name = name
        self.settings = settings
        self._qr_settings = qr
        self._photos = photos
        self._sender = sender
        self._wled = wled
        self._interval = interval
        self._clock = clock

        self.paused = False
        self.qr_until: float | None = None
        self._photo: bytes | None = None
        self._qr: bytes | None = None
        self._next_photo_at = 0.0
        self._last_frame: bytes | None = None
        self._last_sent = float("-inf")
        self._powered = False
        self.last_error: str | None = None

    # Requests from the web page, the API or Hubitat
    def show_qr(self, seconds: float | None = None) -> None:
        self.qr_until = self._clock() + (seconds or self._qr_settings.seconds)

    def hide_qr(self) -> None:
        self.qr_until = None

    def next_photo(self) -> None:
        self._next_photo_at = 0.0

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    def mode(self, now: float | None = None) -> str:
        now = self._clock() if now is None else now
        if self.qr_until is not None and now < self.qr_until:
            return "qr"
        return "photos"

    def status(self) -> dict:
        now = self._clock()
        mode = self.mode(now)
        return {
            "name": self.name,
            "mode": mode,
            "paused": self.paused,
            "qr_seconds_left": round(self.qr_until - now) if mode == "qr" else 0,
            "size": f"{self.settings.width}x{self.settings.height}",
            "last_error": self.last_error,
        }

    async def tick(self) -> None:
        now = self._clock()
        if not self._powered:
            await self._power_on()
        if self.qr_until is not None and now >= self.qr_until:
            self.qr_until = None

        if self.mode(now) == "qr":
            frame = self._qr_frame()
        else:
            if self._photo is None or (not self.paused and now >= self._next_photo_at):
                await self._load_photo(now)
            frame = self._photo

        if frame is None:
            return
        if frame != self._last_frame or now - self._last_sent >= RESEND_EVERY:
            self._sender.send(self.settings.host, frame, self.settings.ddp_port)
            self._last_frame = frame
            self._last_sent = now

    async def _power_on(self) -> None:
        try:
            await self._wled.power(True, self.settings.brightness)
            self._powered = True
        except Exception as exc:  # WLED may still be booting; DDP works without this
            log.warning("panel %s: could not turn WLED on: %s", self.name, exc)
            self._powered = True

    async def _load_photo(self, now: float) -> None:
        try:
            image = await self._photos.next_image()
            frame = fit_to_panel(image, self.settings.width, self.settings.height)
            self._photo = to_rgb_bytes(frame)
            self._next_photo_at = now + self._interval
            self.last_error = None
        except Exception as exc:
            log.warning("panel %s: could not load a photo: %s", self.name, exc)
            self.last_error = str(exc)
            self._next_photo_at = now + RETRY_AFTER

    def _qr_frame(self) -> bytes | None:
        if self._qr is None:
            q = self._qr_settings
            try:
                image = wifi_qr_frame(q.ssid, q.password, q.security,
                                      self.settings.width, self.settings.height)
            except ValueError as exc:
                log.warning("panel %s: %s", self.name, exc)
                self.last_error = str(exc)
                self.qr_until = None
                return self._photo
            self._qr = to_rgb_bytes(image)
        return self._qr
