# Changelog

All notable changes to SerialSathi are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/).

## [0.1.0] - 2026-12-30

### Added
- Multi-format telemetry parser (JSON, key=value, CSV with header, plain numeric).
- Binary framed packet protocol with CRC16 and resync on corrupt bytes.
- Anomaly engine: threshold rules, EWMA deviation, rolling z-score spikes,
  stuck-sensor flatline detection.
- SQLite session logging with CSV/JSONL export and log replay.
- Deterministic multi-sensor simulator with injectable faults
  (spike, drift, flatline, dropout); simulated data is labelled as simulated.
- Live dashboard (stdlib HTTP + Server-Sent Events, canvas charts, alert feed).
- Self-contained HTML session reports with statistics and inline charts.
- CLI: `demo`, `simulate`, `replay`, `monitor`, `report`, `dashboard`.
- Arduino/ESP32 examples (JSON telemetry and binary CRC frames),
  sample config and sample data.
- Test suite covering parser, protocol, anomaly detection, storage,
  simulator, report, dashboard and CLI.
