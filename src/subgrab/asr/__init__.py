"""Speech recognition backends.

``qwen-mlx``  Qwen3-ASR-1.7B + Qwen3-ForcedAligner on Apple Silicon (MLX). Default on Macs
              with M-series chips: best Chinese accuracy, detects language per 30 s chunk,
              so mixed Chinese/English videos come out right.
``whisper``   faster-whisper (large-v3 on GPU, large-v3-turbo on CPU). Default elsewhere.
"""

from __future__ import annotations

import platform
import sys
from typing import Protocol

from subgrab.models import SubgrabError, Word


class Backend(Protocol):
    name: str

    def transcribe(self, wav: str, *, language: str | None, hotwords: list[str]) -> list[Word]: ...


def apple_silicon() -> bool:
    return sys.platform == "darwin" and platform.machine() == "arm64"


def get_backend(name: str = "auto", model: str | None = None) -> Backend:
    if name == "auto":
        name = "qwen-mlx" if apple_silicon() else "whisper"
    if name == "qwen-mlx":
        if not apple_silicon():
            raise SubgrabError(
                "the qwen-mlx backend needs an Apple Silicon Mac; use --backend whisper"
            )
        from subgrab.asr.qwen_mlx import QwenMLX

        return QwenMLX(model)
    if name == "whisper":
        from subgrab.asr.whisper import FasterWhisper

        return FasterWhisper(model)
    raise SubgrabError(f"unknown backend {name!r} (choose: auto, qwen-mlx, whisper)")
