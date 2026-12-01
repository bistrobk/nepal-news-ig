"""Draw the 1080x1350 news card, and turn it into a short Reel video."""
import subprocess
from datetime import datetime, timedelta, timezone

from PIL import Image, ImageDraw, ImageFont, features

from . import config

W, H = 1080, 1350
PAD = 80
RAQM = features.check("raqm")  # needed to shape Devanagari correctly
NPT = timezone(timedelta(hours=5, minutes=45))  # Nepal time, for the date on the card

# Sparsha brand: forest + vermilion + bone (same palette as the explainer reels)
FOREST, FOREST2, BONE, VERMILION = (11, 42, 31), (20, 64, 47), (242, 237, 228), (255, 74, 43)
THEMES = {
    "sparsha": dict(bg=FOREST, bg2=(7, 30, 22), ink=BONE, muted=(150, 176, 162), second=(185, 220, 203),
                    rule=FOREST2, rings=(17, 56, 41), chip=FOREST2, accent=VERMILION),
    "bone": dict(bg=BONE, bg2=(233, 226, 213), ink=FOREST, muted=(92, 112, 101), second=(52, 88, 70),
                 rule=(220, 212, 197), rings=(230, 222, 207), chip=FOREST, accent=(232, 60, 30)),
}
THEMES["navy"], THEMES["light"] = THEMES["sparsha"], THEMES["bone"]  # old names still in saved posts
WM_WORD, WM_HTOP, WM_TH = 1.798, 0.638, 0.094  # wordmark geometry, from the reels

def font(name, size, weight="Bold"):
    f = ImageFont.truetype(str(config.FONTS / name), size,
                           layout_engine=ImageFont.Layout.RAQM if RAQM else ImageFont.Layout.BASIC)
    try:
        f.set_variation_by_name(weight)
    except Exception:
        pass
    return f


def wrap(draw, text, fnt, width):
    """Wrap by measured pixel width (works for Devanagari too)."""
    lines, line = [], ""
    for word in text.split():
        test = f"{line} {word}".strip()
        if draw.textlength(test, font=fnt) <= width:
            line = test
        else:
            if line:
                lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def spaced(draw, xy, text, fnt, fill, track):
    """Draw letter-spaced text, return its width."""
    x, y = xy
    for ch in text:
        draw.text((x, y), ch, font=fnt, fill=fill)
        x += draw.textlength(ch, font=fnt) + track
    return x - track - xy[0]


def rings(img, cx, cy, color, accent, scale=3, k=1.0, width=3):
    """Fingerprint-style broken ellipses ('sparsha' = touch), drawn large then shrunk for smooth edges."""
    layer = Image.new("RGBA", (W * scale, H * scale), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    s = scale
    # (radius, gap start, gap size) in degrees; Pillow angles go clockwise from 3 o'clock
    spec = [(26, 200, 0), (46, 120, 40), (66, 250, 35), (88, 60, 30),
            (110, 170, 45), (132, 300, 30), (156, 20, 40), (180, 220, 35)]
    for r, g0, gap in spec:
        r *= k
        box = [(cx - r) * s, (cy - r * 1.35) * s, (cx + r) * s, (cy + r * 1.35) * s]
        if gap:
            d.arc(box, g0 + gap, g0 + 360, fill=color, width=width * s)
        else:
            d.ellipse(box, outline=color, width=width * s)
    if accent:
        d.ellipse([(cx - 8) * s, (cy - 8) * s, (cx + 8) * s, (cy + 8) * s], fill=accent)
    layer = layer.resize((W, H), Image.LANCZOS)
    img.paste(layer, (0, 0), layer)


def nepali_date():
    """Today's Bikram Sambat date in Devanagari, e.g. '१० मंसिर २०८३'. None if the package is missing."""
    try:
        import nepali_datetime
        bs = nepali_datetime.date.from_datetime_date(datetime.now(NPT).date())
        return bs.strftime("%D %N %K").lstrip("०")
    except Exception:
        return None


def backdrop(t):
    """Brand field: soft vertical gradient plus big faint fingerprint rings off the bottom-right corner."""
    top, bot = t["bg"], t["bg2"]
    grad = Image.new("RGB", (1, H))
    for y in range(H):
        f = y / (H - 1)
        grad.putpixel((0, y), tuple(int(top[i] + (bot[i] - top[i]) * f) for i in range(3)))
    img = grad.resize((W, H))
    rings(img, 930, 1120, t["rings"], None, k=3.4, width=4)
    return img


def wordmark(d, x, y, F, ink, dot):
    """Sparsha wordmark (Devanagari word + headline bar + vermilion dot), as in the reels.
    (x, y) is the top-left; returns the width. Falls back to the Latin name without shaping."""
    if not RAQM:
        f = font("NotoSans.ttf", int(F * 0.62), "ExtraBold")
        w = spaced(d, (x, y + F * 0.12), config.BRAND, f, ink, 4)
        r = F * 0.09
        cx, cy = x + w + r * 2.2, y + F * 0.12 + f.size * 0.62
        d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=dot)
        return w + r * 3.4
    f = ImageFont.truetype(str(config.FONTS / "AnekDevanagari-SemiBold.ttf"), F,
                           layout_engine=ImageFont.Layout.RAQM)
    b = y + F  # baseline
    d.text((x, b), "स्पर्श", font=f, fill=ink, anchor="ls")
    r, ext = 0.085 * F, 0.5
    top = b - WM_HTOP * F
    bx0 = x + 0.30 * F
    full = (WM_WORD + ext - 0.30) * F
    d.rectangle([bx0, top, bx0 + full, top + WM_TH * F], fill=ink)
    cx, cy = bx0 + full + 0.95 * r, top + 0.047 * F
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=dot)
    return cx + r - x


