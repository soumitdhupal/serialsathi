"""Deterministic multi-sensor simulator with injectable faults.

Simulated data is always labelled ``source="simulator"`` so it can never be
mistaken for real hardware measurements.
"""
from __future__ import annotations

import math
import random
from collections.abc import Iterator
from dataclasses import dataclass, field

from .models import Reading

FAULT_KINDS = ("spike", "drift", "flatline", "dropout")


@dataclass
class Fault:
    """Inject ``kind`` into ``channel`` from sample ``start`` for ``duration``."""

    kind: str
    channel: str
    start: int
    duration: int = 10
    magnitude: float = 25.0

    def active(self, index: int) -> bool:
        return self.start <= index < self.start + self.duration


@dataclass
class SimulatorConfig:
    seed: int = 42
    interval: float = 1.0  # seconds between samples
    start_time: float = 1_700_000_000.0
    faults: list[Fault] = field(default_factory=list)


def default_faults() -> list[Fault]:
    """A demo fault schedule that exercises every detector."""
    return [
        Fault("spike", "gas", start=40, duration=2, magnitude=430.0),
        Fault("drift", "temperature", start=60, duration=30, magnitude=14.0),
        Fault("flatline", "humidity", start=95, duration=18),
        Fault("dropout", "distance", start=120, duration=8),
    ]


class SensorSimulator:
    CHANNELS = ("temperature", "humidity", "gas", "distance", "vibration")

    def __init__(self, config: SimulatorConfig | None = None) -> None:
        self.config = config or SimulatorConfig()
        self._rng = random.Random(self.config.seed)
        self._flatline_values: dict[str, float] = {}

    def _base(self, index: int) -> dict[str, float]:
        rng, t = self._rng, index * self.config.interval
        return {
            "temperature": 29.0 + 2.0 * math.sin(t / 45.0) + rng.gauss(0, 0.25),
            "humidity": 56.0 + 5.0 * math.sin(t / 70.0 + 1.0) + rng.gauss(0, 0.8),
            "gas": 185.0 + 18.0 * math.sin(t / 30.0) + rng.gauss(0, 6.0),
            "distance": 64.0 + 9.0 * math.sin(t / 25.0 + 2.0) + rng.gauss(0, 0.7),
            "vibration": abs(0.35 + 0.18 * math.sin(t / 6.0) + rng.gauss(0, 0.05)),
        }

    def sample(self, index: int) -> Reading:
        channels = self._base(index)
        for fault in self.config.faults:
            if fault.channel not in channels or not fault.active(index):
                continue
            progress = (index - fault.start + 1) / max(1, fault.duration)
            if fault.kind == "spike":
                channels[fault.channel] += fault.magnitude
            elif fault.kind == "drift":
                channels[fault.channel] += fault.magnitude * progress
            elif fault.kind == "flatline":
                frozen = self._flatline_values.setdefault(
                    fault.channel, round(channels[fault.channel], 3))
                channels[fault.channel] = frozen
            elif fault.kind == "dropout":
                channels.pop(fault.channel, None)
            else:
                raise ValueError(f"unknown fault kind: {fault.kind!r}")
        channels = {k: round(v, 3) for k, v in channels.items()}
        return Reading(
            channels=channels,
            timestamp=self.config.start_time + index * self.config.interval,
            source="simulator",
        )

    def stream(self, samples: int) -> Iterator[Reading]:
        for index in range(samples):
            yield self.sample(index)

    def generate(self, samples: int) -> list[Reading]:
        return list(self.stream(samples))
