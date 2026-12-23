import struct

from ledwall.ddp import MAX_DATA, DdpSender, packets


def header(packet):
    return struct.unpack("!BBBBIH", packet[:10])


def test_64x64_frame_splits_into_packets_with_push_on_last():
    rgb = bytes(range(256)) * 48  # 64 * 64 * 3 = 12288 bytes
    out = packets(rgb, 1)
    assert len(out) == 9
    offsets = [header(p)[4] for p in out]
    assert offsets == list(range(0, len(rgb), MAX_DATA))
    flags = [header(p)[0] for p in out]
    assert all(f & 0x40 for f in flags)
    assert [f & 0x01 for f in flags] == [0] * 8 + [1]
    assert b"".join(p[10:] for p in out) == rgb
    assert all(header(p)[5] == len(p) - 10 for p in out)


def test_sequence_stays_between_1_and_15():
    seqs = {header(packets(b"\x00\x00\x00", n)[0])[1] for n in range(40)}
    assert seqs == set(range(1, 16))


class FakeSocket:
    def __init__(self):
        self.sent = []

    def sendto(self, data, addr):
        self.sent.append((data, addr))


def test_sender_sends_to_wled_port():
    sock = FakeSocket()
    DdpSender(sock).send("10.0.0.5", b"\x01\x02\x03" * 10)
    assert len(sock.sent) == 1
    assert sock.sent[0][1] == ("10.0.0.5", 4048)
