<h1 align="center">🎬 AI Anything-Cinema (24AINEWS) — 単一GPU 24時間リアルタイム 720p AI 万物リクエスト映画館</h1>

<p align="center">
  <a href="README.md">English</a> &nbsp;|&nbsp; <a href="README.zh-CN.md">简体中文</a> &nbsp;|&nbsp; <strong>日本語</strong>
</p>

<p align="center">
  <a href="https://www.nvidia.com/"><img src="https://img.shields.io/badge/GPU-RTX%20PRO%206000%20Blackwell%2096GB-76B900?style=flat-square&logo=nvidia" alt="GPU"></a>
  <img src="https://img.shields.io/badge/Realtime%20T2VA-4.56s%20%2F%205.17s%20shot%20(720p%20HD)-2563EB?style=flat-square" alt="Speed">
  <img src="https://img.shields.io/badge/Audio-32kHz%20Stereo%20Foley%20%2B%20日%2F中%2FEN%20Dialogue-EF4444?style=flat-square" alt="Audio">
  <img src="https://img.shields.io/badge/Live%20Prompt%20Latency-~10--13s-F97316?style=flat-square" alt="Latency">
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-22C55E?style=flat-square" alt="License"></a>
</p>

> **固定背景なし・外部 TTS 不要。単一の 96GB RTX PRO 6000 Blackwell GPU だけで 24時間365日リアルタイム生成上映を続ける「AI 万物オンデマンド映画館」です。**
>
> **MiniMax-H3 Pruned (`Pure T2VA`)** + スタンフォード発 **Lakonik/pi-H3（2ステップ・デコーダレス DWD 蒸留）** + **Blackwell ネイティブ `Sol-Attn (cute_sm120)`** + **GPU FidelityFX CAS 720p 超解像シャープ化** + **第9世代ハードウェア `h264_nvenc`** により、**`5.17秒`（124フレーム / 24fps / ネイティブ `960×544` → `1280×720` HD）** の映画カットをわずか **`4.56〜4.72秒`** でリアルタイム生成。ネイティブ **`32kHz` ステレオ環境効果音（フォーリー）・BGM・日本語／中国語／英語のキャラクター台詞** まで一括同時出力し、視聴者が入力した自由なプロンプトが **約 `10〜13秒`** で生放送スクリーンに上映されます。

| 🐱 厳選チャンネル実写キャプチャ：月面で火鍋を食べる宇宙飛行士トラ猫 (`4.57s`) | 🦖 視聴者リクエスト実写キャプチャ：満員電車でスマホを見るスーツ姿のティラノサウルス (`4.56s`) |
| :---: | :---: |
| ![月面火鍋の猫](assets/demo_moon_cat.jpg) | ![満員電車のティラノサウルス](assets/demo_subway_trex.jpg) |

---

## ✨ 主な特徴

- **純粋 `T2VA` による無限ワールド生成**：固定アンカー静止画の制約を撤廃（`image=None, last_image=None`）。毎カット `5.17秒` ごとに全く新しいカメラワーク・ライティング・物理アクションを持つ映画シーン（癒し動物・サイバーパンク・劇場版アニメ・SF巨大メカ・深夜屋台など）を生成します。
- **`32kHz` ステレオ効果音＋三か国語キャラクター発話の完全同時生成**：わずか 2 ステップの拡散推論で映像・フォーリー効果音（グツグツ煮える鍋、雨夜のドリフト音、日本刀の斬撃音、キーボード打鍵音など）・BGM・`<d>[Japanese | Mandarin | English]</d>` リップシンク台詞を同時出力。
- **GPU 負荷ゼロの瞬時フォーリー＆脚本ディレクター (`director_rules.py`)**：HTTP スレッド上で `約0.4秒`（VRAM 消費 `0 GiB`）でカギ括弧「…」内の台詞抽出、映像描写の英語シネマティック変換、4つの画風切替（🎬 実写映画 / 🎌 日本アニメ / 😂 コメディ / 🌌 SF・ファンタジー）、11種のステレオ音響マッチングを実行。無停止ホットリロードにも対応。
- **ネイティブ `960×544` + GPU FidelityFX CAS `1280×720` HD パイプライン**：`832×480` 比でネイティブ画素数を **+31%** 向上させ、先頭6層を密アテンションに保つことで構図とディテールを強化。GPU 上で厳密な `16:9` クロップ＋`Bicubic`＋**AMD FidelityFX CAS** を `約0.035秒` で処理し、`h264_nvenc`（`High@L4.1`, `3.5 Mbps`）で高画質配信します。
- **日・中・英 フル対応レスポンシブ映画館 UI**：ワンクリック言語スイッチャー（`中 | 日 | EN`、ブラウザ言語自動判定＆`?lang=ja|zh|en` 対応）を内蔵し、PC でも iPhone Safari でも快適に視聴・監督リクエストが可能です。

