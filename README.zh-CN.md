<h1 align="center">🎬 AI Anything-Cinema (24AINEWS) — 单卡 24/7 超实时 720p 万物点播 AI 影院</h1>

<p align="center">
  <a href="README.md">English</a> &nbsp;|&nbsp; <strong>简体中文</strong> &nbsp;|&nbsp; <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="https://www.nvidia.com/"><img src="https://img.shields.io/badge/GPU-RTX%20PRO%206000%20Blackwell%2096GB-76B900?style=flat-square&logo=nvidia" alt="GPU"></a>
  <img src="https://img.shields.io/badge/Realtime%20T2VA-4.56s%20%2F%205.17s%20shot%20(720p%20HD)-2563EB?style=flat-square" alt="Speed">
  <img src="https://img.shields.io/badge/Audio-32kHz%20Stereo%20Foley%20%2B%20中%2F日%2FEN%20Dialogue-EF4444?style=flat-square" alt="Audio">
  <img src="https://img.shields.io/badge/Live%20Prompt%20Latency-~10--13s-F97316?style=flat-square" alt="Latency">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-22C55E?style=flat-square" alt="License"></a>
</p>

> **零固定背景、零外部 TTS、单张 96GB RTX PRO 6000 Blackwell 显卡 24/7 不间断实时生成的「AI 万物点播电影台」。**
>
> 基于 **MiniMax-H3 Pruned (`Pure T2VA`)** + 斯坦福 **Lakonik/pi-H3 (2-Step DWD 免解码器蒸馏)** + **Blackwell 原生 `Sol-Attn (cute_sm120)`** + **GPU FidelityFX CAS 720p 超清锐化** + **第 9 代硬件 `h264_nvenc`**，以 **`4.56s ~ 4.72s`** 实时生成每一幕 **`5.17s`（124 帧 / 24fps / 原生 `960×544` → `1280×720` HD）** 电影镜头，同步输出原生 **`32kHz` 立体声环境拟音（Foley）、电影配乐与中/日/英角色对白**。观众在网页输入任意脑洞画面或引号台词，**约 `10~13 秒`** 即可在全球同步直播画面中实时上演。

| 🐱 精选轮播实拍：宇航员橘猫在月球吃沸腾铜锅涮肉 (`4.57s` 实时出片) | 🦖 观众中文点播实拍：西装霸王龙挤早高峰地铁吐槽小短手 (`4.56s` 实时出片) |
| :---: | :---: |
| ![月球橘猫吃火锅](assets/demo_moon_cat.jpg) | ![霸王龙挤早高峰地铁](assets/demo_subway_trex.jpg) |

---

## ✨ 核心特性

- **纯 `T2VA` 万物世界生成（告别固定演播室）**：彻底移除首尾参考图锁死（`image=None, last_image=None`），每一幕 `5.17s` 都是全新运镜、光影与物理交互的独立电影镜头（萌宠脑洞、赛博飙车、高燃日漫、武侠江湖、深海奇观自由切换）。
- **端到端原生 32kHz 立体声拟音 + 三语角色对白**：单次 2 步扩散同时联合生成画面、动作同步立体声拟音（火锅沸腾、暴雨轮胎摩擦、武士刀鸣、机械键盘敲击）与 `<d>[Mandarin / Japanese / English]</d>` 角色口型对白。
- **零显存瞬时分镜与拟音导演 (`director_rules.py`)**：在 HTTP 线程以 `~0.4s`（`0 GiB` GPU 占用）自动完成引号台词剥离、视觉动作英文重写、4 大画风映射（🎬 电影实拍 / 🎌 日本动漫 / 😂 沙雕整活 / 🌌 科幻奇幻）与 11 类立体声 Foley 音景匹配，支持运行期热重载。
- **原生 `960×544` + GPU FidelityFX CAS `1280×720` 硬件编码**：相比 `832×480` 原生像素量提升 **+31%**，前 6 层启用全稠密注意力锁住构图细节，并在 GPU 显存内经 `16:9` 无损裁切 + `Bicubic` + **AMD FidelityFX CAS 对比度自适应锐化**直出 `720p HD` 锁页内存，交由 Blackwell `h264_nvenc`（`High@L4.1`, `~3.5 Mbps`）硬件编码。
- **全页面中 · 日 · 英三语自适应直播间**：前端内置完整 **`中 | 日 | EN`** 国际化字典（支持浏览器语言自动识别、`?lang=zh|ja|en` 直链与本地记忆），移动端采用吸顶画面 + 独立底栏字幕，跨洋弱网锁死 `maxLiveSyncPlaybackRate: 1.02` 防变速鬼畜。

