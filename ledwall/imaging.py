"""Turns a photo into a panel-sized frame."""

from __future__ import annotations

from PIL import Image, ImageEnhance, ImageOps


def fit_to_panel(image: Image.Image, width: int, height: int) -> Image.Image:
    """Crop around the middle to the panel's shape, shrink, and lift colour a little."""
    image = ImageOps.exif_transpose(image).convert("RGB")
    frame = ImageOps.fit(image, (width, height), Image.Resampling.LANCZOS, centering=(0.5, 0.5))
    frame = ImageEnhance.Color(frame).enhance(1.2)
    return ImageEnhance.Contrast(frame).enhance(1.1)


def to_rgb_bytes(frame: Image.Image) -> bytes:
    """Pixels row by row, left to right, 3 bytes each."""
    return frame.convert("RGB").tobytes()
