"""ledwall: drive WLED LED matrix panels from a NAS."""

__version__ = "0.2.0"

# Mode priority, highest first. The daily schedule sits under all of these.
PRIORITY = ("alert", "qr", "music", "manual")