---

## 📊 単一 RTX PRO 6000 Blackwell (96GB) 実測パフォーマンス

| 項目 | 実測値（720p T2VA シネマ） | 技術メモ |
| :--- | :--- | :--- |
| **ハードウェア** | `NVIDIA RTX PRO 6000 Blackwell` (`95.0 GiB`, `SM 12.0`) | CUDA 13.0 · PyTorch `2.12+cu130` · CUTLASS CuTe DSL |
| **ネイティブ生成 → 配信解像度** | **`960×544` (`0.52 MP`) → `1280×720` (`720p HD`)** | 厳密 `16:9` (`960×540`) + GPU `Bicubic + FidelityFX CAS` (`~0.035s`) |
| **1カット (`5.17秒`) GPU 生成時間** | **`4.56 〜 4.72 秒`**（124フレーム @ 24fps + 32kHz ステレオ） | **`1.10× 〜 1.13×` リアルタイム**、常時バッファ `8/8` 満杯維持 |
| **脚本構成 + テキスト符号化** | **`約 0.45 秒` (HTTP Director) + `約 0.22 秒` (`Qwen3-VL-32B` FP8)** | 不要な 3D Video VAE を完全除外し起動高速化＆省メモリ化 |
| **映像エンコーダ** | **Blackwell 第9世代 `h264_nvenc` (`High@L4.1`, `3.5 Mbps`)** | Bフレーム 0、`2 × 2.583秒` 単調増加 PTS MPEG-TS 分割 |
| **視聴者投稿からオンエアまでの遅延** | **`約 10 〜 13 秒`**（ライブ実測 `13.11秒`） | キュー先頭割り込み＋非同期 NVENC＋低遅延 HLS 同期 |
| **無瞬断ホットリスタート** | **単調増加 `#EXT-X-MEDIA-SEQUENCE` + `#EXT-X-DISCONTINUITY`** | サーバ再起動時もブラウザ側 `404` ゼロ・リロード不要で継続再生 |

*(旧 `832×480` 構成時のハードウェアベンチマーク記録は [outputs/benchmark_report.json](outputs/benchmark_report.json) にアーカイブされています。)*

---

## 🏗️ システムアーキテクチャ

```mermaid
flowchart LR
    A["厳選 24/7 シネマチャンネル\n(all / cute / scifi / cinema)"] --> C["ScriptService\n4チャンネル編成 + 最優先キュー"]
    B["視聴者リアルタイム投稿 (日 / 中 / EN)\n自由な情景 + 「セリフ」 + 4画風"] -->|director_rules.py\n0-GPU 瞬時絵コンテ＆効果音設計| C

    C --> D["RenderWorker (96GB ゼロオフロード T2VA)\nQwen3-VL-32B FP8 + pi-H3 2-Step DWD\n先頭6層Dense + Sol-Attn cute_sm120 + AOT"]
    D -->|960x544 + 32kHz ステレオ\nGPU Bicubic + FidelityFX CAS| E["1280x720 Pinned Memory\n3スロット・リングバッファ"]

    E --> F["HLSStreamer (非同期 NVENC)\nh264_nvenc High@L4.1 3.5Mbps\n40ms 音声クロスフェード + 2x 2.583s TS"]
    F --> G["live.m3u8 リアルタイム送出\n(連番継承 + 0秒ポスターブリッジ)"]
    G --> H["FastAPI + Uvicorn\n/hls/live.m3u8 · /api/inject · /api/mode"]
    H --> I["Cloudflare HTTP/2 Tunnel\n日/中/EN PC・スマホ対応 720p シネマ"]
```

