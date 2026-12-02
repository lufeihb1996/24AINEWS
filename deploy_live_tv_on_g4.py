# -*- coding: utf-8 -*-
"""Upload live_tv/ studio + anchor to active Colab G4, install zhconv & cloudflared,
start the permanent 24/7 AI TV server + Cloudflare Quick Tunnel, and wait until HLS goes LIVE."""
from __future__ import annotations

import base64
import json
import re
import sys
import threading
import time
from pathlib import Path

from colab_cli.common import state
from colab_cli.runtime import ColabRuntime

PROJ_DIR = Path(__file__).resolve().parent
LIVE_DIR = PROJ_DIR / "live_tv"
ANCHOR_PNG = PROJ_DIR / "assets" / "anchor_neutral.png"


def exec_capture(rt: ColabRuntime, code: str, *, timeout: int = 120) -> tuple[str, str]:
    out_parts: list[str] = []
    err_parts: list[str] = []
    for msg in rt.execute_code(code, timeout=timeout):
        ot = msg.get("output_type")
        if ot == "stream":
            txt = msg.get("text", "")
            (err_parts if msg.get("name") == "stderr" else out_parts).append(txt)
        elif ot == "error":
            err_parts.append(f"{msg.get('ename')}: {msg.get('evalue')}\n" + "\n".join((msg.get("traceback") or [])[-8:]))
        elif ot in ("execute_result", "display_data"):
            txt = (msg.get("data") or {}).get("text/plain")
            if txt:
                out_parts.append(txt + "\n")
    return "".join(out_parts), "".join(err_parts)


