"""Live dashboard: stdlib HTTP server + Server-Sent Events, no CDN assets."""
from __future__ import annotations

import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, urlparse

from .anomaly import AnomalyConfig, AnomalyEngine
from .config import default_config
from .models import Reading
from .simulator import SensorSimulator, SimulatorConfig, default_faults

PAGE = """<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><title>SerialSathi live dashboard</title>
<style>body{font-family:system-ui,sans-serif;margin:1.5rem;background:#0b1220;color:#e5e7eb}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(320px,1fr));gap:1rem}
.card{background:#111827;border:1px solid #1f2937;border-radius:10px;padding:1rem}
canvas{width:100%;height:120px}.warn{color:#fbbf24}.crit{color:#f87171}
#alerts{max-height:220px;overflow:auto;font-size:.9rem}</style></head>
<body><h1>SerialSathi live dashboard</h1>
<p id="status">Connecting… (demo mode uses simulated data)</p>
<div class="grid" id="charts"></div>
<h2>Alerts</h2><div class="card" id="alerts"></div>
<script>
const series={}, cards={};
function ensure(name){
  if(cards[name]) return;
  const div=document.createElement('div'); div.className='card';
  div.innerHTML='<h3>'+name+' <span></span></h3><canvas width="640" height="240"></canvas>';
  document.getElementById('charts').appendChild(div);
  cards[name]={label:div.querySelector('span'),ctx:div.querySelector('canvas').getContext('2d')};
  series[name]=[];
}
function draw(name){
  const {ctx}=cards[name], data=series[name];
  ctx.clearRect(0,0,640,240); if(data.length<2) return;
  const lo=Math.min(...data), hi=Math.max(...data), span=(hi-lo)||1;
  ctx.beginPath(); ctx.strokeStyle='#38bdf8'; ctx.lineWidth=2;
  data.forEach((v,i)=>{const x=i/(data.length-1)*630+5,
    y=230-(v-lo)/span*220; i?ctx.lineTo(x,y):ctx.moveTo(x,y);});
  ctx.stroke();
}
const source=new EventSource('/events');
source.onmessage=(event)=>{
  const msg=JSON.parse(event.data);
  document.getElementById('status').textContent=
    'Live · sample '+msg.index+' · source: '+msg.reading.source;
  for(const [name,value] of Object.entries(msg.reading.channels)){
    ensure(name); series[name].push(value);
    if(series[name].length>120) series[name].shift();
    cards[name].label.textContent='= '+value; draw(name);
  }
  for(const a of msg.alerts){
    const line=document.createElement('div');
    line.className=a.severity==='critical'?'crit':'warn';
    line.textContent='['+a.severity+'] '+a.message;
    document.getElementById('alerts').prepend(line);
  }
};
</script></body></html>
"""


class DashboardState:
    """Produces simulator readings + alerts for SSE clients."""

    def __init__(self, seed: int = 42, config: AnomalyConfig | None = None,
                 interval: float = 0.5) -> None:
        self.simulator = SensorSimulator(
            SimulatorConfig(seed=seed, faults=default_faults()))
        self.engine = AnomalyEngine(config or default_config())
        self.interval = interval
        self.index = 0
        self._lock = threading.Lock()

    def next_event(self) -> dict:
        with self._lock:
            reading = self.simulator.sample(self.index)
            alerts = self.engine.process(reading)
            event = {"index": self.index, "reading": reading.to_dict(),
                     "alerts": [a.to_dict() for a in alerts]}
            self.index += 1
            return event


def make_server(host: str = "127.0.0.1", port: int = 8765,
                state: DashboardState | None = None) -> ThreadingHTTPServer:
    state = state or DashboardState()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep CLI output clean
            pass

        def do_GET(self):  # noqa: N802 (stdlib naming)
            parsed = urlparse(self.path)
            if parsed.path == "/":
                body = PAGE.encode()
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif parsed.path == "/api/stats":
                body = json.dumps({"samples_sent": state.index,
                                   "source": "simulator"}).encode()
                self.send_response(200)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)
            elif parsed.path == "/events":
                params = parse_qs(parsed.query)
                max_events = int(params.get("max", ["0"])[0]) or None
                self.send_response(200)
                self.send_header("Content-Type", "text/event-stream")
                self.send_header("Cache-Control", "no-cache")
                self.end_headers()
                sent = 0
                try:
                    while max_events is None or sent < max_events:
                        payload = json.dumps(state.next_event())
                        self.wfile.write(f"data: {payload}\n\n".encode())
                        self.wfile.flush()
                        sent += 1
                        if max_events is None or sent < max_events:
                            time.sleep(state.interval)
                except (BrokenPipeError, ConnectionResetError):
                    pass
            else:
                self.send_error(404)

    server = ThreadingHTTPServer((host, port), Handler)
    server.daemon_threads = True
    return server


def serve(host: str = "127.0.0.1", port: int = 8765, seed: int = 42) -> None:
    server = make_server(host, port, DashboardState(seed=seed))
    print(f"SerialSathi dashboard (simulated demo data): http://{host}:{port}/")
    print("Press Ctrl+C to stop.")
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
