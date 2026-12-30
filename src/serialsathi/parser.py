"""Multi-format telemetry line parser.

Supported line formats (auto-detected per line):

1. JSON object        ``{"temperature": 31.2, "humidity": 58}``
2. key=value pairs    ``temperature=31.2 humidity=58`` (comma or space separated)
3. CSV with header    a header line ``temperature,humidity`` followed by rows
4. Plain numbers      ``31.2,58,410`` -> channels ``ch0, ch1, ch2``
"""
from __future__ import annotations

import json
import re
import time

from .models import Reading

_KV_RE = re.compile(r"([A-Za-z_][\w.\-]*)\s*[:=]\s*(-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?)")


class TelemetryParser:
    """Stateful parser (remembers a CSV header line once seen)."""

    def __init__(self, source: str = "serial") -> None:
        self.source = source
        self._csv_header: list[str] | None = None

    def parse(self, line: str, timestamp: float | None = None) -> Reading | None:
        text = line.strip()
        if not text:
            return None
        ts = time.time() if timestamp is None else timestamp

        # 1. JSON
        if text.startswith("{"):
            try:
                data = json.loads(text)
            except json.JSONDecodeError:
                return None
            if not isinstance(data, dict):
                return None
            channels = {
                str(k): float(v)
                for k, v in data.items()
                if k != "timestamp"
                and isinstance(v, (int, float)) and not isinstance(v, bool)
            }
            if not channels:
                return None
            ts = float(data.get("timestamp", ts)) if isinstance(
                data.get("timestamp"), (int, float)
            ) else ts
            return Reading(channels, ts, self.source, raw=text)

        # 2. key=value / key: value pairs
        pairs = _KV_RE.findall(text)
        if pairs:
            channels = {name: float(value) for name, value in pairs}
            return Reading(channels, ts, self.source, raw=text)

        parts = [p.strip() for p in re.split(r"[,\t;]", text) if p.strip() != ""]
        if not parts:
            return None

        # 3. CSV header line (all non-numeric names)
        def _is_number(s: str) -> bool:
            try:
                float(s)
                return True
            except ValueError:
                return False

        if all(not _is_number(p) for p in parts) and len(parts) >= 1:
            # A single word is treated as a header only if it has a comma in
            # the raw line; otherwise it is probably a status message.
            if "," in text or "\t" in text or ";" in text:
                self._csv_header = parts
            return None

        # 4. CSV data row / plain numeric channels
        values: list[float] = []
        for p in parts:
            try:
                values.append(float(p))
            except ValueError:
                return None
        if self._csv_header and len(values) == len(self._csv_header):
            names = self._csv_header
            # A leading timestamp column is consumed as the timestamp.
            if names and names[0].lower() in ("timestamp", "time", "ts"):
                ts = values[0]
                names, values = names[1:], values[1:]
            channels = dict(zip(names, values))
        else:
            channels = {f"ch{i}": v for i, v in enumerate(values)}
        return Reading(channels, ts, self.source, raw=text)


def parse_line(line: str, timestamp: float | None = None,
               source: str = "serial") -> Reading | None:
    """Parse a single line without CSV-header state."""
    return TelemetryParser(source=source).parse(line, timestamp)
