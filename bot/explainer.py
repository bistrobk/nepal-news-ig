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

from bot import config, era, music, score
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
NUMCOL = (255, 214, 10)
THEME = None
SECOND = (200, 206, 224)  # tagline under the outro wordmark
FOREST2 = (20, 64, 47)


def apply_theme(name):
    """Swap the module palette before Explainer() is built. Only 'sparsha' for now."""
    global BG, INK, MUTED, RULE, RINGS, ACCENT, NUMCOL, THEME, SECOND
    if name != "sparsha":
        return
    THEME = name
    BG, INK, MUTED = (11, 42, 31), (242, 237, 228), (110, 133, 121)
    RULE = RINGS = FOREST2
    ACCENT, NUMCOL, SECOND = (255, 74, 43), (255, 112, 84), (185, 220, 203)
    CAP_STYLES["punch"]["hi"] = ACCENT
    CAP_STYLES["clean"]["hi"] = INK


WM_WORD, WM_HTOP, WM_TH = 1.798, 0.638, 0.094


def wordmark(F, frac=1.0, dot=1.0, ext=0.5):
    """Sparsha wordmark as an RGBA layer: स्पर्श, a bone bar that draws out, then the vermilion dot.
    Returns (layer, baseline_y_in_layer)."""
    r = 0.085 * F
    w, h = int((WM_WORD + ext) * F + 4 * r), int(1.35 * F)
    lay = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    x0, b = 2, int(1.0 * F)
    d.text((x0, b), "स्पर्श", font=font("AnekDevanagari-SemiBold.ttf", int(F), None), fill=INK, anchor="ls")
    top = b - WM_HTOP * F
    bx0 = x0 + 0.30 * F
    full = (WM_WORD + ext - 0.30) * F
    bl = (WM_WORD - 0.30) * F + ext * F * clamp(frac)  # the word's own bar is always there; the tail draws out
    d.rectangle([bx0, top, bx0 + bl, top + WM_TH * F], fill=INK)
    if dot > 0:
        cx, cy = bx0 + full + 0.95 * r, top + 0.047 * F
        rr = r * (0.6 + 0.4 * clamp(dot))
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=ACCENT + (int(255 * clamp(dot)),))
    return lay, b

# ---------- motion helpers (used by the opt-in "motion" look in bot/motion.py) ----------

def ease_out_back(p, s=1.4):
    """0 -> 1 with a small overshoot (s=1.4 peaks near 1.07). For pops."""
    p = clamp(p) - 1
    return 1 + (s + 1) * p ** 3 + s * p ** 2


def ease_in_out(p):
    """Cubic ease-in-out. For camera moves."""
    p = clamp(p)
    return 4 * p ** 3 if p < .5 else 1 - (-2 * p + 2) ** 3 / 2


def ease_in(p):
    """Cubic ease-in. For exits."""
    return clamp(p) ** 3


_GLYPHS = "ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#/+*"


def typewriter_decode(text, t, cps=25, scramble=3, seed=0, glyphs=_GLYPHS):
    """Text as it looks t seconds after it starts decoding: settled letters on the left,
    a few random glyphs ahead of them (they change every frame). Spaces stay spaces."""
    if t <= 0:
        return ""
    n = int(t * cps)
    if n >= len(text):
        return text
    r = np.random.default_rng(seed * 7919 + int(t * FPS))
    tail = "".join(c if c == " " else glyphs[r.integers(len(glyphs))] for c in text[n:n + scramble])
    return text[:n] + tail


