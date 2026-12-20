"""Paper-map look for ep9 (h09-shamsuddin), "look": "shamsuddin" in the script JSON.

Reuses the ep8 kit (bot/araniko.py -> bot/bhrikuti.py -> bot/manadeva.py -> bot/kirat.py -> bot/ashoka.py). New in ep9:
- drawn flames (flicker, pop with overshoot) for the burning valley; ACC = the raid, HI = the repairs;
- a close valley map (scale 2600-5600) with the sacked sites: Pashupatinath, Swayambhu, Patan, Changu Narayan;
  terrain marks are size-capped so they stay small at this zoom;
- Bengal -> Tirhut -> Terai -> valley route with marching dots, a 20,000 counter;
- a repair timeline 1349 -> 1360 -> 1372 with a rolling year stamp.
Facts: Jayarajadeva article (cites Petech, Medieval History of Nepal 1984; Shaha 1990): invasion around November
1349, about 20,000 men, Pashupati image destroyed, a stupa at Swayambhu destroyed, Patan raided; Pashupati image
reinstalled 1360; Swayambhu shrine repaired 1372; Jayarajadeva a powerless king (1348-1361). Shamsuddin Ilyas Shah
article: sultan of Bengal, through Tirhut and the Terai into the valley, looted, went home with spoils; Changu Narayan
never found. Malla dynasty article: date also given as 1345-46 (flagged on screen); no building in the valley is older
than the raid (flagged as "some historians say").
"""
import numpy as np
from PIL import Image, ImageChops, ImageDraw

from bot.araniko import AranikoExplainer
from bot.ashoka import PAPER, PINK, FADED, eob
from bot.explainer import W, H, FPS, camera, dotted_line_draw, ease_in_out
from bot.kirat import KTM, blob
from bot.manadeva import CHANGU
from bot.motion import U, lerp, p01
from bot.reel import clamp, ease

PANDUA = (88.15, 25.13)
TIRHUT = (85.21, 25.69)       # Hajipur, Tirhut
TERAI = (85.05, 26.95)
PASHU = (85.348, 27.711)
SWAY = (85.290, 27.715)
PATAN = (85.325, 27.673)
BHAKT = (85.428, 27.672)
DURBAR = (85.307, 27.704)
JUMLA = (82.18, 29.27)
ROUTE = [PANDUA, (86.9, 25.45), TIRHUT, TERAI, KTM]


