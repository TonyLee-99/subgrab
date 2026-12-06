import pytest

from subgrab.cli import build_parser, main
from subgrab.models import SubtitleTrack
from subgrab.pipeline import choose_track, safe_name
from subgrab.sources.ytdlp import _tracks


def test_choose_track_prefers_human_then_language_order():
    tracks = [
        SubtitleTrack("ai-zh", "srt", auto=True),
        SubtitleTrack("en", "srt"),
        SubtitleTrack("zh-Hans", "srt"),
    ]
    assert choose_track(tracks, ["zh-Hans", "zh*", "en*"], False).lang == "zh-Hans"
    assert choose_track(tracks[:2], ["zh*", "en*"], False).lang == "en"


def test_auto_tracks_only_when_accepted():
    tracks = [SubtitleTrack("ai-zh", "srt", auto=True)]
    assert choose_track(tracks, ["zh*"], False) is None
    assert choose_track(tracks, ["zh*"], True).lang == "ai-zh"


def test_ytdlp_tracks_skip_danmaku_and_flag_bilibili_ai():
    info = {
        "subtitles": {
            "danmaku": [{"ext": "xml", "url": "u"}],
            "ai-zh": [{"ext": "srt", "data": "1\n00:00:00,000 --> 00:00:01,000\nhi\n"}],
            "zh-CN": [{"ext": "json", "url": "j"}, {"ext": "srt", "url": "s"}],
        },
        "automatic_captions": {"en": [{"ext": "vtt", "url": "v"}]},
    }
    got = {t.lang: (t.ext, t.auto) for t in _tracks(info)}
    assert got == {"ai-zh": ("srt", True), "zh-CN": ("srt", False), "en": ("vtt", True)}


def test_safe_name():
    assert safe_name('a/b:c*?"<>|d') == "a b c d"
    assert safe_name("...") == "video"
    assert len(safe_name("x" * 300)) == 80


def test_cli_parses_lists():
    a = build_parser().parse_args(
        ["BV1AA1rzHEZH", "-f", "srt,json", "--hotwords", "Skild AI, PrismaX"]
    )
    assert a.formats == ["srt", "json"] and a.hotwords == ["Skild AI", "PrismaX"]


def test_cli_rejects_unknown_format(capsys):
    assert main(["BV1AA1rzHEZH", "-f", "docx"]) == 2


def test_version(capsys):
    with pytest.raises(SystemExit):
        main(["--version"])
    assert "subgrab" in capsys.readouterr().out


def test_title_keywords_keeps_names_drops_sentences():
    from subgrab.pipeline import title_keywords

    assert title_keywords("AI 终于把手伸到现实世界！GPT-6 Astra 搭配普通机械臂") == [
        "AI",
        "GPT-6 Astra",
    ]
    # an English sentence in the title must not be passed whole (it made Qwen3-ASR translate)
    kws = title_keywords(
        "如何不讓人生留下遺憾? | Breaking the power of guilt | 陳永儀 May Chen | TEDxTaipei"
    )
    assert "May Chen" in kws and "TEDxTaipei" in kws
    assert not any("power" in k or "guilt" in k for k in kws)
    assert title_keywords("p03 2013-10-08 The operating system - George Zaidan") == [
        "George Zaidan"
    ]
    assert title_keywords("纯中文标题") == []


def test_title_case_headlines_are_not_hotwords():
    from subgrab.pipeline import title_keywords

    kws = title_keywords(
        "情緒反應 Acknowledge and Embrace Your Negative Emotions | 陳永儀 May Chen"
    )
    assert "Embrace Your Negative Emotions" not in kws
    assert "May Chen" in kws


def test_youtube_translated_auto_captions_are_skipped():
    info = {
        "automatic_captions": {
            "en": [{"ext": "vtt", "url": "https://yt/api?lang=en"}],
            "zh-Hans": [{"ext": "vtt", "url": "https://yt/api?lang=en&tlang=zh-Hans"}],
        }
    }
    assert [t.lang for t in _tracks(info)] == ["en"]


def test_unexpected_errors_do_not_abort_other_urls(monkeypatch):
    import subgrab.sources as sources
    from subgrab.models import SubgrabError
    from subgrab.pipeline import Options, run

    def boom(url, **kw):
        raise ValueError("unknown browser")

    monkeypatch.setattr(sources, "resolve", boom)
    out = run(["a", "b"], Options())
    assert len(out) == 2 and all(isinstance(e, SubgrabError) for e in out)


def test_json_output_lists_files(tmp_path):
    import json

    from subgrab.models import Cue, Media, Result
    from subgrab.pipeline import Options, write_outputs

    r = Result(media=Media("bilibili", "BV1", "t", "u"), source="asr:x", cues=[Cue(0, 1, "hi")])
    files = write_outputs(r.cues, r, Options(out_dir=str(tmp_path), formats=["srt", "json"]))
    with open(files["json"], encoding="utf-8") as f:
        data = json.load(f)
    assert set(data["files"]) == {"srt", "json"}
