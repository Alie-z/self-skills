---
name: wechat-official-account-download
description: Download WeChat official account articles to local Markdown/HTML. Use when the user asks to download a WeChat public account/微信公众号/公众号 article, save an mp.weixin.qq.com article link, download all reachable articles from a public account, or download by official account name such as "万里哥".
---

# WeChat Official Account Download

## Overview

Use this skill to save WeChat official account articles as local files. Prefer the bundled Python script because it extracts title, author, publish time, article HTML, Markdown text, source URL, and inline images, then writes `index.csv` and `index.md`.

The downloader saves only article pages and article images. Do not download linked movies, courses, paid files, cloud-drive resources, or other off-platform content mentioned inside the article.

## Quick Start

Download one article from an `mp.weixin.qq.com/s?...` URL:

```bash
python3 "$HOME/.codex/skills/wechat-official-account-download/scripts/download_wechat_articles.py" \
  "https://mp.weixin.qq.com/s?__biz=..."
```

Download all reachable articles from a seed article by following `pre_article_link` backwards:

```bash
python3 "$HOME/.codex/skills/wechat-official-account-download/scripts/download_wechat_articles.py" \
  --all \
  "https://mp.weixin.qq.com/s?__biz=..."
```

Download by official account name:

```bash
python3 "$HOME/.codex/skills/wechat-official-account-download/scripts/download_wechat_articles.py" \
  --all \
  "万里哥"
```

By default, output goes under `./downloads/` in the current workspace. Use `--outdir <path>` when the user requested a specific location.

## Workflow

1. If the user provides an `mp.weixin.qq.com/s?...` URL:
   - Run the script directly.
   - Add `--all` only when the user asked for all articles under the account.
2. If the user provides only a public account name:
   - Run the script with `--all "<name>"`.
   - The script first checks `references/known_accounts.json`, then tries Sogou Weixin search for a seed article.
   - If automatic name resolution fails, search the web for one recent article URL from that account, then rerun with `--all "<article URL>"`.
   - If no seed article URL can be found without login/captcha, ask the user for any one article link from that public account.
3. Let the crawl stop naturally when there is no `pre_article_link`, a repeated article is seen, or the requested `--max` limit is reached.
4. Verify output with:

```bash
find "<outdir>" -mindepth 1 -maxdepth 1 -type d | wc -l
python3 - <<'PY'
import csv
from pathlib import Path
out = Path("<outdir>")
rows = list(csv.DictReader((out / "index.csv").open(encoding="utf-8-sig")))
missing = []
for row in rows:
    d = out / row["directory"]
    for name in ("article.md", "article.html", "source-url.txt"):
        if not (d / name).exists():
            missing.append(f'{row["index"]} {name}')
print("rows", len(rows))
print("missing", len(missing))
if rows:
    print("first", rows[0]["index"], rows[0]["title"], rows[0]["publish_time"])
    print("last", rows[-1]["index"], rows[-1]["title"], rows[-1]["publish_time"])
PY
```

5. Report the absolute output directory, article count, stop reason if visible, and verification result.

## Resume And Limits

Use `--max <n>` to cap a crawl, `--sleep <seconds>` to slow requests, and `--retries <n>` to tolerate transient empty/protection pages.

Resume from a known next article URL while preserving existing indexes:

```bash
python3 "$HOME/.codex/skills/wechat-official-account-download/scripts/download_wechat_articles.py" \
  --all \
  --start-index 20 \
  --outdir "<existing-output-dir>" \
  "https://mp.weixin.qq.com/s?__biz=..."
```

## Bundled Resources

- `scripts/download_wechat_articles.py`: the downloader CLI.
- `references/known_accounts.json`: optional seed URL registry for account-name lookups. Add a name and seed URL here only when the user wants durable reuse for that account.
