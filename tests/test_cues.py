from subgrab.cues import assign_times, build_cues, is_cjk_text, tokenize
from subgrab.models import Word


def words_from(text: str, step: float = 0.3) -> list[Word]:
    out, t = [], 0.0
    for tok, sp in tokenize(text):
        out.append(Word(tok, t, t + step * 0.9, sp))
        t += step
    return out


def test_tokenize_mixed_keeps_spacing_and_punctuation():
    toks = tokenize("从 VLA 到世界模型，再到 WAM。")
    assert toks[0] == ("从", False)
    assert ("VLA", True) in toks
    assert ("型，", False) in toks
    assert toks[-1] == ("。", False) or toks[-1][0].endswith("。")


def test_is_cjk_text():
    assert is_cjk_text("机器人正在探索")
    assert not is_cjk_text("robots are exploring")
    assert is_cjk_text("从 VLA 到世界模型")


def test_sentences_become_cues():
    cues = build_cues(words_from("So I feel like diversity matters. Yeah, that's cool. I agree."))
    assert [c.text for c in cues] == [
        "So I feel like diversity matters.",
        "Yeah, that's cool. I agree.",
    ]


def test_long_chinese_breaks_at_comma_not_mid_word():
    text = (
        "最离谱的是，画画的过程中，它能通过摄像头看到自己画出来的结果然后不断调整修正一共画了四幅。"
    )
    cues = build_cues(words_from(text), max_chars_cjk=30)
    # orphan merging may exceed the limit by up to 30%
    assert all(len(c.text) <= 39 for c in cues)
    assert cues[0].text.endswith("，")


def test_chunk_boundary_pause_does_not_split_a_word():
    ws = words_from("一个通用模型。")
    for w in ws[3:]:  # fake 1.5 s gap between 通 and 用, as at a 30 s chunk edge
        w.start += 1.5
        w.end += 1.5
    cues = build_cues(ws)
    assert [c.text for c in cues] == ["一个通用模型。"]


def test_long_pause_after_punctuation_splits():
    ws = words_from("好的。然后我们开始")
    for w in ws[3:]:
        w.start += 3
        w.end += 3
    assert len(build_cues(ws)) == 2


def test_orphans_are_merged():
    ws = words_from("Those videos have more gap between data and robots. Now")
    cues = build_cues(ws, max_chars_latin=50)
    assert not any(c.text in ("robots.", "Now") for c in cues)


def test_cues_are_monotonic():
    cues = build_cues(words_from("第一句话。第二句话，比较长一点点。第三句。" * 5))
    for a, b in zip(cues, cues[1:], strict=False):
        assert a.start <= a.end <= b.start + 1e-6


def test_assign_times_maps_aligner_words_back_with_punctuation():
    text = "Hello, world. 你好。"
    aligned = [("Hello", 0.0, 0.4), ("world", 0.5, 0.9), ("你", 1.0, 1.2), ("好", 1.2, 1.4)]
    ws = assign_times(text, aligned, seg_start=10.0, seg_end=12.0)
    assert [w.text for w in ws] == ["Hello,", "world.", "你", "好。"]
    assert ws[0].start == 10.0 and abs(ws[-1].end - 11.4) < 1e-9


def test_assign_times_tolerates_missing_items():
    ws = assign_times("a b c", [("a", 0.0, 0.1), ("c", 0.5, 0.6)], 0.0, 1.0)
    assert [w.text for w in ws] == ["a", "b", "c"]
    assert ws[1].start == ws[0].end  # unmatched token inherits previous end


def test_short_words_with_period_end_sentences_but_abbreviations_do_not():
    cues = build_cues(words_from("Yes. Then he went home in 2020. We met Dr. Smith. It was fine."))
    assert [c.text for c in cues] == [
        "Yes.",
        "Then he went home in 2020.",
        "We met Dr. Smith.",
        "It was fine.",
    ]


def test_korean_merge_keeps_space():
    from subgrab.cues import merge_orphans
    from subgrab.models import Cue

    out = merge_orphans([Cue(0, 1, "정말 감사합니다"), Cue(1.1, 1.5, "여러분")])
    assert out[0].text == "정말 감사합니다 여러분"


def test_spread_times_is_proportional_and_monotonic():
    from subgrab.cues import spread_times

    ws = spread_times("ab cdef", 60.0, 90.0)
    assert ws[0].start == 60.0 and abs(ws[-1].end - 90.0) < 1e-9
    assert abs((ws[0].end - ws[0].start) - 10.0) < 1e-9  # 2 of 6 chars -> 10 s of 30
