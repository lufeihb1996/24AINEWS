# -*- coding: utf-8 -*-
"""Upload live_tv/ 24/7 AI Anything-Cinema + poster to active Colab G4 in safe chunks,
start the permanent 720p HD T2VA cinema server + Cloudflare Quick Tunnel, and wait until HLS goes LIVE."""
from __future__ import annotations

import base64
import json
import re
import tarfile
import threading
import time
from io import BytesIO
from pathlib import Path

from colab_cli.common import state
from colab_cli.runtime import ColabRuntime

PROJ_DIR = Path(__file__).resolve().parent
LIVE_DIR = PROJ_DIR / "live_tv"
POSTER_PNG = PROJ_DIR / "assets" / "cinema_poster.png"


def exec_capture(rt: ColabRuntime, code: str, *, timeout: int = 120) -> tuple[str, str]:
    out_parts: list[str] = []
    err_parts: list[str] = []
    for msg in rt.execute_code(code, timeout=timeout):
        ot = msg.get("output_type")
        if ot == "stream":
            txt = msg.get("text", "")
            (err_parts if msg.get("name") == "stderr" else out_parts).append(txt)
        elif ot == "error":
            err_parts.append(
                f"{msg.get('ename')}: {msg.get('evalue')}\n" + "\n".join((msg.get("traceback") or [])[-8:])
            )
        elif ot in ("execute_result", "display_data"):
            txt = (msg.get("data") or {}).get("text/plain")
            if txt:
                out_parts.append(txt + "\n")
    return "".join(out_parts), "".join(err_parts)


def build_bundle_b64() -> str:
    buf = BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tf:
        for py_file in sorted(LIVE_DIR.glob("*.py")):
            tf.add(py_file, arcname=py_file.name)
        html_file = LIVE_DIR / "web" / "index.html"
        tf.add(html_file, arcname="web/index.html")
        if POSTER_PNG.is_file():
            tf.add(POSTER_PNG, arcname="cinema_poster.png")
    return base64.b64encode(buf.getvalue()).decode("ascii")


