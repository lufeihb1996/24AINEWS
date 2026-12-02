# -*- coding: utf-8 -*-
"""Zero-VRAM CPU faster-whisper speech QC + visual anchor MSE / luma flicker gate."""
from __future__ import annotations

import difflib
import re
import time
from dataclasses import dataclass
from typing import Optional

import numpy as np

try:
    import zhconv  # type: ignore
except Exception:
    zhconv = None


def to_simplified(s: str) -> str:
    if zhconv is not None:
        try:
            return zhconv.convert(s, "zh-hans")
        except Exception:
            pass
    return s


def _norm_text(s: str, lang: str) -> str:
    s = s.lower().strip()
    if lang == "zh":
        s = to_simplified(s)
        return re.sub(r"[\s\W_]+", "", s, flags=re.UNICODE)
    if lang == "ja":
        return re.sub(r"[\s\W_]+", "", s, flags=re.UNICODE)
    return " ".join(re.findall(r"[a-z0-9']+", s))


def calc_error_rate(ref: str, hyp: str, lang: str) -> float:
    r = _norm_text(ref, lang)
    h = _norm_text(hyp, lang)
    if not r:
        return 0.0
    sr = list(r) if lang in ("zh", "ja") else r.split()
    sh = list(h) if lang in ("zh", "ja") else h.split()
    dist = 0
    for tag, i1, i2, j1, j2 in difflib.SequenceMatcher(None, sr, sh).get_opcodes():
        if tag == "replace":
            dist += max(i2 - i1, j2 - j1)
        elif tag == "delete":
            dist += i2 - i1
        elif tag == "insert":
            dist += j2 - j1
    return dist / max(1, len(sr))


def resample_audio_32k_to_16k_mono(audio_np: np.ndarray, sr: int = 32000) -> np.ndarray:
    """Fast pure-numpy stereo->mono + 32kHz->16kHz downsample for Whisper (zero subprocess overhead)."""
    arr = np.asarray(audio_np, dtype=np.float32)
    if arr.ndim == 2:
        # Handle either (C, N) or (N, C)
        if arr.shape[0] <= 4 and arr.shape[1] > arr.shape[0]:
            arr = arr.mean(axis=0)
        else:
            arr = arr.mean(axis=1)
    if sr == 32000:
        n = (len(arr) // 2) * 2
        return 0.5 * (arr[:n:2] + arr[1:n:2])
    if sr == 16000:
        return arr
    target_len = max(1, int(round(len(arr) * 16000 / sr)))
    xp = np.linspace(0.0, 1.0, len(arr), endpoint=False)
    x = np.linspace(0.0, 1.0, target_len, endpoint=False)
    return np.interp(x, xp, arr).astype(np.float32)


@dataclass
class QCResult:
    passed: bool
    reason: str
    error_rate: float
    asr_text: str
    asr_s: float
    mse_start: float
    mse_end: float
    max_luma_jump: float


class QCGate:
    """Runs faster-whisper large-v3-turbo on CPU int8 (zero GPU contention!) + visual sanity checks."""

    def __init__(
        self,
        zh_cer_limit: float = 0.22,
        en_wer_limit: float = 0.18,
        mse_limit: float = 0.015,
        luma_jump_limit: float = 0.14,
        cpu_threads: int = 12,
    ) -> None:
        self.zh_cer_limit = zh_cer_limit
        self.en_wer_limit = en_wer_limit
        self.mse_limit = mse_limit
        self.luma_jump_limit = luma_jump_limit
        self.cpu_threads = cpu_threads
        self._model = None
        self.available = False

    def load(self) -> None:
        from faster_whisper import WhisperModel

        t0 = time.perf_counter()
        self._model = WhisperModel(
            "large-v3-turbo",
            device="cpu",
            compute_type="int8",
            cpu_threads=self.cpu_threads,
        )
        self.available = True
        print(f"[QCGate] faster-whisper large-v3-turbo (CPU int8, {self.cpu_threads}t) ready in {time.perf_counter() - t0:.1f}s", flush=True)

    def evaluate(
        self,
        ref_line: str,
        lang: str,
        audio_np: np.ndarray,
        sr: int,
        mse_start: float,
        mse_end: float,
        max_luma_jump: float,
    ) -> QCResult:
        reasons: list[str] = []
        if mse_start > self.mse_limit or mse_end > self.mse_limit:
            reasons.append(f"anchor_mse({mse_start:.4f}/{mse_end:.4f})")
        if max_luma_jump > self.luma_jump_limit:
            reasons.append(f"flicker({max_luma_jump:.3f})")

        asr_text = ""
        asr_s = 0.0
        err = 0.0
        if self._model is not None:
            t0 = time.perf_counter()
            audio_16k = resample_audio_32k_to_16k_mono(audio_np, sr=sr)
            segs, _ = self._model.transcribe(audio_16k, language=lang, beam_size=1)
            asr_text = "".join(s.text for s in segs).strip()
            asr_s = time.perf_counter() - t0
            err = calc_error_rate(ref_line, asr_text, lang)
            lim = self.zh_cer_limit if lang in ("zh", "ja") else self.en_wer_limit
            if err > lim:
                reasons.append(f"{'CER' if lang in ('zh', 'ja') else 'WER'}={err*100:.1f}%>{lim*100:.0f}%")

        return QCResult(
            passed=len(reasons) == 0,
            reason="ok" if not reasons else "; ".join(reasons),
            error_rate=round(err, 4),
            asr_text=asr_text,
            asr_s=round(asr_s, 3),
            mse_start=round(mse_start, 5),
            mse_end=round(mse_end, 5),
            max_luma_jump=round(max_luma_jump, 4),
        )
