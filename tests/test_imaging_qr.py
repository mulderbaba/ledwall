import pytest
from PIL import Image

from ledwall.imaging import fit_to_panel, to_rgb_bytes
from ledwall.qr import wifi_qr_frame


def test_wide_photo_becomes_panel_sized():
    photo = Image.new("RGB", (1600, 900), (200, 100, 50))
    frame = fit_to_panel(photo, 64, 64)
    assert frame.size == (64, 64)
    assert len(to_rgb_bytes(frame)) == 64 * 64 * 3


def test_wide_panel_shape():
    assert fit_to_panel(Image.new("RGB", (500, 500)), 128, 64).size == (128, 64)


def test_qr_fits_panel_and_has_both_colours():
    frame = wifi_qr_frame("guest-net", "example-only", "WPA", 64, 64)
    assert frame.size == (64, 64)
    colours = {c for _, c in frame.getcolors()}
    assert (0, 0, 0) in colours and (255, 255, 255) in colours


def test_qr_needs_a_network_name():
    with pytest.raises(ValueError):
        wifi_qr_frame("", "", "WPA", 64, 64)


def test_qr_too_big_for_tiny_panel():
    with pytest.raises(ValueError):
        wifi_qr_frame("guest-net", "example-only", "WPA", 16, 16)


def test_alert_icons_draw_at_panel_size():
    from ledwall.icons import ICONS, alert_frame
    for icon in ICONS + ("unknown",):
        frame = alert_frame(icon, 64, 64)
        assert frame.size == (64, 64)
        assert len(frame.getcolors()) > 1
