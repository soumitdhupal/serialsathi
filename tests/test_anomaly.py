import unittest

from serialsathi.anomaly import AnomalyConfig, AnomalyEngine, ThresholdRule
from serialsathi.models import Reading


def feed(engine, channel, values):
    alerts = []
    for i, v in enumerate(values):
        alerts.extend(engine.process(Reading({channel: v}, timestamp=float(i))))
    return alerts


class AnomalyTests(unittest.TestCase):
    def test_threshold_warning_and_critical(self):
        engine = AnomalyEngine(AnomalyConfig(thresholds={
            "gas": ThresholdRule(warn_high=400, critical_high=600)}))
        alerts = feed(engine, "gas", [100, 450, 650])
        self.assertEqual([a.severity for a in alerts], ["warning", "critical"])
        self.assertTrue(all(a.kind == "threshold" for a in alerts))

    def test_threshold_low(self):
        engine = AnomalyEngine(AnomalyConfig(thresholds={
            "distance": ThresholdRule(warn_low=12, critical_low=6)}))
        alerts = feed(engine, "distance", [50, 10, 4])
        self.assertEqual([a.severity for a in alerts], ["warning", "critical"])

    def test_zscore_spike(self):
        engine = AnomalyEngine(AnomalyConfig(zscore_min_samples=10))
        values = [10.0, 10.2, 9.8, 10.1, 9.9] * 4 + [40.0]
        alerts = feed(engine, "vibration", values)
        self.assertTrue(any(a.kind == "spike" for a in alerts))

    def test_flatline_stuck_sensor_alerts_once(self):
        engine = AnomalyEngine(AnomalyConfig(flatline_samples=8))
        alerts = feed(engine, "humidity", [55.0] * 20)
        flat = [a for a in alerts if a.kind == "flatline"]
        self.assertEqual(len(flat), 1)

    def test_ewma_deviation(self):
        engine = AnomalyEngine(AnomalyConfig(ewma_deviation=1.0))
        alerts = feed(engine, "temperature", [30.0] * 5 + [60.0])
        self.assertTrue(any(a.kind == "ewma" for a in alerts))

    def test_normal_stream_no_alerts(self):
        engine = AnomalyEngine(AnomalyConfig(thresholds={
            "temperature": ThresholdRule(warn_high=38)}))
        alerts = feed(engine, "temperature",
                      [29.0, 29.3, 28.8, 29.1, 29.4, 28.9, 29.2, 29.0,
                       28.7, 29.3, 29.1, 28.8, 29.2, 29.0, 28.9])
        self.assertEqual(alerts, [])


if __name__ == "__main__":
    unittest.main()
