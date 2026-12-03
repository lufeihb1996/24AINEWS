# -*- coding: utf-8 -*-
"""1:1 Raw Prompt Pass-Through for MiniMax-H3 (Qwen3-VL-32B native conditioning).
Whatever prompt the user enters (Chinese / Japanese / English natural text or full H3 structured prompt)
is passed directly to Qwen3-VL-32B with zero translation and zero template wrapping.
"""
from __future__ import annotations


def direct_viewer_t2va(user_text: str, style: str = "cinema") -> str:
    """Return the viewer's prompt verbatim with zero modification."""
    _ = style
    return (user_text or "").strip()
