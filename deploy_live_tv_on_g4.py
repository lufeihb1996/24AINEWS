# -*- coding: utf-8 -*-
"""Full-Auto Colab G4 Deployer for 24/7 Live AI Anything-Cinema:
- Attaches to active Colab G4 (or optionally assigns one with --auto-assign)
- Auto-installs LakonLab[sol] + cu13 + FastAPI on fresh Colab VMs (1s skip when cached)
- Uploads live_tv/ + cinema_poster.png in safe 220KB WebSocket chunks
- Starts permanent 720p HD T2VA Cinema + Cloudflare Tunnel (reuses Named Tunnel on 8188 if active)
- Optional --open-browser and --keep-alive loop for 1-click Windows Desktop usage!
"""
from __future__ import annotations

import argparse
import base64
import json
import re
import tarfile
import threading
import time
import webbrowser
from io import BytesIO
from pathlib import Path

from colab_cli.common import state
from colab_cli.runtime import ColabRuntime

PROJ_DIR = Path(__file__).resolve().parent
LIVE_DIR = PROJ_DIR / "live_tv"
POSTER_PNG = PROJ_DIR / "assets" / "cinema_poster.png"


def exec_capture(
    rt: ColabRuntime, code: str, *, timeout: int = 120, stream_stdout: bool = False
) -> tuple[str, str]:
    out_parts: list[str] = []
    err_parts: list[str] = []
    for msg in rt.execute_code(code, timeout=timeout):
        ot = msg.get("output_type")
        if ot == "stream":
            txt = msg.get("text", "")
            if msg.get("name") == "stderr":
                err_parts.append(txt)
            else:
                out_parts.append(txt)
                if stream_stdout and txt:
                    print(txt, end="", flush=True)
        elif ot == "error":
            err_txt = f"{msg.get('ename')}: {msg.get('evalue')}\n" + "\n".join((msg.get("traceback") or [])[-8:])
            err_parts.append(err_txt)
            if stream_stdout:
                print(err_txt, flush=True)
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


