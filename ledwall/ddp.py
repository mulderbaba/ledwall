"""Sends frames to WLED with DDP, a small UDP format WLED takes on port 4048."""

from __future__ import annotations

import socket
import struct

DDP_PORT = 4048
MAX_DATA = 1440  # 480 RGB pixels per packet
_VERSION_1 = 0x40
_PUSH = 0x01
_RGB_8BIT = 0x0B
_DISPLAY = 0x01


def packets(rgb: bytes, sequence: int) -> list[bytes]:
    """Split one frame into DDP packets; the last one tells WLED to show it."""
    seq = (sequence % 15) + 1  # 1..15; 0 means 'no sequence'
    out = []
    for offset in range(0, len(rgb), MAX_DATA):
        chunk = rgb[offset:offset + MAX_DATA]
        last = offset + MAX_DATA >= len(rgb)
        flags = _VERSION_1 | (_PUSH if last else 0)
        header = struct.pack("!BBBBIH", flags, seq, _RGB_8BIT, _DISPLAY, offset, len(chunk))
        out.append(header + chunk)
    return out


class DdpSender:
    def __init__(self, sock: socket.socket | None = None):
        self._sock = sock or socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        self._sequence = 0

    def send(self, host: str, rgb: bytes, port: int = DDP_PORT) -> None:
        self._sequence += 1
        for packet in packets(rgb, self._sequence):
            self._sock.sendto(packet, (host, port))