class ShamsuddinExplainer(AranikoExplainer):
    EP = "EP 9 · HISTORY OF NEPAL"
    EP_SUB = "EARLY MALLA ERA · 1349"
    NEXT_LINE = "NEXT: THE KHAS EMPIRE OF JUMLA"

    def __init__(self, script, scenes, caps, end, spoken=None):
        self.bengal = blob(88.7, 24.4, 1.7, 1.5, seed=7)
        super().__init__(script, scenes, caps, end, spoken)

    # ---------- helpers ----------
    def terrain(self, img, cam):
        """Valley rim hachures + Bagmati, size-capped for the close valley zooms."""
        if cam.scale < 380:
            return
        if "hills9" not in self.cache:
            r = np.random.default_rng(31)
            pts = []
            while len(pts) < 220:
                th, k = r.uniform(0, 2 * np.pi), r.uniform(1.15, 3.2)
                lon, lat = KTM[0] + 0.17 * k * np.cos(th), KTM[1] + 0.12 * k * np.sin(th)
                if abs(lon - 85.36) < 0.03 and lat < KTM[1] - 0.1:
                    continue
                pts.append((lon, lat, r.uniform(0.7, 1.3)))
            self.cache["hills9"] = pts
        d = ImageDraw.Draw(img)
        sc = min(cam.scale / 1000, 1.8)
        a = clamp((cam.scale - 380) / 150)
        col = lerp(PAPER, FADED, 0.75 * a)
        for lon, lat, k in self.cache["hills9"]:
            x, y = self.at(cam, lon, lat)
            if -40 < x < W + 40 and 250 < y < H - 120:
                h = 16 * sc * k
                d.line([(x - h * 1.3, y + h * 0.5), (x, y - h * 0.6), (x + h * 1.3, y + h * 0.5)], fill=col,
                       width=max(2, int(3 * sc)))
        riv = [(85.43, 27.82), (85.40, 27.76), (85.36, 27.71), (85.33, 27.66), (85.30, 27.60), (85.27, 27.52),
               (85.24, 27.42)]
        bis = [(85.29, 27.80), (85.295, 27.75), (85.30, 27.71), (85.31, 27.68), (85.33, 27.66)]
        rc = lerp(PAPER, (92, 118, 128), 0.8 * a)
        for rv in (riv, bis):
            d.line([self.at(cam, *q) for q in rv], fill=rc, width=max(2, int(6 * sc)), joint="curve")

    def flame(self, img, x, y, h, t, t0, seed=0, col=None, inner=None, a=1.0):
        """Drawn flame, base at (x, y): pops with overshoot, then flickers."""
        if t < t0 or a <= 0.01:
            return
        col = col or self.ACC
        s = eob(p01(t, t0, 0.3), 1.7)
        if s <= 0.01:
            return
        k = 1 + 0.10 * np.sin(t * 13 + seed * 1.7) + 0.05 * np.sin(t * 21 + seed)
        sway = h * 0.10 * np.sin(t * 9 + seed * 2.3)
        inner = inner if inner is not None else lerp(col, PAPER, 0.6)

        def tongue(cx, yb, hh, r, sw):
            """Teardrop: round base (radius r, bottom at yb), curved sides to a swaying tip."""
            cy = yb - r
            arc = [(cx + r * np.cos(a_), cy + r * np.sin(a_)) for a_ in np.linspace(0, np.pi, 14)]
            tip = (cx + sw, yb - hh)
            us = np.linspace(0, 1, 12)
            left = [((1 - u) ** 2 * (cx - r) + 2 * (1 - u) * u * (cx - r * 0.95) + u * u * tip[0],
                     (1 - u) ** 2 * cy + 2 * (1 - u) * u * (yb - hh * 0.55) + u * u * tip[1]) for u in us]
            right = [((1 - u) ** 2 * tip[0] + 2 * (1 - u) * u * (cx + r * 1.05) + u * u * (cx + r),
                      (1 - u) ** 2 * tip[1] + 2 * (1 - u) * u * (yb - hh * 0.5) + u * u * cy) for u in us]
            return arc + left + right
        hh, r = h * s * k, h * 0.3 * s
        lay = img if a >= 0.99 else Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        k2 = 1 + 0.12 * np.sin(t * 11 + seed * 3.1)
        d.polygon(tongue(x - r * 0.75, y - r * 0.1, hh * 0.55 * k2, r * 0.55, -sway * 0.6 - r * 0.3), fill=col)
        d.polygon(tongue(x + r * 0.8, y - r * 0.05, hh * 0.45 / k2, r * 0.5, sway * 0.5 + r * 0.25), fill=col)
        d.polygon(tongue(x, y, hh, r, sway), fill=col)
        d.polygon(tongue(x + sway * 0.2, y - r * 0.12, hh * 0.5, r * 0.55, sway * 0.6), fill=inner)
        if lay is not img:
            al = lay.getchannel("A").point(lambda v: int(v * a))
            lay.putalpha(al)
            img.alpha_composite(lay)

    def crack(self, img, cx, cy, w, h, p, seed=0, col=None, width=9):
        """Jagged crack drawn left -> right across a w x h box (p 0..1), with a short branch."""
        if p <= 0:
            return
        col = col or self.ACC
        r = np.random.default_rng(seed)
        n = 9
        xs = np.linspace(cx - w / 2, cx + w / 2, n)
        ys = cy - h * 0.25 + np.linspace(0, h * 0.5, n) + r.uniform(-h * 0.12, h * 0.12, n)
        pts = list(zip(xs.tolist(), ys.tolist()))
        q = ease(p) * (n - 1)
        k = int(q)
        part = pts[:k + 1]
        if k < n - 1:
            f = q - k
            part.append((pts[k][0] + (pts[k + 1][0] - pts[k][0]) * f, pts[k][1] + (pts[k + 1][1] - pts[k][1]) * f))
        d = ImageDraw.Draw(img)
        d.line(part, fill=PAPER, width=width + 6, joint="curve")
        d.line(part, fill=col, width=width, joint="curve")
        if p > 0.5:
            bx, by = pts[n // 2]
            b = min(1, (p - 0.5) * 2)
            d.line([(bx, by), (bx + w * 0.08 * b, by - h * 0.3 * b)], fill=col, width=width - 3)

    def icon(self, d, name, cx, cy, s, col, bgc=None):
        if name == "sack":  # tied sack of loot, with a coin
            d.rounded_rectangle([cx - s * .85, cy - s * .25, cx + s * .85, cy + s * .95], radius=s * .45, fill=col)
            d.rectangle([cx - s * .25, cy - s * .5, cx + s * .25, cy - s * .2], fill=col)
            d.polygon([(cx - s * .25, cy - s * .5), (cx - s * .7, cy - s * .95), (cx + s * .7, cy - s * .95),
                       (cx + s * .25, cy - s * .5)], fill=col)
            if bgc is not None:
                d.line([(cx - s * .35, cy - s * .42), (cx + s * .35, cy - s * .42)], fill=bgc, width=max(2, int(s * .14)))
                d.ellipse([cx - s * .3, cy + s * .2, cx + s * .3, cy + s * .8], outline=bgc, width=max(2, int(s * .12)))
            return
        if name == "flame":
            d.polygon([(cx - s * .6, cy + s * .7), (cx - s * .7, cy), (cx - s * .2, cy - s * .5), (cx, cy - s),
                       (cx + s * .3, cy - s * .4), (cx + s * .7, cy), (cx + s * .6, cy + s * .7)], fill=col)
            return
        super().icon(d, name, cx, cy, s, col, bgc)

    def tile9(self, name, size, col, bgc):
        """Square ink tile with an icon (cached)."""
        key = ("tile9", name, size, col, bgc)
        if key not in self.cache:
            S = size * 2
            lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            d.rectangle([4, 4, S - 4, S - 4], fill=col)
            self.icon(d, name, S / 2, S / 2 + 6, S * .3, bgc, col)
            self.cache[key] = lay.resize((size, size), Image.LANCZOS)
        return self.cache[key]

    def valley_sheet(self, img, cam, ink_p=0.0, ink_col=None, ink_a=0.3):
        lay = self.paper_map(cam)
        if ink_p > 0:
            self.valley_ink(lay, cam, ink_p, ink_col or self.ACC, a=ink_a)
        self.sheet(img, lay)
        self.terrain(img, cam)

    def bengal_fill(self, p, a=0.42):
        return [self.ink_spread([self.bengal], PANDUA, p, self.ACC, a=a, seed=9)] if p > 0 else []

    def terai_fill(self, p, a=0.3):
        """The Terai: Nepal's southern lowland strip, wiped in west -> east (Nepal mask below a line ~27.6 N)."""
        def f(lay, cam, land):
            if p <= 0:
                return
            m = self._mask(cam, self.geo["Nepal"])
            line = [(80.0, 28.75), (82.0, 28.0), (84.0, 27.55), (86.0, 27.05), (88.3, 26.85)]
            xa = cam(*U(80.0, 27))[0] + (cam(*U(88.3, 27))[0] - cam(*U(80.0, 27))[0]) * ease(p)
            xa = min(max(xa, -5.0), W * 3.0)
            if xa <= 0:
                return
            poly = [self.at(cam, *q) for q in line] + [(xa, H * 2), (-W, H * 2)]
            r = Image.new("L", (W, H), 0)
            ImageDraw.Draw(r).polygon(poly, fill=255)
            c = Image.new("L", (W, H), 0)
            ImageDraw.Draw(c).rectangle([-10, 0, xa, H], fill=255)
            self.tint(lay, ImageChops.multiply(m, ImageChops.multiply(r, c)), self.ACC, a)
        return f

    def path_point(self, cam, pts, u):
        """Screen point at fraction u along a lon/lat polyline (by screen length)."""
        xy = [self.at(cam, *q) for q in pts]
        seg = np.cumsum([0] + [np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(xy, xy[1:])])
        L = seg[-1] * clamp(u)
        k = int(np.searchsorted(seg, L, side="right")) - 1
        k = min(max(k, 0), len(xy) - 2)
        f = (L - seg[k]) / max(1e-6, seg[k + 1] - seg[k])
        return xy[k][0] + (xy[k + 1][0] - xy[k][0]) * f, xy[k][1] + (xy[k + 1][1] - xy[k][1]) * f

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        cues = {
            0: {"november": "November", "thirteen0": "thirteen", "fortynine": "forty-nine", "a0": "A",
                "bengal0": "Bengal", "army": "army", "inside": "inside", "kathmandu0": "Kathmandu",
                "valley0": "valley", "temples": "Temples", "burning": "burning"},
            1: {"who": "Who", "led": "led", "what1": "what", "leave1": "leave"},
            2: {"shams": "Shamsuddin", "sultan": "sultan", "bengal2": "Bengal", "he2": "He", "marched": "marched",
                "north": "north", "terai": "Terai", "about": "about", "twenty": "twenty", "thousand": "thousand",
                "men": "men"},
            3: {"nepals3": "Nepal's", "king3": "king", "jaya": "Jayarajadeva", "little": "little", "power": "power"},
            4: {"at4": "At", "pashu4": "Pashupatinath", "raiders4": "raiders", "broke": "broke", "image4": "image",
                "sway4": "Swayambhu", "smashed": "smashed", "stupa4": "stupa"},
            5: {"they5": "They", "looted": "looted", "days": "days", "then5": "then", "home": "home",
                "spoils": "spoils"},
            6: {"tradition": "Tradition", "one6": "one", "escaped": "escaped", "the6": "The", "raiders6": "raiders",
                "never": "never",
                "changu": "Changu", "narayan": "Narayan"},
            7: {"repairs": "Repairs", "took": "took", "decades": "decades", "pashu7": "Pashupati's",
                "returned": "returned", "sixty": "sixty", "sway7": "Swayambhu", "seventytwo": "seventy-two"},
            8: {"so8": "So", "what8": "what", "leave8": "leave", "some": "Some", "historians": "historians",
                "say8": "say", "no8": "no", "building": "building", "older": "older", "raid8": "raid"},
            9: {"next": "Next", "khas": "Khas", "jumla": "Jumla", "follow9": "Follow"},
        }
        for i, m in cues.items():
            for k, word in m.items():
                T[k] = w(i, word)
        T["at4b"] = w(4, "At", 1)
        T["end"] = T["follow9"] - 0.05
        self.T = T
        sc = self.scenes
        self.ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", "The sultan", "BENGAL MARCHES NORTH")
        self.ch2 = lambda img, t, t0: self.s_chapter(img, t, t0, "02", "The raid", "WHAT THEY DESTROYED")
        S = [
            (0.0, self.s_h_fire),
            (0.3, self.s_h_engr),
            (0.6, self.s_h_map),
            (0.9, self.s_h_pashu),
            (1.2, self.s_h_stamp),
            (1.5, self.s_title),
            (T["bengal0"] - 0.1, self.s_hook),
            (T["who"] - 0.1, self.s_q),
            (sc[1][1] - 1.1, self.ch1),
            (T["shams"] - 0.1, self.s_route),
            (T["nepals3"] - 0.1, self.s_king),
            (sc[3][1] - 1.1, self.ch2),
            (T["pashu4"] - 0.1, self.s_valley),
            (T["looted"] - 0.1, self.s_loot),
            (T["home"] - 0.1, self.s_home),
            (T["tradition"] - 0.1, self.s_five),
            (T["raiders6"] - 0.1, self.s_changu),
            (T["repairs"] - 0.1, self.s_repair),
            (T["what8"] - 0.1, self.s_ask),
            (T["historians"] - 0.1, self.s_answer),
            (T["next"] - 0.1, self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.shots = S
        self.no_caps = [self.ch1, self.ch2, self.s_endcard]
        self.big = [sc[1][1] - 1.1, sc[3][1] - 1.1, T["end"]]

    # ================= hook montage, 5 shots x 0.3 s =================
    def s_h_fire(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        for k, (x, h) in enumerate(((220, 330), (420, 470), (620, 400), (840, 520))):
            self.flame(img, x, 1080, h, t, t0 - 0.1 + k * 0.04, seed=k)
        self.ep_strip(img, t, self.INK, self.ACC)

    def s_h_engr(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.ACC)
        self.photo_pin(img, "swayambhu_1877.jpg", 540, 800, 700, 490, t, t0 - 0.1, tilt=-3, focus=(0.5, 0.4),
                       sat=0.8)
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_map(self, img, t, t0):
        cam = camera(150 * (1 + 0.4 * (t - t0)), *U(86.6, 26.4), oy=950)
        lay = self.paper_map(cam, self.bengal_fill(1.0))
        self.sheet(img, lay)
        self.sweep_arrow(img, self.at(cam, *PANDUA), self.at(cam, *KTM), 0.45 + 2 * (t - t0), bend=-0.2, width=14,
                         head=44)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_pashu(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        self.photo_pin(img, "pashupati.jpg", 540, 800, 700, 470, t, t0 - 0.1, tilt=3, focus=(0.4, 0.4), sat=0.7)
        self.flame(img, 760, 1010, 200, t, t0 - 0.05, seed=3)
        self.ep_strip(img, t, self.INK, self.ACC)

    def s_h_stamp(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        self.big_word(img, "1349 AD", 540, 780, t, t0, size=240, col=self.DARK, font="D")
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_title(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 3.6))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        for k, (x, h) in enumerate(((160, 300), (360, 420), (560, 360), (760, 470), (950, 330))):
            self.flame(lay, x, 1330, h, t, t0 + 0.1 + 0.22 * (2, 0, 3, 1, 4)[k], seed=k + 5,
                       col=lerp(self.DARK, self.ACC, 0.32), inner=lerp(self.DARK, self.ACC, 0.55))
        self.decode(lay, (540, 470), "KATHMANDU VALLEY", t, t0 + 0.05, self.mono[34], self.SEC, track=6, anchor="m",
                    cps=40)
        self.decode(lay, (540, 620), "NOVEMBER", t, T["november"] - 0.15, self.A(110), self.INK, track=8,
                    anchor="m", cps=30)
        self.paint_stroke(lay, 170, 690, 740, 360, p01(t, T["thirteen0"] - 0.35, 0.3), seed=9)
        self.big_word(lay, "1349", 540, 870, t, T["thirteen0"] - 0.1, size=340, col=self.DARK, font="D")
        self.decode(lay, (540, 1140), "DATE PER PETECH (1984) · SOME SAY 1345-46", t, T["fortynine"] + 0.35,
                    self.mono[26], self.SEC, track=2, anchor="m", cps=60)
        self.zoom_layer(img, lay, z)
        self.snaps(img, t, [(T["fortynine"] + 0.55, 1.05)], 540, 900)

    # ================= scene 0: hook map, army in the valley =================
    def s_hook(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 330, 86.3, 26.3), (t0, 280, 86.3, 26.35, 0.5),
                           (T["inside"] - 0.1, 2600, 85.33, 27.70, 1.0),
                           (T["temples"] - 0.1, 2900, 85.33, 27.70, 0.6),
                           (T["burning"] + 0.45, 3150, 85.335, 27.70, 1.6)], oy=980, drift=0.012)
        near = cam.scale > 1200
        lay = self.paper_map(cam, self.bengal_fill(1.0) if cam.scale < 700 else [])
        if t >= T["inside"] - 0.1:
            self.valley_ink(lay, cam, p01(t, T["inside"] - 0.1, 1.4), self.ACC, a=0.32)
        self.sheet(img, lay)
        self.terrain(img, cam)
        x, y = self.at(cam, *KTM)
        if not near:
            self.mname(img, cam, "NEPAL", 85.4, 28.3, t, t0 + 0.1, 30)
            self.mname(img, cam, "BENGAL", 88.6, 24.4, t, t0 + 0.2, 30)
            ImageDraw.Draw(img).ellipse([x - 12, y - 12, x + 12, y + 12], fill=PINK)
        if t < T["temples"] - 0.1:
            self.sweep_arrow(img, self.at(cam, 87.9, 25.5), (x + 8, y + 8), p01(t, T["bengal0"] - 0.15, 1.1),
                             bend=-0.18, width=14, head=44)
            self.black_box(img, 540, 470, "A BENGAL ARMY", t, T["bengal0"] - 0.1, size=72, bg=self.ACC, fg=PINK)
        if near:
            self.black_box(img, 540, 1290, "KATHMANDU VALLEY", t, T["kathmandu0"] - 0.1, size=60)
            # the fire spreads across the valley after "burning" (drawn under the named sites)
            for k, (lon, lat) in enumerate(((85.41, 27.70), (85.26, 27.69), (85.33, 27.765), (85.43, 27.665),
                                            (85.27, 27.745), (85.38, 27.635))):
                fx, fy = self.at(cam, lon, lat)
                self.flame(img, fx, fy, 70, t, T["burning"] + 0.45 + k * 0.17, seed=k + 11)
            for k, (pl, nm, dx) in enumerate(((PASHU, "PASHUPATI", 60), (SWAY, "SWAYAMBHU", -60),
                                              (PATAN, "PATAN", 0))):
                px, py = self.at(cam, *pl)
                tk = T["temples"] - 0.15 + k * 0.14
                self.flame(img, px, py, 130, t, tk, seed=k)
                if t >= tk + 0.2:
                    self.black_box(img, px + dx, py + 50, nm, t, tk + 0.2, size=30, bg=PINK, fg=PAPER)
            self.stamp_box(img, "TEMPLES BURNING", 540, 500, t, T["temples"] - 0.1, col=self.ACC, size=96, rot=-5)

    # ================= scene 1: the question =================
    def s_q(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 2.4))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 680, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.big_word(lay, "WHO LED IT?", 540, 1100, t, T["led"] - 0.15, size=130, col=self.DARK)
        self.decode(lay, (540, 1250), "WHAT DID IT LEAVE BEHIND?", t, T["what1"] - 0.1, self.A(76), PAPER, track=3,
                    anchor="m", cps=40)
        self.zoom_layer(img, lay, z)

    # ================= scene 2: act 1 hero map, Bengal -> the valley =================
    def s_route(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 420, 88.15, 25.45), (t0, 360, 88.12, 25.45, 0.6),
                           (T["he2"] - 0.1, 165, 86.5, 26.35, 1.0),
                           (T["twenty"] - 0.15, 205, 86.1, 26.5, 0.8),
                           (T["men"] + 0.45, 218, 86.05, 26.55, 1.6)], oy=980, drift=0.01)
        fills = self.bengal_fill(p01(t, T["bengal2"] - 0.35, 1.3))
        if t >= T["terai"] - 0.2:
            fills.append(self.terai_fill(p01(t, T["terai"] - 0.2, 0.5)))
        lay = self.paper_map(cam, fills)
        self.sheet(img, lay)
        d = ImageDraw.Draw(img)
        px, py = self.at(cam, *PANDUA)
        wide = t >= T["he2"] - 0.1
        # route + marching dots
        rp = p01(t, T["marched"] - 0.15, 1.6)
        if rp > 0:
            self.river(img, cam, ROUTE[:-1], rp * 1.25, col=self.ACC, width=12)
            if rp > 0.8:
                self.sweep_arrow(img, self.at(cam, *TERAI), self.at(cam, *KTM), (rp - 0.8) / 0.2, bend=-0.1,
                                 width=12, head=42)
            for k in range(9):
                u = ((t - T["marched"]) * 0.16 + k / 9) % 1
                if u < rp * 0.98:
                    mx, my = self.path_point(cam, ROUTE, u)
                    d.ellipse([mx - 9, my - 9, mx + 9, my + 9], fill=PINK, outline=PAPER, width=3)
        if not wide:
            self.ppin(img, px, py, t, t0 - 0.05, "crown", size=104, up=140, col=self.ACC)
            self.ring(img, px, py, t, t0 + 0.1, r1=120)
            self.mname(img, cam, "PANDUA", PANDUA[0], PANDUA[1] - 0.25, t, t0 + 0.3, 26)
            self.paint_stroke(img, 120, 1170, 840, 150, p01(t, t0 + 0.0, 0.35), seed=4)
            self.decode(img, (540, 1272), "SHAMSUDDIN ILYAS", t, t0 + 0.1, self.A(100), self.DARK, track=4, anchor="m",
                        cps=40)
            self.black_box(img, 540, 1365, "SULTAN OF BENGAL", t, T["sultan"] - 0.1, size=54)
            self.year_stamp(img, "1349", 540, 460, t, T["bengal2"] - 0.1, size=140)
        else:
            d.ellipse([px - 11, py - 11, px + 11, py + 11], fill=self.ACC, outline=PINK, width=4)
            self.mname(img, cam, "BENGAL", 88.9, 24.1, t, T["he2"] + 0.2, 30)
            self.mname(img, cam, "NEPAL", 84.0, 28.0, t, T["he2"] + 0.3, 30)
            kx, ky = self.at(cam, *KTM)
            d.ellipse([kx - 12, ky - 12, kx + 12, ky + 12], fill=PINK)
            tx, ty = self.at(cam, *TIRHUT)
            if t >= T["north"]:
                self.black_box(img, tx, ty + 62, "TIRHUT", t, T["north"], size=44)
            ex, ey = self.at(cam, *TERAI)
            self.black_box(img, max(150, ex - 150), ey + 10, "THE TERAI", t, T["terai"] - 0.1, size=50,
                           bg=PAPER, fg=PINK)
            self.decode(img, (540, 430), "ABOUT", t, T["about"] - 0.1, self.mono[40], PINK, track=8, anchor="m",
                        cps=40)
            if t >= T["twenty"] - 0.12:
                u = ease_in_out(p01(t, T["twenty"] - 0.12, 0.7))
                n = int(round(20000 * u / 100.0)) * 100
                s = 1.0 + 0.18 * (1 - eob(p01(t, T["twenty"] + 0.58, 4 / FPS), 1.8)) if u >= 1 else 1.0
                self.counter(img, f"{n:,}", 540, 540, 170, self.ACC if u >= 1 else PINK, s)
            self.black_box(img, 540, 650, "MEN", t, T["men"] - 0.1, size=60, bg=PINK, fg=PAPER)

    # ================= scene 3: a weak king =================
    def s_king(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        dim = 0.65 * ease_in_out(p01(t, T["power"] - 0.1, 0.6))
        self.decode(img, (540, 470), "NEPAL'S KING", t, t0 + 0.05, self.mono[40], self.SEC, track=6, anchor="m",
                    cps=40)
        self.person(img, 540, 800, t, t0, size=420, col=self.INK, crown=dim < 0.3, dim=dim)
        self.frame_box(img, (320, 540, 760, 1010), t, t0 + 0.12, col=self.INK if dim < 0.3 else self.MUTED)
        self.big_word(img, "JAYARAJADEVA", 540, 1120, t, T["jaya"] - 0.1, size=130, col=self.INK)
        self.decode(img, (540, 1210), "ON THE THRONE 1348-1361", t, T["jaya"] + 0.35, self.mono[30], self.SEC,
                    track=4, anchor="m", cps=40)
        self.stamp_box(img, "LITTLE REAL POWER", 540, 1330, t, T["little"] - 0.15, col=self.ACC, size=72, rot=-5)
        self.snaps(img, t, [(T["power"] + 0.25, 1.04), (T["power"] + 0.9, 1.07)], 540, 880)

    # ================= scene 4: act 2 hero map, the sacked sites =================
    def s_valley(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 2600, 85.33, 27.70), (t0, 6400, PASHU[0], PASHU[1] - 0.006, 1.0),
                           (T["broke"] - 0.1, 7000, PASHU[0], PASHU[1] - 0.006, 0.6),
                           (T["sway4"] - 0.15, 6400, SWAY[0], SWAY[1] - 0.006, 0.9),
                           (T["smashed"] - 0.1, 7000, SWAY[0], SWAY[1] - 0.006, 0.6),
                           (T["stupa4"] + 0.4, 3900, 85.33, 27.697, 1.1)], oy=1000, drift=0.015)
        self.valley_sheet(img, cam, 1.0, self.ACC, 0.16)
        d = ImageDraw.Draw(img)
        sway_on = t >= T["sway4"] - 0.2
        out = t >= T["stupa4"] + 0.4
        if out:  # pulled back: Patan raided too, Changu untouched
            x, y = self.at(cam, *PATAN)
            self.ppin(img, x, y, t, T["stupa4"] + 0.75, "house", size=80, up=104)
            for k, (dx, h) in enumerate(((-48, 70), (50, 80))):
                self.flame(img, x + dx, y + 8, h, t, T["stupa4"] + 0.9 + k * 0.08, seed=k + 9)
            x, y = self.at(cam, *CHANGU)
            d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=PINK)
            self.decode(img, (x, y + 40), "CHANGU", t, T["stupa4"] + 0.9, self.mono[24], PINK, track=2, anchor="m",
                        cps=40)
        # Pashupatinath
        x, y = self.at(cam, *PASHU)
        self.ppin(img, x, y, t, t0 + 0.05, "temple", size=96, up=128)
        if T["broke"] - 0.15 <= t:
            for k, (dx, h) in enumerate(((-70, 90), (66, 110), (-20, 70))):
                self.flame(img, x + dx, y + 10, h, t, T["broke"] - 0.15 + k * 0.1, seed=k + 2)
        # Swayambhu
        sx, sy = self.at(cam, *SWAY)
        self.ppin(img, sx, sy, t, T["sway4"] - 0.3, "stupa", size=96, up=128)
        if T["smashed"] - 0.15 <= t:
            for k, (dx, h) in enumerate(((-66, 100), (70, 90), (10, 70))):
                self.flame(img, sx + dx, sy + 12, h, t, T["smashed"] - 0.15 + k * 0.1, seed=k + 6)
        if not sway_on:
            self.frame_box(img, (x - 130, y - 210, x + 130, y + 50), t, T["pashu4"] - 0.05)
            self.black_box(img, 540, 1120, "PASHUPATINATH", t, T["pashu4"] - 0.05, size=56)
            self.photo_pin(img, "pashupati.jpg", 540, 580, 560, 330, t, T["pashu4"] + 0.45, tilt=-2,
                           focus=(0.4, 0.45), sat=0.6)
            self.crack(img, 540, 580, 500, 260, p01(t, T["image4"] - 0.12, 0.3), seed=2)
            self.stamp_box(img, "HOLY IMAGE BROKEN", 540, 1260, t, T["broke"] - 0.15, col=self.ACC, size=70, rot=-5)
            if t >= T["pashu4"] + 0.45:
                self.credit(img, "pashupati.jpg", t, T["pashu4"] + 0.45)
            self.snaps(img, t, [(T["image4"] + 0.15, 1.05)], 540, 800)
        elif not out:
            self.frame_box(img, (sx - 130, sy - 210, sx + 130, sy + 50), t, T["sway4"] - 0.15,
                           prev=(x - 130, y - 210, x + 130, y + 50))
            self.black_box(img, 540, 1120, "SWAYAMBHU", t, T["sway4"] - 0.05, size=56)
            self.photo_pin(img, "swayambhu_1877.jpg", 540, 580, 560, 340, t, T["sway4"] + 0.3, tilt=2,
                           focus=(0.5, 0.3), sat=0.8)
            self.decode(img, (540, 780), "AN 1877 ENGRAVING", t, T["sway4"] + 0.6, self.mono[22], PINK, track=3,
                        anchor="m", cps=50)
            self.crack(img, 540, 580, 500, 270, p01(t, T["stupa4"] - 0.12, 0.25), seed=5)
            self.stamp_box(img, "A STUPA SMASHED", 540, 1260, t, T["smashed"] - 0.15, col=self.ACC, size=70, rot=-5)
        else:
            self.year_stamp(img, "1349", 540, 470, t, T["stupa4"] + 0.5, size=140)
            self.black_box(img, 540, 1300, "PATAN WAS RAIDED TOO", t, T["stupa4"] + 0.8, size=52, bg=self.ACC,
                           fg=PINK)

    # ================= scene 5: looted, then home =================
    def s_loot(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        cam = camera(2600 * (1 + 0.03 * (t - t0)), *U(*KTM), oy=880)
        d = ImageDraw.Draw(img)
        xs, ys = cam(self.valley[:, 0], self.valley[:, 1])
        pts = list(zip(xs.tolist(), ys.tolist()))
        n = max(2, int(len(pts) * ease(p01(t, t0, 0.6))))
        d.line(pts[:n] + ([pts[0]] if n >= len(pts) else []), fill=self.MUTED, width=6, joint="curve")
        spots = [(-0.10, 0.02), (-0.03, -0.05), (0.04, 0.03), (0.11, -0.01), (-0.06, 0.07), (0.02, -0.02),
                 (0.08, 0.07)]
        for k, (dx, dy) in enumerate(spots):
            x, y = self.at(cam, KTM[0] + dx, KTM[1] + dy)
            s = eob(p01(t, t0 + 0.05 + k * 0.05, 0.25), 1.6)
            if s > 0.01:
                self.pop(img, self.tile9("temple" if k % 2 == 0 else "house", 78, self.INK, self.DARK), x, y - 40, s)
            self.flame(img, x, y + 6, 110, t, T["looted"] - 0.15 + k * 0.09, seed=k)
        self.big_word(img, "LOOTED", 540, 480, t, T["looted"] - 0.1, size=190, col=self.ACC)
        self.black_box(img, 540, 1250, "FOR DAYS", t, T["days"] - 0.1, size=72, bg=PAPER, fg=PINK)
        self.decode(img, (540, 1350), "3 DAYS, SAY SOME SOURCES · PATAN, A WEEK", t, T["days"] + 0.25, self.mono[24],
                    self.SEC, track=2, anchor="m", cps=60)
        self.snaps(img, t, [(T["days"] + 0.2, 1.05)], 540, 880)

    def s_home(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 260, 86.4, 26.5), (t0, 200, 86.6, 26.4, 0.6),
                           (T["spoils"] - 0.15, 240, 87.4, 25.9, 0.8),
                           (T["spoils"] + 0.5, 255, 87.5, 25.85, 1.4)], oy=980, drift=0.01)
        lay = self.paper_map(cam, self.bengal_fill(1.0))
        self.sheet(img, lay)
        d = ImageDraw.Draw(img)
        kx, ky = self.at(cam, *KTM)
        px, py = self.at(cam, *PANDUA)
        d.ellipse([kx - 13, ky - 13, kx + 13, ky + 13], fill=self.ACC, outline=PINK, width=4)
        self.flame(img, kx, ky - 6, 70, t, t0 - 0.2, seed=4)
        self.sweep_arrow(img, (kx + 10, ky + 10), (px - 8, py - 8), p01(t, t0 + 0.05, 1.0), bend=0.22, width=12,
                         head=42, col=PINK)
        self.mname(img, cam, "NEPAL", 84.6, 28.2, t, t0 + 0.1, 30)
        self.mname(img, cam, "BENGAL", 88.9, 24.2, t, t0 + 0.2, 30)
        self.decode(img, (540, 470), "BACK TO BENGAL", t, t0 + 0.02, self.A(90), PINK, track=4, anchor="m",
                    cps=40)
        self.ppin(img, px, py, t, T["spoils"] - 0.25, "sack", size=100, up=136, col=self.ACC)
        if t >= T["spoils"] - 0.05:
            self.ring(img, px, py, t, T["spoils"] - 0.05, r1=120)
        self.black_box(img, 540, 1290, "WITH THE SPOILS", t, T["spoils"] - 0.1, size=64, bg=self.ACC, fg=PINK)

    # ================= scene 6: one temple escaped =================
    def s_five(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 0)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.stamp_box(lay, "TRADITION SAYS", 540, 500, t, t0 + 0.02, col=PINK, size=80, rot=-4)
        burn = T["one6"] - 0.1
        for k in range(5):
            x = 140 + 200 * k
            s = eob(p01(t, t0 + 0.12 + k * 0.07, 0.28), 1.7)
            gone = k != 2 and t >= burn + k * 0.06
            u = ease(p01(t, burn + 0.25 + k * 0.06, 0.5)) if gone else 0.0
            col = lerp(PINK, FADED, u)
            if s > 0.01:
                self.pop(lay, self.tile9("temple", 160, col, PAPER), x, 880, s)
            if gone:
                self.flame(lay, x, 960, 150, t, burn + k * 0.06, seed=k, a=1 - 0.6 * u)
        if t >= T["escaped"] - 0.1:
            self.frame_box(lay, (430, 770, 650, 990), t, T["escaped"] - 0.1, col=self.HI)
            self.ring(lay, 540, 880, t, T["escaped"], col=self.HI, r1=170)
        self.black_box(lay, 540, 1150, "ONE TEMPLE ESCAPED", t, T["escaped"] - 0.1, size=70, bg=self.HI, fg=PINK)
        img.alpha_composite(lay)
        self.snaps(img, t, [(T["escaped"] + 0.35, 1.05)], 540, 880)

    def s_changu(self, img, t, t0):
        T = self.T
        self.archival_still(img, "changu.jpg", t, t0, focus=(0.5, 0.45), z0=1.0, z1=1.14,
                            dur=max(1.0, T["narayan"] + 1.2 - t0), sat=0.7, pan=(0, -24))
        self.decode(img, (540, 470), "THE RAIDERS", t, t0 + 0.05, self.mono[40], PAPER, track=6, anchor="m", cps=40)
        self.stamp_box(img, "NEVER FOUND IT", 540, 610, t, T["never"] - 0.15, col=self.ACC, size=90, rot=-5)
        self.frame_box(img, (300, 760, 780, 1130), t, T["narayan"] + 0.85, col=self.HI)
        self.black_box(img, 540, 1240, "CHANGU NARAYAN", t, T["changu"] - 0.1, size=86, bg=self.HI, fg=PINK)
        self.decode(img, (540, 1350), "SO TRADITION TELLS IT", t, T["narayan"] + 0.3, self.mono[28], PAPER,
                    track=3, anchor="m", cps=50)

    # ================= scene 7: repairs timeline =================
    def s_repair(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        pan = -20 * ease_in_out(p01(t, t0, 8.0))
        X = lambda yr: 180 + (yr - 1349) * 31 + pan
        d = ImageDraw.Draw(img)
        y = 1000
        g = ease(p01(t, t0, 0.9))
        d.line([(X(1343), y), (X(1343) + (X(1378) - X(1343)) * g, y)], fill=self.MUTED, width=6)
        for yr in range(1345, 1378, 5):
            if X(yr) <= X(1343) + (X(1378) - X(1343)) * g:
                d.line([(X(yr), y - 12), (X(yr), y + 12)], fill=self.MUTED, width=4)
        # repair bar (HI) grows 1349 -> 1360 -> 1372 as the voice lands
        e1 = ease_in_out(p01(t, T["returned"] - 0.1, T["sixty"] - T["returned"]))
        e2 = ease_in_out(p01(t, T["sway7"] + 0.2, T["seventytwo"] - T["sway7"] - 0.2))
        x_end = X(1349) + (X(1360) - X(1349)) * e1 + (X(1372) - X(1360)) * e2
        if x_end > X(1349) + 1:
            d.rectangle([X(1349), y - 12, x_end, y + 12], fill=self.HI)
        marks = [(1349, "THE RAID", t0 + 0.25, 1, self.ACC), (1360, "PASHUPATI IMAGE BACK", T["sixty"] - 0.1, -1, self.HI),
                 (1372, "SWAYAMBHU REPAIRED", T["seventytwo"] - 0.1, 1, self.HI)]
        for yr, lab, tk, side, col in marks:
            if t < tk:
                continue
            s = eob(p01(t, tk, 0.3), 1.7)
            r = 20 * s
            x = X(yr)
            d.line([(x, y), (x, y + side * 50 * min(1, s))], fill=self.INK, width=4)
            d.ellipse([x - r, y - r, x + r, y + r], fill=col, outline=self.DARK, width=5)
            yb = y + 110 if side > 0 else y - 95
            self.decode(img, (x, yb), str(yr), t, tk, self.A(56), self.INK, track=2, anchor="m", cps=40)
            self.decode(img, (min(max(x, 200), 880), yb + 38 if side > 0 else yb - 62), lab, t, tk + 0.05,
                        self.mono[24], self.SEC, track=1, anchor="m", cps=50)
        self.flame(img, X(1349), y - 26, 70, t, t0 + 0.3, seed=1)
        self.photo_pin(img, "pashupati.jpg", int(X(1360)), 735, 250, 150, t, T["pashu7"] - 0.1, tilt=-3,
                       focus=(0.4, 0.45), sat=0.6)
        self.photo_pin(img, "swayambhu.jpg", int(X(1372)) - 70, 1290, 260, 160, t, T["sway7"] - 0.1, tilt=3,
                       focus=(0.6, 0.3), sat=0.6)
        if t >= T["seventytwo"] + 0.4:
            q = p01(t, T["seventytwo"] + 0.4, 0.5)
            yb = 1050
            dotted_line_draw(d, [(X(1349) + 30, yb), (X(1372) - 30, yb)], q, self.HI, width=5, dash=12, gap=9,
                             arrow=0)
            self.decode(img, ((X(1349) + X(1372)) / 2, yb + 34), "23 YEARS", t, T["seventytwo"] + 0.6,
                        self.mono[34], self.HI, track=4, anchor="m", cps=40)
        self.year_stamp(img, "1349", 540, 470, t, t0 + 0.05, size=120, fill=self.INK) if t < T["sixty"] - 0.1 else \
            self.year_stamp(img, "1360", 540, 470, t, T["sixty"] - 0.1, prev="1349", size=120, fill=self.INK) \
            if t < T["seventytwo"] - 0.1 else \
            self.year_stamp(img, "1372", 540, 470, t, T["seventytwo"] - 0.1, prev="1360", size=120, fill=self.INK)
        self.black_box(img, 540, 590, "REPAIRS TOOK DECADES", t, T["decades"] - 0.15, size=56, bg=self.HI, fg=PINK)
        self.snaps(img, t, [(T["decades"] + 0.4, 1.03), (T["returned"], 1.05), (T["seventytwo"] + 0.9, 1.08)],
                   540, 900)
        if t >= T["pashu7"] - 0.1:
            self.credit(img, "pashupati.jpg" if t < T["sway7"] - 0.1 else "swayambhu.jpg", t, T["pashu7"] - 0.1)

    # ================= scene 8: the answer =================
    def s_ask(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 1.8))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 680, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.decode(lay, (540, 1110), "WHAT DID IT", t, T["what8"] - 0.1, self.A(110), self.DARK, track=6, anchor="m",
                    cps=30)
        self.big_word(lay, "LEAVE?", 540, 1260, t, T["leave8"] - 0.1, size=150, col=PAPER)
        self.zoom_layer(img, lay, z)

    def s_answer(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 2600, 85.36, 27.70), (t0, 3200, 85.36, 27.70, 0.8),
                           (T["no8"] - 0.15, 3700, 85.36, 27.697, 0.8),
                           (T["raid8"] + 0.4, 3950, 85.36, 27.697, 1.4)], oy=900, drift=0.01)
        self.valley_sheet(img, cam, 1.0, self.ACC, 0.14)
        sites = [(SWAY, "stupa"), (DURBAR, "house"), (PASHU, "temple"), (PATAN, "house"), (CHANGU, "temple"),
                 (BHAKT, "house")]
        for k, (pl, ic) in enumerate(sites):
            x, y = self.at(cam, *pl)
            self.flame(img, x, y + 4, 56, t, T["raid8"] + 0.3 + k * 0.1, seed=k + 3)
            self.ppin(img, x, y, t, T["say8"] - 0.1 + k * 0.1, ic, size=70, up=94)
            if t >= T["no8"] - 0.1:
                self.ring(img, x, y, t, T["no8"] - 0.1 + k * 0.05, col=self.ACC, n=1, r1=70, dur=0.6)
        self.black_box(img, 540, 470, "SOME HISTORIANS SAY", t, T["historians"] - 0.1, size=56, bg=PINK, fg=PAPER)
        self.year_stamp(img, "1349", 540, 610, t, T["raid8"] - 0.1, size=130, fill=self.ACC)
        self.big_word(img, "NO BUILDING", 540, 1190, t, T["building"] - 0.15, size=130, col=PINK)
        self.black_box(img, 540, 1320, "IS OLDER THAN THIS RAID", t, T["older"] - 0.15, size=58, bg=self.ACC,
                       fg=PINK)

    # ================= outro =================
    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 470), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8, anchor="m")
        cam = camera(112, *U(84.2, 28.3), oy=1040)
        m = self._mask(cam, self.geo["Nepal"])
        a = ease(p01(t, t0 + 0.1, 0.5))
        img.paste(Image.new("RGBA", (W, H), lerp(self.DARK, self.LAND, 0.6 * a) + (255,)), (0, 0), m)
        # the west (Karnali basin) lights up from Jumla
        u = ease_in_out(p01(t, T["khas"] - 0.2, 0.8))
        if u > 0:
            jx, jy = self.at(cam, *JUMLA)
            r = Image.new("L", (W, H), 0)
            R = 40 + 360 * u
            ImageDraw.Draw(r).ellipse([jx - R, jy - R * 0.8, jx + R, jy + R * 0.8], fill=255)
            img.paste(Image.new("RGBA", (W, H), self.SEC + (255,)), (0, 0), ImageChops.multiply(m, r))
        jx, jy = self.at(cam, *JUMLA)
        self.ppin(img, jx, jy, t, T["jumla"] - 0.25, "crown", size=90, up=124, col=PINK)
        self.typed(img, 540, 630, ["THE KHAS EMPIRE"], t, T["khas"] - 0.25, self.A(110), fill=self.INK, cps=30,
                   anchor="m", cursor=False)
        self.big_word(img, "OF JUMLA", 540, 760, t, T["jumla"] - 0.1, size=130, col=self.ACC)
        self.snaps(img, t, [(T["khas"] + 0.3, 1.04), (T["jumla"] + 0.5, 1.08)], 540, 900)
