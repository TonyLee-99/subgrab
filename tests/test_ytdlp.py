import os

import yt_dlp

from subgrab.sources import ytdlp


class FakeYDL:
    """Mimics YouTube with browser cookies: no audio formats unless cookies are dropped."""

    calls: list[dict] = []

    def __init__(self, opts):
        self.opts = opts
        FakeYDL.calls.append(opts)

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        return False

    def extract_info(self, url, download=False):
        if self.opts.get("cookiesfrombrowser"):
            raise yt_dlp.utils.DownloadError("Requested format is not available")
        path = self.opts["outtmpl"].replace("%(ext)s", "m4a")
        with open(path, "wb") as f:
            f.write(b"audio")
        return {"requested_downloads": [{"filepath": path}]}


def test_download_retries_without_cookies(monkeypatch, tmp_path):
    FakeYDL.calls = []
    monkeypatch.setattr(yt_dlp, "YoutubeDL", FakeYDL)
    item = ytdlp.YtdlpItem({"id": "x", "extractor_key": "Youtube", "webpage_url": "u"}, "chrome")
    path = item.download_audio(str(tmp_path))
    assert os.path.basename(path) == "audio.m4a"
    assert [bool(c.get("cookiesfrombrowser")) for c in FakeYDL.calls] == [True, True, True, False]


def test_resolve_tolerates_missing_formats(monkeypatch):
    seen = {}

    class ResolveYDL(FakeYDL):
        def extract_info(self, url, download=False):
            seen.update(self.opts)
            return {"id": "x", "extractor_key": "Youtube", "title": "t"}

    monkeypatch.setattr(yt_dlp, "YoutubeDL", ResolveYDL)
    items = ytdlp.resolve("https://youtu.be/x", cookies_from_browser="chrome")
    assert len(items) == 1
    assert seen["ignore_no_formats_error"] is True
