#!/usr/bin/env python3
import argparse
import csv
import datetime as dt
import html
import json
import re
import sys
import time
import urllib.parse
import urllib.request
from html.parser import HTMLParser
from pathlib import Path


USER_AGENT = (
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
    "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/132 Safari/537.36 "
    "MicroMessenger/7.0.20.1781 MacWechat/3.8.7"
)

SCRIPT_DIR = Path(__file__).resolve().parent
DEFAULT_REGISTRY = SCRIPT_DIR.parent / "references" / "known_accounts.json"


def safe_name(value: str, fallback: str = "untitled") -> str:
    value = re.sub(r"[\\/:*?\"<>|\n\r\t]+", "-", value).strip(" .")
    value = re.sub(r"\s+", " ", value)
    return value[:110] or fallback


def is_url(value: str) -> bool:
    parsed = urllib.parse.urlparse(value)
    return parsed.scheme in {"http", "https"} and bool(parsed.netloc)


def is_wechat_article_url(value: str) -> bool:
    return is_url(value) and "mp.weixin.qq.com" in urllib.parse.urlparse(value).netloc


def default_outdir(target: str, all_articles: bool) -> Path:
    date = dt.date.today().isoformat()
    label = "wechat-account" if all_articles else "wechat-article"
    return Path.cwd() / "downloads" / f"{label}-{safe_name(target)}-{date}"


def fetch(url: str, timeout: int = 25) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": USER_AGENT,
            "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=timeout) as res:
        data = res.read()
    return data.decode("utf-8", "ignore")


def resolve_sogou_link(url: str) -> str:
    if url.startswith("/"):
        url = "https://weixin.sogou.com" + url
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=25) as res:
        final_url = res.geturl()
        doc = res.read().decode("utf-8", "ignore")
    if "antispider" in final_url or "请输入验证码" in doc:
        return ""
    if is_wechat_article_url(final_url):
        return final_url
    match = re.search(r"https://mp\.weixin\.qq\.com/s\?[^\"'<>\\]+", doc)
    return html.unescape(match.group(0)) if match else ""


def resolve_seed_from_registry(name: str, registry: Path) -> str:
    if not registry.exists():
        return ""
    try:
        data = json.loads(registry.read_text(encoding="utf-8"))
    except Exception:
        return ""
    entry = data.get(name)
    if isinstance(entry, str):
        return entry
    if isinstance(entry, dict):
        return str(entry.get("seed_url") or "")
    return ""


def resolve_seed_from_sogou(name: str) -> str:
    query = urllib.parse.urlencode({"type": "2", "query": name, "ie": "utf8"})
    search_url = f"https://weixin.sogou.com/weixin?{query}"
    doc = fetch(search_url)
    if "antispider" in doc or "请输入验证码" in doc:
        return ""
    candidates = re.findall(r'href=([\"\'])(.*?)\1[^>]*id=([\"\'])sogou_vr_11002601_title_\d+\3', doc, re.S)
    for _, raw_url, _ in candidates:
        seed = resolve_sogou_link(html.unescape(raw_url))
        if seed:
            return seed
    direct = re.search(r"https://mp\.weixin\.qq\.com/s\?[^\"'<>\\]+", doc)
    return html.unescape(direct.group(0)) if direct else ""


def resolve_seed(name: str, registry: Path) -> str:
    seed = resolve_seed_from_registry(name, registry)
    if seed:
        return seed
    return resolve_seed_from_sogou(name)


