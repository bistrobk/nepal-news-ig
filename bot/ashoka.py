"""Paper-map look for ep3 (h03-ashoka), "look": "ashoka" in the script JSON.

Builds on the motion look (bot/motion.py): same chrome, captions, word lookup and helpers,
plus the v2 paper-map helpers from docs/editor-style-bible.md: paper_texture, a camera rig with
small overshoot, fill_wipe, ink_spread, frame_box, sweep_arrow, year_stamp, black_box, paint_stroke.
Shots start on spoken words (absolute times from the voice timeline).
"""
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from bot.explainer import (W, H, FPS, camera, dotted_line_draw, ease_in_out, ease_out_back,
                           typewriter_decode, wordmark)
from bot.motion import MotionExplainer, U, _chaikin, lerp, p01
from bot.reel import clamp, ease, fade
from bot.render import font

PAPER = (236, 226, 204)
SEA = (214, 200, 170)
PINK = (28, 26, 22)        # ink on paper
FADED = (110, 100, 84)     # faded ink for small map names
SHEET = (26, 292, W - 26, 1752)

PL = {  # lon, lat
    "pataliputra": (85.14, 25.61),
    "kalinga": (85.6, 20.6),
    "lumbini": (83.276, 27.469),
    "nepal": (84.1, 28.3),
}
MAURYA = [(62, 35), (69, 36.5), (74, 35.5), (78, 31), (81, 29.5), (84, 27.6), (88, 26.5), (89.5, 26), (89, 22),
          (87, 21.5), (85, 19.5), (82, 17), (80.5, 15.5), (78, 13.5), (76, 13), (74.5, 14.5), (73.5, 17),
          (72.8, 20), (70, 22), (68.5, 23.5), (67, 24.8), (66, 25.5), (62, 26), (61, 30)]
KALINGA = [(83.5, 22.5), (86.5, 22.3), (87.4, 21.5), (86.8, 20.2), (85.2, 19.3), (84.2, 18.4), (83.2, 18.6),
           (82.0, 19.2), (81.6, 20.6), (82.3, 22.0)]


def eob(p, s=1.3):
    return ease_out_back(p, s)


