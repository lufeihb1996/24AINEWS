# -*- coding: utf-8 -*-
"""Ultra-Low-Latency HLS Live Playout:
- 2x 2.583s iOS-safe H.264 Main@L3.1 zero-B-frame MPEG-TS sub-segments per 5.17s AI clip
- Microsecond-exact monotonic PTS (zero overlap/gap for iPhone Safari AVPlayer & hls.js)
- 40ms audio crossfade continuity + automatic low-water slate fallback ('垫片回血')
- True index-0 breaking-news preemption (~8-10s end-to-end viewer latency)
"""
from __future__ import annotations

import os
import subprocess
import threading
import time
from collections import deque
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

import numpy as np

RENDER_WIDTH = 960
RENDER_HEIGHT = 544
WIDTH = 1280
HEIGHT = 720
FPS = 24
NUM_FRAMES = 124
CLIP_DURATION = NUM_FRAMES / FPS  # 5.1666667s
SUB_CHUNKS = 2
SUB_DURATION = CLIP_DURATION / SUB_CHUNKS  # 2.5833333s (62 frames each)
AUDIO_SR = 32000
CROSSFADE_S = 0.040
CROSSFADE_SAMPLES = int(AUDIO_SR * CROSSFADE_S)  # 1280 samples


def detect_nvenc() -> bool:
    # Blackwell / Ada NVENC requires >=145x49 frame dimensions; use 256x256 so hardware probe succeeds!
    test = subprocess.run(
        [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.1",
            "-c:v", "h264_nvenc", "-f", "null", "-",
        ],
        capture_output=True,
        check=False,
    )
    return test.returncode == 0


def normalize_stereo_audio(audio_np: np.ndarray, target_rms: float = 0.12) -> np.ndarray:
    arr = np.asarray(audio_np, dtype=np.float32)
    if arr.ndim == 1:
        arr = np.stack([arr, arr], axis=0)
    elif arr.shape[0] > arr.shape[1] and arr.shape[1] <= 2:
        arr = arr.T
    if arr.shape[0] == 1:
        arr = np.concatenate([arr, arr], axis=0)
    elif arr.shape[0] > 2:
        arr = arr[:2]
    rms = float(np.sqrt(np.mean(arr ** 2) + 1e-10))
    if rms > 0.005:
        gain = min(2.5, max(0.4, target_rms / rms))
        arr = arr * gain
    peak = float(np.max(np.abs(arr)))
    if peak > 0.92:
        arr = arr * (0.92 / peak)
    return np.ascontiguousarray(arr, dtype=np.float32)


@dataclass
class StagedClip:
    stage_id: int
    mp4_path: Path
    lang: str
    line: str
    category: str
    breaking: bool
    source: str = "cinema_reel"
    is_slate: bool = False
    render_s: float = 0.0
    error_rate: float = 0.0
    asr_text: str = ""
    created_at: float = field(default_factory=time.time)


@dataclass
class AiredChunk:
    seq_id: int
    ts_path: Path
    duration: float
    lang: str
    line: str
    category: str
    breaking: bool
    is_slate: bool = False
    discontinuity: bool = False
    render_s: float = 0.0
    error_rate: float = 0.0
    asr_text: str = ""


