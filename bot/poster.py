"""'Poster' look: one big number, one English line, one Nepali line, on dark forest.

Used three ways: the 1080x1350 news card, 1080x1920 Stories, and the cover / big-number
frames of the explainer reels. Layout from top to bottom:
  progress line + vermilion dot · mono label (NO. 014 · TOPIC) · big number (slash in vermilion)
  · English sentence · lighter Nepali line · footer (स avatar, handle, mono timer/date)
"""
from PIL import Image, ImageDraw, ImageFilter

from . import config
from .render import BONE, FOREST, VERMILION, RAQM, font, wrap

INK = (21, 41, 33)      # dark forest text on the light themes
RED = (236, 92, 60)     # vermilion as printed on light paper
# Four looks, rotated post by post so the grid alternates (order copied from the mood board)
PALETTES = {
    "forest": dict(bg2=(6, 24, 17), glow=(24, 72, 52), ink=BONE, muted=(150, 176, 162), track=(52, 84, 70),
                   fill=BONE, dot=VERMILION, accent=VERMILION, badge=BONE, badge_ink=FOREST),
    "bone": dict(bg2=(236, 230, 221), glow=(248, 245, 240), ink=INK, muted=(112, 122, 114), track=(214, 206, 194),
                 fill=INK, dot=RED, accent=RED, badge=INK, badge_ink=BONE),
    "mint": dict(bg2=(186, 214, 199), glow=(214, 234, 223), ink=INK, muted=(80, 108, 94), track=(160, 192, 176),
                 fill=INK, dot=RED, accent=RED, badge=INK, badge_ink=(194, 220, 206)),
    "vermilion": dict(bg2=(230, 84, 54), glow=(246, 116, 84), ink=INK, muted=(105, 36, 20), track=(204, 70, 44),
                      fill=INK, dot=BONE, accent=BONE, badge=INK, badge_ink=RED),
}
ROTATION = ("forest", "bone", "mint", "bone", "vermilion", "forest", "mint", "forest", "bone")


def palette_for(n):
    """Palette for the n-th post (0-based)."""
    return ROTATION[n % len(ROTATION)]


def mono(size):
    return font("DejaVuSansMono.ttf", size)


def tracked(d, xy, text, fnt, fill, track):
    x, y = xy
    for ch in text:
        d.text((x, y), ch, font=fnt, fill=fill)
        x += d.textlength(ch, font=fnt) + track
    return x - track - xy[0]


