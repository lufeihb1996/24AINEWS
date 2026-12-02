<h1 align="center">🎬 AI Anything-Cinema (24AINEWS) — Single-GPU 24/7 Real-Time 720p AI World Cinema</h1>

<p align="center">
  <strong>English</strong> &nbsp;|&nbsp; <a href="README.zh-CN.md">简体中文</a> &nbsp;|&nbsp; <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="https://www.nvidia.com/"><img src="https://img.shields.io/badge/GPU-RTX%20PRO%206000%20Blackwell%2096GB-76B900?style=flat-square&logo=nvidia" alt="GPU"></a>
  <img src="https://img.shields.io/badge/Realtime%20T2VA-4.56s%20%2F%205.17s%20shot%20(720p%20HD)-2563EB?style=flat-square" alt="Speed">
  <img src="https://img.shields.io/badge/Audio-32kHz%20Stereo%20Foley%20%2B%20EN%2FZH%2FJA%20Dialogue-EF4444?style=flat-square" alt="Audio">
  <img src="https://img.shields.io/badge/Live%20Prompt%20Latency-~10--13s-F97316?style=flat-square" alt="Latency">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-22C55E?style=flat-square" alt="License"></a>
</p>

> **An infinite, viewer-directed 24/7 live AI movie theater running on a single 96GB RTX PRO 6000 Blackwell GPU — zero static backgrounds, zero external TTS, and zero multi-stage lip-sync.**
>
> Powered by **MiniMax-H3 Pruned (`Pure T2VA`)** + Stanford's **Lakonik/pi-H3 (2-Step Decoder-less DWD)** + **Blackwell native `Sol-Attn (cute_sm120)`** + **GPU FidelityFX CAS 720p Upscaling** + **9th-Gen Hardware `h264_nvenc`**, generating each **`5.17s` (124 frames @ 24fps, native `960×544` → `1280×720` HD)** cinematic shot in **`4.56s – 4.72s`** (`1.10×–1.13×` real-time), complete with native **`32kHz` stereo Foley soundscapes, film underscore, and synchronized English / Mandarin / Japanese character speech**. Type any scene idea in the live web theater and watch it premiere globally on air in **`~10–13 seconds`**.

| 🐱 Curated 24/7 Reel: Astronaut Cat Eating Spicy Hotpot on the Moon (`4.57s` live) | 🦖 Live Viewer Prompt: Suit-and-Tie T-Rex on a Rush-Hour Subway (`4.56s` live) |
| :---: | :---: |
| ![Astronaut Cat Moon Hotpot](assets/demo_moon_cat.jpg) | ![Subway T-Rex Viewer Prompt](assets/demo_subway_trex.jpg) |

---

## ✨ Key Features

- **Pure `T2VA` Infinite World Generation**: Unshackled from static anchor keyframes (`image=None, last_image=None`) — every `5.17s` segment is a brand-new standalone movie shot with dynamic camera motion, lighting, and physics across comedy, sci-fi, anime, wuxia, and cute animals.
- **Joint `32kHz` Stereo Foley + Trilingual Character Dialogue**: A single 2-step diffusion pass simultaneously synthesizes 24fps video, realistic action-synced Foley sound effects (bubbling hotpot, screaming drift tires, katana blade ring, mechanical keyboard clacks), musical mood, and `<d>[English | Mandarin | Japanese]</d>` lip-synced speech.
- **Zero-GPU Instant Film & Foley Director (`director_rules.py`)**: Runs on the FastAPI HTTP thread in `~0.4s` (`0 GiB` VRAM) to extract quoted character dialogue, translate ZH/JA visual descriptions into vivid English cinematography, apply 4 visual styles (`cinema`, `anime`, `funny`, `scifi`), and match 11 stereo Foley soundscape categories — hot-reloadable at runtime without restarting the GPU worker.
- **Native `960×544` + GPU FidelityFX CAS `1280×720` HD Pipeline**: Renders `+31%` more native pixels than `832×480` with the first 6 Transformer blocks kept dense for sharp composition, performs an exact `16:9` crop (`960×540`) + GPU `Bicubic + AMD FidelityFX CAS` sharpening into a 3-slot pinned-memory ring buffer (`~0.035s`), and streams via hardware `h264_nvenc` (`High@L4.1`, `3.5 Mbps`).
- **Trilingual (`EN | 中 | 日`) Responsive Cinema Web App**: Built-in instant UI localization (`navigator.language` auto-detect + `?lang=en|zh|ja` + `localStorage`), mobile sticky theater layout, and smooth cross-ocean `hls.js` sync (`maxLiveSyncPlaybackRate: 1.02`).

---

## 📊 Verified Live Performance on Single RTX PRO 6000 Blackwell (96GB)