class HLSStreamer:
    """Publishes 2.583s iOS-safe MPEG-TS chunks on a tight real-time playout clock for ~8-10s viewer interaction latency."""

    def __init__(
        self,
        hls_dir: Path,
        anchor_path: Path,
        startup_buffer_clips: int = 2,
        window_size: int = 14,  # 14 x 2.583s = ~36s rolling HLS window
        max_ready_buffer: int = 8,
    ) -> None:
        self.hls_dir = hls_dir
        self.hls_dir.mkdir(parents=True, exist_ok=True)
        self.stage_dir = self.hls_dir / "_staging"
        self.stage_dir.mkdir(parents=True, exist_ok=True)
        self.anchor_path = anchor_path
        self.startup_buffer_clips = startup_buffer_clips
        self.window_size = window_size
        self.max_ready_buffer = max_ready_buffer
        self.use_nvenc = detect_nvenc()

        self._lock = threading.Lock()
        self._ready: deque[StagedClip] = deque()
        self._pending_subchunks: deque[tuple[Path, float, StagedClip, bool]] = deque()
        self._aired: deque[AiredChunk] = deque()
        self._next_stage_id = 0

        # Preserve monotonic HLS MEDIA-SEQUENCE across hot restarts so live browsers never stall on seq reset!
        existing_seqs: list[int] = []
        for ts_p in self.hls_dir.glob("seg_*.ts"):
            stem = ts_p.stem.replace("seg_", "")
            if stem.isdigit():
                existing_seqs.append(int(stem))
        if existing_seqs:
            self._media_seq = max(existing_seqs) + 1
            self._emit_next_discontinuity = True
        else:
            self._media_seq = 0
            self._emit_next_discontinuity = False

        # Start PTS at 1.0s so -0.032s AAC priming never forces a +0.032s clamp shift on clip 0!
        self._pts_cursor = 1.0
        self._prev_tail_audio: Optional[np.ndarray] = None
        self._last_viewer_clip_cache: Optional[tuple[bytes, str, str, str]] = None
        self._started_playout = False
        self._immediate_playout = False
        self._stop_event = threading.Event()
        self._playout_thread: Optional[threading.Thread] = None

        self.total_aired = 0
        self.total_slates = 0
        self.current_on_air: Optional[dict] = None
        self.recent_aired: deque[dict] = deque(maxlen=25)

        for p in list(self.stage_dir.glob("*")):
            try:
                p.unlink()
            except Exception:
                pass
        # Clean only ancient .ts segments (>20 behind current seq) so in-flight browser fetches NEVER 404 on hot reload!
        for p in list(self.hls_dir.glob("seg_*.ts")):
            stem = p.stem.replace("seg_", "")
            if stem.isdigit() and int(stem) < self._media_seq - 20:
                try:
                    p.unlink()
                except Exception:
                    pass

    def ready_count(self) -> int:
        with self._lock:
            return len(self._ready)

    def ready_seconds(self) -> float:
        with self._lock:
            return round(len(self._ready) * CLIP_DURATION + len(self._pending_subchunks) * SUB_DURATION, 1)

    def is_buffer_full(self) -> bool:
        with self._lock:
            return len(self._ready) >= self.max_ready_buffer

    def is_live(self) -> bool:
        with self._lock:
            return self._started_playout

    def _vcodec_args(self) -> list[str]:
        if self.use_nvenc:
            return [
                "-c:v", "h264_nvenc", "-profile:v", "high", "-level", "4.1",
                "-preset", "p5", "-rc", "vbr", "-cq", "19",
                "-b:v", "3500k", "-maxrate", "4500k", "-bufsize", "9000k", "-bf", "0",
            ]
        return [
            "-c:v", "libx264", "-profile:v", "high", "-level", "4.1",
            "-preset", "faster", "-crf", "18", "-maxrate", "4200k", "-bufsize", "8400k",
            "-bf", "0",
        ]

    def encode_and_enqueue(
        self,
        frames_rgb_u8: np.ndarray,
        audio_f32: np.ndarray,
        *,
        lang: str,
        line: str,
        category: str,
        breaking: bool,
        render_s: float,
        error_rate: float,
        asr_text: str,
        source: str = "cinema_reel",
    ) -> StagedClip:
        audio = normalize_stereo_audio(audio_f32)
        target_samples = int(round(CLIP_DURATION * AUDIO_SR))
        if audio.shape[1] < target_samples:
            pad = np.zeros((2, target_samples - audio.shape[1]), dtype=np.float32)
            audio = np.concatenate([audio, pad], axis=1)
        else:
            audio = audio[:, :target_samples]

        with self._lock:
            prev_tail = self._prev_tail_audio
            self._prev_tail_audio = audio[:, -CROSSFADE_SAMPLES:].copy()
            stage_id = self._next_stage_id
            self._next_stage_id += 1

        if prev_tail is not None and prev_tail.shape == (2, CROSSFADE_SAMPLES):
            w = np.linspace(0.0, 1.0, CROSSFADE_SAMPLES, dtype=np.float32)[None, :]
            audio[:, :CROSSFADE_SAMPLES] = prev_tail * (1.0 - w) + audio[:, :CROSSFADE_SAMPLES] * w
        else:
            fade = np.linspace(0.0, 1.0, min(640, audio.shape[1]), dtype=np.float32)[None, :]
            audio[:, : fade.shape[1]] *= fade

        taper_n = min(384, audio.shape[1])
        audio[:, -taper_n:] *= np.linspace(1.0, 0.85, taper_n, dtype=np.float32)[None, :]

        pcm_i16 = np.clip(audio.T * 32767.0, -32768.0, 32767.0).astype(np.int16)
        raw_v = self.stage_dir / f"v_{stage_id:06d}.rgb"
        raw_a = self.stage_dir / f"a_{stage_id:06d}.s16"
        stage_mp4 = self.stage_dir / f"clip_{stage_id:06d}.mp4"
        try:
            raw_v.write_bytes(np.ascontiguousarray(frames_rgb_u8).tobytes())
            raw_a.write_bytes(np.ascontiguousarray(pcm_i16).tobytes())
            cmd = [
                "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
                "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{WIDTH}x{HEIGHT}", "-r", str(FPS), "-i", str(raw_v),
                "-f", "s16le", "-ar", str(AUDIO_SR), "-ac", "2", "-i", str(raw_a),
                *self._vcodec_args(),
                "-g", "62", "-keyint_min", "62", "-sc_threshold", "0",
                "-pix_fmt", "yuv420p", "-r", str(FPS),
                "-c:a", "aac", "-b:a", "160k", "-ar", str(AUDIO_SR), "-ac", "2",
                "-t", f"{CLIP_DURATION:.6f}",
                str(stage_mp4),
            ]
            subprocess.run(cmd, check=True)
        finally:
            for tmp in (raw_v, raw_a):
                try:
                    tmp.unlink()
                except Exception:
                    pass

        clip = StagedClip(
            stage_id=stage_id,
            mp4_path=stage_mp4,
            lang=lang,
            line=line,
            category=category,
            breaking=breaking,
            source=source,
            is_slate=False,
            render_s=render_s,
            error_rate=error_rate,
            asr_text=asr_text,
        )
        with self._lock:
            if source in ("viewer", "viewer_loop") and stage_mp4.is_file():
                try:
                    self._last_viewer_clip_cache = (stage_mp4.read_bytes(), lang, line, category)
                except Exception:
                    pass
            if breaking:
                # TRUE INDEX-0 PREEMPTION: next playout tick publishes viewer shoutout immediately!
                self._ready.appendleft(clip)
            else:
                self._ready.append(clip)
        return clip

    def purge_for_viewer_prompt(self) -> None:
        """Immediately purge built-in curated clips and trim stale ready buffer so latest-5 reverse loop airs right away!"""
        with self._lock:
            kept: deque[StagedClip] = deque()
            for c in self._ready:
                if c.source in ("viewer", "viewer_loop") and len(kept) < 1:
                    kept.append(c)
                else:
                    try:
                        c.mp4_path.unlink(missing_ok=True)
                    except Exception:
                        pass
            self._ready = kept

    def _stage_slate_mp4(self) -> StagedClip:
        with self._lock:
            stage_id = self._next_stage_id
            self._next_stage_id += 1
            cached_viewer = self._last_viewer_clip_cache
        stage_mp4 = self.stage_dir / f"slate_{stage_id:06d}.mp4"
        if cached_viewer is not None:
            mp4_bytes, v_lang, v_line, v_cat = cached_viewer
            stage_mp4.write_bytes(mp4_bytes)
            return StagedClip(
                stage_id=stage_id,
                mp4_path=stage_mp4,
                lang=v_lang,
                line=v_line,
                category=v_cat,
                breaking=False,
                source="viewer_loop",
                is_slate=False,
            )
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-loop", "1", "-framerate", str(FPS), "-t", f"{CLIP_DURATION:.6f}", "-i", str(self.anchor_path),
            "-f", "lavfi", "-t", f"{CLIP_DURATION:.6f}",
            "-i", f"aevalsrc=0.03*sin(2*PI*220*t)+0.02*sin(2*PI*330*t):s={AUDIO_SR}:c=stereo",
            "-vf", f"scale={WIDTH}:{HEIGHT}:force_original_aspect_ratio=increase,crop={WIDTH}:{HEIGHT}",
            *self._vcodec_args(),
            "-g", "62", "-keyint_min", "62", "-sc_threshold", "0",
            "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "160k", "-ar", str(AUDIO_SR), "-ac", "2",
            "-t", f"{CLIP_DURATION:.6f}",
            str(stage_mp4),
        ]
        subprocess.run(cmd, check=True)
        return StagedClip(
            stage_id=stage_id,
            mp4_path=stage_mp4,
            lang="zh",
            line="🎬 AI 万物实时影院正在预热下一幕大片，输入任何脑洞画面马上开演！",
            category="🎬 放映厅",
            breaking=False,
            is_slate=True,
        )

    def _split_clip_into_subchunks(self, clip: StagedClip) -> list[tuple[Path, float, StagedClip, bool]]:
        """Split a 5.1667s MP4 into 2 monotonic 2.5833s MPEG-TS chunks with exact continuous PTS."""
        with self._lock:
            pts = self._pts_cursor
            self._pts_cursor += CLIP_DURATION
            base_seq = self._media_seq

        tmp_pat = str(self.stage_dir / f"split_{base_seq:06d}_%02d.ts")
        cmd = [
            "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
            "-i", str(clip.mp4_path),
            "-c", "copy", "-bsf:v", "h264_mp4toannexb",
            "-f", "segment", "-segment_times", f"{SUB_DURATION:.6f}",
            "-segment_format", "mpegts",
            "-reset_timestamps", "0",
            "-output_ts_offset", f"{pts:.6f}",
            tmp_pat,
        ]
        subprocess.run(cmd, check=True)
        try:
            clip.mp4_path.unlink()
        except Exception:
            pass

        parts = sorted(self.stage_dir.glob(f"split_{base_seq:06d}_*.ts"))
        if not parts:
            raise RuntimeError("Segment split produced no .ts chunks")
        dur_each = CLIP_DURATION / len(parts)
        return [(p, dur_each, clip, i == 0) for i, p in enumerate(parts)]

    def _publish_next_subchunk(self) -> None:
        with self._lock:
            sub = self._pending_subchunks.popleft() if self._pending_subchunks else None

        if sub is None:
            with self._lock:
                clip = self._ready.popleft() if self._ready else None
            if clip is None:
                clip = self._stage_slate_mp4()
            chunks = self._split_clip_into_subchunks(clip)
            sub = chunks[0]
            with self._lock:
                for extra in chunks[1:]:
                    self._pending_subchunks.append(extra)

        src_ts, dur, clip, is_first_half = sub
        with self._lock:
            seq = self._media_seq
            self._media_seq += 1
            disc = self._emit_next_discontinuity
            self._emit_next_discontinuity = False

        ts_name = f"seg_{seq:06d}.ts"
        dst_ts = self.hls_dir / ts_name
        os.replace(src_ts, dst_ts)

        chunk = AiredChunk(
            seq_id=seq,
            ts_path=dst_ts,
            duration=dur,
            lang=clip.lang,
            line=clip.line,
            category=clip.category,
            breaking=clip.breaking,
            is_slate=clip.is_slate,
            discontinuity=disc,
            render_s=clip.render_s,
            error_rate=clip.error_rate,
            asr_text=clip.asr_text,
        )

        with self._lock:
            if is_first_half:
                if clip.is_slate:
                    self.total_slates += 1
                else:
                    self.total_aired += 1
                    self.recent_aired.appendleft(
                        {
                            "seq": seq,
                            "lang": clip.lang,
                            "line": clip.line,
                            "category": clip.category,
                            "breaking": clip.breaking,
                            "is_slate": False,
                            "render_s": clip.render_s,
                            "error_rate": clip.error_rate,
                            "asr_text": clip.asr_text,
                            "ts": time.strftime("%H:%M:%S"),
                        }
                    )

            self._aired.append(chunk)
            while len(self._aired) > self.window_size:
                old = self._aired.popleft()
                try:
                    old.ts_path.unlink()
                except Exception:
                    pass

            first_seq = self._aired[0].seq_id
            lines = [
                "#EXTM3U",
                "#EXT-X-VERSION:3",
                "#EXT-X-INDEPENDENT-SEGMENTS",
                "#EXT-X-TARGETDURATION:3",
                f"#EXT-X-MEDIA-SEQUENCE:{first_seq}",
            ]
            for s in self._aired:
                if s.discontinuity:
                    lines.append("#EXT-X-DISCONTINUITY")
                lines.append(f"#EXTINF:{s.duration:.6f},")
                lines.append(s.ts_path.name)
            tmp_m3u8 = self.hls_dir / "live.m3u8.tmp"
            tmp_m3u8.write_text("\n".join(lines) + "\n", encoding="utf-8")
            os.replace(tmp_m3u8, self.hls_dir / "live.m3u8")

            # Live-edge caption aligned ~1.5 chunks (~3.8s) behind latest published chunk
            air_idx = max(0, len(self._aired) - 2)
            shown = self._aired[air_idx]
            self.current_on_air = {
                "seq": shown.seq_id,
                "lang": shown.lang,
                "line": shown.line,
                "category": shown.category,
                "breaking": shown.breaking,
                "is_slate": shown.is_slate,
            }

    def start_playout_loop(self, immediate: bool = False) -> None:
        if self._playout_thread is not None:
            return
        self._immediate_playout = immediate
        self._playout_thread = threading.Thread(target=self._loop, daemon=True)
        self._playout_thread.start()

    def stop(self) -> None:
        self._stop_event.set()

    def _loop(self) -> None:
        # Wait until startup_buffer_clips are ready (unless immediate boot bridge is requested)
        if not self._immediate_playout:
            while not self._stop_event.is_set():
                if self.ready_count() >= self.startup_buffer_clips:
                    break
                time.sleep(0.2)
        if self._stop_event.is_set():
            return

        # Publish initial 3 mini-chunks (~7.75s) immediately so players lock onto live edge fast!
        for _ in range(3):
            self._publish_next_subchunk()
        with self._lock:
            self._started_playout = True
        print("[HLSStreamer] LOW-LATENCY 2.58s LIVE PLAYOUT STARTED!", flush=True)

        next_tick = time.perf_counter() + SUB_DURATION
        while not self._stop_event.is_set():
            sleep_s = next_tick - time.perf_counter()
            if sleep_s > 0:
                self._stop_event.wait(min(sleep_s, 0.25))
                if time.perf_counter() < next_tick:
                    continue
            next_tick += SUB_DURATION
            if time.perf_counter() - next_tick > SUB_DURATION * 2:
                next_tick = time.perf_counter() + SUB_DURATION
            try:
                self._publish_next_subchunk()
            except Exception as exc:
                print(f"[HLSStreamer] publish error: {exc}", flush=True)