def field(w, h, p):
    """Flat colour with a soft radial glow up top."""
    img = Image.new("RGB", (w, h), p["bg2"])
    g = Image.new("L", (w // 8, h // 8), 0)
    gd = ImageDraw.Draw(g)
    cx, cy, r = g.width * 0.62, g.height * 0.30, g.width * 0.75
    for i in range(40, 0, -1):
        rr = r * i / 40
        gd.ellipse([cx - rr, cy - rr * 0.9, cx + rr, cy + rr * 0.9], fill=int(255 * (1 - i / 40) ** 1.4))
    g = g.resize((w, h), Image.BICUBIC).filter(ImageFilter.GaussianBlur(40))
    img.paste(Image.new("RGB", (w, h), p["glow"]), (0, 0), g)
    return img


def big_number(d, x, y, text, fnt, p):
    """Draw the stat; '/' and '%' in the accent colour. Returns width."""
    for ch in text:
        d.text((x, y), ch, font=fnt, fill=p["accent"] if ch in "/%" else p["ink"])
        x += d.textlength(ch, font=fnt)
    return x


def avatar(img, cx, cy, r, p):
    """Round bone badge with स and a vermilion dot (drawn 3x, then shrunk)."""
    s = 3
    lay = Image.new("RGBA", (r * 2 * s + 6 * s, r * 2 * s + 6 * s), (0, 0, 0, 0))
    ld = ImageDraw.Draw(lay)
    ld.ellipse([0, 0, r * 2 * s, r * 2 * s], fill=p["badge"])
    if RAQM:
        f = font("AnekDevanagari-SemiBold.ttf", int(r * 1.25 * s))
        ld.text((r * s, r * s * 1.02), "स", font=f, fill=p["badge_ink"], anchor="mm")
    dr = r * 0.26 * s
    dx, dy = r * s * 1.62, r * s * 0.38
    ld.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=p["dot"])
    lay = lay.resize((lay.width // s, lay.height // s), Image.LANCZOS)
    img.paste(lay, (cx - r, cy - r), lay)


def poster(path, big, line_en, line_ne="", label="", corner="", progress=0.0, size=(1080, 1920),
           palette="forest"):
    """Draw one poster frame and save it (JPEG). `corner` is the mono text bottom-right
    (reel timer like '0:42', or a date). `progress` 0..1 places the dot on the top line.
    With no `big` stat, the English line becomes a large title instead."""
    p = PALETTES.get(palette, PALETTES["forest"])
    w, h = size
    tall = h / w > 1.5
    pad = 96 if tall else 84
    img = field(w, h, p)
    d = ImageDraw.Draw(img)
    if palette == "bone":   # thin frame, like the printed card on the mood board
        d.rectangle([18, 18, w - 19, h - 19], outline=p["track"], width=3)

    # progress line + dot
    ly = 110 if tall else 70
    d.line([pad, ly, w - pad, ly], fill=p["track"], width=4)
    px = pad + (w - 2 * pad) * max(0.0, min(1.0, progress))
    if progress > 0:
        d.line([pad, ly, px, ly], fill=p["fill"], width=4)
    d.ellipse([px - 9, ly - 9, px + 9, ly + 9], fill=p["dot"])

    # label
    y = ly + (110 if tall else 70)
    if label:
        tracked(d, (pad, y), label.upper(), mono(30 if tall else 27), p["muted"], 3)

    hw = w - 2 * pad
    big = (big or "").strip()
    if big:
        bsize = 420 if tall else 300
        bf = font("NotoSans.ttf", bsize, "ExtraBold")
        while bsize > 120 and d.textlength(big, font=bf) > hw:
            bsize -= 10
            bf = font("NotoSans.ttf", bsize, "ExtraBold")
        sizes, weight, maxl = ((96, 88, 80, 72, 64, 58) if tall else (78, 72, 66, 60, 54, 48)), "Bold", 4
    else:   # title mode: the headline is the hero
        bsize = 0
        sizes, weight, maxl = ((150, 136, 122, 110, 98, 88) if tall else (124, 112, 100, 90, 80, 72)), "ExtraBold", 5

    for es in sizes:
        ef = font("NotoSans.ttf", es, weight)
        en = wrap(d, line_en, ef, hw)
        if len(en) <= maxl:
            break
    en = en[:maxl]
    lh = int(es * (1.12 if big else 1.06))
    nf = font("NotoSansDevanagari.ttf", 54 if tall else 46, "Regular")
    ne = wrap(d, line_ne, nf, hw)[:2] if (line_ne and RAQM) else []

    num_h = int(bsize * 0.92) + 40 if big else 0
    block = num_h + len(en) * lh + (34 + len(ne) * int(nf.size * 1.55) if ne else 0)
    foot = h - (190 if tall else 150)
    top = y + 60
    y = max(top, top + (foot - top - block) // 2 - (60 if tall else 20))

    if big:
        big_number(d, pad - bsize * 0.04, y - bsize * 0.18, big, bf, p)
        y += num_h
    for ln in en:
        d.text((pad, y), ln, font=ef, fill=p["ink"])
        y += lh
    if ne:
        y += 34
        for ln in ne:
            d.text((pad, y), ln, font=nf, fill=p["muted"])
            y += int(nf.size * 1.55)

    # footer
    fy = h - (120 if tall else 95)
    r = 34 if tall else 30
    avatar(img, pad + r, fy, r, p)
    hf = font("NotoSans.ttf", 34 if tall else 30, "SemiBold")
    d.text((pad + 2 * r + 22, fy), config.HANDLE, font=hf, fill=p["ink"], anchor="lm")
    if corner:
        cf = mono(32 if tall else 28)
        d.text((w - pad, fy), corner, font=cf, fill=p["muted"], anchor="rm")

    img.save(path, "JPEG", quality=92)
    return path
