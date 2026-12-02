<h1 align="center">📺 24AINEWS — 単一GPU 24時間リアルタイム三か国語 AI ライブテレビ局</h1>

<p align="center">
  <a href="README.md">English</a> &nbsp;|&nbsp; <a href="README.zh-CN.md">简体中文</a> &nbsp;|&nbsp; <strong>日本語</strong>
</p>

<p align="center">
  <a href="https://www.nvidia.com/"><img src="https://img.shields.io/badge/GPU-RTX%20PRO%206000%20Blackwell%2096GB-76B900?style=flat-square&logo=nvidia" alt="GPU"></a>
  <img src="https://img.shields.io/badge/Realtime%20Speed-1.29x%20(3.99s%20%2F%205.17s%20clip)-2563EB?style=flat-square" alt="Speed">
  <img src="https://img.shields.io/badge/Languages-日本語%20%7C%20中文%20%7C%20English-EF4444?style=flat-square" alt="Languages">
  <img src="https://img.shields.io/badge/Viewer%20Shoutout%20Latency-~8--10s-F97316?style=flat-square" alt="Latency">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-22C55E?style=flat-square" alt="License"></a>
</p>

> **外部 TTS 不要・リップシンク後処理不要。単一の 96GB RTX PRO 6000 Blackwell GPU だけで 24時間365日リアルタイム生放送を続ける、エンドツーエンド映像＋音声同時生成 AI テレビ局システムです。**
>
> **MiniMax-H3 Pruned (`FL2VA`)** + スタンフォード発 **Lakonik/pi-H3（2ステップ・デコーダレス DWD 蒸留）** + **Blackwell ネイティブ `Sol-Attn (cute_sm120)`** + **PyTorch AOTInductor** を組み合わせ、**`5.17秒`（124フレーム / 24fps / 832×480）のスタジオ映像とネイティブ `32kHz` ステレオアナウンス音声をわずか `3.99秒`（生速度 `1.295×` / ネット `1.205×` リアルタイム）** で生成します。日本語・中国語・英語のリアルタイム RSS ニュース取得、視聴者からのメッセージ送信後 **`約8〜10秒`** での生読み上げ、**無停止でのキャスター切り替え**、iPhone Safari 対応の低遅延 HLS 配信に対応しています。

| 🍷 バーガンディ夜間キャスター（デフォルト） | 🤍 アイボリースタジオキャスター（ワンクリック切替） |
| :---: | :---: |
| ![バーガンディキャスター](assets/anchor_burgundy.png) | ![アイボリーキャスター](assets/anchor_ivory.png) |

---

## ✨ 主な特徴

- **映像・音声の完全同時生成**：外部 TTS や Wav2Lip を使わず、わずか 2 ステップの拡散推論で 24fps 映像・自然な口の動き・表情・`32kHz` ステレオ放送音声を一括生成。
- **単一 96GB VRAM ゼロオフロード超リアルタイム**：全モデル（`Qwen3-VL-32B` + `MiniMax-H3 DiT` + `DWD` + `Audio VAE`）を FP8 で VRAM 常駐（使用量 **`56.9〜59.4 / 95.0 GiB`**、余裕 35 GiB 以上）。460 セグメント以上（約40分連続稼働）で OOM ゼロ・待機スレート切替ゼロを実証済み。
- **日本語・中国語・英語の三か国語シームレス対応**：NHK ニュース風の落ち着いた日本語・中国語・英語チャンネルおよび三か国語ローテーションに対応。NHKニュース・GIGAZINE・BBC・Hacker News・The Verge・36Kr などの RSS を自動取得。
- **視聴者リクエストを約 `8〜10秒` で生放送読み上げ**：`2.583秒` iOS 対応マイクロ TS 分割＋先頭割り込みファストパス＋低遅延 `hls.js` 同期により、入力から生読み上げまでの遅延を 20秒超から **約 8〜10 秒** へ大幅短縮。ニックネーム付きテロップ表示と 1 秒カウントダウン追跡も内蔵。
- **無停止でのマルチキャスター熱切替**：画像コンテンツ指紋ベースのアンカー VAE キャッシュにより、配信を止めずにワンクリックでキャスター衣装・スタジオ背景をリアルタイム切替可能。
- **スマホ・iPhone Safari 最適化 UI**：モバイル表示時は上部固定のフル幅動画＋テロップを画面下部に独立配置し、キャスターの顔・口元を一切遮りません。厳格な `H.264 Main@L3.1`・B フレーム 0・単調増加 PTS で iOS ネイティブ再生のブラックアウトを防止。