---

## 📊 单卡 RTX PRO 6000 Blackwell (96GB) 实测性能

| 指标维度 | 实测数据（720p T2VA 万物影院） | 技术说明 |
| :--- | :--- | :--- |
| **硬件环境** | `NVIDIA RTX PRO 6000 Blackwell` (`95.0 GiB`, `SM 12.0`) | CUDA 13.0 · PyTorch `2.12+cu130` · CUTLASS CuTe DSL |
| **原生生成 → 直播输出分辨率** | **`960×544` (`0.52 MP`) → `1280×720` (`720p HD`)** | 精确 `16:9` (`960×540`) + GPU `Bicubic + FidelityFX CAS` (`~0.035s`) |
| **单幕 5.17s 镜头 GPU 渲染耗时** | **`4.56 s ~ 4.72 s`（124 帧 @ 24fps + 32kHz 立体声）** | **`1.10× ~ 1.13×` 超实时**，稳态待播缓冲常年 **`8/8` 满载** |
| **观众点播导演重写 + 文本编码** | **`~0.45 s` (HTTP 导演) + `~0.22 s` (`Qwen3-VL-32B` FP8)** | 剥离冗余 3D Video VAE，仅常驻 `Text Encoder + DiT + Audio VAE` |
| **视频编码器** | **Blackwell 第 9 代 `h264_nvenc` (`High@L4.1`, `3.5 Mbps`)** | 零 B 帧，每片无损切分为 `2 × 2.583s` 单调 PTS MPEG-TS 分片 |
| **观众输入到全球上屏总延迟** | **`~10 ~ 13 秒`**（实测 `13.11s`） | 队首 `index 0` 抢占 + 异步 NVENC 封装 + 低延迟 HLS 追帧 |
| **热更新不断流能力** | **`#EXT-X-MEDIA-SEQUENCE` 跨重启单调继承 + `DISCONTINUITY`** | 服务端秒级热重启期间浏览器 `0` 个 `404`、无需刷新页面 |

*(早期 `832×480` 基准原始数据仍保留于 [outputs/benchmark_report.json](outputs/benchmark_report.json) 供硬件吞吐对比参考。)*

---

## 🏗️ 系统架构与实时数据流

```mermaid
flowchart LR
    A["精选 4 大片单轮播\n(综合 / 萌宠 / 科幻动漫 / 电影感)"] --> C["ScriptService\n实时片单与插播优先队列"]
    B["观众实时点播 (中 / 日 / EN)\n自由脑洞 + 引号台词 + 4 大画风"] -->|director_rules.py\n0 GPU 瞬时分镜 + 拟音匹配| C

    C --> D["RenderWorker (96GB 零卸载纯 T2VA)\nQwen3-VL-32B FP8 + pi-H3 2-Step DWD\n前6层稠密 + Sol-Attn cute_sm120 + AOT"]
    D -->|960x544 + 32kHz 立体声\nGPU Bicubic + FidelityFX CAS| E["1280x720 Pinned Memory\n3 槽零拷贝环形缓冲"]

    E --> F["HLSStreamer (异步硬件编码)\nh264_nvenc High@L4.1 3.5Mbps\n40ms 跨片音频淡化 + 2x 2.583s TS"]
    F --> G["live.m3u8 单调时钟播控\n(跨重启序号继承 + 0s 待机海报桥接)"]
    G --> H["FastAPI + Uvicorn\n/hls/live.m3u8 · /api/inject · /api/mode"]
    H --> I["Cloudflare HTTP/2 Tunnel\n中/日/EN 全终端 720p 互动放映厅"]
```

