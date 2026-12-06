# How subgrab works

```
URL ──► source ──► official subtitles? ──yes──► parse ──► SRT / TXT / VTT / JSON
                         │ no
                         ▼
                  download audio ──► 16 kHz mono WAV ──► speech recognition ──► word timestamps ──► cues
```

## Sources

| Site | How |
|---|---|
| Bilibili | yt-dlp, with two fixes: subtitle info is requested explicitly (newer yt-dlp only fetches it when asked), and media is downloaded in 5 MB ranged chunks because Bilibili's CDN answers whole-file requests from non-browser clients with HTTP 567. |
| Xiaohongshu / RedNote | Own extractor (`sources/xiaohongshu.py`). Visitors outside mainland China are redirected to rednote.com, which yt-dlp's extractor doesn't follow; the page state also contains JavaScript literals (`undefined`, `new Set([])`) that must be cleaned before JSON parsing. The smallest H.264 stream is downloaded (audio is identical across qualities). |
| YouTube and others | yt-dlp as-is. |

## Choosing subtitles

1. Human-made platform subtitles, in the order of `--sub-langs` (default: Simplified Chinese, Chinese, English, anything).
2. Platform auto subtitles (Bilibili `ai-*`, YouTube auto captions) only with `--accept-auto-subs`; by default subgrab transcribes locally because the local model is usually more accurate.
3. Otherwise local speech recognition.

## Speech recognition

**Apple Silicon (`qwen-mlx`)**: [Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B) via
[mlx-audio](https://github.com/Blaizzy/mlx-audio). Audio is split into ≤30 s chunks and the model
detects the language of each chunk, so a Chinese intro followed by an English panel comes out
right without configuration. Qwen3-ASR only gives chunk-level times, so each chunk is then run
through [Qwen3-ForcedAligner-0.6B](https://huggingface.co/Qwen/Qwen3-ForcedAligner-0.6B) to get
per-word timestamps.

**Everything else (`whisper`)**: [faster-whisper](https://github.com/SYSTRAN/faster-whisper) with
word timestamps and VAD; `large-v3` on CUDA, `large-v3-turbo` on CPU. Whisper detects the
language once per file, so mixed-language audio comes out better on the Qwen backend.

Name-like terms from the video title (capitalised or numeric Latin tokens such as "GPT-6 Astra",
"TEDxTaipei", "May Chen") are passed as hotwords, together with any `--hotwords`. In testing this
fixed "GPT-6 Astra" (heard as "Astro"/"Extra") in 4 of 4 mentions. Passing the *whole* title was
tried first and rejected: an English sentence in a Chinese video's title made Qwen3-ASR translate
some Chinese passages into English (see [benchmarks](benchmarks.md)). Disable with `--no-title-hint`.

## Cue building (`cues.py`)

Word timestamps become cues by: sentence-ending punctuation → new cue; comma once the cue is half
full; never above 30 CJK characters / 84 Latin characters (breaking at the last comma or word
boundary; a long run of Chinese with no punctuation is cut at the limit); a pause splits only if it follows punctuation or is longer than 2.5 s,
because recogniser chunk edges create fake pauses mid-word; one- or two-word leftovers merge into
the previous cue.