def chip(d, x, y, label, t):
    """Category pill: dark pill, vermilion dot, letter-spaced label. Returns its width."""
    cf = font("NotoSans.ttf", 22, "Bold")
    tw = sum(d.textlength(ch, font=cf) + 4 for ch in label) - 4
    w, h = int(tw + 76), 54
    d.rounded_rectangle([x, y, x + w, y + h], radius=h // 2, fill=t["chip"])
    d.ellipse([x + 22, y + h / 2 - 7, x + 36, y + h / 2 + 7], fill=t["accent"])
    spaced(d, (x + 52, y + 13), label, cf, BONE, 4)
    return w


def header(img, label, t):
    """Top row: wordmark left, BS date right; category chip below. Returns the draw object."""
    d = ImageDraw.Draw(img)
    wordmark(d, PAD, 50, 70, t["ink"], t["accent"])
    bs = nepali_date() if RAQM else None
    if bs:
        df = font("NotoSansDevanagari.ttf", 27, "SemiBold")
    else:  # fallback: English date, Nepal time
        df = font("NotoSans.ttf", 23, "SemiBold")
        bs = datetime.now(NPT).strftime("%-d %b %Y").upper()
    d.text((W - PAD - d.textlength(bs, font=df), 88), bs, font=df, fill=t["second"])
    chip(d, PAD, 190, label.upper(), t)
    return d


def footer(d, left, t):
    d.line([PAD, 1222, W - PAD, 1222], fill=t["rule"], width=2)
    sf = font("NotoSans.ttf", 23, "Regular")
    d.text((PAD, 1250), left, font=sf, fill=t["muted"])
    hf = font("NotoSans.ttf", 27)
    hw = d.textlength(config.HANDLE, font=hf)
    d.text((W - PAD - hw, 1247), config.HANDLE, font=hf, fill=t["ink"])
    cx, cy = W - PAD - hw - 20, 1265
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=t["accent"])


