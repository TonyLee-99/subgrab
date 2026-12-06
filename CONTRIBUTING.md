# Contributing to subgrab

Thanks for helping! Bug reports, platform fixes and new sources are all welcome.

## Development setup

```bash
git clone https://github.com/TonyLee-99/subgrab && cd subgrab
uv sync                      # installs subgrab + dev tools into .venv
uv run subgrab --help
```

You also need `ffmpeg` on your PATH.

## Before you open a pull request

```bash
uv run ruff format .
uv run ruff check .
uv run pytest                # offline unit tests, run in CI on Linux / macOS / Windows
uv run pytest -m network     # optional: hits real Bilibili / Xiaohongshu pages
```

- Keep pull requests focused: one fix or feature per PR.
- Add or update a test for any behaviour change. Parsing code (page state, subtitle formats,
  cue splitting) must be covered by offline tests with a small fixture; never commit real
  user data, cookies, or downloaded media.
- Update `CHANGELOG.md` under **Unreleased**.
- If you change accuracy-relevant code (recognition backends, alignment, cue building), say in
  the PR how you checked it, e.g. which video, before/after output, timing. See
  [`docs/benchmarks.md`](docs/benchmarks.md) for how the published numbers were measured.

## Adding a new site

Most sites already work through yt-dlp. Write a dedicated source in `src/subgrab/sources/`
only when yt-dlp can't handle the site (as with Xiaohongshu). A source returns objects with a
`media` attribute (`subgrab.models.Media`), `download_audio(workdir) -> path` and
`fetch_subtitle(track) -> str`, then gets registered in `sources/__init__.py`.

## Platform breakage

Sites change their pages often. If a platform stops working, please open an issue with the
command you ran, the full output (`subgrab ... 2>&1`), your subgrab and yt-dlp versions, and
your rough location (mainland China / elsewhere), since several sites behave differently by region.

## Code of conduct

This project follows the [Contributor Covenant](CODE_OF_CONDUCT.md).