def main() -> None:
    assignments = state.client.list_assignments()
    if not assignments:
        raise RuntimeError("No active Colab GPU instance found.")
    target = next((a for a in assignments if a.accelerator.value == "G4"), assignments[0])
    ep = target.endpoint
    print(f"Deploying 24/7 Live AI TV to {ep} ({target.accelerator.value})...", flush=True)

    stop_ka = threading.Event()

    def _ka() -> None:
        while not stop_ka.wait(25.0):
            try:
                state.client.keep_alive_assignment(ep)
            except Exception:
                pass

    threading.Thread(target=_ka, daemon=True).start()

    files_b64: dict[str, str] = {}
    for rel in ("script_service.py", "qc_gate.py", "hls_streamer.py", "render_worker.py", "server.py", "web/index.html"):
        files_b64[rel] = base64.b64encode((LIVE_DIR / rel).read_bytes()).decode("ascii")
    for aname in ("anchor_neutral.png", "anchor_burgundy.png", "anchor_ivory.png"):
        ap = PROJ_DIR / "assets" / aname
        if ap.is_file():
            files_b64[aname] = base64.b64encode(ap.read_bytes()).decode("ascii")

    rt = ColabRuntime(target.runtime_proxy_info.url, target.runtime_proxy_info.token)
    try:
        # 1. Upload all live_tv files + anchor
        payload_json = json.dumps(files_b64)
        up_code = f"""
import base64, json
from pathlib import Path
base = Path('/content/pi_h3_live')
base.mkdir(parents=True, exist_ok=True)
data = json.loads({payload_json!r})
for rel, b64 in data.items():
    dst = base / rel
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(base64.b64decode(b64))
print('UPLOADED_FILES:', len(data), flush=True)
"""
        o, e = exec_capture(rt, up_code, timeout=90)
        print(o.strip(), flush=True)
        if "UPLOADED_FILES:" not in o:
            raise RuntimeError(f"Upload failed: {e}")

        # 2. Install zhconv + cloudflared, stop any prior server, launch uvicorn + cloudflared
        launch_code = r"""
import os, re, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

# Install zhconv (tiny pure-Python Traditional->Simplified normalizer)
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "zhconv"], check=False)

# Ensure cloudflared binary
cf_bin = shutil.which("cloudflared") or "/usr/local/bin/cloudflared"
if not Path(cf_bin).exists():
    print("Downloading cloudflared...", flush=True)
    urllib.request.urlretrieve(
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
        cf_bin,
    )
    os.chmod(cf_bin, 0o755)
print("CLOUDFLARED:", cf_bin, flush=True)

# Kill any previous live_tv server, but REUSE existing cloudflared tunnel if alive so public URL stays unchanged!
subprocess.run("pkill -f 'uvicorn server:app' || true", shell=True)
time.sleep(1.5)

base = Path("/content/pi_h3_live")
env = os.environ.copy()
env["PYTHONUNBUFFERED"] = "1"
env["PI_H3_LIVE_DIR"] = str(base)
env["PI_H3_ANCHOR"] = str(base / "anchor_neutral.png")
env["PI_H3_MODE"] = "trilingual"

with open(base / "server.log", "w", encoding="utf-8") as fp:
    p_srv = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", "8765", "--log-level", "warning"],
        cwd=str(base),
        env=env,
        stdout=fp,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )

cf_alive = subprocess.run("pgrep -f 'cloudflared tunnel --no-autoupdate --protocol http2 --url http://127.0.0.1:8765'", shell=True, capture_output=True, text=True)
if cf_alive.returncode == 0 and cf_alive.stdout.strip():
    cf_pid = int(cf_alive.stdout.strip().splitlines()[0])
    print(f"REUSING EXISTING CLOUDFLARED PID={cf_pid}", flush=True)
else:
    with open(base / "tunnel.log", "w", encoding="utf-8") as fp:
        p_cf = subprocess.Popen(
            [cf_bin, "tunnel", "--no-autoupdate", "--protocol", "http2", "--url", "http://127.0.0.1:8765"],
            cwd=str(base),
            stdout=fp,
            stderr=subprocess.STDOUT,
            start_new_session=True,
        )
    cf_pid = p_cf.pid

print(f"SERVER_PID={p_srv.pid} CF_PID={cf_pid}", flush=True)

# Wait up to 25s for trycloudflare URL
cf_url = ""
for _ in range(25):
    time.sleep(1.0)
    txt = (base / "tunnel.log").read_text(encoding="utf-8", errors="ignore")
    m = re.search(r"https://[a-z0-9-]+\.trycloudflare\.com", txt)
    if m:
        cf_url = m.group(0)
        break
print("TUNNEL_URL:", cf_url or "PENDING", flush=True)
"""
        o2, e2 = exec_capture(rt, launch_code, timeout=120)
        print(o2.strip(), flush=True)
        if "SERVER_PID=" not in o2:
            raise RuntimeError(f"Launch failed: {e2}")

        # 3. Poll /api/status on localhost:8765 until LIVE (initial 3 clips rendered & live.m3u8 active!)
        t0 = time.time()
        last_phase = ""
        while True:
            time.sleep(10)
            check_code = r"""
import json, urllib.request
from pathlib import Path
try:
    with urllib.request.urlopen("http://127.0.0.1:8765/api/status", timeout=8) as r:
        st = json.loads(r.read().decode("utf-8"))
    print("STATUS_JSON:" + json.dumps({
        "live": st["live"],
        "buf": st["ready_clips"],
        "aired": st["total_aired"],
        "phase": st["phase"],
        "mode": st["mode"],
        "viewers": st["viewers"],
        "on_air": st["on_air"]["line"] if st.get("on_air") else "",
    }, ensure_ascii=False))
except Exception as exc:
    print("STATUS_WAIT:", exc)
    log = Path("/content/pi_h3_live/server.log")
    if log.exists():
        print("LOG_TAIL:", log.read_text(encoding="utf-8", errors="ignore")[-800:])
"""
            oc, _ = exec_capture(rt, check_code, timeout=45)
            m = re.search(r"STATUS_JSON:(\{.*\})", oc)
            if m:
                st = json.loads(m.group(1))
                line = (
                    f"[{time.time()-t0:5.1f}s] phase={st['phase']} mode={st['mode']} live={st['live']} "
                    f"buf={st['buf']} aired={st['aired']} | {st['on_air'][:30]}"
                )
                if line != last_phase:
                    print(line, flush=True)
                    last_phase = line
                if st["phase"] == "error":
                    raise RuntimeError("Remote TV worker entered error phase")
                if st["live"] and st["aired"] >= 2:
                    # Also verify live.m3u8 content
                    verify_code = r"""
import urllib.request
with urllib.request.urlopen("http://127.0.0.1:8765/hls/live.m3u8", timeout=8) as r:
    print("M3U8_STATUS:", r.status)
    print(r.read().decode("utf-8"))
"""
                    ov, _ = exec_capture(rt, verify_code, timeout=30)
                    print(ov.strip(), flush=True)
                    print("LIVE_TV_READY!", flush=True)
                    break
            else:
                print(oc.strip(), flush=True)
            if time.time() - t0 > 480:
                raise RuntimeError("Timed out waiting for Live TV to reach LIVE state")
    finally:
        stop_ka.set()
        try:
            rt.stop(shutdown_kernel=True)
        except Exception:
            pass


if __name__ == "__main__":
    main()
