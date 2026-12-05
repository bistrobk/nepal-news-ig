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
    """Brand field: soft vertical gradient (plain, no rings)."""
    top, bot = t["bg"], t["bg2"]
    grad = Image.new("RGB", (1, H))
    for y in range(H):
        f = y / (H - 1)
        grad.putpixel((0, y), tuple(int(top[i] + (bot[i] - top[i]) * f) for i in range(3)))
    img = grad.resize((W, H))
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
    cf = font("NotoSans.ttf", 24, "Bold")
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
    sf = font("NotoSans.ttf", 27, "Regular")
    d.text((PAD, 1246), left, font=sf, fill=t["muted"])
    hf = font("NotoSans.ttf", 27)
    hw = d.textlength(config.HANDLE, font=hf)
    d.text((W - PAD - hw, 1247), config.HANDLE, font=hf, fill=t["ink"])
    cx, cy = W - PAD - hw - 20, 1265
    d.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=t["accent"])


def photo_band(img, photo, top, t):
    """Story photo from `top` to the bottom edge: cover-cropped, tinted toward forest,
    fading in from the background at the top and sinking dark behind the footer."""
    try:
        src = Image.open(photo).convert("RGB")
    except Exception:
        return False
    ph = H - top
    sw, sh = src.size
    s = max(W / sw, ph / sh)
    src = src.resize((max(W, int(sw * s + 0.5)), max(ph, int(sh * s + 0.5))), Image.LANCZOS)
    x0, y0 = (src.width - W) // 2, int((src.height - ph) * 0.4)
    band = src.crop((x0, y0, x0 + W, y0 + ph))
    band = Image.blend(band, Image.new("RGB", band.size, t["bg2"]), 0.22)
    mask = Image.new("L", (1, ph))
    fade = min(200, ph // 2)
    for y in range(ph):
        mask.putpixel((0, y), int(255 * min(1.0, y / fade) ** 1.6))
    img.paste(band, (0, top), mask.resize((W, ph)))
    # dark floor so the footer and hint stay readable
    floor = 330
    shade = Image.new("L", (1, floor))
    for y in range(floor):
        shade.putpixel((0, y), int(238 * (y / floor) ** 1.8))
    img.paste(Image.new("RGB", (W, floor), t["bg2"]), (0, H - floor), shade.resize((W, floor)))
    return True


def card(post, path, theme=None, photo=None):
    t = THEMES.get(theme or config.THEME, THEMES["sparsha"])
    img = backdrop(t)
    d = header(img, post["category"], t)
    hw = W - 2 * PAD
    TOP, LIMIT = 292, 1150  # content runs from TOP down to LIMIT (hint + footer below)
    PHOTO_MIN = 420         # photo needs at least this much height at the bottom

    ne = post.get("headline_ne", "") if RAQM else ""
    nf = font("NotoSansDevanagari.ttf", 52, "Bold")
    ne_lines = wrap(d, ne, nf, hw)[:2] if ne else []
    stat = (post.get("stat") or "").strip()[:12]
    stat_label = (post.get("stat_label") or "").strip()
    sf = font("NotoSans.ttf", 150, "ExtraBold")
    lf = font("NotoSans.ttf", 32, "SemiBold")
    pf = font("NotoSans.ttf", 34, "Regular")
    blocks = [wrap(d, p, pf, hw - 40)[:2] for p in post["points_en"][:3]]
    LH, PGAP = 48, 26

    def stat_layout():
        if not stat:
            return 0, [], 0
        sw = d.textlength(stat, font=sf)
        room = hw - sw - 36
        side = wrap(d, stat_label, lf, room) if room > 260 else []
        if stat_label and side and len(side) <= 3:
            return 160, side, sw + 36   # label beside the number
        below = wrap(d, stat_label, lf, hw)[:2] if stat_label else []
        return 160 + len(below) * 42, below, 0

    st_h, st_lines, st_dx = stat_layout()

    def height(size, nlines, nblocks):
        h = nlines * int(size * 1.06) + 26 + 8 + 34 + len(ne_lines) * 72
        if stat:
            h += 30 + st_h
        if nblocks:
            h += 44 + sum(len(b) * LH + PGAP for b in blocks[:nblocks]) - PGAP
        return h

    # pick the biggest headline that fits; with a photo, keep room for it (drop a point, then the photo, if tight)
    sizes = (128, 116, 106, 96, 88, 80, 72, 64, 58)
    plan = None
    # a photo is only worth it if the headline stays big
    for use_photo, nb, min_size in ((bool(photo), 3, 88), (bool(photo), 2, 80), (False, 3, 0)):
        limit = (H - PHOTO_MIN - 40) if use_photo else LIMIT
        for size in (z for z in sizes if z >= min_size):
            hf = font("NotoSans.ttf", size, "ExtraBold")
            lines = wrap(d, post["headline_en"], hf, hw)
            if len(lines) <= 4 and TOP + height(size, len(lines), nb) <= limit:
                plan = (use_photo, nb, size, hf, lines)
                break
        if plan:
            break
    if not plan:  # very long text: smallest size, cut to fit
        hf = font("NotoSans.ttf", 58, "ExtraBold")
        plan = (False, 2, 58, hf, wrap(d, post["headline_en"], hf, hw)[:4])
    use_photo, nb, size, hf, lines = plan

    # spare room (no photo): spread it between the blocks so the card is full, not top-heavy
    spare = LIMIT - TOP - height(size, len(lines), nb) if not use_photo else 0
    gap = min(70, max(0, spare) // 4)
    y = TOP + (min(40, max(0, spare - 3 * gap)) if not use_photo else 0)

    content_end_guess = TOP + height(size, len(lines), nb)
    if use_photo and not photo_band(img, photo, content_end_guess - 60, t):
        use_photo = False
    d = ImageDraw.Draw(img)

    for ln in lines:
        d.text((PAD, y), ln, font=hf, fill=t["ink"])
        y += int(size * 1.06)
    y += 26
    d.rectangle([PAD, y, PAD + 110, y + 8], fill=t["accent"])  # brand bar
    y += 34
    for ln in ne_lines:
        d.text((PAD, y), ln, font=nf, fill=t["ink"])
        y += 72

    if stat:
        y += 30 + gap
        d.text((PAD, y - 20), stat, font=sf, fill=t["accent"])
        if st_dx:  # label beside, centred on the number
            ly = y + 92 - len(st_lines) * 21
            for ln in st_lines:
                d.text((PAD + st_dx, ly), ln, font=lf, fill=t["second"])
                ly += 42
            y += st_h
        else:
            y += 160
            for ln in st_lines:
                d.text((PAD, y), ln, font=lf, fill=t["second"])
                y += 42

    if nb:
        y += 44 + gap
        for b in blocks[:nb]:
            d.rectangle([PAD, y + 8, PAD + 6, y + len(b) * LH - 8], fill=t["accent"])  # vermilion bar
            for ln in b:
                d.text((PAD + 40, y), ln, font=pf, fill=t["ink"])
                y += LH
            y += PGAP

    # hint that the full story is in the caption
    hf2 = font("NotoSans.ttf", 24, "SemiBold")
    hint = "More in caption"
    hx = W - PAD - 26 - d.textlength(hint, font=hf2)
    d.text((hx, 1170), hint, font=hf2, fill=t["ink"] if use_photo else t["muted"])
    ax, ay = W - PAD - 9, 1186
    d.line([ax, ay - 12, ax, ay + 8], fill=t["accent"], width=4)
    d.polygon([(ax - 9, ay + 2), (ax + 9, ay + 2), (ax, ay + 13)], fill=t["accent"])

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


def week_slides(items, paths, dates, theme="sparsha"):
    """Sunday 'Week in Nepal' carousel: cover with story 1 as the hook, one slide per story,
    and a closing follow slide. items: (category, line_en, line_ne, source). paths: len(items)+2."""
    t = THEMES.get(theme, THEMES["sparsha"])

    # cover: one story as the hook in big type (a 5-line list at 30 px was unreadable in the feed),
    # the others named by topic, and a swipe cue
    img = backdrop(t)
    d = header(img, "Week in Nepal", t)
    d.text((PAD, 272), dates, font=font("NotoSans.ttf", 32, "SemiBold"), fill=t["muted"])
    y = 340
    d.rectangle([PAD, y, PAD + 96, y + 8], fill=t["accent"])
    y += 44
    spaced(d, (PAD, y), f"STORY 1 OF {len(items)} · {items[0][0].upper()}", font("NotoSans.ttf", 28, "Bold"),
           t["second"], 3)
    y += 62
    for size in (92, 84, 76, 68, 60):
        hf = font("NotoSans.ttf", size, "ExtraBold")
        hl = wrap(d, items[0][1], hf, W - 2 * PAD)
        if len(hl) <= 4:
            break
    for ln in hl:
        d.text((PAD, y), ln, font=hf, fill=t["ink"])
        y += int(size * 1.1)
    rest = [it[0] for it in items[1:]]
    if rest:
        y += 40
        of = font("NotoSans.ttf", 36, "SemiBold")
        for ln in wrap(d, f"Also: {' · '.join(rest)}", of, W - 2 * PAD)[:2]:
            d.text((PAD, y), ln, font=of, fill=t["muted"])
            y += 52
    sf = font("NotoSans.ttf", 46, "ExtraBold")
    msg = f"Swipe for all {len(items)}"
    sy = max(y + 50, 1090)
    d.text((PAD, sy), msg, font=sf, fill=t["accent"])
    ax, ay = PAD + d.textlength(msg, font=sf) + 30, sy + 34   # drawn arrow right (no glyph)
    d.polygon([(ax, ay - 18), (ax + 30, ay), (ax, ay + 18), (ax + 7, ay)], fill=t["accent"])
    footer(d, "Every Sunday: the week in 5 stories", t)
    img.save(paths[0], "JPEG", quality=92)

    # one slide per story
    for n, item in enumerate(items, 1):
        cat, en = item[0], item[1]
        ne = item[2] if len(item) > 2 and RAQM else ""
        src = item[3] if len(item) > 3 else ""
        img = backdrop(t)
        d = header(img, cat, t)
        nf2 = font("NotoSans.ttf", 150, "ExtraBold")
        d.text((PAD, 280), f"{n:02d}", font=nf2, fill=t["accent"])
        d.text((PAD + d.textlength(f"{n:02d}", font=nf2) + 24, 384), f"of {len(items):02d} · Week in Nepal",
               font=font("NotoSans.ttf", 32, "SemiBold"), fill=t["muted"])
        y = 480
        bf = font("NotoSans.ttf", 76, "ExtraBold")
        for ln in wrap(d, en, bf, W - 2 * PAD)[:5]:
            d.text((PAD, y), ln, font=bf, fill=t["ink"])
            y += 92
        if ne:
            y += 24
            d.rectangle([PAD, y, PAD + 96, y + 8], fill=t["accent"])
            y += 40
            nbf = font("NotoSansDevanagari.ttf", 46, "Bold")
            for ln in wrap(d, ne, nbf, W - 2 * PAD)[:3]:
                d.text((PAD, y), ln, font=nbf, fill=t["second"])
                y += 70
        footer(d, f"Source: {src}" if src else f"{n} of {len(items)}", t)
        img.save(paths[n], "JPEG", quality=92)

    # follow slide
    img = backdrop(t)
    d = header(img, "Follow", t)
    bf = font("NotoSans.ttf", 76, "ExtraBold")
    y = 340
    for ln in ["Nepal's news,", "in 2 minutes", "a day."]:
        d.text((PAD, y), ln, font=bf, fill=t["ink"])
        y += 92
    y += 30
    d.rectangle([PAD, y, PAD + 96, y + 8], fill=t["accent"])
    y += 50
    d.text((PAD, y), "Follow @sparsha_np", font=font("NotoSans.ttf", 52, "ExtraBold"), fill=t["accent"])
    y += 90
    sf = font("NotoSans.ttf", 34, "SemiBold")
    for ln in wrap(d, "Save this post. Send it to someone who missed this week's news.", sf, W - 2 * PAD):
        d.text((PAD, y), ln, font=sf, fill=t["muted"])
        y += 48
    if RAQM:
        y += 20
        d.text((PAD, y), "हरेक दिन नेपालका मुख्य खबर", font=font("NotoSansDevanagari.ttf", 40, "Bold"), fill=t["second"])
    footer(d, "Every Sunday: Week in Nepal", t)
    img.save(paths[-1], "JPEG", quality=92)
    return paths


def reel(card_path, out_path, seconds=10, mood=None, tall=False):
    """A still, held (no zoom), as a 1080x1920 Reel. A 4:5 card sits on a blurred fill;
    `tall` stills (already 1080x1920) fill the frame. With `mood`, a made-to-measure
    music track (bot.music) plays under it, so every post can go out as a Reel with sound."""
    import tempfile
    from pathlib import Path
    import imageio_ffmpeg
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    if tall:
        vf = "[0:v]scale=1080:1920,fps=30,scale=out_range=tv,format=yuv420p[v]"
    else:
        vf = (
            "[0:v]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=30:5,"
            "eq=brightness=-0.15[bg];"
            "[0:v]scale=1080:1350,fps=30[fg];"
            "[bg][fg]overlay=(W-w)/2:(H-h)/2,scale=out_range=tv,format=yuv420p[v]"
        )
    with tempfile.TemporaryDirectory() as tmp:
        if mood:
            from . import music
            wav = Path(tmp) / "music.wav"
            music.make(wav, seconds, mood)
            audio = ["-i", str(wav)]
            af = ["-af", f"afade=t=in:d=0.4,afade=t=out:st={seconds - 1.2}:d=1.2"]
        else:
            audio = ["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
            af = []
        cmd = [ff, "-y", "-loop", "1", "-i", str(card_path), *audio,
               "-filter_complex", vf, "-map", "[v]", "-map", "1:a", *af,
               "-t", str(seconds), "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
               "-profile:v", "high", "-pix_fmt", "yuv420p", "-color_range", "tv",
               "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
               "-shortest", "-movflags", "+faststart", str(out_path)]
        subprocess.run(cmd, check=True, capture_output=True)
    return out_path


def slideshow(slides, out_path, seconds=None, mood="serious", each=2.4, fade=0.35):
    """Several 1080x1920 stills as one Reel: each held still (no zoom), quick cross-fades, and a
    music track (bot.music), no sound effects. Returns the path."""
    import tempfile
    from pathlib import Path
    import imageio_ffmpeg
    from . import music
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    n = len(slides)
    if seconds:
        each = (seconds + fade * (n - 1)) / n
    seconds = round(each * n - fade * (n - 1), 2)
    inputs, chains, k = [], [], 0
    for i, s in enumerate(slides):
        stem = str(s)[:-4]
        bg, fg = Path(f"{stem}-bg.jpg"), Path(f"{stem}-fg.png")
        if bg.exists() and fg.exists():   # animated words: text rises and fades in over the still photo
            inputs += ["-loop", "1", "-t", f"{each:.3f}", "-i", str(bg),
                       "-loop", "1", "-t", f"{each:.3f}", "-i", str(fg)]
            chains.append(f"[{k}:v]scale=1080:1920,fps=30,trim=duration={each:.3f},setpts=PTS-STARTPTS[b{i}]")
            chains.append(f"[{k + 1}:v]format=rgba,fps=30,trim=duration={each:.3f},setpts=PTS-STARTPTS,"
                          f"fade=t=in:st=0.2:d=0.45:alpha=1[f{i}]")
            chains.append(f"[b{i}][f{i}]overlay=x=0:y='if(lt(t,0.2),50,max(0,50*(1-(t-0.2)/0.45)))':"
                          f"eval=frame,format=yuv420p[s{i}]")
            k += 2
        else:
            inputs += ["-loop", "1", "-t", f"{each:.3f}", "-i", str(s)]
            chains.append(f"[{k}:v]scale=1080:1920,fps=30,trim=duration={each:.3f},setpts=PTS-STARTPTS,"
                          f"format=yuv420p[s{i}]")
            k += 1
    last, cuts = "s0", []
    for i in range(1, n):
        off = round(i * (each - fade), 3)
        cuts.append(off)
        chains.append(f"[{last}][s{i}]xfade=transition=fade:duration={fade}:offset={off}[x{i}]")
        last = f"x{i}"
    chains.append(f"[{last}]scale=out_range=tv,format=yuv420p[v]")
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "music.wav"
        music.make(wav, seconds, mood, hits=())
        cmd = [ff, "-y", *inputs, "-i", str(wav), "-filter_complex", ";".join(chains),
               "-map", "[v]", "-map", f"{k}:a",
               "-af", f"afade=t=in:d=0.3,afade=t=out:st={seconds - 1.2}:d=1.2",
               "-t", str(seconds), "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
               "-profile:v", "high", "-pix_fmt", "yuv420p", "-color_range", "tv",
               "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
               "-movflags", "+faststart", str(out_path)]
        subprocess.run(cmd, check=True, capture_output=True)
    return out_path


# ---- calm slideshow reel (docs/reels-playbook.md, owner feedback 4 Dec 2026: "too fast") ----
CALM_MIN, CALM_MAX = 4.0, 6.0     # seconds each slide holds (before the cross-fade)
CALM_FADE = 0.7                   # cross-fade between slides
CALM_TOTAL = (20.0, 45.0)         # aim for this reel length; over the top, stories are cut
ZOOM_PHOTO, ZOOM_CARD = 0.04, 0.02   # Ken Burns push-in over one slide (rule: at most 5%)
CARD_ANCHOR_Y = 825 / 1920        # cards zoom about the middle of the safe band: words stay inside it


def calm_hold(words, nepali=False):
    """Seconds a slide holds: time to read it at a calm pace, 4-6 s.
    2.5 s to take in the picture, then ~4.5 English words a second, +0.6 s for a Nepali line."""
    return round(min(CALM_MAX, max(CALM_MIN, 2.5 + words / 4.5 + (0.6 if nepali else 0.0))), 2)


def calm_total(durs, fade=CALM_FADE):
    return round(sum(durs) - fade * (len(durs) - 1), 2)


def calm_fit(durs, min_secs=0.0, fade=CALM_FADE):
    """Stretch the holds so the reel lasts at least min_secs (the voice) and about CALM_TOTAL[0].
    Holds stay <= CALM_MAX unless a voice needs more room: the slides stretch, the voice is never
    sped up."""
    durs = list(durs)
    short = max(CALM_TOTAL[0], min_secs) - calm_total(durs, fade)
    room = sum(CALM_MAX - d for d in durs)
    if short > 0 and room > 0:   # fill up towards 6 s a slide
        k = min(1.0, short / room)
        durs = [round(d + (CALM_MAX - d) * k, 2) for d in durs]
    short = min_secs - calm_total(durs, fade)
    if short > 0:   # only a long voice takes a slide past 6 s
        durs = [round(d + short / len(durs) + 0.005, 2) for d in durs]
    return durs


def slideshow_calm(slides, out_path, durs, mood="serious", fade=CALM_FADE):
    """Stills as a slow photo-slideshow Reel: each slide holds durs[i] seconds with a slow push-in
    (photo backgrounds ZOOM_PHOTO, flat cards ZOOM_CARD, so the words stay in the safe band), soft
    cross-fades and the music track. Slide 0 is at full strength from frame 0 (zoom starts at 1.0).
    Photo slides with -bg/-fg layers: only the photo moves, the words sit still and fade in."""
    import tempfile
    from pathlib import Path
    import imageio_ffmpeg
    from . import music
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    n = len(slides)
    seconds = calm_total(durs, fade)
    inputs, chains, k = [], [], 0

    def push(idx, z, dur, anchor_y, tag):
        # perspective (cubic, sub-pixel) instead of zoompan: zoompan rounds the crop to whole
        # pixels and the words wobble. Zoom 1 -> 1+z about (W/2, anchor_y*H); `in` = frame number.
        n = int(round(dur * 30))
        sh = f"(1-1/(1+{z}*in/{n}))"
        ax, ay = 540, round(anchor_y * 1920, 1)
        x0, x1 = f"{ax}*{sh}", f"W-{1080 - ax}*{sh}"
        y0, y2 = f"{ay}*{sh}", f"H-{1920 - ay}*{sh}"
        return (f"[{idx}:v]scale=1080:1920,setsar=1,perspective=x0='{x0}':y0='{y0}':x1='{x1}':y1='{y0}'"
                f":x2='{x0}':y2='{y2}':x3='{x1}':y3='{y2}':interpolation=cubic:eval=frame,"
                f"trim=duration={dur:.3f},setpts=PTS-STARTPTS[{tag}]")

    for i, s in enumerate(slides):
        durs_i = durs[i]
        stem = str(s)[:-4]
        bg, fg = Path(f"{stem}-bg.jpg"), Path(f"{stem}-fg.png")
        if bg.exists() and fg.exists():
            inputs += ["-loop", "1", "-framerate", "30", "-t", f"{durs_i:.3f}", "-i", str(bg),
                       "-loop", "1", "-framerate", "30", "-t", f"{durs_i:.3f}", "-i", str(fg)]
            chains.append(push(k, ZOOM_PHOTO, durs_i, 0.5, f"b{i}"))
            if i == 0:
                chains.append(f"[{k + 1}:v]format=rgba,fps=30,trim=duration={durs_i:.3f},setpts=PTS-STARTPTS[f{i}]")
                chains.append(f"[b{i}][f{i}]overlay=0:0,format=yuv420p[s{i}]")
            else:   # words rise 24 px and fade in, gently, once the cross-fade is half done
                chains.append(f"[{k + 1}:v]format=rgba,fps=30,trim=duration={durs_i:.3f},setpts=PTS-STARTPTS,"
                              f"fade=t=in:st=0.3:d=0.6:alpha=1[f{i}]")
                chains.append(f"[b{i}][f{i}]overlay=x=0:y='if(lt(t,0.3),24,max(0,24*(1-(t-0.3)/0.6)))':"
                              f"eval=frame,format=yuv420p[s{i}]")
            k += 2
        else:
            inputs += ["-loop", "1", "-framerate", "30", "-t", f"{durs_i:.3f}", "-i", str(s)]
            chains.append(push(k, ZOOM_CARD, durs_i, CARD_ANCHOR_Y, f"z{i}"))
            chains.append(f"[z{i}]format=yuv420p[s{i}]")
            k += 1
    last, t = "s0", 0.0
    for i in range(1, n):
        t += durs[i - 1] - fade
        chains.append(f"[{last}][s{i}]xfade=transition=fade:duration={fade}:offset={t:.3f}[x{i}]")
        last = f"x{i}"
    chains.append(f"[{last}]scale=out_range=tv,format=yuv420p[v]")
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "music.wav"
        music.make(wav, seconds, mood, hits=())
        cmd = [ff, "-y", *inputs, "-i", str(wav), "-filter_complex", ";".join(chains),
               "-map", "[v]", "-map", f"{k}:a",
               "-af", f"afade=t=in:d=0.3,afade=t=out:st={seconds - 1.5}:d=1.5",
               "-t", str(seconds), "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
               "-profile:v", "high", "-pix_fmt", "yuv420p", "-color_range", "tv",
               "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
               "-movflags", "+faststart", str(out_path)]
        subprocess.run(cmd, check=True, capture_output=True)
    return out_path


# ---- calm slideshow v2 (owner feedback 4 Dec 2026 on v1: "bland"): layered slides from bot/cards.py
LINE_IN, LINE_RISE = 0.3, 26      # each line fades in and rises this many px over LINE_IN seconds
SFX_GAIN = 0.22                   # cut sounds sit well under the music (about -13 dB)


def slide_starts(durs, fade=CALM_FADE):
    """Second each slide starts (its cross-fade in begins)."""
    out, t = [], 0.0
    for d in durs:
        out.append(round(t, 3))
        t += d - fade
    return out


def cut_times(durs, fade=CALM_FADE):
    """Middle of each cross-fade: where a whoosh/tick sits."""
    return [round(s + fade / 2, 3) for s in slide_starts(durs, fade)[1:]]


def sfx_wav(path, seconds, cuts, sr=44100):
    """Soft cut sounds: a short airy whoosh into each cut and a quiet wooden tick on it."""
    import numpy as np
    import wave
    rng = np.random.default_rng(11)
    buf = np.zeros(int(seconds * sr) + sr, dtype=np.float64)
    wl = int(0.34 * sr)
    for t in cuts:
        noise = rng.uniform(-1, 1, wl)
        # one-pole low-pass that opens as the whoosh rises, then a fast fall after the cut
        y, out, p = 0.0, np.empty(wl), np.linspace(0, 1, wl)
        for i in range(wl):
            y += (0.03 + 0.22 * p[i]) * (noise[i] - y)
            out[i] = y
        env = np.where(p < 0.8, (p / 0.8) ** 2, np.clip((1 - p) / 0.2, 0, 1) ** 0.6)
        w = out * env
        w /= max(1e-9, np.abs(w).max())
        a = int(t * sr) - int(0.8 * wl)
        if a >= 0:
            buf[a:a + wl] += 0.8 * w
        tl = int(0.09 * sr)
        tt = np.arange(tl) / sr
        tick = np.sin(2 * np.pi * 1650 * tt) * np.exp(-tt * 70) * 0.5 + np.sin(2 * np.pi * 820 * tt) * np.exp(-tt * 45) * 0.35
        b = int(t * sr)
        buf[b:b + tl] += tick[: max(0, len(buf) - b)]
    buf = buf[: int(seconds * sr)]
    buf = buf / max(1e-9, np.abs(buf).max()) * SFX_GAIN
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(sr)
        f.writeframes((buf * 32767).astype("<i2").tobytes())
    return path


def slideshow_v2(specs, out_path, durs, mood="serious", fade=CALM_FADE, sfx=True, bed=None):
    """Layered calm slideshow: per slide, the picture layer pushes in slowly (spec zoom/anchor),
    the still plate sits on top, and each line layer fades in and rises LINE_RISE px over LINE_IN s
    at its own time (spec line "at"). Slide 0 shows complete from frame 0. Soft whoosh + tick on
    every cut, mixed low under the music."""
    import tempfile
    from pathlib import Path
    import imageio_ffmpeg
    from . import music
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    seconds = calm_total(durs, fade)
    inputs, chains, k = [], [], 0

    def loop(path, dur):
        return ["-loop", "1", "-framerate", "30", "-t", f"{dur:.3f}", "-i", str(path)]

    for i, s in enumerate(specs):
        dur = durs[i]
        inputs += loop(s["bg"], dur)
        z, (ax, ay) = s["zoom"], s["anchor"]
        n = int(round(dur * 30))
        sh = f"(1-1/(1+{z}*in/{n}))"
        x0, x1 = f"{ax}*{sh}", f"W-{1080 - ax}*{sh}"
        y0, y2 = f"{ay}*{sh}", f"H-{1920 - ay}*{sh}"
        chains.append(f"[{k}:v]scale=1080:1920,setsar=1,perspective=x0='{x0}':y0='{y0}':x1='{x1}':y1='{y0}'"
                      f":x2='{x0}':y2='{y2}':x3='{x1}':y3='{y2}':interpolation=cubic:eval=frame,"
                      f"trim=duration={dur:.3f},setpts=PTS-STARTPTS,format=rgba[b{i}]")
        k += 1
        inputs += loop(s["plate"], dur)
        chains.append(f"[{k}:v]format=rgba,trim=duration={dur:.3f},setpts=PTS-STARTPTS[p{i}]")
        chains.append(f"[b{i}][p{i}]overlay=0:0[c{i}_0]")
        k += 1
        cur = f"c{i}_0"
        for j, ln in enumerate(s["lines"]):
            inputs += loop(ln["png"], dur)
            at = 0.0 if i == 0 else max(0.0, float(ln["at"]))
            if i == 0:   # the hook shows at full strength from frame 0
                chains.append(f"[{k}:v]format=rgba,trim=duration={dur:.3f},setpts=PTS-STARTPTS[l{i}_{j}]")
                y = f"{ln['y']}"
            else:
                chains.append(f"[{k}:v]format=rgba,trim=duration={dur:.3f},setpts=PTS-STARTPTS,"
                              f"fade=t=in:st={at:.3f}:d={LINE_IN}:alpha=1[l{i}_{j}]")
                y = (f"'{ln['y']}+if(lt(t,{at:.3f}),{LINE_RISE},"
                     f"if(lt(t,{at + LINE_IN:.3f}),{LINE_RISE}*pow(1-(t-{at:.3f})/{LINE_IN},2),0))'")
            nxt = f"c{i}_{j + 1}"
            chains.append(f"[{cur}][l{i}_{j}]overlay=x={ln['x']}:y={y}:eval=frame[{nxt}]")
            cur = nxt
            k += 1
        chains.append(f"[{cur}]format=yuv420p[s{i}]")
    last, t = "s0", 0.0
    for i in range(1, len(specs)):
        t += durs[i - 1] - fade
        chains.append(f"[{last}][s{i}]xfade=transition=fade:duration={fade}:offset={t:.3f}[x{i}]")
        last = f"x{i}"
    chains.append(f"[{last}]scale=out_range=tv,format=yuv420p[v]")
    with tempfile.TemporaryDirectory() as tmp:
        wav = Path(tmp) / "music.wav"
        if bed:   # daily bed collection (bot/beds.py); mood beds from music.py otherwise
            from . import beds
            beds.make(wav, seconds, bed)
        else:
            music.make(wav, seconds, mood, hits=())
        inputs += ["-i", str(wav)]
        a_music = k
        if sfx:
            fx = sfx_wav(Path(tmp) / "sfx.wav", seconds, cut_times(durs, fade))
            inputs += ["-i", str(fx)]
            chains.append(f"[{a_music}:a]aresample=44100,aformat=channel_layouts=stereo[mu];"
                          f"[{a_music + 1}:a]aresample=44100,aformat=channel_layouts=stereo[fx];"
                          f"[mu][fx]amix=inputs=2:duration=first:normalize=0,"
                          f"afade=t=in:d=0.3,afade=t=out:st={seconds - 1.5}:d=1.5,alimiter=limit=0.95[a]")
        else:
            chains.append(f"[{a_music}:a]afade=t=in:d=0.3,afade=t=out:st={seconds - 1.5}:d=1.5[a]")
        cmd = [ff, "-y", "-hide_banner", *inputs, "-filter_complex", ";".join(chains),
               "-map", "[v]", "-map", "[a]",
               "-t", str(seconds), "-r", "30", "-c:v", "libx264", "-preset", "veryfast",
               "-profile:v", "high", "-pix_fmt", "yuv420p", "-color_range", "tv",
               "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
               "-movflags", "+faststart", str(out_path)]
        r = subprocess.run(cmd, capture_output=True, text=True)
        if r.returncode:
            raise RuntimeError(r.stderr[-800:])
    return out_path