ENSURE_REMOTE_ENV_CODE = r"""
import json, os, re, subprocess, sys, tarfile, urllib.request
from pathlib import Path

subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "torchao"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

probe = subprocess.run(
    [
        sys.executable, "-c",
        "import lakonlab, av, fastapi, uvicorn; "
        "from lakonlab.ops.sol_attn import get_sol_attn_backend; "
        "b = get_sol_attn_backend(); print('SOL_READY:', b); "
        "assert b in ('cute_sm90', 'cute_sm100', 'cute_sm120')"
    ],
    capture_output=True, text=True,
)
if probe.returncode == 0:
    print("ENV_READY_FAST:", probe.stdout.strip(), flush=True)
else:
    print("[1/4] Fresh Colab GPU detected — cloning LakonLab & installing FastAPI/PyAV...", flush=True)
    lakon_dir = Path("/content/LakonLab")
    if not (lakon_dir / ".git").is_dir():
        subprocess.run(["git", "clone", "--depth", "1", "https://github.com/Lakonik/LakonLab.git", str(lakon_dir)], check=True)
    sp = lakon_dir / "setup.py"
    stxt = sp.read_text(encoding="utf-8")
    old_fn = "exec(compile(f.read(), version_file, 'exec'))\n    return locals()['__version__']"
    new_fn = "ns = {}\n        exec(compile(f.read(), version_file, 'exec'), ns)\n    return ns['__version__']"
    if old_fn in stxt:
        sp.write_text(stxt.replace(old_fn, new_fn), encoding="utf-8")

    subprocess.run([
        sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check",
        "setuptools<74", "wheel", "hf-xet", "av", "fastapi", "uvicorn",
    ], check=True)

    if subprocess.run([sys.executable, "-c", "import mmcv"], capture_output=True).returncode != 0:
        print("[2/4] Building mmcv==1.6.1 (Python 3.13 PEP 667 patched)...", flush=True)
        mmcv_dir = Path("/tmp/mmcv_build")
        mmcv_dir.mkdir(parents=True, exist_ok=True)
        tgz = mmcv_dir / "mmcv-1.6.1.tar.gz"
        if not tgz.exists():
            with urllib.request.urlopen("https://pypi.org/pypi/mmcv/1.6.1/json", timeout=30) as resp:
                meta = json.loads(resp.read().decode("utf-8"))
            sdist_url = next(u["url"] for u in meta["urls"] if u["packagetype"] == "sdist")
            urllib.request.urlretrieve(sdist_url, str(tgz))
        src_dir = mmcv_dir / "mmcv-1.6.1"
        if not src_dir.exists():
            with tarfile.open(tgz, "r:gz") as tf:
                tf.extractall(mmcv_dir)
        ms = src_dir / "setup.py"
        mtxt = re.sub(
            r"def get_version\(\):.*?return locals\(\)\['__version__'\]",
            "def get_version():\n    return '1.6.1'",
            ms.read_text(encoding="utf-8"),
            flags=re.S,
        )
        ms.write_text(mtxt, encoding="utf-8")
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-build-isolation", str(src_dir)], check=True)

    print("[3/4] Installing nvidia-cutlass-dsl[cu13] + LakonLab[sol]...", flush=True)
    cuda_ver = subprocess.check_output([sys.executable, "-c", "import torch; print(torch.version.cuda or '')"], text=True).strip()
    pkgs = ["nvidia-cutlass-dsl[cu13]", "-e", f"{lakon_dir}[sol]"] if cuda_ver.startswith("13.") else ["-e", f"{lakon_dir}[sol]"]
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-build-isolation", *pkgs], check=True)
    subprocess.run([sys.executable, "-m", "pip", "uninstall", "-y", "torchao"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    print("[4/4] ENV_INSTALLED_OK", flush=True)
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="1-Click Deploy 24/7 AI Anything-Cinema to Colab G4")
    parser.add_argument("--open-browser", action="store_true", help="Auto-open public URL in default browser when LIVE")
    parser.add_argument("--keep-alive", action="store_true", help="Keep terminal running with 25s Colab heartbeat after LIVE")
    parser.add_argument("--public-url", default="", help="Optional fixed public URL label when Named Tunnel is active")
    args = parser.parse_args()
    local_cf_token = __import__("os").getenv("CF_TUNNEL_TOKEN", "").strip()

    assignments = state.client.list_assignments()
    if not assignments:
        raise RuntimeError(
            "未检测到已连接的 Colab GPU 实例！请先在浏览器打开 Google Colab 右上角连接 G4 GPU，再双击本脚本。"
        )
    target = next((a for a in assignments if a.accelerator.value == "G4"), assignments[0])
    ep = target.endpoint
    print(f"🎬 正在部署 24/7 AI 万物实时影院 -> {ep} ({target.accelerator.value})...", flush=True)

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

    live_public_url = ""
    rt = ColabRuntime(target.runtime_proxy_info.url, target.runtime_proxy_info.token)
    try:
        # 0. Auto-install LakonLab[sol] + FastAPI if this is a brand-new fresh Colab VM (1s skip if ready)
        o_env, e_env = exec_capture(rt, ENSURE_REMOTE_ENV_CODE, timeout=900, stream_stdout=True)
        if "ENV_READY_FAST:" not in o_env and "ENV_INSTALLED_OK" not in o_env:
            raise RuntimeError(f"Remote environment setup failed:\n{e_env}")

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

        # 2. Ensure cloudflared, restart uvicorn cleanly, reuse Named Tunnel on 8188 or start Quick Tunnel on 8765
        launch_code = f"""
import os, re, shutil, subprocess, sys, time, urllib.request
from pathlib import Path

cf_tok = {local_cf_token!r}
cf_bin = shutil.which("cloudflared") or "/usr/local/bin/cloudflared"
if not Path(cf_bin).exists():
    print("Downloading cloudflared...", flush=True)
    urllib.request.urlretrieve(
        "https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-linux-amd64",
        cf_bin,
    )
    os.chmod(cf_bin, 0o755)
print("CLOUDFLARED:", cf_bin, flush=True)

subprocess.run("pkill -f '_bridge_8188.py' || true", shell=True)
subprocess.run("pkill -f 'uvicorn server:app' || true", shell=True)
time.sleep(1.5)