---

## 📊 単一 RTX PRO 6000 Blackwell (96GB) 実測ベンチマーク

生データは [outputs/benchmark_report.json](outputs/benchmark_report.json) を参照（`832×480 @ 24fps`、`124フレーム = 5.167秒`、`2-Step DWD`、`CUDA 13.0`、`PyTorch 2.12.1+cu130`）：

| 評価項目 | 実測値 | 備考 |
| :--- | :--- | :--- |
| **ハードウェア** | `NVIDIA RTX PRO 6000 Blackwell` (`95.0 GiB`, `SM 12.0`) | AMD EPYC 9B45 (48 vCPU) / 176 GiB RAM |
| **1クリップ生レンダリング（5.17秒分）** | **`3.991 秒`** (`3.964s 〜 4.011s`) | **`1.295×` リアルタイム**（`Sol-Attn cute_sm120` + `AOTInductor`） |
| **Qwen3-VL-32B テキスト符号化** | **`0.171 〜 0.297 秒 / 文`** | バッチ先行符号化込で **`4.287 秒`（`1.205×` ネットリアルタイム）** |
| **CPU エンコード込エンドツーエンド** | **`約 4.54 秒`** (`libx264 veryfast` `0.25s`) | NVENC なしでも **`1.14×` リアルタイム** を維持 |
| **常駐 VRAM / 推論ピーク VRAM** | **`55.15 GiB` / `59.42 GiB`** | **`35.6 GiB`** の安全マージン、CPU オフロード完全ゼロ |
| **AOTInductor コンパイル時間** | 初回 `90.2 秒` → 再起動時 **`約 2 秒`** | `~/.cache/lakonlab/aot/*.pt2` にディスクキャッシュ |
| **シームレスアンカー帰着誤差 (MSE)** | Frame 0 **`0.0014`** · Frame 123 **`0.0011`** | クリップ境界のジャンプカットなし |
| **英語音声認識精度 (`faster-whisper`)** | **WER = `0.0%`**（5/5 本完全一致） | `large-v3-turbo` による 32kHz ネイティブ音声検証 |
| **中国語音声認識精度 (`faster-whisper`)** | **実質 CER = `0.8%`**（113文字中同音字1字のみ） | `zhconv` 簡体字正規化後、発音誤りゼロ |
| **日本語リアルタイム運用精度** | **CER = `2.9%`**（`4.04秒 / 本`） | ネイティブ `[Japanese]` タグによる明瞭なアナウンス |
| **Whisper 検品負荷** | **VRAM `0 GiB`** / `1.2秒 / 本` (CPU `int8`) | GPU 推論と完全非同期並列実行 |
| **連続稼働耐久テスト** | **466+ クリップ（約40分連続生配信）** | 待機スレート介入 `0` 回、`4.05秒/本` で安定推移 |

---

## 🏗️ システムアーキテクチャ

