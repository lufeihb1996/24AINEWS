<h1 align="center">📺 24AINEWS — 单卡 24/7 超实时中·日·英三语 AI 互动电视台</h1>

<p align="center">
  <a href="README.md">English</a> &nbsp;|&nbsp; <strong>简体中文</strong> &nbsp;|&nbsp; <a href="README.ja.md">日本語</a>
</p>

<p align="center">
  <a href="https://www.nvidia.com/"><img src="https://img.shields.io/badge/GPU-RTX%20PRO%206000%20Blackwell%2096GB-76B900?style=flat-square&logo=nvidia" alt="GPU"></a>
  <img src="https://img.shields.io/badge/Realtime%20Speed-1.29x%20(3.99s%20%2F%205.17s%20clip)-2563EB?style=flat-square" alt="Speed">
  <img src="https://img.shields.io/badge/Languages-中文%20%7C%20日本語%20%7C%20English-EF4444?style=flat-square" alt="Languages">
  <img src="https://img.shields.io/badge/Viewer%20Shoutout%20Latency-~8--10s-F97316?style=flat-square" alt="Latency">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-22C55E?style=flat-square" alt="License"></a>
</p>

> **无需外部 TTS、无需换脸 / Wav2Lip、单张 96GB RTX PRO 6000 Blackwell 显卡即可 24/7 超实时无限连播的端到端音画一体 AI 演播厅。**
>
> 基于 **MiniMax-H3 Pruned (`FL2VA`)** + 斯坦福 **Lakonik/pi-H3 (2-Step DWD 免解码器蒸馏)** + **Blackwell 原生 `Sol-Attn (cute_sm120)`** + **PyTorch AOTInductor**，实现 **`3.99s` 渲染一条 `5.17s`（124 帧 / 24fps / 832×480）含原生 32kHz 立体声播音人声切片（裸算 `1.295×` / 净 `1.205×` 超实时）**，支持实时 RSS 新闻采编、观众打字 `~8~10 秒` 插队现场口播、**在线无重启热切双主播**、以及全终端（含 iPhone Safari / X 内置浏览器）低延迟 HLS 直播。

| 🍷 酒红明艳晚间主播（默认） | 🤍 奶白方领甜妹主播（支持直播间一键热切） |
| :---: | :---: |
| ![酒红晚间主播](assets/anchor_burgundy.png) | ![奶白甜妹主播](assets/anchor_ivory.png) |

---

## ✨ 核心特性

- **端到端音画一体原生生成**：单次 2 步扩散同时联合输出 24fps 视频画面 + 原生 32kHz 立体声播音人声 + 自然同步口型与微表情，彻底告别「TTS + 口型驱动」两段式割裂感。
- **单卡 96GB 零卸载超实时**：全套模型（`Qwen3-VL-32B` + `MiniMax-H3 DiT` + `DWD` + `Audio VAE`）FP8 常驻显存仅占 **`56.9 ~ 59.4 / 95.0 GiB`**（余量超 35 GiB），稳态连续跑 40+ 分钟 / 460+ 切片零 OOM、零垫片降级。
- **中 · 日 · 英三语原生无缝切换**：支持普通话、日本語（NHK 播报质感）、English 实时单语频道与三语轮播，并自动抓取 36氪 / 少数派 / BBC 中文 / NHK News / Gigazine / BBC Tech / Hacker News / The Verge 实时 RSS 头条。
- **观众打字 `~8~10s` 现场口播上屏**：通过 **2.583s iOS-Safe 微切片 + 队首零阻塞直通路径 + 低延迟 `hls.js` 同步**，将观众输入到主播开口播报的端到端交互延迟从传统 HLS 的 20s+ 压缩至 **~8~10 秒**，支持自定义昵称登上红色电视字幕条与 1 秒实时进度倒计时。
- **免重启在线热切多主播**：基于图像内容指纹的锚点 VAE 缓存，观众点击即可在演播厅内实时切换不同定妆照与演播室背景，无需重新加载模型或断开直播流。
- **全端适配（桌面端 + iPhone Safari / X 内置浏览器）**：移动端采用吸顶全宽视频 + 字幕条独立停靠在画面下方（100% 不遮挡主播人脸与口型），并内置严格 `H.264 Main@L3.1` 零 B 帧单调时间戳与自动防卡顿恢复。

