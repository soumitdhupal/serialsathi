"""SerialSathi — serial telemetry, anomaly detection and live dashboard.

Sathi means "companion": a companion tool for Arduino/ESP32 and other
microcontroller projects that stream sensor data over UART/serial.
"""
from .anomaly import AnomalyConfig, AnomalyEngine, ThresholdRule
from .models import Alert, Reading
from .parser import TelemetryParser, parse_line
from .protocol import FrameDecoder, Packet, crc16, encode_packet, encode_telemetry
from .simulator import Fault, SensorSimulator, SimulatorConfig

__version__ = "0.1.0"
__all__ = [
    "Alert", "AnomalyConfig", "AnomalyEngine", "Fault", "FrameDecoder",
    "Packet", "Reading", "SensorSimulator", "SimulatorConfig",
    "TelemetryParser", "ThresholdRule", "__version__", "crc16",
    "encode_packet", "encode_telemetry", "parse_line",
]
