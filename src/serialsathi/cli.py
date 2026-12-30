"""Command-line interface: demo, simulate, replay, monitor, report, dashboard."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from .config import load_config
from .dashboard import serve
from .parser import TelemetryParser
from .pipeline import run_pipeline
from .report import write_report
from .simulator import SensorSimulator, SimulatorConfig, default_faults
from .storage import SessionStore, read_log_file, write_csv, write_jsonl


def _add_common(p: argparse.ArgumentParser) -> None:
    p.add_argument("--config", help="JSON config file with thresholds/detector tuning")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="serialsathi",
        description="SerialSathi: real-time serial telemetry, anomaly detection "
                    "and live dashboard for Arduino/ESP32 and other microcontrollers.",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    demo = sub.add_parser("demo", help="Run the full simulated demo end-to-end "
                                       "(log + export + HTML report). No hardware needed.")
    demo.add_argument("--samples", type=int, default=150)
    demo.add_argument("--seed", type=int, default=42)
    demo.add_argument("--out-dir", default="serialsathi-demo")
    _add_common(demo)

    sim = sub.add_parser("simulate", help="Generate simulated telemetry to a file/stdout.")
    sim.add_argument("--samples", type=int, default=150)
    sim.add_argument("--seed", type=int, default=42)
    sim.add_argument("--format", choices=("jsonl", "csv"), default="jsonl")
    sim.add_argument("--output", help="Output file (default: stdout for jsonl)")
    sim.add_argument("--no-faults", action="store_true", help="Disable fault injection")

    replay = sub.add_parser("replay", help="Replay a recorded log through anomaly detection.")
    replay.add_argument("file", help=".jsonl/.csv/.log file to replay")
    replay.add_argument("--report", help="Also write an HTML report to this path")
    _add_common(replay)

    monitor = sub.add_parser("monitor", help="Monitor a real serial port (needs pyserial).")
    monitor.add_argument("--port", required=True, help="e.g. COM3, /dev/ttyUSB0")
    monitor.add_argument("--baud", type=int, default=115200)
    monitor.add_argument("--db", help="Also log the session to this SQLite file")
    _add_common(monitor)

    report = sub.add_parser("report", help="Build an HTML report from a recorded log.")
    report.add_argument("file")
    report.add_argument("--output", default="serialsathi-report.html")
    _add_common(report)

    dash = sub.add_parser("dashboard", help="Serve the live dashboard (simulated demo data).")
    dash.add_argument("--host", default="127.0.0.1")
    dash.add_argument("--port", type=int, default=8765)
    dash.add_argument("--seed", type=int, default=42)
    return parser


def _simulator(args) -> SensorSimulator:
    faults = [] if getattr(args, "no_faults", False) else default_faults()
    return SensorSimulator(SimulatorConfig(seed=args.seed, faults=faults))


def cmd_demo(args) -> int:
    out = Path(args.out_dir)
    out.mkdir(parents=True, exist_ok=True)
    config = load_config(args.config)
    readings = _simulator(args).generate(args.samples)
    with SessionStore(out / "session.db") as store:
        store.start_session("demo", source="simulator")
        result = run_pipeline(readings, config, store)
        store.export_csv(out / "telemetry.csv")
        store.export_jsonl(out / "telemetry.jsonl")
    write_report(result.readings, result.alerts, out / "report.html",
                 title="SerialSathi demo report (simulated data)")
    print(f"Demo complete: {len(result.readings)} simulated samples, "
          f"{result.warnings} warnings, {result.critical} critical alerts.")
    for name in ("session.db", "telemetry.csv", "telemetry.jsonl", "report.html"):
        print(f"  {out / name}")
    print("Next: serialsathi dashboard   # live charts in your browser")
    return 0


def cmd_simulate(args) -> int:
    readings = _simulator(args).generate(args.samples)
    if args.output:
        if args.format == "csv":
            write_csv(readings, args.output)
        else:
            write_jsonl(readings, args.output)
        print(f"Wrote {len(readings)} simulated samples to {args.output}")
    elif args.format == "csv":
        print("CSV output needs --output (channels are discovered from the data).",
              file=sys.stderr)
        return 2
    else:
        for r in readings:
            print(json.dumps(r.to_dict()))
    return 0


def cmd_replay(args) -> int:
    readings = read_log_file(args.file)
    if not readings:
        print(f"No telemetry readings found in {args.file}", file=sys.stderr)
        return 1
    result = run_pipeline(readings, load_config(args.config))
    print(f"Replayed {len(result.readings)} samples: "
          f"{result.warnings} warnings, {result.critical} critical alerts.")
    for alert in result.alerts:
        print(f"  [{alert.severity}] {alert.message}")
    if args.report:
        write_report(result.readings, result.alerts, args.report)
        print(f"Report: {args.report}")
    return 0


def cmd_report(args) -> int:
    readings = read_log_file(args.file)
    if not readings:
        print(f"No telemetry readings found in {args.file}", file=sys.stderr)
        return 1
    result = run_pipeline(readings, load_config(args.config))
    write_report(result.readings, result.alerts, args.output)
    print(f"Report written to {args.output} "
          f"({len(result.readings)} samples, {len(result.alerts)} alerts).")
    return 0


def cmd_monitor(args) -> int:
    try:
        import serial  # pyserial, optional extra
    except ImportError:
        print("Real-hardware monitoring needs pyserial:\n"
              "  pip install 'serialsathi[serial]'\n"
              "Meanwhile try: serialsathi demo", file=sys.stderr)
        return 2
    config = load_config(args.config)
    parser = TelemetryParser(source=f"serial:{args.port}")
    store = SessionStore(args.db) if args.db else None
    if store:
        store.start_session("monitor", source=args.port)
    from .anomaly import AnomalyEngine

    engine = AnomalyEngine(config)
    print(f"Monitoring {args.port} @ {args.baud} baud. Ctrl+C to stop.")
    try:
        with serial.Serial(args.port, args.baud, timeout=1) as port:
            while True:
                line = port.readline().decode("utf-8", errors="replace")
                reading = parser.parse(line)
                if reading is None:
                    continue
                alerts = engine.process(reading)
                print(json.dumps(reading.channels))
                for alert in alerts:
                    print(f"  [{alert.severity}] {alert.message}")
                if store:
                    store.log_reading(reading, alerts)
    except KeyboardInterrupt:
        print("\nStopped.")
    finally:
        if store:
            store.close()
    return 0


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    handlers = {
        "demo": cmd_demo,
        "simulate": cmd_simulate,
        "replay": cmd_replay,
        "monitor": cmd_monitor,
        "report": cmd_report,
        "dashboard": lambda a: (serve(a.host, a.port, a.seed), 0)[1],
    }
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
