"""faster-whisper backend (Linux, Windows, Intel Macs; CUDA when available)."""

from __future__ import annotations

import sys

from subgrab.models import SubgrabError, Word


def read_wav(path: str):
    """Read a 16-bit PCM WAV into float32 samples in [-1, 1]."""
    import wave

    import numpy as np

    with wave.open(path, "rb") as w:
        if w.getsampwidth() != 2:
            raise SubgrabError("expected 16-bit PCM WAV")
        data = np.frombuffer(w.readframes(w.getnframes()), dtype=np.int16)
        if w.getnchannels() > 1:
            data = data.reshape(-1, w.getnchannels()).mean(axis=1)
    return data.astype(np.float32) / 32768.0


def _has_cuda() -> bool:
    try:
        import ctranslate2

        return ctranslate2.get_cuda_device_count() > 0
    except Exception:
        return False


class FasterWhisper:
    name = "whisper"

    def __init__(self, model: str | None = None):
        try:
            import faster_whisper  # noqa: F401
        except ImportError as e:
            raise SubgrabError(
                f"faster-whisper could not be imported ({e}); install it with: "
                "pip install 'subgrab[whisper]'"
            ) from e
        self.cuda = _has_cuda()
        # large-v3 is the most accurate Whisper; turbo is ~6x faster with a small accuracy cost,
        # which matters on CPU.
        self.model_id = model or ("large-v3" if self.cuda else "large-v3-turbo")

    def transcribe(self, wav: str, *, language: str | None, hotwords: list[str]) -> list[Word]:
        from faster_whisper import WhisperModel

        device = "cuda" if self.cuda else "cpu"
        print(f"  loading whisper {self.model_id} on {device}", file=sys.stderr)
        model = WhisperModel(
            self.model_id, device=device, compute_type="float16" if self.cuda else "int8"
        )
        # Pass samples, not a path: faster-whisper's own decoder breaks with newer PyAV
        # releases ("unexpected keyword argument 'metadata_errors'"), and we already have
        # a 16 kHz mono WAV from ffmpeg.
        segments, info = model.transcribe(
            read_wav(wav),
            language=language,
            word_timestamps=True,
            # Measured on a 4-min TED-Ed talk vs. its human subtitles (large-v3-turbo, CPU):
            # VAD on + previous-text conditioning 2.6% WER; conditioning off 9.7% (a whole
            # passage skipped); VAD off 15.2%.
            vad_filter=True,
            condition_on_previous_text=True,
            hotwords=", ".join(hotwords) if hotwords else None,
        )
        print(
            f"  detected language: {info.language} ({info.language_probability:.0%})",
            file=sys.stderr,
        )
        words: list[Word] = []
        for seg in segments:
            for w in seg.words or []:
                t = w.word
                if t.strip():
                    words.append(Word(t.strip(), float(w.start), float(w.end), t.startswith(" ")))
        return words
