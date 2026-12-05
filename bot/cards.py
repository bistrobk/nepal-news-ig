"""Calm slideshow slides, look v3 (owner, 4 Dec 2026: v1 "looks bland"; v2 "diverts from our
channel theme").

House look on every slide, same as the live cards and explainer covers (poster.PALETTES["forest"]):
forest ground with the soft glow, the vermilion progress line and dot, mono kicker in mint, bone
Noto text, the स avatar + handle footer. Every slide still gets its own visual: the article's real
photos (bright, in the top ~52%, words on a dark forest panel below), a map when the story names a
place, a big-number card, a quote card. The key word or number in each line is in house vermilion. Lines are saved as separate layers
so render.slideshow_v2 can reveal them one after another. Rules: docs/reels-playbook.md.

make() returns one dict per slide:
  path   final still (all words shown; used for the cover, checks and the contact sheet)
  bg     picture layer that slowly pushes in; zoom, anchor (x, y) of the push-in
  plate  RGBA layer that never moves (panel, labels, credit, footer)
  lines  [{png, x, y, at, wb}] words that fade and rise in (at = seconds into the slide;
         wb = English words said before this line, used to time it to the voice)
  kind, words, ne, story (a key-point slide that may be cut), photo (which photo it shows)
Slide 0 (the hook) has no line layers: it shows at full strength from frame 0.
"""
import json
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageStat

from . import config
from .poster import avatar, field, mono, tracked, PALETTES, RED as RED_
from .reel import cover
from .render import RAQM, font, wrap

W, H = 1080, 1920
PAD, RPAD = 96, 150
SAFE_TOP, SAFE_BOT = 270, 1380
# exact brand values (poster.PALETTES["forest"], poster.RED, slides.INK/SOFT/DARK)
HOUSE = PALETTES["forest"]
BONE, SOFT, DARK, FOREST = (242, 237, 228), (185, 220, 203), (7, 23, 15), HOUSE["bg2"]
RED, TRACK = RED_, HOUSE["track"]
REVEAL_START, REVEAL_STEP = 0.45, 0.32   # first line once the cross-fade is half done, then one by one
HOOK_PHOTO_H = 1000   # photo band on the hook (52% of the frame)

def accents(cat):
    """House vermilion for every category (v2's per-category colours were dropped in v3)."""
    return RED, RED


def ground():
    """The house card ground: forest with the soft glow up top (same as the live cards)."""
    return field(W, H, HOUSE)


def mix(a, b, k):
    return tuple(int(x + (y - x) * k) for x, y in zip(a, b))


# ---------------------------------------------------------------- key word / number in a line
NUMWORDS = {"one": "1", "two": "2", "three": "3", "four": "4", "five": "5", "six": "6", "seven": "7",
            "eight": "8", "nine": "9", "ten": "10", "eleven": "11", "twelve": "12", "twenty": "20",
            "thirty": "30", "forty": "40", "fifty": "50", "hundred": "100", "thousand": "1,000",
            "dozen": "12"}
UNITS = {"percent", "per", "cent", "%", "crore", "lakh", "million", "billion", "thousand", "hundred",
         "kv", "mw", "km", "kg", "points", "point"}
CUR = {"rs", "rs.", "npr", "inr", "us$", "$", "usd"}
STOP = {"on", "to", "for", "in", "of", "at", "by", "and", "the", "a", "an", "was", "were", "is", "are",
        "will", "has", "have", "from", "with", "after", "per", "this", "that", "since", "into", "as", "be"}
GENERIC_TAGS = {"nepal", "news", "nepalnews", "breaking", "nepali", "kathmandu", "today"}


def _norm(w):
    return re.sub(r"[^a-z0-9%$]", "", w.lower())


def _is_num(w):
    n = _norm(w)
    return bool(re.match(r"^(rs)?\d", n)) or n in NUMWORDS


def number_span(words):
    """(start, end) of the first number in the words, with its currency and unit, or None."""
    for i, w in enumerate(words):
        if not _is_num(w):
            continue
        if _norm(w) in NUMWORDS and _norm(w) in ("one",) and i + 1 < len(words) and not words[i + 1][0].isupper():
            continue   # "one of the ..." is not a figure worth a colour
        a, b = i, i + 1
        if a > 0 and _norm(words[a - 1]) in CUR:
            a -= 1
        while b < len(words) and (_norm(words[b]) in UNITS or _is_num(words[b])) and not words[b - 1].endswith((",", ".", ";")):
            b += 1
        return a, b
    return None


def _tag_phrases(tags):
    out = []
    for t in tags or []:
        if t.lower() in GENERIC_TAGS:
            continue
        ws = [w.lower() for w in re.findall(r"[A-Z][a-z]+|[A-Z]+(?![a-z])|[a-z]+|\d+", t)]
        if ws and not (len(ws) == 1 and ws[0] in GENERIC_TAGS):
            out.append(ws)
    return sorted(out, key=len, reverse=True)


def _caps_run(words, a, b):
    """Grow [a, b) over a run of Capitalised words (joined by of/and), e.g. Department of Foreign Employment."""
    cap = lambda w: w[:1].isupper()
    while a > 1 and (cap(words[a - 1]) or (_norm(words[a - 1]) in ("of", "and") and a > 1 and cap(words[a - 2]))) \
            and not words[a - 1].endswith((",", ".", ":")):
        a -= 1
    while b < len(words) and (cap(words[b]) or (_norm(words[b]) in ("of", "and") and b + 1 < len(words) and cap(words[b + 1]))) \
            and not words[b - 1].endswith((",", ".", ":")):
        b += 1
    if a < len(words) and _norm(words[a]) in ("of", "and"):
        a += 1
    return a, b


def key_span(text, tags=()):
    """Word range to colour in a line: a number first, then a hashtag phrase, then a name."""
    words = text.split()
    sp = number_span(words)
    if sp:
        return sp
    normed = [_norm(w) for w in words]
    for ph in _tag_phrases(tags):
        n = len(ph)
        for i in range(len(words) - n + 1):
            if normed[i:i + n] == ph and (n > 1 or len(ph[0]) > 4):
                return _caps_run(words, i, i + n) if words[i][:1].isupper() else (i, i + n)
    # a name: 2+ Capitalised words not at the very start of the sentence
    for i in range(1, len(words) - 1):
        if words[i][:1].isupper() and words[i + 1][:1].isupper() and not words[i - 1].endswith("."):
            return _caps_run(words, i, i + 2)
    return None


