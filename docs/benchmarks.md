# Benchmarks

Measured 2026-12-06 with subgrab 0.1.0 on an **Apple M5 MacBook, 16 GB**, network outside mainland
China. Times are wall-clock for the whole command (resolve + download + recognition + alignment +
writing files), with models already downloaded. Re-run them yourself with
[`scripts/eval_accuracy.py`](../scripts/eval_accuracy.py).

## Accuracy against human subtitles

The reference is a human-made subtitle track for the same video; subgrab is run with
`--force-asr` so it transcribes instead of copying that track.

**Held-out videos (the headline numbers).** These were scored once, with settings frozen, and
were never used to tune anything:

| Video | Language | Backend | Error rate |
|---|---|---|---|
| TEDxTaipei "Acknowledge and Embrace Your Negative Emotions", 15.4 min ([YouTube `uiJ4zibW8_M`](https://www.youtube.com/watch?v=uiJ4zibW8_M)) | Mandarin with frequent English phrases | qwen-mlx | **CER 8.8%** raw / **7.2%** normalised |
| TED-Ed "Why don't oil and water mix", 5.0 min ([Bilibili `BV1Gf4y1y7wc` p5](https://www.bilibili.com/video/BV1Gf4y1y7wc?p=5)) | English | qwen-mlx | **WER 0.5%** (4 errors in 786 words) |

The held-out Mandarin talk is harder than the tuning one: the speaker switches into English
often ("How did you feel?", "OTC, over the counter drugs") and says numbers that the reference
writes as digits ("Nine One One" vs "911"). One fix was made after this run because it broke a
stated design rule, not to improve the score: a four-word Title Case headline from the video
title had slipped into the hotwords; phrases longer than three words are now excluded. The
held-out videos were not re-scored after that change.

**Tuning videos.** Settings (title keywords, Whisper options) were chosen on these, so treat them
as optimistic:

| Video | Language | Backend | Error rate |
|---|---|---|---|
| TEDxTaipei "如何不讓人生留下遺憾", 14.5 min ([YouTube `snZ811wvjjw`](https://www.youtube.com/watch?v=snZ811wvjjw)) | Mandarin | qwen-mlx | CER 3.7% raw / 1.5% normalised |
| TED-Ed "The operating system of life", 4.0 min ([Bilibili `BV1Gf4y1y7wc` p3](https://www.bilibili.com/video/BV1Gf4y1y7wc?p=3)) | English | qwen-mlx | WER 1.2% |
| same | English | whisper (large-v3-turbo, CPU int8) | WER 2.6% |

Both TEDx references are the volunteer verbatim transcripts (聽打); the first reference line
(transcriber credits) is skipped when scoring.

*Raw* CER only converts Traditional→Simplified and drops punctuation. *Normalised* (`--normalize`) additionally
treats spelling variants the audio cannot distinguish as equal (妳/你, 她/他, 的/地/得, 喔/哦),
drops sound annotations such as （笑声） and filler particles (呃, 啊, 嗯). Remaining real errors
included 满怀期待 → "买完脐带" and 急诊 → "急整".

Numbers are written the way they are spoken in Chinese output ("百分之九十五", not "95%"); the
raw CER counts that as an error.

## Speed

| Video | Length | Path | Total time | Speed |
|---|---|---|---|---|
| Bilibili panel (Chinese intro + English discussion) | 42.3 min | download + qwen-mlx | **357 s** (download 4 s) | 7.1× real time |
| TEDxTaipei | 14.5 min | download + qwen-mlx | 98 s | 8.9× |
| TED-Ed | 4.0 min | download + qwen-mlx | 41 s | 5.9× |
| TED-Ed | 4.0 min | download + whisper turbo on CPU (final settings) | ~225 s | 1.1× |
| Xiaohongshu video note | 1.2 min | download + qwen-mlx | 22 s (first run, incl. model load) | 3.3× |
| Bilibili video with official subtitles | 4.0 min | official subtitles | **4.6 s** | no recognition needed |

Rule of thumb on an M-series Mac: **an hour of video takes about 7–9 minutes**; a video with
official subtitles takes seconds. Short videos are dominated by model loading (~10 s).

First run downloads the models once: Qwen3-ASR-1.7B (4.1 GB) + Qwen3-ForcedAligner (1.3 GB) on
Apple Silicon, or Whisper large-v3-turbo (1.6 GB) elsewhere. Peak memory stayed within a 16 GB
machine.

## Design decisions these numbers drove

- **Title keywords, not whole titles.** Passing the full title as context made Qwen3-ASR
  translate several Chinese passages into English when the title had an English subtitle line
  (TEDx CER 3.7% → 12.4%). Passing only name-like terms keeps the benefit (Xiaohongshu clip:
  "GPT-6 Astra" correct 4/4, up from 0/4) without the regression.
- **Whisper settings.** On the TED-Ed clip: VAD + previous-text conditioning 2.6% WER;
  conditioning off 9.7% (a whole passage was skipped); VAD off 15.2%.
- **Forced language is a trap for mixed audio.** Forcing `zh` on the Bilibili panel turned 138
  of 1001 segments into garbled pseudo-translations. Auto-detection per 30 s chunk (Qwen backend)
  avoids it.

## Not measured

- Linux/Windows speed with CUDA (expected much faster than the CPU numbers above).
- Accuracy on dialects, music-heavy videos, and multi-speaker crosstalk.
- Burned-in subtitle OCR (not implemented; see the README's roadmap).