def main() -> None:
    assignments = state.client.list_assignments()
    if not assignments:
        raise RuntimeError("No active Colab GPU instance found.")
    target = next((a for a in assignments if a.accelerator.value == "G4"), assignments[0])
    ep = target.endpoint
    print(f"Deploying 24/7 Live AI Anything-Cinema to {ep} ({target.accelerator.value})...", flush=True)

    stop_ka = threading.Event()

    def _ka() -> None:
        while not stop_ka.wait(25.0):
            try:
                state.client.keep_alive_assignment(ep)
            except Exception:
                pass

    threading.Thread(target=_ka, daemon=True).start()

    bundle_b64 = build_bundle_b64()
    chunk_size = 220_000
    chunks = [bundle_b64[i : i + chunk_size] for i in range(0, len(bundle_b64), chunk_size)]

    rt = ColabRuntime(target.runtime_proxy_info.url, target.runtime_proxy_info.token)
    try:
        # 1. Upload tar.gz bundle in safe 220KB WebSocket chunks & extract cleanly
        exec_capture(rt, "from pathlib import Path; Path('/tmp/cinema_bundle.b64').write_text('')", timeout=30)
        for idx, ch in enumerate(chunks):
            code_c = (
                "with open('/tmp/cinema_bundle.b64', 'a', encoding='ascii') as fp:\n"
                f"    fp.write({ch!r})\n"
                f"print('CHUNK_OK_{idx + 1}_{len(chunks)}')\n"
            )
            oc, ec = exec_capture(rt, code_c, timeout=45)
            if f"CHUNK_OK_{idx + 1}_" not in oc:
                raise RuntimeError(f"Chunk upload failed at {idx + 1}: {ec}")

        unpack_code = """
import base64, tarfile
from io import BytesIO
from pathlib import Path
base = Path('/content/pi_h3_live')
base.mkdir(parents=True, exist_ok=True)
raw = base64.b64decode(Path('/tmp/cinema_bundle.b64').read_text(encoding='ascii'))
with tarfile.open(fileobj=BytesIO(raw), mode='r:gz') as tf:
    names = tf.getnames()
    tf.extractall(base)
print('EXTRACTED_FILES:', names, flush=True)
"""
        o, e = exec_capture(rt, unpack_code, timeout=60)
        print(o.strip(), flush=True)
        if "EXTRACTED_FILES:" not in o:
            raise RuntimeError(f"Extraction failed: {e}")

        # 2. Ensure cloudflared, restart uvicorn cleanly, reuse existing cloudflared tunnel if alive
        launch_code = r"""
import os, re, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

cf_bin = shutil.which("cloudflared") or "/usr/local/bin/cloudflared"
if not Path(cf_bin).exists():
    print("Downloading cloudflared...", flush=True)
    urllib.request.urlretrieve(
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
        cf_bin,
    )
    os.chmod(cf_bin, 0o755)
print("CLOUDFLARED:", cf_bin, flush=True)

subprocess.run("pkill -f 'uvicorn server:app' || true", shell=True)
time.sleep(1.5)

base = Path("/content/pi_h3_live")
named_cf = subprocess.run(
    "pgrep -f 'cloudflared.*--token'", shell=True, capture_output=True, text=True
)
use_named = named_cf.returncode == 0 and bool(named_cf.stdout.strip())
port = os.getenv("PI_H3_PORT", "8188" if use_named else "8765")

env = os.environ.copy()
env["PYTHONUNBUFFERED"] = "1"
env["PI_H3_LIVE_DIR"] = str(base)
env["PI_H3_ANCHOR"] = str(base / "cinema_poster.png")
env["PI_H3_MODE"] = "all"

with open(base / "server.log", "w", encoding="utf-8") as fp:
    p_srv = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "server:app", "--host", "0.0.0.0", "--port", port, "--log-level", "warning"],
        cwd=str(base),
        env=env,
        stdout=fp,
        stderr=subprocess.STDOUT,
        start_new_session=True,
    )

if use_named:
    cf_pid = int(named_cf.stdout.strip().splitlines()[0])
    print(f"REUSING ACTIVE NAMED CLOUDFLARED PID={cf_pid} (PORT={port})", flush=True)
    print(f"SERVER_PID={p_srv.pid} CF_PID={cf_pid} PORT={port}", flush=True)
    print("TUNNEL_URL: NAMED_TUNNEL_ACTIVE", flush=True)
else:
    cf_alive = subprocess.run(
        f"pgrep -f 'cloudflared tunnel --no-autoupdate --protocol http2 --url http://127.0.0.1:{port}'",
        shell=True,
        capture_output=True,
        text=True,
    )
    if cf_alive.returncode == 0 and cf_alive.stdout.strip():
        cf_pid = int(cf_alive.stdout.strip().splitlines()[0])
        print(f"REUSING EXISTING CLOUDFLARED PID={cf_pid}", flush=True)
    else:
        with open(base / "tunnel.log", "w", encoding="utf-8") as fp:
            p_cf = subprocess.Popen(
                [cf_bin, "tunnel", "--no-autoupdate", "--protocol", "http2", "--url", f"http://127.0.0.1:{port}"],
                cwd=str(base),
                stdout=fp,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        cf_pid = p_cf.pid

    print(f"SERVER_PID={p_srv.pid} CF_PID={cf_pid} PORT={port}", flush=True)

    cf_url = ""
    for _ in range(25):
        time.sleep(1.0)
        tlog = base / "tunnel.log"
        if tlog.exists():
            txt = tlog.read_text(encoding="utf-8", errors="ignore")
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

        m_port = re.search(r"PORT=(\d+)", o2)
        remote_port = m_port.group(1) if m_port else "8765"

        # 3. Poll /api/status on localhost until LIVE (initial cinema shots rendered & live.m3u8 active!)
        t0 = time.time()
        last_phase = ""
        while True:
            time.sleep(10)
            check_code = f"""
import json, urllib.request
from pathlib import Path
try:
    with urllib.request.urlopen("http://127.0.0.1:{remote_port}/api/status", timeout=8) as r:
        st = json.loads(r.read().decode("utf-8"))
    print("STATUS_JSON:" + json.dumps({{
        "live": st["live"],
        "buf": st["ready_clips"],
        "aired": st["total_aired"],
        "phase": st["phase"],
        "mode": st["mode"],
        "viewers": st["viewers"],
        "on_air": st["on_air"]["line"] if st.get("on_air") else "",
    }}, ensure_ascii=False))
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
                    f"buf={st['buf']} aired={st['aired']} | {st['on_air'][:36]}"
                )
                if line != last_phase:
                    print(line, flush=True)
                    last_phase = line
                if st["phase"] == "error":
                    raise RuntimeError("Remote cinema worker entered error phase")
                if st["phase"] == "live" and st["aired"] >= 1:
                    verify_code = f"""
import urllib.request
with urllib.request.urlopen("http://127.0.0.1:{remote_port}/hls/live.m3u8", timeout=8) as r:
    print("M3U8_STATUS:", r.status)
    print(r.read().decode("utf-8"))
"""
                    ov, _ = exec_capture(rt, verify_code, timeout=30)
                    print(ov.strip(), flush=True)
                    print("LIVE_CINEMA_READY!", flush=True)
                    break
            else:
                print(oc.strip(), flush=True)
            if time.time() - t0 > 480:
                raise RuntimeError("Timed out waiting for Live AI Cinema to reach LIVE state")
    finally:
        stop_ka.set()
        try:
            rt.stop(shutdown_kernel=True)
        except Exception:
            pass


if __name__ == "__main__":
    main()
