"""The program's web page and HTTP API, for the phone, a browser or Hubitat."""

from __future__ import annotations

from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse

from . import __version__
from .icons import ICONS

PAGE = """<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>ledwall</title>
<style>
 body{font-family:system-ui,sans-serif;max-width:32rem;margin:2rem auto;padding:0 1rem}
 button{font-size:1rem;padding:.6rem 1rem;margin:.25rem .25rem .25rem 0}
 pre{background:#f3f3f3;padding:.75rem;overflow:auto}
</style></head><body>
<h1>ledwall</h1>
<p>
 <button onclick="post('/api/qr')">Show guest Wi-Fi QR</button>
 <button onclick="post('/api/qr/hide')">Hide QR</button>
 <button onclick="post('/api/next')">Next photo</button>
 <button onclick="post('/api/pause')">Pause</button>
 <button onclick="post('/api/resume')">Resume</button>
</p>
<p>
 <button onclick="post('/api/mode/photos')">Photos</button>
 <button onclick="post('/api/mode/animations')">Animations</button>
 <button onclick="post('/api/mode/off')">Off</button>
 <button onclick="post('/api/mode/auto')">Back to schedule</button>
 <button onclick="post('/api/alert?icon=doorbell')">Test alert</button>
</p>
<pre id="status">loading...</pre>
<script>
async function refresh(){
  const r = await fetch('/api/status');
  document.getElementById('status').textContent = JSON.stringify(await r.json(), null, 2);
}
async function post(path){ await fetch(path, {method:'POST'}); refresh(); }
refresh(); setInterval(refresh, 3000);
</script>
</body></html>"""


def create_app(panels: dict) -> FastAPI:
    app = FastAPI(title="ledwall", version=__version__)

    def pick(panel: str | None) -> list:
        if panel is None:
            return list(panels.values())
        if panel not in panels:
            raise HTTPException(404, f"no panel named {panel!r}")
        return [panels[panel]]

    def report(selected: list) -> dict:
        return {"panels": [p.status() for p in selected]}

    @app.get("/", response_class=HTMLResponse)
    def page() -> str:
        return PAGE

    @app.get("/healthz")
    def healthz() -> dict:
        return {"ok": True, "version": __version__}

    @app.get("/api/status")
    def status(panel: str | None = None) -> dict:
        return report(pick(panel))

    @app.post("/api/qr")
    def show_qr(seconds: float | None = None, panel: str | None = None) -> dict:
        if seconds is not None and not 1 <= seconds <= 3600:
            raise HTTPException(422, "seconds must be between 1 and 3600")
        selected = pick(panel)
        for p in selected:
            p.show_qr(seconds)
        return report(selected)

    @app.post("/api/qr/hide")
    def hide_qr(panel: str | None = None) -> dict:
        selected = pick(panel)
        for p in selected:
            p.hide_qr()
        return report(selected)

    @app.post("/api/alert")
    def alert(icon: str = "info", seconds: float | None = None, panel: str | None = None) -> dict:
        if icon not in ICONS:
            raise HTTPException(422, f"icon must be one of {', '.join(ICONS)}")
        if seconds is not None and not 1 <= seconds <= 3600:
            raise HTTPException(422, "seconds must be between 1 and 3600")
        selected = pick(panel)
        for p in selected:
            p.show_alert(icon, seconds)
        return report(selected)

    @app.post("/api/mode/{mode}")
    def set_mode(mode: Literal["photos", "animations", "off", "auto"], panel: str | None = None) -> dict:
        selected = pick(panel)
        for p in selected:
            p.set_manual(mode)
        return report(selected)

    @app.post("/api/next")
    def next_photo(panel: str | None = None) -> dict:
        selected = pick(panel)
        for p in selected:
            p.next_photo()
        return report(selected)

    @app.post("/api/pause")
    def pause(panel: str | None = None) -> dict:
        selected = pick(panel)
        for p in selected:
            p.pause()
        return report(selected)

    @app.post("/api/resume")
    def resume(panel: str | None = None) -> dict:
        selected = pick(panel)
        for p in selected:
            p.resume()
        return report(selected)

    return app
