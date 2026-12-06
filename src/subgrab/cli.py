"""Command-line entry point."""

from __future__ import annotations

import argparse
import json
import sys

from subgrab import __version__
from subgrab.models import Result
from subgrab.pipeline import DEFAULT_SUB_LANGS, Options, run

EPILOG = """examples:
  subgrab https://www.bilibili.com/video/BV1AA1rzHEZH
  subgrab "https://www.xiaohongshu.com/explore/<id>?xsec_token=..." -o subs/
  subgrab BV1xx411c7mD --all-parts -f srt,txt,json
  subgrab https://youtu.be/<id> --force-asr --lang en
"""


def _csv(s: str) -> list[str]:
    return [x.strip() for x in s.split(",") if x.strip()]


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="subgrab",
        description="Paste a video link, get subtitles: official subtitles when they exist, "
        "local speech recognition when they don't.",
        epilog=EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    p.add_argument(
        "urls", nargs="+", metavar="URL", help="video links, share links, or Bilibili BV/av ids"
    )
    p.add_argument(
        "-o", "--out-dir", default=".", help="where to write files (default: current directory)"
    )
    p.add_argument(
        "-f",
        "--formats",
        type=_csv,
        default=["srt", "txt"],
        help="comma list of srt,txt,vtt,json (default: srt,txt)",
    )
    g = p.add_argument_group("speech recognition")
    g.add_argument(
        "--backend",
        default="auto",
        choices=["auto", "qwen-mlx", "whisper"],
        help="auto = qwen-mlx on Apple Silicon, whisper elsewhere",
    )
    g.add_argument("--model", help="override the model id for the chosen backend")
    g.add_argument(
        "--lang",
        dest="language",
        help="force the spoken language (e.g. zh, en); default: auto-detect",
    )
    g.add_argument(
        "--hotwords", type=_csv, default=[], help="comma list of names/terms to bias recognition"
    )
    g.add_argument(
        "--no-title-hint",
        dest="title_hint",
        action="store_false",
        help="don't pass the video title to the recogniser as context",
    )
    g.add_argument(
        "--force-asr", action="store_true", help="transcribe even if the platform has subtitles"
    )
    s = p.add_argument_group("platform subtitles & download")
    s.add_argument(
        "--sub-langs",
        type=_csv,
        default=DEFAULT_SUB_LANGS,
        help="preferred subtitle languages, glob patterns (default: %(default)s)",
    )
    s.add_argument(
        "--accept-auto-subs",
        action="store_true",
        help="use platform auto subtitles (Bilibili AI / YouTube auto captions) instead of transcribing",
    )
    s.add_argument(
        "--cookies-from-browser",
        metavar="BROWSER",
        help="use your browser login (chrome, firefox, edge, safari...) for members-only or login-gated subtitles",
    )
    s.add_argument(
        "--all-parts",
        action="store_true",
        help="process every part of a multi-part video / playlist",
    )
    s.add_argument("--keep-audio", action="store_true", help="also save the downloaded media file")
    p.add_argument("--json", action="store_true", help="print a JSON summary to stdout")
    p.add_argument("-V", "--version", action="version", version=f"subgrab {__version__}")
    return p


def main(argv: list[str] | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")
    a = build_parser().parse_args(argv)
    bad = [f for f in a.formats if f not in ("srt", "txt", "vtt", "json")]
    if bad:
        print(f"subgrab: unknown format(s): {', '.join(bad)}", file=sys.stderr)
        return 2
    opts = Options(
        out_dir=a.out_dir,
        formats=a.formats,
        backend=a.backend,
        model=a.model,
        language=a.language,
        sub_langs=a.sub_langs,
        force_asr=a.force_asr,
        accept_auto_subs=a.accept_auto_subs,
        cookies_from_browser=a.cookies_from_browser,
        all_parts=a.all_parts,
        hotwords=a.hotwords,
        title_hint=a.title_hint,
        keep_audio=a.keep_audio,
    )
    try:
        results = run(a.urls, opts)
    except KeyboardInterrupt:
        print("interrupted", file=sys.stderr)
        return 130
    ok = [r for r in results if isinstance(r, Result)]
    if a.json:
        out = [r.to_dict() if isinstance(r, Result) else {"error": str(r)} for r in results]
        print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0 if ok and len(ok) == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