---

## 🔬 エンジニアリングのポイント

1. **純粋 `T2VA` モードでの 3D Video VAE 完全スキップ**：`image=None` かつ `last_image=None` のため、`MiniMaxH3AutoVaeEncoderStep` は不要です。`render_worker.py` で初期化前に `vae_encoder` を除外し、`AutoencoderKLMiniMaxH3` のロード自体を省くことでコールドスタート時間と VRAM 使用量を削減しています。
2. **なぜ `Qwen3-VL-32B.generate()` ではなく `director_rules.py` を使うのか？**：`multimodalart/MiniMax-H3-Pruned` に同梱されている `Qwen3-VL-32B` は軽量化のため `lm_head` がゼロ化されており、自己回帰生成を呼ぶとドットのみを出力します。そのため `director_rules.py` により GPU を一切ブロックせず `約0.4秒` で台詞タグ `<d>[Japanese|Mandarin|English]</d>` とフォーリー音響記述を組み立てています。
3. **Blackwell `h264_nvenc` 最小解像度プローブ修正**：Blackwell 世代の NVENC は `145×49` 未満のテストフレームを拒否するため、`detect_nvenc()` を `256×256` プローブへ修正しハードウェアエンコードを確実に有効化しました。
4. **AOT コンパイルパスの自動検出**：`_resolve_lakonlab_demo_dir()` が `LAKONLAB_DEMO`・編集可能インストール先・`/content/LakonLab/demo`・`/tmp/LakonLab/demo`・`~/LakonLab/demo` を自動探索するため、Colab でも独立 Linux サーバでもそのまま AOT 高速化が機能します。

---

## 📁 ディレクトリ構成

```text
24AINEWS/
├── README.md                    # 英語ドキュメント（デフォルト）
├── README.zh-CN.md              # 簡体字中国語ドキュメント
├── README.ja.md                 # 日本語ドキュメント（本ファイル）
├── LICENSE                      # MIT License
├── requirements.txt             # 軽量 Python 依存関係リスト
├── deploy_live_tv_on_g4.py      # Colab G4 + Cloudflare Tunnel チャンク分割ワンクリックデプロイ
├── assets/
│   ├── cinema_poster.png        # 1280x720 シネマ待機＆トップポスター画像
│   ├── demo_moon_cat.jpg        # ライブ実測キャプチャ：月面火鍋のトラ猫宇宙飛行士
│   └── demo_subway_trex.jpg     # ライブ実測キャプチャ：視聴者投稿・満員電車のティラノサウルス
├── outputs/
│   └── benchmark_report.json    # RTX PRO 6000 Blackwell (96GB) ハードウェアベンチマーク記録
└── live_tv/
    ├── director_rules.py        # 0-GPU 日/中/英 瞬時脚本構成・台詞抽出・11種フォーリー効果音ディレクター
    ├── script_service.py        # 4つの厳選 24/7 シネマチャンネル＋視聴者優先キュー
    ├── hls_streamer.py          # 720p NVENC エンコード、40ms クロスフェード、2.583秒単調PTS HLS
    ├── render_worker.py         # 96GB ゼロオフロード純 T2VA エンジン (960x544 -> 720p CAS + Sol-Attn + AOT)
    ├── server.py                # FastAPI 制御サーバ（HLS 配信、レート制限付き投稿、チャンネル切替、状態 API）
    └── web/
        └── index.html           # 日/中/EN 三か国語対応 24/7 AI 万物リクエスト映画館 Web アプリ
```