def card(post, path, theme=None):
    t = THEMES.get(theme or config.THEME, THEMES["sparsha"])
    img = backdrop(t)
    d = header(img, post["category"], t)

    # headline: biggest size that fits in 4 lines, full width
    hw = W - 2 * PAD
    for size in (96, 88, 80, 72, 64, 58):
        hf = font("NotoSans.ttf", size, "ExtraBold")
        lines = wrap(d, post["headline_en"], hf, hw)
        if len(lines) <= 4:
            break
    lines = lines[:4]
    y = 292
    for ln in lines:
        d.text((PAD, y), ln, font=hf, fill=t["ink"])
        y += int(size * 1.08)
    y += 26
    d.rectangle([PAD, y, PAD + 96, y + 8], fill=t["accent"])  # brand bar
    y += 34

    # Nepali headline under the bar (needs shaping)
    ne = post.get("headline_ne", "") if RAQM else ""
    if ne:
        nf = font("NotoSansDevanagari.ttf", 44, "Bold")
        for ln in wrap(d, ne, nf, hw)[:2]:
            d.text((PAD, y), ln, font=nf, fill=t["second"])
            y += 62
    head_end = y

    # points
    pf = font("NotoSans.ttf", 32, "Regular")
    blocks = [wrap(d, p, pf, hw - 44)[:2] for p in post["points_en"][:3]]
    lh, gap = 44, 22
    y = head_end + 44
    for b in blocks:
        if y + len(b) * lh > 1185:
            break
        cy = y + 23
        d.ellipse([PAD + 2, cy - 7, PAD + 16, cy + 7], fill=t["accent"])
        for ln in b:
            d.text((PAD + 44, y), ln, font=pf, fill=t["ink"])
            y += lh
        y += gap

    footer(d, f"Source: {post['story']['source']}", t)
    img.save(path, "JPEG", quality=92)
    return path


def digest_card(items, path, sources, theme="sparsha"):
    """Evening summary: big title, then up to 6 numbered stories (category, line)."""
    t = THEMES.get(theme, THEMES["sparsha"])
    img = backdrop(t)
    d = header(img, "Daily summary", t)
    tf = font("NotoSans.ttf", 84, "ExtraBold")
    d.text((PAD, 288), "Today in Nepal", font=tf, fill=t["ink"])
    y = 392
    if RAQM:
        d.text((PAD, y), "आजको नेपाल", font=font("NotoSansDevanagari.ttf", 50, "Bold"), fill=t["second"])
        y += 76
    d.rectangle([PAD, y + 8, PAD + 96, y + 16], fill=t["accent"])
    y += 52

    nf = font("NotoSans.ttf", 40, "ExtraBold")
    cf = font("NotoSans.ttf", 19)
    lf = font("NotoSans.ttf", 30, "SemiBold")
    nef = font("NotoSansDevanagari.ttf", 26, "Medium")
    for n, item in enumerate(items[:6], 1):
        cat, line = item[0], item[1]
        ne = item[2] if len(item) > 2 and RAQM else ""  # Devanagari needs shaping
        lines = wrap(d, line, lf, W - 2 * PAD - 84)[:2]
        ne_lines = wrap(d, ne, nef, W - 2 * PAD - 84)[:1] if ne else []
        if y + 28 + len(lines) * 38 + len(ne_lines) * 36 > 1200:
            break
        if n > 1:
            d.line([PAD + 84, y - 12, W - PAD, y - 12], fill=t["rule"], width=1)
        d.text((PAD, y + 4), f"{n:02d}", font=nf, fill=t["accent"])
        spaced(d, (PAD + 84, y), cat.upper(), cf, t["muted"], 3)
        yy = y + 28
        for ln in lines:
            d.text((PAD + 84, yy), ln, font=lf, fill=t["ink"])
            yy += 38
        for ln in ne_lines:
            d.text((PAD + 84, yy - 2), ln, font=nef, fill=t["second"])
            yy += 36
        y = yy + 26

    footer(d, f"From {sources} sources", t)
    img.save(path, "JPEG", quality=92)
    return path


def reel(card_path, out_path, seconds=10):
    """Slow zoom on the card, 1080x1920 with blurred fill, silent audio track."""
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    frames = seconds * 30
    vf = (
        "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:5,"
        "eq=brightness=-0.15[bg];"
        f"[0:v]scale=1080:-2,zoompan=z='min(zoom+0.0006,1.08)':d={frames}:"
        "x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':s=1080x1350:fps=30[fg];"
        "[bg][fg]overlay=(W-w)/2:(H-h)/2,scale=out_range=tv,format=yuv420p[v]"
    )
    cmd = [ff, "-y", "-loop", "1", "-i", str(card_path),
           "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
           "-filter_complex", vf, "-map", "[v]", "-map", "1:a",
           "-t", str(seconds), "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
           "-profile:v", "high", "-pix_fmt", "yuv420p", "-color_range", "tv", "-c:a", "aac", "-b:a", "128k",
           "-shortest", "-movflags", "+faststart", str(out_path)]
    subprocess.run(cmd, check=True, capture_output=True)
    return out_path
