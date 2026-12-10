"""Bilibili, YouTube and every other site yt-dlp supports."""

from __future__ import annotations

import os
from typing import Any

from subgrab.models import Media, SubgrabError, SubtitleTrack

# Bilibili's CDN answers whole-file GETs from non-browser clients with HTTP 567 but serves
# ranged requests normally, so always download in chunks. Harmless for other sites.
CHUNK = 5 * 1024 * 1024
SKIP_LANGS = {"danmaku", "live_chat", "rechat", "comments"}


class _QuietLogger:
    """Swallow yt-dlp's own output; errors surface through exceptions instead."""

    def debug(self, msg: str) -> None:
        pass

    info = warning = error = debug


FORMATS = ("bestaudio", "worstaudio", "best")


def _backoff(n: int) -> float:
    return min(2.0**n, 20.0)


def _opts(cookies_from_browser: str | None, **extra: Any) -> dict:
    o: dict[str, Any] = {
        "quiet": True,
        "no_warnings": True,
        "noprogress": True,
        "logger": _QuietLogger(),
        "http_chunk_size": CHUNK,
        # CDNs (Bilibili especially) occasionally reset connections; back off and retry
        "retries": 8,
        "fragment_retries": 8,
        "retry_sleep_functions": {"http": _backoff, "fragment": _backoff},
        "socket_timeout": 30,
    }
    if cookies_from_browser:
        o["cookiesfrombrowser"] = (cookies_from_browser,)
    o.update(extra)
    return o


def _platform(info: dict) -> str:
    key = (info.get("extractor_key") or info.get("extractor") or "web").lower()
    if key.startswith("bili"):
        return "bilibili"
    if key.startswith("youtube"):
        return "youtube"
    return key


def _tracks(info: dict) -> list[SubtitleTrack]:
    out: list[SubtitleTrack] = []
    for auto, field in ((False, "subtitles"), (True, "automatic_captions")):
        for lang, fmts in (info.get(field) or {}).items():
            if lang in SKIP_LANGS or not fmts:
                continue
            by_ext = {f.get("ext"): f for f in fmts}
            f = next((by_ext[e] for e in ("srt", "vtt", "json") if e in by_ext), None)
            if f is None:
                continue
            if auto and "tlang=" in (f.get("url") or ""):
                continue  # YouTube machine translations of the auto captions, not transcripts
            # Bilibili labels its speech-recognition subtitles "ai-zh", "ai-en", ...
            is_auto = auto or lang.startswith("ai-")
            out.append(
                SubtitleTrack(
                    lang=lang, ext=f["ext"], url=f.get("url"), data=f.get("data"), auto=is_auto
                )
            )
    return out


class YtdlpItem:
    def __init__(self, info: dict, cookies_from_browser: str | None):
        self.info = info
        self.cookies = cookies_from_browser
        self.media = Media(
            platform=_platform(info),
            id=str(info.get("id")),
            title=info.get("title") or str(info.get("id")),
            url=info.get("webpage_url") or info.get("original_url") or "",
            duration=info.get("duration"),
            subtitles=_tracks(info),
        )

    def fetch_subtitle(self, track: SubtitleTrack) -> str:
        if track.data:
            return track.data
        import yt_dlp

        with yt_dlp.YoutubeDL(_opts(self.cookies)) as ydl:
            return ydl.urlopen(track.url).read().decode("utf-8", "replace")

    def download_audio(self, workdir: str) -> str:
        import yt_dlp

        tmpl = os.path.join(workdir, "audio.%(ext)s")
        last: Exception | None = None
        # if the best audio stream keeps failing (e.g. one CDN node misbehaves), fall back to
        # other streams, which are usually served from different mirrors
        # Browser cookies can also hurt: a logged-in YouTube session is served by player
        # clients that hide most audio formats, so every format is retried without cookies.
        attempts = [(c, f) for c in dict.fromkeys([self.cookies, None]) for f in FORMATS]
        for cookies, fmt in attempts:
            opts = _opts(cookies, format=fmt, outtmpl=tmpl, noplaylist=True)
            with yt_dlp.YoutubeDL(opts) as ydl:
                try:
                    info = ydl.extract_info(self.media.url, download=True)
                except Exception as e:  # DownloadError, postprocessor errors, network errors
                    last = e
                    continue
            for d in info.get("requested_downloads") or []:
                if d.get("filepath") and os.path.exists(d["filepath"]):
                    return d["filepath"]
            for name in os.listdir(workdir):
                if name.startswith("audio.") and not name.endswith(".part"):
                    return os.path.join(workdir, name)
        msg = str(last).replace("ERROR: ", "") if last else "no audio file was produced"
        raise SubgrabError(f"download failed: {msg}")


def resolve(
    url: str, *, cookies_from_browser: str | None = None, all_parts: bool = False
) -> list[YtdlpItem]:
    import yt_dlp

    # Bilibili's extractor only fetches subtitle info when subtitles are requested; nothing is
    # written because we never download in this step.
    opts = _opts(
        cookies_from_browser,
        noplaylist=not all_parts,
        skip_download=True,
        writesubtitles=True,
        writeautomaticsub=True,
        # metadata and subtitles only; a missing audio format must not fail this step
        ignore_no_formats_error=True,
    )
    with yt_dlp.YoutubeDL(opts) as ydl:
        try:
            info = ydl.extract_info(url, download=False)
        except yt_dlp.utils.DownloadError as e:
            raise SubgrabError(str(e).replace("ERROR: ", "")) from e
    if info is None:
        raise SubgrabError(f"nothing found at {url}")
    entries = list(info.get("entries") or []) if info.get("_type") == "playlist" else [info]
    entries = [e for e in entries if e]
    if not entries:
        raise SubgrabError(f"no videos found at {url}")
    return [YtdlpItem(e, cookies_from_browser) for e in entries]
