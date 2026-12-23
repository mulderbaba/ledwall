from pathlib import Path

import pytest

import ledwall
from ledwall.config import expand_env, load_settings, parse_duration

ROOT = Path(__file__).resolve().parent.parent


def test_version_and_priority():
    assert ledwall.__version__ == "0.2.0"
    assert ledwall.PRIORITY[0] == "alert"


@pytest.mark.parametrize("raw,seconds", [("3m", 180), ("60s", 60), ("1h", 3600), (90, 90), ("1.5m", 90)])
def test_parse_duration(raw, seconds):
    assert parse_duration(raw) == seconds


def test_parse_duration_rejects_nonsense():
    with pytest.raises(ValueError):
        parse_duration("soon")


def test_expand_env_fills_placeholders_and_blanks_missing():
    data = {"a": "key=${KEY}", "b": ["${MISSING}"], "c": 3}
    assert expand_env(data, {"KEY": "abc"}) == {"a": "key=abc", "b": [""], "c": 3}


def test_example_config_loads():
    env = {"IMMICH_API_KEY": "k", "GUEST_WIFI_SSID": "guest", "GUEST_WIFI_PASSWORD": "pw"}
    settings = load_settings(ROOT / "config.example.yaml", env)
    assert settings.immich.api_key == "k"
    assert settings.immich.interval == 180
    assert settings.qr.ssid == "guest"
    panel = settings.panels["living-room"]
    assert (panel.width, panel.height) == (64, 64)
