"""Xiaohongshu / RedNote video notes.

yt-dlp's extractor does not follow the redirect to rednote.com that visitors outside mainland
China get, and the page state is JavaScript (``undefined``, ``new Set([])``) rather than JSON.
This module handles both. Share links (xhslink.com) and full links with ``xsec_token`` work
without logging in; links stripped of their token usually need ``--cookies-from-browser``.
"""

from __future__ import annotations

import json
import os
import re

from subgrab.models import Media, SubgrabError

UA_REFERER = "https://www.xiaohongshu.com/"
_STATE = re.compile(r"window\.__INITIAL_STATE__\s*=\s*(\{.*?\})\s*</script>", re.S)
_NOTE_ID = re.compile(r"/(?:explore|discovery/item|search_result|item)/([0-9a-f]{24})")


def parse_state(html: str) -> dict:
    m = _STATE.search(html)
    if not m:
        raise SubgrabError(
            "could not find note data on the page (the link may need its xsec_token)"
        )
    raw = m.group(1)
    raw = re.sub(r"\bundefined\b", "null", raw)
    raw = re.sub(r"new (?:Set|Map)\((\[.*?\])\)", r"\1", raw)
    return json.loads(raw)


def extract_note(state: dict, note_id: str | None = None) -> dict:
    notes = (state.get("note") or {}).get("noteDetailMap") or {}
    if note_id and note_id in notes:
        cand = notes[note_id]
    else:
        cand = next((v for v in notes.values() if (v or {}).get("note")), None)
    note = (cand or {}).get("note") or {}
    if not note:
        raise SubgrabError(
            "note not available: it may be deleted, private, or the link lost its xsec_token. "
            "Use the full share link, or pass --cookies-from-browser"
        )
    return note


def pick_stream(note: dict) -> list[str]:
    """Return candidate URLs for the smallest stream (audio is identical across qualities)."""
    if note.get("type") != "video":
        raise SubgrabError("this note is an image post, not a video")
    streams = ((note.get("video") or {}).get("media") or {}).get("stream") or {}
    flat = [s for lst in streams.values() for s in (lst or []) if s.get("masterUrl")]
    if not flat:
        raise SubgrabError("no playable stream found in this note")
    # prefer h264 (most compatible), then smallest
    flat.sort(
        key=lambda s: (
            s.get("videoCodec") not in (None, "h264"),
            s.get("size") or 0,
            s.get("height") or 0,
        )
    )
    best = flat[0]
    return [best["masterUrl"], *(best.get("backupUrls") or [])]


class XhsItem:
    def __init__(self, note: dict, page_url: str, session):
        self.session = session
        self.note = note
        nid = note.get("noteId") or ""
        title = note.get("title") or (note.get("desc") or "").split("\n")[0][:60] or nid
        dur = None
        for lst in (((note.get("video") or {}).get("media") or {}).get("stream") or {}).values():
            for s in lst or []:
                if s.get("duration"):
                    dur = s["duration"] / 1000
        self.media = Media(platform="xiaohongshu", id=nid, title=title, url=page_url, duration=dur)

    def fetch_subtitle(self, track):  # Xiaohongshu has no downloadable subtitle tracks
        raise SubgrabError("Xiaohongshu has no subtitle tracks")

    def download_audio(self, workdir: str) -> str:
        path = os.path.join(workdir, "video.mp4")
        last = None
        for url in pick_stream(self.note):
            try:
                r = self.session.get(url, headers={"Referer": UA_REFERER}, timeout=120, stream=True)
                if r.status_code != 200:
                    last = f"HTTP {r.status_code}"
                    continue
                with open(path, "wb") as f:
                    for chunk in r.iter_content(chunk_size=1 << 20):
                        f.write(chunk)
                if os.path.getsize(path) > 1024:
                    return path
            except Exception as e:  # try the next CDN mirror
                last = str(e)
        raise SubgrabError(f"could not download the video from any mirror ({last})")


def _session(cookies_from_browser: str | None):
    from curl_cffi import requests

    s = requests.Session(impersonate="chrome")
    if cookies_from_browser:
        from yt_dlp.cookies import extract_cookies_from_browser

        for c in extract_cookies_from_browser(cookies_from_browser):
            if any(d in c.domain for d in ("xiaohongshu", "rednote", "xhscdn")):
                s.cookies.set(c.name, c.value, domain=c.domain)
    return s


def resolve(url: str, *, cookies_from_browser: str | None = None) -> list[XhsItem]:
    s = _session(cookies_from_browser)
    try:
        r = s.get(url, allow_redirects=True, timeout=30)
    except Exception as e:
        raise SubgrabError(f"could not open {url}: {e}") from e
    final = str(r.url)
    if "/404" in final or "error_code=" in final:
        raise SubgrabError(
            "Xiaohongshu says this note can't be viewed. Use the full share link (with xsec_token), "
            "or log in in your browser and pass --cookies-from-browser chrome"
        )
    m = _NOTE_ID.search(final) or _NOTE_ID.search(url)
    note = extract_note(parse_state(r.text), m.group(1) if m else None)
    return [XhsItem(note, final, s)]