def dotted_line_draw(d, pts, p, fill, width=4, dash=12, gap=10, offset=0.0, arrow=18):
    """Draw the first p (0..1) of a dotted polyline on ImageDraw d, with an arrowhead at the moving tip.
    offset shifts the dashes (animate it for a marching line)."""
    pts = [tuple(map(float, q)) for q in pts]
    seg = [np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
    total = sum(seg)
    if p <= 0 or total <= 0:
        return None
    upto = total * clamp(p)
    per = dash + gap
    s0 = -(offset % per)
    tip, ang, run = pts[0], 0.0, 0.0
    for (a, b), L in zip(zip(pts, pts[1:]), seg):
        if L <= 0:
            continue
        ux, uy = (b[0] - a[0]) / L, (b[1] - a[1]) / L
        end = min(L, upto - run)
        if end <= 0:
            break
        s = s0 + np.ceil((run - s0) / per) * per - run if run > s0 else s0 - run
        s = max(s, -dash)
        while s < end:
            u0, u1 = max(s, 0), min(s + dash, end)
            if u1 > u0:
                d.line([(a[0] + ux * u0, a[1] + uy * u0), (a[0] + ux * u1, a[1] + uy * u1)], fill=fill, width=width)
            s += per
        tip, ang = (a[0] + ux * end, a[1] + uy * end), np.arctan2(uy, ux)
        run += L
    if arrow:
        c, sn = np.cos(ang), np.sin(ang)
        bx, by = tip[0] - c * arrow, tip[1] - sn * arrow
        d.polygon([tip, (bx - sn * arrow * .55, by + c * arrow * .55), (bx + sn * arrow * .55, by - c * arrow * .55)], fill=fill)
    return tip


def camera(scale, cx, cy, ox=W / 2, oy=900):
    """World -> screen mapping: world point (cx, cy) lands on screen (ox, oy), zoomed by scale.
    Returns f(x, y) -> (sx, sy); f.scale holds the zoom."""
    def f(x, y):
        return ox + (x - cx) * scale, oy + (y - cy) * scale
    f.scale, f.cx, f.cy = scale, cx, cy
    return f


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


# voice: rumble cut, less mud, more presence, de-ess, even level.  music: ducked by the voice.
VOICE_CHAIN = ("highpass=f=80,equalizer=f=250:t=q:w=1:g=-3,equalizer=f=3500:t=q:w=1.2:g=3,"
               "deesser=i=0.4,acompressor=threshold=-18dB:ratio=3:attack=5:release=80:makeup=2")


def mix_audio(voice_wav, music_wav, out_wav, end, music_gain=0.22):
    """Voice chain + sidechain duck + two-pass loudnorm to -14 LUFS / -1.5 dBTP. Stereo 44.1k."""
    graph = (f"[0:a]aformat=sample_rates={SR}:channel_layouts=stereo,{VOICE_CHAIN},asplit=2[v][key];"
             f"[1:a]aformat=sample_rates={SR}:channel_layouts=stereo,volume={music_gain}[m];"
             "[m][key]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=300[md];"
             "[v][md]amix=inputs=2:normalize=0,atrim=0:" + f"{end:.3f}[mix]")
    pre = Path(out_wav).with_name("premix.wav")
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(voice_wav), "-i", str(music_wav),
                    "-filter_complex", graph, "-map", "[mix]", "-c:a", "pcm_s16le", str(pre)], check=True)
    ln = "loudnorm=I=-14:TP=-1.5:LRA=11"
    err = subprocess.run([FF, "-hide_banner", "-i", str(pre), "-af", ln + ":print_format=json", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    st = json.loads(err[err.rindex("{"):err.rindex("}") + 1])
    ln += (f":measured_I={st['input_i']}:measured_TP={st['input_tp']}:measured_LRA={st['input_lra']}"
           f":measured_thresh={st['input_thresh']}:offset={st['target_offset']}:linear=true")
    subprocess.run([FF, "-y", "-loglevel", "error", "-i", str(pre), "-af", ln, "-ar", str(SR), "-ac", "2",
                    "-c:a", "pcm_s16le", str(out_wav)], check=True)
    return out_wav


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
    gap = float(script.get("gap", GAP))  # optional slower pacing: longer pause between lines
    scene_gap = float(script.get("scene_gap", SCENE_GAP))
    t = LEAD
    scenes, caps, placed, spoken = [], [], [], []
    for i, sc in enumerate(script["scenes"]):
        start = t if i else 0.0
        t += 0.35
        t += float(sc.get("lead", 0))  # optional silent pause before the voice (e.g. hold a title card)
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
            t += dur + gap
        t += scene_gap + float(sc.get("hold", 0))  # optional silent hold so visuals can finish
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
    i0 = 0
    for k, p in enumerate(ph):
        cue = isinstance(p, dict) and p.get("at")
        if not cue:
            continue
        for i in range(i0, len(heard)):
            if _key(heard[i][0]) == _key(cue):
                at[k] = max(0.0, heard[i][1] - 0.2)
                i0 = i + 1
                break
        else:
            print(f"cue word not heard: {cue!r}")
    if at[0] is None:
        at[0] = 0.0
    # spread un-cued photos evenly between known neighbours
    known = [k for k in range(len(at)) if at[k] is not None] + [len(at)]
    for a, b in zip(known, known[1:]):
        lo, hi = at[a], (at[b] if b < len(at) else dur)
        for k in range(a + 1, b):
            at[k] = lo + (hi - lo) * (k - a) / (b - a)
    ends = at[1:] + [dur]
    for k, p in enumerate(ph):  # "until": the photo leaves at this time (seconds into the scene)
        if isinstance(p, dict) and p.get("until"):
            ends[k] = min(ends[k], p["until"])
    return [(n, s, max(e - s, 0.01)) for n, s, e in zip(names, at, ends)]


# ---------- drawing ----------

def _torn(w, h, seed, j=7, step=22):
    """Jagged polygon around a w x h box: torn paper edge."""
    r = np.random.default_rng(seed)
    pts = []
    for x in range(0, w + 1, step):
        pts.append((x, r.uniform(0, j)))
    for y in range(0, h + 1, step):
        pts.append((w - r.uniform(0, j), y))
    for x in range(w, -1, -step):
        pts.append((x, h - r.uniform(0, j)))
    for y in range(h, -1, -step):
        pts.append((r.uniform(0, j), y))
    return pts


def _seed(s):
    return sum(map(ord, str(s)))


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
        self.look = script.get("look")
        # "clean" photos (e.g. a painting) show full colour over the animation, no tint
        self.clean, self.until, self.photo_q = set(), set(), {}
        for sc in script["scenes"]:
            ph = sc.get("photo") or []
            for q in [ph] if isinstance(ph, (str, dict)) else ph:
                if isinstance(q, dict) and q.get("clean"):
                    self.clean.add(q["file"])
                    if q.get("until"):
                        self.until.add(q["file"])
                    if q.get("q"):
                        self.photo_q[q["file"]] = q["q"]
        self._strip = False
        if self.look == "collage":
            self.base = self._paper()

    def _paper(self):
        """Cream paper with flat colour blobs and a torn forest band at the top (collage look)."""
        r = np.random.default_rng(7)
        a = np.full((H, W, 3), (238, 230, 214), np.float32) + r.normal(0, 4, (H, W, 1))
        img = Image.fromarray(np.clip(a, 0, 255).astype(np.uint8)).convert("RGBA")
        d = ImageDraw.Draw(img)
        for (cx, cy, rx, ry), col in (((W * .72, 1260, 330, 290), SECOND), ((W * .2, 1080, 210, 180), (245, 190, 170)),
                                      ((W * .15, 1700, 170, 140), SECOND)):
            q = np.random.default_rng(int(cx + cy))
            pts = []
            for k in range(14):
                t = k / 14 * 2 * np.pi
                f = q.uniform(0.85, 1.12)
                pts.append((cx + np.cos(t) * rx * f, cy + np.sin(t) * ry * f))
            d.polygon(pts, fill=col)
        for hgt, col, sd in ((452, (252, 249, 242), 3), (430, BG, 5)):
            m = Image.new("L", (W + 40, hgt + 40), 0)
            ImageDraw.Draw(m).polygon([(x, y) for x, y in _torn(W + 40, hgt + 40, sd, j=16, step=26)], fill=255)
            m = m.crop((20, 0, W + 20, hgt + 20))
            img.paste(col, (0, -20), m)
        return img.convert("RGB")

    def strip(self, text, fnt, fill):
        """Text on a torn paper strip with a soft shadow, slightly tilted."""
        key = ("strip", text, fnt.size, fill)
        if key in self.cache:
            return self.cache[key]
        if fill == ACCENT:
            tc, bg = INK, ACCENT
        elif fill == INK:
            tc, bg = BG, (252, 249, 242)
        else:
            tc, bg = fill, (252, 249, 242)
        sp, _ = sprite(text, fnt, tc)
        px, py = 30, 12
        w, h = sp.width + 2 * px, sp.height + 2 * py
        sd = _seed(text)
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).polygon(_torn(w, h, sd, j=6, step=14), fill=255)
        pad = 24
        out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        sh = Image.new("L", out.size, 0)
        sh.paste(m, (pad + 4, pad + 8))
        sh = sh.filter(ImageFilter.GaussianBlur(6)).point(lambda v: int(v * 0.35))
        out.paste((20, 30, 25, 255), (0, 0), sh)
        paper = Image.new("RGBA", (w, h), bg + (255,))
        paper.putalpha(m)
        out.alpha_composite(paper, (pad, pad))
        out.alpha_composite(sp, (pad + px, pad + py))
        out = out.rotate(((sd % 5) - 2) * 0.6, Image.BICUBIC, expand=True)
        self.cache[key] = out
        return out

    def cutout(self, name):
        """Photo cut out with a thick torn sticker border, shadow and a tilt."""
        key = ("cut", name)
        if key in self.cache:
            return self.cache[key]
        im = Image.open(self.photos / name).convert("RGB")
        cw, ch = 560, 470
        s = max(cw / im.width, ch / im.height)
        im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
        x, y = (im.width - cw) // 2, (im.height - ch) // 2
        im = im.crop((x, y, x + cw, y + ch))
        sd = _seed(name)
        b = 18
        w, h = cw + 2 * b, ch + 2 * b
        m = Image.new("L", (w, h), 0)
        ImageDraw.Draw(m).polygon(_torn(w, h, sd, j=9, step=18), fill=255)
        pad = 40
        out = Image.new("RGBA", (w + 2 * pad, h + 2 * pad), (0, 0, 0, 0))
        sh = Image.new("L", out.size, 0)
        sh.paste(m, (pad + 6, pad + 12))
        sh = sh.filter(ImageFilter.GaussianBlur(10)).point(lambda v: int(v * 0.4))
        out.paste((20, 30, 25, 255), (0, 0), sh)
        border = [(252, 249, 242), ACCENT, SECOND][sd % 3]
        card = Image.new("RGBA", (w, h), border + (255,))
        card.putalpha(m)
        out.alpha_composite(card, (pad, pad))
        out.paste(im, (pad + b, pad + b))
        out = out.rotate((sd % 9) - 4, Image.BICUBIC, expand=True)
        self.cache[key] = out
        return out

    def draw_collage(self, img, idx, lt, dur):
        """Photos pile up: each new cut-out pops in front, older ones shrink and slide aside."""
        sl = [x for x in (self.slots.get(idx) or []) if x[1] <= lt][-4:]
        if not sl:
            return
        z = 1 + 0.05 * clamp(lt / max(dur, 0.1))
        if getattr(self, "_corner", False):
            allsl = self.slots.get(idx) or []
            n0 = len(allsl) - len(sl) + (len(allsl) > 4) * 0
            for k, (name, s0, ln) in enumerate(sl):
                gk = allsl.index((name, s0, ln))
                r = sum(ease(prog(lt, s1, 0.45)) for _, s1, _ in sl[k + 1:])
                u = lt - s0
                q = clamp(u / 0.5) - 1
                pop = 1 + 2.70158 * q ** 3 + 1.70158 * q ** 2
                a = min(1.0, u * 4) * clamp(2 - r)
                if a <= 0:
                    continue
                side = 1 if (gk + idx) % 2 else -1
                sc = (0.45 - 0.08 * clamp(r)) * (0.5 + 0.5 * pop)
                c = self.cutout(name)
                c = c.resize((max(1, int(c.width * sc)), max(1, int(c.height * sc))), Image.BILINEAR)
                fl = 8 * np.sin(lt * 1.6 + gk)
                cx = W / 2 + side * (330 + 30 * clamp(r)) + side * 120 * (1 - ease(clamp(u / 0.5)))
                cy = min(1265, self._cardbot - 20) + fl - 30 * clamp(r)
                img.alpha_composite(fade(c, a), (int(cx - c.width / 2), int(cy - c.height / 2)))
            return
        for k, (name, s0, ln) in enumerate(sl):
            r = sum(ease(prog(lt, s1, 0.45)) for _, s1, _ in sl[k + 1:])
            u = lt - s0
            q = clamp(u / 0.45) - 1
            pop = 1 + 2.70158 * q ** 3 + 1.70158 * q ** 2
            sc = z * (1 - 0.13 * r) * (0.6 + 0.4 * pop)
            a = min(1.0, u * 3) * clamp(3 - r)
            if a <= 0 or sc <= 0.05:
                continue
            c = self.cutout(name)
            c = c.resize((max(1, int(c.width * sc)), max(1, int(c.height * sc))), Image.BILINEAR)
            side = -1 if (k + len(sl)) % 2 else 1
            cx, cy = W / 2 + side * 150 * r, 1290 - 50 * r
            img.alpha_composite(fade(c, a), (int(cx - c.width / 2), int(cy - c.height / 2)))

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
        if lt < sl[0][1]:
            return None, 0, 0.0, dur, None, 0.0
        k = max(j for j, (_, s0, _) in enumerate(sl) if s0 <= lt)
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
        txt = f"{c.get('kind', 'Photo')}: {c['artist']} / Wikimedia Commons · {c['license']}"
        cc = (60, 70, 60) if self.look == "collage" else (205, 210, 225)
        sp, _ = sprite(txt, self.credit_font, cc)
        img.alpha_composite(fade(sp, a * 0.85), (X0, 1850 - sp.height // 2))
        if c.get("what"):
            sp2, _ = sprite(c["what"], self.credit_font, cc)
            img.alpha_composite(fade(sp2, a * 0.85), (X0, 1850 - sp.height // 2 - sp2.height - 8))

    # helpers
    def text_c(self, img, text, fnt, fill, cy, a=1.0, dy=0, x=None):
        if self._strip:
            sp = self.strip(text, fnt, fill)
        else:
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
        if self.look == "collage":  # sticker: white outline and a hard forest shadow
            al = out.getchannel("A")
            sm = al.resize((max(1, al.width // 4), max(1, al.height // 4)), Image.BILINEAR).filter(ImageFilter.MaxFilter(7))
            ol = sm.resize(al.size, Image.BILINEAR).point(lambda v: 255 if v > 40 else 0).filter(ImageFilter.GaussianBlur(1.5))
            o = 28
            st = Image.new("RGBA", (out.width + 2 * o + 12, out.height + 2 * o + 12), (0, 0, 0, 0))
            st.paste(BG + (255,), (o + 10, o + 12), ol)
            st.paste((252, 249, 242, 255), (o, o), ol)
            st.alpha_composite(out, (o, o))
            out = st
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
        if self.look != "collage":
            spaced(ImageDraw.Draw(lay), ((W - kw) / 2, 4), kt, self.kicker, (0, 0, 0, 230), 6)
            lay = lay.filter(ImageFilter.GaussianBlur(5))  # dark halo so the kicker reads on bright photos
        spaced(ImageDraw.Draw(lay), ((W - kw) / 2, 4), kt, self.kicker, ACCENT, 6)
        up = 90 if self.look == "collage" else 0  # collage: sit higher, closer to the top bar
        img.alpha_composite(fade(lay, a), (0, 560 - up))
        f = font(LAT, 96, "Black")
        lines = wrap(d, sc["head"], f, COLW)
        y = 700 - up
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

    def _cue(self, word, frac, dur):
        """Seconds into the current scene when `word` is spoken, else a fraction of the scene."""
        for w, s in self.spoken[self._idx] if self._idx < len(self.spoken) else []:
            if _key(w).startswith(word):
                return s
        return frac * dur

    def geology(self, img, sc, lt, dur):
        """Counter to a million years, then a valley cross-section: rivers run south, rock rises, a lake fills."""
        tm = self._cue("million", 0.45, dur)
        tr = self._cue("rock", 0.75, dur)
        tb = max(self._cue("blocked", 0.82, dur), tr + 0.6)
        # counter lands on the word "million"
        p = ease(prog(lt, 0.3, max(0.6, tm + 0.2 - 0.3)))
        a = ease(prog(lt, 0.1, 0.4))
        self.text_c(img, f"{int(round(1_000_000 * p)):,}", font(LAT, 150, "Black"), NUMCOL, 500, a, dy=(1 - a) * 30)
        lab = "YEARS AGO"
        kf = font(LAT, 34, "Bold")
        d = ImageDraw.Draw(img)
        kw = d.textlength(lab, font=kf) + 8 * (len(lab) - 1)
        q = ease(prog(lt, 0.5, 0.5))
        lay = Image.new("RGBA", (W, 50), (0, 0, 0, 0))
        spaced(ImageDraw.Draw(lay), ((W - kw) / 2, 0), lab, kf, MUTED, 8)
        img.alpha_composite(fade(lay, q), (0, 600))

        # the cross-section panel (north on the left, south on the right)
        PW, PH = 880, 600
        pa = ease(prog(lt, 0.6, 0.6))
        if pa <= 0:
            return
        pan = Image.new("RGBA", (PW, PH), BG + (235,))
        pd = ImageDraw.Draw(pan)
        ground = [(0, 150), (90, 120), (170, 190), (250, 330), (320, 420), (600, 432), (690, 445), (880, 470)]
        floor_y = 432
        rise = ease(prog(lt, tr, 0.9))
        stop = ease(prog(lt, tb, 0.5))
        fill = ease(prog(lt, tb + 0.3, min(2.6, max(0.8, dur - tb - 0.6))))
        level = floor_y - 8 - fill * 150
        # lake water sits under the ground layer, so the hills clip it
        if fill > 0:
            wl = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
            wd = ImageDraw.Draw(wl)
            pts = [(x, level + 5 * np.sin(x / 38 + lt * 3)) for x in range(0, 742, 6)]
            wd.polygon(pts + [(742, PH), (0, PH)], fill=SECOND + (200,))
            wd.line(pts, fill=INK + (230,), width=4)
            pan.alpha_composite(wl)
        pd.polygon(ground + [(PW, PH), (0, PH)], fill=(24, 74, 54))
        for k, off in enumerate((50, 100, 150)):  # rock strata
            pd.line([(x, y + off) for x, y in ground], fill=(31, 88, 65) if k % 2 == 0 else (19, 60, 44), width=6)
        pd.line(ground, fill=MUTED, width=4)
        # rivers flowing south: dashes that move right, slow to a stop once blocked
        path = [(x, y - 10) for x, y in ground[3:]]
        seg = [np.hypot(x2 - x1, y2 - y1) for (x1, y1), (x2, y2) in zip(path, path[1:])]
        total = sum(seg)
        speed_t = lt if lt < tb else tb + (1 - np.exp(-(lt - tb) * 3)) / 3
        phase = (speed_t * 140) % 70

        def at(s):
            for (x1, y1), (x2, y2), L in zip(path, path[1:], seg):
                if s <= L:
                    u = s / L
                    return x1 + (x2 - x1) * u, y1 + (y2 - y1) * u
                s -= L
            return path[-1]
        ra = 1 - fill  # the river disappears under the lake
        s = phase - 70
        while s < total:
            s0, s1 = max(0, s), min(total, s + 40)
            if s1 > s0:
                x0, _ = at(s0)
                down = x0 > 760  # downstream of the ridge dries up once blocked
                al = ra * (1 - stop if down else 1)
                if al > 0.02:
                    pd.line([at(s0), at(s1)], fill=SECOND + (int(255 * al),), width=10)
            s += 70
        if ra > 0.3:
            pd.text((300, 380), "RIVERS", font=font(LAT, 28, "Bold"), fill=SECOND + (int(255 * min(1, (ra - 0.3) * 2)),), anchor="ls")
            for k in range(3):  # small arrows pointing south
                ax = 470 + k * 60
                pd.polygon([(ax, 395), (ax + 16, 404), (ax, 413)], fill=SECOND + (int(200 * ra),))
        # moving rock rises at the southern gap
        if rise > 0:
            top = 470 - rise * 210
            pd.polygon([(660, PH), (660, 520), (712, top + 30), (752, top), (800, top + 22), (850, 520), (850, PH)],
                       fill=ACCENT)
            pd.line([(712, top + 30), (752, top), (800, top + 22)], fill=NUMCOL, width=4)
            ta = ease(prog(lt, tr + 0.3, 0.4)) * (1 - stop * 0.0)
            pd.text((755, top - 24), "MOVING ROCK", font=font(LAT, 28, "Bold"), fill=ACCENT[:3] + (int(255 * ta),), anchor="ms")
            if lt < tr + 1.2:  # push arrows under the ridge
                for k in (-1, 1):
                    ax = 755 + k * 40
                    yy = 560 - 40 * ((lt * 2) % 1)
                    pd.polygon([(ax - 12, yy + 14), (ax, yy), (ax + 12, yy + 14)], fill=INK + (int(160 * rise),))
        # blocked: a cross where the river used to leave
        if stop > 0 and fill < 0.6:
            xa = 1 - fill / 0.6
            r = 30 * (0.6 + 0.4 * ease(prog(lt, tb, 0.3)))
            cx, cy = 640, 400
            pd.ellipse([cx - r, cy - r, cx + r, cy + r], fill=INK + (int(255 * xa * stop),))
            k = r * 0.45
            pd.line([(cx - k, cy - k), (cx + k, cy + k)], fill=ACCENT + (int(255 * xa * stop),), width=7)
            pd.line([(cx - k, cy + k), (cx + k, cy - k)], fill=ACCENT + (int(255 * xa * stop),), width=7)
        # lake label
        la = ease(prog(fill, 0.45, 0.4))
        if la > 0:
            pd.text((440, level + 70), "KATHMANDU LAKE", font=font(LAT, 40, "Black"), fill=BG + (int(255 * la),), anchor="ms")
        # compass letters
        nf = font(LAT, 30, "Bold")
        pd.text((36, 56), "N", font=nf, fill=MUTED, anchor="ls")
        pd.text((PW - 36, 56), "S", font=nf, fill=MUTED, anchor="rs")
        pd.text((PW / 2, 56), "CROSS-SECTION", font=font(LAT, 24, "Bold"), fill=MUTED, anchor="ms")
        self._panel_out(img, pan, pa)

        # chips explain each step
        steps = [(0.9, "Rivers flow south"), (tr, "Moving rock rises"), (tb, "Rivers blocked"),
                 (tb + 1.1, "A lake fills the valley")]
        for k, (t0, txt) in enumerate(steps):
            t1 = steps[k + 1][0] if k + 1 < len(steps) else 1e9
            ca = ease(prog(lt, t0, 0.25)) * (1 - ease(prog(lt, t1, 0.25)))
            if ca > 0:
                self.chip(img, txt, 1410, ca)

    # ---------- animation-first scenes (photos sit behind as backdrop) ----------
    PW, PH = 880, 600

    def _pan(self, ph=None):
        return Image.new("RGBA", (self.PW, ph or self.PH), BG + ((0,) if self.look == "collage" else (235,)))

    def _panel_out(self, img, pan, pa, y=670, dx=0, dy=0):
        """Blow the animation up edge to edge so it is the main picture, feathered top and bottom."""
        PW, PH = pan.size
        if self.look == "collage":
            return self._panel_card(img, pan, pa, y, dx, dy)
        bh = int(PH * W / PW)
        big = pan.resize((W, bh), Image.BICUBIC)
        f = 36
        ramp = np.ones(bh, np.float32)
        ramp[:f] = np.linspace(0, 1, f)
        ramp[-f:] = np.linspace(1, 0, f)
        big.putalpha(Image.fromarray((np.asarray(big.getchannel("A"), np.float32) * ramp[:, None]).astype(np.uint8)))
        top = y - (bh - PH) // 2
        img.alpha_composite(fade(big, pa), (int(dx), int(top + (1 - pa) * 40 + dy)))

    def _card_photo(self, name, cw, ch, p):
        """Photo cover-cropped to the card, slow zoom (p 0 -> 1)."""
        key = ("cphoto", name, cw, ch)
        if key not in self.cache:
            im = Image.open(self.photos / name).convert("RGB")
            bw, bh = int(cw * 1.12), int(ch * 1.12)
            s = max(bw / im.width, bh / im.height)
            im = im.resize((int(im.width * s + 1), int(im.height * s + 1)), Image.LANCZOS)
            x, y = (im.width - bw) // 2, (im.height - bh) // 2
            self.cache[key] = im.crop((x, y, x + bw, y + bh))
        big = self.cache[key]
        z = 1.12 - 0.1 * clamp(p)
        ww, hh = cw * z, ch * z
        x0, y0 = (big.width - ww) / 2, (big.height - hh) / 2
        return big.resize((cw, ch), Image.BILINEAR, box=(x0, y0, x0 + ww, y0 + hh)).convert("RGBA")

    def _card_back(self, cw, ch):
        """Inside of the card: the scene's photo (crossfading on its cue word), tinted dark so the drawing reads."""
        back = Image.new("RGBA", (cw, ch), BG + (255,))
        ph = getattr(self, "_ph", None)
        if not ph or not ph[0] or not self.photos:
            return back
        name, ps, pd, prev, prev_d = ph
        if name in self.clean:
            return back
        lt = self._lt
        if prev:
            back.alpha_composite(self._card_photo(prev, cw, ch, 1.0))
        u = lt - ps
        cur = self._card_photo(name, cw, ch, u / max(pd, 4.0))
        back.alpha_composite(fade(cur, ease(clamp(u / 0.5)) if prev else min(1.0, 0.3 + u / 0.6)))
        key = ("ctint", cw, ch)
        if key not in self.cache:
            al = np.interp(np.arange(ch), [0, ch * 0.5, ch], [0.38, 0.5, 0.8])
            col = np.zeros((ch, cw, 4), np.uint8)
            col[..., :3] = BG
            col[..., 3] = (al * 255).astype(np.uint8)[:, None]
            self.cache[key] = Image.fromarray(col, "RGBA")
        back.alpha_composite(self.cache[key])
        return back

    BOT = 1440  # card bottom, just above the captions

    def _panel_card(self, img, pan, pa, y, dx, dy):
        """Collage look: one torn paper card; the scene's photo fills it and the animation is drawn on top.
        The card stretches up to the text above it, so photo and drawing share one frame and never overlap."""
        PW, PH = pan.size
        if self._idx == 0:
            y -= 90  # title moved up with the heading
        if y == 670:  # full panels: start higher, under the moved-up heading
            y = 640
        cw, bot = (780, self.BOT + 50) if self._idx == 0 else (1000, self.BOT)  # opener: narrower, taller
        ch = int(PH * cw / PW)
        top = y + 15
        tot = max(ch, bot - top)
        E = tot - ch
        b = 14
        key = ("pmask", cw, tot)
        if key not in self.cache:
            m = Image.new("L", (cw + 2 * b, tot + 2 * b), 0)
            ImageDraw.Draw(m).polygon(_torn(cw + 2 * b, tot + 2 * b, PH, j=8, step=20), fill=255)
            self.cache[key] = m
        m = self.cache[key]
        inner = self._card_back(cw, tot)
        inner.alpha_composite(pan.resize((cw, ch), Image.BICUBIC), (0, E))
        ph = getattr(self, "_ph", None)
        if ph and ph[0] in self.clean:  # the painting takes over the whole card
            u = self._lt - ph[1]
            fa = ease(clamp(u / 0.7))
            if ph[0] in self.until:  # leaves on time, the animation underneath takes over
                fa *= 1 - ease(clamp((u - ph[2]) / 0.5))
            if fa > 0:
                lay = self._card_photo(ph[0], cw, tot, u / max(ph[2], 4.0)).copy()
                q = self.photo_q.get(ph[0])
                if q:
                    self._q_pill(lay, q, ease(prog(u, 0.5, 0.4)))
                inner.alpha_composite(fade(lay, fa))
        card = Image.new("RGBA", m.size, (252, 249, 242, 255))
        card.alpha_composite(inner, (b, b))
        card.putalpha(m)
        t = self._lt if hasattr(self, "_lt") else 0
        q = clamp(pa) - 1
        pop = 1 + 2.70158 * q ** 3 + 1.70158 * q ** 2
        ang = (0.6 if self._idx % 2 else -0.6) * (1 + (1 - pa) * 5) + 0.25 * np.sin(t * 1.3)
        card = card.rotate(ang, Image.BICUBIC, expand=True)
        sc = 0.75 + 0.25 * pop
        if sc != 1:
            card = card.resize((max(1, int(card.width * sc)), max(1, int(card.height * sc))), Image.BILINEAR)
        sh = Image.new("RGBA", card.size, (16, 46, 34, 0))
        sh.putalpha(card.getchannel("A").point(lambda v: int(v * 0.85)))
        cx = W / 2 + dx
        cy = top + tot / 2 + dy + 4 * np.sin(t * 1.1)
        cy = min(cy, bot - tot / 2)
        x0, y0 = int(cx - card.width / 2), int(cy - card.height / 2)
        a = min(1.0, pa * 2)
        img.alpha_composite(fade(sh, a), (x0 + 12, y0 + 14))
        img.alpha_composite(fade(card, a), (x0, y0))
        self._cardbot = y0 + card.height

    def photo_card(self, name):
        """The kalimati-style card: big photo, light frame, short label underneath (cached)."""
        key = "card-" + name
        if key not in self.cache:
            im = Image.open(self.photos / name).convert("RGB")
            s = min(im.size)
            im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2)).resize((300, 300), Image.LANCZOS)
            card = Image.new("RGBA", (316, 370), (0, 0, 0, 0))
            cd = ImageDraw.Draw(card)
            cd.rounded_rectangle([0, 0, 315, 369], 26, fill=INK + (255,))
            m = Image.new("L", (300, 300), 0)
            ImageDraw.Draw(m).rounded_rectangle([0, 0, 299, 299], 20, fill=255)
            card.paste(im, (8, 8), m)
            lab = (self.credits.get(name, {}).get("what") or Path(name).stem.replace("-", " ")).split(",")[0].split("(")[0].strip()
            for sz in (30, 27, 24, 21):
                fnt = font(LAT, sz, "Bold")
                if cd.textlength(lab, font=fnt) <= 290:
                    break
            while cd.textlength(lab, font=fnt) > 290:
                lab = lab[:-2].rstrip() + "…"
            cd.text((158, 340), lab, font=fnt, fill=BG, anchor="mm")
            self.cache[key] = card
        return self.cache[key]

    SHOW = 6.0  # longest a photo card stays (it leaves earlier if the next photo comes)
    CARD_K = 1080 / 880  # the animation panel is blown up by this much; cards match the kalimati one

    def draw_card(self, img, name, a, y=688):
        """Same as the kalimati card: right side of the animation, grows in from 80 % and fades."""
        if a <= 0.01 or not self.photos or not (self.photos / name).exists():
            return
        card = self.photo_card(name)
        s = (0.8 + 0.2 * a) * self.CARD_K
        c = card.resize((int(card.width * s), int(card.height * s)), Image.LANCZOS)
        img.alpha_composite(fade(c, a), (W - int(40 * self.CARD_K) - c.width, y))

    def _steps(self, img, lt, steps, y=1410):
        for k, (t0, txt) in enumerate(steps):
            t1 = steps[k + 1][0] if k + 1 < len(steps) else 1e9
            ca = ease(prog(lt, t0, 0.25)) * (1 - ease(prog(lt, t1, 0.25)))
            if ca > 0:
                self.chip(img, txt, y, ca)

    def _head2(self, img, lines, lt, y=None, size=64):
        y = y or ((485, 565) if self.look == "collage" else (520, 600))
        f = font(LAT, size, "ExtraBold")
        for j, (ln, yy) in enumerate(zip(lines, y)):
            p = ease(prog(lt, 0.15 + j * 0.2, 0.5))
            self.text_c(img, ln, self.fit(ln, size, "ExtraBold"), INK if j == 0 else ACCENT, yy, p, dy=(1 - p) * 30)

    def _q_pill(self, lay, text, a):
        """Question on a painting: forest pill, vermilion dot, bold text, near the bottom."""
        if a <= 0:
            return
        size = 50
        while True:  # shrink to fit the card
            f = font(LAT, size, "Bold")
            tw = int(ImageDraw.Draw(lay).textlength(text, font=f))
            if tw + 100 <= lay.width - 60 or size <= 32:
                break
            size -= 2
        w, h = tw + 100, 92
        pill = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        d = ImageDraw.Draw(pill)
        d.rounded_rectangle([0, 0, w - 1, h - 1], h // 2, fill=FOREST2 + (240,))
        d.ellipse([30, h // 2 - 9, 48, h // 2 + 9], fill=ACCENT)
        d.text((66, h // 2), text, font=f, fill=(250, 244, 230), anchor="lm")
        dy = int(30 * (1 - a))
        lay.alpha_composite(fade(pill, a), ((lay.width - w) // 2, lay.height - h - 40 + dy))

    def _label(self, d, xy, text, col, a, size=28, anchor="ms", weight="Bold"):
        if a > 0.01:
            d.text(xy, text, font=font(LAT, size, weight), fill=col[:3] + (int(255 * clamp(a)),), anchor=anchor)

    @staticmethod
    def _pagoda(d, x, base, s, col, roof):
        """A tiered pagoda: plinth, three roofs, a gold finial."""
        d.rectangle([x - 34 * s, base - 14 * s, x + 34 * s, base], fill=col)
        y = base - 14 * s
        for k, wdt in enumerate((46, 36, 26)):
            d.rectangle([x - (wdt - 16) * s, y - 22 * s, x + (wdt - 16) * s, y], fill=col)
            y -= 22 * s
            d.polygon([(x - wdt * s, y + 6 * s), (x, y - 16 * s), (x + wdt * s, y + 6 * s)], fill=roof)
            y -= 6 * s
        d.line([(x, y - 8 * s), (x, y - 30 * s)], fill=(255, 196, 80), width=max(2, int(4 * s)))

    @staticmethod
    def _stupa(d, x, base, s, col, roof):
        d.rectangle([x - 50 * s, base - 12 * s, x + 50 * s, base], fill=col)
        d.chord([x - 42 * s, base - 70 * s, x + 42 * s, base + 14 * s], 180, 360, fill=col)
        d.rectangle([x - 14 * s, base - 82 * s, x + 14 * s, base - 56 * s], fill=roof)
        d.polygon([(x - 12 * s, base - 82 * s), (x, base - 130 * s), (x + 12 * s, base - 82 * s)], fill=(255, 196, 80))

    @staticmethod
    def _house(d, x, base, s, p, col=INK):
        if p <= 0:
            return
        h = 34 * s * p
        a = int(255 * clamp(p * 1.5))
        d.rectangle([x - 16 * s, base - h, x + 16 * s, base], fill=col[:3] + (a,))
        d.polygon([(x - 22 * s, base - h + 2), (x, base - h - 18 * s * p), (x + 22 * s, base - h + 2)], fill=ACCENT[:3] + (a,))

    @staticmethod
    def _vpt(th, sc, cx, cy, R=150):
        r = R * (1 + 0.12 * np.sin(3 * th + 1) + 0.07 * np.sin(5 * th)) * sc
        return cx + 1.45 * r * np.cos(th), cy + r * np.sin(th)

    NOTCH = np.pi / 2 + 0.15  # Chobhar: the south rim of the valley

    def _map(self, pan, lt, water=1.0, notch=0.0, drain=0.0, glow=0.0, cy=330, label=True):
        """Top-down valley: hills ring, flat floor, a lake that can fill, and the Chobhar cut in the south."""
        pd = ImageDraw.Draw(pan)
        cx = self.PW / 2
        ths = np.linspace(0, 2 * np.pi, 140)
        pd.polygon([self._vpt(t, 1.42, cx, cy) for t in ths], fill=(24, 74, 54))
        for t in np.linspace(0, 2 * np.pi, 26, endpoint=False):  # little peaks on the rim
            x, y = self._vpt(t + 0.05, 1.22, cx, cy)
            pd.polygon([(x - 13, y + 8), (x, y - 12), (x + 13, y + 8)], fill=(31, 88, 65))
        pd.polygon([self._vpt(t, 1.0, cx, cy) for t in ths], fill=(15, 52, 38))
        pd.line([self._vpt(t, 1.0, cx, cy) for t in ths], fill=MUTED, width=3)
        if notch > 0:  # the cut through the hills
            w = 0.13 * notch
            cut = [self._vpt(self.NOTCH - w, 0.96, cx, cy), self._vpt(self.NOTCH - w * 0.7, 1.5, cx, cy),
                   self._vpt(self.NOTCH + w * 0.7, 1.5, cx, cy), self._vpt(self.NOTCH + w, 0.96, cx, cy)]
            pd.polygon(cut, fill=(15, 52, 38))
        if water > 0.01:
            wl = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            wd = ImageDraw.Draw(wl)
            pts = [self._vpt(t, 0.97 * water * (1 + 0.015 * np.sin(9 * t + lt * 3)), cx, cy) for t in ths]
            wd.polygon(pts, fill=SECOND + (215,))
            wd.line(pts + pts[:1], fill=INK + (230,), width=3)
            pan.alpha_composite(wl)
        if drain > 0:  # water pouring out through the cut
            for k in range(6):
                u = ((lt * 1.6 + k / 6) % 1)
                r0, r1 = 0.9 + u * 0.75, 0.9 + u * 0.75 + 0.12
                pd.line([self._vpt(self.NOTCH, r0, cx, cy), self._vpt(self.NOTCH, r1, cx, cy)],
                        fill=SECOND + (int(255 * drain * (1 - u)),), width=10)
        if glow > 0:
            g = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            ImageDraw.Draw(g).ellipse([cx - 90, cy - 90, cx + 90, cy + 90], fill=(255, 210, 120, int(150 * glow)))
            pan.alpha_composite(g.filter(ImageFilter.GaussianBlur(28)))
        if label:
            self._label(pd, (36, 56), "N", MUTED, 1, 30, "ls")
            pd.polygon([(52, 66), (60, 82), (44, 82)], fill=MUTED)
        return cx, cy

    def _lotus(self, pan, cx, cy, p, lt):
        if p <= 0:
            return
        lay = Image.new("RGBA", pan.size, (0, 0, 0, 0))
        ld = ImageDraw.Draw(lay)
        s = 0.4 + 0.6 * p
        for k in range(8):
            th = k * np.pi / 4 + lt * 0.3
            tip = (cx + np.cos(th) * 52 * s, cy + np.sin(th) * 52 * s)
            l = (cx + np.cos(th - 0.45) * 22 * s, cy + np.sin(th - 0.45) * 22 * s)
            r = (cx + np.cos(th + 0.45) * 22 * s, cy + np.sin(th + 0.45) * 22 * s)
            ld.polygon([(cx, cy), l, tip, r], fill=(255, 150, 170, 235) if k % 2 else (255, 205, 215, 235))
        ld.ellipse([cx - 13 * s, cy - 13 * s, cx + 13 * s, cy + 13 * s], fill=(255, 196, 80, 255))
        pan.alpha_composite(fade(lay, p))

    # scene 0: title over a skyline that sinks under water
    def anim_lake(self, img, sc, lt, dur):
        self.title(img, sc, lt, dur)
        tt = self._cue("temples", 0.35, dur)
        tb = self._cue("bottom", 0.8, dur)
        pa = ease(prog(lt, 0.6, 0.5))
        if pa <= 0:
            return
        PH = 290
        pan = self._pan(PH)
        pd = ImageDraw.Draw(pan)
        base = 236
        rise = ease(prog(lt, tb - 0.2, 1.2))
        level = base + 30 - rise * 250
        pd.rectangle([0, base, self.PW, PH], fill=(24, 74, 54))
        bldg = [(120, 0.9, "p"), (250, 1.15, "p"), (400, 1.0, "s"), (560, 1.3, "p"), (700, 0.95, "p"), (800, 0.7, "p")]
        for k, (x, s, kind) in enumerate(bldg):
            p = ease(prog(lt, tt - 0.1 + k * 0.08, 0.35))
            if p <= 0:
                continue
            sl = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            sd = ImageDraw.Draw(sl)
            ss = s * (0.6 + 0.4 * p)
            (self._pagoda if kind == "p" else self._stupa)(sd, x, base, ss, INK + (255,), ACCENT + (255,))
            pan.alpha_composite(fade(sl, p))
        if rise > 0:
            wl = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            wd = ImageDraw.Draw(wl)
            pts = [(x, level + 6 * np.sin(x / 40 + lt * 3)) for x in range(0, self.PW + 7, 7)]
            wd.polygon(pts + [(self.PW, PH), (0, PH)], fill=SECOND + (200,))
            wd.line(pts, fill=INK + (230,), width=4)
            for k in range(9):  # bubbles
                u = (lt * 0.6 + k * 0.37) % 1
                bx = 60 + k * 95 + 8 * np.sin(lt * 4 + k)
                by = PH - u * (PH - level)
                if by > level + 10:
                    wd.ellipse([bx - 5, by - 5, bx + 5, by + 5], outline=INK + (150,), width=2)
            pan.alpha_composite(wl)
        self._label(pd, (36, 50), "THE CITY OF TEMPLES", MUTED, ease(prog(lt, tt, 0.4)) * (1 - rise), 26, "ls")
        self._label(ImageDraw.Draw(pan), (self.PW / 2, max(level + 70, 120)), "ONCE: A LAKE BED", BG, ease(prog(rise, 0.6, 0.3)), 40, "ms", "Black")
        self._panel_out(img, pan, pa, 1040)

    # scene 1: the valley map fills with water, then: where did it go?
    def anim_map(self, img, sc, lt, dur):
        self._head2(img, sc["lines"], lt)
        tv = self._cue("valley", 0.45, dur)
        tw = self._cue("water", 0.8, dur)
        pa = ease(prog(lt, 0.3, 0.5))
        if pa <= 0:
            return
        pan = self._pan()
        pd = ImageDraw.Draw(pan)
        fill = ease(prog(lt, tv - 0.9, 1.3))
        pond = ease(prog(lt, 0.4, 0.4)) * (1 - fill)
        cx, cy = self._map(pan, lt, water=max(fill, 0.15 * pond))
        if pond > 0.05:
            self._label(pd, (cx, cy + 50), "NOT A POND", INK, pond, 30)
        self._label(pd, (cx, cy + 14), "KATHMANDU", BG, ease(prog(fill, 0.6, 0.3)), 44, "ms", "Black")
        self._label(pd, (cx, cy + 56), "LAKE", BG, ease(prog(fill, 0.7, 0.3)), 44, "ms", "Black")
        q = ease(prog(lt, tw - 0.1, 0.4))
        if q > 0:  # question marks pop around the rim, arrows point out
            for k, th in enumerate(np.linspace(0, 2 * np.pi, 6, endpoint=False) + 0.3):
                qa = ease(prog(lt, tw + k * 0.08, 0.3))
                x, y = self._vpt(th, 1.62, cx, cy)
                bob = 6 * np.sin(lt * 4 + k)
                self._label(pd, (x, y + 14 + bob), "?", ACCENT, qa, 54, "ms", "Black")
                x0, y0 = self._vpt(th, 0.8, cx, cy)
                x1, y1 = self._vpt(th, 1.05, cx, cy)
                pd.line([(x0, y0), (x1, y1)], fill=INK + (int(200 * qa),), width=5)
        self._panel_out(img, pan, pa)
        self._steps(img, lt, [(0.5, "Not a pond"), (tv - 0.3, "A lake filled the whole valley"), (tw, "Where did the water go?")])

    # scene 2: the legend, told on the map
    def anim_legend(self, img, sc, lt, dur):
        self._head2(img, sc["lines"], lt)
        tl = self._cue("lotus", 0.2, dur)
        tm = self._cue("manjushri", 0.35, dur)
        tn = self._cue("north", 0.45, dur)
        ts = self._cue("sword", 0.55, dur)
        tc = max(self._cue("chobhar", 0.65, dur), ts + 0.5)
        tr = max(self._cue("rushed", 0.72, dur), tc + 0.5)
        tp = max(self._cue("people", 0.85, dur), tr + 0.8)
        pa = ease(prog(lt, 0.3, 0.5))
        if pa <= 0:
            return
        pan = self._pan()
        notch = ease(prog(lt, tc - 0.15, 0.5))
        drain = ease(prog(lt, tr, 2.0))
        lotus = ease(prog(lt, tl - 0.1, 0.6))
        cx, cy = self._map(pan, lt, water=1 - 0.97 * drain, notch=notch, drain=notch * (1 - ease(prog(drain, 0.85, 0.15))),
                           glow=lotus * (0.6 + 0.4 * np.sin(lt * 3)) * (1 - drain))
        self._lotus(pan, cx, cy, lotus * (1 - drain * 0.6), lt)
        pd = ImageDraw.Draw(pan)
        # Manjushri: a haloed figure who walks in from the north, then the sword cut
        mp = ease(prog(lt, min(tm, tn) - 0.2, 1.2))
        if mp > 0:
            ex, ey = self._vpt(-np.pi / 2, 1.3, cx, cy)
            fx, fy = cx + 170, ey - 30 + mp * 40
            fx = fx + (1 - mp) * 0
            fy = fy - (1 - mp) * 90
            fa = mp * (1 - ease(prog(lt, tp, 0.5)) * 0.7)
            g = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            gd = ImageDraw.Draw(g)
            gd.ellipse([fx - 40, fy - 70, fx + 40, fy + 10], fill=(255, 210, 120, int(120 * fa)))
            g = g.filter(ImageFilter.GaussianBlur(10))
            gd = ImageDraw.Draw(g)
            gd.ellipse([fx - 15, fy - 52, fx + 15, fy - 22], fill=INK + (int(255 * fa),))
            gd.polygon([(fx - 28, fy + 40), (fx, fy - 22), (fx + 28, fy + 40)], fill=ACCENT + (int(255 * fa),))
            # sword raised
            sw = ease(prog(lt, ts - 0.3, 0.3))
            ang = -1.2 + sw * 0.9
            gd.line([(fx + 18, fy - 10), (fx + 18 + 60 * np.cos(ang), fy - 10 + 60 * np.sin(ang))], fill=(255, 230, 160, int(255 * fa)), width=6)
            pan.alpha_composite(g)
            self._label(pd, (fx, fy - 70), "MANJUSHRI", INK, fa * ease(prog(lt, tm, 0.4)), 26)
            if tn < tc:
                ar = ease(prog(lt, tn, 0.4)) * (1 - ease(prog(lt, ts, 0.3)))
                if ar > 0:
                    pd.line([(fx - 50, fy - 40), (fx - 50, fy + 30)], fill=INK + (int(200 * ar),), width=4)
                    pd.polygon([(fx - 60, fy + 24), (fx - 50, fy + 40), (fx - 40, fy + 24)], fill=INK + (int(200 * ar),))
        # the slash across the south rim
        sl = prog(lt, ts, 0.35)
        if 0 < sl and lt < tc + 0.6:
            a0 = self._vpt(self.NOTCH - 0.35, 1.55, cx, cy)
            a1 = self._vpt(self.NOTCH + 0.35, 1.0, cx, cy)
            u = ease(sl)
            end = (a0[0] + (a1[0] - a0[0]) * u, a0[1] + (a1[1] - a0[1]) * u)
            fa = 1 - ease(prog(lt, tc + 0.2, 0.4))
            glow = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            ImageDraw.Draw(glow).line([a0, end], fill=(255, 230, 160, int(255 * fa)), width=16)
            pan.alpha_composite(glow.filter(ImageFilter.GaussianBlur(6)))
            pd.line([a0, end], fill=INK + (int(255 * fa),), width=5)
        nx, ny = self._vpt(self.NOTCH, 1.5, cx, cy)
        self._label(pd, (nx + 34, ny + 4), "CHOBHAR", ACCENT, ease(prog(lt, tc, 0.4)), 34, "ls", "Black")
        for k, (hx, hy) in enumerate([(-120, -40), (-60, 30), (10, -20), (80, 40), (140, -30), (-170, 20), (40, 90), (-30, -90), (110, -95)]):
            self._house(pd, cx + hx * 1.3, cy + hy + 20, 0.9, ease(prog(lt, tp + k * 0.09, 0.35)))
        self._panel_out(img, pan, pa)
        self._steps(img, lt, [(0.6, "The Swayambhu Purana"), (tl, "A glowing lotus in the lake"), (tm, "Manjushri comes from the north"),
                              (ts, "One cut through the hills"), (tr, "The water rushes out"), (tp, "People settle the valley")])

    # scene 4: the water drops in stages, the last 12,000 years ago
    def anim_stat(self, img, sc, lt, dur):
        ts = self._cue("stages", 0.25, dur)
        te = max(self._cue("earthquakes", 0.4, dur), ts + 0.6)
        tl = max(self._cue("last", 0.6, dur), te + 1.2)
        tt = max(self._cue("thousand", 0.75, dur), tl + 0.6)
        tg = max(self._cue("gorge", 0.88, dur), tt + 0.4)
        t2 = (te + tl) / 2 + 0.2
        # top: stage counter, then the 12,000 counter
        d = ImageDraw.Draw(img)
        for k, (t0, t1, txt) in enumerate([(ts, t2, "STAGE 1"), (t2, tl, "STAGE 2")]):
            a = ease(prog(lt, t0, 0.3)) * (1 - ease(prog(lt, t1, 0.2)))
            if a > 0:
                self.text_c(img, txt, font(LAT, 120, "Black"), INK, 520, a, dy=(1 - a) * 30)
        a = ease(prog(lt, tl, 0.3))
        if a > 0:
            p = ease(prog(lt, tl, max(0.6, tt - tl + 0.2)))
            self.text_c(img, f"{int(round(12_000 * p)):,}", font(LAT, 150, "Black"), NUMCOL, 500, a, dy=(1 - a) * 30)
            lab, kf = "YEARS AGO", font(LAT, 34, "Bold")
            kw = d.textlength(lab, font=kf) + 8 * (len(lab) - 1)
            lay = Image.new("RGBA", (W, 50), (0, 0, 0, 0))
            spaced(ImageDraw.Draw(lay), ((W - kw) / 2, 0), lab, kf, MUTED, 8)
            img.alpha_composite(fade(lay, ease(prog(lt, tl + 0.3, 0.4))), (0, 600))
        pa = ease(prog(lt, 0.2, 0.5))
        if pa <= 0:
            return
        PW, PH = self.PW, self.PH
        pan = self._pan()
        pd = ImageDraw.Draw(pan)
        # cross-section: north hill on the left, Chobhar gorge on the right
        ground = [(0, 120), (80, 110), (160, 200), (240, 360), (300, 450), (600, 455), (660, 430), (700, 300), (740, 200)]
        gorge_open = [(740, 200), (760, 260), (790, 470), (820, 480), (840, 260), (860, 190), (880, 180)]
        full_y, floor_y = 210, 450
        drops = [ease(prog(lt, ts, 0.8)), ease(prog(lt, t2, 0.8)), ease(prog(lt, tl, 1.2))]
        levels = [full_y, 290, 370, floor_y + 10]
        level = levels[0] + sum((levels[k + 1] - levels[k]) * drops[k] for k in range(3))
        # old shorelines stay as dashed marks
        for k in range(3):
            if drops[k] > 0.3:
                y = levels[k]
                for x in range(150, 700, 34):
                    pd.line([(x, y), (x + 18, y)], fill=MUTED + (int(220 * min(1, (drops[k] - 0.3) * 3)),), width=3)
        if level < floor_y + 6:
            wl = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
            wd = ImageDraw.Draw(wl)
            pts = [(x, level + 4 * np.sin(x / 36 + lt * 3)) for x in range(0, 800, 6)]
            wd.polygon(pts + [(800, PH), (0, PH)], fill=SECOND + (200,))
            wd.line(pts, fill=INK + (230,), width=4)
            pan.alpha_composite(wl)
        poly = ground + gorge_open[1:]
        pd.polygon(poly + [(PW, PH), (0, PH)], fill=(24, 74, 54))
        for k, off in enumerate((50, 100, 150)):
            pd.line([(x, y + off) for x, y in poly], fill=(31, 88, 65) if k % 2 == 0 else (19, 60, 44), width=6)
        pd.line(poly, fill=MUTED, width=4)
        # outflow through the gorge while a drop is happening
        flow = max((1 - abs(2 * dk - 1)) if 0 < dk < 1 else 0 for dk in drops)
        if flow > 0.05:
            for k in range(5):
                u = (lt * 1.5 + k / 5) % 1
                y = 250 + u * 210
                pd.line([(805, y), (805, y + 30)], fill=SECOND + (int(255 * flow * (1 - u * 0.5)),), width=12)
        # earthquakes: a seismograph trace and a shake
        qa = ease(prog(lt, te - 0.1, 0.2)) * (1 - ease(prog(lt, te + 1.4, 0.4)))
        shake = 0
        if qa > 0:
            tr = [(x, 80 + 26 * np.sin(x * 0.45 + lt * 30) * np.exp(-((x - 440) / 160) ** 2) * qa) for x in range(140, 740, 4)]
            pd.line(tr, fill=ACCENT + (int(255 * qa),), width=4)
            self._label(pd, (440, 132), "EARTHQUAKE", ACCENT, qa, 28)
            shake = 8 * qa * np.sin(lt * 70)
        ga = ease(prog(lt, tg - 0.1, 0.4))
        if ga > 0:  # Chobhar gorge pin
            pd.line([(805, 170), (805, 240)], fill=ACCENT + (int(255 * ga),), width=5)
            pd.ellipse([793, 150, 817, 174], fill=ACCENT + (int(255 * ga),))
            self._label(pd, (840, 128), "CHOBHAR GORGE", ACCENT, ga, 30, "rs", "Black")
        self._label(pd, (36, 56), "N", MUTED, 1, 30, "ls")
        self._label(pd, (PW - 36, 56), "S", MUTED, 1 - ga, 30, "rs")
        self._label(pd, (PW / 2, 56), "WATER LEVEL", MUTED, 1 - qa, 24)
        self._panel_out(img, pan, pa, 670, dx=shake, dy=shake * 0.5)
        self._steps(img, lt, [(0.3, "Not in one day"), (ts, "The water drops in stages"), (te, "Maybe after big earthquakes"),
                              (tl, "The last water drains"), (tg, "Through the gorge at Chobhar")])

    # scene 5: the lake bed turns into black, fertile kalimati
    def anim_soil(self, img, sc, lt, dur):
        self._head2(img, sc["lines"], lt)
        tk = self._cue("kalimati", 0.35, dur)
        tf = max(self._cue("fertile", 0.55, dur), tk + 1.0)
        tv = max(self._cue("live", 0.85, dur), tf + 1.0)
        pa = ease(prog(lt, 0.3, 0.5))
        if pa <= 0:
            return
        PW, PH = self.PW, self.PH
        pan = self._pan()
        pd = ImageDraw.Draw(pan)
        bed = 420
        clay = ease(prog(lt, 0.4, max(0.8, tk - 0.4)))
        top = bed - 60 * clay
        drain = ease(prog(lt, tf - 0.3, 0.9))
        level = 140 + drain * (top - 140 + 10)
        if drain < 1:
            wl = Image.new("RGBA", (PW, PH), (0, 0, 0, 0))
            wd = ImageDraw.Draw(wl)
            pts = [(x, level + 4 * np.sin(x / 36 + lt * 3)) for x in range(0, PW + 6, 6)]
            wd.polygon(pts + [(PW, PH), (0, PH)], fill=SECOND + (int(190 * (1 - drain * 0.5)),))
            wd.line(pts, fill=INK + (int(230 * (1 - drain)),), width=4)
            if drain < 0.5:  # mud particles sinking
                for k in range(40):
                    u = (lt * 0.35 + k * 0.618) % 1
                    x = (k * 97) % (PW - 40) + 20 + 6 * np.sin(lt * 2 + k)
                    y = level + 10 + u * (top - level - 10)
                    wd.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(30, 26, 22, int(220 * (1 - drain * 2))))
            pan.alpha_composite(wl)
        pd.rectangle([0, bed, PW, PH], fill=(24, 74, 54))
        for k, off in enumerate((50, 100)):
            pd.line([(0, bed + off), (PW, bed + off)], fill=(31, 88, 65) if k % 2 == 0 else (19, 60, 44), width=6)
        if clay > 0:  # the black clay layer, slightly lumpy
            pts = [(x, top + 3 * np.sin(x / 23)) for x in range(0, PW + 10, 10)]
            pd.polygon(pts + [(PW, bed + 2), (0, bed + 2)], fill=(28, 24, 21))
            for x in range(20, PW, 46):
                pd.ellipse([x, (top + bed) / 2 - 2, x + 5, (top + bed) / 2 + 3], fill=(60, 52, 44))
        ka = ease(prog(lt, tk - 0.1, 0.4))
        if ka > 0:  # label pointing at the layer
            pd.line([(120, top - 60), (120, top + 18)], fill=ACCENT + (int(255 * ka),), width=4)
            self._label(pd, (60, top - 72), "KALIMATI", ACCENT, ka, 38, "ls", "Black")
            self._label(pd, (60, bed + 38), "black lake clay", INK, ka, 26, "ls", "SemiBold")
        # rice sprouts on the fresh soil
        for k in range(22):
            x = 30 + k * 40
            if 520 < x < 860 and lt > tv:
                continue
            g = ease(prog(lt, tf + k * 0.04, 0.6))
            if g > 0:
                h = 46 * g * (0.8 + 0.2 * np.sin(k * 2.1))
                sway = 4 * np.sin(lt * 2 + k)
                for dx in (-7, 0, 7):
                    pd.line([(x, top), (x + dx * 1.3 + sway, top - h + abs(dx))], fill=(140, 210, 110, 255), width=4)
        for k, x in enumerate((560, 640, 720, 800)):
            self._house(pd, x, top, 1.6, ease(prog(lt, tv + k * 0.1, 0.4)))
        self._label(pd, (PW / 2, 56), "THE OLD LAKE BED", MUTED, 1 - drain, 24)
        self._label(pd, (PW / 2, 56), "FERTILE VALLEY FLOOR", MUTED, drain, 24)
        # the real thing: a photo card of kalimati soil
        cp = ease(prog(lt, tk, 0.5)) * (1 - ease(prog(lt, tf + 0.6, 0.4)))
        if cp > 0 and (self.photos / "kalimati.jpg").exists():
            if "kalimati-card" not in self.cache:
                im = Image.open(self.photos / "kalimati.jpg").convert("RGB")
                s = min(im.size)
                im = im.crop(((im.width - s) // 2, (im.height - s) // 2, (im.width + s) // 2, (im.height + s) // 2)).resize((300, 300), Image.LANCZOS)
                card = Image.new("RGBA", (316, 370), (0, 0, 0, 0))
                cd = ImageDraw.Draw(card)
                cd.rounded_rectangle([0, 0, 315, 369], 26, fill=INK + (255,))
                m = Image.new("L", (300, 300), 0)
                ImageDraw.Draw(m).rounded_rectangle([0, 0, 299, 299], 20, fill=255)
                card.paste(im, (8, 8), m)
                cd.text((158, 340), "Kalimati soil", font=font(LAT, 30, "Bold"), fill=BG, anchor="mm")
                self.cache["kalimati-card"] = card
            card = self.cache["kalimati-card"]
            s = 0.8 + 0.2 * cp
            c = card.resize((int(card.width * s), int(card.height * s)), Image.LANCZOS)
            pan.alpha_composite(fade(c, cp), (PW - c.width - 40, 70))
        self._panel_out(img, pan, pa)
        self._steps(img, lt, [(0.5, "The lake's gift"), (tk, "Kalimati: black lake clay"), (tf, "Very fertile soil"), (tv, "People came to farm and live")])

    # scene 6: legend and science meet at the same gorge, then the usual outro
    def anim_outro(self, img, sc, lt, dur):
        tn = self._cue("next", 0.5, dur)
        out = ease(prog(lt, tn - 0.3, 0.4))
        if out < 1:
            a = 1 - out
            for j, (ln, yy) in enumerate([("The legend and the science", 520), ("point to the same gorge", 600)]):
                p = ease(prog(lt, 0.1 + j * 0.2, 0.5))
                self.text_c(img, ln, self.fit(ln, 58, "ExtraBold"), INK if j == 0 else ACCENT, yy, p * a, dy=(1 - p) * 30)
            pan = self._pan()
            pd = ImageDraw.Draw(pan)
            cx, cy = self._map(pan, lt, water=0, notch=1.0, cy=280)
            for k, (hx, hy) in enumerate([(-120, -40), (-60, 30), (10, -20), (80, 40), (140, -30), (-170, 20), (-30, -90), (110, -95)]):
                self._house(pd, cx + hx * 1.3, cy + hy + 20, 0.9, 1)
            nx, ny = self._vpt(self.NOTCH, 1.25, cx, cy)
            for k, (sx, lab, col) in enumerate([(110, "LEGEND", SECOND), (PW_ := self.PW - 110, "SCIENCE", NUMCOL)]):
                u = ease(prog(lt, 0.5 + k * 0.4, 0.8))
                if u <= 0:
                    continue
                sy = 560
                pts = []
                for i in range(int(30 * u) + 1):
                    v = i / 30
                    mx, my = (sx + nx) / 2, sy + 40
                    x = (1 - v) ** 2 * sx + 2 * (1 - v) * v * mx + v * v * nx
                    y = (1 - v) ** 2 * sy + 2 * (1 - v) * v * my + v * v * (ny + 30)
                    pts.append((x, y))
                if len(pts) > 1:
                    pd.line(pts, fill=col + (255,), width=6)
                self._label(pd, (sx, sy + 10), lab, col, ease(prog(lt, 0.5 + k * 0.4, 0.3)), 30, "ms", "Black")
            ga = ease(prog(lt, 1.5, 0.4))
            if ga > 0:
                r = 16 + 6 * np.sin(lt * 5)
                pd.ellipse([nx - r, ny - r, nx + r, ny + r], fill=ACCENT + (int(255 * ga),))
                self._label(pd, (nx, ny - 30), "CHOBHAR GORGE", INK, ga, 32, "ms", "Black")
            self._panel_out(img, pan, ease(prog(lt, 0.2, 0.5)) * a, 670)
        if lt > tn - 0.3:
            self.outro(img, sc, lt - (tn - 0.3), dur - tn)

    # ---- ep2 Lumbini: pure motion graphics ----
    def _halo(self, pan, cx, cy, r, a, col=(255, 210, 120), blur=14):
        if a <= 0:
            return
        g = Image.new("RGBA", pan.size, (0, 0, 0, 0))
        ImageDraw.Draw(g).ellipse([cx - r, cy - r, cx + r, cy + r], fill=col + (int(150 * a),))
        pan.alpha_composite(g.filter(ImageFilter.GaussianBlur(blur)))

    def _tree(self, pan, x, base, s, p, lt, col=(140, 210, 110)):
        """A sal tree that grows: trunk first, then the crown swells and sways."""
        if p <= 0:
            return
        lay = Image.new("RGBA", pan.size, (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        tp = ease(clamp(p / 0.45))
        th = 120 * s * tp
        d.polygon([(x - 10 * s, base), (x - 5 * s, base - th), (x + 5 * s, base - th), (x + 10 * s, base)], fill=(110, 78, 50, 255))
        cp = ease(clamp((p - 0.3) / 0.7))
        if cp > 0:
            sw = 3 * s * np.sin(lt * 1.6 + x)
            dark = tuple(int(c * 0.7) for c in col)
            for dx, dy, r, c in ((0, -150, 62, dark), (-50, -122, 46, dark), (50, -122, 46, dark),
                                 (-26, -178, 44, col), (28, -176, 42, col), (0, -132, 40, col)):
                rr = r * s * cp
                cx, cy = x + (dx * s + sw) * cp, base + dy * s * (0.6 + 0.4 * cp)
                d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=c + (255,))
        pan.alpha_composite(lay)

    def _figure(self, pan, fx, fy, fa, s=1.0, halo=True, body=ACCENT):
        if fa <= 0:
            return
        if halo:
            self._halo(pan, fx, fy - 30 * s, 46 * s, fa, blur=10)
        f = Image.new("RGBA", pan.size, (0, 0, 0, 0))
        fd = ImageDraw.Draw(f)
        fd.polygon([(fx - 28 * s, fy + 40 * s), (fx, fy - 22 * s), (fx + 28 * s, fy + 40 * s)], fill=body + (255,))
        fd.ellipse([fx - 15 * s, fy - 52 * s, fx + 15 * s, fy - 22 * s], fill=INK + (255,))
        pan.alpha_composite(fade(f, fa))

    def anim_lumbini_title(self, img, sc, lt, dur):
        self.title(img, sc, lt, dur)
        pa = ease(prog(lt, 0.6, 0.5))
        if pa <= 0:
            return
        ph = self._ph
        if ph[0] in self.until:  # a painting opens the card; the garden grows once it leaves
            lt = max(0.0, lt - (ph[1] + ph[2] - 0.2))
        PH = 290
        pan = self._pan(PH)
        pd = ImageDraw.Draw(pan)
        base = 236
        for k in range(14):  # faint stars
            sx, sy = 40 + (k * 211) % 800, 20 + (k * 67) % 150
            tw = 0.5 + 0.5 * np.sin(lt * 2 + k)
            pd.ellipse([sx - 2, sy - 2, sx + 2, sy + 2], fill=(255, 230, 160, int(160 * tw * pa)))
        pd.rectangle([0, base, self.PW, PH], fill=(24, 74, 54))
        gp = ease(prog(lt, 0.4, 1.0))
        self._halo(pan, 440, 150, 110, gp * (0.8 + 0.2 * np.sin(lt * 3)), blur=24)
        self._tree(pan, 440, base, 1.0, prog(lt, 0.3, 1.6), lt)
        qa = ease(prog(lt, 0.3, 0.4)) * (1 - ease(prog(lt, 2.2, 0.6)))
        if qa > 0:  # pulsing question mark: the hook
            pulse = 0.6 + 0.4 * np.sin(lt * 4)
            pd.text((575, 115), "?", font=font(LAT, 72 + int(8 * pulse), "Bold"),
                    fill=(255, 230, 160, int(255 * qa * pulse)), anchor="mm")
        for k, x in enumerate((150, 250, 640, 740)):
            self._tree(pan, x, base, 0.55, prog(lt, 1.4 + k * 0.15, 1.2), lt, (31, 88, 65))
        lp = ease(prog(lt, 2.4, 0.8))
        if lp > 0:
            self._lotus(pan, 440, base + 10, lp, lt)
        self._label(pd, (36, 50), "LUMBINI · THE TERAI", MUTED, ease(prog(lt, 1.2, 0.5)), 26, "ls")
        self._panel_out(img, pan, pa, 1110)

    def anim_garden(self, img, sc, lt, dur):
        self._head2(img, sc["lines"], lt)
        tm = self._cue("maya", 0.15, dur)
        tl = self._cue("lumbini", 0.4, dur)
        tt = self._cue("tree", 0.55, dur)
        ts = self._cue("son", 0.7, dur)
        tb = self._cue("buddha", 0.88, dur)
        pa = ease(prog(lt, 0.3, 0.5))
        if pa > 0:
            pan = self._pan()
            pd = ImageDraw.Draw(pan)
            base = 500
            pd.rectangle([0, base, self.PW, self.PH], fill=(24, 74, 54))
            # the garden fills in on "Lumbini"
            for k, x in enumerate((90, 170, 740, 820)):
                self._tree(pan, x, base, 0.7, prog(lt, tl - 0.2 + k * 0.12, 1.0), lt, (31, 88, 65))
            for k in range(12):
                fp = ease(prog(lt, tl + k * 0.06, 0.4))
                if fp <= 0:
                    continue
                fx = 60 + k * 70
                fy = base + 30 + (k % 3) * 18
                r = 7 * fp
                pd.ellipse([fx - r, fy - r, fx + r, fy + r], fill=(255, 196, 80) if k % 2 else (240, 140, 170))
            # the tree grows on "tree"
            self._tree(pan, 560, base, 1.45, prog(lt, tt - 0.5, 1.4), lt)
            # Maya, haloed, walks in and reaches up
            wp = ease(prog(lt, tm - 0.2, 1.6))
            fx = 250 + 230 * wp
            fa = ease(prog(lt, tm - 0.3, 0.5))
            self._figure(pan, fx, base - 60, fa, 1.5)
            rp = ease(prog(lt, tt, 0.6))
            if rp > 0 and fa > 0:
                ad = ImageDraw.Draw(pan)
                hx, hy = fx + 8, base - 80
                ad.line([(hx, hy), (hx + 40 * rp, hy - 70 * rp)], fill=INK + (int(255 * fa),), width=8)
            # a lotus opens on "son", a golden light on "Buddha"
            lp = ease(prog(lt, ts - 0.1, 0.8))
            if lp > 0:
                self._lotus(pan, 330, base + 40, lp, lt)
            bp = ease(prog(lt, tb - 0.2, 0.9))
            if bp > 0:
                for k in range(10):
                    ang = k * np.pi / 5 + lt * 0.4
                    rl = Image.new("RGBA", pan.size, (0, 0, 0, 0))
                    ImageDraw.Draw(rl).line([(330, base + 40), (330 + 200 * bp * np.cos(ang), base + 40 + 200 * bp * np.sin(ang))],
                                            fill=(255, 230, 160, int(110 * bp)), width=10)
                    pan.alpha_composite(rl.filter(ImageFilter.GaussianBlur(6)))
            self._panel_out(img, pan, pa)
        self._steps(img, lt, [(0.3, "Queen Maya"), (tl, "Lumbini garden"), (tt, "Held a tree"), (ts, "Siddhartha → the Buddha")])

    def anim_forgotten(self, img, sc, lt, dur):
        self._head2(img, sc["lines"], lt)
        tp = self._cue("pilgrims", 0.1, dur)
        tl = self._cue("lost", 0.5, dur)
        tt = self._cue("terai", 0.75, dur)
        pa = ease(prog(lt, 0.3, 0.5))
        if pa > 0:
            pan = self._pan()
            pd = ImageDraw.Draw(pan)
            base = 500
            pd.rectangle([0, base, self.PW, self.PH], fill=(24, 74, 54))
            fog = 1 - ease(prog(lt, tl, 1.4))  # the shrine fades as the site is forgotten
            sl = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            self._stupa(ImageDraw.Draw(sl), 620, base, 1.7, INK + (255,), ACCENT + (255,))
            pan.alpha_composite(fade(sl, 0.25 + 0.75 * fog))
            # pilgrims walk in, one after another, then thin out
            for k in range(5):
                u = prog(lt, tp - 0.3 + k * 0.45, 3.2)
                if u <= 0:
                    continue
                a = min(1, u * 5) * (1 - ease(prog(lt, tl - 0.3 + k * 0.1, 0.6)))
                x = 40 + 440 * u
                bob = 4 * abs(np.sin(lt * 6 + k))
                self._figure(pan, x, base - 34 - bob, a, 0.75, halo=False, body=(255, 196, 80))
            # forest swallows it
            for k, (x, s) in enumerate(((560, 1.2), (690, 1.05), (480, 0.95), (760, 1.15), (620, 1.35),
                                        (380, 0.85), (830, 0.9), (300, 0.8), (520, 1.25), (700, 1.3))):
                self._tree(pan, x, base + 6 + (k % 3) * 8, s, prog(lt, tl + 0.2 + k * 0.18, 1.3), lt,
                           (31, 88, 65) if k % 2 else (40, 110, 75))
            la = ease(prog(lt, tt, 0.5))
            self._label(pd, (36, 60), "TERAI FOREST", (140, 210, 110), la, 34, "ls")
            self._label(pd, (36, 100), "c. 1400s – 1890s", MUTED, la, 26, "ls")
            self._panel_out(img, pan, pa)
        self._steps(img, lt, [(0.3, "Pilgrims came"), (tl, "Then: lost"), (tt, "Under the jungle")])

    def anim_pillar(self, img, sc, lt, dur):
        self.stat(img, sc, lt, dur)
        tc = self._cue("carved", 0.4, dur)
        tw = self._cue("who", 0.75, dur)
        pa = ease(prog(lt, 0.9, 0.5))
        if pa <= 0:
            return
        PH = 290
        pan = self._pan(PH)
        pd = ImageDraw.Draw(pan)
        g = 120
        pd.rectangle([0, g, self.PW, PH], fill=(24, 74, 54))
        for k in range(40):  # soil grit
            sx, sy = (k * 137) % 880, g + 14 + (k * 53) % (PH - g - 20)
            pd.ellipse([sx - 3, sy - 3, sx + 3, sy + 3], fill=(15, 52, 38))
        # dig pit opens, the pillar rises out of it
        dp = ease(prog(lt, 1.1, 0.8))
        px = 200
        pd.rectangle([px - 70 * dp, g, px + 70 * dp, PH], fill=(15, 52, 38))
        rp = ease(prog(lt, 1.4, 1.4))
        top = PH - 30 - 250 * rp
        if rp > 0:
            pl = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            pld = ImageDraw.Draw(pl)
            pld.rectangle([px - 22, top, px + 22, PH], fill=(214, 200, 170, 255))
            pld.rectangle([px - 22, top, px - 10, PH], fill=(240, 230, 205, 255))
            pld.ellipse([px - 26, top - 10, px + 26, top + 10], fill=(240, 230, 205, 255))
            for j in range(4):  # carved lines
                ly = top + 50 + j * 16
                if ly < PH - 10:
                    pld.line([(px - 12, ly), (px + 14, ly)], fill=(120, 100, 70, 255), width=3)
            pan.alpha_composite(pl)
        # the words, typed out on "carved"
        txt = "“HERE THE BUDDHA WAS BORN”"
        n = int(len(txt) * clamp((lt - tc) / 1.4))
        if n > 0:
            self._label(pd, (300, 120), txt[:n], (255, 230, 160), 1.0, 32, "ls")
            self._label(pd, (300, 165), "Brahmi script, c. 250 BC", MUTED, ease(prog(lt, tc + 1.4, 0.5)), 26, "ls")
        qa = ease(prog(lt, tw, 0.5))
        if qa > 0:
            self._label(pd, (300, 240), "WHO PUT IT HERE? · NEXT EPISODE", ACCENT, qa, 28, "ls")
        self._panel_out(img, pan, pa, 1150)

    def anim_shrine(self, img, sc, lt, dur):
        self.stat(img, sc, lt, dur)
        td = self._cue("dug", 0.15, dur)
        tp = self._cue("post", 0.35, dur)
        tt = self._cue("tree", 0.5, dur)
        tdt = self._cue("dated", 0.65, dur)
        tsch = self._cue("scholars", 0.85, dur)
        pa = ease(prog(lt, 0.9, 0.5))
        if pa <= 0:
            return
        PH = 290
        pan = self._pan(PH)
        pd = ImageDraw.Draw(pan)
        g = 70
        pd.rectangle([0, g, self.PW, PH], fill=(24, 74, 54))
        cx, cy = 440, 185
        # temple outline above ground (dashed white)
        ta = ease(prog(lt, 1.0, 0.5))
        for x0 in range(220, 660, 24):
            pd.line([(x0, g - 4), (x0 + 12, g - 4)], fill=INK + (int(200 * ta),), width=4)
        self._label(pd, (440, g - 18), "MAYA DEVI TEMPLE", MUTED, ta, 24, "ms")
        # the dig opens on "dug"
        dp = ease(prog(lt, td, 0.9))
        if dp > 0:
            pd.rounded_rectangle([cx - 200 * dp, g + 10, cx + 200 * dp, PH - 14], 18, fill=(15, 52, 38))
        # ring of post holes on "post"
        for k in range(12):
            hp = ease(prog(lt, tp + k * 0.07, 0.3))
            if hp <= 0:
                continue
            ang = k * np.pi / 6
            hx, hy = cx + 150 * np.cos(ang), cy + 75 * np.sin(ang)
            r = 11 * hp
            gl = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            ImageDraw.Draw(gl).ellipse([hx - r - 6, hy - r - 6, hx + r + 6, hy + r + 6], fill=(255, 196, 80, 140))
            pan.alpha_composite(gl.filter(ImageFilter.GaussianBlur(5)))
            pd.ellipse([hx - r, hy - r, hx + r, hy + r], fill=(255, 196, 80))
        # a ghost tree in the open centre on "tree"
        gp = ease(prog(lt, tt, 0.9))
        if gp > 0:
            gt = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            self._tree(gt, cx, cy + 40, 0.75, 1.0, lt, (180, 230, 160))
            pan.alpha_composite(fade(gt, 0.55 * gp))
            self._label(pd, (cx, cy + 66), "open space", MUTED, gp, 22, "ms")
        da = ease(prog(lt, tdt, 0.5))
        self._label(pd, (30, 120), "~550 BC", (255, 230, 160), da, 40, "ls")
        sa = ease(prog(lt, tsch, 0.5))
        if sa > 0:
            sl = Image.new("RGBA", (220, 60), (0, 0, 0, 0))
            sd = ImageDraw.Draw(sl)
            sd.rounded_rectangle([0, 0, 219, 59], 30, outline=ACCENT + (255,), width=4)
            sd.text((110, 30), "DEBATED", font=font(LAT, 30, "Bold"), fill=ACCENT, anchor="mm")
            sl = sl.rotate(-8 * (1 - sa) - 6, expand=True, resample=Image.BICUBIC)
            pan.alpha_composite(fade(sl, sa), (640, 100))
        self._panel_out(img, pan, pa, 1170)

    NEPAL = [(60, 205), (110, 160), (170, 130), (240, 150), (300, 185), (370, 210), (450, 228), (530, 250),
             (610, 268), (690, 280), (770, 286), (825, 300), (835, 350), (815, 420), (740, 412), (660, 404),
             (580, 392), (500, 378), (420, 362), (350, 345), (280, 325), (200, 300), (130, 275), (75, 245)]

    def anim_today(self, img, sc, lt, dur):
        self._head2(img, sc["lines"], lt)
        tl = self._cue("lumbini", 0.4, dur)
        tu = self._cue("unesco", 0.75, dur)
        pa = ease(prog(lt, 0.3, 0.5))
        if pa > 0:
            pan = self._pan()
            pd = ImageDraw.Draw(pan)
            pts = self.NEPAL + [self.NEPAL[0]]
            dp = ease(prog(lt, 0.5, 1.6))  # outline draws on
            n = max(2, int(len(pts) * dp))
            fa = ease(prog(lt, 1.6, 0.8))
            if fa > 0:
                fl = Image.new("RGBA", pan.size, (0, 0, 0, 0))
                ImageDraw.Draw(fl).polygon(self.NEPAL, fill=(31, 88, 65, int(230 * fa)))
                pan.alpha_composite(fl)
            gl = Image.new("RGBA", pan.size, (0, 0, 0, 0))
            ImageDraw.Draw(gl).line(pts[:n], fill=ACCENT + (200,), width=14, joint="curve")
            pan.alpha_composite(gl.filter(ImageFilter.GaussianBlur(6)))
            pd.line(pts[:n], fill=INK + (255,), width=4, joint="curve")
            self._label(pd, (560, 340), "NEPAL", INK, fa, 40, "ms")
            self._label(pd, (300, 470), "INDIA", MUTED, fa, 30, "ms")
            self._label(pd, (600, 150), "HIMALAYA", MUTED, fa, 24, "ms")
            # the Lumbini pin
            lx, ly = 385, 338
            pp = ease(prog(lt, tl - 0.1, 0.5))
            if pp > 0:
                for k in range(2):
                    u = (lt * 0.8 + k * 0.5) % 1
                    r = 14 + 46 * u
                    pd.ellipse([lx - r, ly - r * 0.6, lx + r, ly + r * 0.6], outline=(255, 196, 80, int(220 * (1 - u) * pp)), width=4)
                self._halo(pan, lx, ly, 30, pp, blur=10)
                pd = ImageDraw.Draw(pan)
                drop = (1 - pp) * 40
                pd.polygon([(lx, ly - drop), (lx - 18, ly - 40 - drop), (lx + 18, ly - 40 - drop)], fill=ACCENT)
                pd.ellipse([lx - 22, ly - 70 - drop, lx + 22, ly - 26 - drop], fill=ACCENT)
                pd.ellipse([lx - 9, ly - 57 - drop, lx + 9, ly - 39 - drop], fill=INK)
                self._label(pd, (lx - 40, ly + 50), "LUMBINI", (255, 230, 160), pp, 32, "ms")
                # small pillar icon
                ia = ease(prog(lt, tl + 0.5, 0.5))
                pd.rectangle([lx - 120, ly - 70, lx - 108, ly + 10], fill=(214, 200, 170, int(255 * ia)))
                pd.ellipse([lx - 124, ly - 76, lx - 104, ly - 64], fill=(240, 230, 205, int(255 * ia)))
            ua = ease(prog(lt, tu, 0.5))
            if ua > 0:
                sl = Image.new("RGBA", (300, 64), (0, 0, 0, 0))
                sd = ImageDraw.Draw(sl)
                sd.rounded_rectangle([0, 0, 299, 63], 32, fill=(255, 196, 80, 255))
                sd.text((150, 32), "UNESCO · 1997", font=font(LAT, 32, "Bold"), fill=(15, 52, 38), anchor="mm")
                s = 0.7 + 0.3 * ua
                sl = sl.resize((int(300 * s), int(64 * s)), Image.LANCZOS)
                pan.alpha_composite(fade(sl, ua), (int(520 - sl.width / 2 + 60), int(470 - sl.height / 2)))
            self._panel_out(img, pan, pa)
        self._steps(img, lt, [(0.3, "Stone and soil"), (tl, "Lumbini, Nepal"), (tu, "World Heritage Site")])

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
        if THEME == "sparsha":  # wordmark: word rises, bar draws out, dot lands
            lay, _ = wordmark(200, frac=ease(prog(lt, 0.55, 0.5)), dot=ease(prog(lt, 1.0, 0.25)))
            img.alpha_composite(fade(lay, q), ((W - lay.width) // 2, int(720 + (1 - q) * 40)))
        else:
            self.text_c(img, "स्पर्श", font(DEV, 170, "ExtraBold"), INK, 870, q, dy=(1 - q) * 40)
        q = ease(prog(lt, 0.6, 0.5))
        self.text_c(img, "Nepal, explained.", font(LAT, 48, "SemiBold"), SECOND, 1030, q)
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
            txt = "Images (Wikimedia Commons): " + " · ".join(f"{a} ({l})" for a, l in seen)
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

    def shirorekha(self, img, t):
        """Brand-book progress line: faint 1 px rest, 3 px bone fill, vermilion point at the head.
        In the last 0.8 s the point lifts and lands on the line's end (overshoot ease)."""
        x0, x1, y = 96, W - 96, 168
        lay = Image.new("RGBA", (W, 60), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        ly = 30
        d.line([x0, ly, x1, ly], fill=INK + (70,), width=1)
        p = clamp(t / max(self.end - 0.8, 0.1))
        hx = x0 + (x1 - x0) * p
        d.rectangle([x0, ly - 1, hx, ly + 1], fill=INK + (255,))
        r, dy = 8, 0.0
        land = t - (self.end - 0.8)
        if land > 0:  # drop 0.55 F onto the end, with overshoot, like the sting
            if land < 0.25:   # lift
                dy = -22 * ease(land / 0.25)
            else:             # fall and settle (back-out ease)
                q = clamp((land - 0.25) / 0.4) - 1
                dy = -22 * (1 - (1 + 2.70158 * q ** 3 + 1.70158 * q ** 2))
        d.ellipse([hx + 4, ly - r + dy, hx + 4 + 2 * r, ly + r + dy], fill=ACCENT + (255,))
        img.alpha_composite(lay, (0, y - ly))

    def top_bar(self, img, t):
        d = ImageDraw.Draw(img)
        if THEME == "sparsha":
            if not hasattr(self, "_wm"):
                self._wm = wordmark(62)[0]
            img.alpha_composite(self._wm, ((W - self._wm.width) // 2, 232))
            self.shirorekha(img, t)
        else:
            tw = d.textlength(config.BRAND.upper(), font=self.brand) + 9 * (len(config.BRAND) - 1)
            spaced(d, ((W - tw) / 2, 268), config.BRAND.upper(), self.brand, INK, 9)
        ser = self.s.get("series")
        if ser:  # episode tag under the brand, whole reel
            lab = f"EP {ser['ep']}" if ser.get("ep") else ser.get("tag", "SERIES")
            f = self.kicker
            w = int(d.textlength(lab, font=f) + 5 * (len(lab) - 1) + 56)
            lay = Image.new("RGBA", (w, 60), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            if THEME == "sparsha":  # forest pill, vermilion dot, bone text
                lay = Image.new("RGBA", (w + 24, 60), (0, 0, 0, 0))
                ld = ImageDraw.Draw(lay)
                ld.rounded_rectangle([0, 0, w + 23, 59], 30, fill=FOREST2)
                ld.ellipse([24, 23, 38, 37], fill=ACCENT)
                spaced(ld, (52, 9), lab, f, INK, 5)
                w += 24
            else:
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
            y0 = (1655 if getattr(self, "_idx", 1) == 0 else 1560) - len(lines) * lh / 2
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
                            col = NUMCOL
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
                                stroke_width=st["stroke"], stroke_fill=((7, 23, 15) if THEME else (8, 10, 20)) + (alpha,))
                    x += ww + sp
            out = Image.new("RGBA", lay.size, (0, 0, 0, 0))
            if self.look == "collage":  # dark rounded pill instead of a soft shadow
                pw = max(d.textlength(ln, font=f) for ln in lines) + 72
                ImageDraw.Draw(out).rounded_rectangle([(W - pw) / 2, 8, (W + pw) / 2, lay.height - 8], 34, fill=BG + (235,))
            else:
                shadow = shadow.filter(ImageFilter.GaussianBlur(10 if st["stroke"] else 14))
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
        # the animation is the picture: plain glowing page behind it
        collage = self.look == "collage"
        self._strip = collage and sc["kind"] != "outro"
        if collage and sc["kind"] == "outro":
            img.paste(BG + (255,), (0, 0, W, H))
        if collage:
            pass
        else:
            img.alpha_composite(self.glow)
            img.alpha_composite(fade(rings_layer(RINGS, BG, scale=1.25, spin=t * 3, width=2), 0.35), (0, 560))
        # scene on its own layer, punched in at each cut
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self._idx, self._lt = idx, lt
        self._cardbot = 1400
        self._ph = (photo, ps, pd, prev, prev_d)
        getattr(self, "anim_" + sc["anim"] if sc.get("anim") else sc["kind"])(lay, sc, lt, b - a)
        if idx and lt < 0.35:
            z = 1.06 - 0.06 * ease(lt / 0.35)
            zw, zh = int(W * z), int(H * z)
            lay = lay.resize((zw, zh), Image.BILINEAR).crop(((zw - W) // 2, (zh - H) // 2, (zw - W) // 2 + W, (zh - H) // 2 + H))
        img.alpha_composite(lay)
        if collage and sc["kind"] != "outro" and not sc.get("anim"):
            self.draw_collage(img, idx, lt, b - a)
        if photo:
            u, show = lt - ps, min(pd, self.SHOW)
            ca = ease(prog(u, 0.0, 0.5)) * (1 - ease(prog(u, show - 0.4, 0.4)))
            if photo != "kalimati.jpg" and not collage:  # the soil scene draws its own kalimati card
                self.draw_card(img, photo, ca, 1010 if sc["kind"] == "title" else 688)  # title: under the headline
            self.photo_credit(img, photo, ca)
        self.top_bar(img, t)
        if sc["kind"] != "outro":
            self.caption(img, t)
        out = img.convert("RGB")
        # flash-wipe at each cut
        if idx and lt < 0.25:
            fl, amt = (FOREST2, 0.45) if THEME == "sparsha" else (ACCENT, 0.45)
            if collage:
                fl = (250, 245, 235)
            out = Image.blend(out, Image.new("RGB", (W, H), fl), amt * (1 - lt / 0.25))
        out = Image.blend(out, self.grain[i % 4], 0.035)
        if t > self.end - 0.25:
            out = Image.blend(out, Image.new("RGB", (W, H), (0, 0, 0)), 0.6 * clamp((t - (self.end - 0.25)) / 0.25))
        return out


def look_class(look):
    """The Explainer subclass defined in bot/<look>.py (the one named like the module, else the last one)."""
    import importlib
    import inspect
    mod = importlib.import_module(f"bot.{look}")
    found = [c for _, c in inspect.getmembers(mod, inspect.isclass)
             if c.__module__ == mod.__name__ and c.__name__.endswith("Explainer")]
    if not found:
        raise SystemExit(f"bot/{look}.py has no *Explainer class")
    named = [c for c in found if c.__name__.lower() == f"{look.replace('_', '')}explainer"]
    return (named or found)[-1]


def make(script_path, preview=True):
    script = json.loads(Path(script_path).read_text())
    if script.get("theme"):
        apply_theme(script["theme"])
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
        cls = Explainer
        if script.get("look") == "motion":  # opt-in motion-graphics look; other looks are untouched
            from bot.motion import MotionExplainer as cls
        elif script.get("look") == "ashoka":  # paper-map look (ep3)
            from bot.ashoka import AshokaExplainer as cls
        elif script.get("look") == "kirat":  # paper-map look, ep4
            from bot.kirat import KiratExplainer as cls
        elif script.get("look") == "manadeva":  # paper-map look, ep5
            from bot.manadeva import ManadevaExplainer as cls
        elif script.get("look") == "bhrikuti":  # paper-map look, ep6
            from bot.bhrikuti import BhrikutiExplainer as cls
        elif script.get("look"):  # any newer look: bot/<look>.py with one Explainer subclass (episode factory)
            cls = look_class(script["look"])
        r = cls(script, scenes, caps, end, spoken)
        mood = script.get("mood", "calm")
        cuts = [t for t, _ in getattr(r, "shots", [])[1:]] or [a for a, _ in scenes[1:]]
        if script.get("era"):  # era-matched score: real bowl/ghanta/bansuri + synth, stereo 44.1k
            era.make(mw, end, script["era"], cuts, getattr(r, "big", []))
        elif mood == "story":
            score.make(mw, end, [a for a, _ in scenes])
        elif mood == "pulse":  # hits on every shot cut, big hits on chapter cards
            music.make(mw, end, mood, cuts, getattr(r, "big", []))
        else:
            music.make(mw, end, mood)
        vw = Path(tmp) / "voice.wav"
        save_wav(vw, voice[:int(end * SR)])
        aw = mix_audio(vw, mw, Path(tmp) / "mix.wav", end, script.get("music_gain", 0.22))

        out = out_dir / f"{slug}.mp4"
        cmd = [FF, "-y", "-loglevel", "error",
               "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
               "-i", str(aw), "-map", "0:v", "-map", "1:a",
               "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-profile:v", "high",
               "-pix_fmt", "yuv420p", "-color_range", "tv",
               "-c:a", "aac", "-b:a", "160k", "-ar", "44100", "-ac", "2",
               "-shortest", "-movflags", "+faststart", str(out)]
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
