"""Paper-map look for ep10 (h10-khas), "look": "khas" in the script JSON.

Reuses the ep9 kit (bot/shamsuddin.py -> bot/araniko.py -> bot/bhrikuti.py -> bot/manadeva.py -> bot/kirat.py ->
bot/ashoka.py). New in ep10:
- a far-west map: Sinja, Jumla, Dullu, the Karnali river, western Tibet (Guge, Purang) and Kaskikot near Pokhara;
- the Khas empire as one ink shape that later shatters into 22 cells (Voronoi cracks) with 22 crown tiles;
- a drawn stone slab whose plain ruled lines carve in (no fake script);
- hill hachures around any centre (the ep9 ones only sit around Kathmandu).
Colours: ACC = the Khas empire (ink, crowns, the march); HI = the Nepali language (writing, the answer).
Facts: Wikipedia Khasa Kingdom, Sinja Valley, Ripu Malla, Baise Rajya, Nepali language, Dullu (citing Tucci 1956,
Adhikary 1997, Petech, Regmi 1965, Pradhan 2012): capital Sinja near Jumla, winter capital Dullu, from about the
11th/12th to the 14th century; at its peak Guge and Purang in western Tibet and Nepal to Kaskikot near Pokhara;
Ripu Malla's 1312 (Shaka 1234) inscription on the Nigali Sagar Ashoka pillar and his 1312 expedition into the
valley; some of the oldest Nepali writing on the Sinja cliffs and the Dullu pillar (1357); broke into the
Baise Rajya (22 kingdoms) of the Karnali-Bheri region.
"""
import numpy as np
from PIL import Image, ImageChops, ImageDraw
from scipy.spatial import Voronoi

from bot.ashoka import PAPER, PINK, FADED, eob
from bot.explainer import W, H, FPS, camera, ease_in_out, dotted_line_draw
from bot.kirat import KTM, blob
from bot.motion import U, lerp, p01
from bot.reel import clamp, ease
from bot.shamsuddin import ShamsuddinExplainer, JUMLA

SINJA = (82.03, 29.37)
DULLU = (81.60, 28.96)
KASKI = (83.92, 28.25)       # Kaskikot, near Pokhara
POKHARA = (83.99, 28.21)
GUGE = (79.80, 31.48)        # Tsaparang
PURANG = (81.17, 30.30)      # Taklakot
EMPIRE_LL = [(79.3, 31.4), (79.6, 32.0), (80.4, 32.1), (81.3, 31.5), (82.1, 30.8), (82.9, 30.1), (83.6, 29.4),
             (84.15, 28.7), (84.1, 28.1), (83.6, 27.95), (83.0, 28.2), (82.3, 28.45), (81.6, 28.75), (81.0, 28.95),
             (80.5, 29.4), (80.1, 29.9), (79.6, 30.4), (79.3, 30.9)]
BAISE_LL = [(80.9, 30.4), (82.2, 30.6), (83.25, 29.6), (83.05, 28.95), (82.95, 28.3), (82.3, 27.95), (81.6, 28.15),
            (81.05, 28.55), (80.8, 29.3)]
KARNALI = [(81.25, 30.35), (81.33, 30.18), (81.65, 30.0), (81.9, 29.85), (82.12, 29.55), (81.95, 29.25),
           (81.72, 29.05), (81.55, 28.88), (81.38, 28.72), (81.27, 28.62), (81.15, 28.35)]


def chaikin(pts, n=2):
    p = np.array(pts, float)
    for _ in range(n):
        q = np.roll(p, -1, axis=0)
        p = np.stack([0.75 * p + 0.25 * q, 0.25 * p + 0.75 * q], axis=1).reshape(-1, 2)
    return p


def inside(pt, poly):
    x, y = pt
    c = False
    for (x1, y1), (x2, y2) in zip(poly, poly[1:] + poly[:1]):
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            c = not c
    return c


