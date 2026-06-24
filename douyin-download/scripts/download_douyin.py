#!/usr/bin/env python3
"""Download Douyin videos from share URLs or user-page modal_id URLs."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path
from urllib.parse import parse_qs, urlparse


VIDEO_ID_RE = re.compile(r"/video/(\d+)")


def run(cmd: list[str], *, capture: bool = False, cwd: Path | None = None) -> subprocess.CompletedProcess[str]:
    kwargs: dict[str, object] = {
        "cwd": str(cwd) if cwd else None,
        "text": True,
    }
    if capture:
        kwargs.update({"stdout": subprocess.PIPE, "stderr": subprocess.PIPE})
    return subprocess.run(cmd, check=True, **kwargs)


def normalize_url(raw: str) -> str:
    parsed = urlparse(raw)
    query = parse_qs(parsed.query)
    modal_id = query.get("modal_id", [None])[0]
    if modal_id and modal_id.isdigit():
        return f"https://www.douyin.com/video/{modal_id}"

    match = VIDEO_ID_RE.search(parsed.path)
    if match:
        return f"https://www.douyin.com/video/{match.group(1)}"

    return raw


def ensure_yt_dlp(venv_dir: Path, no_install: bool) -> Path:
    bin_dir = venv_dir / ("Scripts" if os.name == "nt" else "bin")
    exe = bin_dir / ("yt-dlp.exe" if os.name == "nt" else "yt-dlp")
    if exe.exists():
        return exe

    path_exe = shutil.which("yt-dlp")
    if path_exe:
        return Path(path_exe)

    if no_install:
        raise SystemExit("yt-dlp not found. Re-run without --no-install to create a local venv.")

    print(f"[setup] creating local yt-dlp venv: {venv_dir}", file=sys.stderr)
    run([sys.executable, "-m", "venv", str(venv_dir)])
    python = bin_dir / ("python.exe" if os.name == "nt" else "python")
    run([str(python), "-m", "pip", "install", "--upgrade", "pip", "yt-dlp"])
    if not exe.exists():
        raise SystemExit("yt-dlp installation finished but executable was not found.")
    return exe


def inspect_info(yt_dlp: Path, url: str) -> dict:
    completed = run([str(yt_dlp), "--dump-single-json", url], capture=True)
    return json.loads(completed.stdout)


def score_format(fmt: dict, allow_watermark: bool) -> tuple[int, int, int, int, int, int]:
    format_id = str(fmt.get("format_id") or "")
    if not allow_watermark and format_id.startswith("download_addr"):
        return (-1, -1, -1, -1, -1, -1)
    if fmt.get("vcodec") == "none":
        return (-1, -1, -1, -1, -1, -1)
    if fmt.get("acodec") == "none":
        return (-1, -1, -1, -1, -1, -1)
    mirror_match = re.search(r"-(\d+)$", format_id)
    direct_mirror_bonus = 1 if mirror_match and int(mirror_match.group(1)) >= 2 else 0
    ext_bonus = 1 if fmt.get("ext") == "mp4" else 0
    return (
        int(fmt.get("height") or 0),
        int(fmt.get("width") or 0),
        ext_bonus,
        direct_mirror_bonus,
        int(fmt.get("tbr") or 0),
        int(fmt.get("filesize") or fmt.get("filesize_approx") or 0),
    )


def pick_format(info: dict, allow_watermark: bool) -> dict:
    formats = info.get("formats") or []
    candidates = [(score_format(fmt, allow_watermark), fmt) for fmt in formats]
    candidates = [(score, fmt) for score, fmt in candidates if score[0] >= 0]
    if not candidates:
        raise SystemExit("No downloadable video+audio MP4-like formats found.")
    return max(candidates, key=lambda item: item[0])[1]


def download(yt_dlp: Path, url: str, output_dir: Path, format_id: str) -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    template = str(output_dir / "%(title).80s [%(id)s].%(ext)s")
    run(
        [
            str(yt_dlp),
            "--retries",
            "10",
            "--fragment-retries",
            "10",
            "-f",
            format_id,
            "-o",
            template,
            url,
        ]
    )


def main() -> int:
    parser = argparse.ArgumentParser(description="Download Douyin videos to local MP4 files.")
    parser.add_argument("urls", nargs="+", help="Douyin URLs, including user links with modal_id.")
    parser.add_argument("--output-dir", default="downloads", help="Directory for downloaded files.")
    parser.add_argument("--venv-dir", default=".venv-douyin-download", help="Local venv for yt-dlp.")
    parser.add_argument("--format", dest="format_id", help="Force a yt-dlp format id.")
    parser.add_argument("--allow-watermark", action="store_true", help="Allow download_addr watermarked formats.")
    parser.add_argument("--no-install", action="store_true", help="Do not install yt-dlp if missing.")
    args = parser.parse_args()

    cwd = Path.cwd()
    output_dir = Path(args.output_dir).expanduser()
    if not output_dir.is_absolute():
        output_dir = cwd / output_dir
    venv_dir = Path(args.venv_dir).expanduser()
    if not venv_dir.is_absolute():
        venv_dir = cwd / venv_dir

    yt_dlp = ensure_yt_dlp(venv_dir, args.no_install)

    for raw_url in args.urls:
        url = normalize_url(raw_url)
        print(f"[info] URL: {url}", flush=True)
        info = inspect_info(yt_dlp, url)
        selected = {"format_id": args.format_id} if args.format_id else pick_format(info, args.allow_watermark)
        format_id = str(selected["format_id"])
        title = info.get("title") or info.get("id") or url
        duration = info.get("duration_string") or info.get("duration") or "unknown"
        resolution = "x".join(
            str(selected.get(key) or "?") for key in ("width", "height")
        )
        print(f"[info] selected: {format_id} {resolution} duration={duration} title={title}", flush=True)
        download(yt_dlp, url, output_dir, format_id)

    print(f"[done] downloads saved under: {output_dir}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
