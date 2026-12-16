"""Paper-map look for ep8 (h08-araniko), "look": "araniko" in the script JSON.

Reuses the ep6 kit (bot/bhrikuti.py -> bot/manadeva.py -> bot/kirat.py -> bot/ashoka.py). New in ep8:
- a wide Kathmandu -> Tibet -> Beijing map. The base geo stops at China, so plain land (no borders) is added
  to the north (Mongolia, Siberia), Korea, Taiwan and Indochina: they would otherwise read as sea;
- a White Stupa silhouette (drawn shape, built bottom-up) and a height compare against a person;
- a crowd grid (100 artists asked for, 80 sent) with a rolling counter;
- a life timeline 1245-1306.
Facts: Araniko / Miaoying Temple articles, citing Cheng Jufu's epitaph of Anige (1316) and the Yuanshi:
born 1245 in the valley; 1260 Kublai orders a golden stupa in Tibet through Phagpa; 100 artists asked, King
Jayabhimadeva sends 80; Araniko (17) leads them ("My body is indeed young, but my mind is not"); 2 years at
Sakya; at Shangdu by the end of 1262; White Stupa of Miaoying Temple begun 1279, 50.9 m; the Yuan portraits
of Kublai and Chabi are believed to be his; head of all artisan classes (1273); died 1306 in China. Nepal's
own records do not mention him.
"""
import numpy as np
from PIL import Image, ImageDraw

from bot.ashoka import PAPER, PINK, FADED, eob
from bot.bhrikuti import BhrikutiExplainer
from bot.explainer import W, H, FPS, camera, dotted_line_draw, ease_in_out
from bot.kirat import KTM
from bot.motion import U, lerp, p01
from bot.reel import clamp, ease

SAKYA = (88.02, 28.90)
SHANGDU = (116.18, 42.36)
BEIJING = (116.40, 39.90)
GOLD = (212, 168, 72)
GOLD_LINE = (150, 110, 40)

# plain land outside the base geo (approximate coasts, no borders drawn)
EXTRA_LAND = [
    [(46, 41.5), (127.5, 41.5), (130.5, 42.6), (133, 44.5), (135.5, 43.8), (138.5, 47), (140.5, 50), (141.5, 53),
     (142, 80), (46, 80)],
    [(124.3, 39.9), (125.1, 37.7), (126.3, 34.6), (127.6, 34.6), (129.3, 35.1), (129.5, 36.9), (128.5, 38.6),
     (129.7, 40.8), (130.6, 42.4), (129, 42.5), (126, 41.6)],
    [(120.1, 23.0), (120.7, 22.0), (121.0, 22.6), (121.9, 24.9), (121.5, 25.3), (120.6, 24.5)],
    [(97.6, 16.0), (98.2, 17.5), (97.8, 19.0), (98.5, 20.2), (100.1, 21.5), (101.2, 21.2), (101.8, 22.5),
     (103.4, 22.8), (105.5, 23.2), (106.7, 22.8), (108.0, 21.6), (106.7, 20.2), (105.7, 19.0), (106.5, 17.6),
     (107.6, 16.3), (108.9, 15.2), (109.3, 12.9), (109.1, 11.4), (106.9, 10.4), (105.0, 8.6), (104.8, 10.4),
     (103.0, 11.3), (102.3, 12.3), (100.9, 12.7), (100.0, 13.4), (99.3, 10.6), (100.3, 8.4), (100.5, 6.5),
     (101.3, 5.8), (102.5, 6.0), (103.4, 4.5), (103.5, 2.7), (104.3, 1.4), (103.5, 1.3), (101.3, 2.8),
     (100.4, 5.0), (98.4, 8.0), (98.7, 10.4), (98.6, 13.0), (99.1, 15.0), (98.5, 16.0)],
]