# ---------------------------------------------------------------- places (maps)
# lon, lat. Nepal places and the countries Nepali workers go to most. Coordinates: city centres.
NEPAL_PLACES = {
    "kathmandu": (85.324, 27.717), "lalitpur": (85.318, 27.666), "bhaktapur": (85.428, 27.671),
    "pokhara": (83.985, 28.209), "biratnagar": (87.283, 26.455), "birgunj": (84.877, 27.012),
    "bharatpur": (84.433, 27.683), "chitwan": (84.433, 27.583), "butwal": (83.448, 27.700),
    "bhairahawa": (83.448, 27.505), "nepalgunj": (81.617, 28.050), "dhangadhi": (80.596, 28.683),
    "janakpur": (85.925, 26.729), "hetauda": (85.032, 27.428), "dharan": (87.283, 26.812),
    "itahari": (87.274, 26.663), "lumbini": (83.276, 27.469), "surkhet": (81.633, 28.600),
    "birendranagar": (81.633, 28.600), "ghorahi": (82.483, 28.033), "dang": (82.300, 28.000),
    "tulsipur": (82.300, 28.130), "damak": (87.700, 26.660), "jumla": (82.183, 29.274),
    "mustang": (83.733, 28.783), "jomsom": (83.733, 28.783), "gorkha": (84.633, 28.000),
    "arghakhanchi": (83.100, 27.950), "mahendranagar": (80.183, 28.967), "kanchanpur": (80.300, 28.850),
    "kailali": (80.900, 28.700), "rasuwa": (85.300, 28.150), "dolakha": (86.150, 27.700),
    "sindhupalchok": (85.700, 27.950), "solukhumbu": (86.700, 27.700), "everest": (86.925, 27.988),
    "ilam": (87.927, 26.910), "jhapa": (87.900, 26.630), "morang": (87.450, 26.650),
    "sunsari": (87.150, 26.650), "saptari": (86.750, 26.600), "siraha": (86.200, 26.650),
    "dhanusha": (86.000, 26.800), "parsa": (84.850, 27.150), "bara": (85.050, 27.050),
    "rautahat": (85.300, 26.950), "sarlahi": (85.550, 26.950), "mahottari": (85.800, 26.850),
    "makwanpur": (85.050, 27.450), "nawalparasi": (83.900, 27.650), "rupandehi": (83.450, 27.550),
    "kapilvastu": (83.050, 27.600), "kapilavastu": (83.054, 27.577), "banke": (81.750, 28.150),
    "bardiya": (81.400, 28.350), "karnali": (82.000, 29.000), "simara": (84.980, 27.160),
    "biratchowk": (87.400, 26.630), "tanahun": (84.250, 27.950), "syangja": (83.850, 28.000),
    "palpa": (83.550, 27.870), "baglung": (83.600, 28.270), "myagdi": (83.500, 28.500),
    "dolpa": (82.900, 29.000), "humla": (81.800, 29.950), "mugu": (82.300, 29.550),
    "dadeldhura": (80.580, 29.300), "darchula": (80.550, 29.850), "baitadi": (80.450, 29.530),
    "achham": (81.250, 29.050), "doti": (80.950, 29.250), "bajura": (81.500, 29.500),
    "rolpa": (82.650, 28.350), "rukum": (82.600, 28.650), "salyan": (82.150, 28.380),
    "pyuthan": (82.850, 28.100), "gulmi": (83.250, 28.080), "okhaldhunga": (86.500, 27.320),
    "khotang": (86.800, 27.200), "bhojpur": (87.050, 27.170), "dhankuta": (87.330, 26.980),
    "terhathum": (87.550, 27.130), "taplejung": (87.670, 27.350), "panchthar": (87.800, 27.130),
    "sankhuwasabha": (87.300, 27.550), "udayapur": (86.700, 26.900), "sindhuli": (85.970, 27.250),
    "ramechhap": (86.080, 27.330), "kavre": (85.600, 27.550), "nuwakot": (85.180, 27.920),
    "dhading": (84.900, 27.870), "lamjung": (84.430, 28.230), "manang": (84.020, 28.660),
    "kaski": (83.950, 28.300), "parbat": (83.680, 28.230),
}
WORLD_PLACES = {   # name in text: (map country name or None, lon, lat of the capital or main city)
    "qatar": ("Qatar", 51.53, 25.29), "doha": ("Qatar", 51.53, 25.29),
    "uae": ("United Arab Emirates", 55.27, 25.20), "dubai": ("United Arab Emirates", 55.27, 25.20),
    "united arab emirates": ("United Arab Emirates", 55.27, 25.20), "abu dhabi": ("United Arab Emirates", 54.37, 24.45),
    "saudi": ("Saudi Arabia", 46.72, 24.71), "saudi arabia": ("Saudi Arabia", 46.72, 24.71),
    "riyadh": ("Saudi Arabia", 46.72, 24.71), "kuwait": ("Kuwait", 47.98, 29.37),
    "oman": ("Oman", 58.41, 23.59), "bahrain": (None, 50.58, 26.22), "malaysia": ("Malaysia", 101.69, 3.14),
    "kuala lumpur": ("Malaysia", 101.69, 3.14), "japan": ("Japan", 139.69, 35.69), "tokyo": ("Japan", 139.69, 35.69),
    "south korea": ("South Korea", 126.98, 37.57), "korea": ("South Korea", 126.98, 37.57),
    "seoul": ("South Korea", 126.98, 37.57), "israel": ("Israel", 34.78, 32.08),
    "romania": ("Romania", 26.10, 44.43), "poland": ("Poland", 21.01, 52.23), "croatia": ("Croatia", 15.98, 45.81),
    "portugal": ("Portugal", -9.14, 38.72), "malta": (None, 14.51, 35.90), "cyprus": ("Cyprus", 33.38, 35.17),
    "australia": ("Australia", 151.21, -33.87), "sydney": ("Australia", 151.21, -33.87),
    "united kingdom": ("United Kingdom", -0.13, 51.51), "uk": ("United Kingdom", -0.13, 51.51),
    "britain": ("United Kingdom", -0.13, 51.51), "london": ("United Kingdom", -0.13, 51.51),
    "us": ("United States of America", -77.04, 38.90), "usa": ("United States of America", -77.04, 38.90),
    "united states": ("United States of America", -77.04, 38.90), "america": ("United States of America", -77.04, 38.90),
    "canada": ("Canada", -79.38, 43.65), "russia": ("Russia", 37.62, 55.75), "ukraine": ("Ukraine", 30.52, 50.45),
    "india": ("India", 77.21, 28.61), "delhi": ("India", 77.21, 28.61), "china": ("China", 116.40, 39.90),
    "beijing": ("China", 116.40, 39.90), "tibet": ("China", 91.13, 29.65), "lebanon": ("Lebanon", 35.50, 33.89),
    "maldives": (None, 73.51, 4.18), "singapore": (None, 103.82, 1.35), "hong kong": (None, 114.17, 22.32),
    "germany": ("Germany", 13.40, 52.52), "france": ("France", 2.35, 48.86), "bangladesh": ("Bangladesh", 90.41, 23.81),
    "pakistan": ("Pakistan", 73.05, 33.68), "sri lanka": ("Sri Lanka", 79.86, 6.93), "bhutan": ("Bhutan", 89.64, 27.47),
    "afghanistan": ("Afghanistan", 69.17, 34.53), "iraq": ("Iraq", 44.36, 33.31), "jordan": ("Jordan", 35.93, 31.95),
    "turkey": ("Turkey", 32.85, 39.93), "thailand": ("Thailand", 100.50, 13.76), "myanmar": ("Myanmar", 96.13, 19.75),
}
TITLE = {"uae": "UAE", "uk": "UK", "us": "US", "usa": "USA"}


