# SerialSathi

**Real-time serial telemetry, anomaly detection and live dashboard for Arduino, ESP32 and other microcontrollers.**

*Sathi* means "companion" — SerialSathi is a companion tool for embedded projects that stream sensor data over UART/serial. Point it at your board (or run the built-in simulator) and get parsed channels, fault alerts, session logging, exports and charts instead of scrolling raw serial-monitor text.

> **Status: early-stage (v0.1.0, alpha).** The core pipeline, simulator, dashboard and reports work and are covered by tests. Real-hardware monitoring is implemented via pyserial but has not yet been validated on physical boards by the maintainer — hardware reports and issues are very welcome.

## Why

Every embedded student/maker project ends up printing sensor values to the serial monitor. Answering simple questions — *when did gas cross the safe limit? is this sensor stuck? what did the last hour look like?* — means writing throwaway scripts each time. SerialSathi is that reusable layer:

- **Multi-format parser** — auto-detects JSON lines, `key=value` pairs, CSV (with header) and plain numeric channels, per line.
- **Binary protocol** — framed packets with CRC16 checksums and automatic resync on corrupt/noisy UART bytes, for when text lines are not robust enough.
- **Anomaly detection** — threshold rules (warning/critical), EWMA drift tracking, rolling z-score spike detection, and stuck-sensor (flatline) detection.
- **Session logging** — SQLite storage with CSV and JSONL export; replay any recorded log through the same pipeline.
- **Deterministic simulator** — five sensor channels with seeded randomness and injectable faults (spike, drift, flatline, dropout), so you can demo and develop with no hardware. Simulated data is always labelled as simulated.
- **Live dashboard** — stdlib HTTP server + Server-Sent Events, canvas charts and an alert feed. No build step, no CDN, works offline.
- **HTML reports** — self-contained session report with per-channel statistics, charts and an alert table.

## Quickstart (under a minute, no hardware)

```bash
git clone https://github.com/soumitdhupal/serialsathi
cd serialsathi
pip install -e .

serialsathi demo        # simulate -> detect faults -> SQLite + CSV/JSONL + HTML report
serialsathi dashboard   # live charts at http://127.0.0.1:8765/
```

The demo injects a gas spike, a temperature drift, a stuck humidity sensor and a distance-sensor dropout into simulated data, then shows the detectors catching them. Open `serialsathi-demo/report.html` to see the result.

## Real hardware

```bash
pip install -e ".[serial]"
serialsathi monitor --port COM3 --baud 115200        # Windows
serialsathi monitor --port /dev/ttyUSB0 --db run.db  # Linux, with session logging
```

Your sketch just prints one reading per line — any of these formats work:

```text
{"temperature": 31.2, "humidity": 58, "gas": 210}
temperature=31.2 humidity=58 gas=210
31.2,58,210
```

Ready-made sketches are in [`examples/`](examples/): JSON telemetry for Arduino/ESP32, and a binary CRC-frame example matching the protocol below. *(Examples are not yet tested on physical hardware.)*

## Other commands

```bash
serialsathi simulate --samples 300 --output run.jsonl   # generate a log file
serialsathi replay run.jsonl --report run.html          # re-run detection on a log
serialsathi report run.jsonl --output run.html          # HTML report from a log
serialsathi demo --config examples/sample_config.json   # custom thresholds
serialsathi --help                                      # full CLI reference
```

Thresholds and detector tuning live in a small JSON config — see [`examples/sample_config.json`](examples/sample_config.json).

## Binary protocol

For noisy links, SerialSathi defines a framed binary format (little-endian):

```text
+------+------+---------+------+----------+---------+----------+
| 0xAA | 0x55 | version | type | seq u16  | len u16 | payload  | CRC16 u16
+------+------+---------+------+----------+---------+----------+
```

CRC is CRC-16/CCITT-FALSE over `version..payload`. The decoder resynchronises after corrupt bytes by scanning for the next header, so noise causes dropped frames, not a stuck parser. Full spec: [`docs/PROTOCOL.md`](docs/PROTOCOL.md).

## Architecture

```mermaid
flowchart LR
    A[Arduino / ESP32<br/>UART serial] --> P[Telemetry parser<br/>JSON · key=value · CSV]
    B[Binary frames<br/>CRC16] --> P
    S[Simulator<br/>seeded faults] --> P
    P --> E[Anomaly engine<br/>thresholds · EWMA · z-score · flatline]
    E --> DB[(SQLite sessions)]
    E --> D[Live dashboard<br/>HTTP + SSE]
    DB --> X[CSV / JSONL export]
    DB --> R[HTML report]
```

## Development

```bash
pip install -e ".[dev]"
python -m unittest discover -s tests -v   # stdlib test runner, no extra deps
# or: pytest
```

## Roadmap

- [ ] Validate `monitor` on physical ESP32/Arduino hardware and document wiring
- [ ] Live dashboard for real serial input (currently simulator-fed)
- [ ] MQTT / WebSocket output for IoT pipelines
- [ ] PyPI release
- [ ] More protocol examples (STM32, Raspberry Pi Pico)

## Contributing

Issues, hardware test reports and pull requests are welcome — see [CONTRIBUTING.md](CONTRIBUTING.md). If you try SerialSathi with a real board, telling us the board, baud rate and line format in an issue is genuinely useful at this stage.

## License

MIT — see [LICENSE](LICENSE).
