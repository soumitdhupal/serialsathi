"""Anomaly detection: thresholds, EWMA drift, z-score spikes, flatlines."""
from __future__ import annotations

import math
from collections import deque
from dataclasses import dataclass, field

from .models import Alert, Reading


@dataclass
class ThresholdRule:
    warn_high: float | None = None
    critical_high: float | None = None
    warn_low: float | None = None
    critical_low: float | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "ThresholdRule":
        return cls(**{k: data.get(k) for k in
                      ("warn_high", "critical_high", "warn_low", "critical_low")})


@dataclass
class AnomalyConfig:
    thresholds: dict[str, ThresholdRule] = field(default_factory=dict)
    ewma_alpha: float = 0.2
    ewma_deviation: float | None = None  # alert if |value-ewma| exceeds this * scale
    zscore_window: int = 30
    zscore_min_samples: int = 10
    zscore_threshold: float = 3.5
    flatline_samples: int = 12
    flatline_epsilon: float = 1e-9

    @classmethod
    def from_dict(cls, data: dict) -> "AnomalyConfig":
        cfg = cls()
        for name, rule in (data.get("thresholds") or {}).items():
            cfg.thresholds[name] = ThresholdRule.from_dict(rule)
        for key in ("ewma_alpha", "ewma_deviation", "zscore_window",
                    "zscore_min_samples", "zscore_threshold",
                    "flatline_samples", "flatline_epsilon"):
            if key in data:
                setattr(cfg, key, data[key])
        return cfg


class _ChannelState:
    def __init__(self, window: int) -> None:
        self.values: deque[float] = deque(maxlen=window)
        self.ewma: float | None = None
        self.flat_run = 0
        self.last: float | None = None
        self.flatline_alerted = False


class AnomalyEngine:
    """Feed readings in order; get alerts back. One engine per stream."""

    def __init__(self, config: AnomalyConfig | None = None) -> None:
        self.config = config or AnomalyConfig()
        self._state: dict[str, _ChannelState] = {}

    def process(self, reading: Reading) -> list[Alert]:
        alerts: list[Alert] = []
        for channel, value in reading.channels.items():
            alerts.extend(self._check(channel, value, reading.timestamp))
        return alerts

    def _check(self, channel: str, value: float, ts: float) -> list[Alert]:
        cfg = self.config
        state = self._state.setdefault(channel, _ChannelState(cfg.zscore_window))
        alerts: list[Alert] = []

        # Threshold rules
        rule = cfg.thresholds.get(channel)
        if rule is not None:
            if rule.critical_high is not None and value >= rule.critical_high:
                alerts.append(Alert(channel, "critical", "threshold",
                                    f"{channel}={value:g} >= critical high {rule.critical_high:g}",
                                    value, ts))
            elif rule.warn_high is not None and value >= rule.warn_high:
                alerts.append(Alert(channel, "warning", "threshold",
                                    f"{channel}={value:g} >= warning high {rule.warn_high:g}",
                                    value, ts))
            if rule.critical_low is not None and value <= rule.critical_low:
                alerts.append(Alert(channel, "critical", "threshold",
                                    f"{channel}={value:g} <= critical low {rule.critical_low:g}",
                                    value, ts))
            elif rule.warn_low is not None and value <= rule.warn_low:
                alerts.append(Alert(channel, "warning", "threshold",
                                    f"{channel}={value:g} <= warning low {rule.warn_low:g}",
                                    value, ts))

        # Rolling z-score spike (against history before this sample)
        history = list(state.values)
        if len(history) >= cfg.zscore_min_samples:
            mean = sum(history) / len(history)
            var = sum((v - mean) ** 2 for v in history) / len(history)
            std = math.sqrt(var)
            if std > 1e-12:
                z = abs(value - mean) / std
                if z >= cfg.zscore_threshold:
                    alerts.append(Alert(channel, "warning", "spike",
                                        f"{channel} spike: value {value:g}, z-score {z:.1f}",
                                        value, ts))

        # EWMA deviation
        if state.ewma is None:
            state.ewma = value
        else:
            if cfg.ewma_deviation is not None:
                scale = max(1.0, abs(state.ewma) * 0.1)
                if abs(value - state.ewma) > cfg.ewma_deviation * scale:
                    alerts.append(Alert(channel, "warning", "ewma",
                                        f"{channel}={value:g} deviates from EWMA {state.ewma:.2f}",
                                        value, ts))
            state.ewma = cfg.ewma_alpha * value + (1 - cfg.ewma_alpha) * state.ewma

        # Stuck-sensor flatline
        if state.last is not None and abs(value - state.last) <= cfg.flatline_epsilon:
            state.flat_run += 1
        else:
            state.flat_run = 1
            state.flatline_alerted = False
        if state.flat_run >= cfg.flatline_samples and not state.flatline_alerted:
            alerts.append(Alert(channel, "warning", "flatline",
                                f"{channel} stuck at {value:g} for {state.flat_run} samples",
                                value, ts))
            state.flatline_alerted = True
        state.last = value
        state.values.append(value)
        return alerts
