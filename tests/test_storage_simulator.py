import tempfile
import unittest
from pathlib import Path

from serialsathi.config import default_config
from serialsathi.models import Reading
from serialsathi.pipeline import run_pipeline
from serialsathi.simulator import Fault, SensorSimulator, SimulatorConfig, default_faults
from serialsathi.storage import SessionStore, read_log_file


class SimulatorTests(unittest.TestCase):
    def test_deterministic_same_seed(self):
        a = SensorSimulator(SimulatorConfig(seed=7)).generate(20)
        b = SensorSimulator(SimulatorConfig(seed=7)).generate(20)
        self.assertEqual([r.channels for r in a], [r.channels for r in b])
        self.assertTrue(all(r.source == "simulator" for r in a))

    def test_different_seed_differs(self):
        a = SensorSimulator(SimulatorConfig(seed=1)).generate(5)
        b = SensorSimulator(SimulatorConfig(seed=2)).generate(5)
        self.assertNotEqual([r.channels for r in a], [r.channels for r in b])

    def test_dropout_removes_channel(self):
        sim = SensorSimulator(SimulatorConfig(
            seed=3, faults=[Fault("dropout", "distance", start=2, duration=2)]))
        readings = sim.generate(5)
        self.assertIn("distance", readings[0].channels)
        self.assertNotIn("distance", readings[2].channels)
        self.assertIn("distance", readings[4].channels)

    def test_demo_faults_trigger_alerts(self):
        readings = SensorSimulator(
            SimulatorConfig(seed=42, faults=default_faults())).generate(150)
        result = run_pipeline(readings, default_config())
        kinds = {a.kind for a in result.alerts}
        self.assertIn("threshold", kinds)   # gas spike / temperature drift
        self.assertIn("flatline", kinds)    # stuck humidity sensor
        self.assertGreater(len(result.alerts), 0)


class StorageTests(unittest.TestCase):
    def test_sqlite_round_trip_and_exports(self):
        with tempfile.TemporaryDirectory() as tmp:
            tmp = Path(tmp)
            readings = [Reading({"temperature": 30.0 + i}, timestamp=1000.0 + i,
                                source="test") for i in range(5)]
            with SessionStore(tmp / "s.db") as store:
                store.start_session("unit", source="test")
                result = run_pipeline(readings, default_config(), store)
                loaded = store.readings()
                self.assertEqual(len(loaded), 5)
                self.assertEqual(loaded[3].channels["temperature"], 33.0)
                store.export_csv(tmp / "out.csv")
                store.export_jsonl(tmp / "out.jsonl")
            self.assertEqual(len(read_log_file(tmp / "out.csv")), 5)
            replayed = read_log_file(tmp / "out.jsonl")
            self.assertEqual(len(replayed), 5)
            self.assertEqual(replayed[0].channels["temperature"], 30.0)
            self.assertEqual(len(result.readings), 5)

    def test_replay_plain_log_lines(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "device.log"
            path.write_text('{"temperature": 30}\ntemperature=31 humidity=55\n'
                            "BOOT OK\n32,56\n", encoding="utf-8")
            readings = read_log_file(path)
            self.assertEqual(len(readings), 3)


if __name__ == "__main__":
    unittest.main()
