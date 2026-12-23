"""One panel: decides what it shows and keeps WLED fed.

Requests stack up and the highest one still active wins:

    alert  >  guest QR  >  Spotify music  >  manual mode  >  daily schedule

Photos, the QR code and alerts are drawn here and streamed over DDP. Animations,
music and sleep are WLED's own presets, switched through its JSON API.
"""

from __future__ import annotations

import logging
import time
from datetime import datetime

from .config import AlertSettings, PanelSettings, QrSettings, SpotifySettings
from .icons import alert_frame
from .imaging import fit_to_panel, to_rgb_bytes
from .qr import wifi_qr_frame
from .schedule import scheduled_mode

log = logging.getLogger(__name__)

RESEND_EVERY = 1.0   # WLED drops a live stream after a few quiet seconds
RETRY_AFTER = 30.0   # wait before trying Immich again after a failure
WLED_RETRY = 10.0    # wait before asking WLED again after a failure

PIXEL_MODES = {"photos", "qr", "alert"}
MANUAL_MODES = {"photos", "animations", "off"}


class Panel:
    def __init__(self, name: str, settings: PanelSettings, qr: QrSettings, photos,
                 sender, wled, interval: float, alerts: AlertSettings | None = None,
                 spotify: SpotifySettings | None = None, clock=time.monotonic,
                 local_now=datetime.now):
        self.name = name
        self.settings = settings
        self._qr_settings = qr
        self._alerts = alerts or AlertSettings()
        self._spotify = spotify or SpotifySettings()
        self._photos = photos
        self._sender = sender
        self._wled = wled
        self._interval = interval
        self._clock = clock
        self._local_now = local_now

        self.paused = False
        self.qr_until: float | None = None
        self.alert_until: float | None = None
        self.alert_icon = "info"
        self.music = False
        self.manual: str | None = None
        self._manual_key: str | None = None

        self.current: str | None = None
        self._photo: bytes | None = None
        self._qr: bytes | None = None
        self._alert_frames: dict[str, bytes] = {}
        self._next_photo_at = 0.0
        self._skip = False
        self._last_frame: bytes | None = None
        self._last_sent = float("-inf")
        self._wled_retry_at = 0.0
        self.last_error: str | None = None

    # Requests from the web page, the API, Hubitat and the Spotify watcher
    def show_qr(self, seconds: float | None = None) -> None:
        self.qr_until = self._clock() + (seconds or self._qr_settings.seconds)

    def hide_qr(self) -> None:
        self.qr_until = None

    def show_alert(self, icon: str = "info", seconds: float | None = None) -> None:
        self.alert_icon = icon
        self.alert_until = self._clock() + (seconds or self._alerts.seconds)

    def set_music(self, playing: bool) -> None:
        self.music = playing

    def set_manual(self, mode: str | None) -> None:
        """photos, animations or off until the next schedule slot; None or 'auto' clears it."""
        if mode in (None, "auto"):
            self.manual = None
            self._manual_key = None
            return
        if mode not in MANUAL_MODES:
            raise ValueError(f"unknown mode {mode!r}")
        self.manual = mode
        self._manual_key = scheduled_mode(self.settings.schedule, self._local_now())[1]

    def next_photo(self) -> None:
        self._next_photo_at = 0.0
        self._skip = True

    def pause(self) -> None:
        self.paused = True

    def resume(self) -> None:
        self.paused = False

    # Deciding
    def scheduled(self) -> tuple[str, str]:
        return scheduled_mode(self.settings.schedule, self._local_now())

    def mode(self, now: float | None = None) -> str:
        now = self._clock() if now is None else now
        base, key = self.scheduled()
        if self.manual and self._manual_key != key:
            self.manual, self._manual_key = None, None
        below = {"off": "sleep"}.get(self.manual, self.manual) if self.manual else base
        asleep = below == "sleep"

        if self.alert_until is not None and now < self.alert_until:
            if not asleep or self._alerts.wake_from_sleep:
                return "alert"
        if self.qr_until is not None and now < self.qr_until:
            return "qr"   # guests can always ask for the Wi-Fi code
        if self.music and self.settings.music_preset is not None:
            if not asleep or self._spotify.wake_from_sleep:
                return "music"
        if below == "animations" and self.settings.animation_playlist is None:
            return "photos"
        return below

    def status(self) -> dict:
        now = self._clock()
        mode = self.mode(now)
        return {
            "name": self.name,
            "mode": mode,
            "scheduled": self.scheduled()[0],
            "manual": self.manual,
            "music": self.music,
            "paused": self.paused,
            "qr_seconds_left": max(0, round(self.qr_until - now)) if mode == "qr" else 0,
            "alert": self.alert_icon if mode == "alert" else None,
            "size": f"{self.settings.width}x{self.settings.height}",
            "last_error": self.last_error,
        }

    # Doing
    async def tick(self) -> None:
        now = self._clock()
        if self.qr_until is not None and now >= self.qr_until:
            self.qr_until = None
        if self.alert_until is not None and now >= self.alert_until:
            self.alert_until = None

        mode = self.mode(now)
        if mode != self.current and now >= self._wled_retry_at:
            if await self._enter(mode):
                self.current = mode
                self._last_frame = None
        if self.current != mode or mode not in PIXEL_MODES:
            return

        if mode == "qr":
            frame = self._qr_frame()
        elif mode == "alert":
            frame = self._alert_frame()
        else:
            due = now >= self._next_photo_at
            if due and (self._photo is None or not self.paused or self._skip):
                self._skip = False
                await self._load_photo(now)
            frame = self._photo

        if frame is None:
            return
        if frame != self._last_frame or now - self._last_sent >= RESEND_EVERY:
            self._sender.send(self.settings.host, frame, self.settings.ddp_port)
            self._last_frame = frame
            self._last_sent = now

    async def _enter(self, mode: str) -> bool:
        s = self.settings
        try:
            if mode in PIXEL_MODES:
                if self.current is None or self.current not in PIXEL_MODES:
                    await self._wled.power(True, s.brightness)
            elif mode == "animations":
                await self._wled.play(s.animation_playlist, s.brightness)
            elif mode == "music":
                await self._wled.play(s.music_preset, s.brightness)
            elif mode == "sleep":
                await self._wled.sleep()
            log.info("panel %s: %s -> %s", self.name, self.current, mode)
            return True
        except Exception as exc:
            log.warning("panel %s: WLED did not switch to %s: %s", self.name, mode, exc)
            self.last_error = f"WLED: {exc}"
            self._wled_retry_at = self._clock() + WLED_RETRY
            if mode in PIXEL_MODES:
                return True   # DDP still works if WLED is on; keep streaming
            return False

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

    def _alert_frame(self) -> bytes:
        icon = self.alert_icon
        if icon not in self._alert_frames:
            image = alert_frame(icon, self.settings.width, self.settings.height)
            self._alert_frames[icon] = to_rgb_bytes(image)
        return self._alert_frames[icon]
