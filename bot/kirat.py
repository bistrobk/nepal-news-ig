"""Paper-map look for ep4 (h04-kirat), "look": "kirat" in the script JSON.

Reuses the ep3 paper-map kit (bot/ashoka.py). New in ep4:
- every map overlay (labels, boxes, stamps) is placed from cam(*U(lon, lat)), so it rides the camera;
- era stamps sit on the map above the valley (map-anchored, upper third);
- no fake script: manuscripts are drawn as plain ruled palm leaves, oral memory as sound waves.
"""
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from bot.ashoka import PAPER, PINK, FADED, SHEET, AshokaExplainer, eob
from bot.explainer import W, H, FPS, camera, dotted_line_draw, ease_in_out, ease_out_back, typewriter_decode, wordmark
from bot.motion import U, lerp, p01
from bot.reel import clamp, ease
from bot.render import font

KTM = (85.33, 27.70)
OLIVE = (122, 140, 78)     # cowherds
UMBER = (150, 104, 62)     # buffalo herders
PEOPLE = [  # name, lon, lat, label above (1) or below (-1)
    ("SUNUWAR", 86.15, 27.45, 1),
    ("RAI", 86.75, 27.20, -1),
    ("YAKKHA", 87.30, 27.15, 1),
    ("LIMBU", 87.85, 27.30, -1),
]


def blob(cx, cy, rx, ry, seed=4, n=90):
    """Irregular closed ring in lon/lat around (cx, cy)."""
    r = np.random.default_rng(seed)
    ph = r.uniform(0, 2 * np.pi, 3)
    th = np.linspace(0, 2 * np.pi, n, endpoint=False)
    k = 1 + 0.10 * np.sin(3 * th + ph[0]) + 0.06 * np.sin(5 * th + ph[1]) + 0.03 * np.sin(8 * th + ph[2])
    return np.array([U(cx + rx * k[i] * np.cos(th[i]), cy + ry * k[i] * np.sin(th[i])) for i in range(n)])


