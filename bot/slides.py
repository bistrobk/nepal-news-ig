"""Slides for a multi-picture Reel: story photo hook, one slide per key point (darkened photo
behind, English + Nepali), then a question card that asks for a comment. All 1080x1920 JPEGs."""
from datetime import datetime
from pathlib import Path

from PIL import Image, ImageDraw

from . import config
from .poster import PALETTES, RAQM, avatar, mono, poster, tracked
from .reel import cover, vgrad
from .render import NPT, font, wrap

W, H = 1080, 1920
PAD = 96
INK, SOFT, DARK = (242, 237, 228), (185, 220, 203), (7, 23, 15)


def _accent(palette):
    return (255, 74, 43) if palette == "vermilion" else PALETTES.get(palette, PALETTES["forest"])["accent"]


def _fit(d, text, weight, sizes, maxw, maxl):
    """Biggest size whose wrap fits in maxl lines. Never cuts: at the smallest size all lines stay."""
    for size in sizes:
        f = font("NotoSans.ttf", size, weight)
        lines = wrap(d, text, f, maxw)
        if len(lines) <= maxl:
            break
    return f, size, lines


def _bg(photo, shade_stops):
    img = cover(Image.open(photo).convert("RGB"), W, H)
    img.paste(Image.new("RGB", (W, H), DARK), (0, 0), vgrad(W, H, None, None, shade_stops))
    return img


def _footer(img, d, corner=""):
    fy = H - 120
    avatar(img, PAD + 34, fy, 34, PALETTES["forest"])
    d.text((PAD + 90, fy), config.HANDLE, font=font("NotoSans.ttf", 34, "SemiBold"), fill=INK, anchor="lm")
    if corner:
        d.text((W - PAD, fy), corner, font=mono(32), fill=SOFT, anchor="rm")


def hook(path, photo, headline, label, palette):
    """Full-bleed news photo, dark fade at the bottom, big headline on top of it."""
    img = _bg(photo, [(0.0, 0), (0.35, 0), (0.62, 170), (1.0, 245)])
    d = ImageDraw.Draw(img)
    f, size, lines = _fit(d, headline, "ExtraBold", (112, 100, 90, 80, 72, 64, 58), W - 2 * PAD, 5)
    lh = int(size * 1.08)
    y = H - 260 - len(lines) * lh
    tracked(d, (PAD, y - 70), label.upper(), mono(30), SOFT, 3)
    d.rectangle([PAD, y - 22, PAD + 90, y - 14], fill=_accent(palette))
    for ln in lines:
        d.text((PAD, y), ln, font=f, fill=INK)
        y += lh
    _footer(img, d)
    img.save(path, "JPEG", quality=90)
    return path


def _layers(path, img, fg):
    """Save the slide plus its two layers (<name>-bg.jpg, <name>-fg.png) so the Reel can animate
    the words in over the still background (render.slideshow picks the layers up)."""
    stem = str(path)[:-4]
    img.save(f"{stem}-bg.jpg", "JPEG", quality=90)
    fg.save(f"{stem}-fg.png")
    img.paste(fg, (0, 0), fg)
    img.save(path, "JPEG", quality=90)
    return path


