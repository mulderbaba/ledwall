"""Settings: one YAML file, with ${NAME} placeholders filled from the environment.

Secrets (API keys, the guest Wi-Fi password) live in secrets.env on the NAS and
reach the program as environment variables. They are never written to the repo.
"""

from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, field_validator

_PLACEHOLDER = re.compile(r"\$\{([A-Za-z_][A-Za-z0-9_]*)\}")
_DURATION = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*(ms|s|m|h)?\s*$")
_UNITS = {"ms": 0.001, "s": 1, "m": 60, "h": 3600, None: 1}


def expand_env(value: Any, env: dict[str, str] | None = None) -> Any:
    """Replace ${NAME} in every string with the environment value (empty if unset)."""
    env = os.environ if env is None else env
    if isinstance(value, str):
        return _PLACEHOLDER.sub(lambda m: env.get(m.group(1), ""), value)
    if isinstance(value, dict):
        return {k: expand_env(v, env) for k, v in value.items()}
    if isinstance(value, list):
        return [expand_env(v, env) for v in value]
    return value


def parse_duration(value: Any) -> float:
    """'3m' -> 180.0, '60s' -> 60.0, '1h' -> 3600.0, 90 -> 90.0 (seconds)."""
    if isinstance(value, (int, float)):
        return float(value)
    match = _DURATION.match(str(value))
    if not match:
        raise ValueError(f"not a duration: {value!r} (use e.g. 60s, 3m, 1h)")
    number, unit = match.groups()
    return float(number) * _UNITS[unit]


class _Model(BaseModel):
    # Later settings (schedule, Spotify, alerts) are accepted and ignored for now.
    model_config = ConfigDict(extra="ignore")


class ImmichSettings(_Model):
    url: str
    api_key: str
    album: str
    order: Literal["shuffle", "in_order"] = "shuffle"
    interval: float = 180.0

    _interval = field_validator("interval", mode="before")(parse_duration)

    @field_validator("url")
    @classmethod
    def _strip_slash(cls, v: str) -> str:
        return v.rstrip("/")


class WebSettings(_Model):
    host: str = "0.0.0.0"
    port: int = 8080


_TIME = re.compile(r"^([01]?\d|2[0-3]):([0-5]\d)$")
Mode = Literal["photos", "animations", "sleep"]


class Slot(_Model):
    """One part of the day, e.g. 09:00 to 15:00 photos. 22:00 to 09:00 runs past midnight."""

    start: str = Field(alias="from")
    end: str = Field(alias="to")
    mode: Mode

    @field_validator("start", "end")
    @classmethod
    def _hhmm(cls, v: str) -> str:
        if not _TIME.match(str(v)):
            raise ValueError(f"use HH:MM for times, not {v!r}")
        return v

    def minutes(self) -> tuple[int, int]:
        return _minutes(self.start), _minutes(self.end)


def _minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


class ScheduleSettings(_Model):
    weekdays: list[Slot] = []
    weekends: list[Slot] | Literal["same_as_weekdays"] = "same_as_weekdays"
    default: Mode = "photos"


class PanelSettings(_Model):
    host: str
    width: int = Field(64, ge=8, le=512)
    height: int = Field(64, ge=8, le=512)
    brightness: int = Field(120, ge=1, le=255)
    ddp_port: int = 4048
    animation_playlist: int | None = None   # WLED playlist or preset number
    music_preset: int | None = None         # audio-reactive WLED preset
    react_to_spotify: bool = True
    schedule: ScheduleSettings = ScheduleSettings()


class QrSettings(_Model):
    seconds: float = 60.0
    ssid: str = ""
    password: str = ""
    security: str = "WPA"

    _seconds = field_validator("seconds", mode="before")(parse_duration)


class SpotifySettings(_Model):
    enabled: bool = False
    client_id: str = ""
    client_secret: str = ""
    token_file: str = "/config/spotify-token.json"
    check_every: float = 3.0
    stop_after: float = 60.0
    wake_from_sleep: bool = False

    _durations = field_validator("check_every", "stop_after", mode="before")(parse_duration)


class AlertSettings(_Model):
    seconds: float = 60.0
    wake_from_sleep: bool = False

    _seconds = field_validator("seconds", mode="before")(parse_duration)


class Settings(_Model):
    timezone: str = "UTC"
    immich: ImmichSettings
    web: WebSettings = WebSettings()
    panels: dict[str, PanelSettings]
    qr: QrSettings = QrSettings()
    spotify: SpotifySettings = SpotifySettings()
    alerts: AlertSettings = AlertSettings()
    cache_dir: str = "/cache"

    @field_validator("panels")
    @classmethod
    def _at_least_one(cls, v: dict) -> dict:
        if not v:
            raise ValueError("add at least one panel under 'panels'")
        return v


def load_settings(path: str | Path, env: dict[str, str] | None = None) -> Settings:
    raw = yaml.safe_load(Path(path).read_text(encoding="utf-8")) or {}
    return Settings.model_validate(expand_env(raw, env))