---

## 📊 单卡 RTX PRO 6000 Blackwell (96GB) 实测基准数据

完整原始测试报告见 [outputs/benchmark_report.json](outputs/benchmark_report.json)（基于 `832×480 @ 24fps`，`124 帧 = 5.167s`，`2-Step DWD`，`CUDA 13.0`，`PyTorch 2.12.1+cu130`）：

| 测试维度 | 实测指标 | 说明 |
| :--- | :--- | :--- |
| **硬件环境** | `NVIDIA RTX PRO 6000 Blackwell` (`95.0 GiB`, `SM 12.0`) | 搭配 AMD EPYC 9B45 (48 vCPU) / 176 GiB RAM |
| **单条裸渲染耗时（5.17s 切片）** | **`3.991 s`** (`3.964s ~ 4.011s`) | **`1.295×` 裸实时速率**（`Sol-Attn cute_sm120` + `AOTInductor`） |
| **Qwen3-VL-32B 提示词编码** | **`0.171 ~ 0.297 s / 句`** | 批量预编码均摊；净耗时 **`4.287 s`（`1.205×` 净实时）** |
| **端到端含压片封装（无 NVENC）** | **`~4.54 s`** (`libx264 veryfast` 仅 `0.25s`) | **`1.14×` 端到端实时**（有硬件 NVENC 时更快） |
| **全模型常驻显存 / 推理峰值** | **`55.15 GiB` / `59.42 GiB`** | 96GB 显存仍有 **`35.6 GiB`** 安全余量，零 CPU Offload |
| **AOTInductor 编译耗时** | 首次 `90.2 s` → 二次启动 **`~2 s`（磁盘缓存复用）** | 缓存于 `~/.cache/lakonlab/aot/*.pt2` |
| **首尾锚点无缝归位误差 (MSE)** | Frame 0 **`0.0014`** · Frame 123 **`0.0011`** | 肉眼零跳帧硬切，背景与机位像素级锁定 |
| **英文语音盲测 (`faster-whisper`)** | **WER = `0.0%`** (5/5 句逐词 100% 精准) | `large-v3-turbo` 盲测原生 32kHz 音轨 |
| **中文语音盲测 (`faster-whisper`)** | **真实 CER = `0.8%`** (113 字仅 1 同音字，发音 0 错) | 含 `zhconv` 简繁归一 |
| **日语语音实时运行实测** | **CER = `2.9%`**（`4.04s/片`） | 原生 `[Japanese]` 标签驱动 NHK 播报语调 |
| **Whisper 质检显存 / 速度** | **`0 GiB` 显存** / `1.2s / 片` (CPU `int8` 并行) | 与 GPU 完全异步并行，零算力抢占 |
| **连续稳态压测** | **466+ 切片（~40 分钟连续直播）** | `SLATES = 0`（零垫片降级），`4.05s/片` 零衰减 |

---

## 🏗️ 系统架构与全链路数据流

```mermaid
flowchart LR
    A["RSS 实时采编\n(36氪 / BBC / NHK / HN)"] --> C["ScriptService\n5.17s 播音断句 + 优先队列"]
    B["观众网页实时点播\n(中 / 日 / 英 + 昵称署名)"] -->|插队队首| C

    C --> D["RenderWorker (96GB 零卸载常驻)\nQwen3-VL-32B FP8 + pi-H3 2-Step DWD\nSol-Attn cute_sm120 + AOTInductor"]
    M["多主播定妆照\n(Anchor VAE 内容指纹缓存)"] --> D

    D -->|4.0s 吐出 124 帧 + 32kHz 音频| E{"观众点播直通?"}
    E -->|是: 跳过阻塞质检| G["HLSStreamer\n40ms 跨片淡化 + RMS 归一"]
    E -->|否: 常规新闻| F["QCGate (EPYC CPU 并行)\nfaster-whisper int8 + MSE/频闪门禁"]
    F -->|不合格重试| C
    F -->|通过| G

    G -->|H.264 Main@L3.1 零 B 帧\n切为 2x 2.583s 单调 PTS TS| H["live.m3u8 实时播控时钟\n(低水位自动演播室垫片回血)"]
    H --> I["FastAPI + Uvicorn (:8765)\n/hls/live.m3u8 · /api/inject · /api/anchor"]
    I --> J["Cloudflare Tunnel (HTTP/2)\n桌面 hls.js / iPhone Safari 移动端演播厅"]
```