---

## 🚀 クイックスタート

### 動作要件
- **推奨 GPU**：`SM 90 / SM 100 / SM 120` 対応かつ VRAM **80 GB 以上**（**NVIDIA RTX PRO 6000 Blackwell 96GB** / **H100 80GB** / **Colab G4**）。
- **空きディスク容量**：150 GB 以上推奨（初回起動時に Hugging Face から約 92 GiB の重みをキャッシュ）。
- **必須ツール**：`ffmpeg`（`h264_nvenc` 対応推奨）、`git`。

### 方法 A：Linux GPU サーバ / RunPod / Vast.ai での直接起動

```bash
git clone https://github.com/lufeihb1996/24AINEWS.git
cd 24AINEWS

pip install -r requirements.txt

# LakonLab[sol] のインストール（CUDA 13 Blackwell では nvidia-cutlass-dsl[cu13] が必須）
git clone --depth 1 https://github.com/Lakonik/LakonLab.git /tmp/LakonLab
pip install --no-build-isolation "nvidia-cutlass-dsl[cu13]" -e "/tmp/LakonLab[sol]"

# 24/7 AI 万物シネマを起動（ポート 8765、/tmp/LakonLab/demo の AOT も自動認識）
export PI_H3_LIVE_DIR=$(pwd)/live_tv
export PI_H3_ANCHOR=$(pwd)/assets/cinema_poster.png
export PI_H3_MODE=all          # チャンネル: all | cute | scifi | cinema

cd live_tv
uvicorn server:app --host 0.0.0.0 --port 8765
```

ブラウザで `http://<サーバIP>:8765`（`?lang=ja` で日本語固定可）を開きます。外部公開は `cloudflared tunnel --protocol http2 --url http://127.0.0.1:8765` で即座に行えます。

### 方法 B：Google Colab G4 (RTX PRO 6000 96GB) へワンクリックデプロイ

```bash
python deploy_live_tv_on_g4.py
```

---

## 🔌 API リファレンス

| エンドポイント | メソッド | 機能 |
| :--- | :--- | :--- |
| `/` | `GET` | 日/中/EN 対応レスポンシブ 24/7 AI 万物リクエスト映画館画面 |
| `/hls/live.m3u8` | `GET` | 720p HD 低遅延 HLS プレイリスト（`2.583秒` 独立 MPEG-TS セグメント） |
| `/api/status?vid=<id>` | `GET` | 配信状態・現在チャンネル・視聴者数・上映中シーン・待機リスト＆履歴を取得 |
| `/api/inject` | `POST` | 視聴者シーン投稿：`{"text": "雨の屋台でラーメンを出す店主「お待ちどう！」", "style": "cinema \| anime \| funny \| scifi", "category": "🎬 視聴者監督"}` |
| `/api/mode` | `POST` | 24/7 チャンネル切替：`{"mode": "all" \| "cute" \| "scifi" \| "cinema"}` |
| `/api/poster` | `GET` | 1280×720 シネマポスター画像（`image/png`） |

---

## 🙏 謝辞

- **マルチモーダル映像音声モデル**：[MiniMaxAI/MiniMax-H3](https://huggingface.co/MiniMaxAI/MiniMax-H3) / [multimodalart/MiniMax-H3-Pruned](https://huggingface.co/multimodalart/MiniMax-H3-Pruned)
- **2ステップ DWD 蒸留 & Sol-Attn**：[Lakonik/pi-H3](https://huggingface.co/Lakonik/pi-H3) / [Lakonik/LakonLab](https://github.com/Lakonik/LakonLab)

---

## ⚠️ 免責事項

本リポジトリはリアルタイム映像音声同時生成（`T2VA`）および低遅延 HLS 配信アーキテクチャの技術研究を目的としています。一般公開して視聴者からの自由プロンプトを受け付ける場合は、各地域の法令に従いコンテンツモデレーションおよびレート制限を導入してください。