def point(path, photo, text_en, text_ne, label, progress, palette, corner=""):
    """One key fact over the darkened story photo: English big, Nepali under it."""
    img = _bg(photo, [(0.0, 150), (0.5, 200), (1.0, 235)])
    d = ImageDraw.Draw(img)
    fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    t = ImageDraw.Draw(fg)
    # progress bar
    ly = 110
    d.line([PAD, ly, W - PAD, ly], fill=(70, 90, 80), width=4)
    px = PAD + (W - 2 * PAD) * max(0.0, min(1.0, progress))
    d.line([PAD, ly, px, ly], fill=_accent(palette), width=4)
    d.ellipse([px - 9, ly - 9, px + 9, ly + 9], fill=_accent(palette))
    tracked(d, (PAD, ly + 110), label.upper(), mono(30), SOFT, 3)

    hw = W - 2 * PAD
    f, size, en = _fit(d, text_en, "ExtraBold", (104, 96, 88, 80, 72, 64, 58, 52), hw, 5)
    lh = int(size * 1.1)
    nf = font("NotoSansDevanagari.ttf", 54, "SemiBold")
    ne = wrap(d, text_ne, nf, hw) if (text_ne and RAQM) else []
    if len(ne) > 3:
        nf = font("NotoSansDevanagari.ttf", 46, "SemiBold")
        ne = wrap(d, text_ne, nf, hw)
    nlh = int(nf.size * 1.55)
    block = len(en) * lh + (60 + len(ne) * nlh if ne else 0)
    top, foot = ly + 200, H - 220
    y = max(top, top + (foot - top - block) // 2)
    for ln in en:
        t.text((PAD, y), ln, font=f, fill=INK)
        y += lh
    if ne:
        y += 26
        t.rectangle([PAD, y, PAD + 60, y + 6], fill=_accent(palette))
        y += 34
        for ln in ne:
            t.text((PAD, y), ln, font=nf, fill=SOFT)
            y += nlh
    _footer(img, d, corner)
    return _layers(path, img, fg)


def question(path, photo, text, palette):
    """End card: a question that invites a comment, over the darkened photo (or a plain field)."""
    if photo:
        img = _bg(photo, [(0.0, 205), (1.0, 240)])
    else:
        img = Image.new("RGB", (W, H), DARK)
    d = ImageDraw.Draw(img)
    fg = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    t = ImageDraw.Draw(fg)
    hw = W - 2 * PAD
    f, size, lines = _fit(d, text, "ExtraBold", (112, 100, 90, 80, 72, 64, 58), hw, 5)
    lh = int(size * 1.1)
    tag = "YOUR TURN"
    block = 90 + len(lines) * lh + 150
    y = (H - block) // 2
    tracked(d, (PAD, y), tag, mono(32), SOFT, 4)
    d.rectangle([PAD, y + 52, PAD + 90, y + 60], fill=_accent(palette))
    y += 90
    for ln in lines:
        t.text((PAD, y), ln, font=f, fill=INK)
        y += lh
    cf = font("NotoSans.ttf", 50, "SemiBold")
    msg = "Comment below"
    t.text((PAD, y + 50), msg, font=cf, fill=_accent(palette))
    ax, ay = PAD + d.textlength(msg, font=cf) + 40, y + 50 + 36   # arrow drawn (the font has no ↓)
    t.rectangle([ax - 5, ay - 22, ax + 5, ay + 6], fill=_accent(palette))
    t.polygon([(ax - 20, ay), (ax + 20, ay), (ax, ay + 24)], fill=_accent(palette))
    _footer(img, d)
    return _layers(path, img, fg)


def story(path, photo, headline, label, palette):
    """Story frame: the news photo and headline (like the Reel hook) plus a 'New reel' pill near the
    top with a drawn arrow, telling viewers to tap the profile. Mono/Noto have no arrow glyphs."""
    img = _bg(photo, [(0.0, 120), (0.22, 30), (0.45, 0), (0.66, 175), (1.0, 245)])
    d = ImageDraw.Draw(img)
    f, size, lines = _fit(d, headline, "ExtraBold", (104, 96, 88, 80, 72, 64, 58), W - 2 * PAD, 5)
    lh = int(size * 1.08)
    y = H - 300 - len(lines) * lh
    tracked(d, (PAD, y - 70), label.upper(), mono(30), SOFT, 3)
    d.rectangle([PAD, y - 22, PAD + 90, y - 14], fill=_accent(palette))
    for ln in lines:
        d.text((PAD, y), ln, font=f, fill=INK)
        y += lh
    # pill: up arrow + "NEW REEL · TAP THE PROFILE"
    acc = _accent(palette)
    pf = font("NotoSans.ttf", 42, "ExtraBold")
    msg = "New reel: tap the profile"
    tw = d.textlength(msg, font=pf)
    px0, py0, ph = PAD, 230, 96
    px1 = px0 + 40 + 44 + 24 + tw + 44
    d.rounded_rectangle([px0, py0, px1, py0 + ph], radius=ph // 2, fill=acc)
    ink = DARK if palette != "vermilion" else INK
    ax, ay = px0 + 40 + 22, py0 + ph // 2
    d.polygon([(ax - 22, ay - 2), (ax + 22, ay - 2), (ax, ay - 26)], fill=ink)
    d.rectangle([ax - 6, ay - 4, ax + 6, ay + 24], fill=ink)
    d.text((ax + 22 + 24, ay), msg, font=pf, fill=ink, anchor="lm")
    _footer(img, d)
    img.save(path, "JPEG", quality=90)
    return path


def _question_text(post):
    q = (post.get("question") or "").strip()
    if q:
        return q.replace("👇", "").replace("Comment", "").strip(" .:-–—") or q
    return "What do you think about this?"


def make(post, stamp, photo=None, tall=None):
    """Write the slides next to the media and return their paths (in order)."""
    pal = post.get("theme") if post.get("theme") in PALETTES else "forest"
    cat = post.get("category", "News")
    date = datetime.now(NPT).strftime("%d %b").upper()
    out, base = [], config.MEDIA / f"{stamp}-s"
    tall = str(tall) if tall else None
    photo = str(photo) if photo and Path(photo).exists() else None
    if photo:
        try:
            out.append(hook(f"{base}0.jpg", photo, post["headline_en"], cat, pal))
        except Exception as e:
            print(f"Hook slide skipped: {e}")
            photo = None
    if not out:   # no photo: the headline opens on a plain title slide
        if tall and not post.get("stat"):
            out.append(tall)   # the poster is already the headline in big type
        else:
            out.append(poster(f"{base}0.jpg", "", post["headline_en"], post.get("headline_ne", ""),
                              label=cat, corner=date, palette=pal))
    if post.get("type") == "digest":
        pairs = [(it[1], "") for it in post.get("items", []) if it[1]][:5]
    else:
        en = [p for p in (post.get("points_en") or []) if p][:3]
        ne = list(post.get("points_ne") or [])
        pairs = [(e, ne[i] if i < len(ne) else "") for i, e in enumerate(en)]
    if post.get("stat") and tall:
        out.append(tall)   # the big number gets its own slide right after the hook
    for i, (en_t, ne_t) in enumerate(pairs, 1):
        label, prog = f"{i}/{len(pairs)} · {cat}", i / (len(pairs) + 1)
        if photo:
            try:
                out.append(point(f"{base}{i}.jpg", photo, en_t, ne_t, label, prog, pal, date))
                continue
            except Exception as e:
                print(f"Photo point slide failed, plain one used: {e}")
        out.append(poster(f"{base}{i}.jpg", "", en_t, ne_t, label=label, corner=date,
                          progress=prog, palette=pal))
    if post.get("type") != "digest":   # the question card replaces the old headline repeat
        out.append(question(f"{base}q.jpg", photo, _question_text(post), pal))
    elif tall and tall not in out:
        out.append(tall)
    return [str(x) for x in out]
