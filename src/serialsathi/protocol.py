"""Binary framed packet protocol with CRC16 integrity checking.

Frame layout (all multi-byte integers little-endian)::

    +--------+--------+---------+------+----------+---------+--------+
    | 0xAA   | 0x55   | version | type | seq u16  | len u16 | payload| CRC16 u16
    +--------+--------+---------+------+----------+---------+--------+

The CRC is CRC-16/CCITT-FALSE (poly 0x1021, init 0xFFFF) computed over
``version .. payload``. The decoder resynchronises after corrupt bytes by
scanning for the next ``AA 55`` header, so a noisy UART link degrades to
dropped frames instead of a stuck parser.
"""
from __future__ import annotations

import json
import struct
from dataclasses import dataclass

HEADER = b"\xaa\x55"
VERSION = 1
TYPE_TELEMETRY = 0x01
TYPE_HEARTBEAT = 0x02
MAX_PAYLOAD = 4096
_FIXED = struct.Struct("<BBHH")  # version, type, seq, length


def crc16(data: bytes, init: int = 0xFFFF) -> int:
    """CRC-16/CCITT-FALSE."""
    crc = init
    for byte in data:
        crc ^= byte << 8
        for _ in range(8):
            crc = ((crc << 1) ^ 0x1021) & 0xFFFF if crc & 0x8000 else (crc << 1) & 0xFFFF
    return crc


@dataclass
class Packet:
    packet_type: int
    seq: int
    payload: bytes

    def json(self) -> dict:
        return json.loads(self.payload.decode("utf-8"))


def encode_packet(payload: bytes, packet_type: int = TYPE_TELEMETRY,
                  seq: int = 0) -> bytes:
    if len(payload) > MAX_PAYLOAD:
        raise ValueError(f"payload too large: {len(payload)} > {MAX_PAYLOAD}")
    body = _FIXED.pack(VERSION, packet_type, seq & 0xFFFF, len(payload)) + payload
    return HEADER + body + struct.pack("<H", crc16(body))


def encode_telemetry(channels: dict[str, float], seq: int = 0) -> bytes:
    payload = json.dumps(channels, separators=(",", ":")).encode("utf-8")
    return encode_packet(payload, TYPE_TELEMETRY, seq)


class FrameDecoder:
    """Incremental decoder: feed arbitrary byte chunks, get whole packets."""

    def __init__(self) -> None:
        self._buf = bytearray()
        self.frames_ok = 0
        self.frames_bad_crc = 0
        self.bytes_dropped = 0

    def feed(self, data: bytes) -> list[Packet]:
        self._buf += data
        packets: list[Packet] = []
        while True:
            idx = self._buf.find(HEADER)
            if idx == -1:
                # Keep a possible trailing 0xAA (half a header).
                keep = 1 if self._buf.endswith(b"\xaa") else 0
                self.bytes_dropped += len(self._buf) - keep
                del self._buf[: len(self._buf) - keep]
                break
            if idx > 0:
                self.bytes_dropped += idx
                del self._buf[:idx]
            if len(self._buf) < 2 + _FIXED.size:
                break  # truncated header; wait for more bytes
            version, ptype, seq, length = _FIXED.unpack(
                bytes(self._buf[2 : 2 + _FIXED.size])
            )
            if version != VERSION or length > MAX_PAYLOAD:
                # False header inside noise: drop one byte and resync.
                self.bytes_dropped += 1
                del self._buf[0]
                continue
            total = 2 + _FIXED.size + length + 2
            if len(self._buf) < total:
                break  # truncated frame; wait for more bytes
            frame = bytes(self._buf[:total])
            body = frame[2:-2]
            (expected_crc,) = struct.unpack("<H", frame[-2:])
            if crc16(body) != expected_crc:
                self.frames_bad_crc += 1
                self.bytes_dropped += 1
                del self._buf[0]  # resync from just after this header start
                continue
            del self._buf[:total]
            self.frames_ok += 1
            packets.append(Packet(ptype, seq, frame[2 + _FIXED.size : -2]))
        return packets
