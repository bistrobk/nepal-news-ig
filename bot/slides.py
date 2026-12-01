"""Slides for a multi-picture Reel: story photo hook, one slide per key point, the big
number, then the full poster. All 1080x1920 JPEGs in the post's palette."""
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw

from . import config
from .poster import PALETTES, avatar, mono, poster, tracked
from .reel import cover, vgrad
from .render import NPT, font, wrap

W, H = 1080, 1920


def hook(path, photo, headline, label, palette):
    """Full-bleed news photo, dark fade at the bottom, big headline on top of it."""
    p = PALETTES.get(palette, PALETTES["forest"])
    img = cover(Image.open(photo).convert("RGB"), W, H)
    dark = (7, 23, 15)
    shade = vgrad(W, H, None, None, [(0.0, 0), (0.35, 0), (0.62, 170), (1.0, 245)])
    img.paste(Image.new("RGB", (W, H), dark), (0, 0), shade)
    d = ImageDraw.Draw(img)
    pad = 96
    for size in (112, 100, 90, 80, 72):
        f = font("NotoSans.ttf", size, "ExtraBold")
        lines = wrap(d, headline, f, W - 2 * pad)
        if len(lines) <= 5:
            break
    lines = lines[:5]
    lh = int(size * 1.08)
    y = H - 260 - len(lines) * lh
    tracked(d, (pad, y - 70), label.upper(), mono(30), (185, 220, 203), 3)
    d.rectangle([pad, y - 22, pad + 90, y - 14], fill=p["accent"] if palette != "vermilion" else (255, 74, 43))
    for ln in lines:
        d.text((pad, y), ln, font=f, fill=(242, 237, 228))
        y += lh
    fy = H - 120
    avatar(img, pad + 34, fy, 34, PALETTES["forest"])
    d.text((pad + 90, fy), config.HANDLE, font=font("NotoSans.ttf", 34, "SemiBold"), fill=(242, 237, 228), anchor="lm")
    img.save(path, "JPEG", quality=90)
    return path


def make(post, stamp, photo=None, tall=None):
    """Write the slides next to the media and return their paths (in order)."""
    pal = post.get("theme") if post.get("theme") in PALETTES else "forest"
    cat = post.get("category", "News")
    date = datetime.now(NPT).strftime("%d %b").upper()
    out, base = [], config.MEDIA / f"{stamp}-s"
    tall = str(tall) if tall else None
    if photo and Path(photo).exists():
        try:
            out.append(hook(f"{base}0.jpg", photo, post["headline_en"], cat, pal))
        except Exception as e:
            print(f"Hook slide skipped: {e}")
    if not out:   # no photo: the headline opens on a plain title slide
        if tall and not post.get("stat"):
            out.append(tall)   # the poster is already the headline in big type
            tall = None
        else:
            out.append(poster(f"{base}0.jpg", "", post["headline_en"], post.get("headline_ne", ""),
                              label=cat, corner=date, palette=pal))
    if post.get("type") == "digest":
        points, n = [it[1] for it in post.get("items", []) if it[1]][:5], 5
    else:
        points, n = [p for p in (post.get("points_en") or []) if p][:3], 3
    for i, pt in enumerate(points, 1):
        out.append(poster(f"{base}{i}.jpg", "", pt, "", label=f"{i}/{len(points)} · {cat}",
                          corner=date, progress=i / (len(points) + 1), palette=pal))
    if tall:
        out.append(tall)   # the poster itself (big number or title) closes the reel
    return [str(x) for x in out]
