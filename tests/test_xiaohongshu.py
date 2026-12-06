import pytest

from subgrab.models import SubgrabError
from subgrab.sources import is_xiaohongshu
from subgrab.sources.xiaohongshu import extract_note, parse_state, pick_stream

PAGE = """<html><script>window.__INITIAL_STATE__={"note":{"noteDetailMap":{"6aa2bb13000000002603b580":{"note":
{"noteId":"6aa2bb13000000002603b580","type":"video","title":"","desc":"AI 终于把手伸到现实世界","video":{"media":{"stream":
{"h264":[{"height":1280,"size":900,"videoCodec":"h264","duration":71100,"masterUrl":"http://a/1.mp4","backupUrls":["http://b/1.mp4"]},
{"height":720,"size":500,"videoCodec":"h264","duration":71100,"masterUrl":"http://a/2.mp4","backupUrls":[]}],
"h265":[{"height":720,"size":300,"videoCodec":"h265","masterUrl":"http://a/3.mp4"}],"av1":undefined}}}}}}},
"translate":{"originalCommentIds":new Set([]),"x":undefined}}</script></html>"""


def test_host_detection():
    assert is_xiaohongshu("https://www.xiaohongshu.com/explore/abc")
    assert is_xiaohongshu("http://xhslink.com/m/4X6YCDIbbyY")
    assert is_xiaohongshu("https://www.rednote.com/discovery/item/abc")
    assert not is_xiaohongshu("https://www.bilibili.com/video/BV1AA1rzHEZH")
    assert not is_xiaohongshu("https://notxiaohongshu.com.evil.example/")


def test_parse_state_handles_javascript_literals():
    st = parse_state(PAGE)
    assert st["translate"]["originalCommentIds"] == []
    assert st["translate"]["x"] is None


def test_extract_note_and_pick_smallest_h264():
    note = extract_note(parse_state(PAGE), "6aa2bb13000000002603b580")
    assert note["type"] == "video"
    assert pick_stream(note) == ["http://a/2.mp4"]


def test_image_note_is_rejected():
    with pytest.raises(SubgrabError, match="image post"):
        pick_stream({"type": "normal"})


def test_missing_state_gives_helpful_error():
    with pytest.raises(SubgrabError, match="xsec_token"):
        parse_state("<html>nothing</html>")


def test_empty_note_map():
    with pytest.raises(SubgrabError, match="not available"):
        extract_note({"note": {"noteDetailMap": {"x": {"note": {}}}}})
