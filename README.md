<h1 align="center">📺 24AINEWS — Single-GPU 24/7 Real-Time Trilingual AI Live TV</h1>

<p align="center">
  <strong>English</strong> &nbsp;|&nbsp; <a href="README.zh-CN.md">简体中文</a> &nbsp;|&nbsp; <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="https://www.nvidia.com/"><img src="https://img.shields.io/badge/GPU-RTX%20PRO%206000%20Blackwell%2096GB-76B900?style=flat-square&logo=nvidia" alt="GPU"></a>
  <img src="https://img.shields.io/badge/Realtime%20Speed-1.29x%20(3.99s%20%2F%205.17s%20clip)-2563EB?style=flat-square" alt="Speed">
  <img src="https://img.shields.io/badge/Languages-English%20%7C%20中文%20%7C%20日本語-EF4444?style=flat-square" alt="Languages">
  <img src="https://img.shields.io/badge/Viewer%20Shoutout%20Latency-~8--10s-F97316?style=flat-square" alt="Latency">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-22C55E?style=flat-square" alt="License"></a>
</p>

> **A 24/7 end-to-end real-time generative AI TV station running on a single 96GB RTX PRO 6000 Blackwell GPU — with zero external TTS, zero face-swapping, and zero Wav2Lip.**
>
> Powered by **MiniMax-H3 Pruned (`FL2VA`)** + Stanford's **Lakonik/pi-H3 (2-Step Decoder-less DWD)** + **Blackwell native `Sol-Attn (cute_sm120)`** + **PyTorch AOTInductor**, rendering each **`5.17s` (124 frames @ 24fps, 832×480)** synchronized studio video + native `32kHz` stereo voice clip in **`3.99s` (`1.295×` raw / `1.205×` net real-time)**. Supports live trilingual RSS news ingestion (**English / Mandarin / Japanese**), **`~8–10s`** interactive viewer breaking-news shoutouts, **zero-restart live multi-anchor hot-switching**, and mobile/iOS-safe low-latency HLS streaming.

| 🍷 Burgundy Prime-Time Anchor (Default) | 🤍 Ivory Studio Anchor (Live 1-Click Switch) |
| :---: | :---: |
| ![Burgundy Anchor](assets/anchor_burgundy.png) | ![Ivory Anchor](assets/anchor_ivory.png) |

---

## ✨ Key Features

- **Native Joint Audio-Video Generation**: A single 2-step diffusion pass jointly generates 24fps video frames, synchronized lip motion, natural head nods, and `32kHz` stereo broadcast voice — eliminating multi-stage TTS + lip-sync pipelines.
- **Single-GPU 96GB Zero-Offload Super-Real-Time**: All models (`Qwen3-VL-32B` + `MiniMax-H3 DiT` + `DWD` + `Audio VAE`) stay permanently resident in VRAM (`56.9–59.4 / 95.0 GiB`, leaving >35 GiB headroom). Verified across 460+ consecutive live segments (~40 min soak) with zero OOM and zero standby slate fallbacks.
- **Native Trilingual Broadcasting (`EN / ZH / JA`)**: Instant switching between English, Mandarin, Japanese (NHK broadcast cadence), and rotating trilingual mode, fed by live RSS feeds (BBC Tech, Hacker News, The Verge, NHK News, Gigazine, 36Kr, Sspai, BBC Chinese).
- **`~8–10s` Interactive Viewer Shoutouts**: `2.583s` iOS-safe MPEG-TS micro-segments + index-0 queue preemption + non-blocking fast-path cut viewer interaction latency from 20s+ down to **~8–10 seconds**, complete with viewer nicknames on the live TV chyron and a 1-second countdown tracker.
- **Zero-Restart Multi-Anchor Hot-Switching**: Content-fingerprinted Anchor VAE latent caching allows viewers to switch anchors live on-air without restarting the server or interrupting the HLS stream.
- **Desktop & Mobile / iOS-First Studio UI**: Sticky full-width mobile video with docked below-frame broadcast chyrons (100% unobstructed anchor face on iPhone/Android), strict `H.264 Main@L3.1` zero-B-frame monotonic PTS, and automatic iOS AVPlayer stall recovery.

---

## 📊 Verified Benchmarks on Single RTX PRO 6000 Blackwell (96GB)

Full raw JSON report in [outputs/benchmark_report.json](outputs/benchmark_report.json) (`832×480 @ 24fps`, `124 frames = 5.167s`, `2-Step DWD`, `CUDA 13.0`, `PyTorch 2.12.1+cu130`):

