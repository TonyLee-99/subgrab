"""URL in, subtitle files out."""

from __future__ import annotations

import fnmatch
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from dataclasses import dataclass, field

from subgrab import formats
from subgrab.cues import build_cues
from subgrab.models import Cue, Result, SubgrabError, SubtitleTrack

DEFAULT_SUB_LANGS = ["zh-Hans", "zh-CN", "zh*", "en*", "*"]


@dataclass
class Options:
    out_dir: str = "."
    formats: list[str] = field(default_factory=lambda: ["srt", "txt"])
    backend: str = "auto"
    model: str | None = None
    language: str | None = None
    sub_langs: list[str] = field(default_factory=lambda: list(DEFAULT_SUB_LANGS))
    force_asr: bool = False
    accept_auto_subs: bool = False
    cookies_from_browser: str | None = None
    all_parts: bool = False
    hotwords: list[str] = field(default_factory=list)
    title_hint: bool = True
    keep_audio: bool = False


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def safe_name(s: str, limit: int = 80) -> str:
    s = re.sub(r'[\\/:*?"<>|\r\n\t]+', " ", s).strip().strip(".")
    s = re.sub(r"\s+", " ", s)
    return s[:limit].rstrip() or "video"


_NAMEISH = re.compile(r"^(?=.*[A-Za-z])(?=.*[A-Z0-9])[A-Za-z0-9][A-Za-z0-9+.\-]*$")
_NOT_NAMES = re.compile(
    r"^(?:[pPeE][pP]?\d+|The|A|An|And|Of|In|On|To|For|With|How|What|Why|Is|Are)$"
)


def title_keywords(title: str, limit: int = 8) -> list[str]:
    """Pick name-like Latin terms from a title ("GPT-6 Astra", "TEDxTaipei", "May Chen").

    Passing the whole title as context was measured to make Qwen3-ASR *translate* Chinese
    speech into English when the title contained an English sentence (CER 3.7% -> 12.4% on a
    TEDx talk). Capitalised or numeric tokens carry the proper nouns without the sentence.
    Adjacent tokens are kept together so multi-word names survive.
    """
    phrases: list[str] = []
    for run in re.split(r"[^A-Za-z0-9+.\- ]+", title):
        cur: list[str] = []
        for tok in run.split(" "):
            tok = tok.strip(".-")
            if tok and _NAMEISH.match(tok) and not _NOT_NAMES.match(tok):
                cur.append(tok)
            else:
                if cur:
                    phrases.append(" ".join(cur))
                cur = []
        if cur:
            phrases.append(" ".join(cur))
    seen: list[str] = []
    for p in phrases:
        # names are 1-3 words; longer Title Case runs are headline sentences
        if len(p) > 1 and len(p.split()) <= 3 and p not in seen:
            seen.append(p)
    return seen[:limit]


def choose_track(
    tracks: list[SubtitleTrack], prefs: list[str], accept_auto: bool
) -> SubtitleTrack | None:
    pools = [[t for t in tracks if not t.auto]]
    if accept_auto:
        pools.append([t for t in tracks if t.auto])
    for pool in pools:
        for pat in prefs:
            for t in pool:
                lang = t.lang[3:] if t.lang.startswith("ai-") else t.lang
                if fnmatch.fnmatch(lang.lower(), pat.lower()):
                    return t
    return None


def to_wav(src: str, dst: str) -> None:
    if not shutil.which("ffmpeg"):
        raise SubgrabError(
            "ffmpeg not found. Install it: brew install ffmpeg / apt install ffmpeg / winget install ffmpeg"
        )
    proc = subprocess.run(
        ["ffmpeg", "-v", "error", "-y", "-i", src, "-vn", "-ac", "1", "-ar", "16000", dst],
        capture_output=True,
        text=True,
    )
    if proc.returncode != 0:
        raise SubgrabError(f"ffmpeg failed: {proc.stderr.strip()[:300]}")


def write_outputs(cues: list[Cue], result: Result, opts: Options) -> dict[str, str]:
    os.makedirs(opts.out_dir, exist_ok=True)
    m = result.media
    stem = os.path.join(opts.out_dir, f"{safe_name(m.title)} [{m.id}]")
    files = {fmt: f"{stem}.{fmt}" for fmt in opts.formats}
    result.files = files  # so the JSON output lists every file, itself included
    for fmt, path in files.items():
        if fmt == "json":
            payload = result.to_dict() | {"cues": [c.__dict__ for c in cues]}
            content = json.dumps(payload, ensure_ascii=False, indent=2)
        else:
            content = formats.WRITERS[fmt](cues)
        with open(path, "w", encoding="utf-8") as f:
            f.write(content)
    return files


