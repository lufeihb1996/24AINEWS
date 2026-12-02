# -*- coding: utf-8 -*-
"""Upload anchor + milestone1_benchmark.py to an active Colab G4, install LakonLab[sol]+cu13+faster-whisper,
run the full Milestone 1 benchmark (10 slices: 5 ZH + 5 EN), and pull outputs + report back to Windows."""
from __future__ import annotations

import base64
import re
import sys
import threading
import time
from pathlib import Path

from colab_cli.common import state
from colab_cli.runtime import ColabRuntime

PROJ_DIR = Path(__file__).resolve().parent
BENCH_SCRIPT = PROJ_DIR / "milestone1_benchmark.py"
ANCHOR_PNG = PROJ_DIR / "assets" / "anchor_neutral.png"
LOCAL_OUT = PROJ_DIR / "outputs"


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
        raise RuntimeError("No active Colab GPU instance found. Please connect a G4 in Chrome Colab first.")
    target = next((a for a in assignments if a.accelerator.value == "G4"), assignments[0])
    ep = target.endpoint
    print(f"Attaching to active Colab instance: {ep} ({target.accelerator.value})", flush=True)

    bench_b64 = base64.b64encode(BENCH_SCRIPT.read_bytes()).decode("ascii")
    anchor_b64 = base64.b64encode(ANCHOR_PNG.read_bytes()).decode("ascii")

    # Background keep-alive thread (independent of long RPC / download calls)
    stop_ka = threading.Event()

    def _ka_worker() -> None:
        while not stop_ka.wait(25.0):
            try:
                state.client.keep_alive_assignment(ep)
            except Exception as exc:
                print(f"[keepalive warn] {exc}", flush=True)

    ka_thread = threading.Thread(target=_ka_worker, daemon=True)
    ka_thread.start()

    def _open_runtime():
        fresh = state.client.list_assignments()
        t = next((a for a in fresh if a.endpoint == ep), None)
        if t is None:
            raise RuntimeError(f"Colab runtime {ep} disappeared from list_assignments()!")
        return ColabRuntime(t.runtime_proxy_info.url, t.runtime_proxy_info.token)

    rt = ColabRuntime(target.runtime_proxy_info.url, target.runtime_proxy_info.token)
    attach_pid = int(sys.argv[2]) if len(sys.argv) >= 3 and sys.argv[1] == "--attach" else None
    try:
        if attach_pid is not None:
            run_pid = attach_pid
            print(f"Re-attaching to already-running remote PID: {run_pid}", flush=True)
        else:
            # 1. Upload benchmark script + 832x480 anchor image
            up_code = (
                "import base64, pathlib\n"
                "base = pathlib.Path('/content/pi_h3_m1')\n"
                "base.mkdir(parents=True, exist_ok=True)\n"
                f"(base / 'milestone1_benchmark.py').write_bytes(base64.b64decode({bench_b64!r}))\n"
                f"(base / 'anchor_neutral.png').write_bytes(base64.b64decode({anchor_b64!r}))\n"
                "print('UPLOAD_OK', (base / 'anchor_neutral.png').stat().st_size, flush=True)\n"
            )
            o, e = exec_capture(rt, up_code, timeout=60)
            print(o.strip(), flush=True)
            if e.strip() and "UPLOAD_OK" not in o:
                raise RuntimeError(f"Upload error: {e}")

            # 2. Launch installer + benchmark in background subprocess (streams to /content/pi_h3_m1/run.log)
            runner = r'''
import os, subprocess, sys
from pathlib import Path

runner_sh = """#!/usr/bin/env bash
set -euo pipefail
export PYTHONUNBUFFERED=1
export HF_XET_HIGH_PERFORMANCE=1
export HF_XET_CHUNK_CACHE_SIZE_BYTES=0
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True

echo "=== [1/3] Hardware & Disk Check ==="
nvidia-smi --query-gpu=name,compute_cap,memory.total --format=csv
df -h / /content
python3 -c "import sys, torch; print('Python:', sys.version.split()[0], 'Torch:', torch.__version__, 'CUDA:', torch.version.cuda)"

echo "=== [2/3] Verify / Install LakonLab[sol] + CUDA 13 CuTe DSL + faster-whisper ==="
pip uninstall -y torchao >/dev/null 2>&1 || true
if python3 -c "import lakonlab, faster_whisper, av; from lakonlab.ops.sol_attn import get_sol_attn_backend; assert get_sol_attn_backend() in ('cute_sm90','cute_sm100','cute_sm120')" 2>/dev/null; then
  echo "LakonLab[sol] + CuTe Sol-Attn + faster-whisper already installed & verified!"
else
  if [ ! -d /content/LakonLab/.git ]; then
    git clone --depth 1 https://github.com/Lakonik/LakonLab.git /content/LakonLab
  fi
  python3 - <<'PYPATCH'
import json, re, subprocess, sys, tarfile, urllib.request
from pathlib import Path
sp = Path("/content/LakonLab/setup.py")
txt = sp.read_text(encoding="utf-8")
txt = txt.replace(
    "exec(compile(f.read(), version_file, 'exec'))\n    return locals()['__version__']",
    "ns = {}\n        exec(compile(f.read(), version_file, 'exec'), ns)\n    return ns['__version__']",
)
sp.write_text(txt, encoding="utf-8")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "setuptools<74", "wheel", "hf-xet", "av", "faster-whisper"], check=True)
mmcv_dir = Path("/tmp/mmcv_build"); mmcv_dir.mkdir(parents=True, exist_ok=True)
tgz = mmcv_dir / "mmcv-1.6.1.tar.gz"
if not tgz.exists():
    with urllib.request.urlopen("https://pypi.org/pypi/mmcv/1.6.1/json", timeout=30) as resp:
        meta = json.loads(resp.read().decode("utf-8"))
    urllib.request.urlretrieve(next(u["url"] for u in meta["urls"] if u["packagetype"] == "sdist"), str(tgz))
src_dir = mmcv_dir / "mmcv-1.6.1"
if not src_dir.exists():
    with tarfile.open(tgz, "r:gz") as tf:
        tf.extractall(mmcv_dir)
ms = src_dir / "setup.py"
stxt = re.sub("def get_version[(][)]:.*?return locals[(][)]\\['__version__'\\]", "def get_version():\\n    return '1.6.1'", ms.read_text(encoding="utf-8"), flags=re.S)
ms.write_text(stxt, encoding="utf-8")
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "--disable-pip-version-check", "--no-build-isolation", str(src_dir)], check=True)
PYPATCH
  CUDA_VER=$(python3 -c "import torch; print(torch.version.cuda or '')")
  if [[ "$CUDA_VER" == 13.* ]]; then
    pip install -q --disable-pip-version-check --no-build-isolation "nvidia-cutlass-dsl[cu13]" -e "/content/LakonLab[sol]"
  else
    pip install -q --disable-pip-version-check --no-build-isolation -e "/content/LakonLab[sol]"
  fi
fi

echo "=== [3/3] Running Milestone 1 Real-Time Benchmark ==="
python3 -u /content/pi_h3_m1/milestone1_benchmark.py
echo "=== MILESTONE_1_COMPLETE ==="
"""
sh_path = Path("/content/pi_h3_m1/run_all.sh")
sh_path.write_text(runner_sh, encoding="utf-8")
os.chmod(sh_path, 0o755)
with open("/content/pi_h3_m1/run.log", "w", encoding="utf-8") as fp:
    p = subprocess.Popen(["bash", str(sh_path)], stdout=fp, stderr=subprocess.STDOUT, start_new_session=True)
print("RUN_PID:", p.pid, flush=True)
'''
            o2, e2 = exec_capture(rt, runner, timeout=60)
            print(o2.strip(), flush=True)
            m = re.search(r"RUN_PID:\s*(\d+)", o2)
            if not m:
                raise RuntimeError(f"Launch error: {e2} | out: {o2}")
            run_pid = int(m.group(1))

        # 3. Poll progress every 15s with automatic WebSocket / proxy reconnect
        last_off = 0
        t0 = time.time()
        consec_err = 0
        while True:
            time.sleep(15)
            poll = (
                "import os, pathlib\n"
                f"pid = {run_pid}\n"
                "alive = True\n"
                "try:\n"
                "    os.kill(pid, 0)\n"
                "    st = pathlib.Path(f'/proc/{pid}/stat').read_text()\n"
                "    if st[st.rfind(')')+2:st.rfind(')')+3] == 'Z':\n"
                "        alive = False\n"
                "except Exception:\n"
                "    alive = False\n"
                "p = pathlib.Path('/content/pi_h3_m1/run.log')\n"
                "raw = p.read_bytes() if p.exists() else b''\n"
                f"txt = raw[{last_off}:].decode('utf-8', errors='replace')\n"
                "print(f'ALIVE={int(alive)} OFF={len(raw)}')\n"
                "if txt:\n"
                "    print('---CHUNK---')\n"
                "    print(txt[-6000:])\n"
            )
            try:
                op, _ = exec_capture(rt, poll, timeout=60)
                consec_err = 0
            except Exception as exc:
                consec_err += 1
                print(f"[poll reconnect #{consec_err}] {type(exc).__name__}: {exc}", flush=True)
                try:
                    rt.stop(shutdown_kernel=True)
                except Exception:
                    pass
                if consec_err >= 8:
                    raise
                time.sleep(5)
                rt = _open_runtime()
                continue
            mh = re.search(r"ALIVE=(\d+)\s+OFF=(\d+)", op)
            alive = True
            if mh:
                alive = mh.group(1) == "1"
                last_off = int(mh.group(2))
            if "---CHUNK---" in op:
                chunk = op.split("---CHUNK---\n", 1)[1].rstrip()
                if chunk:
                    print(chunk, flush=True)
            if not alive:
                print(f"\n[REMOTE RUN FINISHED in {time.time() - t0:.1f}s]", flush=True)
                break
            if time.time() - t0 > 3000:
                raise RuntimeError("Milestone 1 timed out after 50 minutes")

        # 4. Pull benchmark_report.json + stitched ZH & EN demo MP4s back to Windows
        LOCAL_OUT.mkdir(parents=True, exist_ok=True)
        for fname in ("benchmark_report.json", "demo_zh_25s_seamless.mp4", "demo_en_25s_seamless.mp4"):
            pull_code = (
                "import base64, pathlib\n"
                f"p = pathlib.Path('/content/pi_h3_m1/outputs/{fname}')\n"
                "if p.is_file():\n"
                "    print('FILE_B64_BEGIN')\n"
                "    print(base64.b64encode(p.read_bytes()).decode('ascii'))\n"
                "    print('FILE_B64_END')\n"
                "else:\n"
                "    print('FILE_MISSING')\n"
            )
            op, _ = exec_capture(rt, pull_code, timeout=180)
            if "FILE_B64_BEGIN" in op and "FILE_B64_END" in op:
                b64_data = op.split("FILE_B64_BEGIN\n", 1)[1].split("\nFILE_B64_END", 1)[0].strip()
                dst = LOCAL_OUT / fname
                dst.write_bytes(base64.b64decode(b64_data))
                print(f"Downloaded -> {dst} ({dst.stat().st_size / 1024:.1f} KiB)", flush=True)
            else:
                print(f"WARNING remote file missing: {fname}", flush=True)
    finally:
        stop_ka.set()
        try:
            rt.stop(shutdown_kernel=True)
        except Exception:
            pass


if __name__ == "__main__":
    main()