---

## 🔬 关键技术深度解析

### 1. 为什么单卡能跑进 4 秒？（AI 生成 + Blackwell 底层加速栈）
- **免视频 VAE 解码器蒸馏 (`Lakonik/pi-H3 2-Step DWD`)**：传统视频模型最后一步必须运行极其沉重的 3D Video VAE Decoder，而 `pi-H3 DWD` 在蒸馏出的 2 步去噪末端挂载轻量 **DWD Pixel Refiner** 直接预测像素（配合视频 `shift=12.0` + 音频 `shift=3.0` 的 `FlowEulerODEScheduler`、`max_raw_t=0.93`），单步开销大幅削减。
- **CPU 侧逐层 FP8 W8A8 量化再上卡**：加载 `multimodalart/MiniMax-H3-Pruned` 与 `pi_h3_2step_dwd_adapter` 后，在 CPU 上调用 `quantize_frozen_linears`（排除 `lora`、`adaln_proj`、`norm_out`、`proj_out`、`dwd_linear_head` 保护关键精度）转换为 Triton `FrozenFP8Linear` 再 `.to("cuda")`，彻底避免 BF16 上卡时的显存峰值 OOM。
- **Blackwell 原生稀疏注意力 (`Sol-Attn cute_sm120`)**：通过 `nvidia-cutlass-dsl[cu13]`（CUTLASS CuTe DSL 4.8 + CUDA 13.0）在 Transformer 第 2 层及之后启用 `MiniMaxH3SolAttnProcessor`，长序列视频注意力提速 3 倍以上。
- **`PyTorch AOTInductor` 区域编译**：将 DiT Block、DWD Pixel Refiner 与 Audio VAE Decoder 导出编译为原生 `.pt2` 二进制并持久化磁盘缓存，消除 Python 调度开销，重启秒加载。
- **双缓存机制**：
  1. **锚点图 VAE 内容指纹缓存**：Hook `pipe.vae.encode`，根据张量形状、精度与像素指纹缓存定妆照潜变量，100% 跳过每条切片的重复编码，并天然支持多主播热切换缓存共存；
  2. **批次预编码 + 突发抢占**：常规新闻批量编码均摊耗时仅 `0.17s/句`，一旦收到观众点播立即中断批次优先编码。

### 2. 怎么做到 5.17s 切片无缝连播成 24/7 电视台？
- **Zero-Cut Anchor Chaining（首尾同锚点闭环）**：
  - 帧数严格对齐 MiniMax-H3 时序约束 $17n + 5$（取 $n = 7 \Rightarrow 124$ 帧 @ `24fps` = `5.167s`）；
  - 每条切片都将**同一张闭嘴微笑演播室定妆照**同时作为首帧 (`image`) 与尾帧 (`last_image`)，并约束台词长度（中文 14–22 字 / 日语 16–28 字 / 英文 8–15 词），确保主播在 `4.3~4.6s` 自然念完并平滑归位闭嘴微笑；
  - 实测首帧/尾帧与定妆照 MSE 仅 `0.0011~0.0014`，切片首尾拼接肉眼无跳帧。
- **广播级音频衔接**：Numpy 实时 RMS 响度归一（目标 `0.12` RMS + `0.92` 峰值软限幅）+ 保存上一条切片末尾 **`40ms`（1280 采样点 @ 32kHz）**音频尾帧与下一条前 `40ms` 做线性交叉淡化（crossfade），彻底消除切片接缝爆音。
- **零显存异步 CPU 质检门禁 (`qc_gate.py`)**：
  - `faster-whisper (large-v3-turbo)` 以 `int8` 量化跑在 CPU（12 线程）上，利用纯 Numpy 立体声降采样 `32kHz → 16kHz`（无子进程开销），在 GPU 渲染第 `N+1` 条切片的同时并行校验第 `N` 条的错字率（中文经 `zhconv` 简繁归一）、锚点 MSE 与相邻帧亮度频闪，超阈值自动换随机种子重绘。