class KhasExplainer(ShamsuddinExplainer):
    EP = "EP 10 · HISTORY OF NEPAL"
    EP_SUB = "KHAS KINGDOM · 1100s-1300s"
    NEXT_LINE = "NEXT: JAYASTHITI MALLA'S CASTE CODE"

    def __init__(self, script, scenes, caps, end, spoken=None):
        self.empire = np.array([U(*p) for p in chaikin(EMPIRE_LL)])
        self.baise = np.array([U(*p) for p in chaikin(BAISE_LL)])
        self.sinja_blob = blob(SINJA[0], SINJA[1] - 0.02, 0.22, 0.13, seed=21)
        self.basin = blob(81.8, 29.4, 0.72, 0.62, seed=23)
        super().__init__(script, scenes, caps, end, spoken)
        # 22 kingdoms: spaced seeds inside the Karnali-Bheri region (and inside Nepal), Voronoi cracks between them
        nep = [rg.tolist() for rg in self.geo["Nepal"]]
        r = np.random.default_rng(10)
        seeds, gap, tries = [], 0.34, 0
        while len(seeds) < 22:
            tries += 1
            if tries % 4000 == 0:
                gap *= 0.95
            p = (r.uniform(80.8, 83.3), r.uniform(27.9, 30.5))
            if not inside(p, BAISE_LL) or not any(inside(U(*p), rg) for rg in nep):
                continue
            if all(np.hypot(p[0] - q[0], p[1] - q[1]) > gap for q in seeds):
                seeds.append(p)
        self.seeds = seeds
        far = [(76, 24), (90, 24), (90, 35), (76, 35)]
        vor = Voronoi(np.array([U(*p) for p in seeds + far]))
        self.cracks = [np.array([vor.vertices[i] for i in rv]) for rv in vor.ridge_vertices if -1 not in rv]

    # ---------- helpers ----------
    def hills(self, img, cam, centre, key, n=110, rx=0.5, ry=0.4, seed=5):
        """Hill hachures scattered around centre (lon/lat), only on close zooms, size-capped."""
        if cam.scale < 380:
            return
        if key not in self.cache:
            r = np.random.default_rng(seed)
            self.cache[key] = [(centre[0] + rx * r.uniform(-1, 1), centre[1] + ry * r.uniform(-1, 1),
                                r.uniform(0.7, 1.3)) for _ in range(n)]
        d = ImageDraw.Draw(img)
        sc = min(cam.scale / 1000, 1.8)
        a = clamp((cam.scale - 380) / 150)
        col = lerp(PAPER, FADED, 0.7 * a)
        for lon, lat, k in self.cache[key]:
            x, y = self.at(cam, lon, lat)
            if -40 < x < W + 40 and 250 < y < H - 120:
                h = 16 * sc * k
                d.line([(x - h * 1.3, y + h * 0.5), (x, y - h * 0.6), (x + h * 1.3, y + h * 0.5)], fill=col,
                       width=max(2, int(3 * sc)))

    def empire_fill(self, p, a=0.38, centre=SINJA):
        return self.ink_spread([self.empire], centre, p, self.ACC, a=a, seed=14) if p > 0 else None

    def shards(self, crack_p, width, a=0.42):
        """The Karnali-Bheri region in ACC with paper cracks between 22 cells (crack_p 0..1 draws them)."""
        def f(lay, cam, land):
            m = ImageChops.multiply(self._mask(cam, [self.baise]), self._mask(cam, self.geo["Nepal"]))
            self.tint(lay, m, self.ACC, a)
            if crack_p <= 0:
                return
            c = Image.new("L", (W, H), 0)
            d = ImageDraw.Draw(c)
            n = len(self.cracks)
            for k, e in enumerate(self.cracks):
                u = clamp(crack_p * 1.6 - 0.6 * k / n)
                if u <= 0:
                    continue
                xs, ys = cam(e[:, 0], e[:, 1])
                (x0, y0), (x1, y1) = (xs[0], ys[0]), (xs[1], ys[1])
                d.line([(x0, y0), (x0 + (x1 - x0) * u, y0 + (y1 - y0) * u)], fill=255, width=int(width))
            lay.paste(self.paper_texture()[0], (0, 0), ImageChops.multiply(c, m))
        return f

    def slab(self, img, cx, cy, w, h, t, t0, lines_p):
        """Upright stone slab (round top) that pops in; plain ruled word-blocks carve in over lines_p."""
        if t < t0:
            return
        key = ("slab", w, h)
        if key not in self.cache:
            lay = Image.new("RGBA", (w + 20, h + 20), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            stone = (178, 166, 142)
            d.rounded_rectangle([10, 10, w + 10, h + 10], radius=w // 2 - 20, fill=stone, outline=PINK, width=7)
            r = np.random.default_rng(3)
            for _ in range(70):  # speckle
                x, y = r.uniform(30, w - 10), r.uniform(60, h - 10)
                d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=lerp(stone, PINK, 0.18))
            self.cache[key] = lay
        s = eob(p01(t, t0, 0.3), 1.6)
        lay = self.cache[key].copy()
        if lines_p > 0:
            d = ImageDraw.Draw(lay)
            r = np.random.default_rng(8)
            rows = 7
            for j in range(rows):
                y = 10 + h * 0.30 + j * (h * 0.6 / rows)
                x, x_end = 10 + w * 0.14, 10 + w * 0.86
                q = clamp(lines_p * rows - j)
                xr = x + (x_end - x) * q
                while x < x_end:
                    seg = r.uniform(30, 90)
                    if x < xr:
                        d.line([(x, y), (min(x + seg, xr), y)], fill=lerp(self.HI, PINK, 0.35), width=9)
                    x += seg + 18
        self.pop(img, lay, cx, cy, s)

    def icon(self, d, name, cx, cy, s, col, bgc=None):
        if name == "stele":  # inscribed stone: round-top slab with ruled lines
            d.rounded_rectangle([cx - s * .55, cy - s * .9, cx + s * .55, cy + s * .9], radius=s * .5, fill=col)
            if bgc is not None:
                for k in range(4):
                    y = cy - s * .3 + k * s * .28
                    d.line([(cx - s * .32, y), (cx + s * .32, y)], fill=bgc, width=max(2, int(s * .12)))
            return
        super().icon(d, name, cx, cy, s, col, bgc)

    def empire_edge(self, img, cam, p, col=None):
        """Dotted empire border that draws round over p (0..1)."""
        if p <= 0:
            return
        xs, ys = cam(self.empire[:, 0], self.empire[:, 1])
        pts = list(zip(xs, ys)) + [(xs[0], ys[0])]
        dotted_line_draw(ImageDraw.Draw(img), pts, p, col or PINK, width=5, dash=14, gap=10, arrow=0)

    def crown_tile(self, img, x, y, t, t0, size=46, col=None, pulse=0.0):
        s = eob(p01(t, t0, 0.25), 1.7) * (1 + pulse)
        if s > 0.01:
            self.pop(img, self.tile9("crown", size, col or PINK, PAPER), x, y, s)

    def xmark(self, img, x, y, t, t0, r=26):
        s = eob(p01(t, t0, 0.25), 1.8)
        if s <= 0.01:
            return
        d = ImageDraw.Draw(img)
        rr = r * s
        for sx in (-1, 1):
            d.line([(x - rr, y - sx * rr), (x + rr, y + sx * rr)], fill=self.ACC, width=11)

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        cues = {
            0: {"nepali0": "Nepali", "born0": "born", "not0": "not", "kathmandu0": "Kathmandu", "remote": "remote",
                "valley0": "valley", "jumla0": "Jumla"},
            1: {"who": "Who", "spoke": "spoke", "first": "first"},
            2: {"khas": "Khas", "from2": "From", "twelfth": "twelfth", "century2": "century", "kings2": "kings",
                "ruled": "ruled", "sinja2": "Sinja", "jumla2": "Jumla"},
            3: {"peak": "peak", "empire3": "empire", "western": "western", "tibet": "Tibet", "to3": "to",
                "pokhara": "Pokhara"},
            4: {"thirteen4": "thirteen", "ripu": "Ripu", "malla4": "Malla", "carved4": "carved", "name": "name",
                "ashoka": "Ashoka", "pillar": "pillar", "lumbini": "Lumbini", "marched": "marched",
                "kathmandu4": "Kathmandu", "valley4": "valley"},
            5: {"oldest": "oldest", "writing": "writing", "carved5": "carved", "stone": "stone", "sinja5": "Sinja",
                "dullu": "Dullu"},
            6: {"fourteenth": "fourteenth", "empire6": "empire", "broke": "broke", "twentytwo": "twenty-two",
                "small": "small", "kingdoms": "kingdoms"},
            7: {"where": "where", "nepali7": "Nepali", "born7": "born", "karnali": "Karnali", "hills": "hills",
                "khas7": "Khas", "kings7": "kings"},
            8: {"next": "Next", "jayasthiti": "Jayasthiti", "caste": "caste", "code": "code", "follow": "Follow"},
        }
        for i, m in cues.items():
            for k, word in m.items():
                T[k] = w(i, word)
        T["end"] = T["follow"] - 0.05
        self.T = T
        sc = self.scenes
        self.ch1_t = sc[1][1] - 1.1
        self.ch2_t = sc[4][1] - 1.0
        self.ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", "The Khas", "KINGS OF THE KARNALI")

        def ch2(img, t, t0):
            self.s_chapter(img, t, t0, "02", "The language", "CARVED IN STONE")
            self.decode(img, (114, 1190), "SINJA · DULLU · 1357", t, t0 + 1.3, self.mono[30], self.HI, track=6,
                        cps=40)
        self.ch2 = ch2
        S = [
            (0.0, self.s_h_ripu),
            (0.3, self.s_h_map),
            (0.6, self.s_h_nigali),
            (0.9, self.s_h_sinja),
            (1.2, self.s_h_stamp),
            (1.5, self.s_title),
            (T["remote"] - 0.1, self.s_hook),
            (T["who"] - 0.1, self.s_q),
            (self.ch1_t, self.ch1),
            (T["khas"] - 0.1, self.s_khas),
            (T["kings2"] - 0.1, self.s_rule),
            (T["thirteen4"] - 0.1, self.s_ripu),
            (T["carved4"] - 0.1, self.s_pillar),
            (T["marched"] - 0.1, self.s_march),
            (self.ch2_t, self.ch2),
            (T["oldest"] - 0.1, self.s_stone),
            (T["sinja5"] - 0.1, self.s_sites),
            (T["where"] - 0.1, self.s_ask),
            (T["karnali"] - 0.1, self.s_answer),
            (T["next"] - 0.1, self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.shots = S
        self.no_caps = [self.ch1, self.ch2, self.s_endcard]
        self.big = [self.ch1_t, self.ch2_t, T["end"]]

    # ================= hook montage, 5 shots x 0.3 s =================
    def s_h_ripu(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.ACC)
        self.photo_pin(img, "ripu.jpg", 540, 800, 470, 640, t, t0 - 0.1, tilt=-3, focus=(0.5, 0.32), sat=0.8)
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_map(self, img, t, t0):
        cam = camera(170 * (1 + 0.4 * (t - t0)), *U(82.0, 29.6), oy=900)
        lay = self.paper_map(cam, [self.empire_fill(1.0)])
        self.sheet(img, lay)
        x, y = self.at(cam, *SINJA)
        self.ppin(img, x, y, t, t0 - 0.1, "crown", size=96, up=128, col=self.ACC)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_nigali(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        self.photo_pin(img, "nigali.jpg", 540, 800, 760, 507, t, t0 - 0.1, tilt=3, focus=(0.5, 0.5), sat=0.8)
        self.ep_strip(img, t, self.INK, self.ACC)

    def s_h_sinja(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.HI)
        self.photo_pin(img, "sinja_v.jpg", 540, 800, 700, 470, t, t0 - 0.1, tilt=-2, focus=(0.5, 0.55), sat=0.8)
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_stamp(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        self.big_word(img, "NEPALI", 540, 780, t, t0, size=260, col=self.DARK, font="D")
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_title(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 4.3))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 460), "19 MILLION NATIVE SPEAKERS TODAY", t, t0 + 0.45, self.mono[30], self.SEC,
                    track=4, anchor="m", cps=40)
        self.decode(lay, (540, 600), "THE NEPALI LANGUAGE", t, t0 + 0.05, self.A(100), self.INK, track=4,
                    anchor="m", cps=30)
        self.paint_stroke(lay, 150, 660, 780, 230, p01(t, T["born0"] - 0.35, 0.3), col=self.HI, seed=9)
        self.big_word(lay, "WAS BORN", 540, 775, t, T["born0"] - 0.1, size=190, col=self.DARK)
        self.decode(lay, (540, 990), "NOT IN", t, T["not0"] - 0.1, self.mono[48], self.SEC, track=8, anchor="m",
                    cps=30)
        self.big_word(lay, "KATHMANDU", 540, 1110, t, T["kathmandu0"] - 0.1, size=150, col=self.INK)
        u = p01(t, T["kathmandu0"] + 0.35, 0.25)
        if u > 0:
            ImageDraw.Draw(lay).line([(170, 1112), (170 + 740 * ease(u), 1100)], fill=self.ACC, width=18)
        self.zoom_layer(img, lay, z)
        self.snaps(img, t, [(T["kathmandu0"] + 0.4, 1.05)], 540, 900)

    # ================= scene 0: hook map, the far west =================
    def s_hook(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 160, 84.2, 28.3), (t0, 140, 84.2, 28.35, 0.5),
                           (T["valley0"] - 0.1, 520, 82.1, 29.25, 1.0),
                           (T["jumla0"] + 0.5, 580, 82.1, 29.25, 1.4)], oy=900, drift=0.012)
        near = cam.scale > 300
        fills = []
        if t >= T["valley0"] - 0.1:
            fills.append(self.ink_spread([self.sinja_blob], SINJA, p01(t, T["valley0"] - 0.1, 1.2), self.HI,
                                         a=0.5, seed=4))
        lay = self.paper_map(cam, fills)
        self.sheet(img, lay)
        self.hills(img, cam, (82.1, 29.25), "hills_hook", n=90, rx=0.6, ry=0.45, seed=6)
        d = ImageDraw.Draw(img)
        kx, ky = self.at(cam, *KTM)
        if not near:
            d.ellipse([kx - 11, ky - 11, kx + 11, ky + 11], fill=PINK)
            self.xmark(img, kx, ky, t, t0 + 0.05)
            self.decode(img, (kx, ky + 50), "KATHMANDU", t, t0 + 0.05, self.mono[28], PINK, track=4, anchor="m",
                        cps=40)
            self.mname(img, cam, "NEPAL", 83.6, 28.0, t, t0 + 0.1, 30)
        jx, jy = self.at(cam, *JUMLA)
        sx, sy = self.at(cam, *SINJA)
        self.black_box(img, 540, 470, "A REMOTE VALLEY", t, t0, size=72, bg=self.HI, fg=PINK)
        if near:
            d.ellipse([jx - 10, jy - 10, jx + 10, jy + 10], fill=PINK)
            self.decode(img, (jx + 30, jy + 6), "JUMLA", t, T["jumla0"] - 0.1, self.mono[30], PINK, track=4, cps=40)
            self.ring(img, sx, sy, t, T["valley0"], col=self.HI, r1=130)
            self.ring(img, sx, sy, t, T["jumla0"] + 0.8, col=self.HI, r1=150)
            self.black_box(img, 540, 1250, "SINJA VALLEY, JUMLA", t, T["jumla0"] - 0.1, size=64)
            self.decode(img, (540, 1340), "KARNALI PROVINCE, FAR WEST NEPAL", t, T["jumla0"] + 1.0, self.mono[26],
                        PINK, track=3, anchor="m", cps=50)

    # ================= scene 1: the question =================
    def s_q(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 1.6))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 680, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.big_word(lay, "WHO SPOKE", 540, 1100, t, T["spoke"] - 0.12, size=140, col=self.DARK)
        self.decode(lay, (540, 1250), "IT FIRST?", t, T["first"] - 0.1, self.A(100), PAPER, track=4, anchor="m",
                    cps=30)
        self.zoom_layer(img, lay, z)

    # ================= scene 2a: the Khas =================
    def s_khas(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        self.big_word(img, "THE KHAS", 540, 470, t, t0, size=170, col=self.INK)
        for k, (x, y, s) in enumerate(((300, 860, 230), (540, 820, 290), (780, 860, 230))):
            self.person(img, x, y, t, t0 + 0.15 + 0.08 * (1, 0, 2)[k], size=s, col=self.INK, crown=k == 1)
        self.frame_box(img, (150, 600, 930, 1020), t, t0 + 0.45, col=self.ACC)
        self.decode(img, (540, 1110), "FROM ABOUT", t, T["from2"] - 0.1, self.mono[40], self.SEC, track=8,
                    anchor="m", cps=40)
        if t < T["century2"] + 0.4:
            self.year_stamp(img, "1100s", 540, 1235, t, T["twelfth"] - 0.1, size=140, fill=self.ACC)
        else:
            self.year_stamp(img, "1300s", 540, 1235, t, T["century2"] + 0.4, prev="1100s", size=140, fill=self.ACC)
            self.decode(img, (540, 1345), "TO THE 1300s", t, T["century2"] + 0.5, self.mono[30], self.SEC, track=4,
                        anchor="m", cps=40)
        self.snaps(img, t, [(T["khas"] + 0.85, 1.03), (T["twelfth"] - 0.05, 1.055), (T["century2"] + 0.9, 1.08)],
                   540, 880)

    # ================= scenes 2b-3: act 1 hero map, Sinja -> the empire =================
    def s_rule(self, img, t, t0):
        T = self.T
        mid = ((SINJA[0] + JUMLA[0]) / 2, (SINJA[1] + JUMLA[1]) / 2 - 0.04)
        cam = self.rig(t, [(t0, 700, SINJA[0], SINJA[1] - 0.05), (t0, 900, SINJA[0], SINJA[1] - 0.05, 0.6),
                           (T["sinja2"] - 0.1, 1150, SINJA[0], SINJA[1] - 0.05, 0.6),
                           (T["jumla2"] - 0.1, 980, mid[0], mid[1], 0.7),
                           (T["jumla2"] + 0.45, 1020, mid[0], mid[1], 1.4),
                           (T["peak"] - 0.1, 205, 81.9, 29.9, 1.0),
                           (T["western"] - 0.1, 250, 80.8, 30.6, 0.8),
                           (T["to3"] - 0.1, 240, 82.6, 29.5, 0.9),
                           (T["pokhara"] + 0.5, 212, 81.8, 29.8, 1.4)], oy=900, drift=0.01)
        wide = t >= T["peak"] - 0.1
        fills = []
        if not wide and t >= T["ruled"] - 0.1:
            fills.append(self.ink_spread([self.sinja_blob], SINJA, p01(t, T["ruled"] - 0.1, 1.0), self.ACC, a=0.4,
                                         seed=4))
        if wide:
            fills.append(self.ink_spread([self.sinja_blob], SINJA, 1.0, self.ACC, a=0.4, seed=4))
            f = self.empire_fill(p01(t, T["empire3"] - 0.2, 1.8))
            if f:
                fills.append(f)
        lay = self.paper_map(cam, fills)
        self.sheet(img, lay)
        self.hills(img, cam, SINJA, "hills_sinja", n=120, rx=0.32, ry=0.24, seed=7)
        d = ImageDraw.Draw(img)
        sx, sy = self.at(cam, *SINJA)
        jx, jy = self.at(cam, *JUMLA)
        if not wide:
            self.decode(img, (540, 430), "THE KHAS KINGS", t, t0 + 0.02, self.A(80), PINK, track=4, anchor="m",
                        cps=40)
            self.ppin(img, sx, sy, t, t0 - 0.05, "crown", size=104, up=140, col=self.ACC)
            self.ring(img, sx, sy, t, t0 + 0.1, r1=130)
            if t >= T["sinja2"] - 0.1:
                self.frame_box(img, (sx - 120, sy - 220, sx + 120, sy + 50), t, T["sinja2"] - 0.1)
                self.black_box(img, 540, 540, "RULED FROM SINJA", t, T["sinja2"] - 0.1, size=64, bg=self.ACC,
                               fg=PINK)
                self.photo_pin(img, "sinja_v.jpg", 540, 1170, 520, 300, t, T["sinja2"] + 0.25, tilt=-2,
                               focus=(0.5, 0.55), sat=0.7)
                self.credit(img, "sinja_v.jpg", t, T["sinja2"] + 0.25)
            if t >= T["jumla2"] - 0.2:
                d.ellipse([jx - 11, jy - 11, jx + 11, jy + 11], fill=PINK)
                self.black_box(img, jx + 20, jy + 50, "NEAR JUMLA", t, T["jumla2"] - 0.1, size=44, anchor="l")
        else:
            self.crest(img, cam, t, T["peak"] + 0.1, step=0.03, size=0.7)
            self.empire_edge(img, cam, ease_in_out(p01(t, T["empire3"] + 0.5, 1.6)))
            d.ellipse([sx - 11, sy - 11, sx + 11, sy + 11], fill=self.ACC, outline=PINK, width=4)
            self.decode(img, (sx, sy + 40), "SINJA", t, T["peak"], self.mono[26], PINK, track=3, anchor="m", cps=40)
            self.mname(img, cam, "NEPAL", 83.3, 28.55, t, T["peak"] + 0.2, 30)
            self.mname(img, cam, "TIBET", 82.7, 30.95, t, T["peak"] + 0.3, 30)
            if t < T["pokhara"] + 0.95:
                self.black_box(img, 540, 430, "AT ITS PEAK", t, T["peak"] - 0.1, size=64)
            if t >= T["tibet"] - 0.15:
                for k, (pl, nm) in enumerate(((GUGE, "GUGE"), (PURANG, "PURANG"))):
                    x, y = self.at(cam, *pl)
                    self.ppin(img, x, y, t, T["tibet"] - 0.15 + k * 0.12, "crown", size=64, up=88, col=self.ACC)
                    self.decode(img, (x, y + 36), nm, t, T["tibet"] + k * 0.12, self.mono[26], PINK, track=3,
                                anchor="m", cps=40)
                self.black_box(img, 540, 1250, "WESTERN TIBET", t, T["tibet"] - 0.1, size=60, bg=self.ACC, fg=PINK)
            if t >= T["pokhara"] - 0.15:
                x, y = self.at(cam, *KASKI)
                self.ppin(img, x, y, t, T["pokhara"] - 0.15, "crown", size=64, up=88, col=self.ACC)
                self.decode(img, (x, y + 36), "KASKIKOT", t, T["pokhara"], self.mono[26], PINK, track=3,
                            anchor="m", cps=40)
                self.black_box(img, 540, 1340, "TO NEAR POKHARA", t, T["pokhara"] - 0.1, size=60, bg=PINK, fg=PAPER)
            self.year_stamp(img, "1350s", 540, 440, t, T["pokhara"] + 0.95, size=120, fill=PINK)
            self.decode(img, (540, 1418), "BORDERS APPROXIMATE", t, T["empire3"] + 0.6, self.mono[22], FADED,
                        track=3, anchor="m", cps=50)

    # ================= scene 4: Ripu Malla, 1312 =================
    def s_ripu(self, img, t, t0):
        T = self.T
        self.archival_still(img, "ripu.jpg", t, t0, focus=(0.5, 0.2), z0=1.0, z1=1.12,
                            dur=max(1.0, T["carved4"] - t0), sat=0.8, pan=(0, -20))
        self.year_stamp(img, "1312", 540, 1095, t, t0 + 0.02, size=150, fill=PINK)
        self.black_box(img, 540, 1250, "KING RIPU MALLA", t, T["ripu"] - 0.1, size=86, bg=self.ACC, fg=PINK)
        self.decode(img, (540, 1350), "PAINTED IN HIS OWN TIME", t, T["malla4"] + 0.3, self.mono[28], PAPER,
                    track=3, anchor="m", cps=50)
        self.credit(img, "ripu.jpg", t, t0)

    def s_pillar(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 1)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 420), "HE CARVED HIS NAME", t, t0 + 0.02, self.A(84), PINK, track=4, anchor="m",
                    cps=40)
        self.photo_pin(lay, "nigali.jpg", 540, 790, 820, 547, t, t0, tilt=-2, focus=(0.5, 0.5), sat=0.75)
        self.frame_box(lay, (170, 830, 910, 1030), t, T["name"] - 0.1, col=self.HI)
        self.black_box(lay, 540, 1150, "ON AN ASHOKA PILLAR", t, T["ashoka"] - 0.1, size=68, bg=PINK, fg=PAPER)
        self.decode(lay, (540, 1250), "NIGALI SAGAR, NEAR LUMBINI", t, T["lumbini"] - 0.1, self.mono[34], PINK,
                    track=3, anchor="m", cps=40)
        self.decode(lay, (540, 1320), "DATED SHAKA 1234 = 1312 AD", t, T["lumbini"] + 0.45, self.mono[28], self.HI,
                    track=3, anchor="m", cps=50)
        img.alpha_composite(lay)
        self.snaps(img, t, [(T["name"] + 0.25, 1.04), (T["lumbini"] + 0.55, 1.08)], 540, 880)
        self.credit(img, "nigali.jpg", t, t0)

    def s_march(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 280, 83.4, 28.6), (t0, 235, 83.6, 28.5, 0.6),
                           (T["kathmandu4"] - 0.1, 268, 83.9, 28.4, 0.8),
                           (T["valley4"] + 0.4, 280, 83.95, 28.4, 1.4)], oy=900, drift=0.01)
        fills = [self.empire_fill(1.0, a=0.22)]
        if t >= T["kathmandu4"] - 0.1:
            fills.append(self.ink_spread([self.valley], KTM, p01(t, T["kathmandu4"] - 0.1, 0.9), self.ACC, a=0.5,
                                         seed=3))
        lay = self.paper_map(cam, fills)
        self.sheet(img, lay)
        d = ImageDraw.Draw(img)
        sx, sy = self.at(cam, *SINJA)
        kx, ky = self.at(cam, *KTM)
        d.ellipse([sx - 11, sy - 11, sx + 11, sy + 11], fill=self.ACC, outline=PINK, width=4)
        self.decode(img, (sx, sy - 34), "SINJA", t, t0, self.mono[26], PINK, track=3, anchor="m", cps=40)
        d.ellipse([kx - 11, ky - 11, kx + 11, ky + 11], fill=PINK)
        self.sweep_arrow(img, (sx + 10, sy + 10), (kx - 10, ky - 6), p01(t, t0 + 0.05, 0.9), bend=-0.22, width=14,
                         head=46)
        self.mname(img, cam, "NEPAL", 83.6, 28.0, t, t0 + 0.15, 30)
        self.year_stamp(img, "1312", 540, 460, t, t0 + 0.02, size=140, fill=PINK)
        self.ppin(img, kx, ky, t, T["kathmandu4"] - 0.15, "crown", size=88, up=118, col=self.ACC)
        self.black_box(img, 540, 1250, "INTO THE KATHMANDU VALLEY", t, T["valley4"] - 0.1, size=60, bg=self.ACC,
                       fg=PINK)
        self.decode(img, (540, 1340), "HE PRAYED AT SWAYAMBHU AND PASHUPATI", t, T["valley4"] + 0.35, self.mono[24],
                    PINK, track=2, anchor="m", cps=60)

    # ================= scene 5a: carved in stone =================
    def s_stone(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 420), "SOME OF THE OLDEST", t, t0 + 0.02, self.mono[40], self.SEC, track=6,
                    anchor="m", cps=40)
        self.paint_stroke(lay, 130, 470, 820, 140, p01(t, T["writing"] - 0.4, 0.3), col=self.HI, seed=12)
        self.big_word(lay, "NEPALI WRITING", 540, 540, t, T["writing"] - 0.12, size=120, col=self.INK)
        self.slab(lay, 540, 920, 440, 560, t, t0 + 0.05, p01(t, T["carved5"] - 0.15, 1.1))
        self.stamp_box(lay, "CARVED IN STONE", 540, 1300, t, T["stone"] - 0.12, col=self.INK, size=76, rot=-4)
        img.alpha_composite(lay)
        self.snaps(img, t, [(T["stone"] + 0.3, 1.05)], 540, 900)

    # ================= scenes 5b-6: act 2 hero map, Sinja + Dullu -> 22 kingdoms =================
    def s_sites(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 650, SINJA[0], SINJA[1] - 0.06), (t0, 850, SINJA[0], SINJA[1] - 0.06, 0.6),
                           (T["dullu"] - 0.1, 850, DULLU[0], DULLU[1] - 0.06, 0.8),
                           (T["dullu"] + 0.5, 900, DULLU[0], DULLU[1] - 0.06, 1.2),
                           (T["fourteenth"] - 0.1, 250, 82.0, 29.3, 1.0),
                           (T["empire6"] - 0.1, 275, 82.0, 29.25, 0.6),
                           (T["broke"] - 0.1, 278, 82.0, 29.6, 0.6),
                           (T["kingdoms"] + 0.45, 288, 82.0, 29.6, 1.0),
                           (T["kingdoms"] + 1.6, 298, 82.05, 29.6, 1.2)], oy=900, drift=0.012)
        wide = t >= T["fourteenth"] - 0.1
        tb = T["broke"] - 0.12
        fills = []
        if wide:
            fade = ease(p01(t, tb, 0.5))
            fills.append(self.empire_fill(1.0, a=0.38 - 0.24 * fade))
            if t >= tb:
                fills.append(self.shards(p01(t, tb, 0.7), 4 + 6 * ease(p01(t, tb + 0.3, 0.6))))
        lay = self.paper_map(cam, fills)
        self.sheet(img, lay)
        self.hills(img, cam, (81.8, 29.15), "hills_sd", n=160, rx=0.55, ry=0.45, seed=8)
        d = ImageDraw.Draw(img)
        sx, sy = self.at(cam, *SINJA)
        ux, uy = self.at(cam, *DULLU)
        if not wide:
            box_s = (sx - 120, sy - 220, sx + 120, sy + 50)
            box_d = (ux - 120, uy - 220, ux + 120, uy + 50)
            self.ppin(img, sx, sy, t, t0 - 0.05, "stele", size=100, up=136, col=self.HI)
            self.ring(img, sx, sy, t, t0 + 0.1, col=self.HI, r1=130)
            self.ppin(img, ux, uy, t, T["dullu"] - 0.3, "stele", size=100, up=136, col=self.HI)
            if t < T["dullu"] - 0.1:
                self.frame_box(img, box_s, t, t0 + 0.05, col=self.HI)
                self.black_box(img, 540, 1250, "SINJA: WRITING ON THE CLIFFS", t, t0 + 0.05, size=56, bg=self.HI,
                               fg=PINK)
                self.decode(img, (540, 470), "IN THE KHAS CAPITAL", t, t0 + 0.2, self.mono[30], PINK, track=4,
                            anchor="m", cps=40)
            else:
                self.frame_box(img, box_d, t, T["dullu"] - 0.1, prev=box_s, col=self.HI)
                self.ring(img, ux, uy, t, T["dullu"], col=self.HI, r1=130)
                self.black_box(img, 540, 1250, "DULLU PILLAR · 1357", t, T["dullu"] - 0.1, size=64, bg=self.HI,
                               fg=PINK)
                self.decode(img, (540, 1340), "INSCRIBED FOR KING PRITHVI MALLA", t, T["dullu"] + 0.4,
                            self.mono[26], PINK, track=2, anchor="m", cps=50)
                self.decode(img, (540, 470), "THE KHAS WINTER CAPITAL", t, T["dullu"] + 0.2, self.mono[30], PINK,
                            track=4, anchor="m", cps=40)
                self.year_stamp(img, "1357", 540, 1110, t, T["dullu"] + 0.9, size=110, fill=self.HI)
                self.ring(img, ux, uy, t, T["dullu"] + 1.5, col=self.HI, n=1, r1=170, dur=0.7)
        else:
            if t < tb + 0.3:
                self.empire_edge(img, cam, 1.0)
            self.decode(img, (540, 1418), "BORDERS APPROXIMATE", t, T["fourteenth"] + 0.3, self.mono[22], FADED,
                        track=3, anchor="m", cps=50)
            self.mname(img, cam, "NEPAL", 83.6, 28.0, t, T["fourteenth"] + 0.2, 30)
            self.mname(img, cam, "TIBET", 80.4, 30.75, t, T["fourteenth"] + 0.3, 30)
            if t < T["twentytwo"] - 0.15:
                self.black_box(img, 540, 400, "AFTER THE 1300s", t, T["fourteenth"] - 0.1, size=64)
            else:
                tw = T["kingdoms"] + 0.6
                order = sorted(range(22), key=lambda k: self.seeds[k][0])
                for k, p in enumerate(self.seeds):
                    x, y = self.at(cam, *p)
                    w = p01(t, tw + 0.06 * order.index(k), 0.35)
                    self.crown_tile(img, x, y, t, T["twentytwo"] - 0.15 + k * 0.025, size=44,
                                    pulse=0.3 * np.sin(np.pi * w))
                for k in range(4):
                    x, y = self.at(cam, *self.seeds[(k * 5) % 22])
                    self.ring(img, x, y, t, T["kingdoms"] + 0.8 + k * 0.45, col=self.ACC, n=1, r1=70, dur=0.6)
                tc = T["twentytwo"] - 0.12
                u = ease_in_out(p01(t, tc, 0.5))
                n = int(round(22 * u))
                s = 1.0 + 0.18 * (1 - eob(p01(t, tc + 0.5, 4 / FPS), 1.8)) if u >= 1 else 1.0
                self.counter(img, str(n), 540, 380, 150, PINK, s)
                self.black_box(img, 540, 530, "SMALL KINGDOMS", t, T["small"] - 0.1, size=56, bg=self.ACC, fg=PINK)
                self.decode(img, (540, 605),"THE BAISE RAJYA: 'THE 22 KINGDOMS'", t, T["kingdoms"] - 0.05,
                            self.mono[26], PINK, track=2, anchor="m", cps=50)
            if t < T["small"] - 0.1:
                self.stamp_box(img, "BROKE APART", 540, 1250, t, tb, col=self.ACC, size=70, rot=-5)

    # ================= scene 7: the answer =================
    def s_ask(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 2.4))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 680, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.decode(lay, (540, 1110), "WHERE WAS", t, t0 + 0.02, self.A(110), self.DARK, track=6, anchor="m", cps=30)
        self.big_word(lay, "NEPALI BORN?", 540, 1260, t, T["nepali7"] - 0.1, size=140, col=PAPER)
        self.zoom_layer(img, lay, z)
        self.snaps(img, t, [(T["born7"] + 0.5, 1.04)], 540, 900)

    def s_answer(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 330, 82.0, 29.3), (t0, 400, 81.85, 29.35, 0.7),
                           (T["khas7"] - 0.15, 470, 81.95, 29.3, 0.8),
                           (T["kings7"] + 0.45, 490, 81.95, 29.3, 1.4)], oy=880, drift=0.01)
        fills = [self.ink_spread([self.basin], SINJA, p01(t, t0 + 0.1, 1.3), self.HI, a=0.32, seed=5)]
        lay = self.paper_map(cam, fills)
        self.sheet(img, lay)
        self.hills(img, cam, (81.8, 29.3), "hills_ans", n=150, rx=0.8, ry=0.7, seed=9)
        self.river(img, cam, KARNALI, p01(t, t0, 1.3), col=(70, 110, 130), width=12)
        self.mname(img, cam, "KARNALI RIVER", 81.2, 29.55, t, t0 + 0.6, 26)
        sx, sy = self.at(cam, *SINJA)
        self.black_box(img, 540, 430, "THE KARNALI HILLS", t, T["hills"] - 0.12, size=72, bg=self.HI, fg=PINK)
        self.ppin(img, sx, sy, t, T["khas7"] - 0.2, "crown", size=96, up=128, col=self.ACC)
        self.ring(img, sx, sy, t, T["kings7"] + 0.9, col=self.HI, r1=150)
        self.photo_pin(img, "narakot.jpg", 850, 650, 340, 210, t, T["hills"] + 0.15, tilt=3, focus=(0.5, 0.5),
                       sat=0.7)
        self.credit(img, "narakot.jpg", t, T["hills"] + 0.15)
        self.black_box(img, 540, 1250, "UNDER THE KHAS KINGS", t, T["khas7"] - 0.15, size=66, bg=self.ACC, fg=PINK)
        self.decode(img, (540, 1340), "SINJA, JUMLA · BIRTHPLACE OF NEPALI", t, T["kings7"] + 0.6, self.mono[26],
                    PINK, track=2, anchor="m", cps=50)

    # ================= outro =================
    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 470), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8, anchor="m")
        cam = camera(112, *U(84.2, 28.3), oy=1080)
        m = self._mask(cam, self.geo["Nepal"])
        a = ease(p01(t, t0 + 0.1, 0.5))
        img.paste(Image.new("RGBA", (W, H), lerp(self.DARK, self.LAND, 0.6 * a) + (255,)), (0, 0), m)
        u = ease_in_out(p01(t, T["jayasthiti"] - 0.2, 0.8))
        kx, ky = self.at(cam, *KTM)
        if u > 0:
            r = Image.new("L", (W, H), 0)
            R = 20 + 90 * u
            ImageDraw.Draw(r).ellipse([kx - R, ky - R * 0.8, kx + R, ky + R * 0.8], fill=255)
            img.paste(Image.new("RGBA", (W, H), self.ACC + (255,)), (0, 0), ImageChops.multiply(m, r))
        self.ppin(img, kx, ky, t, T["jayasthiti"] + 0.3, "crown", size=90, up=124, col=PINK)
        self.typed(img, 540, 630, ["JAYASTHITI MALLA'S"], t, T["jayasthiti"] - 0.25, self.A(100), fill=self.INK,
                   cps=30, anchor="m", cursor=False)
        self.big_word(img, "CASTE CODE", 540, 760, t, T["caste"] - 0.1, size=140, col=self.ACC)
        self.decode(img, (540, 1380), "KATHMANDU VALLEY · 1380s", t, T["code"] + 0.2, self.mono[30], self.SEC,
                    track=4, anchor="m", cps=40)
        self.snaps(img, t, [(T["caste"] + 0.4, 1.04), (T["code"] + 0.6, 1.07)], 540, 900)