| Metric | Measured Result (720p T2VA Cinema) | Technical Notes |
| :--- | :--- | :--- |
| **Hardware** | `NVIDIA RTX PRO 6000 Blackwell` (`95.0 GiB`, `SM 12.0`) | CUDA 13.0 · PyTorch `2.12+cu130` · CUTLASS CuTe DSL |
| **Native Render → Broadcast Output** | **`960×544` (`0.52 MP`) → `1280×720` (`720p HD`)** | Exact `16:9` (`960×540`) + GPU `Bicubic + FidelityFX CAS` (`~0.035s`) |
| **GPU Render Time per `5.17s` Shot** | **`4.56 s – 4.72 s`** (124 frames @ 24fps + 32kHz stereo) | **`1.10× – 1.13×` real-time**, steady `8/8` full playout buffer |
| **Screenplay Rewrite + Text Encode** | **`~0.45 s` (HTTP Director) + `~0.22 s` (`Qwen3-VL-32B` FP8)** | 3D Video VAE skipped completely (`Text Encoder + DiT + Audio VAE` only) |
| **Hardware Video Encoder** | **Blackwell 9th-Gen `h264_nvenc` (`High@L4.1`, `3.5 Mbps`)** | Zero B-frames, split into `2 × 2.583s` monotonic-PTS MPEG-TS chunks |
| **End-to-End Viewer Prompt Latency** | **`~10 – 13 seconds`** (`13.11s` verified live) | Index-0 queue preemption + async NVENC thread + low-latency HLS |
| **Zero-Stall Hot Restart** | **Monotonic `#EXT-X-MEDIA-SEQUENCE` + `#EXT-X-DISCONTINUITY`** | Live browsers survive server hot-reloads with zero `404`s or page refreshes |

*(Historical `832×480` raw hardware telemetry remains archived in [outputs/benchmark_report.json](outputs/benchmark_report.json) for reference.)*

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    A["Curated 24/7 Cinema Reel\n(all / cute / scifi / cinema)"] --> C["ScriptService\n4-Channel Reel + Priority Queue"]
    B["Live Viewer Prompt (EN / ZH / JA)\nScene Idea + Quoted Speech + Style"] -->|director_rules.py\n0-GPU Instant Screenplay & Foley| C

    C --> D["RenderWorker (96GB Zero-Offload T2VA)\nQwen3-VL-32B FP8 + pi-H3 2-Step DWD\n6 Dense Blocks + Sol-Attn cute_sm120 + AOT"]
    D -->|960x544 + 32kHz Stereo\nGPU Bicubic + FidelityFX CAS| E["1280x720 Pinned Memory\n3-Slot Ring Buffer"]

    E --> F["HLSStreamer (Async Muxer)\nh264_nvenc High@L4.1 3.5Mbps\n40ms Audio Crossfade + 2x 2.583s TS"]
    F --> G["live.m3u8 Real-Time Clock\n(Monotonic Seq + 0s Poster Bridge)"]
    G --> H["FastAPI + Uvicorn\n/hls/live.m3u8 · /api/inject · /api/mode"]
    H --> I["Cloudflare HTTP/2 Tunnel\nEN/ZH/JA Desktop & Mobile 720p Theater"]
```

---

## 🔬 Key Engineering Highlights

1. **Skipping the 3D Video VAE in Pure `T2VA` Mode**: Because `image=None` and `last_image=None`, `MiniMaxH3AutoVaeEncoderStep` is completely unused. `render_worker.py` pops `vae_encoder` before pipeline initialization and never downloads or loads `AutoencoderKLMiniMaxH3`, reducing cold-start time and VRAM footprint.
2. **Why `director_rules.py` Instead of `Qwen3-VL-32B.generate()`?**: `multimodalart/MiniMax-H3-Pruned` zeroed out the `lm_head` of its bundled `Qwen3-VL-32B` text encoder (diffusion only reads hidden states; `.generate()` emits dots). Our hot-reloadable `director_rules.py` deterministically separates quoted speech into native `<d>[Mandarin|Japanese|English]</d>` tags, translates visual action, and pairs stereo Foley soundscapes in `~0.4s` with zero GPU contention.
3. **Blackwell `h264_nvenc` Minimum Dimension Probe Fix**: Blackwell NVENC rejects dummy probes smaller than `145×49` (a `64×64` probe fails with exit `234` and silently falls back to CPU `libx264`). Probing at `256×256` reliably unlocks hardware `h264_nvenc`.
4. **Automatic Multi-Path AOT Discovery**: `_resolve_lakonlab_demo_dir()` automatically resolves `gradio_pih3.py` via `LAKONLAB_DEMO`, editable `lakonlab.__file__`, `/content/LakonLab/demo`, `/tmp/LakonLab/demo`, and `~/LakonLab/demo`.

---

## 📁 Project Structure

```text
24AINEWS/
├── README.md                    # English documentation (default)
├── README.zh-CN.md              # Simplified Chinese documentation
├── README.ja.md                 # Japanese documentation
├── LICENSE                      # MIT License
├── requirements.txt             # Lightweight Python dependencies
├── deploy_live_tv_on_g4.py      # Chunked 1-click Colab G4 + Cloudflare Tunnel deployer
├── assets/
│   ├── cinema_poster.png        # 1280x720 dark theater poster & standby slate
│   ├── demo_moon_cat.jpg        # Verified live 720p capture: Astronaut cat hotpot on the Moon
│   └── demo_subway_trex.jpg     # Verified live 720p capture: Viewer-directed subway T-Rex
├── outputs/
│   └── benchmark_report.json    # Archived RTX PRO 6000 Blackwell (96GB) hardware benchmark JSON
└── live_tv/
    ├── director_rules.py        # Zero-GPU EN/ZH/JA screenplay rewriter, quote extractor & 11-class Foley matcher
    ├── script_service.py        # 4 curated 24/7 cinema channels + viewer single-shot priority queue
    ├── hls_streamer.py          # 720p NVENC muxer, 40ms audio crossfade, 2.583s monotonic HLS & hot-reload continuity
    ├── render_worker.py         # 96GB zero-offload pure-T2VA engine (960x544 -> 720p CAS + Sol-Attn + AOT)
    ├── server.py                # FastAPI control plane (HLS, rate-limited prompt injection, channel switch, status API)
    └── web/
        └── index.html           # Trilingual (EN / 中 / 日) responsive 24/7 AI Anything-Cinema web app