def fetch_article(url: str, fail_dir: Path, index: int, attempts: int, delay: float) -> tuple[str, dict[str, str | list[str]]]:
    last_doc = ""
    last_error = ""
    for attempt in range(1, attempts + 1):
        try:
            doc = fetch(url)
            article = parse_article(doc, url)
            if article["title"]:
                return doc, article
            last_doc = doc
            last_error = "fetched page has no article title"
        except Exception as exc:
            last_error = str(exc)
            doc = ""

        if last_doc:
            failed_path = fail_dir / f"_failed_{index:04d}_attempt{attempt}.html"
            failed_path.write_text(last_doc, encoding="utf-8")
            print(f"retry {attempt}/{attempts}: {last_error}; saved {failed_path.name}", flush=True)
        else:
            print(f"retry {attempt}/{attempts}: {last_error}", flush=True)
        if attempt < attempts:
            time.sleep(delay)

    if last_doc:
        return last_doc, parse_article(last_doc, url)
    return "", {
        "title": "",
        "author": "",
        "desc": "",
        "canonical": url,
        "publish_time": "",
        "prev": "",
        "markdown": "",
        "images": [],
    }


def attr_value(tag: str, name: str) -> str:
    match = re.search(name + r"\s*=\s*([\"'])(.*?)\1", tag, re.S | re.I)
    return html.unescape(match.group(2)).strip() if match else ""


def meta_value(doc: str, key: str) -> str:
    escaped = re.escape(key)
    patterns = [
        r"<meta[^>]+(?:property|name)=([\"'])" + escaped + r"\1[^>]+content=([\"'])(.*?)\2",
        r"<meta[^>]+content=([\"'])(.*?)\1[^>]+(?:property|name)=([\"'])" + escaped + r"\3",
    ]
    for pattern in patterns:
        match = re.search(pattern, doc, re.S | re.I)
        if match:
            return html.unescape(match.group(match.lastindex)).strip()
    return ""


def js_string(doc: str, name: str) -> str:
    match = re.search(r"\bvar\s+" + re.escape(name) + r"\s*=\s*'((?:\\'|[^'])*)'", doc, re.S)
    if not match:
        match = re.search(r'\bvar\s+' + re.escape(name) + r'\s*=\s*"((?:\\"|[^"])*)"', doc, re.S)
    if not match:
        return ""
    value = match.group(1)
    value = value.replace(r"\'", "'").replace(r'\"', '"')
    value = value.replace(r"\x26", "&")
    return html.unescape(value).strip()


def js_field_string(doc: str, name: str) -> str:
    match = re.search(r"\b" + re.escape(name) + r"\s*:\s*'((?:\\'|[^'])*)'", doc, re.S)
    if not match:
        match = re.search(r'\b' + re.escape(name) + r'\s*:\s*"((?:\\"|[^"])*)"', doc, re.S)
    if not match:
        return ""
    value = match.group(1)
    value = value.replace(r"\'", "'").replace(r'\"', '"')
    value = value.replace(r"\x26", "&")
    return html.unescape(value).strip()


def extract_content(doc: str) -> str:
    match = re.search(r'<div[^>]+id="js_content"[^>]*>(.*?)</div>\s*<script', doc, re.S | re.I)
    return match.group(1) if match else ""


