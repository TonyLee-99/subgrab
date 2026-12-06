<div align="center">

# subgrab

**丢一个视频链接，拿到字幕。** 有官方字幕直接下载；没有就在本地用语音识别生成，免费、不上传。

支持 B站 · 小红书 · YouTube，以及 yt-dlp 支持的 1000+ 网站

[![CI](https://github.com/TonyLee-99/subgrab/actions/workflows/ci.yml/badge.svg)](https://github.com/TonyLee-99/subgrab/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
![Python 3.11+](https://img.shields.io/badge/python-3.11%2B-blue)

[English](README.en.md) · [工作原理](docs/how-it-works.md) · [评测数据](docs/benchmarks.md)

</div>

```console
$ subgrab https://www.bilibili.com/video/BV1AA1rzHEZH
▶ [bilibili] “世界模型may work、WAM不work”？硅谷聊机器人的下一步｜硅谷101年度线下大会, 42.3 min
  no subtitles on the platform; transcribing locally
  downloaded in 4.3s
  transcribed in 349.9s (qwen-mlx)
  ✓ “世界模型may work、WAM不work”？… [BV1AA1rzHEZH].srt
  ✓ “世界模型may work、WAM不work”？… [BV1AA1rzHEZH].txt
```

## 为什么用它

- **一条命令搞定**：自动判断有没有官方字幕，有就直接下载（几秒），没有就本地识别。
- **准**：Apple 芯片的 Mac 上默认用 [Qwen3-ASR-1.7B](https://huggingface.co/Qwen/Qwen3-ASR-1.7B)。在没参与调参的视频上实测：中文错字率 8.8%（讲者大量中英夹杂；去掉写法差异后 7.2%），英文错词率 0.5%。参考答案是人工字幕，见[评测](docs/benchmarks.md)。
- **中英混合不出错**：每 30 秒自动判断一次语言，中文开场接英文对话的视频也能原样转写，不会把英文硬翻成中文。
- **时间轴精确**：用强制对齐模型拿到每个词的时间，优先在句号和逗号处断句；不会因为模型的 30 秒分块而把词切开。
- **小红书能用**：自带解析器，海外 IP 被跳转到 rednote.com 的情况也能处理，**不用登录**。
- **B站下载不被拦**：B站 CDN 会拦截非浏览器的整文件下载（HTTP 567），subgrab 改用分段下载。
- **隐私**：音频全部在本机识别，不调用任何付费 API。

## 安装

需要 [uv](https://docs.astral.sh/uv/) 和 ffmpeg。

```bash
brew install uv ffmpeg            # macOS；Linux 用 apt install ffmpeg，Windows 用 winget install ffmpeg
uv tool install git+https://github.com/TonyLee-99/subgrab
```

识别后端会按平台自动选择并安装：Apple 芯片 Mac 用 Qwen3-ASR（MLX），其他平台（Linux、Windows、Intel Mac）用 faster-whisper，有 NVIDIA 显卡会自动用 CUDA。第一次识别会下载模型：Mac 约 5.4 GB，其他平台约 1.6 GB。

## 用法

```bash
subgrab <链接>                                   # 生成 .srt 和带时间戳的 .txt
subgrab BV1AA1rzHEZH                             # 直接写 BV 号或 av 号也行
subgrab "https://www.xiaohongshu.com/explore/…?xsec_token=…"   # 小红书：用分享链接或带 xsec_token 的完整链接
subgrab <链接> --cookies-from-browser chrome     # B站官方字幕只对登录用户可见，加这个读取浏览器的登录状态
subgrab <B站多P链接> --all-parts                 # 整个多 P 视频或合集
subgrab <链接> -o subs/ -f srt,txt,vtt,json      # 输出目录和格式
subgrab <链接> --force-asr                       # 即使有官方字幕也本地识别
subgrab <链接> --hotwords "Skild AI, PrismaX"     # 告诉模型人名和术语，提高专有名词准确率
```

<details>
<summary>全部选项</summary>

| 选项 | 说明 |
|---|---|
| `-o, --out-dir` | 输出目录（默认当前目录） |
| `-f, --formats` | `srt,txt,vtt,json` 任选，逗号分隔（默认 `srt,txt`） |
| `--backend` | `auto`（默认）/ `qwen-mlx` / `whisper` |
| `--model` | 换用其他模型 ID |
| `--lang` | 强制指定语言，如 `zh`、`en`（默认每段自动判断；**中英混合的视频不要设**） |
| `--hotwords` | 人名、术语，逗号分隔 |
| `--no-title-hint` | 不把标题里的专有名词提示给模型 |
| `--force-asr` | 忽略平台字幕，强制本地识别 |
| `--sub-langs` | 官方字幕语言优先级（默认 `zh-Hans,zh-CN,zh*,en*,*`） |
| `--accept-auto-subs` | 接受平台自动字幕（B站 AI 字幕、YouTube 自动字幕），速度快但通常不如本地模型准 |
| `--cookies-from-browser` | 读取浏览器登录状态（chrome/firefox/edge/safari…）。subgrab 不保存、不打印 cookie；读取时 yt-dlp 会把 cookie 数据库临时复制一份，用完删除，详见 [SECURITY.md](SECURITY.md) |
| `--all-parts` | 处理多 P 视频或播放列表的全部分集 |
| `--keep-audio` | 同时保存下载的音视频文件 |
| `--json` | 在标准输出打印 JSON 摘要，方便脚本和 AI agent 调用 |

</details>

## 要多久、准不准、花不花钱

M 系列 Mac（M5、16GB）上实测，详见 [docs/benchmarks.md](docs/benchmarks.md)：

| 情况 | 耗时 | 准确度 |
|---|---|---|
| 有官方字幕 | 几秒 | 就是官方字幕本身 |
| 本地识别，1 小时视频 | 约 7–9 分钟 | 中文错字率约 4–9%（看口音和中英夹杂程度），英文错词率 0.5–1.2% |
| 本地识别，1 分钟短视频 | 约 20 秒（大部分是加载模型） | 同上 |

**完全免费**：没有 API 调用，只用你自己的电脑算力。

## 支持情况

| 平台 | 状态 | 说明 |
|---|---|---|
| B站普通视频、多 P、BV/av 号、手机链接 | ✅ | 官方字幕需要 `--cookies-from-browser` |
| B站番剧、课程 | ⚠️ | 受地区和会员限制，能否下载取决于你的账号和网络 |
| 小红书视频笔记 | ✅ | 需要分享链接或带 `xsec_token` 的完整链接；图文笔记没有音频 |
| YouTube | ✅ | 优先用人工字幕 |
| 其他网站 | 交给 yt-dlp | [支持列表](https://github.com/yt-dlp/yt-dlp/blob/master/supportedsites.md) |

## 已知限制

- 中文里的数字会按读法输出（"百分之九十五"，不是 "95%"）。
- 识别的是声音，不是画面：画面上的硬字幕（翻译字幕、花字）不会被读取。英文视频想要中文，可以把英文字幕交给翻译工具。
- faster-whisper 后端每个文件只判断一次语言，中英混合的视频在 Linux/Windows 上效果不如 Mac 上的 Qwen 后端。

## 路线图

- [ ] 画面硬字幕 OCR（例如只有画面里有中文翻译的英文视频）
- [ ] 中文数字规范化（百分之九十五 → 95%）
- [ ] Linux 上用 Qwen3-ASR（vLLM/transformers 后端）
- [ ] 说话人区分

## 参与贡献

欢迎提 issue 和 PR，见 [CONTRIBUTING.md](CONTRIBUTING.md)。平台改版导致失效时，请附上完整命令输出。

## 免责声明

本工具仅供个人学习与研究使用。请遵守各平台的用户协议和当地法律，尊重创作者的版权；不要用它批量抓取、再分发他人的内容。

## 致谢

[yt-dlp](https://github.com/yt-dlp/yt-dlp) · [Qwen3-ASR](https://github.com/QwenLM/Qwen3-ASR) · [mlx-audio](https://github.com/Blaizzy/mlx-audio) · [faster-whisper](https://github.com/SYSTRAN/faster-whisper) · [curl_cffi](https://github.com/lexiforest/curl_cffi)

## 许可证

[MIT](LICENSE)
