"""Simple alert icons drawn at panel size, for Hubitat alerts."""

from __future__ import annotations

from PIL import Image, ImageDraw

ICONS = ("doorbell", "door", "washer", "package", "info")
_COLOURS = {
    "doorbell": (255, 170, 0),
    "door": (0, 170, 255),
    "washer": (80, 200, 255),
    "package": (200, 140, 60),
    "info": (255, 255, 255),
}


def alert_frame(icon: str, width: int, height: int) -> Image.Image:
    icon = icon if icon in ICONS else "info"
    colour = _COLOURS[icon]
    frame = Image.new("RGB", (width, height), (0, 0, 0))
    d = ImageDraw.Draw(frame)
    s = min(width, height)
    ox, oy = (width - s) // 2, (height - s) // 2

    def box(x0, y0, x1, y1):
        return [ox + x0 * s, oy + y0 * s, ox + x1 * s - 1, oy + y1 * s - 1]

    d.rectangle(box(0, 0, 1, 1), outline=colour, width=max(1, s // 32))
    if icon == "doorbell":
        d.pieslice(box(0.25, 0.2, 0.75, 0.8), 180, 360, fill=colour)
        d.rectangle(box(0.25, 0.5, 0.75, 0.68), fill=colour)
        d.rectangle(box(0.18, 0.68, 0.82, 0.74), fill=colour)
        d.ellipse(box(0.44, 0.76, 0.56, 0.86), fill=colour)
    elif icon == "door":
        d.rectangle(box(0.3, 0.15, 0.7, 0.88), outline=colour, width=max(1, s // 20))
        d.ellipse(box(0.58, 0.5, 0.64, 0.56), fill=colour)
    elif icon == "washer":
        d.rectangle(box(0.22, 0.15, 0.78, 0.88), outline=colour, width=max(1, s // 24))
        d.ellipse(box(0.32, 0.36, 0.68, 0.76), outline=colour, width=max(1, s // 24))
        d.rectangle(box(0.28, 0.2, 0.4, 0.26), fill=colour)
    elif icon == "package":
        d.rectangle(box(0.2, 0.3, 0.8, 0.82), fill=colour)
        d.rectangle(box(0.46, 0.3, 0.54, 0.82), fill=(90, 60, 20))
        d.polygon([tuple(box(0.2, 0.3, 0.2, 0.3)[:2]), tuple(box(0.32, 0.16, 0.32, 0.16)[:2]),
                   tuple(box(0.68, 0.16, 0.68, 0.16)[:2]), tuple(box(0.8, 0.3, 0.8, 0.3)[:2])],
                  fill=colour)
    else:
        d.rectangle(box(0.44, 0.2, 0.56, 0.62), fill=colour)
        d.rectangle(box(0.44, 0.7, 0.56, 0.82), fill=colour)
    return frame