class MarkdownParser(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts: list[str] = []
        self.link_stack: list[str] = []
        self.skip = 0
        self.image_urls: list[str] = []

    def add(self, text: str) -> None:
        if text:
            self.parts.append(text)

    def newline(self) -> None:
        if not self.parts or not self.parts[-1].endswith("\n"):
            self.parts.append("\n")

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        attr = {key: value or "" for key, value in attrs}
        if tag in {"script", "style"}:
            self.skip += 1
            return
        if self.skip:
            return
        if tag in {"p", "section", "div", "li", "blockquote"}:
            self.newline()
        elif tag in {"h1", "h2", "h3"}:
            self.newline()
            self.add("#" * (int(tag[1]) + 1) + " ")
        elif tag == "br":
            self.newline()
        elif tag == "a":
            href = attr.get("href") or attr.get("data-link") or ""
            self.link_stack.append(href)
            if href:
                self.add("[")
        elif tag == "img":
            src = attr.get("data-src") or attr.get("src") or attr.get("data-backsrc") or ""
            if src:
                src = html.unescape(src)
                self.image_urls.append(src)
                self.newline()
                self.add(f"![image]({src})")
                self.newline()

    def handle_endtag(self, tag: str) -> None:
        if tag in {"script", "style"}:
            self.skip = max(0, self.skip - 1)
            return
        if self.skip:
            return
        if tag == "a" and self.link_stack:
            href = self.link_stack.pop()
            if href:
                self.add(f"]({href})")
        if tag in {"p", "section", "div", "li", "blockquote", "h1", "h2", "h3"}:
            self.newline()

    def handle_data(self, data: str) -> None:
        if self.skip:
            return
        text = re.sub(r"\s+", " ", data)
        if text.strip():
            self.add(text)

    def markdown(self) -> str:
        text = "".join(self.parts)
        text = re.sub(r"\n[ \t]+", "\n", text)
        text = re.sub(r"\n{3,}", "\n\n", text)
        return text.strip()


def parse_article(doc: str, fallback_url: str) -> dict[str, str | list[str]]:
    title = meta_value(doc, "og:title") or meta_value(doc, "twitter:title") or js_string(doc, "msg_title")
    author = meta_value(doc, "author") or meta_value(doc, "og:article:author")
    desc = meta_value(doc, "description") or meta_value(doc, "og:description") or js_string(doc, "msg_desc")
    canonical = meta_value(doc, "og:url") or js_string(doc, "msg_link") or fallback_url
    content = extract_content(doc)
    parser = MarkdownParser()
    parser.feed(content)
    publish_time = ""
    match = re.search(r"var\s+oriCreateTime\s*=\s*'(\d+)'", doc)
    if match:
        publish_time = time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(int(match.group(1))))
    prev = js_string(doc, "pre_article_link") or js_field_string(doc, "pre_article_link")
    if prev.startswith("http://"):
        prev = "https://" + prev[len("http://") :]
    return {
        "title": title,
        "author": author,
        "desc": desc,
        "canonical": canonical,
        "publish_time": publish_time,
        "prev": prev,
        "markdown": parser.markdown(),
        "images": parser.image_urls,
    }


def article_key(url: str) -> str:
    parsed = urllib.parse.urlparse(html.unescape(url))
    query = urllib.parse.parse_qs(parsed.query)
    mid = query.get("mid", [""])[0]
    idx = query.get("idx", [""])[0]
    sn = query.get("sn", [""])[0]
    return "-".join(part for part in [mid, idx, sn[:8]] if part) or safe_name(url, "article")


def download_images(urls: list[str], article_dir: Path) -> dict[str, str]:
    image_dir = article_dir / "images"
    image_dir.mkdir(exist_ok=True)
    mapping: dict[str, str] = {}
    for index, url in enumerate(urls, 1):
        ext = ".png"
        lower = url.lower()
        if "wx_fmt=jpeg" in lower or "wx_fmt=jpg" in lower or lower.endswith(".jpg"):
            ext = ".jpg"
        name = f"image-{index:02d}{ext}"
        dest = image_dir / name
        if not dest.exists():
            try:
                req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
                with urllib.request.urlopen(req, timeout=25) as res:
                    dest.write_bytes(res.read())
            except Exception as exc:
                print(f"image failed: {url} ({exc})")
                continue
        mapping[url] = f"images/{name}"
    return mapping


def save_article(article: dict[str, str | list[str]], raw_html: str, outdir: Path, index: int, url: str) -> Path:
    title = str(article["title"]) or f"article-{index:04d}"
    key = article_key(url)
    article_dir = outdir / f"{index:04d}-{safe_name(title)}-{key}"
    article_dir.mkdir(parents=True, exist_ok=True)
    (article_dir / "article.html").write_text(raw_html, encoding="utf-8")
    (article_dir / "source-url.txt").write_text(str(article["canonical"]) + "\n", encoding="utf-8")
    image_map = download_images(article["images"], article_dir)  # type: ignore[arg-type]
    markdown = str(article["markdown"])
    for remote, local in image_map.items():
        markdown = markdown.replace(remote, local)
    md = [
        f"# {title}",
        "",
        f"- 公众号：{article['author']}",
        f"- 发布时间：{article['publish_time']}",
        f"- 原文：{article['canonical']}",
        "",
        markdown,
        "",
    ]
    (article_dir / "article.md").write_text("\n".join(md), encoding="utf-8")
    return article_dir


