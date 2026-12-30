"""SQLite session logging plus CSV/JSONL export and log-file replay."""
from __future__ import annotations

import csv
import json
import sqlite3
import time
from pathlib import Path

from .models import Alert, Reading
from .parser import TelemetryParser


class SessionStore:
    """Append-only SQLite store for one or more recording sessions."""

    def __init__(self, db_path: str | Path) -> None:
        self.db_path = str(db_path)
        self._conn = sqlite3.connect(self.db_path)
        self._conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS sessions(
                id INTEGER PRIMARY KEY, name TEXT, started_at REAL, source TEXT);
            CREATE TABLE IF NOT EXISTS readings(
                id INTEGER PRIMARY KEY, session_id INTEGER, timestamp REAL,
                source TEXT, channels TEXT);
            CREATE TABLE IF NOT EXISTS alerts(
                id INTEGER PRIMARY KEY, session_id INTEGER, timestamp REAL,
                channel TEXT, severity TEXT, kind TEXT, message TEXT, value REAL);
            """
        )
        self._conn.commit()
        self.session_id: int | None = None

    def start_session(self, name: str = "session", source: str = "serial") -> int:
        cur = self._conn.execute(
            "INSERT INTO sessions(name, started_at, source) VALUES(?,?,?)",
            (name, time.time(), source),
        )
        self._conn.commit()
        self.session_id = int(cur.lastrowid)
        return self.session_id

    def log_reading(self, reading: Reading, alerts: list[Alert] | None = None) -> None:
        if self.session_id is None:
            self.start_session(source=reading.source)
        self._conn.execute(
            "INSERT INTO readings(session_id, timestamp, source, channels) VALUES(?,?,?,?)",
            (self.session_id, reading.timestamp, reading.source,
             json.dumps(reading.channels)),
        )
        for alert in alerts or []:
            self._conn.execute(
                "INSERT INTO alerts(session_id, timestamp, channel, severity, kind,"
                " message, value) VALUES(?,?,?,?,?,?,?)",
                (self.session_id, alert.timestamp, alert.channel, alert.severity,
                 alert.kind, alert.message, alert.value),
            )
        self._conn.commit()

    def readings(self, session_id: int | None = None) -> list[Reading]:
        sid = session_id if session_id is not None else self.session_id
        rows = self._conn.execute(
            "SELECT timestamp, source, channels FROM readings"
            " WHERE session_id=? ORDER BY timestamp", (sid,),
        ).fetchall()
        return [Reading(json.loads(ch), ts, src) for ts, src, ch in rows]

    def alerts(self, session_id: int | None = None) -> list[Alert]:
        sid = session_id if session_id is not None else self.session_id
        rows = self._conn.execute(
            "SELECT timestamp, channel, severity, kind, message, value FROM alerts"
            " WHERE session_id=? ORDER BY timestamp", (sid,),
        ).fetchall()
        return [Alert(ch, sev, kind, msg, val, ts) for ts, ch, sev, kind, msg, val in rows]

    def export_csv(self, path: str | Path, session_id: int | None = None) -> Path:
        return write_csv(self.readings(session_id), path)

    def export_jsonl(self, path: str | Path, session_id: int | None = None) -> Path:
        return write_jsonl(self.readings(session_id), path)

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "SessionStore":
        return self

    def __exit__(self, *exc) -> None:
        self.close()


def channel_names(readings: list[Reading]) -> list[str]:
    names: list[str] = []
    for reading in readings:
        for name in reading.channels:
            if name not in names:
                names.append(name)
    return names


def write_csv(readings: list[Reading], path: str | Path) -> Path:
    path = Path(path)
    names = channel_names(readings)
    with path.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["timestamp", *names])
        for r in readings:
            writer.writerow([f"{r.timestamp:.3f}",
                             *[r.channels.get(n, "") for n in names]])
    return path


def write_jsonl(readings: list[Reading], path: str | Path) -> Path:
    path = Path(path)
    with path.open("w", encoding="utf-8") as fh:
        for r in readings:
            fh.write(json.dumps(r.to_dict()) + "\n")
    return path


def read_log_file(path: str | Path) -> list[Reading]:
    """Replay a recorded .jsonl/.csv/.log/.txt file through the parser."""
    path = Path(path)
    parser = TelemetryParser(source=f"replay:{path.name}")
    readings: list[Reading] = []
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        if not line.strip():
            continue
        if path.suffix == ".jsonl":
            try:
                readings.append(Reading.from_dict(json.loads(line)))
                continue
            except (json.JSONDecodeError, ValueError, TypeError):
                pass
        reading = parser.parse(line)
        if reading is not None:
            readings.append(reading)
    return readings
