"""Glue: readings -> anomaly engine -> optional storage, with run stats."""
from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass, field

from .anomaly import AnomalyConfig, AnomalyEngine
from .models import Alert, Reading
from .storage import SessionStore


@dataclass
class RunResult:
    readings: list[Reading] = field(default_factory=list)
    alerts: list[Alert] = field(default_factory=list)

    @property
    def critical(self) -> int:
        return sum(1 for a in self.alerts if a.severity == "critical")

    @property
    def warnings(self) -> int:
        return sum(1 for a in self.alerts if a.severity == "warning")


def run_pipeline(readings: Iterable[Reading],
                 config: AnomalyConfig | None = None,
                 store: SessionStore | None = None) -> RunResult:
    engine = AnomalyEngine(config)
    result = RunResult()
    for reading in readings:
        alerts = engine.process(reading)
        result.readings.append(reading)
        result.alerts.extend(alerts)
        if store is not None:
            store.log_reading(reading, alerts)
    return result