```mermaid
flowchart LR
    A["リアルタイム RSS 取得\n(NHK / GIGAZINE / BBC / 36Kr)"] --> C["ScriptService\n5.17秒自動分割 + 優先キュー"]
    B["視聴者リアルタイム投稿\n(日 / 中 / 英 + ニックネーム)"] -->|最優先先頭挿入| C

    C --> D["RenderWorker (96GB ゼロオフロード常駐)\nQwen3-VL-32B FP8 + pi-H3 2-Step DWD\nSol-Attn cute_sm120 + AOTInductor"]
    M["マルチキャスター画像\n(コンテンツ指紋 VAE キャッシュ)"] --> D

    D -->|4.0秒で124フレーム+32kHz音声出力| E{"視聴者ファストパス?"}
    E -->|はい: ブロック検品スキップ| G["HLSStreamer\n40msクロスフェード + RMS音量正規化"]
    E -->|いいえ: 通常ニュース| F["QCGate (非同期 CPU)\nfaster-whisper int8 + MSE/フリッカー検知"]
    F -->|不合格は再生成| C
    F -->|合格| G

    G -->|H.264 Main@L3.1 Bフレーム0\n2x 2.583秒 単調PTS TS分割| H["live.m3u8 リアルタイム送出クロック\n(バッファ枯渇時スレート自動補完)"]
    H --> I["FastAPI + Uvicorn (:8765)\n/hls/live.m3u8 · /api/inject · /api/anchor"]
    I --> J["Cloudflare Tunnel (HTTP/2)\nPC hls.js / iPhone Safari ライブスタジオ"]
```

---

## 🔬 コア技術の詳細解説

### 1. 単一 GPU で 4 秒切りを実現する推論最適化スタック
- **デコーダレス 2 ステップ蒸留 (`Lakonik/pi-H3 2-Step DWD`)**：極めて重い 3D Video VAE デコーダを廃し、2 ステップ目の末尾に軽量な **DWD Pixel Refiner** を接続して直接ピクセルを予測（`FlowEulerODEScheduler`：映像 `shift=12.0`、音声 `shift=3.0`、`max_raw_t=0.93`）。
- **CPU 先行 FP8 W8A8 量子化**：`Qwen3-VL-32B` および `MiniMax-H3-Pruned` + `pi-H3` の固定線形層を CPU 上で Triton `FrozenFP8Linear` へ量子化（`lora` / `adaln_proj` / `norm_out` / `proj_out` / `dwd_linear_head` は高精度維持）してから `.to("cuda")` することで、ロード時の VRAM スパイクを完全に防止。
- **Blackwell ネイティブ疎アテンション (`Sol-Attn cute_sm120`)**：`nvidia-cutlass-dsl[cu13]`（CUTLASS CuTe DSL 4.8 + CUDA 13.0）により Transformer 第 2 層以降を `MiniMaxH3SolAttnProcessor` に置換し、長系列動画のアテンションを 3 倍以上高速化。
- **リージョナル `PyTorch AOTInductor` コンパイル**：DiT ブロック・DWD リファイナ・Audio VAE デコーダを `.pt2` バイナリへコンパイル＆ディスク永続化し、再起動時の起動時間を数秒へ短縮。
- **二重キャッシュ最適化**：① テンソル指紋によるアンカー画像 VAE 潜在変数キャッシュ（毎クリップの再符号化を 100% 省略＆マルチキャスター対応）；② 通常ニュースのバッチ事前符号化と視聴者投稿時の即座割り込み。

### 2. 5.17秒クリップを途切れなく繋ぐ放送送出技術
- **Zero-Cut Anchor Chaining（始点・終点アンカー固定）**：MiniMax-H3 のフレーム数制約 $17n + 5$（$n = 7 \Rightarrow 124$ フレーム @ 24fps = `5.167秒`）に厳密準拠し、同一の口を閉じた穏やかな笑顔のスタジオ静止画を `image`（先頭フレーム）と `last_image`（最終フレーム）の双方へ指定。境界 MSE `0.0011` のピクセル一致でカット感のない連続放送を実現。
- **シームレス音声処理**：NumPy による RMS ラウドネス正規化＋前クリップ末尾 **`40ms`（1280 サンプル @ 32kHz）** と次クリップ先頭 `40ms` のリニアクロスフェードで継ぎ目のクリックノイズを除去。
- **VRAM 消費ゼロの非同期 CPU 品質ゲート (`qc_gate.py`)**：CPU 12 スレッド上で `faster-whisper (large-v3-turbo, int8)` を並列稼働させ、GPU が次クリップを生成している裏で文字誤り率（CER/WER）・アンカー帰着 MSE・輝度フリッカーを検査。