def find_place(text):
    """First place named in the text: ("nepal", name, lon, lat, None) or ("world", name, lon, lat, country)."""
    low = " " + re.sub(r"[^a-z ]", " ", (text or "").lower()) + " "
    hits = []
    for k, (lon, lat) in NEPAL_PLACES.items():
        i = low.find(f" {k} ")
        if i >= 0:
            hits.append((i, "nepal", k, lon, lat, None))
    for k, (c, lon, lat) in WORLD_PLACES.items():
        if k in ("us",) and " US " not in f" {text} ":
            continue   # "us" the word, not the country
        i = low.find(f" {k} ")
        if i >= 0:
            hits.append((i - 0.5 * len(k), "world", k, lon, lat, c))   # longer names win at the same spot
    if not hits:
        return None
    i, kind, k, lon, lat, c = min(hits)
    return kind, TITLE.get(k, k.title()), lon, lat, c


_GEO = {}


def _geo(name):
    if name not in _GEO:
        _GEO[name] = json.loads((config.ROOT / "bot" / "data" / name).read_text())
    return _GEO[name]


KTM = (85.324, 27.717)


def map_image(place, acc, w=W, h=1100):
    """Flat map with the place lit in the accent colour. Nepal places: Nepal and neighbours, a pin.
    World places: Kathmandu to the place with a dotted arc, the country filled. Drawn at 2x."""
    kind, name, lon, lat, country = place
    S = 2
    img = Image.new("RGB", (w * S, h * S), (8, 30, 22))
    d = ImageDraw.Draw(img)
    land, edge, nep = (28, 66, 50), (8, 30, 22), (52, 104, 80)
    if kind == "nepal":
        geo = _geo("south_asia.json")
        lon0, lat0, span = 84.1, 28.2, 9.6      # Nepal fills ~80% of the width
    else:
        geo = _geo("world_110m.json")
        lon0, lat0 = (KTM[0] + lon) / 2, (KTM[1] + lat) / 2
        span = max(28.0, abs(lon - KTM[0]) * 1.5, abs(lat - KTM[1]) * 1.5 * w / h)
    k = math.cos(math.radians(lat0))
    sc = w * S / span

    def P(x, y):
        return (w * S / 2 + (x - lon0) * k * sc, h * S * 0.48 - (y - lat0) * sc)

    for cname, rings in geo.items():
        fill = nep if cname == "Nepal" else land
        if kind == "world" and country and cname == country:
            fill = mix(acc, land, 0.25)
        for r in rings:
            pts = [P(x, y) for x, y in r]
            xs = [p[0] for p in pts]
            if max(xs) < -50 or min(xs) > w * S + 50:
                continue
            d.polygon(pts, fill=fill)
            d.line(pts + pts[:1], fill=edge, width=3 * S)
    x, y = P(lon, lat)
    if kind == "world":   # dotted arc Kathmandu -> place
        x0, y0 = P(*KTM)
        mx, my = (x0 + x) / 2, (y0 + y) / 2 - 0.18 * math.hypot(x - x0, y - y0)
        prev = None
        for i in range(0, 61):
            t = i / 60
            px = (1 - t) ** 2 * x0 + 2 * (1 - t) * t * mx + t * t * x
            py = (1 - t) ** 2 * y0 + 2 * (1 - t) * t * my + t * t * y
            if prev and i % 2:
                d.line([prev, (px, py)], fill=BONE, width=4 * S)
            prev = (px, py)
        d.ellipse([x0 - 9 * S, y0 - 9 * S, x0 + 9 * S, y0 + 9 * S], fill=BONE)
        _map_label(d, x0, y0 + 22 * S, "KATHMANDU", S, BONE, below=True)
    for r, a in ((46, 70), (30, 130)):
        ring = Image.new("RGBA", img.size, (0, 0, 0, 0))
        ImageDraw.Draw(ring).ellipse([x - r * S, y - r * S, x + r * S, y + r * S], outline=acc + (a,), width=4 * S)
        img.paste(ring, (0, 0), ring)
    d.ellipse([x - 14 * S, y - 14 * S, x + 14 * S, y + 14 * S], fill=acc, outline=BONE, width=4 * S)
    _map_label(d, x, y - 60 * S, name.upper(), S, acc, below=False)
    return img.resize((w, h), Image.LANCZOS)


def _map_label(d, x, y, text, S, col, below):
    f = mono(34 * S)
    tw = d.textlength(text, font=f)
    x = min(max(x, tw / 2 + 40 * S), W * S - RPAD * S - tw / 2)
    pad = 16 * S
    box = [x - tw / 2 - pad, y - 26 * S, x + tw / 2 + pad, y + 26 * S]
    d.rounded_rectangle(box, radius=10 * S, fill=DARK)
    d.text((x, y), text, font=f, fill=col, anchor="mm")


