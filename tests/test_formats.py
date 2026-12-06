import json

from subgrab.formats import format_ts, parse_any, parse_srt_or_vtt, to_srt, to_txt, to_vtt
from subgrab.models import Cue

SRT = """1
00:00:01,000 --> 00:00:02,500
你好

2
00:00:03,000 --> 00:00:04,000
<i>world</i>
"""

VTT = """WEBVTT

00:01.000 --> 00:02.500 align:start
hello

00:02.500 --> 00:03.000
hello
"""


def test_format_ts():
    assert format_ts(3661.5) == "01:01:01,500"
    assert format_ts(0.0016) == "00:00:00,002"
    assert format_ts(-1) == "00:00:00,000"


def test_parse_srt_strips_tags():
    cues = parse_srt_or_vtt(SRT)
    assert [(c.start, c.end, c.text) for c in cues] == [(1.0, 2.5, "你好"), (3.0, 4.0, "world")]


def test_parse_vtt_short_timestamps_and_rolling_duplicates():
    cues = parse_srt_or_vtt(VTT)
    assert len(cues) == 1 and cues[0].end == 3.0


def test_parse_bilibili_json():
    data = json.dumps(
        {
            "body": [
                {"from": 0.5, "to": 1.5, "content": "大家好"},
                {"from": 2, "to": 3, "content": " "},
            ]
        }
    )
    cues = parse_any(data, "json")
    assert [(c.start, c.text) for c in cues] == [(0.5, "大家好")]


def test_roundtrip_srt():
    cues = [Cue(0, 1.25, "a"), Cue(2, 3, "b")]
    assert parse_srt_or_vtt(to_srt(cues)) == cues


def test_vtt_and_txt():
    cues = [Cue(65, 66, "x"), Cue(3725, 3726, "y")]
    assert to_vtt(cues).startswith("WEBVTT")
    assert to_txt(cues) == "[01:05] x\n[1:02:05] y\n"
    assert to_txt(cues, timestamps=False) == "x\ny\n"


def test_html_entities_are_unescaped():
    cues = parse_srt_or_vtt("WEBVTT\n\n00:00.000 --> 00:01.000\nTom &amp; Jerry &gt;&gt; hi\n")
    assert cues[0].text == "Tom & Jerry >> hi"