---

## 🔬 关键工程细节

1. **纯 `T2VA` 显存与冷启动瘦身**：由于 `image=None` 且 `last_image=None`，`MiniMaxH3AutoVaeEncoderStep` 在纯文本转音视频模式下完全无需运行。`render_worker.py` 在初始化阶段直接弹出 `vae_encoder` 子模块并跳过 `AutoencoderKLMiniMaxH3` 加载，加快冷启动并节省显存。
2. **为什么不用 `MiniMax-H3-Pruned` 自带的 `Qwen3-VL-32B` 做自回归文本改写？**：`multimodalart/MiniMax-H3-Pruned` 为减小体积已裁剪/置零 `lm_head`（扩散仅读取隐状态，调用 `.generate()` 只会输出省略号）。因此采用独立热重载的 `director_rules.py` 在 CPU/HTTP 侧瞬时合成标准三段式 `integrated_multimodal_description` + `overall_soundscape` + `non_diegetic_music` 剧本。
3. **Blackwell `h264_nvenc` 最小分辨率探测修复**：Blackwell 第 9 代硬件编码器拒绝低于 `145×49` 的探测帧（旧版 `64×64` 探测会报 exit `234` 导致静默退回低码率软编）。`detect_nvenc()` 已升级为 `256×256` 探测，满血释放 `3.5 Mbps` 硬件编码。
4. **多路径 AOT 编译自动发现**：`_resolve_lakonlab_demo_dir()` 自动按 `LAKONLAB_DEMO` 环境变量、`lakonlab` 可编辑安装目录、`/content/LakonLab/demo`、`/tmp/LakonLab/demo` 与 `~/LakonLab/demo` 顺序检索，Colab 与独立 Linux 服务器均开箱即用。

---

## 📁 目录结构

```text
24AINEWS/
├── README.md                    # 英文主文档（GitHub 默认首页）
├── README.zh-CN.md              # 简体中文完整文档
├── README.ja.md                 # 日语完整文档
├── LICENSE                      # MIT License
├── requirements.txt             # Python 轻量依赖清单（无重型 ASR 依赖）
├── deploy_live_tv_on_g4.py      # 远程分块一键部署 24/7 AI 万物影院至 Colab G4 + Cloudflare Tunnel
├── assets/
│   ├── cinema_poster.png        # 1280x720 影院待机与首屏海报
│   ├── demo_moon_cat.jpg        # 实测直播抓拍：月球橘猫宇航员吃火锅
│   └── demo_subway_trex.jpg     # 实测直播抓拍：观众中文点播西装霸王龙挤地铁
├── outputs/
│   └── benchmark_report.json    # RTX PRO 6000 Blackwell (96GB) 硬件吞吐基准记录
└── live_tv/
    ├── director_rules.py        # 零 GPU 中/日/英瞬时分镜、引号对白提取与 11 类立体声拟音导演（支持热重载）
    ├── script_service.py        # 4 大精选 24/7 电影频道轮播 + 观众单镜优先点播队列
    ├── hls_streamer.py          # NVENC 720p 硬件编码、40ms 跨片淡化、2.583s 单调 PTS HLS 与跨重启不断流
    ├── render_worker.py         # 96GB 零卸载纯 T2VA 引擎（960x544 -> 720p CAS + Sol-Attn + AOT）
    ├── server.py                # FastAPI 控制面（HLS 分发、点播限流、频道切换、实时状态 API）
    └── web/
        └── index.html           # 中/日/EN 三语自适应 24/7 AI 万物点播影院前端
```

