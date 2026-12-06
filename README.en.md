<div align="center">

# subgrab

**Paste a video link, get subtitles.** Official subtitles when the platform has them; local
speech recognition when it doesn't. Free, nothing uploaded.

Bilibili · Xiaohongshu (RedNote) · YouTube · and the 1000+ sites yt-dlp supports

[![CI](https://github.com/TonyLee-99/subgrab/actions/workflows/ci.yml/badge.svg)](https://github.com/TonyLee-99/subgrab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[中文](README.md) · [How it works](docs/how-it-works.md) · [Benchmarks](docs/benchmarks.md)

</div>

## Highlights

- **One command.** Checks for official subtitles first (seconds), transcribes locally otherwise.
- **Accurate.** On Apple Silicon it runs [Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B):
  8.8% CER on a Mandarin talk full of English phrases (7.2% normalised) and 0.5% WER on English, on held-out videos scored against human subtitles
  ([benchmarks](docs/benchmarks.md)).
- **Mixed Chinese/English audio just works.** Language is detected per 30 s chunk, so English
  speech stays English and Chinese stays Chinese.
- **Accurate timing.** Word timestamps from a forced aligner; cues split at sentences and commas,
  and the recogniser's 30 s chunk edges never cut a word in half.
- **Xiaohongshu without login**, including the rednote.com redirect outside mainland China.
- **Bilibili downloads that don't get blocked** (ranged requests instead of the whole-file GETs
  its CDN rejects with HTTP 567).
- **Private.** Recognition runs on your machine; no paid APIs.

## Install

Requires [uv](https://docs.astral.sh/uv/) and ffmpeg.

```bash
brew install uv ffmpeg     # or: apt install ffmpeg / winget install ffmpeg
uv tool install git+https://github.com/TonyLee-99/subgrab
```

The recognition backend is chosen per platform: Qwen3-ASR on MLX for Apple Silicon,
faster-whisper (CUDA if available) everywhere else. Models download on first use
(~5.4 GB on Mac, ~1.6 GB elsewhere).

## Usage

```bash
subgrab <url>                                   # writes .srt and timestamped .txt
subgrab BV1AA1rzHEZH                            # bare Bilibili ids work
subgrab "https://www.xiaohongshu.com/explore/…?xsec_token=…"
subgrab <url> --cookies-from-browser chrome     # Bilibili shows subtitles to logged-in users only
subgrab <multi-part url> --all-parts
subgrab <url> -o subs/ -f srt,txt,vtt,json
subgrab <url> --force-asr --hotwords "Skild AI, PrismaX"
subgrab <url> --json                            # machine-readable summary for scripts/agents
```

Run `subgrab --help` for every option.

## Speed, accuracy, cost

Measured on an M5 MacBook with 16 GB ([details](docs/benchmarks.md)):

| Case | Time | Accuracy |
|---|---|---|
| Official subtitles exist | seconds | the official subtitles |
| Local recognition, 1-hour video | ~7–9 min | ~4–9% CER (zh, depends on accent and code-switching), 0.5–1.2% WER (en) |
| Local recognition, 1-minute clip | ~20 s (mostly model loading) | same |

No cost beyond your own compute.

## Known limitations

- Chinese numbers come out as spoken ("百分之九十五" rather than "95%").
- Burned-in on-screen subtitles are not read (audio only).
- The faster-whisper backend detects language once per file, so mixed-language audio is better on
  the Qwen backend.

## Roadmap

- [ ] OCR for burned-in subtitles (e.g. English videos whose Chinese translation is only on screen)
- [ ] Chinese number normalisation (百分之九十五 → 95%)
- [ ] Qwen3-ASR on Linux (vLLM / transformers backend)
- [ ] Speaker labels

## Contributing

Issues and PRs welcome. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Disclaimer

For personal study and research. Respect each platform's terms of service, local law and
creators' copyright; don't use subgrab to mass-scrape or redistribute other people's content.

## License

[MIT](LICENSE)
