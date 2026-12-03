"""'Poster' look: one big number, one English line, one Nepali line, on dark forest.

Used three ways: the 1080x1350 news card, 1080x1920 Stories, and the cover / big-number
frames of the explainer reels. Layout from top to bottom:
  progress line + vermilion dot · mono label (NO. 014 · TOPIC) · big number (slash in vermilion)
  · English sentence · lighter Nepali line · footer (स avatar, handle, mono timer/date)
"""
import re

from PIL import Image, ImageDraw, ImageFilter

from . import config
from .render import BONE, FOREST, VERMILION, RAQM, font, wrap

INK = (7, 23, 15)       # brand deep dark #07170F, text on light grounds
RED = (255, 74, 43)     # brand vermilion #FF4A2B, "the point"
# Four looks, rotated post by post so the grid alternates (order copied from the mood board)
PALETTES = {   # exact hex from the Sparsha brand book (System board)
    "forest": dict(bg2=(11, 42, 31), glow=(20, 64, 47), ink=(242, 237, 228), muted=(185, 220, 203), track=(68, 90, 80),
                   fill=(242, 237, 228), dot=RED, accent=RED, badge=(242, 237, 228), badge_ink=(11, 42, 31)),
    "bone": dict(bg2=(242, 237, 228), glow=(251, 248, 243), ink=INK, muted=(110, 133, 121), track=(207, 196, 179),
                 fill=INK, dot=RED, accent=RED, badge=(11, 42, 31), badge_ink=(242, 237, 228)),
    "mint": dict(bg2=(185, 220, 203), glow=(231, 243, 236), ink=INK, muted=(59, 122, 97), track=(143, 196, 172),
                 fill=INK, dot=RED, accent=RED, badge=(11, 42, 31), badge_ink=(185, 220, 203)),
    "vermilion": dict(bg2=(255, 74, 43), glow=(255, 112, 86), ink=INK, muted=(122, 26, 8), track=(217, 53, 21),
                      fill=INK, dot=(242, 237, 228), accent=(242, 237, 228), badge=INK, badge_ink=(255, 74, 43)),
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


DEVA = re.compile(r"[\u0900-\u097F]")


def stat_runs(text):
    """Split the stat into runs drawn whole (so Devanagari shapes): (text, is_accent, is_deva)."""
    runs = []
    for ch in text:
        acc, dev = ch in "/%", bool(DEVA.match(ch))
        if ch == " " and runs:
            dev = runs[-1][2]
        if runs and runs[-1][1] == acc and runs[-1][2] == dev and not acc:
            runs[-1][0] += ch
        else:
            runs.append([ch, acc, dev])
    return runs


def stat_fonts(size):
    return font("NotoSans.ttf", size, "ExtraBold"), font("NotoSansDevanagari.ttf", int(size * 0.9), "ExtraBold")


def stat_width(d, text, size):
    lat, dev = stat_fonts(size)
    return sum(d.textlength(t, font=dev if v else lat) for t, a, v in stat_runs(text))


def big_number(d, x, y, text, size, p):
    """Draw the stat; '/' and '%' in the accent colour, Devanagari in its own font. Returns end x."""
    lat, dev = stat_fonts(size)
    base = y + lat.getmetrics()[0]
    for t, acc, isdev in stat_runs(text):
        f = dev if isdev else lat
        d.text((x, base), t, font=f, fill=p["accent"] if acc else p["ink"], anchor="ls")
        x += d.textlength(t, font=f)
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
    k = r * 2 * s / 220   # brand icon geometry is drawn on a 220 px square
    ld.rectangle([59.5 * k, 66.5 * k, 164 * k, 79.3 * k], fill=p["badge_ink"])   # headline run-out
    dr = 12.8 * k
    dx, dy = 176 * k, 72.9 * k
    ld.ellipse([dx - dr, dy - dr, dx + dr, dy + dr], fill=p["dot"])
    lay = lay.resize((lay.width // s, lay.height // s), Image.LANCZOS)
    img.paste(lay, (cx - r, cy - r), lay)


def poster(path, big, line_en, line_ne="", label="", corner="", progress=0.0, size=(1080, 1920),
           palette="forest", means="", source=""):
    """Draw one poster frame and save it (JPEG). `corner` is the mono text bottom-right
    (reel timer like '0:42', or a date). `progress` 0..1 places the dot on the top line.
    With no `big` stat, the English line becomes a large title instead.
    `means` is a short "For you: ..." line under the text (accent bar on the left);
    `source` is credited in small mono text just above the footer."""
    p = PALETTES.get(palette, PALETTES["forest"])
    w, h = size
    tall = h / w > 1.5
    pad = 96 if tall else 84
    img = field(w, h, p)
    d = ImageDraw.Draw(img)
    if palette == "bone":   # thin frame, like the printed card on the mood board
        d.rectangle([18, 18, w - 19, h - 19], outline=p["track"], width=3)

    # progress line + dot
    # Reels/Stories cover the top ~14% (status bar, tabs) and the bottom ~30% (caption, name, audio),
    # and the grid shows only the middle 3:4 slice, so on tall frames all the words sit in between.
    ly = 290 if tall else 70
    d.line([pad, ly, w - pad, ly], fill=p["track"], width=4)
    px = pad + (w - 2 * pad) * max(0.0, min(1.0, progress))
    if progress > 0:
        d.line([pad, ly, px, ly], fill=p["fill"], width=4)
    d.ellipse([px - 9, ly - 9, px + 9, ly + 9], fill=p["dot"])

    # label
    y = ly + (80 if tall else 70)
    if label:
        tracked(d, (pad, y), label.upper(), mono(34 if tall else 28), p["muted"], 3)

    hw = w - pad - (150 if tall else pad)   # tall: clear of the Reels like/comment/share column
    big = (big or "").strip()
    if big:
        bsize = 420 if tall else 300
        while bsize > 120 and stat_width(d, big, bsize) > hw:
            bsize -= 10
        sizes, weight, maxl = ((96, 88, 80, 72, 64, 58, 52, 46) if tall else (78, 72, 66, 60, 54, 48, 44, 40)), "Bold", 4
    else:   # title mode: the headline is the hero
        bsize = 0
        sizes, weight, maxl = ((150, 136, 122, 110, 98, 88, 80, 72, 64, 58) if tall
                                else (124, 112, 100, 90, 80, 72, 64, 58, 52)), "ExtraBold", (6 if tall else 5)

    nf = font("NotoSansDevanagari.ttf", 56 if tall else 48, "SemiBold")
    ne = wrap(d, line_ne, nf, hw)[:2] if (line_ne and RAQM) else []
    mf = font("NotoSans.ttf", 44 if tall else 40, "SemiBold")
    mn = wrap(d, means, mf, hw - 34)[:3] if means else []
    mlh = int(mf.size * 1.3)
    # tall: words end above the bottom UI band; card: above the footer
    foot = int(h * 0.72) - (60 if source else 0) if tall else h - 150 - (60 if source else 0)
    top = y + 60
    rest = (34 + len(ne) * int(nf.size * 1.55) if ne else 0) + (44 + len(mn) * mlh if mn else 0)

    def fit(bs):
        for es in sizes:
            ef = font("NotoSans.ttf", es, weight)
            en = wrap(d, line_en, ef, hw)
            if len(en) <= maxl:
                break
        # never cut the text: at the smallest size every line is kept (a cut sentence reads as a bug)
        lh = int(es * (1.12 if big else 1.06))
        num_h = int(bs * 0.92) + 40 if big else 0
        return ef, en, lh, num_h, num_h + len(en) * lh + rest

    ef, en, lh, num_h, block = fit(bsize)
    while block > foot - top and (bsize > 160 or len(sizes) > 1):   # too tall: shrink stat, then text
        if big and bsize > 160:
            bsize -= 20
        else:
            sizes = sizes[1:]
        ef, en, lh, num_h, block = fit(bsize)
    y = max(top, top + (foot - top - block) // 2 - (0 if tall else 20))

    if big:
        big_number(d, pad - bsize * 0.04, y - bsize * 0.18, big, bsize, p)
        y += num_h
    for ln in en:
        d.text((pad, y), ln, font=ef, fill=p["ink"])
        y += lh
    if ne:
        y += 34
        for ln in ne:
            d.text((pad, y), ln, font=nf, fill=p["muted"])
            y += int(nf.size * 1.55)
    if mn:
        y += 44
        d.rectangle([pad, y + 4, pad + 8, y + len(mn) * mlh - 8], fill=p["dot"])
        for ln in mn:
            d.text((pad + 34, y), ln, font=mf, fill=p["ink"])
            y += mlh

    if source:   # tall: right under the words, so the Reels caption overlay never hides it
        sy = y + 30 if tall else h - 168
        tracked(d, (pad, sy), ("SOURCE · " + source).upper()[:48], mono(28 if tall else 24), p["muted"], 2)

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