### 3. 怎么把互动延迟压到 `~8~10s` 并根治 iPhone Safari 黑屏？
- **2× `2.583s` 微切片低延迟 HLS (`hls_streamer.py`)**：
  - 模型仍以最优 124 帧（5.17s）出片不损画质，但编码时强制 `-profile:v main -level 3.1 -bf 0 -g 62 -keyint_min 62 -sc_threshold 0`（严格零 B 帧、第 0 帧与第 62 帧双 IDR 关键帧），并无损拆为两段 `2.5833s` MPEG-TS（`#EXT-X-TARGETDURATION:3` + `#EXT-X-INDEPENDENT-SEGMENTS`）；
  - 起始 PTS 设为 `1.000s`（规避首片 AAC `-32ms` 编码 priming 导致的时间戳偏移），实现跨切片**微秒级精确单调连续 PTS**，彻底解决 iPhone Safari AVPlayer 偶发视频解码冻结黑屏问题；
  - 前端 `hls.js` 配置 `liveSyncDurationCount: 1.3`（播放器缓冲仅 `~3.3s`）+ 观众点播走 **跳过 Whisper 阻塞 + 队首 `index 0` 插入** 直通路径，将交互总延迟从 20s+ 压进 **`~8~10 秒`**。
- **低水位「垫片回血」**：当待播缓冲见底时，播控线程自动用纯 FFmpeg 合成演播室待机垫片（0 GPU 消耗）维持 HLS 心跳不断流，让 GPU 迅速回满缓冲。

### 4. 已踩平的真实环境暗坑（附在自动化脚本中）
1. **Python 3.13 PEP 667 兼容性**：`LakonLab/setup.py` 与 `mmcv==1.6.1/setup.py` 中的 `exec(...)` + `locals()['__version__']` 在 Python 3.13 下会触发 `KeyError`，部署脚本已自动补丁为显式命名空间字典并从 PyPI 直拉 sdist 绕过 metadata hook。
2. **Colab 预装 `torchao 0.10.0` 冲突**：`peft 0.20.0` 加载 LoRA 时会因旧版 `torchao` 抛出 `ImportError`，已自动卸载冲突包。
3. **PyAV 17 `metadata_errors` 与 `ctranslate2` CUDA 13 缺 `libcublas.so.12`**：通过纯内存 16kHz PCM 输入 + CPU `int8` 推理彻底绕过两个底层库冲突，同时省下 100% 质检显存。

---

## 📁 目录结构

```text
24AINEWS/
├── README.md                    # 英文主文档（GitHub 默认首页）
├── README.zh-CN.md              # 简体中文完整文档
├── README.ja.md                 # 日语完整文档
├── LICENSE                      # MIT License
├── requirements.txt             # Python 依赖清单
├── milestone1_benchmark.py      # 单卡 10 切片（5中+5英）实时速度与 Whisper CER/WER 压测脚本
├── run_milestone1_on_g4.py      # 远程一键在 Colab G4 上执行 Milestone 1 并拉回报告/成片
├── deploy_live_tv_on_g4.py      # 远程一键部署 24/7 直播间 + Cloudflare Tunnel（支持热更新保链接）
├── assets/
│   ├── anchor_burgundy.png      # 832x480 默认酒红晚间主播定妆照
│   ├── anchor_ivory.png         # 832x480 奶白甜妹主播定妆照
│   └── anchor_neutral.png       # 832x480 兜底定妆照
├── outputs/
│   └── benchmark_report.json    # RTX PRO 6000 Blackwell (96GB) 实测完整 JSON 报告
└── live_tv/
    ├── script_service.py        # 中/日/英 RSS 采编、5.17s 播音断句、双主播提示词模板与插播队列
    ├── qc_gate.py               # 零显存 CPU faster-whisper (int8) + 简繁归一 + MSE/频闪门禁
    ├── hls_streamer.py          # 40ms 音频淡化、2.583s iOS-Safe 单调 PTS HLS 与低水位垫片回血
    ├── render_worker.py         # 96GB 零卸载 pi-H3 引擎、VAE 指纹缓存、AOTInductor 与多主播热切
    ├── server.py                # FastAPI 控制面（HLS 分发、防刷屏限流、在线人数、点播/换主播 API）
    └── web/
        └── index.html           # 零技术黑话展示级直播间 UI（桌面影院 + 手机吸顶不遮脸布局）
```

---

