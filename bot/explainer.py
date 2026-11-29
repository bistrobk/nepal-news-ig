"""Render a 'Nepal, explained' reel from a script + its voice clips.

    .venv-tts/bin/python -m bot.explainer bot/explainers/migration.json

Needs drafts/<slug>/voice/timing.json from bot.explainer_voice. Writes
drafts/<slug>/<slug>.mp4 plus a few preview PNG stills. Never posts anything.
"""
import json
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
import re

from PIL import Image, ImageDraw, ImageFilter

from bot import config, music, score
from bot.reel import clamp, ease, prog, rings_layer, sprite, fade
from bot.render import font, wrap, spaced

W, H, FPS = 1080, 1920, 30
SR = 44100
X0, X1 = 80, 1000
COLW = X1 - X0
BG = (16, 21, 38)
INK = (255, 255, 255)
MUTED = (150, 158, 180)
RULE = (42, 49, 72)
RINGS = (54, 62, 90)
ACCENT = (235, 72, 92)
LAT, DEV = "NotoSans.ttf", "NotoSansDevanagari.ttf"

# caption styles: no box, text sits on the picture with a shadow/outline
# font, weight, size, upper, line height, words per line limit (width), stroke, mode
CAP_STYLES = {
    "pop":   dict(font="Montserrat.ttf", weight="ExtraBold", size=62, upper=False, lh=78, width=860, stroke=7, mode="karaoke", hi=(255, 214, 10)),
    "punch": dict(font="Anton-Regular.ttf", weight=None, size=92, upper=True, lh=104, width=820, stroke=8, mode="karaoke", hi=ACCENT),
    "clean": dict(font="Poppins-ExtraBold.ttf", weight=None, size=56, upper=False, lh=74, width=880, stroke=0, mode="reveal", hi=INK),
    "rise":  dict(font="Montserrat.ttf", weight="Black", size=66, upper=False, lh=82, width=820, stroke=5, mode="rise", hi=(255, 214, 10)),
}
NUM = re.compile(r"\d|percent|million|thousand|half|thirds|zero")

LEAD, GAP, SCENE_GAP, TAIL = 0.6, 0.25, 0.45, 1.6
FF = imageio_ffmpeg.get_ffmpeg_exe()


# ---------- audio ----------

