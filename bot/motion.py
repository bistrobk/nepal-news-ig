"""Opt-in "motion" look for explainer reels ("look": "motion" in the script JSON).

Pure motion graphics, no photos: a flat map with camera moves, pins that pop, typed labels,
dotted link lines, chapter cards and simple charts. Shots are placed on absolute time and
start on the spoken word (looked up from the voice word timings). Only h02-lumbini-v2 uses it.
Rules: docs/editor-style-bible.md.
"""
import json
import re

import numpy as np
from PIL import Image, ImageDraw

from bot import config
from bot import explainer as E
from bot.explainer import (W, H, FPS, Explainer, camera, dotted_line_draw, ease_in, ease_in_out,
                           ease_out_back, typewriter_decode, wordmark)
from bot.reel import clamp, ease, fade
from bot.render import font

LAT0 = np.cos(np.radians(27.5))
PLACES = {  # lon, lat
    "kapilavastu": (83.054, 27.577),
    "lumbini": (83.276, 27.469),
    "devadaha": (83.58, 27.62),
    "nepal": (84.1, 28.3),
}


def U(lon, lat):
    """Map units: equirectangular, x squeezed by cos(27.5 deg)."""
    return lon * LAT0, -lat


def _chaikin(ring, n=2):
    pts = np.asarray(ring, float)
    for _ in range(n):
        a, b = pts, np.roll(pts, -1, axis=0)
        q, r = 0.75 * a + 0.25 * b, 0.25 * a + 0.75 * b
        pts = np.empty((len(a) * 2, 2))
        pts[0::2], pts[1::2] = q, r
    return pts


def lerp(a, b, p):
    return tuple(int(x + (y - x) * p) for x, y in zip(a, b))


def p01(t, t0, d):
    return clamp((t - t0) / d)


