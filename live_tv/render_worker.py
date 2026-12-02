# -*- coding: utf-8 -*-
"""Permanent Zero-Offload pi-H3 (2-Step DWD Pure T2VA + Instant Film/Foley Director + 960x544->720p CAS) Cinema Worker."""
from __future__ import annotations

import os
import queue
import sys
import threading
import time
from collections import deque
from pathlib import Path
from typing import Optional

os.environ.setdefault("HF_XET_HIGH_PERFORMANCE", "1")
os.environ.setdefault("HF_XET_CHUNK_CACHE_SIZE_BYTES", "0")
os.environ.setdefault("PYTORCH_CUDA_ALLOC_CONF", "expandable_segments:True")

import numpy as np

from hls_streamer import CLIP_DURATION, FPS, HEIGHT, HLSStreamer, NUM_FRAMES, RENDER_HEIGHT, RENDER_WIDTH, WIDTH
from script_service import (
    BroadcastItem,
    ScriptService,
    build_fallback_t2va_prompt,
)


def _resolve_lakonlab_demo_dir() -> Optional[Path]:
    """Locate LakonLab/demo across custom env vars, editable pip installs, Colab (/content), and Linux (/tmp, ~)."""
    candidates: list[Path] = []
    env_dir = os.getenv("LAKONLAB_DEMO", "").strip()
    if env_dir:
        candidates.append(Path(env_dir))
    try:
        import lakonlab  # type: ignore

        candidates.append(Path(lakonlab.__file__).resolve().parents[1] / "demo")
    except Exception:
        pass
    candidates.extend(
        [
            Path("/content/LakonLab/demo"),
            Path("/tmp/LakonLab/demo"),
            Path.home() / "LakonLab" / "demo",
        ]
    )
    for cand in candidates:
        if (cand / "gradio_pih3.py").is_file():
            return cand
    return None