| Metric | Measured Result | Notes |
| :--- | :--- | :--- |
| **Hardware** | `NVIDIA RTX PRO 6000 Blackwell` (`95.0 GiB`, `SM 12.0`) | Paired with AMD EPYC 9B45 (48 vCPU) / 176 GiB RAM |
| **Raw Render Time (5.17s clip)** | **`3.991 s`** (`3.964s – 4.011s`) | **`1.295×` raw real-time** (`Sol-Attn cute_sm120` + `AOTInductor`) |
| **Qwen3-VL-32B Prompt Encode** | **`0.171 – 0.297 s / sentence`** | Batch pre-encoded; net cycle **`4.287 s` (`1.205×` net real-time)** |
| **End-to-End w/ Software Mux** | **`~4.54 s`** (`libx264 veryfast` `0.25s`) | **`1.14×` end-to-end real-time** without hardware NVENC |
| **Resident / Peak Inference VRAM** | **`55.15 GiB` / `59.42 GiB`** | **`35.6 GiB`** free safety headroom, zero CPU offload |
| **AOTInductor Compilation** | Cold `90.2 s` → Warm restart **`~2 s`** | Disk-cached under `~/.cache/lakonlab/aot/*.pt2` |
| **Zero-Cut Anchor Seam MSE** | Frame 0 **`0.0014`** · Frame 123 **`0.0011`** | Pixel-locked studio desk & framing, zero visible jump cuts |
| **English Speech QC (`faster-whisper`)** | **WER = `0.0%`** (5/5 clips word-perfect) | `large-v3-turbo` blind ASR on native 32kHz audio |
| **Mandarin Speech QC (`faster-whisper`)** | **True CER = `0.8%`** (1 homophone in 113 chars) | Normalized with `zhconv` (0 pronunciation errors) |
| **Japanese Speech Live QC** | **CER = `2.9%`** (`4.04s / clip`) | Native `[Japanese]` broadcast prompt tag |
| **Whisper QC VRAM / Speed** | **`0 GiB` VRAM** / `1.2s / clip` (CPU `int8`) | Runs asynchronously on EPYC CPU — zero GPU contention |
| **Continuous Stability Soak** | **466+ segments (~40 min live)** | `0` slate fallbacks, steady `4.05s / clip` |

---

## 🏗️ System Architecture

```mermaid
flowchart LR
    A["Live RSS Ingest\n(BBC / HN / NHK / 36Kr)"] --> C["ScriptService\n5.17s Slicer + Priority Queue"]
    B["Live Viewer Shoutout\n(EN / ZH / JA + Nickname)"] -->|Preempt Index 0| C

    C --> D["RenderWorker (96GB Zero-Offload)\nQwen3-VL-32B FP8 + pi-H3 2-Step DWD\nSol-Attn cute_sm120 + AOTInductor"]
    M["Multi-Anchor Portraits\n(Content-Fingerprinted VAE Cache)"] --> D

    D -->|4.0s -> 124 Frames + 32kHz Audio| E{"Viewer Fast-Path?"}
    E -->|Yes: Skip Blocking QC| G["HLSStreamer\n40ms Crossfade + RMS Norm"]
    E -->|No: Standard News| F["QCGate (Async CPU)\nfaster-whisper int8 + MSE/Flicker"]
    F -->|Fail -> Retry| C
    F -->|Pass| G

    G -->|H.264 Main@L3.1 B-frame=0\n2x 2.583s Monotonic PTS TS| H["live.m3u8 Real-Time Playout Clock\n(Low-Water Studio Slate Fallback)"]
    H --> I["FastAPI + Uvicorn (:8765)\n/hls/live.m3u8 · /api/inject · /api/anchor"]
    I --> J["Cloudflare Tunnel (HTTP/2)\nDesktop hls.js / iPhone Safari Live Studio"]
```

---

## 🔬 Technical Deep-Dive

### 1. Sub-4-Second Single-GPU Inference Stack
- **Decoder-less 2-Step Distillation (`Lakonik/pi-H3 2-Step DWD`)**: Replaces the heavyweight 3D Video VAE Decoder with a lightweight **DWD Pixel Refiner** predicting pixels directly after just 2 denoising steps (paired with `FlowEulerODEScheduler`: video `shift=12.0`, audio `shift=3.0`, `max_raw_t=0.93`).
- **CPU-First FP8 W8A8 Quantization**: Quantizes `Qwen3-VL-32B` and `MiniMax-H3-Pruned` + `pi-H3` linears on CPU via `quantize_frozen_linears` (excluding `lora`, `adaln_proj`, `norm_out`, `proj_out`, `dwd_linear_head`) into Triton `FrozenFP8Linear` before `.to("cuda")`, avoiding BF16 VRAM loading spikes.
- **Blackwell `Sol-Attn (cute_sm120)`**: Enables `MiniMaxH3SolAttnProcessor` from Transformer block 2 onward via `nvidia-cutlass-dsl[cu13]` (CUTLASS CuTe DSL 4.8 + CUDA 13.0), accelerating long-sequence video attention >3×.
- **Regional `PyTorch AOTInductor` Compilation**: Compiles DiT blocks, DWD refiner blocks, and the Audio VAE decoder into reusable `.pt2` artifacts cached on disk for instant restarts.
- **Dual Caching**:
  1. **Content-Fingerprinted Anchor VAE Cache**: Wraps `pipe.vae.encode` to cache anchor latents by tensor fingerprint, skipping redundant anchor encoding 100% of the time while supporting live multi-anchor hot-switching;
  2. **Batch Pre-Encoding + Breaking Preemption**: Pre-encodes standard news batches (`~0.17s/line` amortized) and immediately preempts for incoming viewer messages.