def process_item(item, opts: Options, backend_cache: dict) -> Result:
    m = item.media
    t0 = time.perf_counter()
    dur = f", {m.duration / 60:.1f} min" if m.duration else ""
    log(f"▶ [{m.platform}] {m.title}{dur}")

    track = (
        None if opts.force_asr else choose_track(m.subtitles, opts.sub_langs, opts.accept_auto_subs)
    )
    if track:
        kind = "platform-auto" if track.auto else "official"
        log(f"  using {kind} subtitles ({track.lang})")
        cues = formats.parse_any(item.fetch_subtitle(track), track.ext)
        result = Result(media=m, source=f"{kind}:{track.lang}", cues=cues)
        result.timings["total_s"] = round(time.perf_counter() - t0, 2)
        result.files = write_outputs(cues, result, opts)
        return result

    if m.subtitles and not opts.force_asr:
        auto_langs = ", ".join(t.lang for t in m.subtitles if t.auto)
        if auto_langs:
            log(
                f"  only platform auto-subtitles exist ({auto_langs}); transcribing locally (use --accept-auto-subs to take them)"
            )
    elif not opts.force_asr:
        log("  no subtitles on the platform; transcribing locally")
        if m.platform == "bilibili" and not opts.cookies_from_browser:
            log(
                "  hint: Bilibili only shows subtitles to logged-in users. Add "
                "--cookies-from-browser chrome (or firefox/edge/safari) to use them when they exist"
            )

    work = tempfile.mkdtemp(prefix="subgrab-")
    try:
        t1 = time.perf_counter()
        media_file = item.download_audio(work)
        wav = os.path.join(work, "audio16k.wav")
        to_wav(media_file, wav)
        t2 = time.perf_counter()
        log(f"  downloaded in {t2 - t1:.1f}s")

        key = (opts.backend, opts.model)
        if key not in backend_cache:
            from subgrab.asr import get_backend

            backend_cache[key] = get_backend(opts.backend, opts.model)
        backend = backend_cache[key]
        hot = list(opts.hotwords)
        if opts.title_hint and m.title:
            # Titles name the people, products and jargon the audio is about; giving those
            # names to the recogniser fixes many proper-noun errors (e.g. "GPT-6 Astra").
            hot += [k for k in title_keywords(m.title) if k not in hot]
        if hot:
            log(f"  hotwords: {', '.join(hot)}")
        words = backend.transcribe(wav, language=opts.language, hotwords=hot)
        cues = build_cues(words)
        t3 = time.perf_counter()
        log(f"  transcribed in {t3 - t2:.1f}s ({backend.name})")
        result = Result(media=m, source=f"asr:{backend.name}", cues=cues)
        result.timings = {
            "download_s": round(t2 - t1, 2),
            "asr_s": round(t3 - t2, 2),
            "total_s": round(t3 - t0, 2),
        }
        if opts.keep_audio:
            os.makedirs(opts.out_dir, exist_ok=True)
            ext = os.path.splitext(media_file)[1]
            shutil.copy(
                media_file, os.path.join(opts.out_dir, f"{safe_name(m.title)} [{m.id}]{ext}")
            )
        result.files = write_outputs(cues, result, opts)
        return result
    finally:
        shutil.rmtree(work, ignore_errors=True)


def run(urls: list[str], opts: Options) -> list[Result | SubgrabError]:
    from subgrab.sources import resolve

    results: list[Result | SubgrabError] = []
    backend_cache: dict = {}
    for url in urls:
        try:
            items = resolve(
                url, cookies_from_browser=opts.cookies_from_browser, all_parts=opts.all_parts
            )
        except Exception as e:  # one bad link must not abort the others
            err = e if isinstance(e, SubgrabError) else SubgrabError(f"{type(e).__name__}: {e}")
            log(f"✗ {url}: {err}")
            results.append(err)
            continue
        for item in items:
            try:
                r = process_item(item, opts, backend_cache)
                for path in r.files.values():
                    log(f"  ✓ {path}")
                results.append(r)
            except Exception as e:
                err = e if isinstance(e, SubgrabError) else SubgrabError(f"{type(e).__name__}: {e}")
                log(f"✗ {item.media.title}: {err}")
                results.append(err)
    return results
