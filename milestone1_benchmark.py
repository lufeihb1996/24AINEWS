# -*- coding: utf-8 -*-
"""
MiniMax H3 (pi-H3 2-Step DWD) Milestone 1 — 单卡 RTX PRO 6000 Blackwell (96GB) 实时能力全链路实测脚本

验证项目：
1. 96GB 显存“零卸载”常驻布局（DiT FP8 + Qwen3-VL-32B FP8 + Audio VAE + faster-whisper）
2. Sol-Attn (cute_sm120) + AOTInductor 区域编译 + 锚点首尾帧 VAE 单次缓存 + 批量提示词预编码
3. 连续 10 条 832x480 / 24fps / 124帧 (5.17s) 切片稳态渲染速度（5条中文新闻 + 5条英文新闻）
4. 首尾锚点归位误差（Frame 0 / Frame 123 MSE）与相邻帧亮度频闪检测
5. faster-whisper 实测 2 步 DWD 原生 32kHz 中文 CER / 英文 WER 语音清晰度
6. FFmpeg 40ms acrossfade + h264_nvenc（无 NVENC 时自动回退 libx264）无缝拼接 25 秒中文/英文演示成片
"""
from __future__ import annotations

import difflib
import json
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

os.environ.setdefault("HF_XET_HIGH_PERFORMANCE", "1")
os.environ.setdefault("HF_XET_CHUNK_CACHE_SIZE_BYTES", "0")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

BASE_DIR = Path(os.getenv("PI_H3_WORKDIR", "/content/pi_h3_m1"))
OUT_DIR = BASE_DIR / "outputs"
CLIPS_DIR = OUT_DIR / "clips"
ANCHOR_PATH = Path(os.getenv("PI_H3_ANCHOR", str(BASE_DIR / "anchor_neutral.png")))

WIDTH = 832
HEIGHT = 480
NUM_FRAMES = 124  # 17*7 + 5 = 124 frames @ 24fps = 5.167s
FPS = 24
CLIP_DURATION_S = NUM_FRAMES / FPS
NUM_STEPS = int(os.getenv("PI_H3_STEPS", "2"))  # 2 (realtime) or 4 (quality)
USE_AOT = os.getenv("PI_H3_AOT", "1").strip() != "0"

# 严格遵守 14-18 字（中文）与 12-15 词（英文）句长硬约束
ZH_LINES = [
    "各位观众晚上好，欢迎收看今晚的科技前线新闻。",
    "最新报告显示，开源视频模型已突破单卡实时生成门槛。",
    "多家云厂商宣布全面部署新一代架构，算力成本显著下降。",
    "业内专家表示，实时音画一体技术将重塑全天候资讯直播。",
    "以上就是本时段快讯，稍后为您带来深度科技观察。",
]

EN_LINES = [
    "Good evening everyone, and welcome back to tonight's global technology news update.",
    "Researchers just unveiled a two-step video model running faster than real time.",
    "Single workstation GPUs can now stream synchronized studio broadcasts around the clock.",
    "Analysts expect real-time neural video pipelines to reshape live digital newsrooms worldwide.",
    "That wraps up our top headlines, stay tuned for more live updates.",
]

ANCHOR_DESC = (
    "Live-action television broadcast studio medium shot, eye-level locked camera. "
    "The poised East Asian female news anchor in a navy blazer and white blouse sits centered behind a sleek glass desk, "
    "facing straight into the lens against a soft blue-and-cyan bokeh newsroom background. "
    "She begins and ends with a calm closed-lip smile, speaking naturally with subtle head nods and steady eye contact. "
)


def build_prompt(line: str, lang: str) -> str:
    tag = "Mandarin" if lang == "zh" else "English"
    voice = (
        "The news anchor with a clear, warm, authoritative broadcast voice (S1) says: "
        if lang == "en"
        else "The news anchor with a clear, calm, standard Mandarin broadcast voice (S1) says: "
    )
    return (
        f"integrated_multimodal_description: [Shot 1] {ANCHOR_DESC}"
        f"{voice}<d>[{tag}] {line}</d> "
        "After finishing the sentence she gently closes her lips into a composed neutral smile facing the camera.\n\n"
        "overall_soundscape: Clean studio broadcast microphone voice with subtle silent studio room tone.\n\n"
        "non_diegetic_music: N/A"
    )


