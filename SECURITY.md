# Security policy

## Supported versions

Only the latest release receives fixes.

## Reporting a vulnerability

Please **do not** open a public issue. Use GitHub's private reporting instead:
**Security → Report a vulnerability** on this repository. You should get a reply within a week.

## What subgrab does with your data

- Everything runs on your machine. Audio is transcribed locally; nothing is uploaded to any
  speech-recognition service.
- `--cookies-from-browser` uses your browser's login to make requests as you. subgrab itself never
  saves cookies, prints them, or sends them anywhere other than the site you are downloading
  from. To read them, yt-dlp briefly copies the browser's cookie database into a temporary
  folder and deletes it afterwards; on Firefox, and on Linux without a keyring, that copy is
  readable while it exists.
- Downloaded media goes to a temporary directory that is deleted after each video, unless you
  pass `--keep-audio`.
- Model weights are downloaded from Hugging Face on first use.
