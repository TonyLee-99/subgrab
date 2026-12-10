# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed
- YouTube with `--cookies-from-browser` failed with "Requested format is not available":
  a logged-in session is served by player clients that hide most audio formats. Resolving no
  longer requires formats, and audio downloads retry without cookies.

## [0.1.0] - 2026-12-06

### Added
- `subgrab <url>`: official subtitles when the platform has them, local speech recognition when
  it doesn't. Writes SRT, TXT (timestamped), VTT and JSON.
- Bilibili: regular videos, multi-part videos (`?p=N`, `--all-parts`), bare `BV`/`av` ids,
  mobile links; official subtitles with `--cookies-from-browser`; platform AI subtitles opt-in via
  `--accept-auto-subs`. Downloads in ranged chunks to avoid the CDN's HTTP 567 block on
  whole-file requests.
- Xiaohongshu / RedNote: video notes from share links or full links with `xsec_token`, including
  the rednote.com redirect served outside mainland China; works without logging in.
- YouTube and the other sites yt-dlp supports.
- Recognition backends: Qwen3-ASR-1.7B + Qwen3-ForcedAligner on Apple Silicon (`qwen-mlx`),
  faster-whisper everywhere else (`whisper`). Per-chunk language detection for mixed
  Chinese/English audio; the video title is passed as context to fix proper nouns.
- Cue builder that splits on sentences and commas, never mid-word at recogniser chunk
  boundaries, and merges orphan fragments.

[Unreleased]: https://github.com/TonyLee-99/subgrab/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/TonyLee-99/subgrab/releases/tag/v0.1.0
