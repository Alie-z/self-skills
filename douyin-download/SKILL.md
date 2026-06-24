---
name: douyin-download
description: Download Douyin videos to local files. Use when the user asks to download a Douyin/TikTok China link, including douyin.com user links with modal_id, douyin.com/video URLs, v.douyin.com short links, or multiple Douyin video links, and wants MP4 files saved locally.
---

# Douyin Download

## Overview

Use this skill to turn Douyin share URLs into local MP4 files with `yt-dlp`.
Prefer the bundled script because it handles user-page `modal_id` links, creates an isolated local `yt-dlp` environment, selects the best non-watermarked playback format, and verifies that files were saved.

## Quick Start

Run the bundled downloader from the user's current workspace:

```bash
python3 "$CODEX_HOME/skills/douyin-download/scripts/download_douyin.py" \
  "https://www.douyin.com/user/...?...&modal_id=7650526816701440710"
```

If `CODEX_HOME` is unset, use:

```bash
python3 "$HOME/.codex/skills/douyin-download/scripts/download_douyin.py" "<douyin-url>"
```

By default the script writes to `./downloads/` under the current working directory and uses `./.venv-douyin-download/` for `yt-dlp`.

## Workflow

1. Normalize every URL:
   - If a user-page URL has `modal_id=<digits>`, treat that ID as `https://www.douyin.com/video/<id>`.
   - If the URL is already `/video/<id>`, use it directly.
   - If the URL is a short link such as `v.douyin.com`, pass it to `yt-dlp`; it can usually resolve the redirect.
2. Run the bundled script with all user-provided URLs in one invocation.
3. Let the script inspect formats and choose the highest-resolution non-watermarked playback/direct MP4 source.
4. After download, verify with `ls -lh downloads | rg '<id>'` and `file '<path>.mp4'`.
5. Report the absolute file path(s), size, duration, and resolution if available.

## Commands

Download multiple links:

```bash
python3 "$HOME/.codex/skills/douyin-download/scripts/download_douyin.py" \
  "https://www.douyin.com/user/...?modal_id=7650881826295563883" \
  "https://www.douyin.com/user/...?modal_id=7651222912020603610"
```

Choose a different output directory:

```bash
python3 "$HOME/.codex/skills/douyin-download/scripts/download_douyin.py" \
  --output-dir /tmp/douyin \
  "<douyin-url>"
```

Force a specific `yt-dlp` format after inspecting with `-F` manually:

```bash
python3 "$HOME/.codex/skills/douyin-download/scripts/download_douyin.py" \
  --format h264_720p_867534-2 \
  "<douyin-url>"
```

Allow watermarked `download_addr` formats only if the playback/direct formats are unavailable:

```bash
python3 "$HOME/.codex/skills/douyin-download/scripts/download_douyin.py" \
  --allow-watermark \
  "<douyin-url>"
```

## Troubleshooting

- If a user gives only a profile URL without `modal_id`, first ask for a single video/share link. Profile pages may show "service unavailable" or return an empty post API response without login state.
- If a download starts but is very slow, retry with a different same-resolution mirror. The script usually selects a good format, but `yt-dlp -F <video-url>` plus `--format <format-id>` can be faster for a specific mirror.
- Do not read browser cookies or personal Chrome profiles by default. Ask the user before using logged-in browser state.
- Respect copyright and platform terms. Download only content the user has the right to save.

## Bundled Resource

Use `scripts/download_douyin.py` for actual downloads. Read or patch it only when the default behavior needs to change.