### 2. Zero-Cut 24/7 Playout & Non-Blocking CPU QC
- **Zero-Cut Anchor Chaining**: Strict adherence to MiniMax-H3's temporal formula $17n + 5$ ($n = 7 \Rightarrow 124$ frames @ 24fps = `5.167s`). Feeding the identical closed-lip neutral studio portrait into both `image` (frame 0) and `last_image` (frame 123) forces every clip to start and return on identical anchor pixels (`MSE ~0.0011`).
- **Broadcast Audio Continuity**: Pure-Numpy RMS loudness normalization + **`40ms` (`1,280 samples @ 32kHz`) linear crossfade** from the previous clip's cached tail removes inter-clip audio clicks.
- **Zero-VRAM Asynchronous Speech & Visual QC (`qc_gate.py`)**: Runs `faster-whisper (large-v3-turbo)` in `int8` on CPU (`12 threads`) with pure-Numpy `32kHz → 16kHz` downsampling and `zhconv` Traditional→Simplified normalization while the GPU renders the next clip in parallel. Checks WER/CER, start/end anchor MSE, and inter-frame luma flicker; auto-retries with a fresh seed on failure.

### 3. Cutting Interaction Latency to `~8–10s` & Fixing iOS Safari HLS
- **2× `2.583s` iOS-Safe Sub-Segments (`hls_streamer.py`)**: Keeps 124-frame model quality intact while encoding with strict `-profile:v main -level 3.1 -bf 0 -g 62 -keyint_min 62 -sc_threshold 0` and splitting each clip into two `2.5833s` independent MPEG-TS chunks (`#EXT-X-TARGETDURATION:3`, `#EXT-X-INDEPENDENT-SEGMENTS`).
- **Microsecond-Exact Monotonic PTS**: Starts PTS at `1.000s` (preventing AAC `-32ms` priming clamp shifts on clip 0), guaranteeing seamless playback in both `hls.js` (`liveSyncDurationCount: 1.3`, ~3.3s player lag) and native iPhone Safari AVPlayer.
- **Low-Water Studio Slate Fallback**: If ready buffer ever hits zero, a zero-GPU FFmpeg standby slate seamlessly bridges the playlist while the GPU refills buffer.

### 4. Production Environment Pitfalls Solved
1. **Python 3.13 PEP 667 (`exec`/`locals()`)**: Auto-patches `LakonLab/setup.py` and `mmcv==1.6.1/setup.py` to pass an explicit namespace dict instead of reading `locals()['__version__']`.
2. **Colab `torchao 0.10.0` vs `peft 0.20.0` conflict**: Automatically uninstalls conflicting legacy `torchao` before LoRA injection.
3. **PyAV 17 `metadata_errors` & `ctranslate2` CUDA 13 `libcublas.so.12`**: Bypasses both cleanly via in-memory 16kHz PCM arrays and CPU `int8` inference.

---

## 📁 Project Structure

```text
24AINEWS/
├── README.md                    # English documentation (default)
├── README.zh-CN.md              # Simplified Chinese documentation
├── README.ja.md                 # Japanese documentation
├── LICENSE                      # MIT License
├── requirements.txt             # Python dependencies
├── milestone1_benchmark.py      # 10-clip (5 ZH + 5 EN) single-GPU speed & Whisper benchmark
├── run_milestone1_on_g4.py      # Remote Colab G4 runner for Milestone 1
├── deploy_live_tv_on_g4.py      # 1-click Colab G4 + Cloudflare Tunnel deployer (reuses live URL)
├── assets/
│   ├── anchor_burgundy.png      # 832x480 default burgundy prime-time anchor
│   ├── anchor_ivory.png         # 832x480 ivory studio anchor (live hot-switch)
│   └── anchor_neutral.png       # 832x480 fallback anchor
├── outputs/
│   └── benchmark_report.json    # Full RTX PRO 6000 Blackwell (96GB) benchmark JSON
└── live_tv/
    ├── script_service.py        # Trilingual RSS ingest, 5.17s slicer, multi-anchor prompts & priority queue
    ├── qc_gate.py               # Async CPU faster-whisper + zhconv + anchor MSE/flicker gate
    ├── hls_streamer.py          # 40ms crossfade, 2.583s iOS-safe monotonic HLS & slate fallback
    ├── render_worker.py         # 96GB zero-offload pi-H3 engine, VAE cache, AOT & anchor hot-switch
    ├── server.py                # FastAPI control plane (HLS, rate-limited inject, live viewers, anchor API)
    └── web/
        └── index.html           # Consumer-ready desktop & mobile-first live studio UI
```

