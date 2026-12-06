"""Video sources. Each source turns a URL into ``Item``s that can list subtitles and fetch audio."""

from __future__ import annotations

import re
from typing import Protocol

from subgrab.models import Media

XHS_HOSTS = re.compile(r"(?:^|\.)(?:xiaohongshu\.com|xhslink\.com|rednote\.com|xhs\.cn)$", re.I)


class Item(Protocol):
    media: Media

    def download_audio(self, workdir: str) -> str: ...

    def fetch_subtitle(self, track) -> str: ...


def host_of(url: str) -> str:
    m = re.match(r"^[a-z]+://([^/:?#]+)", url.strip(), re.I)
    return (m.group(1) if m else "").lower()


def is_xiaohongshu(url: str) -> bool:
    return bool(XHS_HOSTS.search(host_of(url)))


def resolve(
    url: str, *, cookies_from_browser: str | None = None, all_parts: bool = False
) -> list[Item]:
    url = url.strip()
    if not re.match(r"^[a-z]+://", url, re.I):
        # bare BV/av ids are common when people copy from Bilibili
        if re.fullmatch(r"(?:BV[0-9A-Za-z]{10}|av\d+)", url):
            url = f"https://www.bilibili.com/video/{url}"
        else:
            url = "https://" + url
    if is_xiaohongshu(url):
        from subgrab.sources.xiaohongshu import resolve as xhs

        return xhs(url, cookies_from_browser=cookies_from_browser)
    from subgrab.sources.ytdlp import resolve as ytdlp

    return ytdlp(url, cookies_from_browser=cookies_from_browser, all_parts=all_parts)