def load_mono(path):
    """Any audio file -> float32 mono at SR (via ffmpeg)."""
    raw = subprocess.run([FF, "-loglevel", "error", "-i", str(path), "-f", "s16le",
                          "-ac", "1", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768


def save_wav(path, x):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((x * 32767).astype(np.int16).tobytes())


# ---------- timeline ----------

def chunks(sentence, fnt, d, width=COLW - 80, max_lines=2):
    """Split a sentence into caption chunks of at most max_lines lines."""
    lines = wrap(d, sentence, fnt, width)
    return [lines[i:i + max_lines] for i in range(0, len(lines), max_lines)]


def cap_font_for(style):
    st = CAP_STYLES[style]
    return font(st["font"], st["size"], st["weight"]) if st["weight"] else font(st["font"], st["size"], None)


def timeline(script, voice_dir, style="pop"):
    clips = json.loads((voice_dir / "timing.json").read_text())
    audio = {c["file"]: load_mono(voice_dir / c["file"]) for c in clips}
    by_scene = {}
    for c in clips:
        by_scene.setdefault(c["scene"], []).append(c)
    st = CAP_STYLES[style]
    cap_font = cap_font_for(style)
    d = ImageDraw.Draw(Image.new("L", (1, 1)))
    words = load_words(voice_dir, clips)
    t = LEAD
    scenes, caps, placed, spoken = [], [], [], []
    for i, sc in enumerate(script["scenes"]):
        start = t if i else 0.0
        t += 0.35
        heard = []  # (word, time from scene start) for photo cues
        for c in by_scene.get(i, []):
            dur = len(audio[c["file"]]) / SR
            placed.append((t, audio[c["file"]]))
            txt = c["text"].upper() if st["upper"] else c["text"]
            parts = chunks(txt, cap_font, d, width=st["width"])
            ws = words.get(c["file"])
            n = sum(len(" ".join(p).split()) for p in parts)
            if ws and len(ws) == n:
                # real word times from forced alignment
                heard += [(w, t + a - start) for w, a, _ in ws]
                j = 0
                for k, p in enumerate(parts):
                    m = len(" ".join(p).split())
                    st_ = [t + ws[j + q][1] for q in range(m)]
                    a = t if k == 0 else st_[0]
                    b = t + ws[j + m][1] if j + m < n else t + dur
                    st_[0] = a
                    caps.append((a, b, p, st_))
                    j += m
            else:
                total = sum(len(" ".join(p)) for p in parts)
                ct = t
                for p in parts:
                    share = dur * len(" ".join(p)) / total
                    caps.append((ct, ct + share, p, None))
                    ct += share
            t += dur + GAP
        t += SCENE_GAP
        scenes.append([start, t])
        spoken.append(heard)
    end = t + TAIL
    scenes[-1][1] = end
    return scenes, caps, placed, end, spoken


def load_words(voice_dir, clips):
    """Word times from bot.align; aligns now if words.json is missing or stale."""
    path = voice_dir / "words.json"
    have = json.loads(path.read_text()) if path.exists() else {}
    stale = [c for c in clips if " ".join(w for w, *_ in have.get(c["file"], [])) != " ".join(c["text"].split())]
    if stale:
        try:
            from bot import align
            have = align.run(voice_dir)
        except Exception as e:  # fall back to estimates
            print("align failed, estimating word times:", e)
    return have


def _key(w):
    return re.sub(r"[^a-z0-9]", "", w.lower())


def photo_slots(ph, heard, dur):
    """[(name, start, length)] for a scene. An entry is "x.jpg" or {"file": "x.jpg", "at": "word"}:
    the photo comes in just before that word is spoken."""
    if not ph:
        return []
    ph = [ph] if isinstance(ph, (str, dict)) else ph
    names = [p["file"] if isinstance(p, dict) else p for p in ph]
    at = [None] * len(ph)
    at[0] = 0.0
    i0 = 0
    for k, p in enumerate(ph):
        cue = isinstance(p, dict) and p.get("at")
        if not k or not cue:
            continue
        for i in range(i0, len(heard)):
            if _key(heard[i][0]) == _key(cue):
                at[k] = max(0.0, heard[i][1] - 0.2)
                i0 = i + 1
                break
        else:
            print(f"cue word not heard: {cue!r}")
    # spread un-cued photos evenly between known neighbours
    known = [k for k in range(len(at)) if at[k] is not None] + [len(at)]
    for a, b in zip(known, known[1:]):
        lo, hi = at[a], (at[b] if b < len(at) else dur)
        for k in range(a + 1, b):
            at[k] = lo + (hi - lo) * (k - a) / (b - a)
    ends = at[1:] + [dur]
    return [(n, s, max(e - s, 0.01)) for n, s, e in zip(names, at, ends)]


# ---------- drawing ----------

class Explainer:
    def __init__(self, script, scenes, caps, end, spoken=None):
        self.s, self.scenes, self.caps, self.end = script, scenes, caps, end
        self.spoken = spoken or [[] for _ in scenes]
        self.slots = {}
        self.cap_style = script.get("captions", "pop")
        self.charts = Path(script["charts"]).expanduser()
        base = Image.new("RGB", (W, H), BG)
        self.base = base
        self.rings = rings_layer(RINGS, ACCENT, scale=1.0, width=3)
        self.cap_font = cap_font_for(self.cap_style)
        self.brand = font(LAT, 34, "Black")
        self.kicker = font(LAT, 34, "Bold")
        self.grain = [Image.effect_noise((W // 2, H // 2), 40).convert("RGB").resize((W, H)) for _ in range(4)]
        self.cache = {}
        self.photos = config.ROOT / script["photos"] if script.get("photos") else None
        self.credits = json.loads((self.photos / "credits.json").read_text()) if self.photos else {}
        self.shade = {k: self._shade(k) for k in ("title", "other")}
        self.glow = self._glow()
        self.credit_font = font(LAT, 24, "Medium")

    # backgrounds
    @staticmethod
    def _shade(kind):
        """Navy gradient over photos: dark at the top bar, content and caption, a bit lighter for the title."""
        mid = 0.50 if kind == "title" else 0.72
        stops = [(0, .92), (330, .80), (560, mid), (1300, mid), (1460, .86), (1920, .95)]
        ys = np.arange(H)
        a = np.interp(ys, [s for s, _ in stops], [v for _, v in stops])
        col = np.zeros((H, W, 4), np.uint8)
        col[..., :3] = BG
        col[..., 3] = (a * 255).astype(np.uint8)[:, None]
        return Image.fromarray(col, "RGBA")

    @staticmethod
    def _glow():
        """Soft accent glow behind scenes that have no photo."""
        yy, xx = np.mgrid[0:H, 0:W]
        r = np.hypot((xx - W / 2) / 700, (yy - 820) / 760)
        g = np.clip(1 - r, 0, 1) ** 2 * 0.28
        col = np.zeros((H, W, 4), np.uint8)
        col[..., :3] = ACCENT
        col[..., 3] = (g * 255).astype(np.uint8)
        return Image.fromarray(col, "RGBA")

    def pick_photo(self, sc, idx, lt, dur):
        """Photo for this moment: (name, index, slot start, slot length, previous, previous length)."""
        if idx not in self.slots:
            self.slots[idx] = photo_slots(sc.get("photo") if self.photos else None, self.spoken[idx], dur)
        sl = self.slots[idx]
        if not sl:
            return None, 0, 0.0, dur, None, 0.0
        k = max([j for j, (_, s0, _) in enumerate(sl) if s0 <= lt] or [0])
        n, s0, ln = sl[k]
        prev = sl[k - 1] if k else None
        return n, k, s0, ln, prev and prev[0], prev[2] if prev else 0.0

    def photo_bg(self, img, name, idx, lt, dur, first=None):
        """Ken Burns: slow 1.0 -> 1.08 zoom with a slight pan, alternating direction per scene."""
        key = ("photo", name)
        if key not in self.cache:
            im = Image.open(self.photos / name).convert("RGB")
            bw, bh = int(W * 1.1), int(H * 1.1)
            s = max(bw / im.width, bh / im.height)
            im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
            x, y = (im.width - bw) // 2, (im.height - bh) // 2
            self.cache[key] = im.crop((x, y, x + bw, y + bh))
        big = self.cache[key]
        p = clamp(lt / max(dur, 1))
        z = 1.0 + 0.08 * p
        wc, hc = big.width / z / 1.0, big.height / z / 1.0
        sx = (big.width - wc) / 2 * (1 + (0.6 if idx % 2 else -0.6) * p)
        sy = (big.height - hc) / 2
        fr = big.resize((W, H), Image.BILINEAR, box=(sx, sy, sx + wc, sy + hc))
        img.paste(fr.convert("RGBA"), (0, 0))
        img.alpha_composite(self.shade["title" if (idx == 0 if first is None else first) else "other"])

    def photo_credit(self, img, name, a):
        c = self.credits.get(name)
        if not c:
            return
        txt = f"Photo: {c['artist']} / Wikimedia Commons · {c['license']}"
        sp, _ = sprite(txt, self.credit_font, (205, 210, 225))
        img.alpha_composite(fade(sp, a * 0.85), (X0, 1850 - sp.height // 2))
        if c.get("what"):
            sp2, _ = sprite(c["what"], self.credit_font, (205, 210, 225))
            img.alpha_composite(fade(sp2, a * 0.85), (X0, 1850 - sp.height // 2 - sp2.height - 8))

    # helpers
    def text_c(self, img, text, fnt, fill, cy, a=1.0, dy=0, x=None):
        sp, (ox, oy) = sprite(text, fnt, fill)
        px = (W - sp.width) // 2 if x is None else x
        img.alpha_composite(fade(sp, a), (px, int(cy - sp.height / 2 + dy)))
        return sp.height

    def fit(self, text, size, weight, width=COLW):
        d = ImageDraw.Draw(Image.new("L", (1, 1)))
        while size > 40 and d.textlength(text, font=font(LAT, size, weight)) > width:
            size -= 6
        return font(LAT, size, weight)

    def chart_card(self, sc):
        key = sc["img"]
        if key not in self.cache:
            im = Image.open(self.charts / sc["img"]).convert("RGB")
            if sc.get("crop"):
                im = im.crop(tuple(sc["crop"]))
            pad = 22
            w = COLW - pad * 2
            h = int(im.height * w / im.width)
            if h > 900:
                h = 900
                w = int(im.width * h / im.height)
            im = im.resize((w, h), Image.LANCZOS)
            cw, ch = w + pad * 2, h + pad * 2
            m, off = 40, 18  # drop shadow margin and offset
            sh = Image.new("L", (cw + m * 2, ch + m * 2), 0)
            ImageDraw.Draw(sh).rounded_rectangle([m, m + off, m + cw, m + ch + off], 28, fill=170)
            sh = sh.filter(ImageFilter.GaussianBlur(18))
            card = Image.new("RGBA", sh.size, (0, 0, 0, 0))
            card.putalpha(sh)
            face = Image.new("RGBA", (cw, ch), (0, 0, 0, 0))
            ImageDraw.Draw(face).rounded_rectangle([0, 0, cw - 1, ch - 1], 28, fill=(255, 255, 255))
            face.paste(im, (pad, pad))
            ImageDraw.Draw(face).rounded_rectangle([0, 0, cw - 1, 7], 4, fill=ACCENT)  # accent top edge
            card.alpha_composite(face, (m, m))
            self.cache[key] = card
        return self.cache[key]

    def big_sprite(self, text, size_from=None):
        """Big accent number; '→' is drawn by hand (Noto Sans has no arrow glyph)."""
        if text in self.cache:
            return self.cache[text]
        parts = [p.strip() for p in text.split("→")]
        f = self.fit((size_from or text).replace("→", "  "), 230, "Black")
        sps = [sprite(p, f, ACCENT)[0] for p in parts]
        aw = int(f.size * 0.75) if len(parts) > 1 else 0
        gap = int(f.size * 0.18)
        w = sum(s.width for s in sps) + (aw + 2 * gap) * (len(parts) - 1)
        h = max(s.height for s in sps)
        out = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(out)
        x = 0
        for k, s in enumerate(sps):
            out.alpha_composite(s, (x, (h - s.height) // 2))
            x += s.width
            if k < len(sps) - 1:
                x += gap
                cy, t = h / 2, f.size * 0.09
                hx = x + aw - f.size * 0.3
                d.rectangle([x, cy - t / 2, hx + 2, cy + t / 2], fill=ACCENT)
                d.polygon([(hx, cy - f.size * 0.22), (x + aw, cy), (hx, cy + f.size * 0.22)], fill=ACCENT)
                x += aw + gap
        self.cache[text] = out
        return out

    def chip(self, img, text, cy, a):
        text = text.replace(" → ", " to ")
        f = self.fit(text, 40, "Bold", COLW - 80)
        d = ImageDraw.Draw(Image.new("L", (1, 1)))
        tw = d.textlength(text, font=f)
        w, h = int(tw + 64), 84
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=ACCENT)
        ld.text((w / 2, h / 2), text, font=f, fill=INK, anchor="mm")
        img.alpha_composite(fade(lay, a), ((W - w) // 2, int(cy - h / 2)))

    # scenes (lt = local time since scene start, dur = scene length)
    def title(self, img, sc, lt, dur):
        d = ImageDraw.Draw(img)
        a = ease(prog(lt, 0.2, 0.5))
        kt = self.kicker_text()
        kw = d.textlength(kt, font=self.kicker) + 6 * (len(kt) - 1)
        lay = Image.new("RGBA", (W, 60), (0, 0, 0, 0))
        spaced(ImageDraw.Draw(lay), ((W - kw) / 2, 4), kt, self.kicker, (0, 0, 0, 230), 6)
        lay = lay.filter(ImageFilter.GaussianBlur(5))  # dark halo so the kicker reads on bright photos
        spaced(ImageDraw.Draw(lay), ((W - kw) / 2, 4), kt, self.kicker, ACCENT, 6)
        img.alpha_composite(fade(lay, a), (0, 560))
        f = font(LAT, 96, "Black")
        lines = wrap(d, sc["head"], f, COLW)
        y = 700
        for j, ln in enumerate(lines):
            p = ease(prog(lt, 0.45 + j * 0.18, 0.6))
            self.text_c(img, ln, f, INK, y + 60, p, dy=(1 - p) * 50)
            y += 120
        p = ease(prog(lt, 0.9, 0.6))
        d.rectangle([W / 2 - 60 * p, y + 50, W / 2 + 60 * p, y + 58], fill=ACCENT)

    def stat(self, img, sc, lt, dur):
        p = ease(prog(lt, 0.15, 0.7))
        big = sc["big"]
        m = re.match(r"^([^\d]*)([\d.]+)(.*)$", big)
        if m and "→" not in big:  # count up to the number
            pre, num, post = m.groups()
            dec = len(num.split(".")[1]) if "." in num else 0
            v = float(num) * ease(prog(lt, 0.15, 1.05))
            sp = self.big_sprite(f"{pre}{v:.{dec}f}{post}", size_from=big)
        else:
            sp = self.big_sprite(big)
        s = 0.85 + 0.15 * p
        sp = sp.resize((max(1, int(sp.width * s)), max(1, int(sp.height * s))), Image.LANCZOS)
        img.alpha_composite(fade(sp, p), ((W - sp.width) // 2, int(760 - sp.height / 2)))
        d = ImageDraw.Draw(img)
        sf = font(LAT, 52, "SemiBold")
        y = 960
        for j, part in enumerate(sc["sub"].split(" · ")):
            for ln in wrap(d, part, sf, COLW):
                q = ease(prog(lt, 0.55 + j * 0.35, 0.5))
                self.text_c(img, ln, sf, INK if j == 0 else MUTED, y, q, dy=(1 - q) * 30)
                y += 72
            y += 20

    def chart(self, img, sc, lt, dur):
        card = self.chart_card(sc)
        p = ease(prog(lt, 0.0, 0.6))
        z = 1.0 + 0.04 * clamp(lt / max(dur, 1))  # slow push-in
        c = card.resize((int(card.width * z), int(card.height * z)), Image.BILINEAR)
        cy = 830
        img.alpha_composite(fade(c, p), ((W - c.width) // 2, int(cy - c.height / 2 + (1 - p) * 60)))
        q = ease(prog(lt, 0.7, 0.5))
        self.chip(img, sc["label"], cy + card.height / 2 + 90, q)

    def text(self, img, sc, lt, dur):
        d = ImageDraw.Draw(img)
        f = font(LAT, 76, "ExtraBold")
        blocks = [wrap(d, ln, f, COLW) for ln in sc["lines"]]
        total = sum(len(b) for b in blocks) * 96 + (len(blocks) - 1) * 60
        y = 820 - total / 2
        # reveal each line roughly when it is spoken
        n = len(blocks)
        for j, b in enumerate(blocks):
            p = ease(prog(lt, 0.3 + j * (dur - 1.0) / max(n, 1) * 0.8, 0.5))
            col = INK if j == 0 else ACCENT
            for ln in b:
                self.text_c(img, ln, f, col, y + 48, p, dy=(1 - p) * 40)
                y += 96
            y += 60

    def outro(self, img, sc, lt, dur):
        p = ease(prog(lt, 0.0, 0.9))
        r = rings_layer(RINGS, ACCENT, scale=0.7 + 0.5 * p, spin=lt * 12, width=4)
        img.alpha_composite(fade(r, p * 0.9), (0, 330))
        q = ease(prog(lt, 0.3, 0.6))
        self.text_c(img, "स्पर्श", font(DEV, 170, "ExtraBold"), INK, 870, q, dy=(1 - q) * 40)
        q = ease(prog(lt, 0.6, 0.5))
        self.text_c(img, "Nepal, explained.", font(LAT, 48, "SemiBold"), (200, 206, 224), 1030, q)
        q = ease(prog(lt, 0.9, 0.5))
        lab = f"Follow {config.HANDLE}"
        f = font(LAT, 46, "Bold")
        tw = ImageDraw.Draw(img).textlength(lab, font=f)
        w, h = int(tw + 90), 96
        lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        ld.rounded_rectangle([0, 0, w - 1, h - 1], 48, fill=ACCENT)
        ld.text((w / 2, h / 2), lab, font=f, fill=INK, anchor="mm")
        img.alpha_composite(fade(lay, q), ((W - w) // 2, 1240))
        self.text_c(img, self.s["source"], self.fit(self.s["source"], 30, "Medium"), MUTED, 1400, q)
        seen = []
        for s in self.s["scenes"]:
            ph = s.get("photo") or []
            for n in [ph] if isinstance(ph, (str, dict)) else ph:
                c = self.credits.get(n["file"] if isinstance(n, dict) else n)
                if c and (c["artist"], c["license"]) not in seen:
                    seen.append((c["artist"], c["license"]))
        if seen:
            txt = "Photos (Wikimedia Commons): " + " · ".join(f"{a} ({l})" for a, l in seen)
            f = font(LAT, 26, "Medium")
            y = 1480
            for ln in wrap(ImageDraw.Draw(img), txt, f, COLW):
                self.text_c(img, ln, f, MUTED, y, q)
                y += 38

    # chrome
    def kicker_text(self):
        if self.s.get("kicker"):
            return self.s["kicker"].upper()
        ser = self.s.get("series")
        if ser:
            ep = ser.get("ep")
            return f"HISTORY OF NEPAL · EP {ep}" if ep else "HISTORY OF NEPAL"
        return "NEPAL, EXPLAINED"

    def top_bar(self, img, t):
        d = ImageDraw.Draw(img)
        tw = d.textlength(config.BRAND.upper(), font=self.brand) + 9 * (len(config.BRAND) - 1)
        spaced(d, ((W - tw) / 2, 268), config.BRAND.upper(), self.brand, INK, 9)
        ser = self.s.get("series")
        if ser:  # episode tag under the brand, whole reel
            lab = f"EP {ser['ep']}" if ser.get("ep") else ser.get("tag", "SERIES")
            f = self.kicker
            w = int(d.textlength(lab, font=f) + 5 * (len(lab) - 1) + 56)
            lay = Image.new("RGBA", (w, 60), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.rounded_rectangle([0, 0, w - 1, 59], 30, fill=ACCENT)
            spaced(ld, (28, 9), lab, f, INK, 5)
            img.alpha_composite(lay, ((W - w) // 2, 322))

    def caption(self, img, t):
        st = CAP_STYLES[self.cap_style]
        for a, b, lines, real in self.caps:
            if not a <= t < b:
                continue
            f, lh, hi = self.cap_font, st["lh"], st["hi"]
            d = ImageDraw.Draw(img)
            words = [(k, w) for k, ln in enumerate(lines) for w in ln.split()]
            if real and len(real) == len(words):
                starts = real  # when each word is actually spoken
            else:  # estimate by word length
                w8 = [len(w) + 2 for _, w in words]
                tot, acc, starts = sum(w8), 0, []
                for x in w8:
                    starts.append(a + (b - a) * acc / tot)
                    acc += x
            now = max([j for j, s0 in enumerate(starts) if s0 <= t] or [0])
            sp = d.textlength(" ", font=f)
            pad = 40
            y0 = 1560 - len(lines) * lh / 2
            lay = Image.new("RGBA", (W, int(len(lines) * lh + 2 * pad)), (0, 0, 0, 0))
            shadow = Image.new("L", lay.size, 0)
            ld, sd = ImageDraw.Draw(lay), ImageDraw.Draw(shadow)
            for k, ln in enumerate(lines):
                row = [(j, w) for j, (kk, w) in enumerate(words) if kk == k]
                x = (W - d.textlength(ln, font=f)) / 2
                cy = pad + k * lh + lh / 2
                for j, w in row:
                    ww = d.textlength(w, font=f)
                    col, alpha, dy = INK, 255, 0
                    if st["mode"] == "karaoke" and j == now:
                        col = hi
                    elif st["mode"] == "reveal":
                        alpha = 255 if j <= now else 90
                        if NUM.search(w.lower()):
                            col = (255, 214, 10)
                    elif st["mode"] == "rise":
                        q = ease(clamp((t - starts[j]) / 0.14))
                        if j > now:
                            q = 0
                        alpha, dy = int(255 * q), (1 - q) * 22
                        if NUM.search(w.lower()):
                            col = hi
                    if alpha:
                        sd.text((x + 4, cy + dy + 6), w, font=f, fill=int(alpha * 0.85), anchor="lm")
                        ld.text((x, cy + dy), w, font=f, fill=col + (alpha,), anchor="lm",
                                stroke_width=st["stroke"], stroke_fill=(8, 10, 20, alpha))
                    x += ww + sp
            shadow = shadow.filter(ImageFilter.GaussianBlur(10 if st["stroke"] else 14))
            out = Image.new("RGBA", lay.size, (0, 0, 0, 0))
            out.paste((0, 0, 0, 255), (0, 0), shadow)
            if not st["stroke"]:  # stronger soft shadow when there is no outline
                out.alpha_composite(out.copy())
            out.alpha_composite(lay)
            q = ease(clamp((t - a) / 0.12))
            img.alpha_composite(fade(out, q), (0, int(y0 - pad + (1 - q) * 14)))
            return

    def frame(self, i):
        t = i / FPS
        img = self.base.convert("RGBA")
        idx = next(k for k, (a, b) in enumerate(self.scenes) if a <= t < b or k == len(self.scenes) - 1)
        a, b = self.scenes[idx]
        sc = self.s["scenes"][idx]
        lt = t - a
        photo, pl, ps, pd, prev, prev_d = self.pick_photo(sc, idx, lt, b - a)
        if photo:
            self.photo_bg(img, photo, idx * 7 + pl, lt - ps, pd, idx == 0)
            if prev and lt - ps < 0.5:  # crossfade from the last photo
                old = self.base.convert("RGBA")
                self.photo_bg(old, prev, idx * 7 + pl - 1, prev_d, prev_d, idx == 0)
                img.alpha_composite(fade(old, 1 - ease((lt - ps) / 0.5)))
        else:
            img.alpha_composite(self.glow)
        # faint drifting rings behind content
        img.alpha_composite(fade(rings_layer(RINGS, BG, scale=1.25, spin=t * 3, width=2),
                                 0.15 if photo else 0.35), (0, 560))
        # scene on its own layer, punched in at each cut
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        getattr(self, sc["kind"])(lay, sc, lt, b - a)
        if idx and lt < 0.35:
            z = 1.06 - 0.06 * ease(lt / 0.35)
            zw, zh = int(W * z), int(H * z)
            lay = lay.resize((zw, zh), Image.BILINEAR).crop(((zw - W) // 2, (zh - H) // 2, (zw - W) // 2 + W, (zh - H) // 2 + H))
        img.alpha_composite(lay)
        if photo:
            self.photo_credit(img, photo, ease(prog(lt - ps, 0.4, 0.5)))
        self.top_bar(img, t)
        if sc["kind"] != "outro":
            self.caption(img, t)
        out = img.convert("RGB")
        # flash-wipe at each cut
        if idx and lt < 0.25:
            out = Image.blend(out, Image.new("RGB", (W, H), ACCENT), 0.45 * (1 - lt / 0.25))
        out = Image.blend(out, self.grain[i % 4], 0.035)
        if t > self.end - 0.25:
            out = Image.blend(out, Image.new("RGB", (W, H), (0, 0, 0)), 0.6 * clamp((t - (self.end - 0.25)) / 0.25))
        return out


def make(script_path, preview=True):
    script = json.loads(Path(script_path).read_text())
    slug = script["slug"]
    out_dir = config.ROOT / "drafts" / slug
    voice_dir = out_dir / "voice"
    scenes, caps, placed, end, spoken = timeline(script, voice_dir, script.get("captions", "pop"))
    n = int(end * SR) + SR
    voice = np.zeros(n, np.float32)
    for t, x in placed:
        s = int(t * SR)
        voice[s:s + len(x)] += x
    pk = np.abs(voice).max() or 1
    voice *= 0.9 / pk
    with tempfile.TemporaryDirectory() as tmp:
        mw = Path(tmp) / "music.wav"
        mood = script.get("mood", "calm")
        if mood == "story":
            score.make(mw, end, [a for a, _ in scenes])
        else:
            music.make(mw, end, mood)
        m = load_mono(mw)[:n]
        # duck music under the voice
        env = np.convolve(np.abs(voice), np.ones(SR // 10) / (SR // 10), "same")
        duck = np.where(env > 0.02, 0.13, 0.30)
        duck = np.convolve(duck, np.ones(SR // 5) / (SR // 5), "same")
        mix = voice.copy()
        mix[:len(m)] += m * duck[:len(m)]
        mix *= 0.95 / (np.abs(mix).max() or 1)
        aw = Path(tmp) / "mix.wav"
        save_wav(aw, mix[:int(end * SR)])

        out = out_dir / f"{slug}.mp4"
        cmd = [FF, "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", str(aw), "-map", "0:v", "-map", "1:a",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high",
               "-pix_fmt", "yuv420p", "-color_range", "tv",
               "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
               "-shortest", "-movflags", "+faststart", str(out)]
        r = Explainer(script, scenes, caps, end, spoken)
        want = {int((a + min(2.5, (b - a) * 0.6)) * FPS): k for k, (a, b) in enumerate(scenes)} if preview else {}
        p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stderr=subprocess.PIPE)
        for i in range(int(end * FPS)):
            f = r.frame(i)
            if i in want:
                f.save(out_dir / f"still-{want[i]:02d}.png")
            p.stdin.write(f.tobytes())
        p.stdin.close()
        err = p.stderr.read().decode()
        if p.wait() != 0:
            raise RuntimeError(f"ffmpeg failed: {err[-500:]}")
    print(f"{out}  {end:.1f}s")
    return out


if __name__ == "__main__":
    # Nepali text needs raqm. Homebrew's libraqm is only found if the path is set before Python starts.
    from PIL import features
    import os
    if not features.check("raqm") and not os.environ.get("_RAQM_RETRY") and Path("/opt/homebrew/lib").exists():
        os.environ["DYLD_FALLBACK_LIBRARY_PATH"] = "/opt/homebrew/lib"
        os.environ["_RAQM_RETRY"] = "1"
        os.execv(sys.executable, [sys.executable, "-m", "bot.explainer", *sys.argv[1:]])
    if not features.check("raqm"):
        sys.exit("Pillow has no raqm, so Nepali text would render wrongly. Install libraqm (brew install libraqm).")
    make(sys.argv[1])