### 3. 約 `8〜10秒` の低遅延化と iPhone Safari 完全対応
- **2× `2.583秒` マイクロ TS 分割 (`hls_streamer.py`)**：モデル出力は品質最適の 124 フレームを維持しつつ、`-profile:v main -level 3.1 -bf 0 -g 62 -keyint_min 62 -sc_threshold 0` で 2 つの独立した `2.5833秒` MPEG-TS（`#EXT-X-TARGETDURATION:3` / `#EXT-X-INDEPENDENT-SEGMENTS`）に分割。
- **マイクロ秒精度の単調増加 PTS**：初期 PTS を `1.000秒` から開始し AAC プライミング（`-32ms`）による時刻クランプズレを排除。iPhone Safari の AVPlayer でも映像フリーズ・ブラックアウトを起こさず安定再生します。
- **低水位スレート自動補完**：万一バッファが空になった場合も GPU を一切使わない FFmpeg スタジオ待機スレートを自動挿入し、配信切断を防ぎます。

### 4. 実運用で解消済みの環境トラップ
1. **Python 3.13 PEP 667 問題**：`LakonLab/setup.py` および `mmcv==1.6.1/setup.py` の `locals()['__version__']` エラーを自動パッチ。
2. **Colab プリインストール `torchao 0.10.0` と `peft 0.20.0` の競合**：競合パッケージの自動アンインストールを組み込み済み。
3. **PyAV 17 `metadata_errors` および `ctranslate2` CUDA 13 `libcublas.so.12` 欠損**：インメモリ 16kHz PCM 変換＋CPU `int8` 推論で完全回避。

---

## 📁 ディレクトリ構成

```text
24AINEWS/
├── README.md                    # 英語ドキュメント（デフォルト）
├── README.zh-CN.md              # 簡体字中国語ドキュメント
├── README.ja.md                 # 日本語ドキュメント（本ファイル）
├── LICENSE                      # MIT License
├── requirements.txt             # Python 依存関係
├── milestone1_benchmark.py      # 単一 GPU 10 クリップ速度＆Whisper 精度ベンチマーク
├── run_milestone1_on_g4.py      # Colab G4 リモートベンチマーク実行スクリプト
├── deploy_live_tv_on_g4.py      # Colab G4 + Cloudflare Tunnel ワンクリックデプロイ（URL維持再起動対応）
├── assets/
│   ├── anchor_burgundy.png      # 832x480 デフォルト・バーガンディ夜間キャスター画像
│   ├── anchor_ivory.png         # 832x480 アイボリースタジオキャスター画像（ライブ切替用）
│   └── anchor_neutral.png       # 832x480 フォールバック用画像
├── outputs/
│   └── benchmark_report.json    # RTX PRO 6000 Blackwell (96GB) 実測 JSON レポート
└── live_tv/
    ├── script_service.py        # 日・中・英 RSS 取得、5.17秒分割、マルチキャスター設定、優先キュー
    ├── qc_gate.py               # 非同期 CPU faster-whisper + zhconv + MSE/フリッカー検品
    ├── hls_streamer.py          # 40ms 音声クロスフェード、2.583秒 iOS 対応 HLS 送出、待機スレート
    ├── render_worker.py         # 96GB ゼロオフロード pi-H3 エンジン、VAE キャッシュ、AOT、キャスター切替
    ├── server.py                # FastAPI 制御サーバ（HLS 配信、レート制限付き投稿、視聴者数、API）
    └── web/
        └── index.html           # 技術用語ゼロの視聴者向けライブ演播スタジオ UI（PC・スマホ対応）
```

---

## 🚀 クイックスタート

### 動作要件
- **推奨 GPU**：`SM 90 / SM 100 / SM 120` 対応かつ VRAM **80 GB 以上**（**NVIDIA RTX PRO 6000 Blackwell 96GB** / **H100 80GB** / **Colab G4**）。
- **空きディスク容量**：150 GB 以上推奨（初回起動時に Hugging Face から約 95 GiB の重みをキャッシュ）。
- **必須ツール**：`ffmpeg`、`ffprobe`、`git`。