---

## 🚀 Quick Start

### Hardware Prerequisites
- **Recommended GPU**: Single **≥ 80GB** GPU supporting `SM 90 / SM 100 / SM 120` (**NVIDIA RTX PRO 6000 Blackwell 96GB**, **H100 80GB**, or **Colab G4**).
- **Disk**: ≥ 150 GB free (first run caches ~95 GiB weights from Hugging Face).
- **System tools**: `ffmpeg`, `ffprobe`, `git`.

### Option A: Run Directly on a Linux GPU Host (RunPod / Vast.ai / Workstation)

```bash
git clone https://github.com/lufeihb1996/24AINEWS.git
cd 24AINEWS

pip install -r requirements.txt

# Install LakonLab[sol] (CUDA 13 Blackwell requires nvidia-cutlass-dsl[cu13])
git clone --depth 1 https://github.com/Lakonik/LakonLab.git /tmp/LakonLab
pip install --no-build-isolation "nvidia-cutlass-dsl[cu13]" -e "/tmp/LakonLab[sol]"

# Launch 24/7 Trilingual Live AI TV on port 8765
export PI_H3_LIVE_DIR=$(pwd)/live_tv
export PI_H3_ANCHOR=$(pwd)/assets/anchor_burgundy.png
export PI_H3_MODE=trilingual   # zh | ja | en | trilingual
cp assets/anchor_*.png live_tv/

cd live_tv
uvicorn server:app --host 0.0.0.0 --port 8765
```

Open `http://<host-ip>:8765` (or expose via `cloudflared tunnel --protocol http2 --url http://127.0.0.1:8765`).

### Option B: Remote 1-Click Deploy on Google Colab G4 (RTX PRO 6000 96GB)

```bash
# Connect a G4 instance in Colab and sign in via google-colab-cli, then:
python run_milestone1_on_g4.py     # Run Milestone 1 benchmark & pull 25s seamless demos
python deploy_live_tv_on_g4.py     # Launch 24/7 Live AI TV + Cloudflare HTTPS live link
```

---

## 🔌 API Reference

| Endpoint | Method | Description |
| :--- | :--- | :--- |
| `/` | `GET` | Responsive desktop & mobile-first 24/7 live AI studio web app |
| `/hls/live.m3u8` | `GET` | Low-latency HLS playlist (`2.583s` independent MPEG-TS chunks) |
| `/api/status?vid=<id>` | `GET` | Live status, active channel/anchor, viewer count, on-air caption, ticker & queue |
| `/api/inject` | `POST` | Submit live viewer shoutout: `{"text": "...", "lang": "auto", "category": "Breaking · Name"}` |
| `/api/mode` | `POST` | Switch broadcast language: `{"mode": "zh" \| "ja" \| "en" \| "trilingual"}` |
| `/api/anchor` | `POST` | Hot-switch live anchor without restart: `{"anchor": "burgundy" \| "ivory"}` |
| `/api/poster` | `GET` | Active anchor studio poster frame (`image/png`) |
| `/api/refresh_rss` | `POST` | Manually pull fresh trilingual RSS headlines |

---

## 🙏 Credits & Upstream Projects

- **Base Model**: [MiniMaxAI/MiniMax-H3](https://huggingface.co/MiniMaxAI/MiniMax-H3) & [multimodalart/MiniMax-H3-Pruned](https://huggingface.co/multimodalart/MiniMax-H3-Pruned)
- **2-Step DWD Distillation & Sol-Attn**: [Lakonik/pi-H3](https://huggingface.co/Lakonik/pi-H3) & [Lakonik/LakonLab](https://github.com/Lakonik/LakonLab)
- **Speech QC**: [SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- **Inspiration**: [SitBackTV](https://sitback.tv) 24/7 real-time generative AI TV experiment

---

## ⚠️ Disclaimer

This repository is intended for research and engineering exploration of real-time multimodal audio-video generation and live HLS broadcast pipelines. Built-in anchor portraits are AI-generated virtual personas. If deploying publicly with interactive viewer submissions, please add content moderation and rate limiting appropriate for your jurisdiction.
