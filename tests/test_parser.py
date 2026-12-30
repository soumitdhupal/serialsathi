import unittest

from serialsathi.parser import TelemetryParser, parse_line


class ParserTests(unittest.TestCase):
    def test_json_line(self):
        r = parse_line('{"temperature": 31.2, "humidity": 58}')
        self.assertEqual(r.channels, {"temperature": 31.2, "humidity": 58.0})

    def test_json_ignores_non_numeric_and_uses_timestamp(self):
        r = parse_line('{"timestamp": 123.5, "device": "esp32", "gas": 210}')
        self.assertEqual(r.timestamp, 123.5)
        self.assertEqual(r.channels, {"gas": 210.0})

    def test_key_value_space_and_comma(self):
        r = parse_line("temperature=31.2, humidity=58 gas: 410")
        self.assertEqual(r.channels["temperature"], 31.2)
        self.assertEqual(r.channels["gas"], 410.0)

    def test_csv_header_then_rows(self):
        p = TelemetryParser()
        self.assertIsNone(p.parse("temperature,humidity"))
        r = p.parse("30.5,57")
        self.assertEqual(r.channels, {"temperature": 30.5, "humidity": 57.0})

    def test_csv_timestamp_column(self):
        p = TelemetryParser()
        p.parse("timestamp,temperature")
        r = p.parse("1700000000,29.5")
        self.assertEqual(r.timestamp, 1700000000.0)
        self.assertEqual(r.channels, {"temperature": 29.5})

    def test_plain_numeric_channels(self):
        r = parse_line("31.2,58,410")
        self.assertEqual(r.channels, {"ch0": 31.2, "ch1": 58.0, "ch2": 410.0})

    def test_garbage_and_empty_return_none(self):
        self.assertIsNone(parse_line(""))
        self.assertIsNone(parse_line("BOOT OK"))
        self.assertIsNone(parse_line("{not json"))
        self.assertIsNone(parse_line("1,abc,3"))


if __name__ == "__main__":
    unittest.main()
