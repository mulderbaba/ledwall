import asyncio
from datetime import datetime

from PIL import Image

from ledwall.config import AlertSettings, PanelSettings, QrSettings, SpotifySettings
from ledwall.panel import Panel

PLAN = {"weekdays": [
    {"from": "09:00", "to": "15:00", "mode": "photos"},
    {"from": "15:00", "to": "17:00", "mode": "animations"},
    {"from": "17:00", "to": "22:00", "mode": "photos"},
    {"from": "22:00", "to": "09:00", "mode": "sleep"},
]}


class World:
    def __init__(self):
        self.mono = 1000.0
        self.local = datetime(2026, 12, 21, 10, 0)
        self.sent = []
        self.wled = []

    def clock(self):
        return self.mono


class Photos:
    async def next_image(self):
        return Image.new("RGB", (100, 100), (30, 60, 90))


class Sender:
    def __init__(self, world):
        self.world = world

    def send(self, host, rgb, port=4048):
        self.world.sent.append(rgb)


class Wled:
    def __init__(self, world):
        self.world = world

    async def power(self, on, brightness=None):
        self.world.wled.append(("power", on))

    async def play(self, preset, brightness=None):
        self.world.wled.append(("play", preset))

    async def sleep(self):
        self.world.wled.append(("sleep",))


def make(alerts=None, spotify=None):
    w = World()
    settings = PanelSettings(host="10.0.0.5", animation_playlist=1, music_preset=10, schedule=PLAN)
    panel = Panel("living-room", settings, QrSettings(ssid="guest-net", password="example-only"),
                  Photos(), Sender(w), Wled(w), interval=180,
                  alerts=alerts or AlertSettings(), spotify=spotify or SpotifySettings(),
                  clock=w.clock, local_now=lambda: w.local)
    return panel, w


def tick(panel):
    asyncio.run(panel.tick())


def test_schedule_switches_between_photos_animations_and_sleep():
    panel, w = make()
    tick(panel)
    assert panel.current == "photos" and w.sent
    w.local = datetime(2026, 12, 21, 15, 30)
    tick(panel)
    assert panel.current == "animations" and w.wled[-1] == ("play", 1)
    w.local = datetime(2026, 12, 21, 23, 0)
    tick(panel)
    assert panel.current == "sleep" and w.wled[-1] == ("sleep",)


def test_music_beats_schedule_but_not_qr():
    panel, w = make()
    panel.set_music(True)
    tick(panel)
    assert panel.current == "music" and w.wled[-1] == ("play", 10)
    panel.show_qr()
    tick(panel)
    assert panel.current == "qr" and w.wled[-1] == ("power", True)
    w.mono += 61
    tick(panel)
    assert panel.current == "music"
    panel.set_music(False)
    tick(panel)
    assert panel.current == "photos"


def test_sleep_hours_keep_music_and_alerts_dark_unless_allowed():
    panel, w = make()
    w.local = datetime(2026, 12, 21, 23, 0)
    panel.set_music(True)
    panel.show_alert("doorbell")
    assert panel.mode() == "sleep"
    loud, _ = make(alerts=AlertSettings(wake_from_sleep=True),
                   spotify=SpotifySettings(wake_from_sleep=True))
    loud.set_music(True)
    assert loud.mode(1000.0) == "music"


def test_qr_wakes_sleeping_panel_then_it_sleeps_again():
    panel, w = make()
    w.local = datetime(2026, 12, 21, 23, 0)
    tick(panel)
    panel.show_qr(30)
    tick(panel)
    assert panel.current == "qr" and w.wled[-1] == ("power", True)
    w.mono += 31
    tick(panel)
    assert panel.current == "sleep" and w.wled[-1] == ("sleep",)


def test_alert_beats_everything_while_awake():
    panel, w = make()
    panel.show_qr()
    panel.show_alert("doorbell", 10)
    tick(panel)
    assert panel.current == "alert"
    w.mono += 11
    tick(panel)
    assert panel.current == "qr"


def test_manual_mode_lasts_until_the_next_slot():
    panel, w = make()
    panel.set_manual("animations")
    tick(panel)
    assert panel.current == "animations"
    w.local = datetime(2026, 12, 21, 14, 0)
    tick(panel)
    assert panel.current == "animations"
    w.local = datetime(2026, 12, 21, 15, 0)
    tick(panel)
    assert panel.manual is None and panel.current == "animations"   # the schedule's own slot
    w.local = datetime(2026, 12, 21, 17, 0)
    tick(panel)
    assert panel.current == "photos"


def test_manual_off_and_back_to_schedule():
    panel, w = make()
    panel.set_manual("off")
    tick(panel)
    assert panel.current == "sleep"
    panel.set_manual("auto")
    tick(panel)
    assert panel.current == "photos"


def test_animations_without_playlist_fall_back_to_photos():
    w = World()
    w.local = datetime(2026, 12, 21, 16, 0)
    panel = Panel("office", PanelSettings(host="10.0.0.6", schedule=PLAN), QrSettings(),
                  Photos(), Sender(w), Wled(w), interval=180, clock=w.clock, local_now=lambda: w.local)
    assert panel.mode() == "photos"
