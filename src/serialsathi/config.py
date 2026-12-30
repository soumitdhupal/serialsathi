"""JSON configuration loading (thresholds + detector tuning)."""
from __future__ import annotations

import json
from pathlib import Path

from .anomaly import AnomalyConfig, ThresholdRule

DEFAULT_THRESHOLDS = {
    "temperature": {"warn_high": 38.0, "critical_high": 45.0},
    "humidity": {"warn_high": 85.0, "warn_low": 15.0},
    "gas": {"warn_high": 400.0, "critical_high": 600.0},
    "distance": {"warn_low": 12.0, "critical_low": 6.0},
    "vibration": {"warn_high": 1.6, "critical_high": 2.5},
}


def default_config() -> AnomalyConfig:
    return AnomalyConfig(
        thresholds={k: ThresholdRule.from_dict(v) for k, v in DEFAULT_THRESHOLDS.items()}
    )


def load_config(path: str | Path | None) -> AnomalyConfig:
    """Load a JSON config; missing keys fall back to defaults."""
    if path is None:
        return default_config()
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError("config file must contain a JSON object")
    config = default_config()
    override = AnomalyConfig.from_dict(data)
    config.thresholds.update(override.thresholds)
    for key in ("ewma_alpha", "ewma_deviation", "zscore_window",
                "zscore_min_samples", "zscore_threshold",
                "flatline_samples", "flatline_epsilon"):
        if key in data:
            setattr(config, key, getattr(override, key))
    return config