class KiratExplainer(AshokaExplainer):
    def __init__(self, script, scenes, caps, end, spoken=None):
        super().__init__(script, scenes, caps, end, spoken)
        self.valley = blob(KTM[0], KTM[1], 0.17, 0.12)
        for sz in (36, 40):
            self.mono[sz] = font("DejaVuSansMono.ttf", sz, None)

    # ---------- small helpers ----------
    def at(self, cam, lon, lat):
        return cam(*U(lon, lat))

    def east_fill(self, p, col, a=0.6, lon0=86.0):
        """Ink that spreads over eastern Nepal (Nepal mask, east of lon0, soft edge)."""
        def f(lay, cam, land):
            if p <= 0:
                return
            m = self._mask(cam, self.geo["Nepal"])
            x0 = cam(*U(lon0, 27))[0]
            r = Image.new("L", (W, H), 0)
            ImageDraw.Draw(r).polygon([(x0 + 60, 0), (W * 3, 0), (W * 3, H), (x0 - 60, H)], fill=255)
            r = r.filter(ImageFilter.GaussianBlur(max(6, cam.scale / 6)))
            m = ImageChops.multiply(m, r)
            cx, cy = cam(*U(87.2, 27.3))
            R = 20 + 900 * ease(p) * cam.scale / 150
            rg = np.random.default_rng(8)
            ph, amp = rg.uniform(0, 2 * np.pi, 6), rg.uniform(0.03, 0.09, 6)
            th = np.linspace(0, 2 * np.pi, 200, endpoint=False)
            rad = R * (1 + sum(amp[k] * np.sin((k + 2) * th + ph[k] + p * 2) for k in range(6)))
            c = Image.new("L", (W, H), 0)
            ImageDraw.Draw(c).polygon(list(zip((cx + rad * np.cos(th)).tolist(), (cy + rad * np.sin(th)).tolist())),
                                      fill=255)
            self.tint(lay, ImageChops.multiply(m, c.filter(ImageFilter.GaussianBlur(3))), col, a)
        return f

    def terrain(self, img, cam):
        """Map-locked hill hachures around the valley rim and the Bagmati river (fills the empty paper)."""
        if cam.scale < 380:
            return
        if "hills" not in self.cache:
            r = np.random.default_rng(31)
            pts = []
            while len(pts) < 160:
                th, k = r.uniform(0, 2 * np.pi), r.uniform(1.3, 3.2)
                lon, lat = KTM[0] + 0.17 * k * np.cos(th), KTM[1] + 0.12 * k * np.sin(th)
                if abs(lon - 85.36) < 0.03 and lat < KTM[1] - 0.1:
                    continue  # gap where the river leaves the valley
                pts.append((lon, lat, r.uniform(0.7, 1.3)))
            self.cache["hills"] = pts
        d = ImageDraw.Draw(img)
        sc = cam.scale / 1000
        a = clamp((cam.scale - 380) / 150)
        col = lerp(PAPER, FADED, 0.75 * a)
        for lon, lat, k in self.cache["hills"]:
            x, y = self.at(cam, lon, lat)
            if -40 < x < W + 40 and 250 < y < H - 120:
                h = 16 * sc * k
                d.line([(x - h * 1.3, y + h * 0.5), (x, y - h * 0.6), (x + h * 1.3, y + h * 0.5)], fill=col,
                       width=max(2, int(3 * sc)))
        riv = [(85.43, 27.82), (85.40, 27.76), (85.36, 27.71), (85.33, 27.66), (85.30, 27.60), (85.27, 27.52),
               (85.24, 27.42)]
        pts = [self.at(cam, *q) for q in riv]
        d.line(pts, fill=lerp(PAPER, (92, 118, 128), 0.8 * a), width=max(2, int(6 * sc)), joint="curve")

    def valley_ink(self, lay, cam, p, col, a=0.7, centre=KTM, seed=3):
        self.ink_spread([self.valley], centre, p, col, a, seed)(lay, cam, Image.new("L", (W, H), 255))

    def leaf(self, w=760, h=150, lines=4):
        """Palm-leaf manuscript: tan strip, rounded ends, two string holes, plain ruled lines (no script)."""
        key = ("leaf", w, h, lines)
        if key in self.cache:
            return self.cache[key]
        light = self.paper_texture()[0]
        S = 2
        lay = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        m = Image.new("L", (w * S, h * S), 0)
        ImageDraw.Draw(m).rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=h * S // 3, fill=255)
        tex = ImageChops.multiply(light.crop((100, 600, 100 + w, 600 + h)).resize((w * S, h * S)),
                                  Image.new("RGB", (w * S, h * S), (214, 178, 118)))
        lay.paste(tex.convert("RGBA"), (0, 0), m)
        d = ImageDraw.Draw(lay)
        for k in range(lines):
            y = (h * 0.24 + k * h * 0.52 / max(1, lines - 1)) * S
            d.line([(w * 0.08 * S, y), (w * 0.92 * S, y)], fill=(150, 112, 66, 255), width=3 * S)
        for hx in (0.3, 0.7):
            d.ellipse([w * hx * S - 9 * S, h / 2 * S - 9 * S, w * hx * S + 9 * S, h / 2 * S + 9 * S], fill=PINK)
        d.rounded_rectangle([0, 0, w * S - 1, h * S - 1], radius=h * S // 3, outline=(120, 86, 48, 255), width=3 * S)
        lay = lay.resize((w, h), Image.LANCZOS)
        self.cache[key] = lay
        return lay

    def head(self, size, col):
        key = ("head", size, col)
        if key not in self.cache:
            S = size * 2
            lay = Image.new("RGBA", (S, int(S * 1.3)), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            d.ellipse([S * .3, S * .05, S * .7, S * .45], fill=col)
            d.chord([S * .08, S * .5, S * .92, S * 1.5], 180, 360, fill=col)
            self.cache[key] = lay.resize((size, int(size * 1.3)), Image.LANCZOS)
        return self.cache[key]

    def tablet(self, d, cx, cy, w, h, p, col, width=5):
        """Dotted outline of an empty stone tablet (rounded top)."""
        x0, x1, y0, y1 = cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2
        arc = [(cx + w / 2 * np.cos(a), y0 + w / 2 - w / 2 * np.sin(a)) for a in np.linspace(0, np.pi, 24)]
        pts = [(x1, y1), (x1, y0 + w / 2)] + arc + [(x0, y0 + w / 2), (x0, y1), (x1, y1)]
        dotted_line_draw(d, pts, p, col, width=width, dash=14, gap=10, arrow=0)

    def stamp(self, img, cam, text, lon, lat, dy, t, t0, prev=None, size=170, fill=PINK):
        """Era stamp anchored to a map point (rides the camera)."""
        x, y = self.at(cam, lon, lat)
        self.year_stamp(img, text, x, y + dy, t, t0, prev=prev, size=size, fill=fill)

    def crowns(self, img, cx, cy, t, t0, n=3, size=180, gap=230, kind="tile"):
        for k in range(n):
            s = eob(p01(t, t0 + 0.07 * k, 0.25), 1.7)
            if s > 0.01:
                self.pop(img, self.tile("crown", "diamond" if k == n // 2 else kind, size),
                         cx + (k - (n - 1) / 2) * gap, cy, s)

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        for k, word in {"who0": "Who", "ruled0": "ruled", "kathmandu": "Kathmandu", "valley0": "valley",
                        "before0": "before", "king0": "king", "wrote": "wrote", "stone0": "stone", "the1": "The",
                        "old": "old", "chronicles0": "chronicles", "one": "one", "answer0": "answer"}.items():
            T[k] = w(0, word)
        T["kirat0"] = w(0, "Kirat")
        for k, word in {"our": "Our", "main": "main", "source": "source", "gopalaraja": "Gopalaraja",
                        "vamshavali": "Vamshavali", "written": "written", "fourteenth": "fourteenth",
                        "century": "century", "long": "long", "after1": "after", "lived": "lived"}.items():
            T[k] = w(1, word)
        for k, word in {"it2": "It", "herder": "herder", "ruled2": "ruled", "first2": "first",
                        "cowherds": "cowherds", "buffalo": "buffalo", "kirats2": "Kirats", "took": "took"}.items():
            T[k] = w(2, word)
        for k, word in {"legend3": "Legend", "kirat3": "Kirat", "yalambar": "Yalambar", "after3": "After",
                        "thirty": "thirty", "kings3": "kings", "but3": "But", "agree": "agree", "dates": "dates"}.items():
            T[k] = w(3, word)
        T["lists2"] = w(3, "lists", 1)
        for k, word in {"no4": "No", "inscription": "inscription", "found": "found", "so4": "So",
                        "exactly": "exactly", "when": "when"}.items():
            T[k] = w(4, word)
        for k, word in {"but5": "But", "legend5": "legend", "kiranti": "Kiranti", "eastern": "eastern",
                        "hills": "hills", "today": "today", "rai": "Rai", "limbu": "Limbu", "yakkha": "Yakkha",
                        "sunuwar": "Sunuwar"}.items():
            T[k] = w(5, word)
        for k, word in {"they6": "They", "oral": "oral", "mundhum": "Mundhum", "passed": "passed",
                        "memory": "memory"}.items():
            T[k] = w(6, word)
        for k, word in {"in7": "In", "valley7": "valley", "licchavis": "Licchavis", "next7": "next",
                        "under7": "Under", "carve": "carve", "dated": "dated", "stones": "stones"}.items():
            T[k] = w(7, word)
        for k, word in {"so8": "So", "before8": "before", "kirat8": "Kirat", "chronicles8": "chronicles",
                        "remember": "remember"}.items():
            T[k] = w(8, word)
        for k, word in {"next": "Next", "manadeva": "Manadeva's", "follow": "Follow", "more": "more"}.items():
            T[k] = w(9, word)
        T["end"] = T["follow"] - 0.05
        self.T = T
        self.ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", "The chronicle", "WHAT THE OLD TEXTS SAY")
        self.ch2 = lambda img, t, t0: self.s_chapter(img, t, t0, "02", "Today", "THE KIRANTI PEOPLES")
        S = [
            (0.0, self.s_h_q),
            (0.2, self.s_h_map),
            (0.4, self.s_h_list),
            (0.6, self.s_h_hills),
            (0.8, self.s_h_legend),
            (1.0, self.s_title),
            (T["kathmandu"] - 0.1, self.s_open),
            (T["chronicles0"] - 0.15, self.s_leaf0),
            (T["kirat0"] - 0.1, self.s_kings0),
            (T["our"], self.ch1),
            (T["gopalaraja"] - 0.1, self.s_source),
            (T["long"] - 0.1, self.s_gap),
            (T["it2"], self.s_hero),
            (T["legend3"] - 0.1, self.s_yalambar),
            (T["after3"] - 0.1, self.s_kinglist),
            (T["lists2"] - 0.25, self.s_lists),
            (T["no4"], self.s_noproof),
            (T["so4"], self.s_when),
            (T["but5"], self.ch2),
            (T["legend5"], self.s_east),
            (T["they6"], self.s_mundhum),
            (T["in7"], self.s_licchavi),
            (T["so8"], self.s_ask),
            (T["kirat8"] - 0.1, self.s_answer),
            (T["next"], self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.shots = S
        self.no_caps = [self.ch1, self.ch2, self.s_endcard]
        self.big = [T["our"], T["but5"], T["end"]]

    # ================= hook (no voice yet) =================
    def ep_strip(self, img, t, fg, sub):
        self.decode(img, (90, 1300), "EP 4 · HISTORY OF NEPAL", t, 0.05, self.mono[44], fg, track=6, cps=40)
        self.decode(img, (90, 1360), "KIRAT KINGS · LEGEND", t, 0.25, self.mono[30], sub, track=6, cps=40)

    def s_h_q(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        lay = self.cache.get("hq")
        if lay is None:
            lay = Image.new("RGBA", (600, 700), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((300, 620), "?", font=self.D(640), fill=self.DARK, anchor="ms")
            self.cache["hq"] = lay
        self.pop(img, lay, 540, 760, 1.3 - 0.3 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_map(self, img, t, t0):
        cam = camera(700 * (1 + 0.25 * (t - t0)), *U(*KTM), oy=860)
        lay = self.paper_map(cam)
        self.valley_ink(lay, cam, 0.5 + 2.5 * (t - t0), self.ACC, a=0.65)
        self.sheet(img, lay)
        x, y = self.at(cam, *KTM)
        self.ppin(img, x, y, t, t0 - 1, "crown", size=110, up=150)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_list(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        d = ImageDraw.Draw(img)
        off = (t - t0) * 900
        for k in range(14):
            y = 380 + k * 110 - off % 110
            if y > 1250:
                continue
            d.text((150, y + 30), f"{(k + int(off // 110)) % 30 + 1:02d}", font=self.mono[40], fill=self.ACC)
            d.rectangle([260, y, 260 + 300 + (k * 137) % 360, y + 34], fill=self.MUTED)
        self.ep_strip(img, t, self.INK, self.ACC)

    def ridge(self, d, x0, x1, base, p, col, width=12, seed=6):
        r = np.random.default_rng(seed)
        xs = np.linspace(x0, x1, 15)
        ys = base - np.abs(r.normal(0, 1, 15)) * 150 - 60 * np.sin(np.linspace(0, np.pi, 15))
        ys[0] = ys[-1] = base
        n = max(2, int(len(xs) * clamp(p)))
        pts = list(zip(xs[:n].tolist(), ys[:n].tolist()))
        d.line(pts, fill=col, width=width, joint="curve")
        return pts

    def s_h_hills(self, img, t, t0):
        self.bg(img, t, t0, col=self.HI)
        d = ImageDraw.Draw(img)
        self.ridge(d, 60, 1020, 980, 0.3 + 4 * (t - t0), self.DARK, 14, seed=6)
        self.ridge(d, 60, 1020, 1120, 0.2 + 4 * (t - t0), self.SEC, 8, seed=9)
        self.ep_strip(img, t, self.DARK, self.INK)

    def s_h_legend(self, img, t, t0):
        self.paper_flat(img, t, t0, 1)
        self.tablet(ImageDraw.Draw(img), 540, 820, 380, 520, 0.4 + 4 * (t - t0), FADED, 6)
        lay = self.cache.get("hlegend")
        if lay is None:
            lay = Image.new("RGBA", (900, 260), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((450, 210), "LEGEND", font=self.A(230), fill=PINK, anchor="ms")
            lay = lay.rotate(6, resample=Image.BICUBIC, expand=True)
            self.cache["hlegend"] = lay
        self.pop(img, lay, 540, 820, 1.35 - 0.35 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.ep_strip(img, t, PINK, self.ACC)

    def s_title(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 1.6))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 700), "WHO WERE THE", t, t0, self.A(120), self.INK, track=4, cps=40, anchor="m")
        self.decode(lay, (540, 880), "KIRAT", t, t0 + 0.1, self.A(200), self.INK, track=6, cps=30, anchor="m")
        self.paint_stroke(lay, 170, 930, 740, 220, p01(t, t0 + 0.3, 0.4))
        if t > t0 + 0.45:
            q = 1.2 - 0.2 * eob(p01(t, t0 + 0.45, 4 / FPS), 1.8)
            st = self.cache.get("kings?")
            if st is None:
                st = Image.new("RGBA", (860, 300), (0, 0, 0, 0))
                ImageDraw.Draw(st).text((430, 250), "KINGS?", font=self.A(240), fill=self.DARK, anchor="ms")
                self.cache["kings?"] = st
            self.pop(lay, st, 540, 1032, q)
        if abs(z - 1) > 0.002:
            lay = lay.resize((int(W * z), int(H * z)), Image.BILINEAR).crop(
                (int((W * z - W) / 2), int((H * z - H) * 0.47), int((W * z - W) / 2) + W, int((H * z - H) * 0.47) + H))
        img.alpha_composite(lay)

    # ================= scene 0 =================
    def s_open(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 105, 84.1, 28.2), (t0, 125, 84.6, 28.0, 0.6),
                           (T["valley0"], 820, 85.33, 27.72, 0.8),
                           (T["stone0"] - 0.1, 1050, 85.45, 27.75, 0.6)], oy=1020, drift=0.02)
        na = 0.28 * clamp((320 - cam.scale) / 160)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], p01(t, t0, 0.5), self.ACC, a=na, edge=False)]
                             if na > 0.01 else [])
        self.valley_ink(lay, cam, p01(t, T["valley0"] + 0.2, 1.2), self.ACC, a=0.7)
        self.sheet(img, lay)
        self.terrain(img, cam)
        x, y = self.at(cam, *KTM)
        if cam.scale < 300:
            d = ImageDraw.Draw(img)
            d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=self.ACC, outline=PINK, width=4)
            self.ring(img, x, y, t, t0 + 0.2, r1=110)
            self.mname(img, cam, "INDIA", 83.2, 26.4, t, t0 + 0.1, 28)
            self.mname(img, cam, "TIBET", 86.0, 29.6, t, t0 + 0.2, 26)
        bx, by = self.at(cam, KTM[0], KTM[1] - 0.19)
        self.black_box(img, bx, by, "KATHMANDU VALLEY", t, T["kathmandu"] + 0.05, size=46)
        if t >= T["before0"]:  # empty tablet beside the valley: no written stones yet
            tx, ty = self.at(cam, KTM[0] + 0.33, KTM[1] + 0.02)
            sc = cam.scale / 1000
            self.tablet(ImageDraw.Draw(img), tx, ty, 150 * sc, 210 * sc, p01(t, T["before0"], 0.6), PINK, 5)
            self.decode(img, (tx, ty + 30 * sc), "?", t, T["wrote"], self.D(int(110 * sc)), self.ACC, anchor="m")
            self.black_box(img, tx, ty + 150 * sc, "NO STONES YET", t, T["stone0"] - 0.15, size=36, bg=self.ACC,
                           fg=PINK)
        self.stamp(img, cam, "LEGEND", KTM[0], KTM[1] + 0.12, -300, t, T["valley0"] + 0.45, size=180)
        self.snaps(img, t, [(t0 + 3.0, 1.06), (t0 + 4.2, 1.12)], 540, 900)

    def s_leaf0(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        lf = self.leaf(820, 170)
        for k, (yy, dl) in enumerate(((700, 0.0), (900, 0.08), (1100, 0.16))):
            q = eob(p01(t, t0 + dl, 0.35), 1.4)
            x = 540 + (1 - q) * (900 if k % 2 == 0 else -900) + (t - t0) * (14 if k % 2 else -14)
            img.alpha_composite(lf, (int(x - lf.width / 2), int(yy - lf.height / 2)))
        self.black_box(img, 540, 520, "THE OLD CHRONICLES", t, t0 + 0.15, size=58)
        self.black_box(img, 540, 1290, "ONE ANSWER", t, T["one"] - 0.1, size=58, bg=self.ACC, fg=PINK)

    def s_kings0(self, img, t, t0):
        self.bg(img, t, t0, 0, col=self.ACC)
        self.crowns(img, 540, 760, t, t0, size=190, gap=250)
        self.decode(img, (540, 1110), "THE KIRAT", t, t0 + 0.05, self.A(150), self.DARK, track=6, anchor="m", cps=30)
        self.decode(img, (540, 1280), "KINGS", t, t0 + 0.2, self.A(150), PAPER, track=8, anchor="m", cps=30)
        self.snaps(img, t, [(t0 + 0.9, 1.06), (t0 + 2.0, 1.12), (t0 + 3.0, 1.18)], 540, 1150)

    # ================= chapters =================
    def s_chapter(self, img, t, t0, num, word, sub):
        self.paper_flat(img, t, t0, 1)
        z = 1 + 0.04 * ease_in_out(p01(t, t0, 2.2))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        d.text((110, 780), "/", font=self.f(80, "Bold"), fill=self.ACC, anchor="ls")
        if t >= t0 + 0.05:
            self.text(d, (165, 780), typewriter_decode(num, t - t0 - 0.05, 12, seed=2, glyphs="0123456789"),
                      self.mono[48], PINK, 4)
        s = 1.15 - 0.15 * eob(p01(t, t0 + 0.06, 4 / FPS), 1.8)
        key = ("chword", word)
        if key not in self.cache:
            cl = Image.new("RGBA", (W, 300), (0, 0, 0, 0))
            sz = 200
            while ImageDraw.Draw(cl).textlength(word, font=self.D(sz)) > 860:
                sz -= 10
            ImageDraw.Draw(cl).text((110, 230), word, font=self.D(sz), fill=PINK, anchor="ls")
            self.cache[key] = cl
        if t >= t0 + 0.06:
            self.pop(lay, self.cache[key], 540, 900, s)
        u = p01(t, t0 + 0.3, 0.5)
        if u > 0:
            d.line([(114, 1050), (114 + 520 * ease(u), 1050)], fill=self.ACC, width=8)
        self.decode(lay, (114, 1120), sub, t, t0 + 0.35, self.mono[30], FADED, track=6, cps=50)
        if z > 1.001:
            lay = lay.resize((int(W * z), int(H * z)), Image.BILINEAR).crop(
                (int((W * z - W) / 2), int((H * z - H) * 0.47), int((W * z - W) / 2) + W, int((H * z - H) * 0.47) + H))
        img.alpha_composite(lay)

    # ================= scene 1 =================
    def s_source(self, img, t, t0):
        """The chronicle, on the valley map: leaf pinned at Kathmandu, 14TH C. stamp lands on the map."""
        T = self.T
        cam = self.rig(t, [(t0, 1500, 85.33, 27.66), (t0, 1250, 85.33, 27.68, 0.6),
                           (T["fourteenth"], 800, 85.33, 27.72, 0.75)], oy=1080, drift=0.02)
        lay = self.paper_map(cam)
        self.valley_ink(lay, cam, 1.0, self.ACC, a=0.45)
        self.sheet(img, lay)
        self.terrain(img, cam)
        x, y = self.at(cam, *KTM)
        sc = cam.scale / 1250
        lf = self.leaf(820, 170)
        q = eob(p01(t, t0, 0.35), 1.5)
        lw = max(4, int(lf.width * sc * min(q, 1.06)))
        lh = max(2, int(lf.height * sc * min(q, 1.06)))
        img.alpha_composite(lf.resize((lw, lh), Image.BILINEAR), (int(x - lw / 2), int(y - lh / 2)))
        fs = max(30, int(90 * sc))
        self.typed(img, x, y - lh / 2 - 30 * sc - fs * 1.15, ["GOPALARAJA"], t, t0 + 0.1, self.A(fs), PINK,
                   cps=30, anchor="m", cursor=False)
        self.typed(img, x, y - lh / 2 - 30 * sc, ["VAMSHAVALI"], t, T["vamshavali"], self.A(fs),
                   PINK, cps=30, anchor="m", cursor=False)
        self.black_box(img, x, y + lh / 2 + 70 * sc, "A CHRONICLE OF KINGS", t, T["written"] - 0.1,
                       size=max(30, int(46 * sc)))
        self.stamp(img, cam, "14TH C.", KTM[0], KTM[1] + 0.12, -330, t, T["fourteenth"] + 0.15, size=200)

    def s_gap(self, img, t, t0):
        """Timeline: chronicle on the right, the kings far back on the left; the camera slides back along it."""
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        pan = -330 * (1 - ease_in_out(p01(t, t0 + 0.15, 1.4)))
        X = lambda x: x + pan
        d = ImageDraw.Draw(img)
        y = 1000
        d.line([(X(-400), y), (X(1700), y)], fill=self.MUTED, width=6)
        for k in range(-3, 14):
            d.line([(X(k * 120), y - 14), (X(k * 120), y + 14)], fill=self.MUTED, width=4)
        dotted_line_draw(d, [(X(780), y - 60), (X(380), y - 60)], p01(t, t0 + 0.2, 1.3), self.ACC, width=7, dash=16,
                         gap=12, arrow=26)
        d.rectangle([X(780) - 8, y - 70, X(780) + 8, y + 70], fill=self.ACC)
        self.black_box(img, X(780), y + 130, "14TH C. CHRONICLE", t, t0 + 0.05, size=46, bg=self.ACC, fg=PINK)
        for k in range(3):
            s = eob(p01(t, T["lived"] - 0.2 + k * 0.08, 0.25), 1.7)
            if s > 0.01:
                self.pop(img, self.tile("crown", "tile", 120, dim=True), X(230 + (k - 1) * 140), y - 140, s)
        self.black_box(img, X(230), y + 130, "THE KINGS LIVED", t, T["lived"] - 0.1, size=46)
        self.decode(img, (X(540), y - 380), "LONG BEFORE", t, t0 + 0.4, self.A(110), self.INK, track=6, anchor="m",
                    cps=30)
        self.decode(img, (X(540), y - 290), "HOW LONG? NO ONE KNOWS", t, T["lived"] + 0.3, self.mono[30], FADED,
                    track=6, anchor="m", cps=40)

    # ================= scene 2 (+ start of 3): act 1 hero =================
    def s_hero(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 330, 85.1, 27.78), (t0, 720, 85.28, 27.71, 0.7),
                           (T["cowherds"], 1100, 85.22, 27.70, 0.75),
                           (T["buffalo"], 1000, 85.45, 27.68, 0.7),
                           (T["kirats2"], 560, 85.33, 27.72, 0.8)], oy=1100, drift=0.018)
        lay = self.paper_map(cam)
        qb, qk = p01(t, T["buffalo"] + 0.1, 0.9), p01(t, T["kirats2"] + 0.1, 1.0)
        self.valley_ink(lay, cam, p01(t, t0 + 0.1, 0.9), OLIVE, a=0.85 * (1 - ease(qb)), centre=(85.22, 27.70), seed=5)
        self.valley_ink(lay, cam, qb, UMBER, a=0.75 * (1 - ease(qk)), centre=(85.45, 27.68), seed=7)
        self.valley_ink(lay, cam, p01(t, T["kirats2"] + 0.1, 1.0), self.ACC, a=0.72, centre=(85.6, 27.68), seed=9)
        self.sheet(img, lay)
        self.terrain(img, cam)
        sc = cam.scale / 1000
        # era stamp rides the map above the valley, rolls through the three ruling groups
        if t < T["buffalo"]:
            self.stamp(img, cam, "GOPALA", KTM[0], KTM[1] + 0.12, -300, t, T["herder"] - 0.1, size=150)
        elif t < T["kirats2"]:
            self.stamp(img, cam, "MAHISHPALA", KTM[0], KTM[1] + 0.12, -300, t, T["buffalo"], prev="GOPALA", size=124)
        else:
            self.stamp(img, cam, "KIRAT", KTM[0], KTM[1] + 0.12, -300, t, T["kirats2"], prev="MAHISHPALA", size=150)
        lx, ly = self.at(cam, 85.22, 27.60)
        if t < T["buffalo"]:
            self.black_box(img, lx, ly, "HERDER KINGS", t, T["herder"], size=52)
            self.black_box(img, lx, ly + 66, "COWHERDS", t, T["cowherds"], size=52, bg=OLIVE, fg=PAPER)
        elif t < T["kirats2"]:
            bx, by = self.at(cam, 85.45, 27.60)
            self.black_box(img, bx, by + 66, "BUFFALO HERDERS", t, T["buffalo"] + 0.05, size=52, bg=UMBER, fg=PAPER)
        x, y = self.at(cam, *KTM)
        if t >= T["kirats2"]:
            self.ring(img, x, y, t, T["kirats2"] + 0.2, r1=180 * sc + 60, n=2)
            self.ppin(img, x, y, t, T["kirats2"] + 0.15, "crown", size=int(70 + 30 * sc), up=int(95 + 40 * sc))
            self.black_box(img, x, y + 190 * sc + 70, "THE KIRATS", t, T["kirats2"] + 0.3, size=50, bg=self.ACC, fg=PINK)
        self.snaps(img, t, [(t0 + 7.1, 1.08), (t0 + 8.3, 1.16)], 540, 1100)

    def s_yalambar(self, img, t, t0):
        """Hard cut: one crown, framed; the first king's name decodes. Marked as legend."""
        T = self.T
        self.bg(img, t, t0, 0, col=self.DARK)
        lt = t - t0
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 3.0))
        s = eob(p01(t, t0 + 0.05, 0.3), 1.7) * z
        self.pop(img, self.tile("crown", "diamond", 260), 540, 700, s)
        if t >= T["kirat3"] - 0.1:
            self.frame_box(img, (330, 490, 750, 910), t, T["kirat3"] - 0.1)
        self.decode(img, (540, 380), "LEGEND SAYS", t, t0 + 0.05, self.mono[40], self.SEC, track=8, anchor="m", cps=40)
        self.decode(img, (540, 1000), "THE FIRST KIRAT KING", t, T["kirat3"] - 0.2, self.mono[36], self.INK, track=6,
                    anchor="m", cps=45)
        if t >= T["yalambar"] - 0.25:
            self.paint_stroke(img, 150, 1090, 780, 180, p01(t, T["yalambar"] - 0.25, 0.35), seed=17)
            st = self.cache.get("yal")
            if st is None:
                st = Image.new("RGBA", (900, 220), (0, 0, 0, 0))
                ImageDraw.Draw(st).text((450, 180), "YALAMBAR", font=self.A(170), fill=self.DARK, anchor="ms")
                self.cache["yal"] = st
            self.pop(img, st, 540, 1180, 1.2 - 0.2 * eob(p01(t, T["yalambar"] - 0.05, 4 / FPS), 1.8))
        # slow drift of the frame so the hold never freezes
        _ = lt

    # ================= scene 3 =================
    def s_kinglist(self, img, t, t0):
        """About thirty kings: a long list scrolls past, numbers count up."""
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        d = ImageDraw.Draw(img)
        rowh = 96
        scroll = (29 - 7) * rowh * ease_in_out(p01(t, t0 + 0.2, max(0.8, T["but3"] - t0 - 0.5)))
        for k in range(30):
            y = 560 + k * rowh - scroll
            if y < 470 or y > 1330:
                continue
            a = clamp(min(y - 470, 1330 - y) / 80)
            col = lerp(self.DARK, self.ACC, a)
            d.text((140, y + 30), f"{k + 1:02d}", font=self.mono[36], fill=col)
            if k == 0:
                d.text((240, y + 38), "YALAMBAR", font=self.A(46), fill=lerp(self.DARK, self.INK, a), anchor="ls")
            else:
                d.rectangle([240, y + 2, 240 + 220 + (k * 173) % 420, y + 30], fill=lerp(self.DARK, self.MUTED, a))
        d.rectangle([0, 300, W, 470], fill=self.DARK)
        n = min(30, max(1, int(1 + 29 * ease_in_out(p01(t, t0 + 0.2, max(0.8, T["but3"] - t0 - 0.5))))))
        num = self.cache.get(("kn", n))
        if num is None:
            num = Image.new("RGBA", (900, 200), (0, 0, 0, 0))
            ImageDraw.Draw(num).text((450, 170), f"about {n}", font=self.D(170), fill=self.ACC, anchor="ms")
            self.cache[("kn", n)] = num
        self.pop(img, num, 540, 400, 1.1 - 0.1 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.decode(img, (540, 1400), "KINGS IN THE LISTS", t, T["kings3"] - 0.1, self.mono[40], self.INK, track=6,
                    anchor="m", cps=40)

    def s_lists(self, img, t, t0):
        """Two lists side by side do not match; NO DATES stamp."""
        T = self.T
        self.paper_flat(img, t, t0, 0)
        d = ImageDraw.Draw(img)
        sp = eob(p01(t, t0, 0.4), 1.5)
        r = np.random.default_rng(12)
        wa = [r.integers(120, 300) for _ in range(9)]
        wb = [w if k in (0, 3, 6) else int(r.integers(120, 300)) for k, w in enumerate(wa)]
        for side, (cx, widths, lab) in enumerate(((540 - 250 * sp, wa, "LIST A"), (540 + 250 * sp, wb, "LIST B"))):
            self.decode(img, (cx, 540), lab, t, t0 + 0.1 + side * 0.1, self.mono[34], PINK, track=6, anchor="m")
            for k, wd in enumerate(widths):
                y = 610 + k * 74
                d.rectangle([cx - 190, y, cx - 190 + wd, y + 30], fill=PINK if k else self.ACC)
        u = p01(t, T["agree"] - 0.1, 0.5)
        for k in range(9):
            if k in (0, 3, 6) or u <= 0:
                continue
            q = clamp(u * 3 - (k % 3) * 0.3)
            if q > 0:
                y = 625 + k * 74
                d.line([(540 - 20 - 30 * q, y - 18 * q), (540 + 20 + 30 * q, y + 18 * q)], fill=self.ACC, width=7)
                d.line([(540 - 20 - 30 * q, y + 18 * q), (540 + 20 + 30 * q, y - 18 * q)], fill=self.ACC, width=7)
        self.black_box(img, 540, 1330, "THEY DO NOT AGREE", t, T["agree"] - 0.15, size=52)
        if t >= T["dates"] - 0.2:
            lay = self.cache.get("nodates")
            if lay is None:
                lay = Image.new("RGBA", (720, 260), (0, 0, 0, 0))
                ld = ImageDraw.Draw(lay)
                ld.rectangle([14, 14, 706, 246], outline=self.ACC, width=12)
                ld.text((360, 190), "NO DATES", font=self.A(160), fill=self.ACC, anchor="ms")
                lay = lay.rotate(-8, resample=Image.BICUBIC, expand=True)
                self.cache["nodates"] = lay
            u2 = p01(t, T["dates"] - 0.2, 0.3)
            self.pop(img, lay, 540, 880, 1.6 - 0.6 * eob(u2, 1.6), a=clamp(u2 * 3))

    # ================= scene 4 =================
    def s_noproof(self, img, t, t0):
        """Search the valley map: a lens sweeps, finds an empty tablet."""
        T = self.T
        cam = self.rig(t, [(t0, 1300, 85.30, 27.70), (t0, 1450, 85.33, 27.70, 0.6),
                           (T["found"], 1150, 85.36, 27.71, 0.6)], oy=1000, drift=0.02)
        lay = self.paper_map(cam)
        self.valley_ink(lay, cam, 1.0, self.ACC, a=0.5)
        self.sheet(img, lay)
        self.terrain(img, cam)
        d = ImageDraw.Draw(img)
        sc = cam.scale / 1300
        u = ease_in_out(p01(t, t0, max(0.8, T["found"] - t0)))
        lon = 85.20 + 0.26 * u
        lat = 27.70 + 0.06 * np.sin(u * np.pi * 2)
        lx, ly = self.at(cam, lon, lat)
        R = 120 * sc
        d.ellipse([lx - R, ly - R, lx + R, ly + R], outline=PINK, width=10)
        d.line([(lx + R * 0.7, ly + R * 0.7), (lx + R * 1.5, ly + R * 1.5)], fill=PINK, width=18)
        tx, ty = self.at(cam, 85.46, 27.70)
        self.tablet(d, tx, ty, 150 * sc, 200 * sc, p01(t, T["inscription"], 0.5), PINK, 6)
        self.black_box(img, 540, 1290, "NO KIRAT INSCRIPTION", t, T["no4"] + 0.05, size=56)
        self.black_box(img, 540, 1370, "FOUND", t, T["found"] - 0.1, size=56, bg=self.ACC, fg=PINK)

    def s_when(self, img, t, t0):
        """A bracket labelled KIRAT KINGS slides back and forth on an empty time bar: no fixed place."""
        T = self.T
        self.bg(img, t, t0, 2, col=self.HI)
        d = ImageDraw.Draw(img)
        y = 980
        d.line([(60, y), (1020, y)], fill=self.DARK, width=8)
        for k in range(13):
            x = 60 + k * 80
            d.line([(x, y - 18), (x, y + 18)], fill=self.DARK, width=5)
        lt = t - t0
        for j, gx in enumerate((250, 820, 470)):
            g = p01(t, t0 + 0.5 + j * 0.35, 0.25)
            if g > 0:
                c = lerp(self.HI, self.DARK, 0.6 * g)
                gy = y - 100
                for xx in range(int(gx - 150), int(gx + 150), 28):
                    d.line([(xx, gy + 160), (xx + 14, gy + 160)], fill=c, width=6)
                d.line([(gx - 150, gy + 160), (gx - 150, gy + 120)], fill=c, width=6)
                d.line([(gx + 150, gy + 160), (gx + 150, gy + 120)], fill=c, width=6)
                self.decode(img, (gx, gy + 200), "?", t, t0 + 0.5 + j * 0.35, self.mono[34], c, anchor="m")
        cx = 540 + 300 * np.sin(lt * 4.2) * (1 - 0.3 * clamp(lt / 2))
        q = eob(p01(t, t0, 0.3), 1.6)
        hw = 150 * q
        d.rectangle([cx - hw, y - 70, cx + hw, y - 50], fill=self.ACC)
        d.line([(cx - hw, y - 70), (cx - hw, y - 20)], fill=self.ACC, width=10)
        d.line([(cx + hw, y - 70), (cx + hw, y - 20)], fill=self.ACC, width=10)
        self.decode(img, (cx, y - 110), "KIRAT KINGS", t, t0 + 0.05, self.mono[44], self.INK, track=4, anchor="m")
        if t >= t0 + 0.3:
            lay = self.cache.get("when?")
            if lay is None:
                lay = Image.new("RGBA", (800, 300), (0, 0, 0, 0))
                ImageDraw.Draw(lay).text((400, 250), "WHEN?", font=self.D(240), fill=self.DARK, anchor="ms")
                self.cache["when?"] = lay
            self.pop(img, lay, 540, 620, 1.25 - 0.25 * eob(p01(t, t0 + 0.3, 6 / FPS), 1.8) + 0.08 * eob(p01(t, T["when"], 0.25), 2.5) * (1 - p01(t, T["when"] + 0.25, 0.2)))
        self.decode(img, (540, 1230), "NO ONE CAN SAY EXACTLY", t, T["exactly"] - 0.15, self.mono[40], self.INK,
                    track=4, anchor="m", cps=45)

    # ================= scene 5: act 2 hero =================
    def s_east(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 900, 85.33, 27.70), (t0, 700, 85.33, 27.70, 0.4),
                           (T["kiranti"] - 0.1, 150, 86.3, 27.75, 0.9),
                           (T["eastern"] + 0.1, 210, 87.0, 27.45, 0.7),
                           (T["rai"] - 0.15, 330, 86.95, 27.25, 0.7),
                           (T["sunuwar"] - 0.1, 300, 86.75, 27.32, 0.6)], oy=1020, drift=0.015)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], 1.0, self.ACC, a=0.14, edge=False),
                                   self.east_fill(p01(t, T["eastern"], 1.2), self.ACC, a=0.6)])
        self.valley_ink(lay, cam, 1.0, self.ACC, a=0.5)
        self.sheet(img, lay)
        d = ImageDraw.Draw(img)
        x, y = self.at(cam, *KTM)
        if cam.scale > 400:
            self.black_box(img, 540, 1290, "NOT ONLY A LEGEND", t, t0 + 0.1, size=56)
        else:
            d.ellipse([x - 10, y - 10, x + 10, y + 10], fill=PINK)
            if t < T["rai"] - 0.15:
                self.mname(img, cam, "KATHMANDU", KTM[0], KTM[1] - 0.22, t, T["kiranti"] + 0.3, 26)
        if T["eastern"] - 0.1 <= t < T["rai"] - 0.15:
            ex, ey = self.at(cam, 87.1, 27.0)
            self.black_box(img, ex, ey - 200, "THE EASTERN HILLS", t, T["eastern"] - 0.1, size=50)
        sx, sy = self.at(cam, 87.0, 27.75)
        self.year_stamp(img, "TODAY", sx, sy - 330, t, T["today"] - 0.1, size=190)
        if t >= T["kiranti"] and t < T["rai"] - 0.15:
            kx, ky = self.at(cam, 87.3, 26.75)
            self.decode(img, (kx, ky), "KIRANTI PEOPLES", t, T["kiranti"] + 0.2, self.A(60), PINK, track=4,
                        anchor="m", cps=30)
        for k, (name, lon, lat, up) in enumerate(PEOPLE):
            key = name.lower()
            if t < T[key] - 0.15:
                continue
            px, py = self.at(cam, lon, lat)
            d.ellipse([px - 11, py - 11, px + 11, py + 11], fill=PINK, outline=PAPER, width=3)
            self.ring(img, px, py, t, T[key] - 0.1, r1=90, n=1, dur=0.6)
            ly = py - 120 if up > 0 else py + 120
            ll = ease(p01(t, T[key] - 0.15, 0.2))
            d.line([(px, py), (px, py + (ly - py) * ll)], fill=PINK, width=4)
            self.black_box(img, px, ly, name, t, T[key] - 0.1, size=46, bg=self.ACC if k % 2 else PINK,
                           fg=PINK if k % 2 else PAPER)

    # ================= scene 6 =================
    def s_mundhum(self, img, t, t0):
        """Oral scripture: a voice passes from person to person as rings (no script drawn)."""
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        lt = t - t0
        pan = 60 * lt
        xs = [180 - pan + k * 240 for k in range(5)]
        y = 1080
        d = ImageDraw.Draw(img)
        for k, x in enumerate(xs):
            arrive = t0 + 0.35 + k * 0.45
            lit = ease(p01(t, arrive, 0.2))
            # second relay after the line lands: all dim, then light up again one by one
            lit = lit * (1 - ease(p01(t, t0 + 2.4, 0.2))) + ease(p01(t, t0 + 2.9 + k * 0.35, 0.2))
            col = lerp(self.MUTED, self.ACC, clamp(lit))
            hd = self.head(150, tuple(int(c) for c in col))
            s = eob(p01(t, t0 + k * 0.06, 0.3), 1.6)
            if s > 0.01:
                self.pop(img, hd, x, y, s)
            u = p01(t, arrive - 0.45, 0.45)
            if k and 0 < u < 1:
                for j in range(3):  # sound arcs travel to the next head
                    ax = xs[k - 1] + 60 + (x - xs[k - 1] - 120) * clamp(u - j * 0.12)
                    rr = 26 + j * 16
                    d.arc([ax - rr, y - 60 - rr, ax + rr, y - 60 + rr], -50, 50, fill=self.SEC, width=6)
        self.decode(img, (540, 560), "THE", t, t0 + 0.05, self.A(80), self.INK, track=6, anchor="m")
        self.paint_stroke(img, 160, 610, 760, 200, p01(t, T["mundhum"] - 0.15, 0.45), seed=13)
        if t >= T["mundhum"] - 0.05:
            st = self.cache.get("mundhum")
            if st is None:
                st = Image.new("RGBA", (900, 240), (0, 0, 0, 0))
                ImageDraw.Draw(st).text((450, 200), "MUNDHUM", font=self.A(200), fill=self.DARK, anchor="ms")
                self.cache["mundhum"] = st
            self.pop(img, st, 540, 705, 1.2 - 0.2 * eob(p01(t, T["mundhum"] - 0.05, 4 / FPS), 1.8))
        self.decode(img, (540, 880), "ORAL SCRIPTURE", t, T["oral"] - 0.1, self.mono[40], self.SEC, track=6,
                    anchor="m", cps=40)
        self.black_box(img, 540, 1330, "PASSED ON BY MEMORY", t, T["passed"] - 0.1, size=56, bg=self.ACC, fg=PINK)
        self.snaps(img, t, [(t0 + 2.6, 1.05), (t0 + 3.8, 1.1)], 540, 900)

    # ================= scene 7 =================
    def s_licchavi(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 260, 86.0, 27.6), (t0, 720, 85.28, 27.71, 0.7),
                           (T["licchavis"], 900, 85.33, 27.72, 0.7),
                           (T["carve"] - 0.1, 1500, 85.36, 27.70, 0.7)], oy=1100, drift=0.018)
        lay = self.paper_map(cam)
        ql = p01(t, T["licchavis"] + 0.1, 1.0)
        self.valley_ink(lay, cam, 1.0, self.ACC, a=0.6 * (1 - ease(ql)))
        self.valley_ink(lay, cam, ql, self.HI, a=0.75, centre=(85.2, 27.72), seed=11)
        self.sheet(img, lay)
        self.terrain(img, cam)
        sc = cam.scale / 1000
        if t < T["licchavis"]:
            self.stamp(img, cam, "KIRAT", KTM[0], KTM[1] + 0.12, -300, t, t0 - 1, size=170)
        else:
            self.stamp(img, cam, "LICCHAVI", KTM[0], KTM[1] + 0.12, -300, t, T["licchavis"], prev="KIRAT", size=170)
        x, y = self.at(cam, *KTM)
        bx, by = self.at(cam, KTM[0], KTM[1] - 0.17)
        if t < T["carve"] - 0.1:
            self.black_box(img, bx, by, "THE LICCHAVIS", t, T["licchavis"] + 0.1, size=52, bg=self.HI, fg=PAPER)
        if t >= T["carve"] - 0.2:
            for k, (dx, dy) in enumerate(((-0.06, 0.0), (0.0, 0.03), (0.07, -0.01))):
                px, py = self.at(cam, KTM[0] + dx, KTM[1] + dy)
                s = eob(p01(t, T["carve"] - 0.2 + k * 0.12, 0.3), 1.6)
                if s > 0.01:
                    self.pop(img, self.pillar_lay(300).resize((int(34 * sc), int(110 * sc))), px, py - 50 * sc, s)
            self.black_box(img, x, y - 240, "DATED STONES", t, T["dated"] - 0.1, size=56, bg=self.ACC, fg=PINK)

    # ================= scene 8 =================
    def s_ask(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        self.pop(img, self.cache.get("hq") or self._hq(), 540, 720, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.decode(img, (540, 1180), "BEFORE THEM?", t, T["before8"] - 0.1, self.A(110), self.DARK, track=6,
                    anchor="m", cps=30)

    def _hq(self):
        lay = Image.new("RGBA", (600, 700), (0, 0, 0, 0))
        ImageDraw.Draw(lay).text((300, 620), "?", font=self.D(640), fill=self.DARK, anchor="ms")
        self.cache["hq"] = lay
        return lay

    def s_answer(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 1300, 85.33, 27.71), (t0, 900, 85.33, 27.72, 0.6)], oy=980, drift=0.02)
        lay = self.paper_map(cam)
        self.valley_ink(lay, cam, 1.0, self.ACC, a=0.7)
        self.sheet(img, lay)
        self.terrain(img, cam)
        x, y = self.at(cam, *KTM)
        self.ppin(img, x, y, t, t0 + 0.05, "crown", size=110, up=150)
        self.paint_stroke(img, 120, 1170, 840, 190, p01(t, t0 + 0.1, 0.4), seed=21)
        self.decode(img, (540, 1320), "THE KIRAT KINGS", t, t0 + 0.2, self.A(130), PINK, track=6, anchor="m", cps=30)
        self.decode(img, (540, 470), "AS THE CHRONICLES", t, T["chronicles8"] - 0.1, self.mono[40], PINK, track=6,
                    anchor="m", cps=40)
        self.decode(img, (540, 530), "REMEMBER THEM", t, T["remember"] - 0.1, self.mono[40], PINK, track=6,
                    anchor="m", cps=40)
        self.snaps(img, t, [(t0 + 0.9, 1.02), (t0 + 2.0, 1.035), (t0 + 3.1, 1.05)], 540, 1000)

    # ================= outro =================
    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 560), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8, anchor="m")
        self.typed(img, 540, 760, ["MANADEVA'S", "INSCRIPTION"], t, T["manadeva"] - 0.05, self.A(140), fill=self.INK,
                   cps=24, lh=160, anchor="m", cursor=False)
        q = eob(p01(t, T["manadeva"] + 0.2, 0.4), 1.5)
        if q > 0:
            pl = self.pillar_lay(300, col=(214, 200, 172)).resize((110, 360))
            self.pop(img, pl, 540, 1150, q)

    def s_endcard(self, img, t, t0):
        """Same card as ep3 (bot/ashoka.py), with the ep5 teaser line."""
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
        self.decode(card, (540, 1170), "NEXT: MANADEVA'S INSCRIPTION", t, t0 + 0.9, self.mono[26], self.SEC, track=4,
                    anchor="m", cps=40)
        src = self.s.get("source", "")
        lines = [x.strip() for x in src.split(" · ")]
        for i, line in enumerate(x for x in lines if x):
            self.decode(card, (540, 1400 + 36 * i), line, t, t0 + 1.1, self.mono[22], self.MUTED, track=1, anchor="m",
                        cps=80)
        self.shirorekha(card, t)
        cd = ImageDraw.Draw(card)
        for k in range(6):
            ph = (lt - 1.2 - k * 0.12) % 0.9
            if lt > 1.2 + k * 0.12 and ph < 0.45:
                x = 540 + (k - 2.5) * 70
                col = lerp(self.BG, self.ACC, 1 - ph / 0.45)
                cd.line([(x - 24, 1240), (x, 1268), (x + 24, 1240)], fill=col, width=10)
        z = 1 + 0.035 * ease_in_out(p01(lt, 0.9, 2.6))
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
