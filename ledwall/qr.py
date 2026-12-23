"""Draws the guest Wi-Fi QR code at panel size.

The network name and password come from the settings on the NAS, never from the repo.
"""

from __future__ import annotations

from segno import helpers as segno_helpers
from PIL import Image, ImageDraw

LIGHT = (255, 255, 255)
DARK = (0, 0, 0)


def wifi_qr_frame(ssid: str, password: str, security: str, width: int, height: int) -> Image.Image:
    if not ssid:
        raise ValueError("set qr.ssid (GUEST_WIFI_SSID) to show the guest Wi-Fi code")
    qr = segno_helpers.make_wifi(ssid=ssid, password=password or None,
                                 security=security if password else None)
    rows = [list(row) for row in qr.matrix_iter(scale=1, border=2)]
    size = len(rows)
    side = min(width, height)
    if size > side:
        raise ValueError(f"QR code needs {size} pixels but the panel has {side}")
    scale = side // size
    drawn = size * scale
    left, top = (width - drawn) // 2, (height - drawn) // 2

    frame = Image.new("RGB", (width, height), DARK)
    draw = ImageDraw.Draw(frame)
    draw.rectangle([left, top, left + drawn - 1, top + drawn - 1], fill=LIGHT)
    for y, row in enumerate(rows):
        for x, dark in enumerate(row):
            if dark:
                x0, y0 = left + x * scale, top + y * scale
                draw.rectangle([x0, y0, x0 + scale - 1, y0 + scale - 1], fill=DARK)
    return frame