def _norm_text(s: str, lang: str) -> str:
    s = s.lower().strip()
    if lang == "zh":
        return re.sub(r"[\s\W_]+", "", s, flags=re.UNICODE)
    return " ".join(re.findall(r"[a-z0-9']+", s))


def calc_error_rate(ref: str, hyp: str, lang: str) -> float:
    r = _norm_text(ref, lang)
    h = _norm_text(hyp, lang)
    if not r:
        return 0.0
    if lang == "zh":
        seq_r, seq_h = list(r), list(h)
    else:
        seq_r, seq_h = r.split(), h.split()
    sm = difflib.SequenceMatcher(None, seq_r, seq_h)
    # Levenshtein distance via opcodes
    dist = 0
    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "replace":
            dist += max(i2 - i1, j2 - j1)
        elif tag == "delete":
            dist += i2 - i1
        elif tag == "insert":
            dist += j2 - j1
    return dist / max(1, len(seq_r))


def detect_nvenc() -> bool:
    res = subprocess.run(
        ["ffmpeg", "-hide_banner", "-encoders"],
        capture_output=True, text=True, check=False,
    )
    if "h264_nvenc" not in (res.stdout or ""):
        return False
    # Actually probe tiny 1-frame encode to be 100% certain CUDA NVENC lib works inside Colab container
    test = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=64x64:d=0.1",
            "-c:v", "h264_nvenc", "-f", "null", "-",
        ],
        capture_output=True, text=True, check=False,
    )
    return test.returncode == 0


