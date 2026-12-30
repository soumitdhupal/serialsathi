import unittest

from serialsathi.protocol import (
    FrameDecoder, crc16, encode_packet, encode_telemetry,
)


class ProtocolTests(unittest.TestCase):
    def test_crc16_known_vector(self):
        # CRC-16/CCITT-FALSE check value for "123456789" is 0x29B1.
        self.assertEqual(crc16(b"123456789"), 0x29B1)

    def test_round_trip_telemetry(self):
        frame = encode_telemetry({"temperature": 31.2}, seq=7)
        packets = FrameDecoder().feed(frame)
        self.assertEqual(len(packets), 1)
        self.assertEqual(packets[0].seq, 7)
        self.assertEqual(packets[0].json(), {"temperature": 31.2})

    def test_split_feed_truncated_frame_waits(self):
        frame = encode_packet(b"hello", seq=1)
        decoder = FrameDecoder()
        self.assertEqual(decoder.feed(frame[:5]), [])
        packets = decoder.feed(frame[5:])
        self.assertEqual([p.payload for p in packets], [b"hello"])

    def test_resync_after_noise_bytes(self):
        frame = encode_packet(b"ok", seq=2)
        decoder = FrameDecoder()
        packets = decoder.feed(b"\x00\xffgarbage\xaa" + frame)
        self.assertEqual([p.payload for p in packets], [b"ok"])
        self.assertGreater(decoder.bytes_dropped, 0)

    def test_corrupt_crc_frame_dropped_next_frame_recovered(self):
        bad = bytearray(encode_packet(b"bad!", seq=3))
        bad[-3] ^= 0xFF  # corrupt payload -> CRC mismatch
        good = encode_packet(b"good", seq=4)
        decoder = FrameDecoder()
        packets = decoder.feed(bytes(bad) + good)
        self.assertEqual([p.payload for p in packets], [b"good"])
        self.assertEqual(decoder.frames_bad_crc, 1)
        self.assertEqual(decoder.frames_ok, 1)

    def test_oversized_payload_rejected(self):
        with self.assertRaises(ValueError):
            encode_packet(b"x" * 5000)


if __name__ == "__main__":
    unittest.main()
