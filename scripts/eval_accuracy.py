"""Score a subgrab transcript against a human-made reference subtitle.

    uv run --with jiwer --with opencc-python-reimplemented python scripts/eval_accuracy.py \
        REFERENCE.srt HYPOTHESIS.srt [--lang zh|en]

Chinese is scored by character error rate (CER) after converting both sides to simplified
characters and dropping punctuation/whitespace; English by word error rate (WER) after
lower-casing and dropping punctuation. Numbers are compared as written, so "百分之九十五" vs
"95%" counts as errors: the score is a fair upper bound, not a flattering one.
"""

from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from subgrab.formats import parse_any  # noqa: E402


def load_text(path: str) -> str:
    p = Path(path)
    return " ".join(c.text for c in parse_any(p.read_text(encoding="utf-8"), p.suffix.lstrip(".")))


# Variants the audio cannot distinguish, sound tags and filler particles (--normalize only)
_ZH_SAME = str.maketrans({"妳": "你", "她": "他", "地": "的", "得": "的", "喔": "哦", "著": "着"})
_ZH_TAGS = re.compile(r"[（(]?(?:笑声|掌声|笑|音乐)[)）]?")
_ZH_FILLERS = re.compile(r"[呃啊嗯哦呐欸唉哎呢吶]")


def norm_zh(s: str, deep: bool = False) -> str:
    import opencc

    s = opencc.OpenCC("t2s").convert(s)
    if deep:
        s = _ZH_FILLERS.sub("", _ZH_TAGS.sub("", s).translate(_ZH_SAME))
    return re.sub(r"[^\w]|_", "", s).lower()


def norm_en(s: str) -> str:
    s = s.lower().replace("’", "'")
    s = re.sub(r"[^a-z0-9' ]+", " ", s)
    return re.sub(r"\s+", " ", s).strip()


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("reference")
    ap.add_argument("hypothesis")
    ap.add_argument("--lang", choices=["zh", "en"], default="zh")
    ap.add_argument(
        "--skip-ref-lines",
        type=int,
        default=0,
        help="drop credits lines at the start of the reference",
    )
    ap.add_argument(
        "--normalize",
        action="store_true",
        help="zh only: also equate 妳/你, 她/他, 的/地/得 etc. and drop sound tags and fillers",
    )
    a = ap.parse_args()

    import jiwer

    ref_path = Path(a.reference)
    ref_cues = parse_any(ref_path.read_text(encoding="utf-8"), ref_path.suffix.lstrip("."))
    ref = " ".join(c.text for c in ref_cues[a.skip_ref_lines :])
    hyp = load_text(a.hypothesis)
    if a.lang == "zh":
        r, h = norm_zh(ref, a.normalize), norm_zh(hyp, a.normalize)
        out = jiwer.process_characters(r, h)
        rate, unit = out.cer, "CER"
        n = len(r)
    else:
        r, h = norm_en(ref), norm_en(hyp)
        out = jiwer.process_words(r, h)
        rate, unit = out.wer, "WER"
        n = len(r.split())
    print(
        f"{unit} {rate:.2%}  (ref {n} units; sub {out.substitutions}, "
        f"del {out.deletions}, ins {out.insertions})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