class RenderWorker:
    """Runs the 96GB zero-offload pure-T2VA World Cinema GPU loop + 960x544->720p CAS upscaler + async NVENC muxer."""

    def __init__(
        self,
        anchor_path: Path,
        script_svc: ScriptService,
        streamer: HLSStreamer,
        num_steps: int = 2,
        enable_aot: bool = True,
        default_anchor: str = "cinema",
    ) -> None:
        self.anchor_path = anchor_path
        self.script_svc = script_svc
        self.streamer = streamer
        self.num_steps = num_steps
        self.enable_aot = enable_aot
        self.active_anchor_id: str = default_anchor

        self.phase: str = "booting"
        self.phase_detail: str = "Initializing 24/7 AI Cinema GPU engine..."
        self.gpu_name: str = ""
        self.vram_total_gib: float = 0.0
        self.vram_used_gib: float = 0.0
        self.sol_backend: str = ""
        self.aot_compiled: bool = False
        self.load_s: float = 0.0

        self._render_times: deque[float] = deque(maxlen=20)
        self._enc_times: deque[float] = deque(maxlen=30)
        self.clips_rendered: int = 0
        self.qc_passed: int = 0
        self.qc_retried: int = 0
        self.currently_rendering: Optional[dict] = None
        self.last_error: Optional[str] = None

        self._stop_event = threading.Event()
        self._post_queue: queue.Queue = queue.Queue(maxsize=4)
        self._encoded_normal: deque[tuple[BroadcastItem, dict]] = deque()
        self._seed_counter = int(time.time()) % 100_000

    def get_active_anchor(self):
        return self.active_anchor_id, None, None, self.anchor_path

    def set_anchor(self, anchor_id: str) -> str:
        self.active_anchor_id = anchor_id
        return anchor_id

    def start(self) -> None:
        threading.Thread(target=self._post_worker, daemon=True).start()
        threading.Thread(target=self._gpu_worker, daemon=True).start()

    def stop(self) -> None:
        self._stop_event.set()

    def clear_pre_encoded(self) -> None:
        self._encoded_normal.clear()

    def telemetry(self) -> dict:
        avg_r = round(sum(self._render_times) / len(self._render_times), 3) if self._render_times else 0.0
        avg_e = round(sum(self._enc_times) / len(self._enc_times), 3) if self._enc_times else 0.0
        rt_raw = round(CLIP_DURATION / avg_r, 3) if avg_r > 0 else 0.0
        rt_net = round(CLIP_DURATION / (avg_r + avg_e), 3) if (avg_r + avg_e) > 0 else 0.0
        return {
            "phase": self.phase,
            "phase_detail": self.phase_detail,
            "gpu_name": self.gpu_name,
            "vram_used_gib": round(self.vram_used_gib, 2),
            "vram_total_gib": round(self.vram_total_gib, 2),
            "sol_backend": self.sol_backend,
            "aot_compiled": self.aot_compiled,
            "nvenc": self.streamer.use_nvenc,
            "load_s": round(self.load_s, 1),
            "avg_render_s": avg_r,
            "avg_enc_s": avg_e,
            "raw_rt_ratio": rt_raw,
            "net_rt_ratio": rt_net,
            "clips_rendered": self.clips_rendered,
            "qc_passed": self.qc_passed,
            "qc_retried": self.qc_retried,
            "pre_encoded_queue": len(self._encoded_normal),
            "currently_rendering": self.currently_rendering,
            "last_error": self.last_error,
        }

    def _post_worker(self) -> None:
        """Async NVENC hardware muxer thread: stages 720p HD MPEG-TS chunks in ~0.35s while GPU renders next shot!"""
        while not self._stop_event.is_set():
            try:
                job = self._post_queue.get(timeout=0.5)
            except queue.Empty:
                continue
            try:
                item: BroadcastItem = job["item"]
                frames_u8: np.ndarray = job["frames_u8"]
                audio_np: np.ndarray = job["audio_np"]
                render_s: float = job["render_s"]

                self.qc_passed += 1
                self.streamer.encode_and_enqueue(
                    frames_u8,
                    audio_np,
                    lang=item.lang,
                    line=item.line,
                    category=item.category,
                    breaking=item.breaking,
                    render_s=round(render_s, 3),
                    error_rate=0.0,
                    asr_text="",
                )
                tag = "VIEWER-DIRECTED" if item.breaking else "CINEMA"
                print(
                    f"[{tag} buf={self.streamer.ready_count()}] {item.lang.upper()} "
                    f"render={render_s:.2f}s | {item.line[:42]}",
                    flush=True,
                )
            except Exception as exc:
                print(f"[PostWorker] error: {exc}", flush=True)

    def _gpu_worker(self) -> None:
        try:
            self._run_gpu_loop()
        except Exception as exc:
            import traceback
            self.phase = "error"
            self.last_error = f"{type(exc).__name__}: {exc}"
            self.phase_detail = self.last_error
            traceback.print_exc()

    def _run_gpu_loop(self) -> None:
        from lakonlab.utils.env import apply_default_env
        apply_default_env()

        import torch
        import torch.nn.functional as F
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
        try:
            from lora_loader import apply_naughtytimes_lora  # type: ignore
        except ImportError:
            apply_naughtytimes_lora = None

        torch.backends.cuda.matmul.allow_tf32 = True
        torch.backends.cudnn.allow_tf32 = True

        t_load0 = time.perf_counter()
        props = torch.cuda.get_device_properties(0)
        self.gpu_name = props.name
        self.vram_total_gib = props.total_memory / 1024**3
        self.sol_backend = get_sol_attn_backend()

        self.phase = "loading_models"
        self.phase_detail = "Loading MiniMax-H3 World Engine + Qwen3-VL-32B Text Encoder..."
        adapter_name = f"pi_h3_{self.num_steps}step_dwd_adapter"
        max_raw_t = {2: 0.93, 4: 0.96}[self.num_steps]

        dwd_blocks = MiniMaxH3DWDBlocks()
        text_blocks = MiniMaxH3DWDBlocks.from_blocks_dict(
            {name: dwd_blocks.sub_blocks[name] for name in ("before_encode", "text_encoder")}
        )
        dwd_blocks.sub_blocks.pop("text_encoder")
        dwd_blocks.sub_blocks.pop("vae_encoder", None)

        manager = ComponentsManager()
        base_pipe = MiniMaxH3DWDBlocks().init_pipeline("multimodalart/MiniMax-H3-Pruned", components_manager=manager)
        # Pure T2VA mode (image=None, last_image=None): skip 3D Video VAE completely to speed up cold start & save VRAM!
        base_pipe.load_components(
            names=["text_encoder", "tokenizer", "processor", "audio_vae", "transformer"],
            dtype=torch.bfloat16,
            trust_remote_code=True,
        )

        self.phase_detail = "Quantizing Qwen3-VL-32B Text Encoder -> FP8 W8A8..."
        base_pipe.text_encoder.requires_grad_(False)
        quantize_frozen_linears(base_pipe.text_encoder, exclude_keys=["lm_head"])
        base_pipe.text_encoder.to("cuda")
        torch.cuda.empty_cache()

        text_pipe = text_blocks.init_pipeline("multimodalart/MiniMax-H3-Pruned")
        text_pipe.update_components(
            text_encoder=base_pipe.text_encoder,
            tokenizer=base_pipe.tokenizer,
            processor=base_pipe.processor,
        )

        pipe = dwd_blocks.init_pipeline("multimodalart/MiniMax-H3-Pruned")
        pipe.update_components(
            audio_vae=base_pipe.audio_vae,
            transformer=base_pipe.transformer,
            scheduler=FlowEulerODEScheduler(
                num_train_timesteps=1, shift=12.0, max_raw_t=max_raw_t, final_step_size_scale=0.6
            ),
            audio_scheduler=FlowEulerODEScheduler(
                num_train_timesteps=1, shift=3.0, max_raw_t=max_raw_t, final_step_size_scale=0.6
            ),
        )

        self.phase_detail = "Loading pi-H3 2-Step DWD World Adapter + FP8 W8A8..."
        load_lakonlab_adapter(pipe, "Lakonik/pi-H3", subfolder=adapter_name)
        if apply_naughtytimes_lora is not None:
            self.phase_detail = "Applying optional local LoRA before FP8 quantization..."
            apply_naughtytimes_lora(pipe.transformer)
        pipe.transformer.requires_grad_(False)
        quantize_frozen_linears(
            pipe.transformer,
            exclude_keys=["lora", "adaln_proj", "norm_out", "proj_out", "dwd_linear_head"],
        )
        pipe.transformer.to("cuda")
        pipe.audio_vae.to("cuda")
        del base_pipe
        torch.cuda.empty_cache()

        set_attention_backends(
            pipe.transformer,
            backend=default_attention_backend("dense"),
            overrides={"self.dwd_pixel_refiner": default_attention_backend("varlen")},
        )
        if self.sol_backend in ("cute_sm90", "cute_sm100", "cute_sm120"):
            short_backend = default_attention_backend("short")
            for block in pipe.transformer.transformer_blocks[6:]:
                block.attn.set_processor(MiniMaxH3SolAttnProcessor())
                block.attn.set_attention_backend(short_backend)

        color_encoder = RGBColorEncoder(
            use_affine_norm=True, mean=(-0.03, -0.088, -0.188), std=(0.458, 0.448, 0.45)
        ).cuda()

        if self.enable_aot:
            self.phase = "aot_compile"
            self.phase_detail = "Loading dynamic AOTInductor kernels for Blackwell SM120..."
            try:
                demo_dir = _resolve_lakonlab_demo_dir()
                if demo_dir is None:
                    raise FileNotFoundError(
                        "LakonLab/demo/gradio_pih3.py not found (set LAKONLAB_DEMO or install LakonLab editable)"
                    )
                if str(demo_dir) not in sys.path:
                    sys.path.insert(0, str(demo_dir))
                import gradio_pih3 as _gp
                _gp.aot_compile_transformer_blocks([pipe.transformer])
                _gp.aot_compile_refiner_blocks(pipe.transformer.dwd_pixel_refiner)
                _gp.aot_compile_audio_decoder(pipe.audio_vae)
                torch.cuda.synchronize()
                self.aot_compiled = True
            except Exception as exc:
                print(f"[RenderWorker] AOT load fallback: {exc}", flush=True)

        self.load_s = time.perf_counter() - t_load0
        self.vram_used_gib = torch.cuda.memory_allocated() / 1024**3

        def _direct_screenplay(it: BroadcastItem) -> str:
            if it.h3_prompt:
                return it.h3_prompt
            try:
                import importlib
                import director_rules
                importlib.reload(director_rules)
                return director_rules.direct_viewer_t2va(it.line, style=it.style)
            except Exception as exc:
                print(f"[AI Director] fallback ({exc})", flush=True)
                return build_fallback_t2va_prompt(it.line, it.lang, it.style)

        def _encode_one(it: BroadcastItem) -> dict:
            t_e0 = time.perf_counter()
            prompt_str = _direct_screenplay(it)
            enc = text_pipe(
                prompt=prompt_str,
                image=None,
                last_image=None,
                height=RENDER_HEIGHT,
                width=RENDER_WIDTH,
                num_frames=NUM_FRAMES,
                output=["prompt_embeds", "text_token_tags"],
            )
            torch.cuda.synchronize()
            self._enc_times.append(time.perf_counter() - t_e0)
            return {
                "prompt_embeds": enc["prompt_embeds"].to("cuda"),
                "text_token_tags": enc["text_token_tags"],
            }

        def _gpu_upscale_720p_cas(v_tchw: torch.Tensor, dst_pinned: torch.Tensor, amount: float = 0.28) -> None:
            """Exact 16:9 crop (960x540 -> 1280x720) + GPU Bicubic + AMD FidelityFX CAS (~0.035s)."""
            # 960 / 540 == 16 / 9 == 1280 / 720 (zero geometric distortion!)
            v_crop = v_tchw[:, :, 2:542, :]
            with torch.inference_mode():
                for s in range(0, v_crop.shape[0], 16):
                    up = F.interpolate(
                        v_crop[s : s + 16].half(),
                        size=(HEIGHT, WIDTH),
                        mode="bicubic",
                        align_corners=False,
                    ).clamp_(0.0, 1.0)
                    pad = F.pad(up, (1, 1, 1, 1), mode="replicate")
                    n, so, w, e = pad[:, :, 0:-2, 1:-1], pad[:, :, 2:, 1:-1], pad[:, :, 1:-1, 0:-2], pad[:, :, 1:-1, 2:]
                    mn = torch.minimum(torch.minimum(torch.minimum(n, so), torch.minimum(w, e)), up)
                    mx = torch.maximum(torch.maximum(torch.maximum(n, so), torch.maximum(w, e)), up)
                    amp = torch.sqrt(torch.clamp(torch.minimum(mn, 1.0 - mx) / torch.clamp(mx, min=1e-4), 0.0, 1.0))
                    wt = -amp * (amount * 0.2)
                    sharp = ((up + (n + so + w + e) * wt) / (1.0 + 4.0 * wt)).clamp_(0.0, 1.0)
                    u8 = sharp.permute(0, 2, 3, 1).mul_(255.0).to(torch.uint8)
                    dst_pinned[s : s + 16].copy_(u8, non_blocking=True)

        pinned_ring = [
            torch.empty((NUM_FRAMES, HEIGHT, WIDTH, 3), dtype=torch.uint8, pin_memory=True)
            for _ in range(3)
        ]
        ring_idx = 0

        # 2 fixed-shape T2VA 960x544 warmups
        self.phase = "warming_up"
        self.phase_detail = "Running 2 T2VA 960x544 -> 720p HD cinema warmups..."
        warm_item = self.script_svc.pop_next()
        warm_enc = _encode_one(warm_item)
        for w in range(2):
            tw0 = time.perf_counter()
            out_w = pipe(
                prompt_embeds=warm_enc["prompt_embeds"],
                text_token_tags=warm_enc["text_token_tags"],
                image=None,
                last_image=None,
                height=RENDER_HEIGHT,
                width=RENDER_WIDTH,
                num_frames=NUM_FRAMES,
                num_inference_steps=self.num_steps,
                generator=torch.Generator().manual_seed(777 + w),
                output=["dwd_pixels", "audio", "sampling_rate"],
            )
            vw = color_encoder.decode(out_w.pop("dwd_pixels")).div_(2).add_(0.5).clamp_(0, 1).transpose(1, 2)
            _gpu_upscale_720p_cas(vw[0], pinned_ring[0])
            torch.cuda.synchronize()
            print(f"[RenderWorker] T2VA 960x544 Warmup {w+1}/2 done in {time.perf_counter() - tw0:.2f}s", flush=True)

        self.streamer.start_playout_loop()
        self.phase = "live"
        self.phase_detail = "24/7 Live AI Cinema ON AIR"
        print("[RenderWorker] Entering permanent 24/7 T2VA AI Cinema loop!", flush=True)

        while not self._stop_event.is_set():
            if self.streamer.is_buffer_full() and not self.script_svc.has_breaking():
                self.phase_detail = f"Buffer full ({self.streamer.ready_seconds():.0f}s ahead) — ready for instant prompt"
                self._stop_event.wait(0.6)
                continue

            if self.script_svc.has_breaking():
                item = self.script_svc.pop_next()
                enc = _encode_one(item)
            else:
                if not self._encoded_normal:
                    batch = self.script_svc.pop_normal_batch(max_n=4)
                    for b_item in batch:
                        if self.script_svc.has_breaking():
                            break
                        self._encoded_normal.append((b_item, _encode_one(b_item)))
                if not self._encoded_normal:
                    continue
                item, enc = self._encoded_normal.popleft()

            self.currently_rendering = {
                "lang": item.lang,
                "line": item.line,
                "category": item.category,
                "breaking": item.breaking,
            }
            self.phase_detail = f"Filming: {item.line[:32]}"

            self._seed_counter += 1
            torch.cuda.synchronize()
            t0 = time.perf_counter()
            out = pipe(
                prompt_embeds=enc["prompt_embeds"],
                text_token_tags=enc["text_token_tags"],
                image=None,
                last_image=None,
                height=RENDER_HEIGHT,
                width=RENDER_WIDTH,
                num_frames=NUM_FRAMES,
                num_inference_steps=self.num_steps,
                generator=torch.Generator().manual_seed(self._seed_counter),
                output=["dwd_pixels", "audio", "sampling_rate"],
            )
            vid = (
                color_encoder.decode(out.pop("dwd_pixels"))
                .div_(2)
                .add_(0.5)
                .clamp_(min=0, max=1)
                .transpose(1, 2)
            )
            v0 = vid[0]  # (T, 3, 544, 960)
            pin_slot = pinned_ring[ring_idx % len(pinned_ring)]
            ring_idx += 1
            _gpu_upscale_720p_cas(v0, pin_slot)
            torch.cuda.synchronize()
            render_s = time.perf_counter() - t0
            self._render_times.append(render_s)
            self.clips_rendered += 1
            self.vram_used_gib = torch.cuda.memory_allocated() / 1024**3

            frames_u8 = pin_slot.numpy().copy()
            audio_np = out["audio"][0].float().cpu().numpy()

            self._post_queue.put(
                {
                    "item": item,
                    "frames_u8": frames_u8,
                    "audio_np": audio_np,
                    "render_s": render_s,
                }
            )
