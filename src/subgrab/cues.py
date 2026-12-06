"""Turn word-level timestamps into readable subtitle cues.

Rules, in priority order:
1. a pause longer than ``max_gap`` starts a new cue;
2. sentence-ending punctuation ends a cue;
3. a comma-like mark ends a cue once it is at least half full;
4. a cue never exceeds ``max_chars_cjk`` / ``max_chars_latin``;
5. tiny leftovers ("robot.") are merged into the previous cue.
"""

from __future__ import annotations

import re

from subgrab.models import Cue, Word

CJK = re.compile(r"[぀-ヿ㐀-䶿一-鿿가-힯]")
END = set("。！？!?；;…")
SOFT = set("，,、：:")
ABBREVIATIONS = {
    "mr.",
    "mrs.",
    "ms.",
    "dr.",
    "prof.",
    "sr.",
    "jr.",
    "st.",
    "vs.",
    "etc.",
    "no.",
    "inc.",
    "ltd.",
    "co.",
    "fig.",
    "approx.",
}
HANGUL = re.compile(r"[\uac00-\ud7af]")
_TOKEN = re.compile(
    r"(\s*)([぀-ヿ㐀-䶿一-鿿가-힯][^\s\w぀-ヿ㐀-䶿一-鿿가-힯]*"
    r"|[^\s぀-ヿ㐀-䶿一-鿿가-힯]+)"
)


def tokenize(text: str) -> list[tuple[str, bool]]:
    """Split text into (token, space_before). CJK characters are single tokens (with
    trailing punctuation attached); Latin words stay whole."""
    return [(m.group(2), bool(m.group(1))) for m in _TOKEN.finditer(text)]


def is_cjk_text(text: str) -> bool:
    letters = [ch for ch in text if ch.isalpha()]
    return bool(letters) and sum(1 for ch in letters if CJK.match(ch)) / len(letters) > 0.3


def join(words: list[Word]) -> str:
    out = ""
    for i, w in enumerate(words):
        out += (" " if (i and w.space_before) else "") + w.text
    return out.strip()


def _ends_sentence(tok: str, cjk: bool) -> bool:
    last = tok[-1]
    if last in END:
        return True
    if last == "." and not cjk:
        # don't split after abbreviations like "Dr." or "e.g."; "Yes." and "2020." do end sentences
        return tok.lower() not in ABBREVIATIONS and not re.fullmatch(
            r"(?:[a-z]\.)+[a-z]?\.?", tok.lower()
        )
    return False


def build_cues(
    words: list[Word],
    max_chars_cjk: int = 30,
    max_chars_latin: int = 84,
    max_gap: float = 1.0,
) -> list[Cue]:
    cues: list[Cue] = []
    cur: list[Word] = []

    def flush() -> None:
        if cur:
            text = join(cur)
            if text:
                cues.append(Cue(cur[0].start, max(cur[-1].end, cur[0].start + 0.2), text))
            cur.clear()

    for w in words:
        if cur:
            gap = w.start - cur[-1].end
            # recogniser chunk boundaries can leave a fake pause mid-word, so a pause alone
            # only splits when it is long or follows punctuation
            if gap > max_gap * 2.5 or (gap > max_gap and cur[-1].text[-1] in END | SOFT | {"."}):
                flush()
        cur.append(w)
        text = join(cur)
        cjk = is_cjk_text(text)
        limit = max_chars_cjk if cjk else max_chars_latin
        if _ends_sentence(w.text, cjk) or (w.text[-1] in SOFT and len(text) >= limit // 2):
            flush()
        elif len(text) > limit:
            # too long: break at the last comma-like mark (or, for Latin text, the last word
            # boundary) instead of mid-phrase; carry the remainder into the next cue
            def last(pred, limit=limit) -> int | None:
                for i in range(len(cur) - 1, 0, -1):
                    if pred(i) and len(join(cur[:i])) >= limit * 0.25:
                        return i
                return None

            cut = (
                last(lambda i: cur[i - 1].text[-1] in SOFT | END)
                or last(lambda i: cur[i].space_before)  # word / script boundary
                or max(1, len(cur) - 1)
            )
            rest = cur[cut:]
            del cur[cut:]
            flush()
            cur.extend(rest)
    flush()
    return merge_orphans(cues, max_chars_cjk, max_chars_latin)


def merge_orphans(cues: list[Cue], max_chars_cjk: int = 30, max_chars_latin: int = 84) -> list[Cue]:
    out: list[Cue] = []
    for c in cues:
        cjk = is_cjk_text(c.text)
        tiny = len(c.text) <= 3 if cjk else len(c.text.split()) <= 2
        if out and tiny and c.start - out[-1].end < 0.6:
            prev = out[-1]
            no_space = (
                cjk
                and is_cjk_text(prev.text)
                and not (HANGUL.search(prev.text) or HANGUL.search(c.text))
            )
            sep = "" if no_space else " "
            merged = prev.text + sep + c.text
            limit = (max_chars_cjk if cjk else max_chars_latin) * 1.3
            if len(merged) <= limit:
                out[-1] = Cue(prev.start, c.end, merged)
                continue
        out.append(c)
    return out


def spread_times(text: str, start: float, end: float) -> list[Word]:
    """Coarse fallback when no word timings exist: share the span by character length."""
    toks = tokenize(text)
    total = sum(len(t) for t, _ in toks) or 1
    words, t = [], start
    for tok, sp in toks:
        d = (end - start) * len(tok) / total
        words.append(Word(tok, t, t + d, sp))
        t += d
    return words


def assign_times(
    text: str, aligned: list[tuple[str, float, float]], seg_start: float, seg_end: float
) -> list[Word]:
    """Map aligner output (bare words without punctuation, in order) back onto the original
    text tokens, keeping punctuation and spacing. Unmatched tokens inherit the previous end."""

    def norm(t: str) -> str:
        return re.sub(r"[^\w]", "", t).lower()

    toks = tokenize(text)
    items = [(norm(t), a, b) for t, a, b in aligned]
    words: list[Word] = []
    j = 0
    last_end = seg_start
    for tok, sp in toks:
        n = norm(tok)
        hit = None
        if n:
            for k in range(j, min(j + 4, len(items))):
                it = items[k][0]
                if it and (it == n or n.startswith(it) or it.startswith(n)):
                    hit = k
                    break
        if hit is not None:
            a, b = items[hit][1] + seg_start, items[hit][2] + seg_start
            j = hit + 1
            a = max(a, last_end - 0.05)
            b = max(b, a)
            last_end = b
            words.append(Word(tok, a, min(b, seg_end), sp))
        else:
            words.append(Word(tok, last_end, last_end, sp))
    return words
