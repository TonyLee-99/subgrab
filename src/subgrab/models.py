"""Plain data types shared across the package."""

from __future__ import annotations

from dataclasses import asdict, dataclass, field


class SubgrabError(Exception):
    """An error with a message meant for the end user."""


@dataclass
class Cue:
    start: float
    end: float
    text: str


@dataclass
class Word:
    """A recognised token with timing. ``space_before`` keeps the original spacing."""

    text: str
    start: float
    end: float
    space_before: bool = False


@dataclass
class SubtitleTrack:
    lang: str
    ext: str
    url: str | None = None
    data: str | None = None
    auto: bool = False  # platform-generated (AI / auto captions) rather than uploaded by a human


@dataclass
class Media:
    platform: str
    id: str
    title: str
    url: str
    duration: float | None = None
    subtitles: list[SubtitleTrack] = field(default_factory=list)


@dataclass
class Result:
    media: Media
    source: str  # "official:<lang>", "platform-auto:<lang>" or "asr:<backend>"
    cues: list[Cue]
    files: dict[str, str] = field(default_factory=dict)
    timings: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict:
        d = asdict(self)
        d["media"].pop("subtitles", None)
        d["cue_count"] = len(self.cues)
        d.pop("cues")
        return d
