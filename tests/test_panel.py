import asyncio

from PIL import Image

from ledwall.config import PanelSettings, QrSettings
from ledwall.panel import Panel


class Clock:
    def __init__(self):
        self.now = 1000.0

    def __call__(self):
        return self.now


class FakePhotos:
    def __init__(self):
        self.count = 0
        self.fail = False

    async def next_image(self):
        if self.fail:
            raise OSError("immich down")
        self.count += 1
        shade = (self.count * 40) % 256
        return Image.new("RGB", (300, 200), (shade, shade, shade))


class FakeSender:
    def __init__(self):
        self.frames = []

    def send(self, host, rgb, port=4048):
        self.frames.append(rgb)


class FakeWled:
    def __init__(self):
        self.calls = []

    async def power(self, on, brightness=None):
        self.calls.append((on, brightness))


def make_panel():
    clock, photos, sender, wled = Clock(), FakePhotos(), FakeSender(), FakeWled()
    panel = Panel("living-room", PanelSettings(host="10.0.0.5"),
                  QrSettings(ssid="guest-net", password="example-only", seconds=60),
                  photos, sender, wled, interval=180, clock=clock)
    return panel, clock, photos, sender, wled


def tick(panel):
    asyncio.run(panel.tick())


def test_first_tick_turns_panel_on_and_sends_a_photo():
    panel, clock, photos, sender, wled = make_panel()
    tick(panel)
    assert wled.calls == [(True, 120)]
    assert photos.count == 1
    assert len(sender.frames) == 1 and len(sender.frames[0]) == 64 * 64 * 3


def test_same_photo_is_resent_every_second_and_changes_after_interval():
    panel, clock, photos, sender, _ = make_panel()
    tick(panel)
    clock.now += 0.5
    tick(panel)
    assert len(sender.frames) == 1          # nothing new, too soon to resend
    clock.now += 0.6
    tick(panel)
    assert len(sender.frames) == 2 and photos.count == 1
    clock.now += 180
    tick(panel)
    assert photos.count == 2


def test_qr_shows_for_its_time_then_photos_come_back():
    panel, clock, photos, sender, _ = make_panel()
    tick(panel)
    photo = sender.frames[-1]
    panel.show_qr()
    tick(panel)
    assert panel.mode() == "qr" and sender.frames[-1] != photo
    clock.now += 61
    tick(panel)
    assert panel.mode() == "photos" and sender.frames[-1] == photo


def test_pause_keeps_the_photo_and_next_skips_ahead():
    panel, clock, photos, sender, _ = make_panel()
    tick(panel)
    panel.pause()
    clock.now += 500
    tick(panel)
    assert photos.count == 1
    panel.resume()
    panel.next_photo()
    tick(panel)
    assert photos.count == 2


def test_immich_failure_is_reported_and_retried():
    panel, clock, photos, sender, _ = make_panel()
    photos.fail = True
    tick(panel)
    assert sender.frames == [] and "immich down" in panel.status()["last_error"]
    calls = []
    original = photos.next_image

    async def counting():
        calls.append(1)
        return await original()

    photos.next_image = counting
    clock.now += 10
    tick(panel)
    assert calls == []          # waits 30 seconds before asking Immich again
    photos.next_image = original
    photos.fail = False
    clock.now += 31
    tick(panel)
    assert len(sender.frames) == 1 and panel.status()["last_error"] is None