base = Path("/content/pi_h3_live")
named_cf = subprocess.run(
    "pgrep -f '[c]loudflared.*--token'", shell=True, capture_output=True, text=True
)
use_named = (named_cf.returncode == 0 and bool(named_cf.stdout.strip())) or bool(cf_tok)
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
    if named_cf.returncode == 0 and named_cf.stdout.strip():
        cf_pid = int(named_cf.stdout.strip().splitlines()[0])
        print(f"REUSING ACTIVE NAMED CLOUDFLARED PID={{cf_pid}} (PORT={{port}})", flush=True)
    else:
        with open(base / "tunnel.log", "w", encoding="utf-8") as fp:
            p_cf = subprocess.Popen(
                [cf_bin, "tunnel", "--no-autoupdate", "--protocol", "http2", "run", "--token", cf_tok],
                cwd=str(base),
                stdout=fp,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        cf_pid = p_cf.pid
    print(f"SERVER_PID={{p_srv.pid}} CF_PID={{cf_pid}} PORT={{port}}", flush=True)
    print("TUNNEL_URL: NAMED_TUNNEL_ACTIVE", flush=True)
else:
    cf_alive = subprocess.run(
        f"pgrep -f 'cloudflared tunnel --no-autoupdate --protocol http2 --url http://127.0.0.1:{{port}}'",
        shell=True,
        capture_output=True,
        text=True,
    )
    if cf_alive.returncode == 0 and cf_alive.stdout.strip():
        cf_pid = int(cf_alive.stdout.strip().splitlines()[0])
        print(f"REUSING EXISTING CLOUDFLARED PID={{cf_pid}}", flush=True)
    else:
        with open(base / "tunnel.log", "w", encoding="utf-8") as fp:
            p_cf = subprocess.Popen(
                [cf_bin, "tunnel", "--no-autoupdate", "--protocol", "http2", "--url", f"http://127.0.0.1:{{port}}"],
                cwd=str(base),
                stdout=fp,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        cf_pid = p_cf.pid

    print(f"SERVER_PID={{p_srv.pid}} CF_PID={{cf_pid}} PORT={{port}}", flush=True)

    cf_url = ""
    for _ in range(25):
        time.sleep(1.0)
        tlog = base / "tunnel.log"
        if tlog.exists():
            txt = tlog.read_text(encoding="utf-8", errors="ignore")
            m = re.search(r"https://[a-z0-9-]+\\.trycloudflare\\.com", txt)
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
        m_url = re.search(r"TUNNEL_URL:\s*(\S+)", o2)
        raw_url = m_url.group(1) if m_url else ""
        if raw_url == "NAMED_TUNNEL_ACTIVE":
            live_public_url = args.public_url or "(你的固定域名隧道已生效)"
        elif raw_url.startswith("https://"):
            live_public_url = raw_url

        # 3. Poll /api/status on localhost until LIVE (initial cinema shots rendered & live.m3u8 active!)
        print("⏳ 正在加载模型并渲染首幕 720p HD 电影镜头（首次冷下载约 4~5 分钟，热缓存约 1~2 分钟）...", flush=True)
        t0 = time.time()
        last_phase = ""
        while True:
            time.sleep(10)
            check_code = f"""
import json, re, urllib.request
from pathlib import Path
tlog = Path("/content/pi_h3_live/tunnel.log")
t_url = ""
if tlog.exists():
    m = re.search(r"https://[a-z0-9-]+\\.trycloudflare\\.com", tlog.read_text(encoding="utf-8", errors="ignore"))
    if m:
        t_url = m.group(0)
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
        "t_url": t_url,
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
                if not live_public_url and st.get("t_url"):
                    live_public_url = st["t_url"]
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
                    print(f"\n🎉 LIVE_CINEMA_READY! 直播地址：{live_public_url}", flush=True)
                    break
            else:
                print(oc.strip(), flush=True)
            if time.time() - t0 > 720:
                raise RuntimeError("Timed out waiting for Live AI Cinema to reach LIVE state")
    finally:
        try:
            rt.stop(shutdown_kernel=True)
        except Exception:
            pass
        if not args.keep_alive:
            stop_ka.set()

    if args.open_browser and live_public_url.startswith("https://"):
        try:
            webbrowser.open(live_public_url)
        except Exception:
            pass

    if args.keep_alive:
        print(
            f"\n💓 本地防掉线保活守护运行中（每 25 秒向 Colab {ep} 发送心跳，关掉本窗口前不会超时掉线）...\n"
            f"👉 随时打开观看/点播：{live_public_url}\n"
            "   按 Ctrl+C 可退出本地保活窗口（远端直播仍会继续运行）。",
            flush=True,
        )
        try:
            while True:
                time.sleep(60)
        except KeyboardInterrupt:
            stop_ka.set()
            print("\n已退出本地保活窗口。", flush=True)


if __name__ == "__main__":
    main()