```

---

## 🚀 Quick Start

### Hardware Prerequisites
- **Recommended GPU**: Single **≥ 80GB** GPU supporting `SM 90 / SM 100 / SM 120` (**NVIDIA RTX PRO 6000 Blackwell 96GB**, **H100 80GB**, or **Colab G4**).
- **Disk**: ≥ 150 GB free (first run caches ~92 GiB model weights from Hugging Face).
- **System tools**: `ffmpeg` (with `h264_nvenc` recommended), `git`.

### Option A: Run Directly on a Linux GPU Host (RunPod / Vast.ai / Workstation)

```bash
git clone https://github.com/lufeihb1996/24AINEWS.git
cd 24AINEWS

pip install -r requirements.txt

# Install LakonLab[sol] (CUDA 13 Blackwell requires nvidia-cutlass-dsl[cu13])
git clone --depth 1 https://github.com/Lakonik/LakonLab.git /tmp/LakonLab
pip install --no-build-isolation "nvidia-cutlass-dsl[cu13]" -e "/tmp/LakonLab[sol]"

# Launch 24/7 Live AI Anything-Cinema on port 8765 (AOT auto-detects /tmp/LakonLab/demo)
export PI_H3_LIVE_DIR=$(pwd)/live_tv
export PI_H3_ANCHOR=$(pwd)/assets/cinema_poster.png
export PI_H3_MODE=all          # Channels: all | cute | scifi | cinema

cd live_tv
uvicorn server:app --host 0.0.0.0 --port 8765
```

Open `http://<host-ip>:8765` (append `?lang=en`, `?lang=zh`, or `?lang=ja` to force a UI language), or expose via `cloudflared tunnel --protocol http2 --url http://127.0.0.1:8765`.

### Option B: Remote 1-Click Deploy on Google Colab G4 (RTX PRO 6000 96GB)

```bash
python deploy_live_tv_on_g4.py
```

---

## 🔌 API Reference

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/` | `GET` | Responsive trilingual (`EN / 中 / 日`) 24/7 Live AI Anything-Cinema web app |
| `/hls/live.m3u8` | `GET` | 720p HD low-latency HLS playlist (`2.583s` independent MPEG-TS chunks) |
| `/api/status?vid=<id>` | `GET` | Live status, active channel, viewer count, now-playing shot, upcoming queue & recent history |
| `/api/inject` | `POST` | Queue a live viewer movie shot: `{"text": "A dragon sneezes fire onto a birthday cake: \"Oops!\"", "style": "cinema \| anime \| funny \| scifi", "category": "🎬 Viewer · Name"}` |
| `/api/mode` | `POST` | Switch 24/7 curated channel: `{"mode": "all" \| "cute" \| "scifi" \| "cinema"}` |
| `/api/poster` | `GET` | 1280×720 theater poster image (`image/png`) |

---

## 🙏 Credits

- **Multimodal Audio-Video Base Model**: [MiniMaxAI/MiniMax-H3](https://huggingface.co/MiniMaxAI/MiniMax-H3) & [multimodalart/MiniMax-H3-Pruned](https://huggingface.co/multimodalart/MiniMax-H3-Pruned)
- **2-Step DWD Distillation & Sol-Attn**: [Lakonik/pi-H3](https://huggingface.co/Lakonik/pi-H3) & [Lakonik/LakonLab](https://github.com/Lakonik/LakonLab)

---

## ⚠️ Disclaimer

This repository is intended for research and engineering exploration of real-time joint audio-video generation (`T2VA`) and low-latency live HLS streaming. If deploying publicly with open viewer prompts, please add prompt moderation and rate limiting appropriate for your jurisdiction.