---

## 🚀 快速部署指南

### 硬件要求
- **推荐 GPU**：支持 `SM 90 / SM 100 / SM 120` 且显存 **≥ 80 GB** 的单卡（如 **NVIDIA RTX PRO 6000 Blackwell 96GB** / **H100 80GB** / **Colab G4**）。
- **磁盘空间**：首次运行需从 Hugging Face 缓存约 `~92 GiB` 模型权重（建议可用空间 ≥ 150 GB）。
- **系统依赖**：`ffmpeg`（含 `h264_nvenc` 更佳）、`git`。

### 方式 A：在 Linux GPU 服务器 / RunPod / Vast.ai 本地启动

```bash
git clone https://github.com/lufeihb1996/24AINEWS.git
cd 24AINEWS

pip install -r requirements.txt

# 安装 LakonLab[sol]（CUDA 13 Blackwell 需附带 nvidia-cutlass-dsl[cu13]）
git clone --depth 1 https://github.com/Lakonik/LakonLab.git /tmp/LakonLab
pip install --no-build-isolation "nvidia-cutlass-dsl[cu13]" -e "/tmp/LakonLab[sol]"

# 启动 24/7 AI 万物实时影院（默认端口 8765，AOT 自动识别 /tmp/LakonLab/demo）
export PI_H3_LIVE_DIR=$(pwd)/live_tv
export PI_H3_ANCHOR=$(pwd)/assets/cinema_poster.png
export PI_H3_MODE=all          # 可选频道: all | cute | scifi | cinema

cd live_tv
uvicorn server:app --host 0.0.0.0 --port 8765
```

浏览器访问 `http://<服务器IP>:8765`（支持 `?lang=zh` / `?lang=ja` / `?lang=en`），公网 HTTPS 分享可执行：
`cloudflared tunnel --protocol http2 --url http://127.0.0.1:8765`。

### 方式 B：通过 Google Colab G4 (RTX PRO 6000 96GB) 一键远程部署

```bash
python deploy_live_tv_on_g4.py
```

---

## 🔌 控制面 API 一览

| 接口 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/` | `GET` | 中/日/EN 三语响应式 24/7 AI 万物点播影院 Web 界面 |
| `/hls/live.m3u8` | `GET` | 720p HD 低延迟 HLS 直播流（`2.583s` 独立 MPEG-TS 分片） |
| `/api/status?vid=<id>` | `GET` | 直播状态、当前频道、在线人数、正在放映镜头、即将上演片单与历史记录 |
| `/api/inject` | `POST` | 观众实时点播：`{"text": "橘猫在月球吃火锅：“真香！”", "style": "cinema \| anime \| funny \| scifi", "category": "🎬 观众导演 · 昵称"}` |
| `/api/mode` | `POST` | 切换 24/7 背景轮播频道：`{"mode": "all" \| "cute" \| "scifi" \| "cinema"}` |
| `/api/poster` | `GET` | 返回 1280×720 影院首屏海报 (`image/png`) |

---

## 🙏 致谢

- **多模态音视频底座**：[MiniMaxAI/MiniMax-H3](https://huggingface.co/MiniMaxAI/MiniMax-H3) & [multimodalart/MiniMax-H3-Pruned](https://huggingface.co/multimodalart/MiniMax-H3-Pruned)
- **2 步免解码器蒸馏与 Sol-Attn**：[Lakonik/pi-H3](https://huggingface.co/Lakonik/pi-H3) & [Lakonik/LakonLab](https://github.com/Lakonik/LakonLab)

---

## ⚠️ 免责声明

本项目仅供实时生成式音视频模型（T2VA）与低延迟流媒体播控架构研究学习使用。若面向公网开放观众自由点播，请根据当地法律法规自行配置提示词安全过滤与访问限流策略。
