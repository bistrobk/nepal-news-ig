"""Find free photos on Wikimedia Commons for a reel, look at them, then keep the good ones.

    # search: downloads candidates to <out>/<tag>-<n>.jpg and a contact sheet <out>/<tag>.jpg
    .venv-tts/bin/python -m bot.photos search <out> <tag> "query" [n]
    # keep: copy a candidate into the reel's photos folder and record its credit
    .venv-tts/bin/python -m bot.photos keep <out>/<tag>-<n>.jpg drafts/<slug>/photos/<name>.jpg ["what line"]

Only free licenses (public domain, CC0, CC BY, CC BY-SA) are accepted.
"""
import html
import json
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

from PIL import Image, ImageDraw

API = "https://commons.wikimedia.org/w/api.php"
UA = {"User-Agent": "reel-photo-finder/1.0 (educational history reels)"}
FREE = re.compile(r"^(public domain|pd|cc0|cc by(-sa)? [0-9.]+( [a-z]+)?|cc by(-sa)?)", re.I)


def _get(url, tries=4):
    for k in range(tries):
        try:
            req = urllib.request.Request(url, headers=UA)
            with urllib.request.urlopen(req, timeout=40) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code != 429 or k == tries - 1:
                raise
            time.sleep(5 * (k + 1))  # Commons asks clients to slow down


def _plain(s):
    return html.unescape(re.sub(r"<[^>]+>", "", s or "")).strip()


def search(query, n=8, width=1280):  # 1280 is a standard Commons thumb size
    q = {
        "action": "query", "format": "json", "generator": "search", "gsrnamespace": 6,
        "gsrsearch": f"{query} filetype:bitmap", "gsrlimit": n * 2, "prop": "imageinfo",
        "iiprop": "url|extmetadata|size", "iiurlwidth": width,
    }
    data = json.loads(_get(API + "?" + urllib.parse.urlencode(q)))
    pages = sorted(data.get("query", {}).get("pages", {}).values(), key=lambda p: p.get("index", 0))
    out = []
    for p in pages:
        ii = (p.get("imageinfo") or [{}])[0]
        md = ii.get("extmetadata", {})
        lic = _plain(md.get("LicenseShortName", {}).get("value"))
        if not FREE.match(lic):
            continue
        if ii.get("width", 0) < 800:
            continue
        artist = _plain(md.get("Artist", {}).get("value")) or "Unknown author"
        artist = re.sub(r"\s+", " ", artist)[:60]
        out.append({
            "title": p["title"], "thumb": ii.get("thumburl") or ii["url"],
            "page": ii.get("descriptionurl"), "license": lic, "artist": artist,
            "desc": _plain(md.get("ImageDescription", {}).get("value"))[:200],
            "size": [ii.get("width"), ii.get("height")],
        })
        if len(out) >= n:
            break
    return out


def run_search(out, tag, query, n=8):
    out = Path(out)
    out.mkdir(parents=True, exist_ok=True)
    meta_p = out / "meta.json"
    meta = json.loads(meta_p.read_text()) if meta_p.exists() else {}
    got = []
    for i, r in enumerate(search(query, n)):
        f = out / f"{tag}-{i}.jpg"
        try:
            time.sleep(1)
            f.write_bytes(_get(r["thumb"]))
            Image.open(f).convert("RGB").save(f, quality=92)
        except Exception as e:
            print("skip", r["title"], e)
            continue
        meta[f.name] = r
        got.append(f)
        print(f"{f.name}: {r['title'][5:80]} | {r['license']} | {r['artist'][:30]} | {r['size']}")
    meta_p.write_text(json.dumps(meta, indent=1))
    if got:
        sheet(got, out / f"{tag}.jpg")
    return got


def sheet(files, path, cell=260):
    # kept small: big sheets flood the Claude context when read
    cols = 4
    rows = (len(files) + cols - 1) // cols
    im = Image.new("RGB", (cols * cell, rows * (cell + 30)), (20, 20, 30))
    d = ImageDraw.Draw(im)
    for k, f in enumerate(files):
        t = Image.open(f).convert("RGB")
        t.thumbnail((cell - 10, cell - 10))
        x, y = (k % cols) * cell, (k // cols) * (cell + 30)
        im.paste(t, (x + 5, y + 5))
        d.text((x + 8, y + cell + 4), f.name, fill=(255, 255, 0))
    im.save(path, quality=70)


def keep(src, dst, what=None):
    src, dst = Path(src), Path(dst)
    meta = json.loads((src.parent / "meta.json").read_text())[src.name]
    dst.parent.mkdir(parents=True, exist_ok=True)
    dst.write_bytes(src.read_bytes())
    cp = dst.parent / "credits.json"
    cr = json.loads(cp.read_text()) if cp.exists() else {}
    lic = meta["license"]
    if lic.lower().startswith(("public domain", "pd")):
        lic = "Public domain"
    c = {"artist": meta["artist"], "license": lic, "page": meta["page"], "title": meta["title"]}
    if what:
        c["what"] = what
    cr[dst.name] = c
    cp.write_text(json.dumps(cr, indent=2, ensure_ascii=False))
    print("kept", dst, "|", c["artist"], "|", lic)


if __name__ == "__main__":
    cmd, *a = sys.argv[1:]
    if cmd == "search":
        run_search(a[0], a[1], a[2], int(a[3]) if len(a) > 3 else 8)
    elif cmd == "keep":
        keep(a[0], a[1], a[2] if len(a) > 2 else None)
