# -*- coding: utf-8 -*-
"""FastAPI Live 24/7 AI Anything-Cinema Control Plane + 720p HD HLS Stream Server."""
from __future__ import annotations

import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from pydantic import BaseModel

from hls_streamer import HLSStreamer
from render_worker import RenderWorker
from script_service import ScriptService

PROJ_DIR = Path(__file__).resolve().parents[1]
BASE_DIR = Path(os.getenv("PI_H3_LIVE_DIR", "/content/pi_h3_live"))
WEB_DIR = Path(__file__).resolve().parent / "web"
HLS_DIR = BASE_DIR / "hls"
_default_poster = (
    BASE_DIR / "cinema_poster.png"
    if (BASE_DIR / "cinema_poster.png").is_file()
    else PROJ_DIR / "assets" / "cinema_poster.png"
)
ANCHOR_PATH = Path(os.getenv("PI_H3_ANCHOR", str(_default_poster)))
DEFAULT_MODE = os.getenv("PI_H3_MODE", "all")

script_svc = ScriptService(mode=DEFAULT_MODE)
streamer = HLSStreamer(
    hls_dir=HLS_DIR,
    anchor_path=ANCHOR_PATH,
    startup_buffer_clips=2,
    window_size=14,
    max_ready_buffer=5,
)
worker = RenderWorker(
    anchor_path=ANCHOR_PATH,
    script_svc=script_svc,
    streamer=streamer,
    num_steps=2,
    enable_aot=True,
)

_viewers_lock = threading.Lock()
_active_viewers: dict[str, float] = {}
_last_inject_ip: dict[str, float] = {}


def _touch_viewer(viewer_key: str) -> int:
    now = time.time()
    with _viewers_lock:
        _active_viewers[viewer_key] = now
        stale = [k for k, ts in _active_viewers.items() if now - ts > 30.0]
        for k in stale:
            del _active_viewers[k]
        return max(1, len(_active_viewers))


@asynccontextmanager
async def lifespan(_app: FastAPI):
    # Start immediate 720p HD studio slate playout on t=0s so hot reloads NEVER drop HLS stream!
    streamer.start_playout_loop(immediate=True)
    worker.start()
    yield
    worker.stop()
    streamer.stop()


app = FastAPI(title="24/7 Live AI Anything-Cinema", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class InjectRequest(BaseModel):
    text: str
    lang: str = "auto"
    category: str = "🎬 观众导演"
    style: str = "cinema"


class ModeRequest(BaseModel):
    mode: str


class AnchorRequest(BaseModel):
    anchor: str


@app.get("/", response_class=HTMLResponse)
def index():
    html_path = WEB_DIR / "index.html"
    return HTMLResponse(
        content=html_path.read_text(encoding="utf-8"),
        headers={"Cache-Control": "no-store"},
    )


@app.get("/api/poster")
def api_poster():
    _, _, _, p = worker.get_active_anchor()
    if not p.is_file():
        raise HTTPException(status_code=404, detail="Poster missing")
    return FileResponse(p, media_type="image/png", headers={"Cache-Control": "no-cache"})


@app.get("/hls/{filename}")
def serve_hls(filename: str):
    if "/" in filename or "\\" in filename or ".." in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    fp = HLS_DIR / filename
    if not fp.is_file():
        raise HTTPException(status_code=404, detail="Stream segment not ready")
    if filename.endswith(".m3u8"):
        return FileResponse(
            fp,
            media_type="application/vnd.apple.mpegurl",
            headers={"Cache-Control": "no-cache, no-store, must-revalidate", "Access-Control-Allow-Origin": "*"},
        )
    return FileResponse(
        fp,
        media_type="video/mp2t",
        headers={"Cache-Control": "public, max-age=60", "Access-Control-Allow-Origin": "*"},
    )


@app.get("/api/status")
def api_status(request: Request, vid: str = ""):
    client_ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "anon")
    v_key = vid[:24] if vid else client_ip
    viewers = _touch_viewer(v_key)

    on_air = streamer.current_on_air
    clean_on_air = None
    if on_air:
        clean_on_air = {
            "seq": on_air["seq"],
            "lang": on_air["lang"],
            "line": on_air["line"],
            "category": on_air["category"],
            "breaking": on_air["breaking"],
            "is_slate": on_air["is_slate"],
        }

    clean_recent = [
        {
            "seq": r["seq"],
            "lang": r["lang"],
            "line": r["line"],
            "category": r["category"],
            "breaking": r["breaking"],
            "is_slate": r["is_slate"],
            "ts": r["ts"],
        }
        for r in list(streamer.recent_aired)[:14]
        if not r.get("is_slate")
    ]

    cur = worker.currently_rendering
    clean_cur = (
        {"lang": cur["lang"], "line": cur["line"], "category": cur["category"], "breaking": cur["breaking"]}
        if cur
        else None
    )

    return JSONResponse(
        {
            "live": streamer.is_live(),
            "phase": worker.phase,
            "mode": script_svc.mode,
            "anchor": worker.active_anchor_id,
            "viewers": viewers,
            "ready_clips": streamer.ready_count(),
            "total_aired": streamer.total_aired,
            "on_air": clean_on_air,
            "preparing": clean_cur,
            "ticker": script_svc.ticker_headlines,
            "upcoming": script_svc.peek_upcoming(10),
            "recent": clean_recent,
        },
        headers={"Cache-Control": "no-store"},
    )


@app.post("/api/inject")
def api_inject(req: InjectRequest, request: Request):
    client_ip = request.headers.get("cf-connecting-ip") or (request.client.host if request.client else "anon")
    now = time.time()
    with _viewers_lock:
        last_ts = _last_inject_ip.get(client_ip, 0.0)
        if now - last_ts < 5.0:
            raise HTTPException(status_code=429, detail="发得太快啦，请稍等 5 秒后再点播下一句")
        _last_inject_ip[client_ip] = now

    text = (req.text or "").strip()
    if not text:
        raise HTTPException(status_code=400, detail="请先写下你想看的画面或提示词")
    if len(text) > 2000:
        raise HTTPException(status_code=400, detail="单次提示词请控制在 2000 字以内")

    items = script_svc.inject_breaking(
        text, lang=req.lang, category=req.category or "🎬 观众导演", style=req.style or "cinema"
    )
    if not items:
        raise HTTPException(status_code=400, detail="请输入你想生成的画面描述")

    # Immediately discard pre-encoded & buffered built-in curated scenes so the latest-5 reverse loop takes over now!
    worker.clear_pre_encoded()
    streamer.purge_for_viewer_prompt()

    ahead_breaking = max(0, script_svc.breaking_count() - len(items))
    # Fast-path: ~2s current GPU clip + 4.0s render + 0.25s encode + ~3.5s 2.58s-chunk live edge = ~9-10s!
    eta = round(9.5 + ahead_breaking * 5.2, 0)
    return {
        "ok": True,
        "count": len(items),
        "segments": [{"id": it.item_id, "lang": it.lang, "line": it.line} for it in items],
        "eta_seconds": int(eta),
    }


@app.post("/api/mode")
def api_mode(req: ModeRequest):
    try:
        mode = script_svc.set_mode(req.mode)
        worker.clear_pre_encoded()
        return {"ok": True, "mode": mode}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/anchor")
def api_anchor(req: AnchorRequest):
    try:
        aid = worker.set_anchor(req.anchor)
        return {"ok": True, "anchor": aid}
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc))


@app.post("/api/refresh_rss")
def api_refresh_rss():
    added = script_svc.refresh_rss()
    return {"ok": True, "added": added}