# ---------------------------------------------------------------- drawing helpers
def _f(size, weight="ExtraBold"):
    return font("NotoSans.ttf", size, weight)


def _nf(size, weight="SemiBold"):
    return font("NotoSansDevanagari.ttf", size, weight)


def rich_lines(d, text, f, maxw, tags=(), hl=True):
    """Wrap text into rows of (word, highlighted)."""
    words = text.split()
    sp = key_span(text, tags) if hl else None
    flags = [bool(sp and sp[0] <= i < sp[1]) for i in range(len(words))]
    rows, row = [], []
    for w_, fl in zip(words, flags):
        test = " ".join([x for x, _ in row] + [w_])
        if row and d.textlength(test, font=f) > maxw:
            rows.append(row)
            row = []
        row.append((w_, fl))
    if row:
        rows.append(row)
    return rows


def fit_rich(d, text, sizes, maxw, maxl, tags=(), weight="ExtraBold", hl=True):
    for s in sizes:
        f = _f(s, weight)
        rows = rich_lines(d, text, f, maxw, tags, hl)
        if len(rows) <= maxl:
            break
    return f, rows


def draw_row(d, x, y, row, f, ink, acc):
    sp = d.textlength(" ", font=f)
    for w_, fl in row:
        d.text((x, y), w_, font=f, fill=acc if fl else ink)
        x += d.textlength(w_, font=f) + sp


def ne_lines(d, text, maxw, size=50, maxl=3):
    if not (text and RAQM):
        return None, []
    for s in (size, size - 6, size - 10):
        f = _nf(s)
        rows = wrap(d, text, f, maxw)
        if len(rows) <= maxl:
            return f, rows
    return f, rows[:maxl]


def footer(img, corner="", dark=True):
    d = ImageDraw.Draw(img)
    fy = H - 120
    avatar(img, PAD + 34, fy, 34, HOUSE)
    d.text((PAD + 90, fy), config.HANDLE, font=_f(34, "SemiBold"), fill=BONE, anchor="lm")
    if corner:
        d.text((W - PAD, fy), corner, font=mono(32), fill=SOFT, anchor="rm")


def credit(d, x, y, source, col=SOFT, photo=False):
    """Source credit, on every slide (playbook rule 11)."""
    src = (source or "").upper()
    text = f"SOURCE · {src}" if not photo else f"PHOTO + SOURCE · {src}"
    tracked(d, (x, y), text, mono(28), col, 2)


class Slide:
    """One slide: bg (moves), plate (still), line layers (reveal). Line layers are drawn on their
    own transparent canvas and cropped, so the video can fade and lift each one in."""

    def __init__(self, path, kind, bg, zoom, anchor, words=0, ne=False, story=False, photo=None):
        self.path, self.kind, self.bg = str(path), kind, bg
        self.plate = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.zoom, self.anchor = zoom, anchor
        self.lines = []
        self.words, self.ne, self.story, self.photo = words, ne, story, photo

    def line(self, draw_fn, wb=0, voice=True):
        """draw_fn(ImageDraw) draws one line on a clear canvas. wb: English words before it."""
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw_fn(ImageDraw.Draw(lay))
        box = lay.getbbox()
        if box:
            box = (max(0, box[0] - 4), max(0, box[1] - 4), min(W, box[2] + 4), min(H, box[3] + 4))
            self.lines.append({"img": lay.crop(box), "x": box[0], "y": box[1], "wb": wb, "voice": voice})

    def save(self, static=False):
        stem = self.path[:-4]
        if static:   # hook: words baked into the still layer, full strength from frame 0
            for ln in self.lines:
                self.plate.alpha_composite(ln["img"], (ln["x"], ln["y"]))
            self.lines = []
        self.bg.convert("RGB").save(f"{stem}-bg.jpg", "JPEG", quality=90)
        self.plate.save(f"{stem}-plate.png")
        out = []
        for i, ln in enumerate(self.lines):
            p = f"{stem}-l{i}.png"
            ln["img"].save(p)
            out.append({"png": p, "x": ln["x"], "y": ln["y"], "wb": ln["wb"], "voice": ln["voice"],
                        "at": round(REVEAL_START + REVEAL_STEP * i, 2)})
        full = self.bg.convert("RGBA")
        full.alpha_composite(self.plate)
        for ln in self.lines:
            full.alpha_composite(ln["img"], (ln["x"], ln["y"]))
        full.convert("RGB").save(self.path, "JPEG", quality=88)
        return {"path": self.path, "bg": f"{stem}-bg.jpg", "plate": f"{stem}-plate.png", "lines": out,
                "zoom": self.zoom, "anchor": self.anchor, "kind": self.kind, "words": self.words,
                "ne": self.ne, "story": self.story, "photo": self.photo}


def _brighten(im):
    """Keep news photos bright: lift a dark photo a little (no content change)."""
    lum = ImageStat.Stat(im.convert("L")).mean[0]
    if lum < 110:
        im = ImageEnhance.Brightness(im).enhance(min(1.35, 120 / max(lum, 40)))
    return ImageEnhance.Contrast(im).enhance(1.04)