## 🚀 快速部署指南

### 硬件要求
- **推荐 GPU**：支持 `SM 90 / SM 100 / SM 120` 且显存 **≥ 80 GB** 的单卡（如 **NVIDIA RTX PRO 6000 Blackwell 96GB** / **H100 80GB** / **Colab G4**）。
- **磁盘空间**：首次运行需从 Hugging Face 缓存约 `~95 GiB` 底座权重（建议可用空间 ≥ 150 GB）。
- **系统依赖**：`ffmpeg`、`ffprobe`、`git`。

### 方式 A：在 Linux GPU 服务器 / RunPod / Vast.ai 本地直接启动

```bash
git clone https://github.com/lufeihb1996/24AINEWS.git
cd 24AINEWS

pip install -r requirements.txt

# 安装 LakonLab[sol]（CUDA 13 Blackwell 必带 nvidia-cutlass-dsl[cu13]）
git clone --depth 1 https://github.com/Lakonik/LakonLab.git /tmp/LakonLab
pip install --no-build-isolation "nvidia-cutlass-dsl[cu13]" -e "/tmp/LakonLab[sol]"

# 启动 24/7 三语实时 AI 演播厅（默认端口 8765）
export PI_H3_LIVE_DIR=$(pwd)/live_tv
export PI_H3_ANCHOR=$(pwd)/assets/anchor_burgundy.png
export PI_H3_MODE=trilingual   # 可选: zh | ja | en | trilingual
cp assets/anchor_*.png live_tv/

cd live_tv
uvicorn server:app --host 0.0.0.0 --port 8765
```

启动后浏览器访问 `http://<你的服务器IP>:8765`，如需公网 HTTPS 分享配合 `cloudflared tunnel --protocol http2 --url http://127.0.0.1:8765` 即可零配置穿透。

### 方式 B：通过 Google Colab G4 (RTX PRO 6000 96GB) 一键远程部署

```bash
python run_milestone1_on_g4.py     # 执行 Milestone 1 实测并拉回报告与 25s 成片
python deploy_live_tv_on_g4.py     # 一键启动 24/7 三语 AI 演播厅 + Cloudflare HTTPS 直播间
```

---

## 🔌 控制面 API 一览

| 接口 | 方法 | 说明 |
| :--- | :--- | :--- |
| `/` | `GET` | 响应式桌面/移动端 24/7 实时互动演播厅页面 |
| `/hls/live.m3u8` | `GET` | 标准低延迟 HLS 实时直播播放列表（`2.583s` 独立分片） |
| `/api/status?vid=<id>` | `GET` | 返回直播状态、当前频道/主播、在线人数、当前播报字幕、跑马灯与节目单 |
| `/api/inject` | `POST` | 观众实时点播插播：`{"text": "台词", "lang": "auto", "category": "突发快讯 · 昵称"}` |
| `/api/mode` | `POST` | 实时切换直播语言：`{"mode": "zh" \| "ja" \| "en" \| "trilingual"}` |
| `/api/anchor` | `POST` | 免重启热切主播形象：`{"anchor": "burgundy" \| "ivory"}` |
| `/api/poster` | `GET` | 返回当前在线主播高清定妆封面图 |
| `/api/refresh_rss` | `POST` | 手动立即拉取最新一轮中/日/英 RSS 热点新闻 |

---

## 🙏 致谢与上游参考

- **底座模型**：[MiniMaxAI/MiniMax-H3](https://huggingface.co/MiniMaxAI/MiniMax-H3) & [multimodalart/MiniMax-H3-Pruned](https://huggingface.co/multimodalart/MiniMax-H3-Pruned)
- **2 步免解码器蒸馏与 Sol-Attn**：[Lakonik/pi-H3](https://huggingface.co/Lakonik/pi-H3) & [Lakonik/LakonLab](https://github.com/Lakonik/LakonLab)
- **语音质检**：[SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- **产品灵感**：[SitBackTV](https://sitback.tv) 24/7 实时生成式 AI 电视实验

---

## ⚠️ 免责声明

本项目仅供 AI 实时多模态音视频生成与流媒体播控技术研究与学习交流使用。项目内置主播形象均为 AI 合成虚拟人物；若对外公开部署互动点播功能，请自行根据当地法规增加内容安全审核与频率限制。
