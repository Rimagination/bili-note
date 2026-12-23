<p align="center">
  <img src="assets/bili-note-logo.png" alt="Bili Note logo" width="560">
</p>

<p align="center">
  <img alt="Bilibili" src="https://img.shields.io/badge/Bilibili-video_%2B_opus-00A1D6?style=for-the-badge">
  <img alt="Markdown" src="https://img.shields.io/badge/Markdown-knowledge_base-222222?style=for-the-badge&logo=markdown">
  <img alt="License MIT" src="https://img.shields.io/badge/License-MIT-FF6699?style=for-the-badge">
</p>

<div align="center">

# Bili Note

[简体中文](./README.md) · **English**

**Turn Bilibili lectures, videos and posts into searchable Markdown notes.** Trace claims back to subtitles or a transcript. Comments are archived separately so you can tell what the speaker said from what viewers added.

[Quick start](#quick-start) · [Outputs](#outputs) · [Sign-in and privacy](#sign-in-and-privacy) · [Skill instructions](SKILL.md)

</div>

> Make revision notes from this lecture. Give timestamps for three key ideas and list corrections from comments separately.

## Quick start

### 1. Install the skill

```text
Please install the skill at https://github.com/Rimagination/bili-note
```

Basic extraction requires Python 3.10+ and network access to Bilibili. Run the [environment check](#environment-check) first. Use only material you have permission to access.

### 2. Extract a video or post

Copy a video link from the Share menu. Send the link and the following request to your agent.

```text
Make revision notes for this lecture. Give timestamps for three key ideas
and flag gaps in the subtitles.
```

Before each video run, choose whether to analyze key frames. This uses extra visual input tokens and can recover information from slides, code, whiteboards, interfaces and silent demonstrations. Decline to use the available text, transcript, comments and metadata alone.

Open a numbered reference in the note and compare the cited passage with the video at that timestamp.

### 3. Choose a destination

Specify a folder or an Obsidian vault if you want to control where the files go.

```text
Save the notes and source materials in D:\Knowledge\Bilibili.
```

## Examples

### Collect corrections

```text
Extract the lecture and useful corrections from the comments.
Separate the speaker's statements, viewer contributions and unresolved questions.
```

### Read an illustrated post

```text
Extract the text and illustrations from https://www.bilibili.com/opus/1194341967364882439
List practical additions from the comments in a separate section.
```

## Supported inputs

Technical tutorials, lectures, opinion videos, multi-part series and long-form posts are suitable for personal study, knowledge base search and follow-up questions from an agent.

## Outputs

A full run produces a study note and a source archive. The note can include a concept map, methods, practical steps, pitfalls, self-test questions and numbered references. The archive retains available subtitles or post text, images, comments, metadata, JSONL indexes, the writing budget and the quality score. Optional visual evidence includes individual frames and a contact sheet.

## Sign-in and privacy

Browser AI subtitles use Chrome with `web-access` or Edge over the Chromium DevTools Protocol. The signed-in Bilibili page requests its own subtitles. Bili Note does not read, export or store cookies, local storage, browser profiles or login tokens. Without a signed-in session, it uses available public subtitles, post text, comments or audio transcription and reports coverage gaps.

## Environment check

Check the environment on first use, after switching computers, when subtitles fail or before transcribing audio. Ask the agent to report which routes are available or run this check from the skill directory.

```powershell
python scripts/check_environment.py
```

| Capability | Requirements |
| --- | --- |
| Basic extraction | Python 3.10+ and access to Bilibili |
| Browser AI subtitles | Signed-in Chrome with `web-access` or a dedicated Edge instance with remote debugging |
| Chinese speech | FFmpeg and a shared Qwen3-ASR environment |
| Other languages | FFmpeg and `mlx-whisper` (recommended on Apple Silicon Mac), `faster-whisper`, or `openai-whisper` |
| Download fallback | yt-dlp |
| Visual review | FFmpeg, accessible video stream and a vision model |

Bili Note and DyNote reuse models and the Qwen3-ASR environment under `%USERPROFILE%\.cache\rimagination-notes`. Missing optional dependencies disable the corresponding path.

Public and browser AI subtitles take priority. When transcription is needed, Chinese or unspecified languages default to Qwen3-ASR. On Apple Silicon Macs, `mlx-whisper` is selected automatically when installed; other platforms keep the `faster-whisper` and `openai-whisper` order. Override with `--asr-backend qwen3-asr`, `--asr-backend mlx-whisper`, or `--asr-backend faster-whisper`. Default model names and `mlx-whisper` short-name aliases live in `scripts/asr_defaults.json` and can be overridden via `~/.cache/rimagination-notes/asr_config.json` or `--asr-config`.

## Sparse subtitles

Sparse transcripts may omit important visual details. The writing budget flags this risk and the preliminary check writes `visual_preflight.json`. With permission, the skill samples up to 12 frames, reviews a 4 × 3 contact sheet and inspects individual frames as needed. If the current model cannot inspect images, the agent reports the limitation.

Look for the contact sheet, frames and `keyframes_manifest.json` under `metadata/` after archiving. Visual observations go in `metadata/visual_review.md`.

### Edge setup

For the optional browser subtitle route, start a separate Edge instance and sign in to Bilibili there. This PowerShell example uses a dedicated profile.

```powershell
$edge = "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe"
$profile = Join-Path $env:LOCALAPPDATA "bili-note-edge-profile"
& $edge --remote-debugging-port=9222 --user-data-dir="$profile" "https://www.bilibili.com/"
```

Install `websocket-client` with `python -m pip install websocket-client`. Select `--browser edge`. The default port is `9222` and `--edge-cdp-url` sets a different endpoint.

## How notes are written

- Read `metadata/note_budget.json` before writing. Length and detail reflect information density, structure, engagement and publication date. Scores are used for review and revision.
- Group courses by learning objective and tutorials by architecture, setup, steps, evaluation and troubleshooting. Separate an argument from its evidence and limits.
- Keep useful corrections, cases, alternatives and disagreements in the note. Number key claims and link them to the evidence index.

## Scripts

- `scripts/run_bili_note.py` runs extraction, comment collection, archiving and evidence indexing.
- `scripts/check_environment.py` checks available routes.
- `scripts/extract_video_keyframes.py` creates representative frames and a contact sheet.
- `scripts/fetch_browser_ai_subtitles.py` and `scripts/edge_cdp.py` support browser subtitles.
- `scripts/archive_bili_materials.py` and `scripts/score_bili_note.py` archive materials and check the note.

## Credits and license

Thanks to [LINUX DO](https://linux.do/) for feedback. [Bilibili](https://www.bilibili.com/) provides the source content. Optional tools include [yt-dlp](https://github.com/yt-dlp/yt-dlp), [FFmpeg](https://ffmpeg.org/), [Qwen3-ASR](https://huggingface.co/Qwen/Qwen3-ASR-0.6B), [OpenAI Whisper](https://github.com/openai/whisper), [faster-whisper](https://github.com/SYSTRAN/faster-whisper), `mlx-whisper` (optional on Apple Silicon Mac) and [FunASR](https://github.com/modelscope/FunASR).

MIT License. See `LICENSE`.

## About the author

<p align="center">
  <a href="https://raw.githubusercontent.com/Rimagination/easygee/main/assets/readme/author-card.webp"><img src="https://raw.githubusercontent.com/Rimagination/easygee/main/assets/readme/author-card.webp" width="800" alt="Contact card for 川柏同学 with GitHub handle Rimagination and a WeChat QR code. Open the full-size image."></a>
</p>

## Star History

<p align="center">
  <a href="https://www.star-history.com/?repos=Rimagination%2Fbili-note&amp;type=date&amp;legend=top-left">
    <picture>
      <source media="(prefers-color-scheme: dark)" srcset="https://api.star-history.com/svg?repos=Rimagination%2Fbili-note&amp;type=date&amp;legend=top-left&amp;theme=dark">
      <img src="https://api.star-history.com/svg?repos=Rimagination%2Fbili-note&amp;type=date&amp;legend=top-left&amp;theme=light" width="720" alt="GitHub star history for Rimagination/bili-note">
    </picture>
  </a>
</p>

[Open the interactive Star History chart](https://www.star-history.com/?repos=Rimagination%2Fbili-note&type=date&legend=top-left)
