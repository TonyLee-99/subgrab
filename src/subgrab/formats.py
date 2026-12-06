"""Read and write subtitle formats (SRT, WebVTT, Bilibili JSON) and plain-text transcripts."""

from __future__ import annotations

import html
import json
import re

from subgrab.models import Cue

_TS = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")


def _parse_ts(s: str) -> float:
    m = _TS.search(s)
    if not m:
        raise ValueError(f"bad timestamp: {s!r}")
    h, mnt, sec, frac = m.groups()
    return int(h or 0) * 3600 + int(mnt) * 60 + int(sec) + int(frac.ljust(3, "0")) / 1000


def format_ts(seconds: float, sep: str = ",") -> str:
    ms = max(0, round(seconds * 1000))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02}{sep}{ms:03}"


_TAG = re.compile(r"<[^>]+>|\{\\[^}]*\}")


def parse_srt_or_vtt(text: str) -> list[Cue]:
    """Parse SRT or WebVTT. Styling tags are stripped; rolling duplicate lines are collapsed."""
    text = text.replace("\r\n", "\n").replace("\r", "\n").lstrip("﻿")
    cues: list[Cue] = []
    for block in re.split(r"\n\s*\n", text):
        lines = [ln for ln in block.strip().split("\n") if ln.strip()]
        idx = next((i for i, ln in enumerate(lines) if "-->" in ln), None)
        if idx is None:
            continue
        a, b = lines[idx].split("-->", 1)
        body = " ".join(html.unescape(_TAG.sub("", ln)).strip() for ln in lines[idx + 1 :])
        body = body.strip()
        if not body:
            continue
        cue = Cue(_parse_ts(a), _parse_ts(b.strip().split(" ")[0]), body)
        if cues and cues[-1].text == cue.text and cue.start - cues[-1].end < 0.05:
            cues[-1].end = cue.end
        else:
            cues.append(cue)
    return cues


def parse_bilibili_json(text: str) -> list[Cue]:
    data = json.loads(text)
    return [
        Cue(float(x["from"]), float(x["to"]), str(x["content"]).strip())
        for x in data.get("body", [])
        if str(x.get("content", "")).strip()
    ]


def parse_any(text: str, ext: str) -> list[Cue]:
    ext = ext.lower()
    if ext in ("json", "bcc") or text.lstrip().startswith("{"):
        return parse_bilibili_json(text)
    return parse_srt_or_vtt(text)


def to_srt(cues: list[Cue]) -> str:
    return "".join(
        f"{i}\n{format_ts(c.start)} --> {format_ts(c.end)}\n{c.text}\n\n"
        for i, c in enumerate(cues, 1)
    )


def to_vtt(cues: list[Cue]) -> str:
    body = "".join(
        f"{format_ts(c.start, '.')} --> {format_ts(c.end, '.')}\n{c.text}\n\n" for c in cues
    )
    return "WEBVTT\n\n" + body


def to_txt(cues: list[Cue], timestamps: bool = True) -> str:
    if not timestamps:
        return "\n".join(c.text for c in cues) + "\n"
    out = []
    for c in cues:
        h, rem = divmod(int(c.start), 3600)
        m, s = divmod(rem, 60)
        stamp = f"{h}:{m:02}:{s:02}" if h else f"{m:02}:{s:02}"
        out.append(f"[{stamp}] {c.text}")
    return "\n".join(out) + "\n"


WRITERS = {"srt": to_srt, "vtt": to_vtt, "txt": to_txt}