class AranikoExplainer(BhrikutiExplainer):
    EP = "EP 8 · HISTORY OF NEPAL"
    EP_SUB = "NEPAL TO YUAN CHINA · 1260s"
    NEXT_LINE = "NEXT: SHAMSUDDIN'S RAID, 1349"

    def __init__(self, script, scenes, caps, end, spoken=None):
        self.extra_land = [np.array([U(*p) for p in ring]) for ring in EXTRA_LAND]
        super().__init__(script, scenes, caps, end, spoken)

    # ---------- map: base geo + plain land beyond it ----------
    def paper_map(self, cam, fills=()):
        light, dark = self.paper_texture()[:2]
        names = ["China", "India", "Pakistan", "Afghanistan", "Bangladesh", "Myanmar", "Bhutan", "Sri Lanka", "Nepal"]
        land = self._mask(cam, [r for n in names for r in self.geo[n]] + self.extra_land)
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

    # ---------- helpers ----------
    def nepal_fill(self, cam, a, p=1.0):
        """Nepal tint as a fills list; empty when faint or Nepal is off screen (fill_wipe needs it in view)."""
        if a <= 0.01:
            return []
        xs = np.concatenate([cam(r[:, 0], r[:, 1])[0] for r in self.geo["Nepal"]])
        if xs.max() < 1 or xs.min() > W - 1 or xs.min() + (xs.max() - xs.min()) * ease_in_out(clamp(p)) < 1:
            return []
        return [self.fill_wipe(self.geo["Nepal"], p, self.ACC, a=a, edge=False)]

    def icon(self, d, name, cx, cy, s, col, bgc=None):
        if name == "stupa":  # dome on a base, spire, small canopy
            d.rectangle([cx - s * .8, cy + s * .55, cx + s * .8, cy + s * .8], fill=col)
            d.chord([cx - s * .6, cy - s * .2, cx + s * .6, cy + s * 1.0], 180, 360, fill=col)
            d.rectangle([cx - s * .6, cy + s * .38, cx + s * .6, cy + s * .58], fill=col)
            d.polygon([(cx - s * .18, cy - s * .2), (cx + s * .18, cy - s * .2), (cx + s * .07, cy - s * .8),
                       (cx - s * .07, cy - s * .8)], fill=col)
            d.polygon([(cx - s * .3, cy - s * .75), (cx + s * .3, cy - s * .75), (cx, cy - s * .98)], fill=col)
            return
        super().icon(d, name, cx, cy, s, col, bgc)

    def stupa_lay(self, h, col, line):
        """White-Stupa silhouette (Miaoying type): podium, lotus band, bowl, 13-ring spire, canopy, finial."""
        key = ("stupa", h, col, line)
        if key in self.cache:
            return self.cache[key]
        S = 2
        Hh = h * S
        Ww = int(Hh * 0.66)
        lay = Image.new("RGBA", (Ww, Hh), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        cx = Ww / 2

        def band(y0, y1, w0, w1=None):
            w1 = w0 if w1 is None else w1
            d.polygon([(cx - w0 * Hh / 2, y0 * Hh), (cx + w0 * Hh / 2, y0 * Hh), (cx + w1 * Hh / 2, y1 * Hh),
                       (cx - w1 * Hh / 2, y1 * Hh)], fill=col)

        lw = max(2, int(Hh * 0.006))
        band(0.86, 1.0, 0.64)
        band(0.775, 0.86, 0.56)
        band(0.74, 0.775, 0.44, 0.47)
        bowl = [(0.46, 0.30), (0.50, 0.42), (0.54, 0.49), (0.60, 0.52), (0.66, 0.50), (0.71, 0.46), (0.74, 0.41)]
        pts = [(cx - w * Hh / 2, y * Hh) for y, w in bowl] + [(cx + w * Hh / 2, y * Hh) for y, w in bowl[::-1]]
        d.polygon(pts, fill=col)
        band(0.42, 0.46, 0.27)
        band(0.085, 0.42, 0.085, 0.20)
        band(0.045, 0.085, 0.10, 0.25)
        band(0.0, 0.045, 0.03, 0.04)
        d.ellipse([cx - Hh * 0.025, -Hh * 0.01, cx + Hh * 0.025, Hh * 0.035], fill=col)
        # carved lines: 13 rings on the spire, podium and band edges
        for k in range(1, 14):
            y = 0.085 + (0.42 - 0.085) * k / 14
            hw = (0.085 + (0.20 - 0.085) * k / 14) * Hh / 2
            d.line([(cx - hw, y * Hh), (cx + hw, y * Hh)], fill=line, width=lw)
        for y, hw in ((0.46, 0.27), (0.74, 0.44), (0.775, 0.56), (0.86, 0.64), (0.42, 0.27)):
            d.line([(cx - hw * Hh / 2, y * Hh), (cx + hw * Hh / 2, y * Hh)], fill=line, width=lw)
        lay = lay.resize((Ww // S, h), Image.LANCZOS)
        self.cache[key] = lay
        return lay

    def stupa(self, img, cx, bottom, h, p, col, line):
        """Stupa that builds bottom-up over p (0..1)."""
        q = clamp(p)
        if q <= 0:
            return
        lay = self.stupa_lay(h, col, line)
        vis = max(1, int(lay.height * q))
        part = lay.crop((0, lay.height - vis, lay.width, lay.height))
        img.alpha_composite(part, (int(cx - lay.width / 2), int(bottom - vis)))

    def crowd(self, img, t, t0, col, drop_t=None, x0=252, y0=660, step=64, size=50):
        """10 x 10 grid of small figures popping in row by row; with drop_t the last 20 fall and fade."""
        for r in range(10):
            for c in range(10):
                tk = t0 + r * 0.05 + c * 0.012
                if t < tk:
                    continue
                x, y = x0 + c * step, y0 + r * step
                if drop_t is not None and r >= 8 and t >= drop_t:
                    u = p01(t, drop_t + (c + (r - 8) * 10) * 0.012, 0.45)
                    if u >= 1:
                        continue
                    y += 520 * u * u
                    fc = tuple(int(a_ + (b_ - a_) * u) for a_, b_ in zip(col, self.MUTED))
                    self.pop(img, self.head(size, fc), x, y, 1.0, a=1 - u)
                    continue
                self.person(img, x, y, t, tk, size=size, col=col)

    def walker(self, img, x, base, hpx, col):
        """Tiny standing person (head + body), hpx tall, feet on base."""
        d = ImageDraw.Draw(img)
        r = hpx * 0.13
        d.ellipse([x - r, base - hpx, x + r, base - hpx + 2 * r], fill=col)
        d.rounded_rectangle([x - hpx * 0.16, base - hpx + 2.2 * r, x + hpx * 0.16, base], radius=max(1, r * 0.6),
                            fill=col)

    def hat(self, img, x, y, size, col):
        """Pointed lama hat on top of a person() head at (x, y)."""
        top = y - size * 0.65 * 1.3 * 0.5
        d = ImageDraw.Draw(img)
        d.polygon([(x - size * 0.2, top + size * 0.06), (x, top - size * 0.3), (x + size * 0.2, top + size * 0.06)],
                  fill=col)

    def counter(self, img, text, cx, cy, size, col, s=1.0):
        key = ("ctr", text, size, col)
        if key not in self.cache:
            f = self.D(size)
            wdt = int(ImageDraw.Draw(img).textlength(text, font=f)) + 40
            lay = Image.new("RGBA", (wdt, int(size * 1.3)), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((wdt / 2, size * 1.05), text, font=f, fill=col, anchor="ms")
            self.cache[key] = lay
        self.pop(img, self.cache[key], cx, cy, s)

    def qmark(self, size):
        key = ("qm", size)
        if key not in self.cache:
            lay = Image.new("RGBA", (size, int(size * 1.2)), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((size / 2, size * 1.05), "?", font=self.D(size), fill=self.ACC, anchor="ms")
            self.cache[key] = lay
        return self.cache[key]

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        cues = {
            0: {"seventeen": "seventeen", "boy": "boy", "kathmandu0": "Kathmandu", "valley0": "valley",
                "crossed": "crossed", "himalaya0": "Himalaya", "work0": "work", "kublai0": "Kublai", "khan0": "Khan"},
            1: {"in1": "In", "twelve1": "twelve", "sixty": "sixty", "kublai1": "Kublai", "golden": "golden",
                "stupa1": "stupa", "tibet1": "Tibet", "his1": "His", "teacher": "teacher", "phagpa1": "Phagpa",
                "asked1": "asked", "nepal1": "Nepal", "hundred": "hundred", "artists": "artists"},
            2: {"nepal2": "Nepal", "sent2": "sent", "eighty": "eighty", "a2": "A", "named": "named",
                "araniko2": "Araniko", "asked2": "asked", "them2": "them", "the2": "The", "king2": "king",
                "too2": "too"},
            3: {"my3": "My", "body": "body", "young3": "young", "replied": "replied", "but3": "but", "mind": "mind",
                "not3": "not"},
            4: {"he4": "He", "finished": "finished", "stupa4": "stupa", "two4": "two", "years4": "years",
                "then4": "Then", "phagpa4": "Phagpa", "sent4": "sent", "kublai4": "Kublai", "court": "court"},
            5: {"in5": "In", "twelve5": "twelve", "built5": "built", "white": "White", "stupa5": "Stupa",
                "beijing": "Beijing", "almost": "Almost", "fiftyone": "fifty-one", "metres": "metres", "tall": "tall",
                "still": "still", "standing": "standing"},
            6: {"the6": "The", "famous": "famous", "portraits": "portraits", "kublai6": "Kublai", "wife": "wife",
                "chabi": "Chabi", "believed": "believed", "work6": "work", "too6": "too"},
            7: {"he7": "He", "died": "died", "china7": "China", "thirteen7": "thirteen", "head7": "head",
                "craftsmen": "craftsmen", "yet": "Yet", "nepals7": "Nepal's", "records": "records", "never": "never",
                "name7": "name", "him7": "him"},
            8: {"so8": "So", "who8": "who", "araniko8": "Araniko", "a8": "A", "nepali8": "Nepali",
                "teenager": "teenager", "master": "master", "builder": "builder", "empire8": "empire"},
            9: {"next": "Next", "shams": "Shamsuddin's", "raid": "raid", "thirteen9": "thirteen", "follow9": "Follow"},
        }
        for i, m in cues.items():
            for k, word in m.items():
                T[k] = w(i, word)
        T["young2b"] = w(2, "young", 1)   # "...said he was too young"
        T["end"] = T["follow9"] - 0.05
        self.T = T
        sc = self.scenes
        self.ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", "The eighty", "FROM THE VALLEY TO TIBET")
        self.ch2 = lambda img, t, t0: self.s_chapter(img, t, t0, "02", "The court", "BUILDER FOR THE KHAN")
        S = [
            (0.0, self.s_h_stupa),
            (0.3, self.s_h_kublai),
            (0.6, self.s_h_map),
            (0.9, self.s_h_statue),
            (1.2, self.s_h_stamp),
            (1.5, self.s_title),
            (T["boy"] - 0.1, self.s_boy),
            (T["in1"] - 0.1, self.s_kublai),
            (T["golden"] - 0.1, self.s_golden),
            (T["his1"] - 0.1, self.s_phagpa),
            (T["nepal1"] - 0.1, self.s_hundred),
            (sc[1][1] - 1.1, self.ch1),
            (T["nepal2"] - 0.1, self.s_eighty),
            (T["a2"] - 0.1, self.s_name),
            (T["the2"] - 0.1, self.s_king),
            (T["my3"] - 0.1, self.s_quote),
            (T["but3"] - 0.1, self.s_quote2),
            (T["he4"] - 0.1, self.s_trip),
            (sc[4][1] - 1.1, self.ch2),
            (T["in5"] - 0.1, self.s_white),
            (T["almost"] - 0.1, self.s_height),
            (T["the6"] - 0.1, self.s_port0),
            (T["kublai6"] - 0.1, self.s_port1),
            (T["chabi"] - 0.1, self.s_port2),
            (T["believed"] - 0.1, self.s_port3),
            (T["he7"] - 0.1, self.s_life),
            (T["yet"] - 0.1, self.s_records),
            (T["so8"] - 0.1, self.s_ask),
            (T["a8"] - 0.1, self.s_answer),
            (T["next"] - 0.1, self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.shots = S
        self.no_caps = [self.ch1, self.ch2, self.s_endcard]
        self.big = [sc[1][1] - 1.1, sc[4][1] - 1.1, T["end"]]

    # ================= hook montage, 5 shots x 0.3 s =================
    def s_h_stupa(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.HI)
        s = 0.9 + 0.12 * eob(p01(t, t0 - 0.1, 0.3), 1.6) + 0.1 * (t - t0)
        self.pop(img, self.stupa_lay(640, PAPER, FADED), 540, 800, s)
        self.ep_strip(img, t, self.DARK, self.INK)

    def s_h_kublai(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.ACC)
        self.photo_pin(img, "kublai.jpg", 540, 790, 520, 640, t, t0 - 0.1, tilt=-3, focus=(0.5, 0.25))
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_map(self, img, t, t0):
        cam = camera(30 * (1 + 0.4 * (t - t0)), *U(100.9, 33.8), oy=950)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], 1.0, self.ACC, a=0.5, edge=False)])
        self.sheet(img, lay)
        a, b = self.at(cam, *KTM), self.at(cam, *BEIJING)
        self.sweep_arrow(img, a, b, 0.45 + 2 * (t - t0), bend=0.22, width=12, head=40)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_statue(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        self.photo_pin(img, "statue.jpg", 540, 790, 470, 600, t, t0 - 0.1, tilt=3, focus=(0.5, 0.2))
        self.ep_strip(img, t, self.INK, self.ACC)

    def s_h_stamp(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        self.big_word(img, "1260 AD", 540, 780, t, t0, size=240, col=self.DARK, font="D")
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_title(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 2.6))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        # a ghost figure fills the card from the first frame
        self.person(lay, 540, 1060, t, t0 - 0.05, size=760, col=self.LAND)
        self.decode(lay, (540, 560), "AT THE AGE OF", t, t0, self.A(96), self.INK, track=4, cps=40, anchor="m")
        self.paint_stroke(lay, 200, 640, 680, 400, p01(t, T["seventeen"] - 0.3, 0.3), seed=9)
        self.big_word(lay, "17", 540, 850, t, T["seventeen"] - 0.1, size=400, col=self.DARK, font="D")
        self.black_box(lay, 540, 1150, "A BOY FROM NEPAL", t, T["seventeen"] + 0.55, size=70, bg=PAPER, fg=PINK)
        self.zoom_layer(img, lay, z)
        self.snaps(img, t, [(T["seventeen"] + 0.9, 1.05)], 540, 900)

    # ================= scene 0: act 1 hero map =================
    def s_boy(self, img, t, t0):
        """Valley -> over the Himalaya -> all the way to Kublai Khan's China."""
        T = self.T
        cam = self.rig(t, [(t0, 900, 85.33, 27.72), (t0, 760, 85.33, 27.74, 0.5),
                           (T["crossed"] - 0.1, 150, 86.6, 28.9, 0.9),
                           (T["work0"] - 0.1, 25, 100.9, 34.0, 1.0),
                           (T["khan0"] + 0.45, 27.5, 101.2, 34.4, 1.6)], oy=1000, drift=0.012)
        lay = self.paper_map(cam, self.nepal_fill(cam, 0.4 * clamp((300 - cam.scale) / 150)))
        self.valley_ink(lay, cam, p01(t, t0 + 0.1, 0.9), self.ACC, a=0.7)
        self.sheet(img, lay)
        self.terrain(img, cam)
        d = ImageDraw.Draw(img)
        x, y = self.at(cam, *KTM)
        bx, by = self.at(cam, *BEIJING)
        if cam.scale > 400:
            sc = cam.scale / 900
            self.person(img, x, y - 60 * sc, t, t0, size=int(190 * sc), col=PINK)
            self.frame_box(img, (x - 125 * sc, y - 200 * sc, x + 125 * sc, y + 80 * sc), t, t0 + 0.1)
            self.black_box(img, x, y + 170 * sc, "KATHMANDU VALLEY", t, T["kathmandu0"] - 0.1, size=50)
        else:
            d.ellipse([x - 11, y - 11, x + 11, y + 11], fill=self.ACC, outline=PINK, width=4)
        if t >= T["crossed"] - 0.1 and cam.scale > 60:
            self.crest(img, cam, t, T["crossed"] - 0.1, step=0.04)
        if T["himalaya0"] - 0.1 <= t < T["work0"]:
            hx, hy = self.at(cam, 85.4, 29.5)
            self.black_box(img, max(260, hx), hy, "THE HIMALAYA", t, T["himalaya0"] - 0.1, size=48)
        mid = (88.2, 31.0)
        if t >= T["crossed"] - 0.1:
            self.sweep_arrow(img, (x, y - 10), self.at(cam, *mid), p01(t, T["crossed"] - 0.1, 0.9), bend=0.2,
                             width=12, head=0 if t >= T["work0"] - 0.1 else 40)
        if t >= T["work0"] - 0.1:
            self.sweep_arrow(img, self.at(cam, *mid), (bx - 10, by + 6), p01(t, T["work0"] - 0.1, 1.0), bend=0.25,
                             width=12, head=40)
        if cam.scale < 60:
            self.mname(img, cam, "TIBET", 88.6, 32.6, t, T["work0"] + 0.2, 26)
            self.mname(img, cam, "CHINA", 106.5, 33.0, t, T["work0"] + 0.4, 30)
            self.mname(img, cam, "INDIA", 80.5, 23.5, t, T["work0"] + 0.5, 26)
        if t >= T["kublai0"] - 0.2:
            self.ppin(img, bx, by, t, T["kublai0"] - 0.2, "crown", size=96, up=130)
            self.ring(img, bx, by, t, T["kublai0"], r1=110)
            self.black_box(img, min(760, bx - 120), by - 230, "KUBLAI KHAN", t, T["kublai0"] - 0.1, size=60,
                           bg=self.ACC, fg=PINK)
        self.year_stamp(img, "1260s", 540, 430, t, T["khan0"] + 0.5, size=160)
        self.decode(img, (540, 1280), "MONGOL EMPEROR OF CHINA", t, T["khan0"] + 0.9, self.mono[34], PINK, track=4,
                    anchor="m", cps=40)

    # ================= scene 1 =================
    def s_kublai(self, img, t, t0):
        T = self.T
        self.archival_still(img, "kublai.jpg", t, t0, focus=(0.5, 0.3), z0=1.0, z1=1.12,
                            dur=max(1.0, T["golden"] - t0), sat=0.6, pan=(0, -30))
        self.year_stamp(img, "1260", 540, 430, t, T["twelve1"] - 0.1, size=170, fill=PAPER)
        self.black_box(img, 540, 1190, "KUBLAI KHAN", t, T["kublai1"] - 0.1, size=90, bg=self.ACC, fg=PINK)
        self.decode(img, (540, 1300), "GREAT KHAN OF THE MONGOLS", t, T["kublai1"] + 0.25, self.mono[34], PAPER,
                    track=4, anchor="m", cps=40)

    def s_golden(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 0)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 430), "KUBLAI WANTED", t, t0 + 0.05, self.mono[44], FADED, track=8, anchor="m",
                    cps=40)
        self.stupa(lay, 540, 1130, 560, ease(p01(t, t0, 0.8)), GOLD, GOLD_LINE)
        d = ImageDraw.Draw(lay)
        d.rectangle([150, 1130, 930, 1142], fill=PINK)
        self.big_word(lay, "A GOLDEN STUPA", 540, 1240, t, T["stupa1"] - 0.1, size=120, col=self.DARK)
        self.black_box(lay, 540, 1370, "IN TIBET", t, T["tibet1"] - 0.1, size=60, bg=self.ACC, fg=PINK)
        img.alpha_composite(lay)
        self.push(img, t, T["tibet1"] + 0.15, 1.09, 1.1)

    def s_phagpa(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 2.2))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.person(lay, 540, 780, t, t0, size=320, col=self.INK)
        if t >= t0 + 0.15:
            self.hat(lay, 540, 780, 320, self.ACC)
        self.frame_box(lay, (330, 520, 750, 1010), t, t0 + 0.12)
        self.decode(lay, (540, 440), "HIS TEACHER", t, T["teacher"] - 0.15, self.mono[44], self.SEC, track=8,
                    anchor="m", cps=40)
        self.paint_stroke(lay, 170, 1060, 740, 200, p01(t, T["phagpa1"] - 0.3, 0.35), seed=13)
        self.big_word(lay, "PHAGPA", 540, 1150, t, T["phagpa1"] - 0.1, size=170, col=self.DARK)
        self.decode(lay, (540, 1310), "TIBETAN LAMA · IMPERIAL PRECEPTOR", t, T["phagpa1"] + 0.4, self.mono[28],
                    self.INK, track=3, anchor="m", cps=50)
        self.zoom_layer(img, lay, z)
        self.snaps(img, t, [(T["asked1"] - 0.2, 1.06)], 540, 880)

    def s_hundred(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.HI)
        self.decode(img, (540, 420), "PHAGPA ASKED NEPAL FOR", t, t0, self.mono[34], PAPER, track=4, anchor="m",
                    cps=50)
        self.crowd(img, t, t0 + 0.05, PAPER)
        if t >= T["hundred"] - 0.1:
            s = 1.25 - 0.25 * eob(p01(t, T["hundred"] - 0.1, 4 / FPS), 1.8)
            self.counter(img, "100", 540, 545, 150, self.DARK, s)
        self.black_box(img, 540, 1340, "ARTISTS", t, T["artists"] - 0.1, size=70, bg=self.ACC, fg=PINK)
        self.snaps(img, t, [(T["artists"] + 0.15, 1.06)], 540, 900)

    # ================= scene 2 =================
    def s_eighty(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.HI)
        self.decode(img, (540, 420), "NEPAL COULD SEND", t, t0, self.mono[34], PAPER, track=4, anchor="m", cps=50)
        self.crowd(img, t, t0 - 2, PAPER, drop_t=T["eighty"] - 0.35)
        u = ease_in_out(p01(t, T["eighty"] - 0.3, 0.45))
        n = int(round(100 - 20 * u))
        self.counter(img, str(n), 540, 545, 150, self.ACC if n == 80 else self.DARK,
                     1.0 + 0.2 * (1 - eob(p01(t, T["eighty"] + 0.15, 4 / FPS), 1.8)) if n == 80 else 1.0)
        self.decode(img, (540, 1300), "KING JAYABHIMADEVA SENT ONLY 80", t, T["eighty"] + 0.3, self.mono[30], PAPER,
                    track=3, anchor="m", cps=50)
        self.snaps(img, t, [(T["eighty"] + 0.6, 1.06)], 540, 900)

    def s_name(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 1)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.photo_pin(lay, "statue.jpg", 540, 790, 390, 480, t, t0 - 0.05, tilt=3, focus=(0.5, 0.2), sat=0.5)
        self.decode(lay, (540, 440), "A YOUNG MAN NAMED", t, t0 + 0.05, self.mono[44], PINK, track=6, anchor="m",
                    cps=40)
        self.paint_stroke(lay, 150, 1080, 780, 190, p01(t, T["araniko2"] - 0.3, 0.35), seed=31)
        self.big_word(lay, "ARANIKO", 540, 1170, t, T["araniko2"] - 0.1, size=170, col=self.DARK)
        self.decode(lay, (540, 1290), "BORN 1245, KATHMANDU VALLEY", t, T["araniko2"] + 0.35, self.mono[30], PINK,
                    track=4, anchor="m", cps=50)
        self.black_box(lay, 540, 1380, "ASKED TO LEAD THEM", t, T["asked2"] - 0.1, size=54, bg=self.ACC, fg=PINK)
        img.alpha_composite(lay)
        if t < T["araniko2"] - 0.3:
            self.decode(img, (540, 1090), "A MODERN STATUE", t, t0 + 0.4, self.mono[22], FADED, track=4,
                        anchor="m", cps=50)
        self.credit(img, "statue.jpg", t, t0)
        self.snaps(img, t, [(T["them2"] + 0.3, 1.05), (T["them2"] + 1.0, 1.09)], 540, 900)

    def s_king(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        self.decode(img, (540, 470), "THE KING OF NEPAL SAID NO", t, t0 + 0.05, self.mono[34], self.SEC, track=4,
                    anchor="m", cps=40)
        self.person(img, 330, 790, t, t0, size=420, col=self.INK, crown=True)
        self.decode(img, (330, 1060), "KING JAYABHIMADEVA", t, T["king2"] - 0.1, self.mono[28], self.INK, track=2,
                    anchor="m", cps=40)
        self.person(img, 790, 880, t, t0 + 0.1, size=250, col=self.ACC)
        self.decode(img, (790, 1060), "ARANIKO, 17", t, t0 + 0.2, self.mono[28], self.ACC, track=3, anchor="m",
                    cps=40)
        self.stamp_box(img, "TOO YOUNG", 540, 1260, t, T["too2"] - 0.15, col=self.ACC, size=120, rot=-6)
        self.snaps(img, t, [(T["young2b"] + 0.5, 1.06), (T["young2b"] + 1.4, 1.11)], 540, 900)

    # ================= scene 3: the reply =================
    def s_quote(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 2.6))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        q = eob(p01(t, t0 - 0.05, 0.3), 1.6)
        if q > 0.01:
            self.pop(lay, self.quote_mark(), 230, 560, q)
        self.big_word(lay, "MY BODY", 540, 820, t, T["body"] - 0.15, size=180, col=self.DARK)
        self.big_word(lay, "IS YOUNG,", 540, 1010, t, T["young3"] - 0.15, size=180, col=PAPER)
        self.decode(lay, (540, 1190), "HE REPLIED", t, T["replied"] - 0.1, self.mono[44], self.DARK, track=8,
                    anchor="m", cps=40)
        self.zoom_layer(img, lay, z)

    def quote_mark(self):
        if "qmk" not in self.cache:
            lay = Image.new("RGBA", (360, 400), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((180, 380), "“", font=self.D(420), fill=self.DARK, anchor="ms")
            self.cache["qmk"] = lay
        return self.cache["qmk"]

    def s_quote2(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 0)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.big_word(lay, "BUT MY", 540, 690, t, t0, size=130, col=PINK)
        self.paint_stroke(lay, 160, 790, 760, 250, p01(t, T["mind"] - 0.3, 0.35), seed=17)
        self.big_word(lay, "MIND", 540, 910, t, T["mind"] - 0.1, size=240, col=self.DARK)
        self.big_word(lay, "IS NOT.", 540, 1140, t, T["not3"] - 0.1, size=150, col=self.ACC)
        self.decode(lay, (540, 1300), "AS TOLD IN THE CHINESE RECORDS", t, T["not3"] + 0.35, self.mono[30], FADED,
                    track=4, anchor="m", cps=50)
        img.alpha_composite(lay)
        self.snaps(img, t, [(T["not3"] + 0.6, 1.05), (T["not3"] + 1.4, 1.10)], 540, 930)

    # ================= scene 4: act 2 hero map, Tibet -> Kublai's court =================
    def s_trip(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 640, 88.02, 28.98), (t0, 540, 88.02, 28.98, 0.5),
                           (T["stupa4"] - 0.2, 700, 88.02, 28.95, 0.7),
                           (T["then4"] - 0.1, 30, 102.1, 35.6, 1.1),
                           (T["kublai4"] - 0.15, 120, 116.3, 41.0, 0.9),
                           (T["court"] + 0.55, 138, 116.3, 41.05, 1.8)], oy=1000, drift=0.018)
        lay = self.paper_map(cam, self.nepal_fill(cam, 0.3 * clamp((300 - cam.scale) / 150)))
        if cam.scale < 300:
            self.tibet_ink(lay, cam, 1.0, PINK, a=0.10)
        self.sheet(img, lay)
        d = ImageDraw.Draw(img)
        sx, sy = self.at(cam, *SAKYA)
        hx, hy = self.at(cam, *SHANGDU)
        bx, by = self.at(cam, *BEIJING)
        wide = t >= T["then4"] - 0.1
        if not wide:
            sc = cam.scale / 640
            self.stupa(img, sx, sy + 40 * sc, int(360 * sc), ease(p01(t, t0 + 0.05, 1.0)), GOLD, GOLD_LINE)
            d.ellipse([sx - 12, sy + 28 * sc, sx + 12, sy + 52 * sc], fill=PINK)
            self.black_box(img, sx, sy + 130 * sc, "SAKYA MONASTERY, TIBET", t, t0 + 0.1, size=48)
            self.year_stamp(img, "1261", 540, 430, t, t0 + 0.15, size=150)
            self.black_box(img, 540, 560, "2 YEARS OF WORK", t, T["two4"] - 0.1, size=60, bg=self.ACC, fg=PINK)
        else:
            d.ellipse([sx - 11, sy - 11, sx + 11, sy + 11], fill=GOLD, outline=PINK, width=4)
            if cam.scale < 60:
                self.mname(img, cam, "SAKYA", SAKYA[0], SAKYA[1] - 1.6, t, T["then4"] + 0.2, 26)
                self.mname(img, cam, "CHINA", 104.0, 33.0, t, T["then4"] + 0.4, 30)
                self.mname(img, cam, "TIBET", 89.0, 32.6, t, T["then4"] + 0.3, 26)
            self.sweep_arrow(img, (sx + 8, sy - 8), (hx - 12, hy + 8), p01(t, T["sent4"] - 0.25, 1.1), bend=0.22,
                             width=max(8, int(12 * min(1.0, cam.scale / 60))), head=40)
            if t < T["kublai4"]:
                self.black_box(img, 540, 470, "PHAGPA SENDS HIM ON", t, T["phagpa4"] - 0.1, size=60)
        if t >= T["sent4"]:
            d.ellipse([bx - 9, by - 9, bx + 9, by + 9], fill=PINK)
            if cam.scale > 90:
                self.decode(img, (bx + 30, by + 10), "TODAY'S BEIJING", t, T["kublai4"] + 0.4, self.mono[26], PINK,
                            track=4, cps=40)
        if t >= T["kublai4"] - 0.15:
            self.ppin(img, hx, hy, t, T["kublai4"] - 0.15, "crown", size=100, up=140)
            self.ring(img, hx, hy, t, T["kublai4"] + 0.1, r1=120)
            self.black_box(img, min(900, hx), hy - 250, "KUBLAI KHAN'S COURT", t, T["kublai4"] - 0.05, size=56,
                           bg=self.ACC, fg=PINK)
        if t >= T["court"] - 0.1:
            self.black_box(img, min(880, hx - 40), hy + 90, "SHANGDU (XANADU)", t, T["court"] - 0.1, size=52)
            self.decode(img, (300, 1230), "ARRIVED BY THE END OF", t, T["court"] + 0.4, self.mono[26], PINK,
                        track=3, anchor="m", cps=40)
            self.year_stamp(img, "1262", 300, 1320, t, T["court"] + 0.5, size=110)

    # ================= scene 5 =================
    def s_white(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        z = 1 + 0.07 * ease_in_out(p01(t, t0, 3.6))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.photo_pin(lay, "stupa.jpg", 540, 905, 570, 680, t, t0 - 0.05, tilt=-2, focus=(0.5, 0.2), sat=0.7)
        if t >= T["stupa5"] - 0.15:
            self.frame_box(lay, (310, 580, 770, 1010), t, T["stupa5"] - 0.15, col=self.ACC)
        self.black_box(lay, 540, 1305, "THE WHITE STUPA", t, T["white"] - 0.1, size=80, bg=self.ACC, fg=PINK)
        self.decode(lay, (540, 1400), "MIAOYING TEMPLE · BEIJING", t, T["beijing"] - 0.1, self.mono[34], self.INK,
                    track=4, anchor="m", cps=40)
        self.zoom_layer(img, lay, z)
        self.year_stamp(img, "1279", 540, 440, t, T["twelve5"] - 0.1, size=140, fill=self.INK)
        self.credit(img, "stupa.jpg", t, t0)

    def s_height(self, img, t, t0):
        """Silhouette compare: the stupa grows to 50.9 m beside a 1.7 m person."""
        T = self.T
        self.paper_flat(img, t, t0, 1)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        base, px_m = 1250, 13.6          # 50.9 m -> 692 px
        g = ease_in_out(p01(t, t0 + 0.05, 1.3))
        d.rectangle([90, base, 990, base + 10], fill=PINK)
        h = int(50.9 * px_m)
        self.stupa(lay, 450, base, h, g, PINK, FADED)
        # ruler, ticks every 10 m
        rx = 790
        top = base - h * g
        d.line([(rx, base), (rx, top)], fill=self.ACC, width=6)
        for m in range(10, 51, 10):
            yy = base - m * px_m
            if yy >= top:
                d.line([(rx - 16, yy), (rx + 16, yy)], fill=self.ACC, width=5)
                d.text((rx + 28, yy + 9), f"{m} M", font=self.mono[24], fill=FADED)
        val = 50.9 * g
        self.counter(lay, f"{val:.1f} M", 450, 450, 110, self.ACC if g >= 1 else PINK, 1.0)
        # the person: 1.7 m
        self.walker(lay, 930, base, 1.7 * px_m * 1.0 + 1, self.ACC)
        if t >= t0 + 0.6:
            dotted_line_draw(d, [(930, base - 40), (930, base - 160)], p01(t, t0 + 0.6, 0.4), self.ACC, width=5,
                             dash=10, gap=8, arrow=0)
            self.decode(lay, (930, base - 180), "1.7 M", t, t0 + 0.8, self.mono[30], PINK, track=2, anchor="m",
                        cps=40)
            self.decode(lay, (930, base - 215), "A PERSON", t, t0 + 0.8, self.mono[24], FADED, track=2, anchor="m",
                        cps=40)
        self.stamp_box(lay, "STILL STANDING", 540, 1350, t, T["still"] - 0.15, col=self.ACC, size=76, rot=-5)
        self.decode(lay, (540, 1450), "BEGUN 1279 · 747 YEARS AGO", t, T["standing"] + 0.3, self.mono[26], PINK,
                    track=3, anchor="m", cps=50)
        img.alpha_composite(lay)
        self.snaps(img, t, [(T["standing"] + 0.5, 1.05), (T["standing"] + 1.4, 1.09)], 540, 860)

    # ================= scene 6: the portraits (fast run) =================
    def s_port0(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        self.frame_box(img, (130, 560, 520, 1080), t, t0 + 0.02, col=self.INK)
        self.frame_box(img, (560, 560, 950, 1080), t, t0 + 0.12, col=self.INK)
        self.decode(img, (540, 470), "THE FAMOUS", t, T["famous"] - 0.1, self.A(90), self.INK, track=4, anchor="m",
                    cps=40)
        self.big_word(img, "PORTRAITS", 540, 1220, t, T["portraits"] - 0.1, size=150, col=self.ACC)
        self.snaps(img, t, [(T["portraits"] + 0.1, 1.05)], 540, 860)

    def s_port1(self, img, t, t0):
        T = self.T
        self.archival_still(img, "kublai.jpg", t, t0, focus=(0.5, 0.25), z0=1.08, z1=1.18, dur=1.4, sat=0.65)
        self.black_box(img, 540, 1250, "KUBLAI KHAN", t, t0 + 0.08, size=80, bg=self.ACC, fg=PINK)

    def s_port2(self, img, t, t0):
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 0.8))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.photo_pin(lay, "chabi.jpg", 540, 820, 520, 660, t, t0 - 0.05, tilt=3, focus=(0.5, 0.3), sat=0.65)
        self.black_box(lay, 540, 1260, "HIS WIFE, CHABI", t, t0 + 0.05, size=80, bg=self.DARK, fg=self.INK)
        self.zoom_layer(img, lay, z)
        self.credit(img, "chabi.jpg", t, t0)

    def s_port3(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 0)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.photo_pin(lay, "kublai.jpg", 320, 790, 360, 460, t, t0 - 0.05, tilt=-4, focus=(0.5, 0.25), sat=0.65)
        self.photo_pin(lay, "chabi.jpg", 760, 810, 360, 460, t, t0 + 0.05, tilt=3, focus=(0.5, 0.3), sat=0.65)
        self.decode(lay, (540, 470), "YUAN ALBUM · NATIONAL PALACE MUSEUM, TAIPEI", t, t0 + 0.2, self.mono[24],
                    PINK, track=2, anchor="m", cps=60)
        self.black_box(lay, 540, 1180, "BELIEVED TO BE", t, T["believed"] - 0.05, size=60)
        self.stamp_box(lay, "BY ARANIKO", 540, 1310, t, T["work6"] - 0.15, col=self.ACC, size=100, rot=-5)
        img.alpha_composite(lay)
        self.credit(img, "kublai.jpg", t, t0)
        self.snaps(img, t, [(T["too6"] + 0.4, 1.05), (T["too6"] + 1.3, 1.10)], 540, 900)

    # ================= scene 7 =================
    def s_life(self, img, t, t0):
        """Life line 1245 -> 1306: born in Nepal, court, White Stupa, died in China."""
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        pan = -30 * ease_in_out(p01(t, t0, 4.5))
        X = lambda yr: 200 + (yr - 1245) * 11.5 + pan
        d = ImageDraw.Draw(img)
        y = 920
        g = ease(p01(t, t0, 0.9))
        d.line([(X(1237), y), (X(1237) + (X(1314) - X(1237)) * g, y)], fill=self.MUTED, width=6)
        for yr in range(1240, 1314, 10):
            if X(yr) <= X(1237) + (X(1314) - X(1237)) * g:
                d.line([(X(yr), y - 14), (X(yr), y + 14)], fill=self.MUTED, width=4)
        gb = ease(p01(t, t0 + 0.15, 1.4))
        if gb > 0:
            d.rectangle([X(1245), y - 13, X(1245) + (X(1306) - X(1245)) * gb, y + 13], fill=self.ACC)
        marks = [(1245, "BORN, NEPAL", "house", t0 + 0.2, 1), (1262, "KUBLAI'S COURT", "crown", t0 + 0.45, -1),
                 (1279, "WHITE STUPA", "stupa", t0 + 0.7, 1), (1306, "DIED, CHINA", None, T["died"] - 0.1, -1)]
        for yr, lab, ic, tk, side in marks:
            if t < tk:
                continue
            s = eob(p01(t, tk, 0.3), 1.7)
            r = 20 * s
            x = X(yr)
            d.line([(x, y), (x, y + side * 55 * min(1, s))], fill=self.INK, width=4)
            d.ellipse([x - r, y - r, x + r, y + r], fill=self.INK, outline=self.DARK, width=5)
            yb = y + 120 if side > 0 else y - 105
            self.decode(img, (x, yb), str(yr), t, tk, self.A(56), self.INK, track=2, anchor="m", cps=40)
            self.decode(img, (x, yb + 40), lab, t, tk + 0.05, self.mono[26], self.SEC, track=2, anchor="m", cps=50)
            if ic and s > 0.05:
                iy = y + 215 if side > 0 else y - 190
                self.icon(d, ic, x, iy, 34 * min(s, 1.05), self.ACC)
        if t >= T["died"] - 0.1:
            self.ring(img, X(1306), y, t, T["died"] - 0.1, col=self.ACC, r1=90)
        self.year_stamp(img, "1306", 540, 470, t, T["thirteen7"] - 0.15, size=160, fill=self.INK)
        self.black_box(img, 540, 1290, "HEAD OF ALL THE EMPIRE'S CRAFTSMEN", t, T["head7"] - 0.1, size=52,
                       bg=self.ACC, fg=PINK)
        self.decode(img, (540, 1390), "FROM 1273 · YUAN HISTORY", t, T["craftsmen"] - 0.1, self.mono[30], self.SEC,
                    track=4, anchor="m", cps=40)
        self.snaps(img, t, [(T["thirteen7"] + 0.55, 1.04), (T["craftsmen"] + 0.45, 1.09)], 540, 900)
        self.push(img, t, T["craftsmen"] + 0.3, 1.09, 1.3)

    def s_records(self, img, t, t0):
        """Back in the valley: a lens sweeps the records; nothing names him."""
        T = self.T
        cam = self.rig(t, [(t0, 1300, 85.30, 27.70), (t0, 1450, 85.33, 27.70, 0.6),
                           (T["never"] - 0.1, 1150, 85.36, 27.71, 0.6),
                           (T["him7"] + 0.6, 980, 85.36, 27.72, 1.4)], oy=1000, drift=0.02)
        lay = self.paper_map(cam)
        self.valley_ink(lay, cam, 1.0, self.HI, a=0.5)
        self.sheet(img, lay)
        self.terrain(img, cam)
        d = ImageDraw.Draw(img)
        sc = cam.scale / 1300
        lf = self.leaf(300, 70, lines=3)
        for k, (dx, dy) in enumerate(((-0.08, 0.02), (0.0, 0.045), (0.07, -0.02), (0.1, 0.035), (-0.04, -0.05))):
            px, py = self.at(cam, KTM[0] + dx, KTM[1] + dy)
            s = eob(p01(t, t0 + 0.1 + k * 0.1, 0.3), 1.6)
            if s > 0.01:
                self.pop(img, lf.resize((int(130 * sc), int(30 * sc))), px, py, s)
        u = ease_in_out(p01(t, t0 + 0.3, max(0.8, T["never"] - t0 - 0.2)))
        lx, ly = self.at(cam, 85.20 + 0.28 * u, 27.70 + 0.05 * np.sin(u * np.pi * 2))
        R = 120 * sc
        d.ellipse([lx - R, ly - R, lx + R, ly + R], outline=PINK, width=10)
        d.line([(lx + R * 0.7, ly + R * 0.7), (lx + R * 1.5, ly + R * 1.5)], fill=PINK, width=18)
        self.black_box(img, 540, 1250, "NEPAL'S OWN RECORDS", t, T["nepals7"] - 0.1, size=56)
        self.black_box(img, 540, 1335, "NEVER NAME HIM", t, T["never"] - 0.1, size=60, bg=self.ACC, fg=PINK)
        self.decode(img, (540, 470), "CHRONICLES OF THE VALLEY", t, t0 + 0.2, self.mono[30], PINK, track=3,
                    anchor="m", cps=40)
        self.stamp_box(img, "ONLY IN CHINESE SOURCES", 540, 640, t, T["him7"] + 0.15, col=self.ACC, size=60, rot=-6)

    # ================= scene 8 =================
    def s_ask(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 2.4))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 700, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.decode(lay, (540, 1140), "WHO WAS", t, T["who8"] - 0.1, self.A(110), self.DARK, track=6, anchor="m",
                    cps=30)
        self.big_word(lay, "ARANIKO?", 540, 1290, t, T["araniko8"] - 0.1, size=150, col=PAPER)
        self.zoom_layer(img, lay, z)

    def s_answer(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 34, 100.85, 33.8), (t0, 27, 100.85, 33.9, 0.8),
                           (T["master"] - 0.25, 25, 100.85, 34.2, 0.9),
                           (T["empire8"] + 0.35, 27.5, 100.85, 34.6, 1.4),
                           (T["empire8"] + 1.9, 29, 100.85, 34.8, 1.5)], oy=1000, drift=0.006)
        lay = self.paper_map(cam, self.nepal_fill(cam, 0.55, p01(t, t0 + 0.1, 0.6)))
        self.sheet(img, lay)
        x, y = self.at(cam, *KTM)
        bx, by = self.at(cam, *BEIJING)
        self.sweep_arrow(img, (x + 6, y - 6), (bx - 10, by + 6), p01(t, t0 + 0.2, 1.1), bend=0.25, width=12, head=40)
        self.ppin(img, x, y, t, T["nepali8"] - 0.15, "house", size=80, up=110)
        self.ppin(img, bx, by, t, T["builder"] - 0.2, "stupa", size=100, up=140)
        if t >= T["builder"]:
            self.ring(img, bx, by, t, T["builder"], r1=120)
        self.black_box(img, 540, 470, "A NEPALI TEENAGER", t, T["nepali8"] - 0.1, size=64, bg=PINK, fg=PAPER)
        self.paint_stroke(img, 90, 1100, 900, 190, p01(t, T["master"] - 0.35, 0.4), seed=21)
        self.decode(img, (540, 1190), "MASTER BUILDER", t, T["master"] - 0.2, self.A(110), self.DARK, track=6,
                    anchor="m", cps=30)
        self.black_box(img, 540, 1360, "OF AN EMPIRE", t, T["empire8"] - 0.15, size=64, bg=PINK, fg=PAPER)
        self.decode(img, (540, 560), "1245 - 1306", t, T["empire8"] + 1.0, self.mono[34], PINK, track=6, anchor="m",
                    cps=40)

    # ================= outro =================
    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 470), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8, anchor="m")
        # a Nepal silhouette with a raid arrow from the south-east (Bengal side), no labels
        cam = camera(82, *U(84.4, 28.3), oy=1010)
        m = self._mask(cam, self.geo["Nepal"])
        a = ease(p01(t, t0 + 0.1, 0.5))
        img.paste(Image.new("RGBA", (W, H), lerp(self.DARK, self.LAND, 0.6 * a) + (255,)), (0, 0), m)
        kx, ky = self.at(cam, *KTM)
        self.sweep_arrow(img, (kx + 330, ky + 260), (kx + 14, ky + 14), p01(t, T["raid"] - 0.3, 0.7), bend=-0.2,
                         width=14, head=46)
        if t >= T["raid"] + 0.3:
            self.ring(img, kx, ky, t, T["raid"] + 0.3, col=self.ACC, r1=120)
        self.typed(img, 540, 690, ["SHAMSUDDIN'S"], t, T["shams"] - 0.2, self.A(110), fill=self.INK, cps=30,
                   anchor="m", cursor=False)
        self.big_word(img, "RAID", 540, 810, t, T["raid"] - 0.1, size=120, col=self.ACC)
        self.year_stamp(img, "1349", 300, 1230, t, T["thirteen9"] - 0.15, size=130, fill=self.INK)
        self.snaps(img, t, [(T["shams"] + 0.3, 1.04), (T["raid"] + 0.5, 1.08), (T["thirteen9"] + 0.8, 1.12)],
                   540, 900)
