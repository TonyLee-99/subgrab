"""Qwen3-ASR on Apple Silicon via mlx-audio, with word timestamps from Qwen3-ForcedAligner."""

from __future__ import annotations

import re
import sys

from subgrab.cues import assign_times, is_cjk_text, spread_times
from subgrab.models import SubgrabError, Word

ASR_MODEL = "mlx-community/Qwen3-ASR-1.7B-bf16"
ALIGN_MODEL = "mlx-community/Qwen3-ForcedAligner-0.6B-8bit"
SR = 16000

_LANG_NAMES = {
    "zh": "Chinese",
    "en": "English",
    "ja": "Japanese",
    "ko": "Korean",
    "yue": "Cantonese",
}


def _align_language(text: str, forced: str | None) -> str:
    if forced:
        return _LANG_NAMES.get(forced.split("-")[0].lower(), forced)
    if re.search(r"[぀-ヿ]", text):
        return "Japanese"
    if re.search(r"[가-힯]", text):
        return "Korean"
    return "Chinese" if is_cjk_text(text) else "English"


class QwenMLX:
    name = "qwen-mlx"

    def __init__(self, model: str | None = None):
        try:
            from mlx_audio.stt import load  # noqa: F401
        except ImportError as e:  # pragma: no cover - depends on platform extras
            raise SubgrabError(
                f"mlx-audio could not be imported ({e}); reinstall subgrab on an Apple Silicon Mac"
            ) from e
        self.model_id = model or ASR_MODEL

    def transcribe(self, wav: str, *, language: str | None, hotwords: list[str]) -> list[Word]:
        from mlx_audio.stt import load
        from mlx_audio.stt.utils import load_audio

        print(
            f"  loading {self.model_id} (first run downloads ~5.4 GB incl. the aligner)",
            file=sys.stderr,
        )
        asr = load(self.model_id)
        out = asr.generate(
            wav,
            chunk_duration=30.0,
            language=language,
            hotwords=hotwords or None,
            verbose=False,
        )
        segments = [s for s in (out.segments or []) if (s.get("text") or "").strip()]
        del asr

        print(f"  aligning {len(segments)} chunks with {ALIGN_MODEL}", file=sys.stderr)
        aligner = load(ALIGN_MODEL)
        audio = load_audio(wav)
        words: list[Word] = []
        for seg in segments:
            text = seg["text"].strip()
            a, b = float(seg["start"]), float(seg["end"])
            clip = audio[int(a * SR) : int(b * SR)]
            try:
                res = aligner.generate(
                    audio=clip, text=text, language=_align_language(text, language)
                )
                aligned = [(it.text, it.start_time, it.end_time) for it in res]
            except Exception as e:  # keep going; the chunk gets coarse timing
                print(f"  warning: alignment failed for {a:.0f}s-{b:.0f}s: {e}", file=sys.stderr)
                aligned = []
            if aligned:
                words.extend(assign_times(text, aligned, a, b))
            else:
                words.extend(spread_times(text, a, b))
        return words
