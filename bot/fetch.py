"""Read RSS feeds and return fresh stories we have not posted yet."""
import calendar
import html
import json
import re
import time
from pathlib import Path

import feedparser
import requests

from . import config


def load_posted():
    if config.POSTED_FILE.exists():
        return json.loads(config.POSTED_FILE.read_text())
    return []


def clean(text, limit=600):
    text = html.unescape(re.sub(r"<[^>]+>", " ", text or ""))
    return re.sub(r"\s+", " ", text).strip()[:limit]


def fresh_stories():
    posted = load_posted()
    seen = {p["link"] for p in posted}
    now = time.time()
    stories = []
    for source, url in config.FEEDS.items():
        try:
            feed = feedparser.parse(url, agent="Mozilla/5.0 (news-bot)")
        except Exception as e:  # one bad feed must not stop the run
            print(f"feed error {source}: {e}")
            continue
        for e in feed.entries[:25]:
            link = e.get("link", "")
            if not link or link in seen:
                continue
            ts = e.get("published_parsed") or e.get("updated_parsed")
            age_h = (now - calendar.timegm(ts)) / 3600 if ts else 0
            if age_h > config.MAX_AGE_HOURS:
                continue
            stories.append({
                "source": source,
                "link": link,
                "title": clean(e.get("title", ""), 200),
                "summary": clean(e.get("summary", "") or e.get("description", "")),
                "age_h": round(age_h, 1),
            })
    stories.sort(key=lambda s: s["age_h"])
    print(f"{len(stories)} fresh stories")
    return stories[: config.CANDIDATES], posted


OG = re.compile(r"<meta[^>]+(?:property|name)=[\"'](?:og:image|twitter:image)(?::src)?[\"'][^>]*>", re.I)


def og_image(link, dest):
    """Save the article's share photo (og:image) to dest. Returns dest or None."""
    try:
        ua = {"User-Agent": "Mozilla/5.0 (news-bot)"}
        page = requests.get(link, timeout=15, headers=ua).text[:300000]
        for tag in OG.findall(page):
            m = re.search(r"content=[\"']([^\"']+)", tag)
            if not m:
                continue
            url = html.unescape(m.group(1).strip())
            if url.startswith("//"):
                url = "https:" + url
            r = requests.get(url, timeout=20, headers=ua)
            if r.ok and len(r.content) > 15000 and r.headers.get("content-type", "image").startswith("image"):
                dest.write_bytes(r.content)
                from PIL import Image
                with Image.open(dest) as im:
                    if min(im.size) >= 300:
                        return dest
    except Exception as e:  # a missing photo must never stop a post
        print(f"No photo: {e}")
    return None


IMG = re.compile(r"<img\b[^>]*>", re.I)
SKIP_IMG = re.compile(r"logo|avatar|author|icon|ads?thumb|/ads?/|banner|sprite|placeholder|emoji|gravatar|"
                      r"\.svg|\.gif|/authors?/|450X285|\d{2,3}x\d{2,3}\.", re.I)
P_TEXT = re.compile(r"<p\b[^>]*>(.*?)</p>", re.I | re.S)


def _img_src(tag):
    for attr in ("data-src", "data-lazy-src", "data-original", "src"):
        m = re.search(attr + r"=[\"']([^\"']+)", tag, re.I)
        if m and not m.group(1).startswith("data:"):
            return html.unescape(m.group(1).strip())
    return None


def article_images(link, stamp_base, first=None, limit=4):
    """The article's own photos besides og:image: <img> tags between the first and the last real
    paragraph of the story text (related-story thumbs, logos and author pictures are skipped).
    Saves <stamp_base>-photo2.jpg, -photo3.jpg ... and returns their paths (may be empty)."""
    from urllib.parse import urljoin
    from PIL import Image
    out = []
    try:
        ua = {"User-Agent": "Mozilla/5.0 (news-bot)"}
        page = requests.get(link, timeout=15, headers=ua).text[:600000]
        paras = [m for m in P_TEXT.finditer(page) if len(clean(m.group(1))) > 80]
        if not paras:
            return out
        a, b = paras[0].start(), paras[-1].end()
        # the lead photo often sits just above the first paragraph
        region = page[max(0, a - 6000):b]
        seen = set()
        if first:
            seen.add(re.sub(r"[-_]\d{6,}|\?.*$", "", Path(str(first)).name))
        og = [re.search(r"content=[\"']([^\"']+)", t) for t in OG.findall(page)]
        og_names = {re.sub(r"\?.*$", "", Path(m.group(1)).name) for m in og if m}
        for tag in IMG.findall(region):
            src = _img_src(tag)
            if not src or SKIP_IMG.search(src) or SKIP_IMG.search(tag):
                continue
            url = urljoin(link, src)
            name = re.sub(r"\?.*$", "", Path(url).name)
            if name in og_names or name in seen:
                continue
            seen.add(name)
            r = requests.get(url, timeout=20, headers=ua)
            if not (r.ok and len(r.content) > 15000 and r.headers.get("content-type", "image").startswith("image")):
                continue
            dest = Path(f"{stamp_base}-photo{len(out) + 2}.jpg")
            dest.write_bytes(r.content)
            with Image.open(dest) as im:
                ok = min(im.size) >= 400
                if ok and im.format != "JPEG":
                    im.convert("RGB").save(dest, "JPEG", quality=90)
            if ok:
                out.append(dest)
            else:
                dest.unlink(missing_ok=True)
            if len(out) >= limit:
                break
    except Exception as e:   # extra photos are a bonus; never stop a post
        print(f"Article photos: {e}")
    return out