class MotionExplainer(Explainer):
    def __init__(self, script, scenes, caps, end, spoken=None):
        # `python -m bot.explainer` runs the module as __main__, so the bot.explainer copy imported
        # here has not had the theme applied yet. Apply it to this copy too.
        if script.get("theme") and E.THEME != script["theme"]:
            E.apply_theme(script["theme"])
        super().__init__(script, scenes, caps, end, spoken)
        self.BG, self.INK, self.MUTED, self.ACC, self.SEC = E.BG, E.INK, E.MUTED, E.ACCENT, E.SECOND
        self.LAND, self.HI = (24, 66, 52), (46, 110, 88)
        self.DARK = (7, 28, 20)
        raw = json.loads((config.ROOT / "bot" / "data" / "south_asia.json").read_text())
        self.geo = {k: [np.array([U(*p) for p in _chaikin(r)]) for r in v] for k, v in raw.items()}
        self.mono = {s: font("DejaVuSansMono.ttf", s, None) for s in (22, 24, 26, 28, 30, 34, 44, 48)}
        self.f = lambda s, w="Bold": self._font(s, w)
        self._fc = {}
        # background dot grid, a bit larger than the frame so it can drift
        g = Image.new("RGBA", (W + 160, H + 160), (0, 0, 0, 0))
        d = ImageDraw.Draw(g)
        for y in range(0, H + 160, 54):
            for x in range(0, W + 160, 54):
                d.ellipse([x - 2, y - 2, x + 2, y + 2], fill=(28, 72, 56, 255))
        self.dots = g
        self.wm_small = wordmark(40)[0]
        self.handle = config.HANDLE
        self._build_shots()

    # ---------- small utilities ----------
    def _font(self, s, w):
        k = (s, w)
        if k not in self._fc:
            self._fc[k] = font("Montserrat.ttf", s, w)
        return self._fc[k]

    def w(self, i, word, n=0, fb=None):
        """Absolute time of the n-th occurrence of word in scene i."""
        key = re.sub(r"[^a-z0-9']", "", word.lower()).strip("'")
        hits = [a for wd, a in self.spoken[i] if re.sub(r"[^a-z0-9']", "", wd.lower()).strip("'") == key]
        if len(hits) > n:
            return self.scenes[i][0] + hits[n]
        if fb is None:
            raise KeyError(f"word {word!r} not in scene {i}")
        return fb

    @staticmethod
    def tw(d, text, f, track=0):
        return d.textlength(text, font=f) + track * max(len(text) - 1, 0)

    def text(self, d, xy, text, f, fill, track=0, anchor="l"):
        """Tracked text; xy is (x, baseline). anchor l/m/r is horizontal."""
        x, y = xy
        wdt = self.tw(d, text, f, track)
        x -= {"l": 0, "m": wdt / 2, "r": wdt}[anchor]
        if not track:
            d.text((x, y), text, font=f, fill=fill, anchor="ls")
            return wdt
        for ch in text:
            d.text((x, y), ch, font=f, fill=fill, anchor="ls")
            x += d.textlength(ch, font=f) + track
        return wdt

    def bg(self, img, t, t0, k=0, col=None):
        """Flat background with a dot grid drifting ~1.5 % per shot."""
        img.paste((col or self.BG) + (255,), (0, 0, W, H))
        if col:
            return
        dirs = [(1, 0.4), (-1, 0.6), (0.5, -1), (-0.6, -1)]
        dx, dy = dirs[k % 4]
        s = 14 * (t - t0)
        ox, oy = int(dx * s) % 54 + 26, int(dy * s) % 54 + 26
        img.alpha_composite(self.dots, (0, 0), (ox, oy, ox + W, oy + H))

    def pop(self, img, lay, cx, cy, s, a=1.0):
        if s <= 0.01 or a <= 0:
            return
        if abs(s - 1) > 0.005:
            lay = lay.resize((max(1, int(lay.width * s)), max(1, int(lay.height * s))), Image.BILINEAR)
        img.alpha_composite(fade(lay, a), (int(cx - lay.width / 2), int(cy - lay.height / 2)))

    def slam(self, img, text, f, fill, cx, cy, t, t0, track=0):
        """Big word slam: hard in, scale 1.15 -> 1 over 4 frames."""
        if t < t0:
            return
        d0 = ImageDraw.Draw(img)
        wdt = int(self.tw(d0, text, f, track)) + 20
        hgt = int(f.size * 1.3)
        lay = Image.new("RGBA", (wdt, hgt), (0, 0, 0, 0))
        self.text(ImageDraw.Draw(lay), (10, int(f.size * 1.0)), text, f, fill, track)
        s = 1.15 - 0.15 * ease(p01(t, t0, 4 / FPS))
        self.pop(img, lay, cx, cy, s)

    def typed(self, img, x, y, lines, t, t0, f, fill=None, cps=32, lh=None, hi=(), hicol=None, cursor=True, anchor="l"):
        """Lines that type in, character by character, with an accent cursor. Words in hi are accent."""
        if t < t0:
            return 0
        d = ImageDraw.Draw(img)
        fill, hicol = fill or self.INK, hicol or self.ACC
        lh = lh or int(f.size * 1.12)
        n = int((t - t0) * cps)
        total = sum(len(ln) for ln in lines)
        cx = cy = None
        for k, ln in enumerate(lines):
            show = ln[:max(0, n)]
            n -= len(ln)
            if not show:
                break
            yy = y + k * lh
            xx = x - (d.textlength(ln, font=f) / 2 if anchor == "m" else 0)
            for wd in re.split(r"(\s+)", show):
                col = hicol if re.sub(r"[^\w]", "", wd) in hi else fill
                d.text((xx, yy), wd, font=f, fill=col, anchor="ls")
                xx += d.textlength(wd, font=f)
            cx, cy = xx, yy
        typing = int((t - t0) * cps) < total
        if cursor and cx is not None and (typing or (t - t0 - total / cps) % 0.5 < 0.25) and t - t0 - total / cps < 0.8:
            d.rectangle([cx + 6, cy - f.size * 0.72, cx + 6 + f.size * 0.09, cy + f.size * 0.06], fill=self.ACC)
        return total / cps

    def decode(self, img, xy, text, t, t0, f, fill, track=4, cps=25, anchor="l", seed=0):
        if t < t0:
            return
        s = typewriter_decode(text, t - t0, cps, seed=seed)
        d = ImageDraw.Draw(img)
        # keep the final width so the text does not wobble while it decodes
        wdt = self.tw(d, text, f, track)
        x = xy[0] - {"l": 0, "m": wdt / 2, "r": wdt}[anchor]
        self.text(d, (x, xy[1]), s, f, fill, track)

    def pill(self, img, cx, cy, text, t, t0, fg=None, bg=None, size=28, cps=25, track=4, anchor="m", seed=1):
        """Mono caps label in a pill: pill pops (0.2 s), text decodes inside."""
        if t < t0:
            return
        fg, bg = fg or self.BG, bg or self.INK
        f = self.mono[size]
        d = ImageDraw.Draw(img)
        wdt = self.tw(d, text, f, track) + 2 * 20
        hgt = size + 22
        x0 = cx - {"l": 0, "m": wdt / 2, "r": wdt}[anchor]
        s = ease_out_back(p01(t, t0, 0.22))
        hw, hh = wdt / 2 * (0.4 + 0.6 * s), hgt / 2 * s
        mx = x0 + wdt / 2
        d.rounded_rectangle([mx - hw, cy - hh, mx + hw, cy + hh], radius=int(min(hh, 10)) if hh > 2 else 0, fill=bg)
        if s > 0.6:
            self.text(d, (x0 + 20, cy + size * 0.36), typewriter_decode(text, t - t0 - 0.08, cps, seed=seed), f, fg, track)

    # ---------- icons ----------
    def icon(self, d, name, cx, cy, s, col, bgc=None):
        """Simple line icons drawn at half-size s."""
        lw = max(3, int(s * 0.12))
        if name == "crown":
            pts = [(cx - s, cy + s * .5), (cx - s, cy - s * .45), (cx - s * .5, cy), (cx, cy - s * .7),
                   (cx + s * .5, cy), (cx + s, cy - s * .45), (cx + s, cy + s * .5)]
            d.polygon(pts, fill=col)
            for x in (-s, 0, s):
                y = cy - s * (.45 if x else .7)
                d.ellipse([cx + x - s * .14, y - s * .32, cx + x + s * .14, y - s * .04], fill=col)
        elif name == "house":
            d.polygon([(cx - s, cy - s * .1), (cx, cy - s * .9), (cx + s, cy - s * .1)], fill=col)
            d.rectangle([cx - s * .72, cy - s * .1, cx + s * .72, cy + s * .8], fill=col)
            if bgc:
                d.rectangle([cx - s * .2, cy + s * .25, cx + s * .2, cy + s * .8], fill=bgc)
        elif name == "tree":
            d.rectangle([cx - s * .1, cy, cx + s * .1, cy + s], fill=col)
            for ox, oy, r in ((0, -.45, .5), (-.42, -.05, .38), (.42, -.05, .38)):
                d.ellipse([cx + (ox - r) * s, cy + (oy - r) * s, cx + (ox + r) * s, cy + (oy + r) * s], fill=col)
        elif name == "garden":
            for ox, k in ((-.5, .62), (.45, .8)):
                x = cx + ox * s
                d.rectangle([x - s * .07, cy - s * .1, x + s * .07, cy + s * .7], fill=col)
                d.ellipse([x - s * .38 * k * 1.3, cy - s * .75 * k - s * .1, x + s * .38 * k * 1.3, cy - s * .1 + s * .1], fill=col)
            d.rectangle([cx - s, cy + s * .7, cx + s, cy + s * .7 + lw], fill=col)
        elif name == "pillar":
            d.rectangle([cx - s * .22, cy - s * .55, cx + s * .22, cy + s], fill=col)
            d.rectangle([cx - s * .36, cy - s * .7, cx + s * .36, cy - s * .55], fill=col)
            d.ellipse([cx - s * .26, cy - s * 1.05, cx + s * .26, cy - s * .62], fill=col)
        elif name == "temple":
            d.rectangle([cx - s, cy - s * .1, cx + s, cy + s * .8], fill=col)
            d.rectangle([cx - s * .6, cy - s * .5, cx + s * .6, cy - s * .1], fill=col)
            d.rectangle([cx - s * .25, cy - s * .85, cx + s * .25, cy - s * .5], fill=col)
        elif name == "strata":
            for k in range(4):
                y = cy - s * .8 + k * s * .45
                d.rectangle([cx - s, y, cx + s, y + s * .3], fill=col if k % 2 == 0 else self.MUTED)
        elif name == "q":
            d.text((cx, cy + s * .05), "?", font=self.f(int(s * 1.9), "Black"), fill=col, anchor="mm")

    def tile(self, name, kind="tile", size=128, dim=False):
        k = ("tile", name, kind, size, dim)
        if k in self.cache:
            return self.cache[k]
        S = size * 2
        lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        if kind == "diamond":
            dia = [(S / 2, 4), (S - 4, S / 2), (S / 2, S - 4), (4, S / 2)]
            d.polygon(dia, fill=self.ACC)
            m = Image.new("L", (S, S), 0)
            ImageDraw.Draw(m).polygon(dia, fill=255)
            h = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            hd = ImageDraw.Draw(h)
            for x in range(-S, S, 18):
                hd.line([(x, S), (x + S, 0)], fill=(200, 48, 24, 255), width=5)
            lay.paste(h, (0, 0), Image.composite(h.getchannel("A"), Image.new("L", (S, S), 0), m))
            d.polygon(dia, outline=self.INK, width=8)
            self.icon(d, name, S / 2, S / 2 + 6, S * .22, self.INK)
        else:
            body = (20, 58, 44) if not dim else (16, 40, 32)
            line = self.INK if not dim else self.MUTED
            d.rectangle([6, 6, S - 6, S - 6], fill=body, outline=line, width=10)
            self.icon(d, name, S / 2, S / 2 + 4, S * .26, line, body)
        lay = lay.resize((size, size), Image.LANCZOS)
        self.cache[k] = lay
        return lay

    def pin(self, img, x, y, t, t0, icon, label=None, kind="tile", lt=None, up=150, size=118,
            fg=None, bg=None, dim=False, below=56, side="m"):
        """Pin block: tile pops 0 -> 1.08 -> 1, stem draws 0.15 s, point ring, then the pill decodes."""
        if t < t0:
            return
        d = ImageDraw.Draw(img)
        s = ease_out_back(p01(t, t0, 0.28))
        tx, ty = x, y - up
        sp = ease(p01(t, t0 + 0.2, 0.15))
        if sp > 0:
            y0 = ty + size / 2 + 4
            d.line([(x, y0), (x, y0 + (y - 10 - y0) * sp)], fill=self.INK, width=4)
            if sp >= 1:
                d.ellipse([x - 10, y - 10, x + 10, y + 10], outline=self.INK, width=4)
                d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=self.INK)
        self.pop(img, self.tile(icon, kind, size, dim), tx, ty, s)
        if label:
            if kind == "diamond" and fg is None:
                fg, bg = self.INK, self.ACC
            self.pill(img, x, y + below, label, t, t0 + 0.35 if lt is None else lt, fg, bg)

    # ---------- map ----------
    def cam_at(self, t, keys, oy=860):
        """keys: [(time, scale, lon, lat)]. Cubic in-out between keys, zoom in log space."""
        if t <= keys[0][0]:
            k = keys[0]
            return camera(k[1], *U(k[2], k[3]), oy=oy)
        for a, b in zip(keys, keys[1:]):
            if t < b[0]:
                p = ease_in_out((t - a[0]) / max(b[0] - a[0], 1e-6))
                s = np.exp(np.log(a[1]) + (np.log(b[1]) - np.log(a[1])) * p)
                ua, ub = np.array(U(a[2], a[3])), np.array(U(b[2], b[3]))
                # keep the zoom and pan in step: pan in screen space at the current zoom
                wa, wb = 1 / a[1], 1 / b[1]
                q = (1 / s - wa) / (wb - wa) if abs(wb - wa) > 1e-12 else p
                c = ua + (ub - ua) * clamp(q)
                return camera(s, c[0], c[1], oy=oy)
        k = keys[-1]
        return camera(k[1], *U(k[2], k[3]), oy=oy)

    def map(self, img, cam, lit=0.0, a=1.0, hi_col=None):
        """Flat land, BG borders, Nepal lightened by lit (0..1). Drawn at 2x then reduced."""
        SS = 2
        lay = Image.new("RGB", (W * SS, H * SS), self.BG)
        d = ImageDraw.Draw(lay)
        sc, cx, cy = cam.scale * SS, cam.cx, cam.cy
        ox, oy = W / 2 * SS, cam(cam.cx, cam.cy)[1] * SS
        bw = max(2, int(3 * SS))
        nep = lerp(self.LAND, hi_col or self.HI, clamp(lit))
        for name in ["China", "India", "Pakistan", "Afghanistan", "Bangladesh", "Myanmar", "Bhutan", "Sri Lanka", "Nepal"]:
            for r in self.geo[name]:
                xs = ox + (r[:, 0] - cx) * sc
                ys = oy + (r[:, 1] - cy) * sc
                if xs.max() < 0 or xs.min() > W * SS or ys.max() < 0 or ys.min() > H * SS:
                    continue
                pts = list(zip(xs.tolist(), ys.tolist()))
                d.polygon(pts, fill=nep if name == "Nepal" else self.LAND)
                d.line(pts + pts[:1], fill=self.BG, width=bw)
        lay = lay.resize((W, H), Image.BILINEAR)
        if a < 1:
            lay = Image.blend(Image.new("RGB", (W, H), self.BG), lay, clamp(a))
        img.paste(lay.convert("RGBA"), (0, 0))

    def spot(self, img, x, y, r, a):
        """Dim everything outside a circle (focus beat). a: 0..1, r: radius in px."""
        if a <= 0:
            return
        m = Image.new("L", (W, H), int(150 * clamp(a)))
        ImageDraw.Draw(m).ellipse([x - r, y - r, x + r, y + r], fill=0)
        img.paste(self.DARK + (255,), (0, 0, W, H), m)
        ImageDraw.Draw(img).ellipse([x - r, y - r, x + r, y + r], outline=self.INK + (int(120 * clamp(a)),), width=2)

    def at(self, cam, place):
        return cam(*U(*PLACES[place]))

    def map_name(self, img, cam, text, lon, lat, t, t0, size=24):
        x, y = cam(*U(lon, lat))
        self.decode(img, (x, y), text, t, t0, self.mono[size], self.MUTED, track=6, anchor="m", seed=len(text))

    # ---------- chrome ----------
    def caption_pill(self, img, t):
        for a, b, lines, real in self.caps:
            if not a <= t < b:
                continue
            d = ImageDraw.Draw(img)
            f = self.f(40, "SemiBold")
            words = " ".join(lines).split()
            starts = real if real and len(real) == len(words) else [a + (b - a) * k / len(words) for k in range(len(words))]
            rows, row = [], []
            for wd in words:
                if row and d.textlength(" ".join(row + [wd]), font=f) > 820:
                    rows.append(row)
                    row = []
                row.append(wd)
            rows.append(row)
            lh, pad = 54, 18
            wmax = max(d.textlength(" ".join(r), font=f) for r in rows)
            hgt = lh * len(rows) + 2 * pad
            cy = 1490
            q = ease(p01(t, a, 0.1))
            lay = Image.new("RGBA", (W, hgt), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.rounded_rectangle([(W - wmax) / 2 - 30, 0, (W + wmax) / 2 + 30, hgt - 1], 24, fill=self.DARK + (230,))
            j = 0
            sp = d.textlength(" ", font=f)
            for k, r in enumerate(rows):
                x = (W - d.textlength(" ".join(r), font=f)) / 2
                for wd in r:
                    on = starts[j] <= t + 0.02
                    ld.text((x, pad + k * lh + lh * 0.74), wd, font=f, fill=self.INK + ((255 if on else 105),), anchor="ls")
                    x += d.textlength(wd, font=f) + sp
                    j += 1
            img.alpha_composite(fade(lay, q), (0, int(cy - hgt / 2)))
            return

    def chrome(self, img, t):
        self.shirorekha(img, t)
        img.alpha_composite(self.wm_small, ((W - self.wm_small.width) // 2, 230))

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        T["how"], T["buddha0"], T["two"], T["years"] = w(0, "How"), w(0, "Buddha"), w(0, "two"), w(0, "years")
        T["s1"] = self.scenes[1][0]
        for k, (word, n) in {"story": ("story", 0), "goes": ("goes", 0), "like": ("like", 0), "queen": ("Queen", 0),
                             "maya": ("Maya", 0), "shakya": ("Shakya", 0), "travel": ("travelling", 0),
                             "parents": ("parents", 0), "home": ("home", 0), "she": ("She", 0), "stopped": ("stopped", 0),
                             "garden": ("garden", 0), "lumbini": ("Lumbini", 0), "held": ("held", 0), "tree": ("tree", 0),
                             "birth": ("birth", 0), "son": ("son", 0), "sidd": ("Siddhartha", 0), "gautama": ("Gautama", 0),
                             "later": ("Later", 0), "buddha1": ("Buddha", 0)}.items():
            T[k] = w(1, word, n)
        for k, word in {"for": "For", "pilgrims": "pilgrims", "came": "came", "then2": "Then", "lost": "lost",
                        "under": "under", "forest": "forest", "terai": "Terai"}.items():
            T[k] = w(2, word)
        for k, word in {"in": "In", "six": "six", "buried": "buried", "stone": "stone", "pillar": "pillar", "dug": "dug",
                        "carved": "Carved", "here": "here", "buddha3": "Buddha", "born3": "born", "who": "Who",
                        "next": "next"}.items():
            T[k] = w(3, word)
        for k, word in {"then4": "Then", "thirteen": "thirteen", "arch": "archaeologists", "dug4": "dug",
                        "under4": "under", "maya4": "Maya", "temple": "temple", "they": "They", "post": "post",
                        "holes": "holes", "shrine": "shrine", "built": "built", "open": "open", "maybe": "maybe",
                        "tree4": "tree", "dated": "dated", "sixth": "sixth", "century": "century", "bc": "BC",
                        "some": "Some", "argue": "argue", "date": "date"}.items():
            T[k] = w(4, word)
        T["they2"] = w(4, "They", 1)
        for k, word in {"so": "So", "answer": "answer", "stone5": "stone", "soil": "soil", "lumbini5": "Lumbini",
                        "nepal5": "Nepal", "place": "place", "became": "became", "unesco": "UNESCO",
                        "world": "World", "nineteen": "nineteen"}.items():
            T[k] = w(5, word)
        for k, word in {"nextt": "Next", "emperor": "emperor", "left": "left", "pillar6": "pillar",
                        "wrote": "wrote", "it6": "it", "follow": "Follow"}.items():
            T[k] = w(6, word)
        T["end"] = T["it6"] + 0.45
        self.T = T
        ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", ["Lost and", "found"])
        ch2 = lambda img, t, t0: self.s_chapter(img, t, t0, "02", ["The dig,", "2013"], hi=("2013",),
                                                sub="ARCHAEOLOGISTS · 2013", sub_t=T["arch"])
        S = [
            (0.0, self.s_hook),
            (0.85, self.s_hook2),
            (T["how"], self.s_title),
            (T["two"], self.s_stat2500),
            (T["years"], self.s_wide_map),
            (T["s1"], self.s_three),
            (T["queen"], self.s_queen),
            (T["travel"], self.s_route),
            (T["stopped"], self.s_lumbini),
            (T["tree"], self.s_tree),
            (T["sidd"], self.s_name),
            (self.scenes[2][0], ch1),
            (T["then2"], self.s_lost),
            (T["under"], self.s_forest),
            (T["in"], self.s_1896),
            (T["stone"], self.s_soil),
            (T["carved"], self.s_inscription),
            (T["who"], self.s_who),
            (T["then4"], ch2),
            (T["arch"], self.s_digmap),
            (T["temple"], self.s_temple),
            (T["post"], self.s_plan),
            (T["open"], self.s_plan2),
            (T["they2"], self.s_chart),
            (T["some"], self.s_chart2),
            (T["so"], self.s_answer),
            (T["lumbini5"], self.s_nepal),
            (T["became"], self.s_stamp1997),
            (T["nextt"], self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.shots = S
        self.no_caps = {ch1, ch2, self.s_endcard}
        self.big = [t0 for t0, fn in S if fn in (ch1, ch2)] + [T["end"]]  # chapter cards + end card get the big hit

    # ---------- frame ----------
    def frame(self, i):
        t = i / FPS
        k = max(j for j, (a, _) in enumerate(self.shots) if a <= t)
        t0, fn = self.shots[k]
        img = Image.new("RGBA", (W, H), self.BG + (255,))
        self._k = k
        fn(img, t, t0)
        if fn is not self.s_endcard:
            self.chrome(img, t)
        if fn not in self.no_caps:
            self.caption_pill(img, t)
        out = img.convert("RGB")
        return Image.blend(out, self.grain[i % 4], 0.03)

    # ================= shots =================
    def s_hook(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        f = self.f(760, "Black")
        s = 1.15 - 0.15 * ease(p01(t, t0, 4 / FPS))
        s *= 1 + 0.04 * ease_in_out(p01(t, 0, 1.2))
        lay = self.cache.get("qmark")
        if lay is None:
            lay = Image.new("RGBA", (700, 900), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((350, 450), "?", font=f, fill=self.INK, anchor="mm")
            self.cache["qmark"] = lay
        self.pop(img, lay, 540, 840, s)
        d = ImageDraw.Draw(img)
        self.decode(img, (90, 1380), "EP 2 · LUMBINI", t, 0.35, self.mono[44], self.BG, track=6)
        self.decode(img, (90, 1440), "HISTORY OF NEPAL", t, 0.55, self.mono[30], self.DARK, track=6)

    def s_hook2(self, img, t, t0):
        """Second hook beat: colours flip, the ? tilts and grows."""
        self.bg(img, t, t0, col=self.DARK)
        s = 1.3 - 0.2 * ease_out_back(p01(t, t0, 5 / FPS))
        s *= 1 + 0.05 * ease_in_out(p01(t, t0, 1.3))
        lay = self.cache.get("qmark2")
        if lay is None:
            lay = Image.new("RGBA", (900, 1000), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((450, 500), "?", font=self.f(760, "Black"), fill=self.ACC, anchor="mm")
            lay = lay.rotate(-14, resample=Image.BICUBIC)
            self.cache["qmark2"] = lay
        self.pop(img, lay, 560, 800, s)
        self.decode(img, (90, 1380), "EP 2 · LUMBINI", t, 0.35, self.mono[44], self.INK, track=6)
        self.decode(img, (90, 1440), "HISTORY OF NEPAL", t, 0.55, self.mono[30], self.ACC, track=6)

    def s_title(self, img, t, t0):
        self.bg(img, t, t0, 1)
        f = self.f(92, "Bold")
        self.typed(img, 90, 700, ["How do we know"], t, t0, f, cps=34, cursor=t < self.T["buddha0"])
        self.typed(img, 90, 700 + 120, ["where the Buddha", "was born?"], t, self.T["buddha0"] - 0.05, f, cps=40,
                   hi=("Buddha",), lh=120)

    def s_stat2500(self, img, t, t0):
        self.bg(img, t, t0, 2)
        f = self.f(300, "ExtraBold")
        n = int(round(2500 * ease(p01(t, t0, 0.45)) / 50) * 50)
        self.slam(img, f"{n:,}", f, self.ACC, 540, 860, t, t0)
        self.decode(img, (540, 1080), "YEARS AGO", t, t0 + 0.3, self.mono[48], self.INK, track=8, anchor="m")
        d = ImageDraw.Draw(img)
        p = ease(p01(t, t0 + 0.15, 0.4))
        if p:
            d.line([(540 - 260 * p, 1130), (540 + 260 * p, 1130)], fill=self.MUTED, width=3)

    def s_wide_map(self, img, t, t0):
        cam = self.cam_at(t, [(t0, 26, 80.5, 23.5), (t0 + 1.2, 46, 84.0, 27.6)], oy=880)
        self.map(img, cam, lit=ease(p01(t, t0 + 0.45, 0.3)), a=ease(p01(t, t0, 0.3)))
        self.map_name(img, cam, "INDIA", 79.0, 22.5, t, t0 + 0.25, 26)
        self.map_name(img, cam, "CHINA", 85.5, 32.5, t, t0 + 0.4, 26)
        x, y = self.at(cam, "nepal")
        self.pill(img, x, y + 4, "NEPAL?", t, t0 + 0.7, self.BG, self.INK, size=30)

    def s_three(self, img, t, t0):
        self.bg(img, t, t0, 3)
        self.typed(img, 90, 560, ["The story"], t, t0, self.f(96, "Bold"), cps=28, cursor=False)
        items = [("crown", "A QUEEN", t0 + 0.1), ("garden", "A GARDEN", self.T["story"] + 0.1), ("tree", "A TREE", self.T["like"] + 0.1)]
        d = ImageDraw.Draw(img)
        for k, (ic, lab, ts) in enumerate(items):
            cx = 200 + k * 340
            s = ease_out_back(p01(t, ts, 0.3))
            self.pop(img, self.tile(ic, "diamond" if k == 0 else "tile", 220), cx, 860, s)
            self.pill(img, cx, 1040, lab, t, ts + 0.2, size=28)
            if k:
                p = ease(p01(t, ts - 0.15, 0.35))
                dotted_line_draw(d, [(cx - 340 + 125, 860), (cx - 125, 860)], p, self.MUTED, width=4, dash=8, gap=8, arrow=12)

    def _story_map(self, img, t, cam):
        self.map(img, cam, lit=1.0)
        self.map_name(img, cam, "NEPAL", 83.35, 27.86, t, -1, 24)
        self.map_name(img, cam, "INDIA", 83.2, 27.28, t, -1, 24)

    def s_queen(self, img, t, t0):
        T = self.T
        cam = self.cam_at(t, [(t0, 1450, 83.12, 27.52), (T["travel"], 1900, 83.07, 27.53)], oy=900)
        self._story_map(img, cam=cam, t=t)
        x, y = self.at(cam, "kapilavastu")
        u = ease(p01(t, T["shakya"] - 0.1, 0.35))
        self.spot(img, x, y - 40, 420 - 120 * u, u)
        self.pin(img, x, y, t, t0, "crown", "QUEEN MAYA", kind="diamond", lt=T["maya"], size=150, up=170)
        self.decode(img, (x, y + 128), "SHAKYA CLAN", t, T["shakya"], self.mono[30], self.SEC, track=6, anchor="m")
        self.decode(img, (x, y - 290), "KAPILAVASTU", t, t0 + 0.6, self.mono[24], self.MUTED, track=6, anchor="m")

    def _route(self, cam):
        k, l, dv = (self.at(cam, p) for p in ("kapilavastu", "lumbini", "devadaha"))
        mid = ((k[0] + l[0]) / 2 - 20, (k[1] + l[1]) / 2 + 40)
        mid2 = ((l[0] + dv[0]) / 2 + 10, (l[1] + dv[1]) / 2 + 50)
        return [k, mid, l, mid2, dv]

    def s_route(self, img, t, t0):
        T = self.T
        cam = self.cam_at(t, [(t0, 1150, 83.30, 27.57), (T["stopped"], 1200, 83.30, 27.57)], oy=900)
        self._story_map(img, cam=cam, t=t)
        d = ImageDraw.Draw(img)
        pts = self._route(cam)
        p = ease_in_out(p01(t, t0, T["parents"] - t0 + 0.05))
        dotted_line_draw(d, pts, p, self.INK, width=5, dash=12, gap=10, arrow=20)
        x, y = self.at(cam, "kapilavastu")
        self.pin(img, x, y, t, -9, "crown", "QUEEN MAYA", kind="diamond", size=110, up=140, below=50)
        x, y = self.at(cam, "devadaha")
        self.pin(img, x, y, t, T["parents"], "house", "PARENTS' HOME", lt=T["home"], up=150)
        # the queen sets out: a dot travels the route and stops at Lumbini on "stopped"
        ts = T["home"] + 0.35
        if t > ts:
            q = ease_in_out(p01(t, ts, T["stopped"] - ts))
            seg = [np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(pts, pts[1:])]
            stop = (seg[0] + seg[1]) / sum(seg)
            tip = dotted_line_draw(ImageDraw.Draw(Image.new("L", (1, 1))), pts, q * stop, 0, arrow=0)
            if tip:
                d.ellipse([tip[0] - 15, tip[1] - 15, tip[0] + 15, tip[1] + 15], fill=self.ACC, outline=self.INK, width=4)

    def s_lumbini(self, img, t, t0):
        T = self.T
        cam = self.cam_at(t, [(t0, 1200, 83.30, 27.57), (T["garden"], 1200, 83.30, 27.57),
                              (T["lumbini"] + 0.1, 2400, 83.262, 27.50), (T["tree"], 2480, 83.262, 27.50)], oy=900)
        self._story_map(img, cam=cam, t=t)
        d = ImageDraw.Draw(img)
        pts = self._route(cam)
        dotted_line_draw(d, pts, 1.0, self.INK, width=5, dash=12, gap=10, arrow=20)
        x, y = self.at(cam, "kapilavastu")
        self.pin(img, x, y, t, -9, "crown", None, kind="diamond", size=110, up=140)
        x, y = self.at(cam, "devadaha")
        self.pin(img, x, y, t, -9, "house", None, up=150)
        lx, ly = self.at(cam, "lumbini")
        # the travelling dot rests here and pulses
        r = 15 + 4 * np.sin((t - t0) * 9)
        d.ellipse([lx - r, ly - r, lx + r, ly + r], fill=self.ACC, outline=self.INK, width=4)
        u = ease(p01(t, T["garden"], 0.5))
        self.spot(img, lx, ly - 60, 560 - 250 * u, u)
        self.pin(img, lx, ly, t, T["lumbini"] - 0.05, "garden", "LUMBINI", lt=T["lumbini"] + 0.25, size=150, up=190, below=64)
        if t > T["held"]:
            for k in range(2):
                u = p01(t, T["held"] + k * 0.25, 0.7)
                if 0 < u < 1:
                    rr = 20 + 90 * ease(u)
                    d.ellipse([lx - rr, ly - rr, lx + rr, ly + rr], outline=self.INK + (int(255 * (1 - u)),), width=3)

    def s_tree(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0)
        d = ImageDraw.Draw(img)
        base, cx = 1200, 540
        g = ease(p01(t, t0, 0.3))
        d.line([(cx - 330, base), (cx + 330, base)], fill=self.MUTED, width=3)
        if g:
            d.rectangle([cx - 16, base - 380 * g, cx + 16, base], fill=self.SEC)
            for k, (ox, oy, r, side) in enumerate([(0, -470, 150, 0), (-150, -360, 120, 1), (150, -360, 120, 1),
                                                   (-80, -560, 110, 0), (90, -560, 110, 0), (0, -300, 100, 1)]):
                s = ease_out_back(p01(t, t0 + 0.15 + k * 0.06, 0.3))
                if s > 0:
                    rr = r * s
                    d.ellipse([cx + ox - rr, base + oy - rr, cx + ox + rr, base + oy + rr], fill=self.HI if side else (60, 130, 102))
        # birth: a small burst at the foot of the tree
        u = p01(t, T["birth"], 0.35)
        if u > 0:
            bx, by = cx + 170, base - 40
            for k in range(10):
                a = k / 10 * 2 * np.pi
                r0, r1 = 34, 34 + 60 * ease(u)
                d.line([(bx + np.cos(a) * r0, by + np.sin(a) * r0), (bx + np.cos(a) * r1, by + np.sin(a) * r1)], fill=self.ACC, width=6)
            s = ease_out_back(u)
            d.ellipse([bx - 22 * s, by - 22 * s, bx + 22 * s, by + 22 * s], fill=self.INK)
        self.pill(img, cx + 170, base + 80, "A SON", t, T["son"], self.INK, self.ACC, size=30)
        self.decode(img, (90, 470), "LUMBINI · SAL TREE", t, t0 + 0.2, self.mono[28], self.MUTED, track=6)

    def s_name(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1)
        f = self.f(118, "Bold")
        self.typed(img, 90, 640, ["Siddhartha"], t, t0, f, cps=26, cursor=t < T["gautama"])
        self.typed(img, 90, 640 + 130, ["Gautama"], t, T["gautama"], f, cps=24, cursor=t < T["later"])
        d = ImageDraw.Draw(img)
        p = ease_in_out(p01(t, T["later"], 0.5))
        dotted_line_draw(d, [(150, 840), (150, 1020)], p, self.MUTED, width=5, dash=10, gap=9, arrow=20)
        self.decode(img, (200, 950), "LATER", t, T["later"] + 0.1, self.mono[30], self.MUTED, track=6)
        self.slam(img, "the Buddha", self.f(150, "ExtraBold"), self.ACC, 540, 1140, t, T["buddha1"])
        u = ease(p01(t, T["buddha1"] + 0.3, 0.5))
        if u:
            d.line([(110, 1235), (110 + 800 * u, 1235)], fill=self.ACC, width=6)

    def s_chapter(self, img, t, t0, num, title, hi=(), sub=None, sub_t=None):
        """Chapter card: hard cut, accent slash + mono number types, title types, hold."""
        self.bg(img, t, t0, 2)
        d = ImageDraw.Draw(img)
        if t >= t0:
            d.text((90, 760), "/", font=self.f(76, "Bold"), fill=self.ACC, anchor="ls")
        if t >= t0 + 0.08:
            self.text(d, (140, 760), typewriter_decode(num, t - t0 - 0.08, 10, seed=2, glyphs="0123456789"), self.mono[48], self.INK, 4)
        self.typed(img, 90, 900, title, t, t0 + 0.35, self.f(122, "Bold"), cps=22, lh=136, hi=hi)
        if sub:
            self.decode(img, (90, 1170), sub, t, sub_t, self.mono[28], self.MUTED, track=6)

    def s_lost(self, img, t, t0):
        T = self.T
        cam = self.cam_at(t, [(t0, 2400, 83.276, 27.50), (T["under"], 2250, 83.276, 27.50)], oy=900)
        self.map(img, cam, lit=1.0)
        lx, ly = self.at(cam, "lumbini")
        lost = t > T["lost"]
        self.pin(img, lx, ly, t, -9, "garden", None, size=150, up=190, dim=lost)
        if not lost:
            self.pill(img, lx, ly + 64, "LUMBINI", t, -9)
        else:
            self.pill(img, lx, ly + 64, "LOST", t, T["lost"], self.INK, self.ACC, size=30, seed=4)
        self.decode(img, (90, 470), "CENTURIES LATER", t, t0 + 0.1, self.mono[28], self.MUTED, track=6)

    def _trees(self):
        if "trees" not in self.cache:
            r = np.random.default_rng(7)
            pts = []
            while len(pts) < 70:
                x, y = r.uniform(40, 1040), r.uniform(330, 1480)
                if all(np.hypot(x - a, y - b) > 70 for a, b, _ in pts):
                    pts.append((x, y, r.uniform(0.8, 1.25)))
            self.cache["trees"] = sorted(pts, key=lambda q: -np.hypot(q[0] - 540, (q[1] - 900) * .8))
        return self.cache["trees"]

    def s_forest(self, img, t, t0):
        T = self.T
        cam = self.cam_at(t, [(t0, 2000, 83.276, 27.50), (t0 + 2.8, 1500, 83.276, 27.52)], oy=900)
        self.map(img, cam, lit=1.0)
        lx, ly = self.at(cam, "lumbini")
        self.pin(img, lx, ly, t, -9, "garden", None, size=130, up=170, dim=True)
        d = ImageDraw.Draw(img)
        for k, (x, y, s0) in enumerate(self._trees()):
            s = ease_out_back(p01(t, t0 + k * 0.012, 0.3)) * s0 * (1 + 0.0 * k)
            if s <= 0:
                continue
            # trees sit in screen space but drift with the camera pull-out
            x2, y2 = 540 + (x - 540) * cam.scale / 2000, 900 + (y - 900) * cam.scale / 2000
            r = 34 * s
            d.rectangle([x2 - 4 * s, y2, x2 + 4 * s, y2 + 34 * s], fill=self.DARK)
            d.ellipse([x2 - r, y2 - r * 1.5, x2 + r, y2 + r * 0.3], fill=(36, 92, 70), outline=self.DARK, width=3)
        self.pill(img, 540, 1450, "TERAI FOREST", t, T["terai"], size=30)

    def s_1896(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3)
        f = self.f(300, "ExtraBold")
        d = ImageDraw.Draw(img)
        s = typewriter_decode("1896", t - t0, cps=6, scramble=4, seed=3, glyphs="0123456789")
        if s:
            self.text(d, (540, 980), s.ljust(4)[:4] if len(s) < 4 else s, f, self.ACC, anchor="m")
        self.decode(img, (540, 1110), "A BURIED PILLAR", t, T["buried"] - 0.2, self.mono[44], self.INK, track=6, anchor="m")

    def s_soil(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0)
        d = ImageDraw.Draw(img)
        gy = 960
        d.rectangle([0, gy, W, 1500], fill=self.LAND)
        for k, y in enumerate(range(gy + 90, 1500, 110)):
            dotted_line_draw(d, [(0, y), (W, y)], 1, (36, 86, 68), width=3, dash=14, gap=12, arrow=0, offset=k * 9)
        r = np.random.default_rng(2)
        for _ in range(40):
            x, y, rr = r.uniform(0, W), r.uniform(gy + 30, 1490), r.uniform(5, 13)
            d.ellipse([x - rr, y - rr * .7, x + rr, y + rr * .7], fill=(18, 52, 40))
        rise = ease_out_back(p01(t, T["dug"], 0.55), 1.2)
        top = 1010 - 470 * rise
        px0, px1 = 470, 610
        bot = top + 560
        if rise <= 0:
            # buried: dashed outline that turns solid on "pillar"
            solid = t > T["pillar"]
            col = self.SEC if solid else self.MUTED
            pts = [(px0, bot), (px0, top), (px1, top), (px1, bot)]
            if solid:
                d.line(pts, fill=col, width=5)
            else:
                dotted_line_draw(d, pts, 1, col, width=4, dash=12, gap=10, arrow=0)
        else:
            lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.rectangle([px0, top, px1, min(bot, 1500)], fill=self.SEC)
            ld.rectangle([px0 - 20, top - 30, px1 + 20, top], fill=self.SEC)
            ld.ellipse([px0 + 15, top - 120, px1 - 15, top - 26], fill=self.SEC)
            img.alpha_composite(lay)
            d.rectangle([0, 1500, W, H], fill=self.BG)
            # flying soil bits
            u = p01(t, T["dug"], 0.6)
            if 0 < u < 1:
                for k in range(14):
                    a = np.pi * (0.1 + 0.8 * k / 13)
                    dist = 220 * ease(u)
                    x = 540 - np.cos(a) * dist
                    y = gy - np.sin(a) * dist * 1.1 + 300 * u * u
                    d.ellipse([x - 7, y - 7, x + 7, y + 7], fill=self.LAND)
        d.line([(0, gy), (W, gy)], fill=self.MUTED, width=3)
        if rise > 0.5:
            d.line([(px1 + 30, 700), (760, 700)], fill=self.INK, width=4)
        self.pill(img, 760, 700, "STONE PILLAR", t, T["dug"] + 0.35, anchor="l", size=28)
        self.decode(img, (90, 470), "LUMBINI · 1896", t, t0 + 0.1, self.mono[28], self.MUTED, track=6)

    def s_inscription(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1)
        z = 1.0 + 0.06 * ease_in_out(p01(t, t0, T["who"] - t0))
        cam = camera(z, 540, 780, 540, 780)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        a, b = cam(150, 540), cam(930, 1010)
        d.rounded_rectangle([a, b], 18, fill=self.SEC)
        r = np.random.default_rng(11)
        rows, cols = 4, 11
        gw = (b[0] - a[0] - 80) / cols
        gh = (b[1] - a[1] - 60) / rows
        p = p01(t, t0 + 0.05, 0.75)
        n_on = int(p * rows * cols)
        for k in range(rows * cols):
            if k >= n_on:
                break
            cx = a[0] + 40 + (k % cols + .5) * gw
            cy = a[1] + 30 + (k // cols + .5) * gh
            s = gw * .32
            kind = r.integers(5)
            col, lw = self.DARK, max(4, int(6 * z))
            d.line([(cx, cy - s), (cx, cy + s)], fill=col, width=lw)
            if kind == 0:
                d.line([(cx - s * .8, cy - s), (cx + s * .8, cy - s)], fill=col, width=lw)
            elif kind == 1:
                d.arc([cx - s * .8, cy - s * .2, cx + s * .8, cy + s], 180, 360, fill=col, width=lw)
            elif kind == 2:
                d.line([(cx - s * .8, cy + s), (cx + s * .8, cy + s)], fill=col, width=lw)
            elif kind == 3:
                d.ellipse([cx - s * .5, cy - s * .5, cx + s * .5, cy + s * .5], outline=col, width=lw)
            else:
                d.line([(cx, cy), (cx + s * .8, cy - s * .6)], fill=col, width=lw)
        img.alpha_composite(lay)
        self.decode(img, (540, 1120), "HIDA BUDHE JATE", t, T["here"], self.mono[48], self.INK, track=8, anchor="m")
        self.typed(img, 540, 1250, ["“Here the Buddha", "was born.”"], t, T["buddha3"] - 0.15, self.f(72, "Bold"),
                   cps=34, lh=88, hi=("Buddha",), anchor="m", cursor=False)
        self.decode(img, (90, 470), "CARVED IN BRAHMI", t, t0 + 0.15, self.mono[28], self.MUTED, track=6)

    def s_who(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2)
        s = ease_out_back(p01(t, t0, 0.3))
        self.pop(img, self.tile("q", "diamond", 300), 540, 780, s)
        self.pill(img, 540, 1010, "WHO?", t, t0 + 0.25, self.INK, self.ACC, size=34)
        d = ImageDraw.Draw(img)
        p = ease_in_out(p01(t, T["next"], 0.6))
        dotted_line_draw(d, [(250, 1200), (830, 1200)], p, self.INK, width=5, dash=12, gap=10, arrow=22)
        self.decode(img, (250, 1160), "NEXT EPISODE", t, T["next"] + 0.1, self.mono[30], self.MUTED, track=6)

    def s_temple(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3)
        cy = 640 + 360 * ease_in_out(p01(t, t0 + 0.1, 0.7))
        cam = camera(1.0, 540, cy, 540, 860)
        d = ImageDraw.Draw(img)
        gy = cam(0, 860)[1]
        d.rectangle([0, gy, W, H], fill=self.LAND)
        for k, y in enumerate(range(940, 1900, 120)):
            yy = cam(0, y)[1]
            dotted_line_draw(d, [(0, yy), (W, yy)], 1, (36, 86, 68), width=3, dash=14, gap=12, arrow=0, offset=k * 7)
        hl = ease(p01(t, T["temple"], 0.3))
        fill = lerp(self.BG, self.INK, hl * 0.85)
        for (x0, y0, x1, y1) in [(300, 600, 780, 860), (380, 520, 700, 600), (470, 460, 610, 520)]:
            p0, p1 = cam(x0, y0), cam(x1, y1)
            d.rectangle([p0, p1], fill=fill, outline=self.INK, width=4)
        # older brick floor and the post holes far below
        p0, p1 = cam(260, 1010), cam(820, 1060)
        for x in range(int(p0[0]), int(p1[0]), 46):
            d.rectangle([x, p0[1], x + 40, p0[1] + 22], fill=(36, 86, 68))
            d.rectangle([x + 20, p0[1] + 26, x + 60, p1[1]], fill=(36, 86, 68))
        holes = [cam(330 + k * 70, 1180) for k in range(7)]
        for k, (x, y) in enumerate(holes):
            s = ease_out_back(p01(t, T["they"] + k * 0.04, 0.25))
            if s > 0:
                d.ellipse([x - 16 * s, y - 22 * s, x + 16 * s, y + 22 * s], fill=self.DARK, outline=self.SEC, width=3)
        p = ease_in_out(p01(t, T["they"], 0.5))
        a, b = cam(280, 1110), cam(800, 1250)
        dotted_line_draw(d, [a, (b[0], a[1]), b, (a[0], b[1]), a], p, self.ACC, width=4, dash=10, gap=8, arrow=0)
        tx, ty = cam(540, 400)
        self.pill(img, tx, ty, "MAYA DEVI TEMPLE", t, t0 - 9, size=28)
        self.decode(img, (90, 470), "UNDER THE TEMPLE", t, t0 + 0.1, self.mono[28], self.MUTED, track=6)

    def s_digmap(self, img, t, t0):
        """Hero map: slam zoom from Nepal into Lumbini (overshoot), temple outline draws, push-in overshoot."""
        T = self.T
        L = (83.276, 27.469)
        cam = self.cam_at(t, [(t0, 60, 84.1, 28.1), (t0 + 0.6, 3100, *L), (t0 + 0.85, 2400, *L),
                              (T["maya4"], 2400, *L), (T["maya4"] + 0.3, 3300, *L), (T["maya4"] + 0.5, 3000, *L),
                              (T["temple"], 3050, *L)], oy=860)
        self.map(img, cam, lit=1.0, hi_col=(70, 150, 118))
        d = ImageDraw.Draw(img)
        lx, ly = cam(*U(*L))
        self.spot(img, lx, ly, 230, ease(p01(t, T["dug4"], 0.3)))
        d = ImageDraw.Draw(img)
        for k in range(2):
            u = p01(t, T["dug4"] + k * 0.25, 0.7)
            if 0 < u < 1:
                rr = 16 + 100 * ease(u)
                d.ellipse([lx - rr, ly - rr, lx + rr, ly + rr], outline=self.ACC, width=4)
        p = ease_in_out(p01(t, T["under4"], 0.35))
        if p > 0:
            w2, h2 = 170, 120
            box = [(lx - w2, ly - h2), (lx + w2, ly - h2), (lx + w2, ly + h2), (lx - w2, ly + h2), (lx - w2, ly - h2)]
            dotted_line_draw(d, box, p, self.ACC, width=5, dash=12, gap=9, arrow=0)
        d.ellipse([lx - 12, ly - 12, lx + 12, ly + 12], fill=self.ACC, outline=self.INK, width=4)
        if cam.scale < 400:
            self.pill(img, lx, ly + 60, "LUMBINI", t, t0 - 9, size=28)
        else:
            self.pill(img, lx, ly + 185, "MAYA DEVI TEMPLE", t, T["maya4"] + 0.1, size=28)
        self.decode(img, (90, 470), "LUMBINI · 2013", t, t0 + 0.1, self.mono[28], self.MUTED, track=6)

    def _holes(self):
        pts = []
        for k in range(12):
            a = k / 12 * 2 * np.pi + np.pi / 12
            r = 250 / max(abs(np.cos(a)), abs(np.sin(a)))
            pts.append((540 + np.cos(a) * r, 840 + np.sin(a) * r))
        return pts

    def _plan(self, img, t, cam, line_p):
        d = ImageDraw.Draw(img)
        a, b = cam(200, 500), cam(880, 1180)
        d.rectangle([a, b], fill=(18, 56, 42))
        step = 68 * cam.scale
        x = a[0]
        while x <= b[0] + 1:
            d.line([(x, a[1]), (x, b[1])], fill=(28, 72, 56), width=2)
            x += step
        y = a[1]
        while y <= b[1] + 1:
            d.line([(a[0], y), (b[0], y)], fill=(28, 72, 56), width=2)
            y += step
        pts = [cam(*q) for q in self._holes()]
        if line_p > 0:
            dotted_line_draw(d, pts + pts[:1], line_p, self.SEC, width=5, dash=12, gap=9, arrow=0)
        return d, pts

    def s_plan(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0)
        z = 1.0 + 0.03 * ease_in_out(p01(t, t0, 2.0))
        cam = camera(z, 540, 840, 540, 840)
        d, pts = self._plan(img, t, cam, ease_in_out(p01(t, T["shrine"], 0.6)))
        for k, (x, y) in enumerate(pts):
            s = ease_out_back(p01(t, T["holes"] + k * 0.05, 0.25)) * cam.scale
            if s > 0:
                d.ellipse([x - 20 * s, y - 20 * s, x + 20 * s, y + 20 * s], fill=self.DARK, outline=self.INK, width=4)
        self.pill(img, 540, 1250, "POST HOLES", t, T["holes"], size=28) if t < T["shrine"] else \
            self.pill(img, 540, 1250, "WOODEN SHRINE", t, T["shrine"], size=28, seed=3)
        self.decode(img, (90, 470), "TOP VIEW · UNDER THE TEMPLE", t, t0 + 0.1, self.mono[26], self.MUTED, track=5)

    def s_plan2(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1)
        z = 1.25 + 0.05 * ease_in_out(p01(t, t0, 2.0))
        cam = camera(z, 540, 840, 540, 820)
        d, pts = self._plan(img, t, cam, 1.0)
        for x, y in pts:
            s = cam.scale
            d.ellipse([x - 20 * s, y - 20 * s, x + 20 * s, y + 20 * s], fill=self.DARK, outline=self.INK, width=4)
        u = ease(p01(t, t0, 0.3))
        a, b = cam(380, 680), cam(700, 1000)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(lay).rectangle([a, b], fill=self.SEC + (int(70 * u),))
        img.alpha_composite(lay)
        self.decode(img, (540, b[1] + 48), "OPEN SPACE", t, t0 + 0.15, self.mono[28], self.SEC, track=6, anchor="m")
        s = ease_out_back(p01(t, T["tree4"], 0.32))
        if s > 0:
            self.pop(img, self.tile("tree", "tile", 170), 540, 830, s)
        if T["maybe"] < t < T["tree4"]:
            ImageDraw.Draw(img).text((540, 840), "?", font=self.f(150, "Black"), fill=self.SEC, anchor="mm")
        self.pill(img, 540, 1300, "MAYBE FOR A TREE", t, T["tree4"] + 0.2, self.INK, self.ACC, size=28)

    # timeline chart, years -> x
    @staticmethod
    def yx(y):
        return 120 + (y + 900) / 3000 * 840

    def _chart(self, img, t, cam, t0):
        T = self.T
        d = ImageDraw.Draw(img)
        ay = 1040
        p = ease_in_out(p01(t, t0 - 0.2, 0.4))
        a, b = cam(self.yx(-900), ay), cam(self.yx(2100), ay)
        d.line([a, (a[0] + (b[0] - a[0]) * p, b[1])], fill=self.SEC, width=5)
        f = self.mono[30]
        for k, (yr, lab) in enumerate([(-500, "500 BC"), (0, "AD 1"), (1000, "1000"), (2000, "2000")]):
            x, y = cam(self.yx(yr), ay)
            u = p01(t, t0 + k * 0.05, 0.2)
            if u > 0:
                d.line([(x, y), (x, y + 20 * u)], fill=self.SEC, width=4)
                self.text(d, (x, y + 56), lab, f, self.SEC, 3, anchor="m")
        for yr, lab, ic in ((1896, "1896", "pillar"), (2013, "2013", "strata")):
            x, y = cam(self.yx(yr), ay)
            d.ellipse([x - 9, y - 9, x + 9, y + 9], fill=self.INK)
        x, y = cam(self.yx(2013), ay)
        self.text(d, (x, y - 26), "DIG", self.mono[22], self.INK, 3, anchor="m")
        return d, ay

    def s_chart(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2)
        cam = camera(1.0, 540, 900, 540, 900)
        d, ay = self._chart(img, t, cam, t0)
        self.decode(img, (90, 470), "HOW OLD IS THE SHRINE?", t, t0, self.mono[34], self.INK, track=5)
        tx, ty = self.yx(-550), 920
        p = ease_in_out(p01(t, T["dated"], T["sixth"] - T["dated"]))
        dotted_line_draw(d, [(self.yx(2013), ty), (tx, ty)], p, self.ACC, width=5, dash=12, gap=9, arrow=20)
        if t > T["sixth"]:
            q = ease(p01(t, T["sixth"], 0.2))
            d.line([(tx, ty), (tx, ty + (ay - ty) * q)], fill=self.ACC, width=4)
            d.ellipse([tx - 12, ay - 12, tx + 12, ay + 12], fill=self.ACC)
        self.pill(img, tx - 30, 850, "6TH CENTURY BC", t, T["century"], self.INK, self.ACC, size=28, anchor="l")
        # year counter: runs back from the dig year as the arrow travels
        if t >= t0 + 0.1:
            yr = round(2013 + (-550 - 2013) * p)
            lab = f"{-yr} BC" if yr < 0 else f"AD {yr}"
            k = ease_out_back(p01(t, t0 + 0.1, 0.3))
            fs = max(8, int(120 * k))
            ImageDraw.Draw(img).text((540, 1290), lab, font=self.f(fs, "Black"), fill=self.ACC if yr < 0 else self.INK, anchor="mm")
        s = ease_out_back(p01(t, T["bc"], 0.35))
        if s > 0:
            lay = self.cache.get("bubble")
            if lay is None:
                lay = Image.new("RGBA", (380, 380), (0, 0, 0, 0))
                ld = ImageDraw.Draw(lay)
                ld.ellipse([4, 4, 375, 375], fill=self.SEC)
                for k, ln in enumerate(["EARLIEST", "BUDDHIST", "SHRINE", "FOUND"]):
                    self.text(ld, (190, 140 + k * 46), ln, self.mono[34], self.BG, 4, anchor="m")
                self.cache["bubble"] = lay
            dotted_line_draw(d, [(tx + 20, 830), (590, 740)], ease(p01(t, T["bc"], 0.3)), self.SEC, width=3, dash=8, gap=8, arrow=0)
            self.pop(img, lay, 760, 690, s)

    def s_chart2(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3)
        tx, ty = self.yx(-550), 920
        z = 1.7 + 0.08 * ease_in_out(p01(t, t0, 3.0))
        cam = camera(z, tx + 180, 980, 540, 900)
        d, ay = self._chart(img, t, cam, -9)
        mx, my = cam(tx, ty)
        ax, ayy = cam(tx, ay)
        d.line([(mx, my), (ax, ayy)], fill=self.ACC, width=5)
        d.ellipse([ax - 14, ayy - 14, ax + 14, ayy + 14], fill=self.ACC)
        # dotted track back to the dig, already drawn
        dotted_line_draw(d, [cam(self.yx(2013), ty), (mx, my)], 1, self.ACC, width=6, dash=14, gap=10, arrow=0)
        self.decode(img, (90, 470), "SOME SCHOLARS:", t, t0 + 0.1, self.mono[28], self.MUTED, track=5)
        u = ease_in_out(p01(t, T["argue"], 0.45))
        if u > 0:
            l, r = cam(self.yx(-650), ty)[0], cam(self.yx(-250), ty)[0]
            y = ayy - 60
            d.line([(mx - (mx - l) * u, y), (mx + (r - mx) * u, y)], fill=self.SEC, width=6)
            for x in (mx - (mx - l) * u, mx + (r - mx) * u):
                d.line([(x, y - 22), (x, y + 22)], fill=self.SEC, width=6)
        lab = "6TH CENTURY BC?" if t > T["date"] else "6TH CENTURY BC"
        self.pill(img, mx - 30, my - 80, lab, t, -9 if t < T["date"] else T["date"] - 0.4, self.INK, self.ACC, size=30, anchor="l", seed=5)
        self.pill(img, mx, ayy + 120, "DATE DEBATED", t, T["argue"] + 0.36, self.BG, self.SEC, size=30, anchor="l")

    def s_answer(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0)
        self.typed(img, 90, 600, ["The answer:"], t, t0 + 0.05, self.f(104, "Bold"), cps=30, cursor=t < T["stone5"])
        for k, (ic, a, b, ts) in enumerate([("pillar", "STONE", "PILLAR · 1896", T["stone5"]), ("strata", "SOIL", "SHRINE · 2013", T["soil"])]):
            x = 300 + k * 480
            s = ease_out_back(p01(t, ts, 0.3))
            self.pop(img, self.tile(ic, "tile", 300), x, 900, s)
            self.decode(img, (x, 1130), a, t, ts + 0.15, self.f(64, "Bold"), self.INK, track=2, anchor="m")
            self.decode(img, (x, 1190), b, t, ts + 0.3, self.mono[26], self.MUTED, track=4, anchor="m")
        u = ease_out_back(p01(t, T["soil"] - 0.1, 0.3))
        if u > 0:
            ImageDraw.Draw(img).text((540, 900), "+", font=self.f(int(110 * u) + 1, "Bold"), fill=self.ACC, anchor="mm")

    def s_nepal(self, img, t, t0):
        T = self.T
        cam = self.cam_at(t, [(t0, 2300, 83.276, 27.47), (T["nepal5"] - 0.5, 2000, 83.276, 27.47),
                              (T["nepal5"] + 0.4, 110, 84.1, 28.1), (T["place"], 116, 84.0, 28.05),
                              (T["place"] + 0.5, 175, 83.5, 27.7), (T["became"], 185, 83.45, 27.65)], oy=900)
        lit = 1.0 + 0.0 * t
        hi = lerp(self.HI, (70, 150, 118), ease(p01(t, T["nepal5"], 0.3)))
        self.map(img, cam, lit=lit, hi_col=hi)
        d = ImageDraw.Draw(img)
        lx, ly = self.at(cam, "lumbini")
        far = cam.scale < 400
        if not far:
            self.pin(img, lx, ly, t, t0, "garden", "LUMBINI", size=150, up=190, below=64, lt=t0 + 0.1)
        else:
            d.ellipse([lx - 14, ly - 14, lx + 14, ly + 14], fill=self.ACC, outline=self.INK, width=4)
            for k in range(3):
                u = p01(t, T["place"] + k * 0.3, 0.9)
                if 0 < u < 1:
                    rr = 18 + 120 * ease(u)
                    d.ellipse([lx - rr, ly - rr, lx + rr, ly + rr], outline=self.ACC, width=4)
            self.decode(img, (lx, ly + 54), "LUMBINI", t, T["nepal5"] + 0.4, self.mono[26], self.INK, track=5, anchor="m")
            x, y = self.at(cam, "nepal")
            self.pill(img, x + 60, y - 70, "NEPAL", t, T["nepal5"] + 0.3, self.BG, self.INK, size=34)
            self.map_name(img, cam, "INDIA", 81.5, 25.4, t, T["nepal5"] + 0.6, 26)
            self.pill(img, lx, ly + 130, "THE PLACE", t, T["place"] - 0.1, self.INK, self.ACC, size=34, seed=4)

    def s_stamp1997(self, img, t, t0):
        """Same map as s_nepal, camera keeps drifting in; UNESCO pills, then a 1997 stamp slams on."""
        T = self.T
        cam = self.cam_at(t, [(t0, 185, 83.45, 27.65), (T["nineteen"] + 0.4, 140, 83.7, 27.85),
                              (T["nextt"], 120, 83.9, 27.95)], oy=900)
        self.map(img, cam, lit=1.0, hi_col=(70, 150, 118))
        d = ImageDraw.Draw(img)
        lx, ly = self.at(cam, "lumbini")
        d.ellipse([lx - 14, ly - 14, lx + 14, ly + 14], fill=self.ACC, outline=self.INK, width=4)
        self.decode(img, (lx, ly + 54), "LUMBINI", t, t0 - 9, self.mono[26], self.INK, track=5, anchor="m")
        x, y = self.at(cam, "nepal")
        self.pill(img, x + 60, y - 70, "NEPAL", t, t0 - 9, self.BG, self.INK, size=34)
        self.pill(img, lx, ly + 130, "UNESCO", t, T["unesco"], self.INK, self.ACC, size=34, seed=5)
        self.pill(img, lx, ly + 200, "WORLD HERITAGE SITE", t, T["world"], size=28, seed=6)
        self.pill(img, lx, ly + 270, "BIRTHPLACE OF THE BUDDHA", t, T["nineteen"] + 1.3, self.ACC, self.INK, size=28,
                  seed=7)
        # 1997 stamp: rotated, slams in with overshoot, then a ring pulse
        u = p01(t, T["nineteen"], 0.3)
        if u > 0:
            lay = self.cache.get("stamp1997")
            if lay is None:
                f = self.f(200, "ExtraBold")
                lay = Image.new("RGBA", (640, 340), (0, 0, 0, 0))
                ld = ImageDraw.Draw(lay)
                ld.rounded_rectangle([20, 20, 620, 320], 26, outline=self.ACC, width=12)
                ld.text((320, 172), "1997", font=f, fill=self.ACC, anchor="mm")
                lay = lay.rotate(8, resample=Image.BICUBIC, expand=True)
                self.cache["stamp1997"] = lay
            s = 1.6 - 0.6 * ease_out_back(u)
            sx, sy = 560, 590
            self.pop(img, lay, sx, sy, s, a=clamp(u * 3))
            v = p01(t, T["nineteen"] + 0.3, 0.7)
            if 0 < v < 1:
                rr = 200 + 160 * ease(v)
                d.ellipse([sx - rr, sy - rr, sx + rr, sy + rr], outline=self.ACC, width=max(1, int(8 * (1 - v))))

    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2)
        d = ImageDraw.Draw(img)
        self.decode(img, (90, 560), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8)
        self.pin(img, 280, 1060, t, T["emperor"] - 0.1, "crown", "AN EMPEROR", kind="diamond", size=190, up=220, below=70)
        p = ease_in_out(p01(t, T["left"], T["pillar6"] - T["left"]))
        dotted_line_draw(d, [(330, 1060), (690, 1060)], p, self.INK, width=5, dash=12, gap=10, arrow=20)
        s = ease_out_back(p01(t, T["pillar6"], 0.35))
        if s > 0:
            lay = self.cache.get("bigpillar")
            if lay is None:
                lay = Image.new("RGBA", (260, 700), (0, 0, 0, 0))
                ld = ImageDraw.Draw(lay)
                ld.rectangle([90, 200, 170, 690], fill=self.SEC)
                ld.rectangle([70, 170, 190, 200], fill=self.SEC)
                ld.ellipse([85, 60, 175, 175], fill=self.SEC)
                self.cache["bigpillar"] = lay
            img.alpha_composite(lay.resize((260, max(1, int(700 * s)))), (720, int(1250 - 700 * s)))
        u = p01(t, T["wrote"], 0.5)
        for k in range(int(u * 8)):
            y = 820 + k * 46
            d.line([(825, y), (875, y)], fill=self.DARK, width=6)
            d.line([(835 + (k * 13) % 30, y - 14), (835 + (k * 13) % 30, y)], fill=self.DARK, width=5)
        if t > T["it6"]:
            self.pill(img, 850, 1320, "WHAT DID HE WRITE?", t, T["it6"], self.INK, self.ACC, size=26)

    def s_endcard(self, img, t, t0):
        # diagonal wipe in from the last shot (0.35 s), then the end card
        u = ease_in_out(p01(t, t0, 0.35))
        if u < 1:
            self.s_next(img, t, self.shots[-2][0])
            self.chrome(img, t)
        card = Image.new("RGBA", (W, H), self.BG + (255,))
        lt = t - t0
        F = 170
        wm, _ = wordmark(F, frac=ease(p01(lt, 0.35, 0.5)), dot=ease_out_back(p01(lt, 0.8, 0.3)))
        card.alpha_composite(wm, ((W - wm.width) // 2, 640))
        fl = self.T.get("follow")
        flip = fl is not None and sum(t >= fl + 1.4 * k for k in range(3)) % 2 == 1   # beat on "Follow", then every 1.4 s
        self.pill(card, 540, 1000, "FOLLOW FOR MORE", t, t0 + 0.6, self.ACC if flip else self.INK,
                  self.INK if flip else self.ACC, size=44, cps=60)
        self.decode(card, (540, 1090), self.handle.upper(), t, t0 + 0.8, self.mono[30], self.INK, track=4, anchor="m", cps=60)
        self.decode(card, (540, 1170), "NEXT: THE EMPEROR'S PILLAR", t, t0 + 1.0, self.mono[26], self.SEC, track=4, anchor="m", cps=40)
        src = self.s.get("source", "")
        parts = src.split(" · ")
        half = (len(parts) + 1) // 2
        for i, line in enumerate(l for l in (" · ".join(parts[:half]), " · ".join(parts[half:])) if l):
            self.decode(card, (540, 1420 + 38 * i), line, t, t0 + 1.2, self.mono[22], self.MUTED, track=1, anchor="m", cps=80)
        self.shirorekha(card, t)
        if u >= 1:
            img.alpha_composite(card)
            return
        m = Image.new("L", (W, H), 0)
        x = -500 + (W + 1000) * u
        ImageDraw.Draw(m).polygon([(x - 400, H), (x + 400, 0), (-10, 0), (-10, H)], fill=255)
        img.paste(card, (0, 0), m)
        ImageDraw.Draw(img).polygon([(x - 400, H), (x + 400, 0), (x + 470, 0), (x - 330, H)], fill=self.ACC)