class AshokaExplainer(MotionExplainer):
    def __init__(self, script, scenes, caps, end, spoken=None):
        self.anton = {}
        self.serif = {}
        super().__init__(script, scenes, caps, end, spoken)
        self.maurya = np.array([U(*p) for p in _chaikin(MAURYA, 3)])
        self.kalinga = np.array([U(*p) for p in _chaikin(KALINGA, 3)])

    # ---------- fonts ----------
    def A(self, s):
        if s not in self.anton:
            self.anton[s] = font("Anton-Regular.ttf", s, None)
        return self.anton[s]

    def D(self, s):
        if s not in self.serif:
            self.serif[s] = font("DMSerifDisplay-Regular.ttf", s, None)
        return self.serif[s]

    def pl(self, cam, name):
        return cam(*U(*PL[name]))

    # ---------- paper ----------
    def paper_texture(self):
        """Cream sheet with low-frequency mottling, a few stains, fibres and a soft vignette (cached)."""
        if "paper" in self.cache:
            return self.cache["paper"]
        r = np.random.default_rng(31)
        a = np.zeros((H, W), np.float32)
        for n, amp in ((6, 7.0), (24, 4.0), (90, 2.5)):
            small = r.normal(0, 1, (n * 2, n))
            a += amp * np.asarray(Image.fromarray(small.astype(np.float32)).resize((W, H), Image.BICUBIC))
        a += r.normal(0, 2.2, (H, W))
        yy, xx = np.mgrid[0:H, 0:W]
        for _ in range(5):  # tea stains
            cx, cy, rr = r.uniform(80, W - 80), r.uniform(400, 1650), r.uniform(60, 170)
            dd = np.hypot(xx - cx, (yy - cy) * 1.2) / rr
            a -= 9 * np.exp(-((dd - 1) ** 2) * 18) + 3 * (dd < 1)
        vig = np.hypot((xx - W / 2) / (W * .62), (yy - 1020) / (H * .55))
        a -= 16 * np.clip(vig - 0.55, 0, None) ** 1.5
        base = np.array(PAPER, np.float32)[None, None, :] + a[..., None] * np.array([1, .95, .85])[None, None, :]
        light = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8))
        sea = np.array(SEA, np.float32)[None, None, :] + a[..., None] * np.array([1, .95, .85])[None, None, :]
        dark = Image.fromarray(np.clip(sea, 0, 255).astype(np.uint8))
        d = ImageDraw.Draw(dark)
        for x in range(-H, W, 16):
            d.line([(x, H), (x + H, 0)], fill=(196, 180, 148), width=2)
        # sheet mask with a slightly uneven edge, and the desk with its dot grid
        m = Image.new("L", (W, H), 0)
        x0, y0, x1, y1 = SHEET
        pts = [(x0 + r.uniform(-2, 2), y) for y in np.linspace(y0, y1, 30)] + \
              [(x, y1 + r.uniform(-2, 2)) for x in np.linspace(x0, x1, 20)] + \
              [(x1 + r.uniform(-2, 2), y) for y in np.linspace(y1, y0, 30)] + \
              [(x, y0 + r.uniform(-2, 2)) for x in np.linspace(x1, x0, 20)]
        ImageDraw.Draw(m).polygon(pts, fill=255)
        desk = Image.new("RGBA", (W, H), self.DARK + (255,))
        desk.alpha_composite(self.dots, (0, 0), (40, 40, 40 + W, 40 + H))
        sh = m.filter(ImageFilter.GaussianBlur(14))
        desk.paste((0, 0, 0, 255), (0, 0), sh.point(lambda v: int(v * .55)).transform(
            (W, H), Image.AFFINE, (1, 0, -6, 0, 1, -12)))
        self.cache["paper"] = (light, dark, m, desk.convert("RGB"))
        return self.cache["paper"]

    def sheet(self, img, layer):
        """Put a full-frame RGB layer on the desk through the sheet mask."""
        light, dark, m, desk = self.paper_texture()
        out = desk.copy()
        out.paste(layer, (0, 0), m)
        img.paste(out.convert("RGBA"), (0, 0))

    def paper_flat(self, img, t, t0, k=0):
        """Plain paper sheet (no map) that drifts a few px per shot."""
        light = self.paper_texture()[0]
        dx = int(6 * (t - t0)) * (1 if k % 2 else -1)
        lay = light.transform((W, H), Image.AFFINE, (1, 0, dx, 0, 1, 0), Image.BILINEAR) if dx else light
        self.sheet(img, lay)

    # ---------- camera rig ----------
    def rig(self, t, keys, oy=1000, drift=0.012):
        """keys: [(time, scale, lon, lat, dur)]. Each move runs dur s from its key time with an
        ease_out_back curve; zoom overshoot is capped near 3.5 %. Pan stays locked to the zoom.
        Between moves the camera keeps a slow push-in (drift per s)."""
        k0 = keys[0]
        s, c = k0[1], np.array(U(k0[2], k0[3]))
        last = k0[0]
        for a, b in zip(keys, keys[1:]):
            if t < b[0]:
                break
            dur = b[4] if len(b) > 4 else 0.8
            p = clamp((t - b[0]) / dur)
            sa, sb = s, b[1]
            ua, ub = c, np.array(U(b[2], b[3]))
            q = eob(p)
            part, over = (q, 0.0) if q <= 1 else (1.0, (q - 1) / 0.068)
            ls = np.log(sa) + (np.log(sb) - np.log(sa)) * part
            if abs(np.log(sb / sa)) > 0.05:
                ls += np.sign(np.log(sb / sa)) * np.log(1.035) * over
                wa, wb = 1 / sa, 1 / sb
                q2 = clamp((np.exp(-(np.log(sa) + (np.log(sb) - np.log(sa)) * part)) - wa) / (wb - wa))
            else:
                q2 = q
            s = float(np.exp(ls))
            c = ua + (ub - ua) * q2
            last = b[0] + dur
            if p < 1:
                return camera(s, c[0], c[1], oy=oy)
        s *= 1 + drift * max(0.0, t - last)
        return camera(s, c[0], c[1], oy=oy)

    # ---------- map ----------
    def _mask(self, cam, rings, SS=2):
        m = Image.new("L", (W * SS, H * SS), 0)
        d = ImageDraw.Draw(m)
        for r in rings:
            xs, ys = cam(r[:, 0], r[:, 1])
            if xs.max() < 0 or xs.min() > W or ys.max() < 0 or ys.min() > H:
                continue
            d.polygon(list(zip((xs * SS).tolist(), (ys * SS).tolist())), fill=255)
        return m.resize((W, H), Image.BILINEAR) if SS > 1 else m

    def paper_map(self, cam, fills=()):
        """Paper map layer (RGB, full frame): land in cream, sea hatched, ink borders.
        fills: callables f(layer, cam, land_mask) drawn between land and borders."""
        light, dark = self.paper_texture()[:2]
        names = ["China", "India", "Pakistan", "Afghanistan", "Bangladesh", "Myanmar", "Bhutan", "Sri Lanka", "Nepal"]
        land = self._mask(cam, [r for n in names for r in self.geo[n]])
        lay = Image.composite(light, dark, land)
        for f in fills:
            f(lay, cam, land)
        SS = 2
        bl = Image.new("RGBA", (W * SS, H * SS), (0, 0, 0, 0))
        d = ImageDraw.Draw(bl)
        bw = int(max(2.0, min(3.2, cam.scale / 30)) * SS)
        for n in names:
            for r in self.geo[n]:
                xs, ys = cam(r[:, 0], r[:, 1])
                if xs.max() < 0 or xs.min() > W or ys.max() < 0 or ys.min() > H:
                    continue
                pts = list(zip((xs * SS).tolist(), (ys * SS).tolist()))
                wd = bw * 2 if n == "Nepal" else bw
                d.line(pts + pts[:1], fill=PINK + (235 if n == "Nepal" else 170,), width=wd, joint="curve")
        lay = lay.convert("RGBA")
        lay.alpha_composite(bl.resize((W, H), Image.BILINEAR))
        return lay.convert("RGB")

    def tint(self, lay, mask, col, a=0.62):
        """Lay colour over the paper keeping its texture (multiply-ish), through mask."""
        colimg = ImageChops.multiply(lay, Image.new("RGB", (W, H), col))
        mix = Image.blend(lay, colimg, 1.0)
        lay.paste(Image.blend(lay, mix, a), (0, 0), mask)

    def fill_wipe(self, rings, p, col, a=0.75, edge=True):
        """Fill a shape left to right over 0..1 with an ink edge riding the wipe front."""
        def f(lay, cam, land):
            if p <= 0:
                return
            m = self._mask(cam, rings)
            xs = np.concatenate([cam(r[:, 0], r[:, 1])[0] for r in rings])
            x0, x1 = xs.min(), xs.max()
            xw = x0 + (x1 - x0) * ease_in_out(p)
            r = Image.new("L", (W, H), 0)
            ImageDraw.Draw(r).rectangle([0, 0, xw, H], fill=255)
            mm = ImageChops.multiply(m, r)
            tinted = lay.copy()
            self.tint(tinted, mm, col, a)
            lay.paste(tinted)
            if edge and p < 1:
                e = Image.new("L", (W, H), 0)
                ImageDraw.Draw(e).rectangle([xw - 6, 0, xw + 2, H], fill=255)
                lay.paste(col, (0, 0), ImageChops.multiply(m, e))
        return f

    def ink_spread(self, rings, centre, p, col, a=0.7, seed=3):
        """Ink that bleeds out from a point and fills a region: noisy edge, 1-2 s."""
        def f(lay, cam, land):
            if p <= 0:
                return
            m = self._mask(cam, rings)
            m = ImageChops.multiply(m, land)
            cx, cy = cam(*U(*centre))
            R = 30 + 1500 * ease(p) * cam.scale / 30
            r = np.random.default_rng(seed)
            ph, amp = r.uniform(0, 2 * np.pi, 7), r.uniform(0.03, 0.09, 7)
            th = np.linspace(0, 2 * np.pi, 220, endpoint=False)
            rad = R * (1 + sum(amp[k] * np.sin((k + 2) * th + ph[k] + p * 2) for k in range(7)))
            pts = list(zip((cx + rad * np.cos(th)).tolist(), (cy + rad * np.sin(th)).tolist()))
            c = Image.new("L", (W, H), 0)
            ImageDraw.Draw(c).polygon(pts, fill=255)
            c = c.filter(ImageFilter.GaussianBlur(3))
            mm = ImageChops.multiply(m, c)
            self.tint(lay, mm, col, a)
        return f

    def hatch_fill(self, rings, p, col, gap=14):
        """Diagonal hatch inside a shape, revealed over p (used for Kalinga)."""
        def f(lay, cam, land):
            if p <= 0:
                return
            m = self._mask(cam, rings)
            h = Image.new("L", (W, H), 0)
            d = ImageDraw.Draw(h)
            n = int((W + H) / gap * ease(p))
            for k in range(n):
                x = -H + k * gap * 1.0
                d.line([(x, H), (x + H, 0)], fill=255, width=5)
            lay.paste(col, (0, 0), ImageChops.multiply(ImageChops.multiply(m, land), h))
        return f

    # ---------- v2 blocks ----------
    def frame_box(self, img, rect, t, t0, prev=None, col=None, width=7, jump=0.12):
        """Accent frame that snaps on in 3 frames (1.25 -> 1, overshoot), or slides from prev rect."""
        if t < t0:
            return
        col = col or self.ACC
        x0, y0, x1, y1 = rect
        if prev is not None:
            q = eob(p01(t, t0, jump), 1.6)
            x0, y0, x1, y1 = [a + (b - a) * q for a, b in zip(prev, rect)]
            s = 1.0
        else:
            s = 1.25 - 0.25 * eob(p01(t, t0, 3 / FPS), 2.0)
        cx, cy, hw, hh = (x0 + x1) / 2, (y0 + y1) / 2, (x1 - x0) / 2 * s, (y1 - y0) / 2 * s
        d = ImageDraw.Draw(img)
        d.rectangle([cx - hw, cy - hh, cx + hw, cy + hh], outline=col, width=width)
        L = min(hw, hh) * 0.35
        for sx in (-1, 1):  # corner ticks
            for sy in (-1, 1):
                ax, ay = cx + sx * (hw + 12), cy + sy * (hh + 12)
                d.line([(ax, ay), (ax - sx * L, ay)], fill=col, width=width)
                d.line([(ax, ay), (ax, ay - sy * L)], fill=col, width=width)

    def sweep_arrow(self, img, a, b, p, col=None, bend=0.25, width=9, head=34):
        """Curved arrow a -> b drawn over p (ease in-out); head appears last (p > 0.85)."""
        if p <= 0:
            return
        col = col or self.ACC
        a, b = np.array(a, float), np.array(b, float)
        mid = (a + b) / 2
        n = np.array([-(b - a)[1], (b - a)[0]])
        ctl = mid + n * bend
        q = ease_in_out(p)
        ts = np.linspace(0, q, max(2, int(60 * q)))
        pts = [(1 - u) ** 2 * a + 2 * (1 - u) * u * ctl + u ** 2 * b for u in ts]
        d = ImageDraw.Draw(img)
        d.line([tuple(x) for x in pts], fill=col, width=width, joint="curve")
        if p > 0.85:
            hs = head * eob((p - 0.85) / 0.15, 2.0)
            tip = pts[-1]
            tan = 2 * (1 - q) * (ctl - a) + 2 * q * (b - ctl)
            tan = tan / (np.linalg.norm(tan) + 1e-9)
            nn = np.array([-tan[1], tan[0]])
            base = tip - tan * hs
            d.polygon([tuple(tip + tan * 6), tuple(base + nn * hs * .6), tuple(base - nn * hs * .6)], fill=col)

    def year_stamp(self, img, text, x, y, t, t0, prev=None, size=190, fill=PINK, roll=0.3):
        """DM Serif year in the upper third. Slams in 4 frames; with prev it rolls up from the old year."""
        if t < t0 and prev is None:
            return
        f = self.D(size)
        key = ("ys", text, size, fill)
        if key not in self.cache:
            d0 = ImageDraw.Draw(img)
            wdt = int(d0.textlength(text, font=f)) + 40
            lay = Image.new("RGBA", (wdt, int(size * 1.25)), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((wdt / 2, size * 0.95), text, font=f, fill=fill, anchor="ms")
            self.cache[key] = lay
        lay = self.cache[key]
        if prev is None:
            s = 1.3 - 0.3 * eob(p01(t, t0, 5 / FPS), 1.8)
            self.pop(img, lay, x, y, s, a=clamp((t - t0) * FPS / 2))
            return
        old = self.cache.get(("ys", prev, size, fill))
        if old is None:
            self.year_stamp(img, prev, x, -999, t, -9, size=size, fill=fill)
            old = self.cache[("ys", prev, size, fill)]
        q = eob(p01(t, t0, roll), 1.5) if t >= t0 else 0.0
        hgt = lay.height
        win = Image.new("RGBA", (max(lay.width, old.width), hgt), (0, 0, 0, 0))
        win.alpha_composite(old, ((win.width - old.width) // 2, int(-hgt * q)))
        if q > 0:
            win.alpha_composite(lay, ((win.width - lay.width) // 2, int(hgt * (1 - q))))
        img.alpha_composite(win, (int(x - win.width / 2), int(y - hgt / 2)))

    def black_box(self, img, x, y, text, t, t0, size=46, bg=None, fg=None, anchor="m", cps=30, seed=0):
        """Condensed caps on a black box: box pops in 3 frames, text decodes."""
        if t < t0:
            return
        bg, fg = bg or PINK, fg or PAPER
        f = self.A(size)
        d = ImageDraw.Draw(img)
        wdt = d.textlength(text, font=f) + 2 * 18
        hgt = size * 1.32
        x0 = x - {"l": 0, "m": wdt / 2, "r": wdt}[anchor]
        s = eob(p01(t, t0, 3 / FPS), 1.8)
        hw, hh = wdt / 2, hgt / 2 * s
        cx = x0 + wdt / 2
        d.rectangle([cx - hw, y - hh, cx + hw, y + hh], fill=bg)
        if s > 0.7:
            txt = typewriter_decode(text, t - t0 - 2 / FPS, cps, seed=seed + len(text))
            d.text((x0 + 18, y + size * 0.47), txt, font=f, fill=fg, anchor="ls")

    def paint_stroke(self, img, x0, y0, w, h, p, col=None, seed=5):
        """Rough brush band, revealed left to right over p."""
        if p <= 0:
            return
        col = col or self.ACC
        key = ("stroke", w, h, col, seed)
        if key not in self.cache:
            r = np.random.default_rng(seed)
            lay = Image.new("RGBA", (w + 40, h + 40), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            for k in range(240):
                u = k / 239
                cx = 20 + u * w
                for j in range(3):
                    cy = 20 + h / 2 + r.normal(0, h * 0.06) + (j - 1) * h * 0.22
                    rx, ry = r.uniform(10, 24), h * r.uniform(0.18, 0.3) * (0.7 + 0.3 * np.sin(u * np.pi))
                    d.ellipse([cx - rx, cy - ry, cx + rx, cy + ry], fill=col + (255,))
            for k in range(30):  # dry-brush gaps
                yy = 20 + r.uniform(0.15, 0.85) * h
                xx = 20 + r.uniform(0.3, 1.0) * w
                d.line([(xx - r.uniform(40, 160), yy), (xx, yy)], fill=(0, 0, 0, 0), width=2)
            self.cache[key] = lay
        lay = self.cache[key]
        cw = int(lay.width * ease(clamp(p)))
        if cw > 2:
            img.alpha_composite(lay.crop((0, 0, cw, lay.height)), (int(x0 - 20), int(y0 - 20)))

    def ppin(self, img, x, y, t, t0, icon, size=92, up=118, col=None):
        """Paper-map pin: ink square with a paper icon, stem, point ring."""
        if t < t0:
            return
        col = col or PINK
        key = ("ppin", icon, size, col)
        if key not in self.cache:
            S = size * 2
            lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            d.rectangle([4, 4, S - 4, S - 4], fill=col)
            self.icon(d, icon, S / 2, S / 2 + 4, S * .27, PAPER, col)
            self.cache[key] = lay.resize((size, size), Image.LANCZOS)
        d = ImageDraw.Draw(img)
        sp = ease(p01(t, t0 + 0.12, 0.12))
        if sp > 0:
            y0 = y - up + size / 2
            d.line([(x, y0), (x, y0 + (y - 9 - y0) * sp)], fill=col, width=4)
            d.ellipse([x - 9, y - 9, x + 9, y + 9], outline=col, width=4)
            d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=col)
        self.pop(img, self.cache[key], x, y - up, eob(p01(t, t0, 0.25), 1.6))

    def ring(self, img, x, y, t, t0, col=None, n=2, r0=16, r1=110, dur=0.8):
        d = ImageDraw.Draw(img)
        for k in range(n):
            u = p01(t, t0 + k * 0.25, dur)
            if 0 < u < 1:
                rr = r0 + (r1 - r0) * ease(u)
                d.ellipse([x - rr, y - rr, x + rr, y + rr], outline=col or self.ACC, width=max(1, int(7 * (1 - u))))

    def mname(self, img, cam, text, lon, lat, t, t0, size=26):
        x, y = cam(*U(lon, lat))
        self.decode(img, (x, y), text, t, t0, self.mono[size], FADED, track=8, anchor="m", seed=len(text))

    def glyphs(self, d, x0, y0, w, h, n, p, col, seed=11, lw=6):
        """Abstract carved-letter marks (no real Brahmi shaping available), inked in over p."""
        r = np.random.default_rng(seed)
        kinds = r.integers(0, 6, n)
        gw = w / n
        for k in range(int(n * clamp(p) + 0.999) if p > 0 else 0):
            cx, cy, s = x0 + (k + .5) * gw, y0 + h / 2, min(gw, h) * .36
            d.line([(cx, cy - s), (cx, cy + s)], fill=col, width=lw)
            kd = kinds[k]
            if kd == 0:
                d.line([(cx - s * .8, cy - s), (cx + s * .8, cy - s)], fill=col, width=lw)
            elif kd == 1:
                d.arc([cx - s * .8, cy - s * .2, cx + s * .8, cy + s], 180, 360, fill=col, width=lw)
            elif kd == 2:
                d.line([(cx - s * .8, cy + s), (cx + s * .8, cy + s)], fill=col, width=lw)
            elif kd == 3:
                d.ellipse([cx - s * .5, cy - s * .5, cx + s * .5, cy + s * .5], outline=col, width=lw)
            elif kd == 4:
                d.line([(cx, cy), (cx + s * .8, cy - s * .6)], fill=col, width=lw)
            else:
                d.arc([cx - s * .9, cy - s, cx + s * .1, cy + s], 270, 90, fill=col, width=lw)

    def pillar_lay(self, h=900, col=None, glyph_p=0.0):
        """Polished stone shaft, slight taper, no capital (the Lumbini pillar's top is lost)."""
        col = col or PINK
        key = ("pillar", h, col, round(glyph_p, 2))
        if key in self.cache:
            return self.cache[key]
        w0, w1 = 120, 96
        lay = Image.new("RGBA", (w0 + 40, h + 20), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        cx = (w0 + 40) / 2
        d.polygon([(cx - w1 / 2, 10), (cx + w1 / 2, 10), (cx + w0 / 2, h + 10), (cx - w0 / 2, h + 10)], fill=col)
        d.ellipse([cx - w1 / 2, 0, cx + w1 / 2, 20], fill=col)
        d.polygon([(cx + w1 / 2 - 18, 18), (cx + w1 / 2 - 6, 18), (cx + w0 / 2 - 8, h), (cx + w0 / 2 - 22, h)],
                  fill=lerp(col, PAPER, 0.18))
        if glyph_p > 0:
            for k in range(4):
                self.glyphs(d, cx - 46, h * 0.36 + k * 34, 92, 30, 5, glyph_p * 4 - k, lerp(col, PAPER, 0.55),
                            seed=40 + k, lw=3)
        self.cache[key] = lay
        return lay

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        for k, word in {"two": "two", "forty": "forty", "bc": "BC", "emperor": "emperor", "walked": "walked",
                        "garden": "garden", "nepal0": "Nepal", "left": "left", "message": "message",
                        "stone0": "stone"}.items():
            T[k] = w(0, word)
        for k, word in {"ashoka": "Ashoka", "maurya": "Maurya", "pata": "Pataliputra", "india": "India",
                        "after": "After", "bloody": "bloody", "kalinga": "Kalinga", "turned": "turned",
                        "buddha1": "Buddha"}.items():
            T[k] = w(1, word)
        for k, word in {"twenty": "Twenty", "years": "years", "he2": "he", "came": "came", "lumbini2": "Lumbini",
                        "himself": "himself"}.items():
            T[k] = w(2, word)
        for k, word in {"he3": "He", "stone3": "stone", "pillar": "pillar", "carved": "carved", "brahmi": "Brahmi",
                        "hida": "Hida", "budhe": "budhe", "jate": "jate", "sakya": "sakyamuni", "here": "Here",
                        "buddha3": "Buddha", "born": "born"}.items():
            T[k] = w(3, word)
        for k, word in {"he4": "He", "village": "village", "tax": "tax", "free": "free", "only": "only",
                        "eighth": "eighth", "share": "share"}.items():
            T[k] = w(4, word)
        for k, word in {"in5": "In", "eighteen": "eighteen", "six": "six", "khadga": "Khadga", "alois": "Alois",
                        "dug": "dug", "up": "up"}.items():
            T[k] = w(5, word)
        for k, word in {"oldest": "oldest", "written": "written", "record": "record", "bb": "Buddha's",
                        "birthplace": "birthplace", "lumbini6": "Lumbini", "nepal6": "Nepal"}.items():
            T[k] = w(6, word)
        for k, word in {"next": "Next", "kirat": "Kirat", "kings": "kings", "follow": "Follow", "more": "more"}.items():
            T[k] = w(7, word)
        T["end"] = T["follow"] - 0.05
        self.T = T
        self.ch1 = lambda img, t, t0: self.s_chapter1(img, t, t0)
        S = [
            (0.0, self.s_h_year),
            (0.25, self.s_h_pillar),
            (0.50, self.s_h_crown),
            (0.75, self.s_h_brahmi),
            (1.00, self.s_title),
            (T["two"], self.s_map0),
            (T["ashoka"], self.ch1),
            (T["maurya"], self.s_hero),
            (T["twenty"], self.s_twenty),
            (T["he2"], self.s_journey),
            (T["he3"], self.s_pillar),
            (T["hida"], self.s_inscr),
            (T["he4"], self.s_village),
            (T["only"], self.s_eighth),
            (T["in5"], self.s_found),
            (T["dug"], self.s_dig),
            (T["oldest"], self.s_oldest),
            (T["lumbini6"], self.s_nepal_end),
            (T["next"], self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.shots = S
        self.no_caps = [self.ch1, self.s_endcard]
        self.big = [T["ashoka"], T["end"]]

    def frame(self, i):
        t = i / FPS
        k = max(j for j, (a, _) in enumerate(self.shots) if a <= t)
        t0, fn = self.shots[k]
        img = Image.new("RGBA", (W, H), self.BG + (255,))
        self._k = k
        fn(img, t, t0)
        if fn != self.s_endcard:
            self.chrome(img, t)
        if all(fn != x for x in self.no_caps):
            self.caption_pill(img, t)
        out = img.convert("RGB")
        return Image.blend(out, self.grain[i % 4], 0.03)

    # ================= hook (no voice yet) =================
    def ep_strip(self, img, t, fg, sub):
        self.decode(img, (90, 1380), "EP 3 · HISTORY OF NEPAL", t, 0.05, self.mono[44], fg, track=6, cps=40)
        self.decode(img, (90, 1440), "249 BC · LUMBINI", t, 0.3, self.mono[30], sub, track=6, cps=40)

    def s_h_year(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        self.year_stamp(img, "249 BC", 540, 820, t, t0, size=300, fill=self.DARK)
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_pillar(self, img, t, t0):
        self.paper_flat(img, t, t0)
        lay = self.pillar_lay(860)
        q = eob(p01(t, t0, 0.22), 1.6)
        img.alpha_composite(lay.crop((0, 0, lay.width, int(lay.height * clamp(q)) + 1)) if q < 1 else lay,
                            (540 - lay.width // 2, int(1330 - lay.height * min(q, 1.04))))
        ImageDraw.Draw(img).rectangle([SHEET[0], 1330, SHEET[2], 1352], fill=PINK)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_crown(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        s = 1.25 - 0.25 * eob(p01(t, t0, 0.2), 1.8)
        lay = self.tile("crown", "diamond", 420)
        lay = lay.rotate(-12 * (1 - ease(p01(t, t0, 0.2))), resample=Image.BICUBIC)
        self.pop(img, lay, 540, 820, s)
        self.ep_strip(img, t, self.INK, self.ACC)

    def s_h_brahmi(self, img, t, t0):
        self.bg(img, t, t0, col=self.HI)
        d = ImageDraw.Draw(img)
        self.glyphs(d, 110, 700, 860, 220, 6, p01(t, t0, 0.18), self.DARK, seed=11, lw=16)
        self.ep_strip(img, t, self.DARK, self.INK)

    def s_title(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 1.1))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 760), "THE EMPEROR'S", t, t0, self.A(130), self.INK, track=4, cps=40, anchor="m")
        self.decode(lay, (540, 900), "MESSAGE IN", t, t0 + 0.12, self.A(130), self.INK, track=4, cps=40, anchor="m")
        self.paint_stroke(lay, 170, 960, 740, 220, p01(t, t0 + 0.28, 0.4))
        if t > t0 + 0.4:
            q = 1.2 - 0.2 * eob(p01(t, t0 + 0.4, 4 / FPS), 1.8)
            st = Image.new("RGBA", (800, 300), (0, 0, 0, 0))
            ImageDraw.Draw(st).text((400, 250), "STONE", font=self.A(250), fill=self.DARK, anchor="ms")
            self.pop(lay, st, 540, 1062, q)
        if abs(z - 1) > 0.002:
            lay = lay.resize((int(W * z), int(H * z)), Image.BILINEAR).crop(
                (int((W * z - W) / 2), int((H * z - H) * 0.47), int((W * z - W) / 2) + W, int((H * z - H) * 0.47) + H))
        img.alpha_composite(lay)

    # ================= scene 0: wide map =================
    def s_map0(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 24, 80, 24.5), (t0, 31, 80.5, 24.0, 0.7),
                           (T["walked"], 128, 83.7, 27.0, 0.9),
                           (T["stone0"], 185, 83.4, 27.4, 0.7)])
        fills = [self.fill_wipe(self.geo["Nepal"], p01(t, T["nepal0"], 0.5), self.ACC, a=0.55)]
        self.sheet(img, self.paper_map(cam, fills))
        if cam.scale < 60:
            self.mname(img, cam, "INDIA", 79, 22, t, t0 + 0.2, 30)
            self.mname(img, cam, "TIBET", 86, 32.5, t, t0 + 0.3, 26)
        px, py = self.pl(cam, "pataliputra")
        lx, ly = self.pl(cam, "lumbini")
        d = ImageDraw.Draw(img)
        dp = ease_in_out(p01(t, T["walked"] + 0.1, 0.85))
        dotted_line_draw(d, [(px, py), (lx, ly)], dp, PINK, width=5, dash=12, gap=10, arrow=20)
        self.ppin(img, px, py, t, T["emperor"], "crown")
        self.black_box(img, px, py + 50, "AN EMPEROR", t, T["emperor"] + 0.1, size=38)
        self.ppin(img, lx, ly, t, T["garden"], "garden")
        nx, ny = self.pl(cam, "nepal")
        self.black_box(img, nx + 120, ny - 90, "NEPAL", t, T["nepal0"], size=56, bg=self.ACC, fg=PINK)
        self.frame_box(img, (lx - 70, ly - 190, lx + 70, ly + 22), t, T["left"])
        if t >= T["stone0"]:
            s = eob(p01(t, T["stone0"], 0.3), 1.6)
            self.pop(img, self.pillar_lay(300).resize((54, 170)), lx + 120, ly - 70, s)
            self.black_box(img, lx + 120, ly + 40, "STONE", t, T["stone0"] + 0.12, size=38)
        self.year_stamp(img, "249 BC", 540, 470, t, T["forty"])

    # ================= chapter =================
    def s_chapter1(self, img, t, t0):
        self.paper_flat(img, t, t0, 1)
        d = ImageDraw.Draw(img)
        d.text((110, 780), "/", font=self.f(80, "Bold"), fill=self.ACC, anchor="ls")
        if t >= t0 + 0.05:
            self.text(d, (165, 780), typewriter_decode("01", t - t0 - 0.05, 12, seed=2, glyphs="0123456789"),
                      self.mono[48], PINK, 4)
        s = 1.15 - 0.15 * eob(p01(t, t0 + 0.06, 4 / FPS), 1.8)
        key = "ch1word"
        if key not in self.cache:
            lay = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((110, 230), "Ashoka", font=self.D(240), fill=PINK, anchor="ls")
            self.cache[key] = lay
        if t >= t0 + 0.06:
            self.pop(img, self.cache[key], 540, 900, s)
        self.decode(img, (114, 1110), "THE MAURYA EMPEROR", t, t0 + 0.2, self.mono[30], FADED, track=6, cps=50)

    # ================= scene 1: hero map =================
    def s_hero(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 29, 79, 23.5),
                           (T["pata"], 92, 85.0, 25.4, 0.8),
                           (T["india"], 27, 78.5, 23.0, 0.8),
                           (T["after"], 62, 85.0, 23.2, 0.75),
                           (T["kalinga"], 104, 85.3, 21.4, 0.6),
                           (T["turned"], 31, 80.5, 24.0, 0.9)], drift=0.02)
        cool = ease_in_out(p01(t, T["turned"] + 0.1, 0.7))
        ink = lerp(self.ACC, self.HI, cool)
        fills = [self.ink_spread([self.maurya], PL["pataliputra"], p01(t, t0, 1.7), ink, a=0.6),
                 self.hatch_fill([self.kalinga], p01(t, T["kalinga"], 0.45), lerp(PINK, self.HI, cool))]
        self.sheet(img, self.paper_map(cam, fills))
        px, py = self.pl(cam, "pataliputra")
        kx, ky = self.pl(cam, "kalinga")
        self.ppin(img, px, py, t, T["pata"], "crown", size=84, up=110)
        self.black_box(img, px, py + 50, "PATALIPUTRA", t, T["pata"] + 0.08, size=44)
        if t < T["pata"]:
            self.black_box(img, 540, 1240, "MAURYA EMPIRE", t, t0 + 0.05, size=60)
        if T["india"] <= t < T["after"]:
            xs, ys = cam(self.maurya[:, 0], self.maurya[:, 1])
            self.frame_box(img, (xs.min() - 10, ys.min() - 10, xs.max() + 10, ys.max() + 10), t, T["india"] + 0.25)
            self.black_box(img, 540, 1240, "MOST OF INDIA", t, T["india"] + 0.25, size=56)
        self.sweep_arrow(img, (px - 10, py + 30), (kx, ky - 20), p01(t, T["bloody"], 0.6), bend=-0.35)
        if T["kalinga"] <= t < T["turned"] + 0.1:
            self.frame_box(img, (kx - 150, ky - 120, kx + 150, ky + 120), t, T["kalinga"] + 0.1)
            self.black_box(img, kx, ky + 170, "KALINGA WAR", t, T["kalinga"] + 0.05, size=52, bg=self.ACC, fg=PINK)
            self.ring(img, kx, ky, t, T["kalinga"] + 0.1, r1=160)
        if t >= T["buddha1"]:  # last beat: the turn points north to Lumbini (marching dots + garden pin)
            lx, ly = self.pl(cam, "lumbini")
            dotted_line_draw(ImageDraw.Draw(img), [(px, py - 20), (lx, ly + 10)], p01(t, T["buddha1"], 0.5),
                             self.HI, width=6, dash=14, gap=10, arrow=22, offset=(t - T["buddha1"]) * 40)
            self.ring(img, lx, ly, t, T["buddha1"] + 0.45, r1=120)
            self.ppin(img, lx, ly, t, T["buddha1"] + 0.45, "garden", size=80, up=104, col=self.HI)
            self.black_box(img, lx, ly - 150, "LUMBINI", t, T["buddha1"] + 0.6, size=40, bg=self.HI, fg=PAPER)
        if t >= T["turned"]:
            self.black_box(img, 540, 1240, "HE TURNS TO THE BUDDHA", t, T["turned"] + 0.15, size=56, bg=self.HI, fg=PAPER)
        if cam.scale < 45:
            self.mname(img, cam, "INDIA", 77.5, 21.5, t, t0 + 0.6, 28)
        self.year_stamp(img, "c. 260s BC" if False else "MAURYA", 540, 450, t, t0 + 0.15, size=130) if False else None

    # ================= scene 2 =================
    def s_twenty(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        n = int(1 + 19 * ease(p01(t, t0, 0.4)))
        lay = self.cache.get(("n20", n))
        if lay is None:
            lay = Image.new("RGBA", (700, 520), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((350, 460), str(n), font=self.D(480), fill=self.ACC, anchor="ms")
            self.cache[("n20", n)] = lay
        self.pop(img, lay, 540, 760, 1.12 - 0.12 * eob(p01(t, t0, 5 / FPS), 1.8))
        d = ImageDraw.Draw(img)
        for k in range(20):  # 20 tally ticks fill with the count
            x = 160 + k * 39
            on = k < n
            d.rectangle([x, 1110, x + 24, 1170], fill=self.ACC if on else (30, 60, 48))
        self.decode(img, (540, 1290), "YEARS INTO HIS REIGN", t, T["years"], self.mono[44], self.INK, track=6,
                    anchor="m", cps=40)

    def s_journey(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 58, 84.2, 26.3), (T["lumbini2"], 240, 83.3, 27.45, 0.8)], drift=0.03)
        fills = [self.fill_wipe(self.geo["Nepal"], 1.0, self.ACC, a=0.35, edge=False)]
        self.sheet(img, self.paper_map(cam, fills))
        px, py = self.pl(cam, "pataliputra")
        lx, ly = self.pl(cam, "lumbini")
        self.sweep_arrow(img, (px, py), (lx, ly + 12), p01(t, t0, 0.7), col=PINK, bend=0.3, width=8)
        self.ppin(img, px, py, t, t0 - 9, "crown", size=80, up=104)
        self.ring(img, lx, ly, t, T["lumbini2"], r1=140)
        self.ppin(img, lx, ly, t, T["lumbini2"] + 0.05, "garden", size=110, up=140)
        self.black_box(img, lx, ly + 60, "LUMBINI", t, T["lumbini2"] + 0.12, size=46)
        self.black_box(img, 540, 1240, "HE CAME HIMSELF", t, T["himself"], size=60, bg=self.ACC, fg=PINK)
        self.year_stamp(img, "249 BC", 540, 470, t, T["came"])

    # ================= scene 3 =================
    def s_pillar(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 0)
        z = 1 + 0.55 * ease_in_out(p01(t, T["carved"], 0.8))
        cam = camera(z, 540, 1000, 540, 1000)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        gy = cam(0, 1330)[1]
        d.rectangle([0, gy, W, gy + 22 * z], fill=PINK)
        for k in range(9):  # ground hatch
            x = 60 + k * 120
            a, b = cam(x, 1352), cam(x - 50, 1420)
            d.line([a, b], fill=FADED, width=4)
        rise = eob(p01(t, T["stone3"], 0.45), 1.5)
        gp = p01(t, T["carved"] + 0.3, 0.9)
        ph = 900
        if rise <= 0:
            x0, x1 = cam(480, 0)[0], cam(600, 0)[0]
            top = cam(0, 1330 - ph)[1]
            dotted_line_draw(d, [(x0, gy), (x0, top), (x1, top), (x1, gy)], p01(t, t0, 0.4), FADED, width=4,
                             dash=12, gap=10, arrow=0)
        else:
            pl = self.pillar_lay(ph, glyph_p=gp)
            hh = int(pl.height * min(rise, 1.0))
            sub = pl.crop((0, 0, pl.width, max(1, hh)))
            sub = sub.resize((max(1, int(sub.width * z)), max(1, int(sub.height * z))), Image.BILINEAR)
            bottom = gy - (ph * z) * max(0, rise - 1)
            lay.alpha_composite(sub, (int(540 - sub.width / 2), int(bottom - sub.height)))
        m = self.paper_texture()[2]
        lay.putalpha(ImageChops.multiply(lay.getchannel("A"), m))
        img.alpha_composite(lay)
        if t < T["carved"] + 0.2:
            self.black_box(img, 760, 700, "STONE PILLAR", t, T["pillar"], size=50, anchor="l")
        self.black_box(img, 665, 560, "CARVED IN BRAHMI", t, T["brahmi"], size=44, bg=self.ACC, fg=PINK, anchor="l")

    def snaps(self, img, t, steps, cx, cy, dur=0.35):
        """Stepped camera push on the finished shot: steps = [(time, zoom)], each step eases in over dur."""
        z, prev = 1.0, 1.0
        for ts, zs in steps:
            z += (zs - prev) * ease_in_out(p01(t, ts, dur)); prev = zs
        if z <= 1.001:
            return
        cw, ch = W / z, H / z
        x0 = min(max(cx - cw / 2, 0), W - cw)
        y0 = min(max(cy - ch / 2, 0), H - ch)
        img.paste(img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.BILINEAR), (0, 0))

    def s_inscr(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        z = 1 + 0.035 * ease_in_out(p01(t, t0, 4.5))
        light = self.paper_texture()[0]
        slab = light.crop((100, 500, 980, 1250)).convert("RGBA")
        slab = ImageChops.multiply(slab.convert("RGB"), Image.new("RGB", slab.size, (205, 200, 190))).convert("RGBA")
        if abs(z - 1) > 0.001:
            slab = slab.resize((int(slab.width * z), int(slab.height * z)), Image.BILINEAR)
        sx, sy = int(540 - slab.width / 2), int(470 - (z - 1) * 200)
        img.alpha_composite(slab, (sx, sy))
        words = [("HIDA", "hida", 0), ("BUDHE", "budhe", 1), ("JATE", "jate", 2), ("SAKYAMUNI", "sakya", 3)]
        d = ImageDraw.Draw(img)
        rects = []
        for k, (txt, key, sd) in enumerate(words):
            y = sy + int((120 + k * 170) * z)
            self.glyphs(d, 540 - 230 * z, y - 70 * z, 460 * z, 50 * z, len(txt) // 2 + 1, p01(t, T[key], 0.25),
                        (80, 72, 60), seed=60 + sd, lw=5)
            self.decode(img, (540, y + int(60 * z)), txt, t, T[key], self.A(int(96 * z)), PINK, track=6, anchor="m",
                        cps=28, seed=sd)
            tw = self.tw(d, txt, self.A(int(96 * z)), 6)
            rects.append((540 - tw / 2 - 26, y - 90 * z, 540 + tw / 2 + 26, y + 80 * z))
        cur = max([k for k, (_, key, _) in enumerate(words) if t >= T[key]], default=-1)
        if cur >= 0 and t < T["here"]:
            self.frame_box(img, rects[cur], t, T[words[cur][1]], prev=rects[cur - 1] if cur else None)
        self.typed(img, 540, 1330, ["Here the Buddha", "was born."], t, T["here"], self.f(64, "Bold"), cps=36, lh=78,
                   hi=("Buddha",), anchor="m", cursor=False)
        if t >= T["here"]:
            self.decode(img, (540, sy - 40), "TRANSLATION", t, T["here"], self.mono[28], self.MUTED, track=8,
                        anchor="m")
        u = p01(t, T["born"] + 0.1, 0.4)
        if u > 0:
            ImageDraw.Draw(img).line([(370, 1418), (370 + 340 * ease(u), 1418)], fill=self.ACC, width=6)
        self.snaps(img, t, [(T["born"] + 0.5, 1.07), (T["born"] + 1.6, 1.14)], 540, 0)

    # ================= scene 4 =================
    def _village(self):
        if "village" not in self.cache:
            r = np.random.default_rng(9)
            pts = []
            while len(pts) < 11:
                x, y = r.uniform(-330, 330), r.uniform(-260, 260)
                if np.hypot(x, y) > 120 and all(np.hypot(x - a, y - b) > 120 for a, b in pts):
                    pts.append((x, y))
            self.cache["village"] = sorted(pts, key=lambda q: np.hypot(*q))
        return self.cache["village"]

    def s_village(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 1700, 83.276, 27.48), (t0, 2300, 83.276, 27.47, 0.7)], drift=0.015)
        self.sheet(img, self.paper_map(cam))
        lx, ly = self.pl(cam, "lumbini")
        d = ImageDraw.Draw(img)
        for k, (x, y) in enumerate(self._village()):
            s = eob(p01(t, T["village"] + k * 0.04, 0.25), 1.6)
            if s > 0.02:
                self.icon(d, "house", lx + x * cam.scale / 2300, ly + y * cam.scale / 2300, 30 * s, PINK, PAPER)
        self.ppin(img, lx, ly, t, t0 + 0.05, "garden", size=110, up=140)
        self.black_box(img, lx, ly + 60, "LUMBINI VILLAGE", t, T["village"], size=44)
        u = p01(t, T["tax"], 0.3)
        if u > 0:
            lay = self.cache.get("taxfree")
            if lay is None:
                lay = Image.new("RGBA", (700, 300), (0, 0, 0, 0))
                ld = ImageDraw.Draw(lay)
                ld.rectangle([16, 16, 684, 284], outline=self.ACC, width=14)
                ld.text((350, 215), "TAX FREE", font=self.A(170), fill=self.ACC, anchor="ms")
                lay = lay.rotate(-9, resample=Image.BICUBIC, expand=True)
                self.cache["taxfree"] = lay
            self.pop(img, lay, 560, 560, 1.6 - 0.6 * eob(u, 1.6), a=clamp(u * 3))
            self.ring(img, 560, 560, t, T["tax"] + 0.25, r0=260, r1=420, n=1, dur=0.6)

    def s_eighth(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, col=self.ACC)
        d = ImageDraw.Draw(img)
        cx, cy, R = 330, 820, 220
        p = ease_in_out(p01(t, t0, 0.35))
        d.arc([cx - R, cy - R, cx + R, cy + R], -90, -90 + 360 * p, fill=self.DARK, width=12)
        for k in range(8):
            if p >= 1:
                a = np.radians(-90 + 45 * k)
                u = ease(p01(t, t0 + 0.3 + k * 0.02, 0.15))
                d.line([(cx, cy), (cx + np.cos(a) * R * u, cy + np.sin(a) * R * u)], fill=self.DARK, width=6)
        q = eob(p01(t, T["eighth"], 0.45), 1.4)
        if q > 0:
            d.pieslice([cx - R + 8, cy - R + 8, cx + R - 8, cy + R - 8], -90, -90 + 45 * min(q, 1.05), fill=self.DARK)
        if t >= T["eighth"]:
            lay = self.cache.get("18")
            if lay is None:
                lay = Image.new("RGBA", (460, 360), (0, 0, 0, 0))
                ImageDraw.Draw(lay).text((230, 300), "1/8", font=self.D(300), fill=self.DARK, anchor="ms")
                self.cache["18"] = lay
            self.pop(img, lay, 790, 800, 1.2 - 0.2 * eob(p01(t, T["eighth"], 5 / FPS), 1.8))
        self.decode(img, (540, 1180), "PAID ONLY AN EIGHTH SHARE", t, T["only"] + 0.05, self.mono[44], self.DARK,
                    track=4, anchor="m", cps=40)
        self.decode(img, (540, 1250), "OF ITS HARVEST TAX", t, T["share"], self.mono[30], PAPER, track=6,
                    anchor="m", cps=40) if False else None

    # ================= scene 5 =================
    def _forest(self):
        if "forest" not in self.cache:
            r = np.random.default_rng(17)
            pts = []
            while len(pts) < 55:
                x, y = r.uniform(-520, 520), r.uniform(-560, 560)
                if np.hypot(x, y) > 130 and all(np.hypot(x - a, y - b) > 80 for a, b in pts):
                    pts.append((x, y))
            self.cache["forest"] = sorted(pts, key=lambda q: np.hypot(*q))
        return self.cache["forest"]

    def s_found(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 900, 83.276, 27.48), (t0, 1100, 83.276, 27.47, 0.7),
                           (T["alois"], 1350, 83.276, 27.46, 0.7)], drift=0.015)
        self.sheet(img, self.paper_map(cam))
        lx, ly = self.pl(cam, "lumbini")
        d = ImageDraw.Draw(img)
        for k, (x, y) in enumerate(self._forest()):
            s = eob(p01(t, t0 + k * 0.012, 0.25), 1.5)
            if s <= 0.02:
                continue
            fx, fy = lx + x * cam.scale / 1100, ly + y * cam.scale / 1100
            r = 26 * s
            d.line([(fx, fy), (fx, fy + r * 1.3)], fill=FADED, width=3)
            d.ellipse([fx - r, fy - r * 1.4, fx + r, fy + r * 0.3], outline=FADED, width=3)
            d.line([(fx - r * .6, fy - r * .9), (fx + r * .6, fy - r * .1)], fill=FADED, width=2)
        self.ppin(img, lx, ly, t, t0 + 0.1, "pillar", size=100, up=130)
        self.decode(img, (lx, ly + 60), "LUMBINI · UNDER THE FOREST", t, t0 + 0.2, self.mono[26], PINK, track=4,
                    anchor="m", cps=50)
        self.year_stamp(img, "1896", 540, 470, t, T["eighteen"], prev="249 BC", roll=0.35)
        self.black_box(img, 90, 1150, "KHADGA SHUMSHER RANA", t, T["khadga"], size=50, anchor="l")
        self.black_box(img, 90, 1240, "ALOIS FÜHRER", t, T["alois"], size=50, anchor="l", bg=self.ACC, fg=PINK)

    def s_dig(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 1)
        d = ImageDraw.Draw(img)
        gy = 1000
        light = self.paper_texture()[0]
        soil = ImageChops.multiply(light.crop((0, gy, W, 1752)), Image.new("RGB", (W, 1752 - gy), (196, 172, 132)))
        img.paste(soil.convert("RGBA"), (0, gy), self.paper_texture()[2].crop((0, gy, W, 1752)))
        for k, y in enumerate(range(gy + 90, 1700, 110)):
            dotted_line_draw(d, [(SHEET[0], y), (SHEET[2], y)], 1, FADED, width=3, dash=14, gap=12, arrow=0, offset=k * 9)
        rise = eob(p01(t, t0, 0.55), 1.3)
        pl = self.pillar_lay(620)
        top = 1060 - 520 * rise
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        lay.alpha_composite(pl, (540 - pl.width // 2, int(top)))
        img.alpha_composite(lay)
        u = p01(t, t0, 0.7)
        if 0 < u < 1:
            for k in range(16):
                a = np.pi * (0.08 + 0.84 * k / 15)
                dist = 260 * ease(u)
                x = 540 - np.cos(a) * dist
                y = gy - np.sin(a) * dist * 1.1 + 340 * u * u
                d.ellipse([x - 8, y - 8, x + 8, y + 8], fill=(150, 124, 86))
        d.line([(SHEET[0], gy), (SHEET[2], gy)], fill=PINK, width=5)
        self.black_box(img, 700, 640, "DUG UP", t, T["up"], size=56, anchor="l", bg=self.ACC, fg=PINK)
        self.decode(img, (700, 720), "LUMBINI · 1896", t, T["up"] + 0.15, self.mono[30], PINK, track=6)
        self.snaps(img, t, [(T["up"] + 1.1, 1.1), (T["up"] + 2.3, 1.2), (T["up"] + 3.5, 1.28)], 700, 820)

    # ================= scene 6 =================
    def s_oldest(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.DARK)
        self.decode(img, (540, 640), "THE", t, t0, self.A(90), self.INK, track=6, anchor="m", cps=30)
        self.paint_stroke(img, 160, 690, 760, 210, p01(t, t0 + 0.08, 0.45), seed=9)
        if t >= t0 + 0.15:
            st = self.cache.get("oldest")
            if st is None:
                st = Image.new("RGBA", (900, 260), (0, 0, 0, 0))
                ImageDraw.Draw(st).text((450, 220), "OLDEST", font=self.A(220), fill=self.DARK, anchor="ms")
                self.cache["oldest"] = st
            self.pop(img, st, 540, 790, 1.2 - 0.2 * eob(p01(t, t0 + 0.15, 4 / FPS), 1.8))
        self.decode(img, (540, 1040), "WRITTEN RECORD", t, T["written"], self.A(110), self.INK, track=6, anchor="m",
                    cps=30)
        self.typed(img, 540, 1190, ["of the Buddha's birthplace"], t, T["bb"] - 0.05, self.f(54, "Bold"), cps=40,
                   hi=("Buddha's",), anchor="m", cursor=False)
        self.snaps(img, t, [(T["record"] + 0.45, 1.1), (T["birthplace"] + 0.6, 1.2)], 540, 950)

    def s_nepal_end(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 1300, 83.276, 27.47), (T["nepal6"], 60, 84.1, 28.15, 0.9)], drift=0.02)
        fills = [self.fill_wipe(self.geo["Nepal"], p01(t, T["nepal6"] + 0.25, 0.6), self.ACC, a=0.55)]
        self.sheet(img, self.paper_map(cam, fills))
        lx, ly = self.pl(cam, "lumbini")
        d = ImageDraw.Draw(img)
        if cam.scale > 300:
            self.ppin(img, lx, ly, t, t0, "pillar", size=110, up=140)
            self.black_box(img, lx, ly + 60, "LUMBINI", t, t0 + 0.08, size=48)
        else:
            d.ellipse([lx - 13, ly - 13, lx + 13, ly + 13], fill=self.ACC, outline=PINK, width=4)
            self.black_box(img, lx, ly + 52, "LUMBINI", t, T["nepal6"] + 0.3, size=38)
            self.ring(img, lx, ly, t, T["nepal6"] + 0.6, r1=130, n=3)
            nx, ny = self.pl(cam, "nepal")
            self.black_box(img, nx + 60, ny - 120, "NEPAL", t, T["nepal6"] + 0.35, size=72, bg=self.ACC, fg=PINK)
            self.mname(img, cam, "INDIA", 81.5, 25.3, t, T["nepal6"] + 0.6, 28)
            self.mname(img, cam, "TIBET", 85.5, 30.6, t, T["nepal6"] + 0.7, 26)
        self.frame_box(img, (lx - 80, ly - 210, lx + 80, ly + 24), t, T["birthplace"] + 9) if False else None

    # ================= outro =================
    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 560), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8, anchor="m")
        self.typed(img, 540, 760, ["THE KIRAT", "KINGS"], t, T["kirat"] - 0.05, self.A(150), fill=self.INK, cps=22,
                   lh=170, anchor="m", cursor=False)
        for k, x in enumerate((300, 540, 780)):
            self.pin(img, x, 1270, t, T["kings"] + 0.12 * k, "crown", kind="diamond" if k == 1 else "tile",
                     size=140, up=170)

    def s_endcard(self, img, t, t0):
        u = ease_in_out(p01(t, t0, 0.35))
        if u < 1:
            self.s_next(img, t, self.shots[-2][0])
            self.chrome(img, t)
        card = Image.new("RGBA", (W, H), self.BG + (255,))
        lt = t - t0
        wm, _ = wordmark(170, frac=ease(p01(lt, 0.35, 0.5)), dot=ease_out_back(p01(lt, 0.8, 0.3)))
        card.alpha_composite(wm, ((W - wm.width) // 2, 640))
        self.pill(card, 540, 1000, "FOLLOW FOR MORE", t, t0 + 0.4, self.INK, self.ACC, size=44, cps=60)
        self.decode(card, (540, 1090), self.handle.upper(), t, t0 + 0.7, self.mono[30], self.INK, track=4, anchor="m",
                    cps=60)
        self.decode(card, (540, 1170), "NEXT: THE KIRAT KINGS", t, t0 + 0.9, self.mono[26], self.SEC, track=4,
                    anchor="m", cps=40)
        src = self.s.get("source", "")
        lines = [x.strip() for x in src.replace(" · ", "|").replace(", Inscriptions", "|Inscriptions").split("|")]
        for i, line in enumerate(x for x in lines if x):
            self.decode(card, (540, 1400 + 36 * i), line, t, t0 + 1.1, self.mono[22], self.MUTED, track=1, anchor="m",
                        cps=80)
        self.shirorekha(card, t)
        cd = ImageDraw.Draw(card)
        for k in range(6):  # follow cue: accent chevrons pulse under the pill, keeps the card alive
            ph = (lt - 1.2 - k * 0.12) % 0.9
            if lt > 1.2 + k * 0.12 and ph < 0.45:
                a = 1 - ph / 0.45
                x = 540 + (k - 2.5) * 70
                col = lerp(self.BG, self.ACC, a)
                cd.line([(x - 24, 1240), (x, 1268), (x + 24, 1240)], fill=col, width=10)
        z = 1 + 0.035 * ease_in_out(p01(lt, 0.9, 2.6))  # slow push-in so the end hold never freezes
        if z > 1.0005:
            cw, ch = int(W * z), int(H * z)
            card = card.resize((cw, ch), Image.BICUBIC).crop(((cw - W) // 2, (ch - H) // 2, (cw - W) // 2 + W,
                                                              (ch - H) // 2 + H))
        if u >= 1:
            img.alpha_composite(card)
            return
        m = Image.new("L", (W, H), 0)
        x = -500 + (W + 1000) * u
        ImageDraw.Draw(m).polygon([(x - 400, H), (x + 400, 0), (-10, 0), (-10, H)], fill=255)
        img.paste(card, (0, 0), m)
        ImageDraw.Draw(img).polygon([(x - 400, H), (x + 400, 0), (x + 470, 0), (x - 330, H)], fill=self.ACC)