### 方法 A：Linux GPU サーバ / RunPod / Vast.ai での直接起動

```bash
git clone https://github.com/lufeihb1996/24AINEWS.git
cd 24AINEWS

pip install -r requirements.txt

# LakonLab[sol] のインストール（CUDA 13 Blackwell では nvidia-cutlass-dsl[cu13] が必須）
git clone --depth 1 https://github.com/Lakonik/LakonLab.git /tmp/LakonLab
pip install --no-build-isolation "nvidia-cutlass-dsl[cu13]" -e "/tmp/LakonLab[sol]"

# 24時間三か国語 AI ライブスタジオを起動（ポート 8765）
export PI_H3_LIVE_DIR=$(pwd)/live_tv
export PI_H3_ANCHOR=$(pwd)/assets/anchor_burgundy.png
export PI_H3_MODE=trilingual   # zh | ja | en | trilingual
cp assets/anchor_*.png live_tv/

cd live_tv
uvicorn server:app --host 0.0.0.0 --port 8765
```

ブラウザで `http://<サーバIP>:8765` を開きます（外部公開する場合は `cloudflared tunnel --protocol http2 --url http://127.0.0.1:8765` を併用してください）。

### 方法 B：Google Colab G4 (RTX PRO 6000 96GB) へワンクリックデプロイ

```bash
python run_milestone1_on_g4.py     # Milestone 1 ベンチマーク実行＆25秒デモ動画取得
python deploy_live_tv_on_g4.py     # 24/7 AI ライブ局＋Cloudflare HTTPS 公開URLを自動起動
```

---

## 🔌 API リファレンス

| エンドポイント | メソッド | 機能 |
| :--- | :--- | :--- |
| `/` | `GET` | PC・スマホ対応の 24時間リアルタイム AI 放送スタジオ画面 |
| `/hls/live.m3u8` | `GET` | 低遅延 HLS プレイリスト（`2.583秒` 独立 MPEG-TS セグメント） |
| `/api/status?vid=<id>` | `GET` | 配信状態・言語チャンネル・キャスター・視聴者数・現在テロップ・番組表を取得 |
| `/api/inject` | `POST` | 視聴者リクエスト投稿：`{"text": "読み上げ文", "lang": "auto", "category": "速報 · 名前"}` |
| `/api/mode` | `POST` | 放送言語の切替：`{"mode": "zh" \| "ja" \| "en" \| "trilingual"}` |
| `/api/anchor` | `POST` | 無停止でのキャスター切替：`{"anchor": "burgundy" \| "ivory"}` |
| `/api/poster` | `GET` | 現在オンエア中キャスターのポスター画像（`image/png`） |
| `/api/refresh_rss` | `POST` | 日・中・英の最新 RSS ニュースを手動更新 |

---

## 🙏 謝辞・関連プロジェクト

- **ベースモデル**：[MiniMaxAI/MiniMax-H3](https://huggingface.co/MiniMaxAI/MiniMax-H3) / [multimodalart/MiniMax-H3-Pruned](https://huggingface.co/multimodalart/MiniMax-H3-Pruned)
- **2ステップ DWD 蒸留 & Sol-Attn**：[Lakonik/pi-H3](https://huggingface.co/Lakonik/pi-H3) / [Lakonik/LakonLab](https://github.com/Lakonik/LakonLab)
- **音声品質検証**：[SYSTRAN/faster-whisper](https://github.com/SYSTRAN/faster-whisper)
- **インスピレーション**：[SitBackTV](https://sitback.tv)

---

## ⚠️ 免責事項

本プロジェクトはリアルタイム・マルチモーダル映像音声生成およびライブ配信パイプラインの技術検証を目的としています。同梱のキャスター画像はすべて AI により生成された架空の人物です。不特定多数へ公開運用する場合は、各地域の法令に沿ったコンテンツモデレーションおよびアクセス制御を導入してください。
