"""Core data models shared by every SerialSathi component."""
from __future__ import annotations

import time
from dataclasses import asdict, dataclass, field
from typing import Any


@dataclass
class Reading:
    """One telemetry sample: a timestamp plus named numeric channels."""

    channels: dict[str, float]
    timestamp: float = field(default_factory=time.time)
    source: str = "serial"
    raw: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "timestamp": self.timestamp,
            "source": self.source,
            "channels": dict(self.channels),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Reading":
        channels = data.get("channels")
        if not isinstance(channels, dict):
            # Flat form: {"timestamp": ..., "temperature": 31.2, ...}
            channels = {
                k: v
                for k, v in data.items()
                if k not in ("timestamp", "source", "raw")
                and isinstance(v, (int, float))
                and not isinstance(v, bool)
            }
        return cls(
            channels={str(k): float(v) for k, v in channels.items()},
            timestamp=float(data.get("timestamp", time.time())),
            source=str(data.get("source", "file")),
            raw=str(data.get("raw", "")),
        )


@dataclass
class Alert:
    """An anomaly or threshold event raised for one channel."""

    channel: str
    severity: str  # "warning" | "critical"
    kind: str  # "threshold" | "spike" | "flatline" | "ewma"
    message: str
    value: float
    timestamp: float = field(default_factory=time.time)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "Alert":
        return cls(
            channel=str(data["channel"]),
            severity=str(data.get("severity", "warning")),
            kind=str(data.get("kind", "threshold")),
            message=str(data.get("message", "")),
            value=float(data.get("value", 0.0)),
            timestamp=float(data.get("timestamp", time.time())),
        )