def load_existing_rows(outdir: Path) -> list[dict[str, str]]:
    index_file = outdir / "index.csv"
    if not index_file.exists():
        return []
    with index_file.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def write_indexes(outdir: Path, rows: list[dict[str, str]], title: str) -> None:
    with (outdir / "index.csv").open("w", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=["index", "title", "author", "publish_time", "url", "directory"])
        writer.writeheader()
        writer.writerows(rows)
    with (outdir / "index.md").open("w", encoding="utf-8") as fh:
        fh.write(f"# {title} 微信公众号文章索引\n\n")
        for row in rows:
            fh.write(f"{row['index']}. [{row['title']}]({row['directory']}/article.md) - {row['publish_time']}\n")


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("target", help="WeChat article URL, or official account name when --all is set")
    parser.add_argument("--all", action="store_true", help="crawl backwards through pre_article_link and download all reachable articles")
    parser.add_argument("--outdir")
    parser.add_argument("--max", type=int, default=1000)
    parser.add_argument("--sleep", type=float, default=0.8)
    parser.add_argument("--start-index", type=int, default=1)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--registry", default=str(DEFAULT_REGISTRY))
    args = parser.parse_args()

    target = args.target.strip()
    if is_url(target):
        if not is_wechat_article_url(target):
            print("error: URL must be an mp.weixin.qq.com article URL", file=sys.stderr)
            return 2
        url = target
        label = "微信文章"
    else:
        if not args.all:
            args.all = True
        seed = resolve_seed(target, Path(args.registry))
        if not seed:
            print(
                "error: could not resolve official account name to a seed article URL.\n"
                "Provide any article URL from that account, for example:\n"
                f"  {Path(__file__).name} --all '<mp.weixin.qq.com article URL>'",
                file=sys.stderr,
            )
            return 2
        url = seed
        label = target
        print(f"resolved account name '{target}' to seed URL: {url}", flush=True)

    outdir = Path(args.outdir) if args.outdir else default_outdir(target, args.all)
    outdir.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    rows: list[dict[str, str]] = load_existing_rows(outdir) if args.start_index > 1 else []
    for row in rows:
        if row.get("url"):
            seen.add(article_key(row["url"]))
    limit = args.max if args.all else 1

    for index in range(args.start_index, args.start_index + limit):
        key = article_key(url)
        if key in seen:
            print(f"stop: repeated article {key}", flush=True)
            break
        seen.add(key)
        print(f"[{index}] fetch {url}", flush=True)
        doc, article = fetch_article(url, outdir, index, args.retries, max(args.sleep, 1.0))
        if not article["title"]:
            print("stop: fetched page has no article title", flush=True)
            break
        article_dir = save_article(article, doc, outdir, index, url)
        rows.append(
            {
                "index": str(index),
                "title": str(article["title"]),
                "author": str(article["author"]),
                "publish_time": str(article["publish_time"]),
                "url": str(article["canonical"]),
                "directory": article_dir.name,
            }
        )
        if label == "微信文章" and article["author"]:
            label = str(article["author"])
        prev = str(article["prev"])
        if not args.all:
            break
        if not prev:
            print("stop: no pre_article_link", flush=True)
            break
        url = html.unescape(prev)
        time.sleep(args.sleep)

    write_indexes(outdir, rows, label)
    print(f"saved {len(rows)} articles to {outdir}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