def photo_bg(photo, band, fit="cover"):
    """Full-frame picture layer: the photo in the top `band` px, a blurred copy below.
    fit "contain" shows the whole photo across the width over a blurred fill (a second look at a
    photo that the hook showed cropped)."""
    src = _brighten(Image.open(photo).convert("RGB"))
    blur = cover(src, W, H).filter(ImageFilter.GaussianBlur(48))
    img = ImageEnhance.Brightness(blur).enhance(0.55)
    if fit == "contain":
        ph = int(W * src.height / src.width)
        if ph < band:
            gap = band - ph   # a small gap goes under the panel's soft edge, not above the photo
            img.paste(src.resize((W, ph), Image.LANCZOS), (0, gap // 2 if gap > 160 else 0))
            return img
    img.paste(cover(src, W, band + 120), (0, 0))
    return img


def panel(img_bg, top, acc, tint=0.86):
    """Frosted panel from `top` down: blurred bg, darkened toward forest; soft 90 px edge."""
    blur = img_bg.filter(ImageFilter.GaussianBlur(36))
    dark = Image.blend(blur, Image.new("RGB", (W, H), mix(DARK, FOREST, 0.7)), tint).convert("RGBA")
    mask = Image.new("L", (W, H), 0)
    md = ImageDraw.Draw(mask)
    edge = 90
    for i in range(edge):
        md.line([(0, top - edge + i), (W, top - edge + i)], fill=int(255 * (i / edge) ** 1.4))
    md.rectangle([0, top, W, H], fill=255)
    dark.putalpha(mask)
    return dark


def top_shade(plate, h=230, a=120):
    """Light shade under the status bar so the photo stays bright but the clock reads."""
    sh = Image.new("RGBA", (W, h), (0, 0, 0, 0))
    sd = ImageDraw.Draw(sh)
    for y in range(h):
        sd.line([(0, y), (W, y)], fill=(0, 0, 0, int(a * (1 - y / h) ** 2)))
    plate.alpha_composite(sh, (0, 0))


def photo_tag(d, x, y, source):
    """Small 'PHOTO · SOURCE' tag on the photo itself (bottom-left of the photo band)."""
    t = f"PHOTO · {(source or '').upper()}"
    f = mono(24)
    tw = d.textlength(t, font=f)
    d.rounded_rectangle([x - 12, y - 22, x + tw + 12, y + 22], radius=8, fill=(0, 0, 0, 150))
    d.text((x, y), t, font=f, fill=BONE, anchor="lm")


# ---------------------------------------------------------------- slide kinds
def hook(path, photo, post, style, source, corner):
    """Slide 0: the photo bright in the top band, the hook on a frosted panel in the safe band.
    style: E1 arm, "headline" | "stat" | "impact". Shows at full strength from frame 0."""
    cat = post.get("category", "News")
    acc, _ = accents(cat)
    tags = post.get("hashtags") or []
    head = post["headline_en"]
    stat = (post.get("stat") or "").strip() if style == "stat" else ""
    body = _body(post)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    hw = W - PAD - RPAD
    sizes = (96, 88, 80, 76, 72, 66, 60)
    # the photo keeps at least ~47% of the frame (52% when the words allow): words shrink first
    min_top = 760 if (stat or style == "impact") else 900
    for cap in range(len(sizes)):
        blocks = []   # (height, draw(d, y))
        if style == "impact" and body:
            f1, r1 = fit_rich(probe, body, sizes[cap:], hw, 4, tags)
            f2, r2 = fit_rich(probe, head, (44, 40), hw, 3, tags, "SemiBold", hl=False)
            lh1, lh2 = int(f1.size * 1.1), int(f2.size * 1.25)
            tag = f"FOR YOU · {cat.upper()}"
            blocks.append((len(r1) * lh1, lambda d, y, f1=f1, r1=r1, lh1=lh1: [draw_row(d, PAD, y + i * lh1, r, f1, BONE, acc) for i, r in enumerate(r1)]))
            blocks.append((24 + len(r2) * lh2, lambda d, y, f2=f2, r2=r2, lh2=lh2: [draw_row(d, PAD, y + 24 + i * lh2, r, f2, SOFT, acc) for i, r in enumerate(r2)]))
        else:
            tag = cat.upper()
            if stat:
                ss = max(170, 230 - 10 * cap)   # the figure stays big; the headline shrinks first
                while ss > 110 and probe.textlength(stat, font=_f(ss)) > hw:
                    ss -= 10
                fs = _f(ss)
                blocks.append((int(ss * 0.95), lambda d, y, ss=ss, fs=fs: d.text((PAD - 4, y + int(ss * 0.95)), stat, font=fs, fill=acc, anchor="ls")))
            f1, r1 = fit_rich(probe, head, sizes[cap + (2 if stat else 0):] or sizes[-1:], hw, 4, tags)
            lh1 = int(f1.size * 1.08)
            blocks.append((len(r1) * lh1, lambda d, y, f1=f1, r1=r1, lh1=lh1: [draw_row(d, PAD, y + i * lh1, r, f1, BONE, acc) for i, r in enumerate(r1)]))
        text_h = 70 + sum(b[0] + 18 for b in blocks) + 56
        if SAFE_BOT - text_h - 40 >= min_top:
            break
    top = min(HOOK_PHOTO_H, SAFE_BOT - text_h - 40)
    bg = photo_bg(photo, top)
    s = Slide(path, "hook", bg, 0.04, (540, top / 2), photo=photo)
    s.plate.alpha_composite(panel(bg, top, acc))
    top_shade(s.plate)
    d = ImageDraw.Draw(s.plate)
    photo_tag(d, PAD, top - 120, source)
    y = top + 40
    tracked(d, (PAD, y), tag, mono(32), SOFT, 3)
    d.rectangle([PAD, y + 48, PAD + 90, y + 56], fill=acc)
    y += 80
    for hgt, fn in blocks:
        fn(d, y)
        y += hgt + 18
    credit(d, PAD, y + 18, source)
    footer(s.plate, corner)
    return s.save(static=True)


def _body(post):
    means = (post.get("means_en") or "").strip()
    body = means.split(":", 1)[1].strip() if means.lower().startswith("for you:") else means
    return body[:1].upper() + body[1:]


def _progress(d, k, n, acc, track=TRACK, ly=SAFE_TOP):
    if n <= 0:
        return
    d.line([PAD, ly, W - PAD, ly], fill=track, width=4)
    px = PAD + (W - 2 * PAD) * max(0.0, min(1.0, k / n))
    d.line([PAD, ly, px, ly], fill=acc, width=4)
    d.ellipse([px - 9, ly - 9, px + 9, ly + 9], fill=acc)


def text_lines(s, d0, y, en, ne, f, rows, nf, nrows, ink, soft, acc, voice_words=0):
    """Add English rows then Nepali rows as line layers from y. Returns y after them."""
    lh = int(f.size * 1.1)
    wb = voice_words
    for r in rows:
        s.line(lambda d, r=r, y=y: draw_row(d, PAD, y, r, f, ink, acc), wb=wb)
        wb += len(r)
        y += lh
    if nrows:
        y += 44
        nlh = int(nf.size * 1.5)
        for i, r in enumerate(nrows):
            def fn(d, r=r, y=y, first=(i == 0)):
                if first:
                    d.rectangle([PAD, y - 20, PAD + 60, y - 14], fill=acc)
                d.text((PAD, y), r, font=nf, fill=soft)
            s.line(fn, wb=wb, voice=False)
            y += nlh
    return y


def photo_point(path, photo, en, ne, post, k, n, source, corner, fit="contain"):
    """A key fact over a bright photo: photo on top, words on the frosted panel."""
    cat = post.get("category", "News")
    acc, _ = accents(cat)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    hw = W - PAD - RPAD
    f, rows = fit_rich(probe, en, (76, 70, 64, 58, 54), hw, 4, post.get("hashtags"))
    nf, nrows = ne_lines(probe, ne, hw, 46, 2)
    block = 108 + len(rows) * int(f.size * 1.1) + (44 + len(nrows) * int(nf.size * 1.5) if nrows else 0) + 50
    top = max(700, min(HOOK_PHOTO_H, SAFE_BOT - block - 30))
    bg = photo_bg(photo, top, fit)
    s = Slide(path, "photo", bg, 0.04, (540, top / 2), words=len(en.split()), ne=bool(nrows), story=True, photo=photo)
    s.plate.alpha_composite(panel(bg, top, acc))
    top_shade(s.plate)
    d = ImageDraw.Draw(s.plate)
    _progress(d, k, n, acc, ly=top + 10)   # on the panel, not across the photo
    photo_tag(d, PAD, top - 120, source)
    y = top + 44
    tracked(d, (PAD, y), f"{k}/{n} · {cat.upper()}", mono(30), SOFT, 3)
    y = text_lines(s, d, y + 64, en, ne, f, rows, nf, nrows, BONE, SOFT, acc)
    credit(d, PAD, y + 30, source, SOFT)
    footer(s.plate, corner)
    return s.save()


def figure_of(text):
    """(figure, label) for a big-number card from a line, e.g. 'seven programmes' -> ('7', 'programmes')."""
    words = text.split()
    sp = number_span(words)
    if not sp:
        return None
    a, b = sp
    fig = " ".join(words[a:b]).rstrip(",.;:")
    n = _norm(words[a])
    if n in NUMWORDS and b == a + 1:
        fig = NUMWORDS[n]
    lab = []
    for w_ in words[b:b + 4]:
        if _norm(w_) in STOP or not _norm(w_):
            break
        lab.append(w_.rstrip(",.;:"))
        if w_.endswith((",", ".", ";", ":")):
            break
    return fig, " ".join(lab)


def number_card(path, fig, label, en, ne, post, k, n, source, corner, story=True):
    """Big-number card: the figure huge in the accent colour, a short label, the line under it."""
    cat = post.get("category", "News")
    acc, _ = accents(cat)
    bg = ground()
    s = Slide(path, "number", bg, 0.02, (540, 825), words=len(en.split()) + len(label.split()), ne=bool(ne and RAQM), story=story)
    d = ImageDraw.Draw(s.plate)
    _progress(d, k, n, acc)
    tracked(d, (PAD, SAFE_TOP + 60), f"{k}/{n} · {cat.upper()}" if n else cat.upper(), mono(30), SOFT, 3)
    hw = W - PAD - RPAD
    size = 420 if len(fig) <= 2 else 300
    while size > 120 and d.textlength(fig, font=_f(size)) > hw:
        size -= 10
    ff = _f(size)
    y = SAFE_TOP + 130
    # the figure in bone like the poster's big number, a vermilion dot after it ("the point")
    def big(dd):
        dd.text((PAD - 6, y + int(size * 0.98)), fig, font=ff, fill=BONE, anchor="ls")
        x2 = PAD - 6 + dd.textlength(fig, font=ff) + size * 0.06
        r = max(12, size // 18)
        dd.ellipse([x2, y + int(size * 0.98) - 2 * r, x2 + 2 * r, y + int(size * 0.98)], fill=RED)
    s.line(big)
    y += int(size * 1.02)
    if label:
        lf = _f(60)
        s.line(lambda dd, y=y: dd.text((PAD, y), label, font=lf, fill=RED))
        y += 96
    f, rows = fit_rich(d, en, (50, 46, 42), hw, 4, post.get("hashtags"), "SemiBold")
    nf, nrows = ne_lines(d, ne, hw, 42, 2)
    y = text_lines(s, d, y + 20, en, ne, f, rows, nf, nrows, BONE, SOFT, acc)
    credit(d, PAD, min(SAFE_BOT - 30, y + 20), source, SOFT)
    footer(s.plate, corner)
    return s.save()


def quote_card(path, quote_en, quote_ne, by, post, k, n, source, corner):
    """Quote card: the speaker's own words, big quote mark in the accent colour, Nepali original."""
    cat = post.get("category", "News")
    acc, _ = accents(cat)
    bg = ground()
    s = Slide(path, "quote", bg, 0.02, (540, 825), words=len(quote_en.split()) + len(by.split()),
              ne=bool(quote_ne and RAQM), story=True)
    d = ImageDraw.Draw(s.plate)
    _progress(d, k, n, acc)
    hw = W - PAD - RPAD
    f = None
    for size in (96, 88, 80, 72, 64, 58):
        f = _f(size - 6, "Bold")
        rows = rich_lines(d, quote_en, f, hw, post.get("hashtags"))
        if len(rows) <= 4:
            break
    lh = int(f.size * 1.12)
    nf, nrows = ne_lines(d, quote_ne, hw, 46, 2)
    total = 300 + len(rows) * lh + (20 + len(nrows) * int(nf.size * 1.5) if nrows else 0) + 24 + 60 + 60
    off = max(0, (SAFE_BOT - SAFE_TOP - 40 - total) // 2)
    tracked(d, (PAD, SAFE_TOP + 60 + off), f"{k}/{n} · {cat.upper()}" if n else cat.upper(), mono(30), SOFT, 3)
    d.text((PAD - 10, SAFE_TOP - 40 + off), "“", font=_f(400, "ExtraBold"), fill=RED)
    y = SAFE_TOP + 300 + off
    wb = 0
    for r in rows:
        s.line(lambda dd, r=r, y=y: draw_row(dd, PAD, y, r, f, BONE, acc), wb=wb)
        wb += len(r)
        y += lh
    if nrows:
        y += 20
        for r in nrows:
            s.line(lambda dd, r=r, y=y: dd.text((PAD, y), r, font=nf, fill=SOFT), voice=False)
            y += int(nf.size * 1.5)
    y += 24
    bf = _f(40, "SemiBold")
    s.line(lambda dd, y=y: (dd.rectangle([PAD, y + 22, PAD + 44, y + 28], fill=acc),
                            dd.text((PAD + 64, y), by, font=bf, fill=SOFT)), voice=False)
    credit(d, PAD, min(SAFE_BOT - 30, y + 90), source, SOFT)
    footer(s.plate, corner)
    return s.save()


def map_card(path, place, en, ne, post, k, n, source, corner, story=True):
    """Map with the named place lit, words on a solid panel under it."""
    cat = post.get("category", "News")
    acc, _ = accents(cat)
    probe = ImageDraw.Draw(Image.new("RGB", (8, 8)))
    hw = W - PAD - RPAD
    f, rows = fit_rich(probe, en, (72, 66, 60, 54), hw, 4, post.get("hashtags"))
    nf, nrows = ne_lines(probe, ne, hw, 46, 2)
    block = 134 + len(rows) * int(f.size * 1.1) + (44 + len(nrows) * int(nf.size * 1.5) if nrows else 0) + 50
    top = max(700, min(1000, SAFE_BOT - block - 10))
    bg = Image.new("RGB", (W, H), (8, 30, 22))
    m = map_image(place, acc, W, top + 60)
    bg.paste(m, (0, 0))
    # push in toward the pin (it sits near the map's middle)
    s = Slide(path, "map", bg, 0.05, (540, int((top + 60) * 0.45)), words=len(en.split()), ne=bool(nrows), story=story)
    pl = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    ImageDraw.Draw(pl).rectangle([0, top, W, H], fill=FOREST + (255,))
    s.plate.alpha_composite(pl)
    d = ImageDraw.Draw(s.plate)
    d.rectangle([0, top, W, top + 4], fill=TRACK)
    _progress(d, k, n, acc, ly=top + 40)
    y = top + 70
    tracked(d, (PAD, y), f"{k}/{n} · {cat.upper()}" if n else cat.upper(), mono(30), SOFT, 3)
    y = text_lines(s, d, y + 64, en, ne, f, rows, nf, nrows, BONE, SOFT, acc)
    tracked(d, (PAD, min(SAFE_BOT - 20, y + 30)), f"SOURCE · {source.upper()}   MAP · NATURAL EARTH", mono(26), SOFT, 2)
    footer(s.plate, corner)
    return s.save()


def text_card(path, en, ne, post, k, n, source, corner):
    """A key fact with no photo left to show: tinted ground, the index number large and faint."""
    cat = post.get("category", "News")
    acc, _ = accents(cat)
    bg = ground()
    s = Slide(path, "text", bg, 0.02, (540, 825), words=len(en.split()), ne=bool(ne and RAQM), story=True)
    d = ImageDraw.Draw(s.plate)
    _progress(d, k, n, acc)
    d.text((W - RPAD + 30, SAFE_TOP + 40), f"{k:02d}", font=_f(320), fill=HOUSE["glow"], anchor="ra")
    tracked(d, (PAD, SAFE_TOP + 110), f"{k}/{n} · {cat.upper()}", mono(30), SOFT, 3)
    hw = W - PAD - RPAD
    f, rows = fit_rich(d, en, (96, 88, 80, 72, 64, 58), hw, 5, post.get("hashtags"))
    nf, nrows = ne_lines(d, ne, hw, 50, 3)
    y = text_lines(s, d, SAFE_TOP + 470, en, ne, f, rows, nf, nrows, BONE, SOFT, acc)
    credit(d, PAD, min(SAFE_BOT - 30, y + 20), source, SOFT)
    footer(s.plate, corner)
    return s.save()


def foryou_card(path, body, body_ne, post, k, n, source, corner):
    """'For you' in the house look (like the live 'FOR YOU' card): mint kicker, a vermilion rule
    and 'For you' that show as the voice says it, then the big bone line and the Nepali line."""
    cat = post.get("category", "News")
    acc = RED
    s = Slide(path, "foryou", ground(), 0.02, (540, 825), words=len(body.split()), ne=bool(body_ne and RAQM))
    d = ImageDraw.Draw(s.plate)
    _progress(d, k, n, acc)
    hw = W - PAD - RPAD
    f, rows = fit_rich(d, body, (88, 80, 74, 68, 62, 56), hw, 5, post.get("hashtags"))
    nf, nrows = ne_lines(d, body_ne, hw, 48, 3)
    total = 150 + len(rows) * int(f.size * 1.1) + (44 + len(nrows) * int(nf.size * 1.5) if nrows else 0) + 70
    y = SAFE_TOP + 140 + max(0, (SAFE_BOT - SAFE_TOP - 140 - total) // 2)
    tracked(d, (PAD, SAFE_TOP + 60), f"FOR YOU · {cat.upper()}", mono(30), SOFT, 3)
    lf = _f(56, "Bold")
    # the voice says "For you," first: the label shows as it is said (wb 0), the rows after it
    s.line(lambda dd: (dd.rectangle([PAD, y + 6, PAD + 8, y + 74], fill=acc),
                       dd.text((PAD + 30, y), "For you", font=lf, fill=acc)), wb=0)
    y2 = text_lines(s, d, y + 120, body, body_ne, f, rows, nf, nrows, BONE, SOFT, acc, voice_words=2)
    credit(d, PAD, min(SAFE_BOT - 30, y2 + 20), source, SOFT)
    footer(s.plate, corner)
    return s.save()


def question_card(path, q, cta, post, source, corner):
    """End card in the house look (like the live 'YOUR TURN' card): one ask, the call in vermilion."""
    s = Slide(path, "question", ground(), 0.02, (540, 825), words=len(q.split()) + 2)
    d = ImageDraw.Draw(s.plate)
    _progress(d, 1, 1, RED)
    hw = W - PAD - RPAD
    f, rows = fit_rich(d, q, (100, 92, 86, 80, 72, 64), hw, 5, hl=False)
    lh = int(f.size * 1.1)
    block = 90 + len(rows) * lh + 150
    y = SAFE_TOP + max(60, (SAFE_BOT - SAFE_TOP - block) // 2)
    tracked(d, (PAD, y), "YOUR TURN", mono(32), SOFT, 4)
    d.rectangle([PAD, y + 52, PAD + 90, y + 58], fill=RED)
    y += 90
    for r in rows:
        s.line(lambda dd, r=r, y=y: draw_row(dd, PAD, y, r, f, BONE, BONE))
        y += lh
    cf = _f(52, "SemiBold")
    msg = "Send this to someone it affects" if cta == "send" else "Comment below"

    def ask(dd, y=y):
        dd.text((PAD, y + 40), msg, font=cf, fill=RED)
        ax, ay = PAD + dd.textlength(msg, font=cf) + 40, y + 40 + 36
        if cta == "send":
            dd.polygon([(ax - 10, ay - 20), (ax + 24, ay), (ax - 10, ay + 20), (ax - 2, ay)], fill=RED)
        else:
            dd.rectangle([ax - 5, ay - 22, ax + 5, ay + 6], fill=RED)
            dd.polygon([(ax - 20, ay), (ax + 20, ay), (ax, ay + 24)], fill=RED)
    s.line(ask)
    credit(d, PAD, min(SAFE_BOT - 30, y + 160), source, SOFT)
    footer(s.plate, corner)
    return s.save()


def _overlap(a, b):
    wa = {_norm(w) for w in a.split() if _norm(w) not in STOP and len(_norm(w)) > 2}
    wb = {_norm(w) for w in b.split() if _norm(w) not in STOP and len(_norm(w)) > 2}
    return len(wa & wb) / max(1, min(len(wa), len(wb)))


# ---------------------------------------------------------------- the whole reel
def make(post, stamp, photos=(), voiced=False, corner=""):
    """All slides for the calm v2 reel, in order. photos: the article's real photos (og:image
    first). voiced: the 18:00 reel; "For you" moves to slide 2 so the voice and the screen match."""
    from .slides import _question_text
    base = config.MEDIA / f"{stamp}-v"
    photos = [str(p) for p in photos if p and Path(p).exists()]
    source = (post.get("story") or {}).get("source", "")
    cat = post.get("category", "News")
    stat = (post.get("stat") or "").strip()
    body = _body(post)
    style = post.get("arm_hook") or "headline"
    if (style == "stat" and not stat) or (style == "impact" and not body):
        style = "headline"
    out = []
    # -- hook
    if photos:
        out.append(hook(f"{base}0.jpg", photos[0], post, style, source, corner))
        if post.get("arm_hook"):
            post["arm_hook"] = style
    else:
        if post.get("arm_hook"):
            post.pop("arm_hook")
            post.pop("experiment", None)
        place = find_place(post["headline_en"])
        if place:
            out.append(map_card(f"{base}0.jpg", place, post["headline_en"], post.get("headline_ne", ""),
                                post, 0, 0, source, corner, story=False))
        elif stat:
            out.append(number_card(f"{base}0.jpg", stat, post.get("stat_label", ""), post["headline_en"],
                                   post.get("headline_ne", ""), post, 0, 0, source, corner, story=False))
        else:
            out.append(text_card(f"{base}0.jpg", post["headline_en"], post.get("headline_ne", ""), post, 0, 0, source, corner))
        out[0]["story"] = False
    for ln in out[0]["lines"]:
        ln["at"] = 0.0   # full strength from frame 0
    if out[0]["lines"]:   # (no-photo hooks) bake the words in
        pass
    # -- plan the middle slides
    en = [p for p in (post.get("points_en") or []) if p][:3]
    nel = list(post.get("points_ne") or [])
    pts = [(e, nel[i] if i < len(nel) else "") for i, e in enumerate(en)]
    n = len(pts)
    plan = []   # (kind, args)
    q_en, q_ne, q_by = (post.get("quote_en") or "").strip(), (post.get("quote_ne") or "").strip(), (post.get("quote_by") or "").strip()
    qi = None
    if q_en and q_by:
        best = max(range(n), key=lambda i: _overlap(q_en, pts[i][0]), default=None)
        if best is not None and _overlap(q_en, pts[best][0]) >= 0.3:
            qi = best
    used_number = bool(stat and photos and style == "stat")
    if stat and not used_number and photos:
        plan.append(("number", (stat, post.get("stat_label", ""), post["headline_en"], post.get("headline_ne", ""), False)))
        used_number = True
    if q_en and q_by and qi is None:
        plan.append(("quote", None))
    for i, (e, ne) in enumerate(pts):
        if i == qi:
            plan.append(("quote", i))
            continue
        fig = figure_of(e) if not used_number else None
        if fig:
            plan.append(("number", (fig[0], fig[1], e, ne, True, i)))
            used_number = True
            continue
        place = find_place(e)
        if place:
            plan.append(("map", (place, e, ne, i)))
            continue
        plan.append(("point", (e, ne, i)))
    # -- draw them; never the same photo twice in a row
    k = 0
    pi = 0
    for kind, a in plan:
        last_photo = out[-1].get("photo")
        if kind == "quote":
            idx = a if a is not None else None
            k = (idx + 1) if idx is not None else k
            out.append(quote_card(f"{base}{len(out)}.jpg", q_en, q_ne, q_by, post, k, n, source, corner))
            if idx is None:
                out[-1]["story"] = False
        elif kind == "number":
            fig, lab, e, ne, story = a[:5]
            kk = a[5] + 1 if len(a) > 5 else 0
            out.append(number_card(f"{base}{len(out)}.jpg", fig, lab, e, ne, post, kk, n, source, corner, story))
        elif kind == "map":
            place, e, ne, i = a
            out.append(map_card(f"{base}{len(out)}.jpg", place, e, ne, post, i + 1, n, source, corner))
        else:
            e, ne, i = a
            cand = [p for p in photos[1:] + photos[:1] if p != last_photo]
            # prefer a photo not shown yet, then any photo that was not on the slide before
            unseen = [p for p in cand if p not in {s.get("photo") for s in out}]
            pick = (unseen or cand or [None])[0]
            if pick:
                fit = "contain" if pick in {s.get("photo") for s in out} else "cover"
                out.append(photo_point(f"{base}{len(out)}.jpg", pick, e, ne, post, i + 1, n, source, corner, fit))
            else:
                out.append(text_card(f"{base}{len(out)}.jpg", e, ne, post, i + 1, n, source, corner))
    # -- For you, then the question
    if body and style != "impact":
        mne = (post.get("means_ne") or "").replace("तपाईंका लागि:", "").strip()
        fy = foryou_card(f"{base}{len(out)}.jpg", body, mne, post, n, n, source, corner)
        fy["kind"] = "foryou"
        if voiced:
            out.insert(1, fy)
        else:
            out.append(fy)
    out.append(question_card(f"{base}{len(out)}.jpg", _question_text(post), post.get("arm_cta") or "comment",
                             post, source, corner))
    return out
