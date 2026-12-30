import json
import tempfile
import threading
import unittest
import urllib.request
from pathlib import Path

from serialsathi.cli import main
from serialsathi.config import default_config
from serialsathi.dashboard import DashboardState, make_server
from serialsathi.pipeline import run_pipeline
from serialsathi.report import build_report_html
from serialsathi.simulator import SensorSimulator, SimulatorConfig, default_faults


class CliTests(unittest.TestCase):
    def test_demo_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "demo"
            code = main(["demo", "--samples", "150", "--out-dir", str(out)])
            self.assertEqual(code, 0)
            for name in ("session.db", "telemetry.csv", "telemetry.jsonl", "report.html"):
                self.assertTrue((out / name).exists(), name)
            report = (out / "report.html").read_text(encoding="utf-8")
            self.assertIn("simulated", report.lower())
            lines = (out / "telemetry.jsonl").read_text().strip().splitlines()
            self.assertEqual(len(lines), 150)
            self.assertEqual(json.loads(lines[0])["source"], "simulator")

    def test_simulate_and_replay_and_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            log = tmp / "sim.jsonl"
            self.assertEqual(main(["simulate", "--samples", "60",
                                   "--output", str(log)]), 0)
            report = tmp / "r.html"
            self.assertEqual(main(["replay", str(log), "--report", str(report)]), 0)
            self.assertTrue(report.exists())
            self.assertEqual(main(["report", str(log),
                                   "--output", str(tmp / "r2.html")]), 0)

    def test_monitor_without_pyserial_is_graceful(self):
        try:
            import serial  # noqa: F401
            self.skipTest("pyserial installed; missing-dependency path not applicable")
        except ImportError:
            pass
        self.assertEqual(main(["monitor", "--port", "COM99"]), 2)


class ReportTests(unittest.TestCase):
    def test_report_contains_stats_alerts_and_charts(self):
        readings = SensorSimulator(
            SimulatorConfig(seed=42, faults=default_faults())).generate(150)
        result = run_pipeline(readings, default_config())
        html = build_report_html(result.readings, result.alerts)
        self.assertIn("temperature", html)
        self.assertIn("<svg", html)
        self.assertIn("Alerts", html)


class DashboardTests(unittest.TestCase):
    def test_page_stats_and_sse(self):
        server = make_server("127.0.0.1", 0, DashboardState(seed=5, interval=0))
        port = server.server_address[1]
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{port}/", timeout=5) as r:
                page = r.read().decode()
            self.assertIn("SerialSathi live dashboard", page)
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/events?max=3", timeout=5) as r:
                body = r.read().decode()
            events = [ln for ln in body.splitlines() if ln.startswith("data: ")]
            self.assertEqual(len(events), 3)
            first = json.loads(events[0][len("data: "):])
            self.assertEqual(first["reading"]["source"], "simulator")
            self.assertIn("temperature", first["reading"]["channels"])
            with urllib.request.urlopen(
                    f"http://127.0.0.1:{port}/api/stats", timeout=5) as r:
                stats = json.loads(r.read())
            self.assertEqual(stats["samples_sent"], 3)
        finally:
            server.shutdown()
            server.server_close()


if __name__ == "__main__":
    unittest.main()
