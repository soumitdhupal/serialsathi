"""Self-contained HTML session report (inline SVG charts, no external assets)."""
from __future__ import annotations

import html
import statistics
from datetime import datetime, timezone
from pathlib import Path

from .models import Alert, Reading
from .storage import channel_names


def _svg_chart(values: list[float], width: int = 720, height: int = 140) -> str:
    if len(values) < 2:
        return "<p>Not enough samples to chart.</p>"
    lo, hi = min(values), max(values)
    span = (hi - lo) or 1.0
    step = width / (len(values) - 1)
    points = " ".join(
        f"{i * step:.1f},{height - 8 - (v - lo) / span * (height - 16):.1f}"
        for i, v in enumerate(values)
    )
    return (
        f'<svg viewBox="0 0 {width} {height}" width="100%" height="{height}" '
        f'role="img" aria-label="channel chart">'
        f'<polyline fill="none" stroke="#2563eb" stroke-width="2" points="{points}"/>'
        f'<text x="4" y="14" font-size="11" fill="#555">max {hi:g}</text>'
        f'<text x="4" y="{height - 4}" font-size="11" fill="#555">min {lo:g}</text></svg>'
    )


def build_report_html(readings: list[Reading], alerts: list[Alert],
                      title: str = "SerialSathi session report") -> str:
    names = channel_names(readings)
    simulated = any(r.source == "simulator" for r in readings)
    rows, charts = [], []
    for name in names:
        values = [r.channels[name] for r in readings if name in r.channels]
        if not values:
            continue
        rows.append(
            f"<tr><td>{html.escape(name)}</td><td>{len(values)}</td>"
            f"<td>{min(values):g}</td><td>{max(values):g}</td>"
            f"<td>{statistics.fmean(values):.3f}</td>"
            f"<td>{statistics.pstdev(values):.3f}</td></tr>"
        )
        charts.append(f"<h3>{html.escape(name)}</h3>{_svg_chart(values)}")
    alert_rows = "".join(
        f"<tr><td>{datetime.fromtimestamp(a.timestamp, timezone.utc):%H:%M:%S} UTC</td>"
        f"<td>{html.escape(a.channel)}</td><td>{html.escape(a.severity)}</td>"
        f"<td>{html.escape(a.kind)}</td><td>{html.escape(a.message)}</td></tr>"
        for a in alerts
    ) or '<tr><td colspan="5">No alerts.</td></tr>'
    note = ('<p class="note">This report contains <strong>simulated</strong> demo '
            "data, not hardware measurements.</p>") if simulated else ""
    return f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<title>{html.escape(title)}</title>
<style>body{{font-family:system-ui,sans-serif;margin:2rem auto;max-width:820px;
padding:0 1rem;color:#111}}table{{border-collapse:collapse;width:100%}}
th,td{{border:1px solid #ddd;padding:.4rem .6rem;text-align:left}}
.note{{background:#fff7e6;border:1px solid #f0d48a;padding:.6rem}}</style></head>
<body><h1>{html.escape(title)}</h1>{note}
<p>{len(readings)} samples, {len(alerts)} alerts
({sum(1 for a in alerts if a.severity == 'critical')} critical).</p>
<h2>Channel summary</h2>
<table><tr><th>Channel</th><th>Samples</th><th>Min</th><th>Max</th>
<th>Mean</th><th>Std dev</th></tr>{''.join(rows)}</table>
<h2>Charts</h2>{''.join(charts)}
<h2>Alerts</h2>
<table><tr><th>Time</th><th>Channel</th><th>Severity</th><th>Kind</th>
<th>Message</th></tr>{alert_rows}</table>
</body></html>
"""


def write_report(readings: list[Reading], alerts: list[Alert],
                 path: str | Path, title: str = "SerialSathi session report") -> Path:
    path = Path(path)
    path.write_text(build_report_html(readings, alerts, title), encoding="utf-8")
    return path