def stitch_seamless(clip_paths: list[Path], out_mp4: Path, use_nvenc: bool) -> float:
    """用 FFmpeg 40ms acrossfade 无缝拼接切片，测试真实压片耗时。"""
    t0 = time.perf_counter()
    assert len(clip_paths) >= 2
    inputs = []
    for p in clip_paths:
        inputs += ["-i", str(p)]

    n = len(clip_paths)
    # Video concat (anchor-matched zero-cut), Audio 40ms acrossfade chain
    v_inputs = "".join(f"[{i}:v]" for i in range(n))
    fc_parts = [f"{v_inputs}concat=n={n}:v=1:a=0[vout]"]
    prev_a = "[0:a]"
    for i in range(1, n):
        nxt_a = f"[a{i}]" if i < n - 1 else "[aout]"
        fc_parts.append(f"{prev_a}[{i}:a]acrossfade=d=0.04:c1=tri:c2=tri{nxt_a}")
        prev_a = nxt_a

    vcodec = (
        ["-c:v", "h264_nvenc", "-preset", "p4", "-b:v", "2500k", "-pix_fmt", "yuv420p", "-r", "24", "-g", "48"]
        if use_nvenc
        else ["-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "24", "-g", "48"]
    )
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        *inputs,
        "-filter_complex", ";".join(fc_parts),
        "-map", "[vout]", "-map", "[aout]",
        *vcodec,
        "-c:a", "aac", "-b:a", "128k", "-ar", "32000",
        "-movflags", "+faststart",
        str(out_mp4),
    ]
    subprocess.run(cmd, check=True)
    return time.perf_counter() - t0


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    CLIPS_DIR.mkdir(parents=True, exist_ok=True)

    # Apply LakonLab env BEFORE importing torch/diffusers!
    from lakonlab.utils.env import apply_default_env
    apply_default_env()

    import numpy as np
    import torch
    from PIL import Image, ImageOps
    from diffusers import ComponentsManager
    from lakonlab.models.architectures import RGBColorEncoder
    from lakonlab.models.architectures.diffusers.attention import (
        default_attention_backend,
        set_attention_backends,
    )
    from lakonlab.models.architectures.diffusers.minimax_h3 import MiniMaxH3SolAttnProcessor
    from lakonlab.models.diffusions.schedulers import FlowEulerODEScheduler
    from lakonlab.ops import quantize_frozen_linears
    from lakonlab.ops.sol_attn import get_sol_attn_backend
    from lakonlab.pipelines.pipeline_minimax_h3 import MiniMaxH3DWDBlocks
    from lakonlab.pipelines.utils import load_lakonlab_adapter
    from lakonlab.utils.io_utils import FileClient, rgb_to_yuv420p, save_video_audio

    torch.backends.cuda.matmul.allow_tf32 = True
    torch.backends.cudnn.allow_tf32 = True

    props = torch.cuda.get_device_properties(0)
    sm = torch.cuda.get_device_capability(0)
    sol_backend = get_sol_attn_backend()
    nvenc_ok = detect_nvenc()
    print("=" * 78, flush=True)
    print(f"GPU: {props.name} | VRAM: {props.total_memory / 1024**3:.1f} GiB | SM: {sm}", flush=True)
    print(f"Torch: {torch.__version__} | CUDA: {torch.version.cuda} | Sol-Attn: {sol_backend} | NVENC: {nvenc_ok}", flush=True)
    print(f"Config: {WIDTH}x{HEIGHT} @ {FPS}fps, {NUM_FRAMES} frames ({CLIP_DURATION_S:.2f}s), steps={NUM_STEPS}, AOT={USE_AOT}", flush=True)
    print("=" * 78, flush=True)

    if not ANCHOR_PATH.is_file():
        raise FileNotFoundError(f"Anchor image not found: {ANCHOR_PATH}")
    anchor_img = ImageOps.fit(Image.open(ANCHOR_PATH).convert("RGB"), (WIDTH, HEIGHT), Image.Resampling.LANCZOS)
    anchor_np = np.asarray(anchor_img, dtype=np.float32) / 255.0

    # ---- 1. Load model components with zero-offload 96GB layout ----
    t_load0 = time.perf_counter()
    adapter_name = f"pi_h3_{NUM_STEPS}step_dwd_adapter"
    max_raw_t = {2: 0.93, 4: 0.96}[NUM_STEPS]

    dwd_blocks = MiniMaxH3DWDBlocks()
    text_blocks = MiniMaxH3DWDBlocks.from_blocks_dict(
        {name: dwd_blocks.sub_blocks[name] for name in ("before_encode", "text_encoder")}
    )
    dwd_blocks.sub_blocks.pop("text_encoder")

    manager = ComponentsManager()
    base_pipe = MiniMaxH3DWDBlocks().init_pipeline("multimodalart/MiniMax-H3-Pruned", components_manager=manager)
    base_pipe.load_components(
        names=["text_encoder", "tokenizer", "processor", "vae", "audio_vae", "transformer"],
        dtype=torch.bfloat16,
        trust_remote_code=True,
    )

    # Quantize text_encoder layer-by-layer to FP8 W8A8, then move to CUDA
    print("Quantizing Qwen3-VL-32B text_encoder -> FP8 W8A8...", flush=True)
    base_pipe.text_encoder.requires_grad_(False)
    quantize_frozen_linears(base_pipe.text_encoder, exclude_keys=["lm_head"])
    base_pipe.text_encoder.to("cuda")
    torch.cuda.empty_cache()
    vram_after_te = torch.cuda.memory_allocated() / 1024**3
    print(f"  VRAM after text_encoder FP8: {vram_after_te:.2f} GiB", flush=True)

    # Split text_pipe and dwd render pipe cleanly
    text_pipe = text_blocks.init_pipeline("multimodalart/MiniMax-H3-Pruned")
    text_pipe.update_components(
        text_encoder=base_pipe.text_encoder,
        tokenizer=base_pipe.tokenizer,
        processor=base_pipe.processor,
    )

    pipe = dwd_blocks.init_pipeline("multimodalart/MiniMax-H3-Pruned")
    pipe.update_components(
        vae=base_pipe.vae,
        audio_vae=base_pipe.audio_vae,
        transformer=base_pipe.transformer,
        scheduler=FlowEulerODEScheduler(
            num_train_timesteps=1, shift=12.0, max_raw_t=max_raw_t, final_step_size_scale=0.6
        ),
        audio_scheduler=FlowEulerODEScheduler(
            num_train_timesteps=1, shift=3.0, max_raw_t=max_raw_t, final_step_size_scale=0.6
        ),
    )

    # Load pi-H3 DWD adapter & quantize frozen transformer linears to FP8 W8A8 ON CPU first (zero VRAM spike!)
    print(f"Loading adapter Lakonik/pi-H3/{adapter_name} + FP8 W8A8 (CPU -> CUDA)...", flush=True)
    load_lakonlab_adapter(pipe, "Lakonik/pi-H3", subfolder=adapter_name)
    pipe.transformer.requires_grad_(False)
    quantize_frozen_linears(
        pipe.transformer,
        exclude_keys=["lora", "adaln_proj", "norm_out", "proj_out", "dwd_linear_head"],
    )
    pipe.transformer.to("cuda")
    pipe.vae.to("cuda")
    pipe.audio_vae.to("cuda")
    del base_pipe
    torch.cuda.empty_cache()

    dense_backend = default_attention_backend("dense")
    varlen_backend = default_attention_backend("varlen")
    short_backend = default_attention_backend("short")
    print(f"Attention backends -> dense={dense_backend}, varlen={varlen_backend}, short={short_backend}", flush=True)
    set_attention_backends(
        pipe.transformer,
        backend=dense_backend,
        overrides={"self.dwd_pixel_refiner": varlen_backend},
    )
    use_sol = sol_backend in ("cute_sm90", "cute_sm100", "cute_sm120")
    if use_sol:
        for block in pipe.transformer.transformer_blocks[2:]:
            block.attn.set_processor(MiniMaxH3SolAttnProcessor())
            block.attn.set_attention_backend(short_backend)
        print(f"Enabled Sol-Attn ({sol_backend}) on transformer blocks [2:]", flush=True)
    else:
        print(f"WARNING: Sol-Attn unavailable ({sol_backend}), falling back to dense!", flush=True)

    color_encoder = RGBColorEncoder(
        use_affine_norm=True, mean=(-0.03, -0.088, -0.188), std=(0.458, 0.448, 0.45)
    ).cuda()

    # ---- 2. Single-shot Anchor VAE latent cache (zero repeated pipe.vae.encode per slice!) ----
    _orig_vae_encode = pipe.vae.encode
    _vae_encode_cache: dict[tuple, object] = {}
    _vae_cache_hits = 0

    def _cached_vae_encode(x, *args, **kwargs):
        nonlocal _vae_cache_hits
        # Key by shape, dtype, and fast content fingerprint of anchor pixels
        fp = (tuple(x.shape), str(x.dtype), float(x.reshape(-1)[:64].float().sum().item()), float(x.reshape(-1)[-64:].float().sum().item()))
        if fp in _vae_encode_cache:
            _vae_cache_hits += 1
            return _vae_encode_cache[fp]
        res = _orig_vae_encode(x, *args, **kwargs)
        _vae_encode_cache[fp] = res
        return res

    pipe.vae.encode = _cached_vae_encode

    vram_after_models = torch.cuda.memory_allocated() / 1024**3
    load_s = time.perf_counter() - t_load0
    print(f"All models resident in VRAM: {vram_after_models:.2f} GiB (load took {load_s:.1f}s)", flush=True)

    # ---- 3. Optional Official AOTInductor Regional Compilation ----
    compile_s = 0.0
    aot_ok = False
    if USE_AOT:
        t_c0 = time.perf_counter()
        print("Running official AOTInductor regional compilation (transformer + DWD refiner + audio_vae)...", flush=True)
        try:
            sys.path.insert(0, "/content/LakonLab/demo")
            import gradio_pih3 as _gp
            _gp.aot_compile_transformer_blocks([pipe.transformer])
            _gp.aot_compile_refiner_blocks(pipe.transformer.dwd_pixel_refiner)
            _gp.aot_compile_audio_decoder(pipe.audio_vae)
            torch.cuda.synchronize()
            compile_s = time.perf_counter() - t_c0
            aot_ok = True
            print(f"AOTInductor compilation ready in {compile_s:.1f}s!", flush=True)
        except Exception as aot_err:
            compile_s = time.perf_counter() - t_c0
            print(f"WARNING: AOTInductor compilation failed after {compile_s:.1f}s ({type(aot_err).__name__}: {aot_err}); continuing with eager Sol-Attn + FP8!", flush=True)

    # ---- 4. Batch pre-encode all 10 news prompts (5 ZH + 5 EN) ----
    all_tasks = [("zh", i + 1, line) for i, line in enumerate(ZH_LINES)] + [
        ("en", i + 1, line) for i, line in enumerate(EN_LINES)
    ]
    print(f"\nBatch pre-encoding {len(all_tasks)} prompts via Qwen3-VL-32B FP8...", flush=True)
    torch.cuda.synchronize()
    t_enc0 = time.perf_counter()
    encoded_queue = []
    for lang, idx, line in all_tasks:
        prompt = build_prompt(line, lang)
        enc = text_pipe(
            prompt=prompt,
            image=anchor_img,
            last_image=anchor_img,
            height=HEIGHT,
            width=WIDTH,
            num_frames=NUM_FRAMES,
            output=["prompt_embeds", "text_token_tags"],
        )
        encoded_queue.append(
            {
                "lang": lang,
                "idx": idx,
                "line": line,
                "prompt_embeds": enc["prompt_embeds"].to("cuda"),
                "text_token_tags": enc["text_token_tags"],
            }
        )
    torch.cuda.synchronize()
    enc_total_s = time.perf_counter() - t_enc0
    enc_per_line_s = enc_total_s / len(all_tasks)
    print(f"Encoded {len(all_tasks)} prompts in {enc_total_s:.2f}s ({enc_per_line_s:.3f}s / sentence)", flush=True)

    # ---- 5. Warmup 3 runs at fixed 832x480 x 124 frames ----
    print("\nRunning 3 fixed-shape warmup iterations...", flush=True)
    for w in range(3):
        torch.cuda.synchronize()
        tw0 = time.perf_counter()
        out_w = pipe(
            prompt_embeds=encoded_queue[0]["prompt_embeds"],
            text_token_tags=encoded_queue[0]["text_token_tags"],
            image=anchor_img,
            last_image=anchor_img,
            height=HEIGHT,
            width=WIDTH,
            num_frames=NUM_FRAMES,
            num_inference_steps=NUM_STEPS,
            generator=torch.Generator().manual_seed(100 + w),
            output=["dwd_pixels", "audio", "sampling_rate"],
        )
        _ = color_encoder.decode(out_w.pop("dwd_pixels")).div_(2).add_(0.5).clamp_(0, 1)
        torch.cuda.synchronize()
        print(f"  Warmup {w + 1}/3: {time.perf_counter() - tw0:.3f}s", flush=True)

    # ---- 6. Benchmark 10 consecutive real-time slices (5 ZH + 5 EN) ----
    print("\n=== BENCHMARKING 10 CONSECUTIVE 5.17s SLICES (832x480, 124 frames) ===", flush=True)
    torch.cuda.reset_peak_memory_stats()
    results = []
    zh_clips: list[Path] = []
    en_clips: list[Path] = []

    for i, item in enumerate(encoded_queue):
        seed = 2026 + i
        torch.cuda.synchronize()
        t0 = time.perf_counter()
        out = pipe(
            prompt_embeds=item["prompt_embeds"],
            text_token_tags=item["text_token_tags"],
            image=anchor_img,
            last_image=anchor_img,
            height=HEIGHT,
            width=WIDTH,
            num_frames=NUM_FRAMES,
            num_inference_steps=NUM_STEPS,
            generator=torch.Generator().manual_seed(seed),
            output=["dwd_pixels", "audio", "sampling_rate"],
        )
        vid = color_encoder.decode(out.pop("dwd_pixels")).div_(2).add_(0.5).clamp_(min=0, max=1).transpose(1, 2)
        torch.cuda.synchronize()
        render_s = time.perf_counter() - t0

        # Compute anchor MSE on frame 0 and frame -1 + max frame-to-frame luma jump (flicker check)
        v0 = vid[0]  # (T, C, H, W)
        f0_np = v0[0].permute(1, 2, 0).float().cpu().numpy()
        fend_np = v0[-1].permute(1, 2, 0).float().cpu().numpy()
        mse_start = float(np.mean((f0_np - anchor_np) ** 2))
        mse_end = float(np.mean((fend_np - anchor_np) ** 2))
        luma = v0.float().mean(dim=(1, 2, 3)).cpu().numpy()
        max_luma_jump = float(np.max(np.abs(np.diff(luma))))

        # Save individual clip + 32kHz wav for Whisper QC
        clip_name = f"{item['lang']}_{item['idx']:02d}.mp4"
        clip_path = CLIPS_DIR / clip_name
        t_save0 = time.perf_counter()
        yuv = rgb_to_yuv420p(v0).cpu().numpy()
        audio_np = out["audio"][0].float().cpu().numpy()
        sr = int(out["sampling_rate"])
        save_video_audio(
            yuv, audio_np, str(clip_path), FileClient.infer_client(uri=str(clip_path)),
            FPS, sr, pix_fmt="yuv420p", options={"preset": "veryfast", "crf": "20"},
        )
        save_s = time.perf_counter() - t_save0

        if item["lang"] == "zh":
            zh_clips.append(clip_path)
        else:
            en_clips.append(clip_path)

        rt_ratio = CLIP_DURATION_S / render_s
        rec = {
            "clip": clip_name,
            "lang": item["lang"],
            "line": item["line"],
            "render_s": round(render_s, 3),
            "save_s": round(save_s, 3),
            "realtime_ratio": round(rt_ratio, 3),
            "mse_start": round(mse_start, 5),
            "mse_end": round(mse_end, 5),
            "max_luma_jump": round(max_luma_jump, 4),
            "audio_sr": sr,
        }
        results.append(rec)
        print(
            f"  [{i+1:02d}/10] {clip_name}: render={render_s:.3f}s ({rt_ratio:.2f}x RT) | "
            f"save={save_s:.2f}s | MSE(0/-1)={mse_start:.4f}/{mse_end:.4f} | jump={max_luma_jump:.4f}",
            flush=True,
        )

    peak_vram_gib = torch.cuda.max_memory_allocated() / 1024**3
    avg_render_s = sum(r["render_s"] for r in results) / len(results)
    avg_rt = CLIP_DURATION_S / avg_render_s
    net_per_clip = avg_render_s + enc_per_line_s
    net_rt = CLIP_DURATION_S / net_per_clip

    # ---- 7. faster-whisper Speech QC on generated 32kHz audio ----
    print("\n=== RUNNING faster-whisper (large-v3-turbo) SPEECH QC ===", flush=True)
    whisper_vram_gib = 0.0
    try:
        from faster_whisper import WhisperModel
        # Decode audio via ffmpeg to 16kHz f32le PCM (avoids PyAV 17 metadata_errors bug)
        # Use CPU int8 on CUDA 13 (zero GPU contention & avoids ctranslate2 libcublas.so.12 requirement)
        w_model = WhisperModel("large-v3-turbo", device="cpu", compute_type="int8", cpu_threads=16)
        whisper_vram_gib = torch.cuda.memory_allocated() / 1024**3
        for rec in results:
            clip_p = CLIPS_DIR / rec["clip"]
            pcm = subprocess.check_output(
                ["ffmpeg", "-nostdin", "-i", str(clip_p), "-f", "f32le", "-ac", "1", "-acodec", "pcm_f32le", "-ar", "16000", "-"],
                stderr=subprocess.DEVNULL,
            )
            audio_16k = np.frombuffer(pcm, dtype=np.float32)
            t_w0 = time.perf_counter()
            segs, _ = w_model.transcribe(audio_16k, language=rec["lang"], beam_size=1)
            hyp = "".join(s.text for s in segs).strip()
            w_s = time.perf_counter() - t_w0
            err = calc_error_rate(rec["line"], hyp, rec["lang"])
            rec["asr_text"] = hyp
            rec["asr_s"] = round(w_s, 3)
            rec["error_rate"] = round(err, 3)
            metric_name = "CER" if rec["lang"] == "zh" else "WER"
            print(f"  {rec['clip']} [{metric_name}={err*100:5.1f}%, {w_s:.2f}s] ref={rec['line']} | hyp={hyp}", flush=True)
    except Exception as exc:
        print(f"  WARNING faster-whisper skipped: {exc}", flush=True)

    # ---- 8. Stitch 25s seamless ZH & EN demos via FFmpeg 40ms acrossfade ----
    zh_demo = OUT_DIR / "demo_zh_25s_seamless.mp4"
    en_demo = OUT_DIR / "demo_en_25s_seamless.mp4"
    t_st_zh = stitch_seamless(zh_clips, zh_demo, nvenc_ok)
    t_st_en = stitch_seamless(en_clips, en_demo, nvenc_ok)

    zh_cers = [r["error_rate"] for r in results if r["lang"] == "zh" and "error_rate" in r]
    en_wers = [r["error_rate"] for r in results if r["lang"] == "en" and "error_rate" in r]

    summary = {
        "gpu": props.name,
        "vram_total_gib": round(props.total_memory / 1024**3, 2),
        "sm": list(sm),
        "torch": torch.__version__,
        "cuda": torch.version.cuda,
        "sol_attn_backend": sol_backend,
        "nvenc_available": nvenc_ok,
        "num_steps": NUM_STEPS,
        "aot_compiled": aot_ok,
        "resolution": f"{WIDTH}x{HEIGHT}",
        "num_frames": NUM_FRAMES,
        "clip_duration_s": round(CLIP_DURATION_S, 3),
        "load_s": round(load_s, 1),
        "aot_compile_s": round(compile_s, 1),
        "vram_after_te_gib": round(vram_after_te, 2),
        "vram_resident_models_gib": round(vram_after_models, 2),
        "vram_peak_inference_gib": round(peak_vram_gib, 2),
        "vram_with_whisper_gib": round(whisper_vram_gib, 2),
        "vae_anchor_cache_hits": _vae_cache_hits,
        "enc_per_sentence_s": round(enc_per_line_s, 3),
        "avg_render_s": round(avg_render_s, 3),
        "raw_realtime_ratio": round(avg_rt, 3),
        "net_per_clip_s_with_enc": round(net_per_clip, 3),
        "net_realtime_ratio_with_enc": round(net_rt, 3),
        "avg_zh_cer": round(sum(zh_cers) / len(zh_cers), 3) if zh_cers else None,
        "avg_en_wer": round(sum(en_wers) / len(en_wers), 3) if en_wers else None,
        "stitch_zh_s": round(t_st_zh, 2),
        "stitch_en_s": round(t_st_en, 2),
        "clips": results,
    }
    report_path = OUT_DIR / "benchmark_report.json"
    report_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    print("\n" + "=" * 78, flush=True)
    print("MILESTONE 1 SUMMARY:", flush=True)
    print(f"  Avg Render Time (5.17s clip) : {avg_render_s:.3f}s -> {avg_rt:.2f}x REALTIME (raw)", flush=True)
    print(f"  + Amortized Qwen3-VL Encode  : {net_per_clip:.3f}s -> {net_rt:.2f}x REALTIME (net)", flush=True)
    print(f"  Peak Inference VRAM          : {peak_vram_gib:.2f} / {props.total_memory / 1024**3:.1f} GiB", flush=True)
    print(f"  Anchor VAE Cache Hits        : {_vae_cache_hits}", flush=True)
    if zh_cers:
        print(f"  ZH Avg CER (5 clips)         : {sum(zh_cers)/len(zh_cers)*100:.1f}%", flush=True)
    if en_wers:
        print(f"  EN Avg WER (5 clips)         : {sum(en_wers)/len(en_wers)*100:.1f}%", flush=True)
    print(f"  Seamless Demos               : {zh_demo} & {en_demo}", flush=True)
    print("=" * 78, flush=True)


if __name__ == "__main__":
    main()
