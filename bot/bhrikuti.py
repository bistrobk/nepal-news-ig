"""Paper-map look for ep6 (h06-bhrikuti), "look": "bhrikuti" in the script JSON.

Reuses the ep5 kit (bot/manadeva.py): credited photos, head silhouettes, slower pacing,
chapter cards placed in the silent pause between scenes. New: a Kathmandu -> Lhasa route over a
ridge line of the Himalaya, a distance line, and a rough Tibet ink blob (not a border).
The story is told as Tibetan tradition; the script says so on screen.
"""
import numpy as np
from PIL import Image, ImageDraw

from bot.ashoka import PAPER, PINK, FADED, eob
from bot.explainer import W, H, FPS, camera, dotted_line_draw, ease_in_out
from bot.kirat import KTM, blob
from bot.manadeva import ManadevaExplainer
from bot.motion import U, lerp, p01
from bot.reel import clamp, ease

LHASA = (91.11, 29.65)
CREST = [(81.0, 30.1), (82.2, 29.75), (83.4, 29.25), (84.5, 28.75), (85.5, 28.3), (86.5, 28.05), (87.5, 27.95),
         (88.1, 27.9)]


class BhrikutiExplainer(ManadevaExplainer):
    EP = "EP 6 · HISTORY OF NEPAL"
    EP_SUB = "TIBETAN TRADITION · 600s AD"
    NEXT_LINE = "NEXT: AMSHUVERMA"

    def __init__(self, script, scenes, caps, end, spoken=None):
        super().__init__(script, scenes, caps, end, spoken)
        self.tibet = blob(88.4, 31.1, 4.6, 1.5, seed=12)

    # ---------- helpers ----------
    def tibet_ink(self, lay, cam, p, col, a=0.5):
        self.ink_spread([self.tibet], (90.0, 30.6), p, col, a, seed=6)(lay, cam, Image.new("L", (W, H), 255))

    def crest(self, img, cam, t, t0, col=None, step=0.06, size=1.0):
        """Mountain chevrons pop one by one along the Himalayan crest (map-locked)."""
        col = col or PINK
        d = ImageDraw.Draw(img)
        pts = []
        for a, b in zip(CREST, CREST[1:]):
            for u in np.linspace(0, 1, 4, endpoint=False):
                pts.append((a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u))
        sc = clamp(cam.scale / 250, 0.5, 2.0) * size
        for k, (lon, lat) in enumerate(pts):
            s = eob(p01(t, t0 + k * step, 0.25), 1.8)
            if s <= 0.01:
                continue
            x, y = cam(*U(lon, lat))
            h = 26 * sc * s
            d.polygon([(x - h * 1.1, y + h * 0.5), (x, y - h * 0.8), (x + h * 1.1, y + h * 0.5)], fill=col)
            d.polygon([(x - h * 0.25, y - h * 0.4), (x, y - h * 0.8), (x + h * 0.25, y - h * 0.4)], fill=PAPER)

    def buddha(self, size, col):
        """Seated figure silhouette with a halo (statue shape, no detail)."""
        key = ("buddha", size, col)
        if key not in self.cache:
            S = size * 2
            lay = Image.new("RGBA", (S, int(S * 1.2)), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            d.ellipse([S * .18, S * .02, S * .82, S * .66], outline=col, width=int(S * .04))
            d.ellipse([S * .38, S * .14, S * .62, S * .40], fill=col)
            d.ellipse([S * .45, S * .08, S * .55, S * .18], fill=col)
            d.polygon([(S * .34, S * .42), (S * .66, S * .42), (S * .76, S * .86), (S * .24, S * .86)], fill=col)
            d.ellipse([S * .12, S * .78, S * .88, S * 1.0], fill=col)
            d.rectangle([S * .2, S * 1.0, S * .8, S * 1.16], fill=col)
            self.cache[key] = lay.resize((size, int(size * 1.2)), Image.LANCZOS)
        return self.cache[key]

    def stamp_box(self, img, text, cx, cy, t, t0, col=None, size=110, rot=-8):
        """Rubber-stamp slam: framed caps, slight rotation, 1.6 -> 1 with overshoot."""
        if t < t0:
            return
        col = col or self.ACC
        key = ("stampbox", text, size, col, rot)
        if key not in self.cache:
            f = self.A(size)
            d0 = ImageDraw.Draw(img)
            wdt = int(d0.textlength(text, font=f)) + 80
            lay = Image.new("RGBA", (wdt, int(size * 1.6)), (0, 0, 0, 0))
            ld = ImageDraw.Draw(lay)
            ld.rectangle([8, 8, wdt - 8, lay.height - 8], outline=col, width=10)
            ld.text((wdt / 2, size * 1.22), text, font=f, fill=col, anchor="ms")
            self.cache[key] = lay.rotate(rot, resample=3, expand=True)
        u = p01(t, t0, 0.3)
        self.pop(img, self.cache[key], cx, cy, 1.6 - 0.6 * eob(u, 1.6), a=clamp(u * 3))

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        cues = {
            0: {"princess0": "princess", "kathmandu0": "Kathmandu", "valley0": "valley", "crossing": "crossing",
                "himalaya0": "Himalaya", "marry": "marry", "king0": "king", "tibet0": "Tibet"},
            1: {"this1": "This", "tibetan1": "Tibetan", "tradition1": "tradition", "her1": "Her", "name1": "name",
                "bhrikuti": "Bhrikuti"},
            2: {"the2": "The", "songtsen": "Songtsen", "gampo": "Gampo", "in2": "In", "six2": "six",
                "united": "united", "empire": "empire", "also": "also", "china": "China"},
            3: {"the3": "The", "texts3": "texts", "father3": "father", "amshuverma3": "Amshuverma", "ruler": "ruler",
                "valley3": "valley"},
            4: {"kathmandu4": "Kathmandu", "lhasa4": "Lhasa", "six4": "six", "kilometres": "kilometres",
                "straight": "straight", "across": "across", "himalaya4": "Himalaya"},
            5: {"she5": "She", "said5": "said", "brought": "brought", "statues": "statues", "buddha": "Buddha",
                "nepali5": "Nepali", "craftsmen": "craftsmen"},
            6: {"tradition6": "Tradition", "founded": "founded", "jokhang": "Jokhang", "lhasa6": "Lhasa",
                "today": "Today", "world": "World", "heritage": "Heritage"},
            7: {"but7": "But", "no7": "no", "inscription": "inscription", "names": "names", "story": "story",
                "texts7": "texts", "centuries": "centuries", "later": "later"},
            8: {"so8": "So", "real": "real", "we8": "We", "sure": "sure", "but8": "But", "tibetans": "Tibetans",
                "honour": "honour", "nepali8": "Nepali", "queen": "queen"},
            9: {"next": "Next", "amshuverma9": "Amshuverma", "father9": "father", "follow9": "Follow"},
        }
        for i, m in cues.items():
            for k, word in m.items():
                T[k] = w(i, word)
        T["end"] = T["follow9"] - 0.05
        self.T = T
        sc = self.scenes
        self.ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", "The marriage", "A KING IN TIBET")
        self.ch2 = lambda img, t, t0: self.s_chapter(img, t, t0, "02", "The journey", "OVER THE HIMALAYA")
        S = [
            (0.0, self.s_h_ridge),
            (0.3, self.s_h_map),
            (0.6, self.s_h_person),
            (0.9, self.s_h_photo),
            (1.2, self.s_h_stamp),
            (1.5, self.s_title),
            (T["princess0"] - 0.1, self.s_cross),
            (T["this1"] - 0.05, self.s_texts),
            (T["her1"] - 0.1, self.s_name),
            (sc[1][1] - 1.1, self.ch1),
            (T["the2"] - 0.05, self.s_statues),
            (T["in2"] - 0.1, self.s_empire),
            (T["the3"] - 0.05, self.s_father),
            (sc[3][1] - 1.1, self.ch2),
            (T["kathmandu4"] - 0.1, self.s_route),
            (T["she5"] - 0.05, self.s_cargo),
            (T["tradition6"] - 0.05, self.s_jokhang),
            (T["but7"] - 0.05, self.s_search),
            (T["story"] - 0.1, self.s_gap),
            (T["so8"] - 0.05, self.s_ask),
            (T["but8"] - 0.05, self.s_answer),
            (T["next"] - 0.05, self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.shots = S
        self.no_caps = [self.ch1, self.ch2, self.s_endcard]
        self.big = [sc[1][1] - 1.1, sc[3][1] - 1.1, T["end"]]

    # ================= hook, 5 shots x 0.3 s =================
    def s_h_ridge(self, img, t, t0):
        self.bg(img, t, t0, col=self.HI)
        d = ImageDraw.Draw(img)
        self.ridge(d, 60, 1020, 980, 0.75 + 0.8 * (t - t0), self.DARK, 16, seed=3)
        self.ridge(d, 60, 1020, 1120, 0.7 + 0.8 * (t - t0), self.SEC, 9, seed=8)
        x = 200 + 900 * (t - t0)
        d.ellipse([x - 16, 870 - 16, x + 16, 870 + 16], fill=self.ACC)
        self.ep_strip(img, t, self.DARK, self.INK)

    def s_h_map(self, img, t, t0):
        cam = camera(170 * (1 + 0.4 * (t - t0)), *U(88.2, 28.8), oy=880)
        lay = self.paper_map(cam)
        self.sheet(img, lay)
        a, b = self.at(cam, *KTM), self.at(cam, *LHASA)
        self.sweep_arrow(img, a, b, 0.5 + 2 * (t - t0), bend=0.25, width=12, head=40)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_person(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        self.person(img, 540, 800, t, t0 - 0.2, size=330, col=self.ACC, crown=True)
        self.ep_strip(img, t, self.INK, self.ACC)

    def s_h_photo(self, img, t, t0):
        self.paper_flat(img, t, t0, 1)
        self.photo_pin(img, "potala.jpg", 540, 800, 760, 520, t, t0, tilt=3)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_stamp(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        self.big_word(img, "600s AD", 540, 780, t, t0, size=230, col=self.DARK, font="D")
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_title(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 2.4))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 690), "A PRINCESS", t, t0, self.A(130), self.INK, track=4, cps=40, anchor="m")
        self.paint_stroke(lay, 150, 745, 780, 220, p01(t, t0 + 0.12, 0.3), seed=9)
        self.big_word(lay, "CROSSES", 540, 855, t, t0 + 0.2, size=200, col=self.DARK)
        self.big_word(lay, "THE HIMALAYA", 540, 1060, t, t0 + 0.4, size=150, col=self.INK)
        self.zoom_layer(img, lay, z)

    # ================= scene 0: mid-scene hero map =================
    def s_cross(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 900, 85.33, 27.72), (t0, 760, 85.33, 27.74, 0.5),
                           (T["crossing"] - 0.15, 260, 85.8, 28.6, 0.9),
                           (T["marry"] - 0.2, 150, 88.0, 29.2, 0.9),
                           (T["tibet0"] + 0.3, 195, 89.2, 29.5, 2.0)], oy=1020, drift=0.02)
        lay = self.paper_map(cam)
        self.valley_ink(lay, cam, p01(t, t0 + 0.1, 0.9), self.ACC, a=0.7)
        self.tibet_ink(lay, cam, p01(t, T["tibet0"] - 0.2, 1.2), self.HI, a=0.45)
        self.sheet(img, lay)
        self.terrain(img, cam)
        x, y = self.at(cam, *KTM)
        lx, ly = self.at(cam, *LHASA)
        if cam.scale > 450:
            self.black_box(img, x, y + 170, "KATHMANDU VALLEY", t, T["kathmandu0"], size=50)
        else:
            ImageDraw.Draw(img).ellipse([x - 11, y - 11, x + 11, y + 11], fill=PINK)
        if t >= T["crossing"] - 0.1:
            self.crest(img, cam, t, T["crossing"] - 0.1, step=0.04)
        if t >= T["himalaya0"] - 0.1:
            hx, hy = self.at(cam, 85.6, 29.45)
            self.black_box(img, max(260, hx), hy, "THE HIMALAYA", t, T["himalaya0"] - 0.1, size=48)
        tip = (lx, ly) if t >= T["marry"] - 0.2 else self.at(cam, 85.9, 29.2)
        u = p01(t, T["crossing"] - 0.1, 1.0) if t < T["marry"] - 0.2 else 1.0
        self.sweep_arrow(img, (x, y - 10), tip, u, bend=0.2, width=12, head=40)
        if t >= T["tibet0"] - 0.15:
            ImageDraw.Draw(img).ellipse([lx - 12, ly - 12, lx + 12, ly + 12], fill=self.ACC, outline=PINK, width=4)
            self.ring(img, lx, ly, t, T["tibet0"] - 0.1, r1=110)
            self.black_box(img, lx - 60, ly - 120, "TIBET", t, T["tibet0"] - 0.1, size=56)
            self.decode(img, (lx, ly + 60), "LHASA", t, T["tibet0"] + 0.2, self.mono[30], PINK, track=6, anchor="m")
        if t >= T["marry"] - 0.1:
            self.black_box(img, 540, 470, "TO MARRY THE KING", t, T["marry"] - 0.1, size=56, bg=self.ACC, fg=PINK)

    # ================= scene 1 =================
    def s_texts(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        lf = self.leaf(860, 150, lines=5)
        for k, (yy, dl) in enumerate(((680, 0.0), (860, 0.1), (1040, 0.2), (1220, 0.3))):
            q = eob(p01(t, t0 + dl, 0.4), 1.4)
            x = 540 + (1 - q) * (900 if k % 2 == 0 else -900) + (t - t0) * (12 if k % 2 else -12)
            img.alpha_composite(lf, (int(x - lf.width / 2), int(yy - lf.height / 2)))
        self.black_box(img, 540, 500, "TIBETAN TRADITION", t, T["tibetan1"] - 0.1, size=62, bg=self.ACC, fg=PINK)
        self.decode(img, (540, 1340), "HOW THE STORY IS TOLD", t, T["tradition1"] + 0.1, self.mono[34], self.SEC,
                    track=6, anchor="m", cps=40)

    def s_name(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 0)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 3.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.person(lay, 540, 720, t, t0, size=320, col=PINK, crown=True)
        self.frame_box(lay, (320, 450, 760, 960), t, t0 + 0.12)
        self.decode(lay, (540, 390), "HER NAME", t, T["name1"] - 0.15, self.mono[44], PINK, track=8, anchor="m")
        self.paint_stroke(lay, 140, 1040, 800, 200, p01(t, T["bhrikuti"] - 0.25, 0.4), seed=31)
        self.big_word(lay, "BHRIKUTI", 540, 1130, t, T["bhrikuti"] - 0.05, size=180, col=self.DARK)
        self.zoom_layer(img, lay, z)

    # ================= scene 2 =================
    def s_statues(self, img, t, t0):
        T = self.T
        self.archival_still(img, "statues.jpg", t, t0, focus=(0.5, 0.4), z0=1.0, z1=1.10,
                            dur=max(1.0, T["in2"] - t0), sat=0.6)
        if t >= T["songtsen"] - 0.15:
            self.frame_box(img, (330, 560, 750, 1140), t, T["songtsen"] - 0.15, col=self.ACC)
        self.black_box(img, 540, 1250, "SONGTSEN GAMPO", t, T["songtsen"] - 0.1, size=70)
        self.decode(img, (540, 470), "STATUES OF THE KING AND QUEENS", t, t0 + 0.2, self.mono[30], PAPER, track=3,
                    anchor="m", cps=40)

    def s_empire(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 110, 88.0, 30.5), (t0, 130, 88.5, 30.3, 0.6),
                           (T["empire"] + 0.3, 120, 89.2, 30.6, 1.6),
                           (T["china"] - 0.2, 105, 91.0, 31.0, 0.9)], oy=1000, drift=0.02)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], 1.0, self.ACC, a=0.25, edge=False)])
        self.tibet_ink(lay, cam, p01(t, T["united"] - 0.2, 1.3), self.HI, a=0.6)
        self.sheet(img, lay)
        lx, ly = self.at(cam, *LHASA)
        ImageDraw.Draw(img).ellipse([lx - 11, ly - 11, lx + 11, ly + 11], fill=PINK)
        self.mname(img, cam, "LHASA", LHASA[0], LHASA[1] - 0.9, t, t0 + 0.2, 26)
        nx, ny = self.at(cam, 84.0, 28.3)
        self.mname(img, cam, "NEPAL", 84.0, 27.7, t, t0 + 0.3, 26)
        _ = nx, ny
        sx, sy = self.at(cam, 88.6, 33.4)
        if t < T["six2"] - 0.1:
            pass
        else:
            self.year_stamp(img, "600s AD", 540, max(330, sy - 120), t, T["six2"] - 0.1, size=170)
        if t >= T["empire"] - 0.15:
            ex, ey = self.at(cam, 88.6, 31.3)
            self.black_box(img, ex, ey, "TIBETAN EMPIRE", t, T["empire"] - 0.15, size=52, bg=self.HI, fg=PAPER)
        if t >= T["also"] - 0.1:
            cx, cy = W + 60, ly - 40
            self.sweep_arrow(img, (cx, cy + 260), (lx + 20, ly + 10), p01(t, T["also"] - 0.1, 1.4), col=PINK,
                             bend=-0.2, width=11, head=38)
            self.black_box(img, 540, 1190, "A PRINCESS FROM CHINA", t, T["china"] - 0.1, size=52, bg=self.SEC,
                           fg=PINK)
            self.black_box(img, 540, 1275, "+ ONE FROM NEPAL", t, T["china"] + 0.4, size=52, bg=self.ACC, fg=PINK)

    # ================= scene 3 =================
    def s_father(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 1)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 5.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 420), "THE TIBETAN TEXTS SAY", t, t0 + 0.05, self.mono[34], FADED, track=6,
                    anchor="m", cps=40)
        self.person(lay, 340, 740, t, T["father3"] - 0.2, size=290, col=PINK, crown=True)
        self.person(lay, 780, 800, t, t0 + 0.1, size=200, col=self.ACC)
        self.decode(lay, (780, 970), "BHRIKUTI", t, t0 + 0.2, self.mono[34], PINK, track=6, anchor="m")
        if t >= T["father3"]:
            d = ImageDraw.Draw(lay)
            dotted_line_draw(d, [(470, 760), (580, 720), (690, 780)], p01(t, T["father3"], 0.6), PINK, width=7,
                             dash=14, gap=10, arrow=26)
            self.decode(lay, (580, 680), "FATHER", t, T["father3"] + 0.1, self.mono[30], PINK, track=6, anchor="m")
        self.paint_stroke(lay, 100, 1020, 760, 190, p01(t, T["amshuverma3"] - 0.25, 0.4), seed=41)
        self.big_word(lay, "AMSHUVERMA", 480, 1110, t, T["amshuverma3"] - 0.05, size=150, col=self.DARK)
        self.black_box(lay, 540, 1300, "RULER OF THE VALLEY", t, T["ruler"] - 0.1, size=56)
        self.zoom_layer(img, lay, z)

    # ================= scene 4: act 2 hero, the route =================
    def s_route(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 700, 85.33, 27.72), (t0, 560, 85.4, 27.8, 0.5),
                           (T["lhasa4"] - 0.2, 135, 88.2, 28.9, 1.0),
                           (T["across"] - 0.15, 150, 88.0, 28.8, 1.2),
                           (T["himalaya4"] + 0.2, 162, 88.3, 28.75, 2.0)], oy=1000, drift=0.018)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], 1.0, self.ACC, a=0.12, edge=False)])
        self.valley_ink(lay, cam, 1.0, self.ACC, a=0.7)
        self.tibet_ink(lay, cam, 1.0, self.HI, a=0.18)
        self.sheet(img, lay)
        self.terrain(img, cam)
        d = ImageDraw.Draw(img)
        x, y = self.at(cam, *KTM)
        lx, ly = self.at(cam, *LHASA)
        d.ellipse([x - 12, y - 12, x + 12, y + 12], fill=self.ACC, outline=PINK, width=4)
        self.black_box(img, max(200, x + 40), y + 90, "KATHMANDU", t, t0 + 0.05, size=46)
        if t >= T["lhasa4"] - 0.1:
            d.ellipse([lx - 12, ly - 12, lx + 12, ly + 12], fill=self.ACC, outline=PINK, width=4)
            self.ring(img, lx, ly, t, T["lhasa4"] + 0.3, r1=100)
            self.black_box(img, min(940, lx), ly - 90, "LHASA", t, T["lhasa4"] + 0.2, size=46)
        if t >= T["six4"] - 0.3:
            dotted_line_draw(d, [(x, y), (lx, ly)], p01(t, T["six4"] - 0.3, 0.8), PINK, width=7, dash=16, gap=12,
                             arrow=0)
            mx, my = (x + lx) / 2, (y + ly) / 2
            self.black_box(img, mx, my - 70, "≈600 KM", t, T["kilometres"] - 0.2, size=72, bg=self.ACC, fg=PINK)
            self.decode(img, (mx, my + 30), "STRAIGHT LINE", t, T["straight"] - 0.1, self.mono[30], PINK, track=6,
                        anchor="m", cps=40)
        if t >= T["across"] - 0.2:
            self.crest(img, cam, t, T["across"] - 0.2, step=0.05, size=1.1)
        if t >= T["himalaya4"] - 0.1:
            self.black_box(img, 540, 1250, "THE HIMALAYA", t, T["himalaya4"] - 0.1, size=50)

    # ================= scene 5 =================
    def s_cargo(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        drift = 30 * (t - t0)
        d = ImageDraw.Draw(img)
        self.decode(img, (540, 430), "SHE IS SAID TO HAVE BROUGHT", t, t0 + 0.05, self.mono[34], self.SEC,
                    track=4, anchor="m", cps=40)
        for k in range(3):
            s = eob(p01(t, T["statues"] - 0.2 + k * 0.1, 0.3), 1.6)
            if s > 0.01:
                self.pop(img, self.buddha(200 if k == 1 else 150, self.ACC if k == 1 else self.INK),
                         300 + k * 240 + drift, 720 if k == 1 else 750, s)
        self.black_box(img, 540, 930, "STATUES OF THE BUDDHA", t, T["statues"] - 0.1, size=52, bg=self.ACC, fg=PINK)
        for k in range(5):
            tk = T["craftsmen"] - 0.3 + k * 0.08
            if t >= tk:
                self.person(img, 220 + k * 160 + drift, 1150, t, tk, size=110, col=self.INK)
        if t >= T["craftsmen"] - 0.1:
            self.black_box(img, 540, 1300, "NEPALI CRAFTSMEN", t, T["craftsmen"] - 0.1, size=52)
        if t >= T["brought"]:
            dotted_line_draw(d, [(80, 1040), (1000, 1040)], p01(t, T["brought"], 1.2), self.MUTED, width=6, dash=14,
                             gap=10, arrow=26)
            self.decode(img, (1000, 1010), "TO LHASA", t, T["brought"] + 0.8, self.mono[26], self.MUTED, track=4,
                        anchor="r")

        self.push(img, t, T["craftsmen"] - 0.3, 1.10, 3.0)

    # ================= scene 6 =================
    def s_jokhang(self, img, t, t0):
        T = self.T
        self.archival_still(img, "jokhang.jpg", t, t0, focus=(0.5, 0.5), z0=1.0, z1=1.12,
                            dur=max(1.0, T["but7"] - t0), sat=0.6, pan=(0, -30))
        self.black_box(img, 540, 1130, "THE JOKHANG TEMPLE", t, T["jokhang"] - 0.15, size=72)
        self.pill(img, 540, 1225, "LHASA · FOUNDED 7TH CENTURY", t, T["lhasa6"] - 0.1, self.INK, PINK, size=28)
        self.black_box(img, 540, 470, "TRADITION SAYS SHE FOUNDED IT", t, T["founded"] - 0.15, size=40)
        if t >= T["world"] - 0.2:
            self.stamp_box(img, "WORLD HERITAGE", 540, 760, t, T["world"] - 0.2, col=self.ACC, size=96, rot=-7)
            self.decode(img, (540, 905), "UNESCO · 2000", t, T["heritage"], self.mono[34], PAPER, track=6,
                        anchor="m", cps=40)

    # ================= scene 7 =================
    def s_search(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 1300, 85.30, 27.70), (t0, 1450, 85.33, 27.70, 0.6),
                           (T["names"] - 0.1, 1150, 85.36, 27.71, 0.6)], oy=1000, drift=0.02)
        lay = self.paper_map(cam)
        self.valley_ink(lay, cam, 1.0, self.HI, a=0.5)
        self.sheet(img, lay)
        self.terrain(img, cam)
        d = ImageDraw.Draw(img)
        sc = cam.scale / 1300
        for k, (dx, dy) in enumerate(((-0.08, 0.02), (0.0, 0.04), (0.06, -0.02), (0.1, 0.03), (-0.04, -0.05))):
            px, py = self.at(cam, KTM[0] + dx, KTM[1] + dy)
            s = eob(p01(t, t0 + 0.1 + k * 0.1, 0.3), 1.6)
            if s > 0.01:
                self.pop(img, self.pillar_lay(300).resize((int(30 * sc), int(100 * sc))), px, py - 40 * sc, s)
        u = ease_in_out(p01(t, t0 + 0.3, max(0.8, T["story"] - t0 - 0.4)))
        lx, ly = self.at(cam, 85.20 + 0.28 * u, 27.70 + 0.05 * np.sin(u * np.pi * 2))
        R = 120 * sc
        d.ellipse([lx - R, ly - R, lx + R, ly + R], outline=PINK, width=10)
        d.line([(lx + R * 0.7, ly + R * 0.7), (lx + R * 1.5, ly + R * 1.5)], fill=PINK, width=18)
        self.black_box(img, 540, 1250, "NO NEPALI INSCRIPTION", t, T["inscription"] - 0.15, size=56)
        self.black_box(img, 540, 1330, "NAMES HER", t, T["names"] - 0.1, size=56, bg=self.ACC, fg=PINK)
        self.decode(img, (540, 470), "LICCHAVI STONES OF THE VALLEY", t, t0 + 0.2, self.mono[30], PINK, track=3,
                    anchor="m", cps=40)

    def s_gap(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        pan = -280 * (1 - ease_in_out(p01(t, t0 + 0.1, 1.4)))
        X = lambda v: v + pan
        d = ImageDraw.Draw(img)
        y = 1000
        d.line([(X(-400), y), (X(1700), y)], fill=self.MUTED, width=6)
        for k in range(-3, 14):
            d.line([(X(k * 120), y - 14), (X(k * 120), y + 14)], fill=self.MUTED, width=4)
        d.rectangle([X(230) - 8, y - 70, X(230) + 8, y + 70], fill=self.ACC)
        self.black_box(img, X(230), y + 130, "600s: BHRIKUTI", t, t0 + 0.05, size=46, bg=self.ACC, fg=PINK)
        lf = self.leaf(300, 70, lines=3)
        for k in range(3):
            q = eob(p01(t, T["texts7"] - 0.2 + k * 0.1, 0.3), 1.6)
            if q > 0.01:
                self.pop(img, lf, X(820), y - 110 - k * 85, q)
        self.black_box(img, X(820), y + 130, "TIBETAN TEXTS", t, T["texts7"] - 0.1, size=46)
        dotted_line_draw(d, [(X(700), y - 40), (X(300), y - 40)], p01(t, T["centuries"] - 0.2, 1.0), self.ACC,
                         width=7, dash=16, gap=12, arrow=26)
        self.big_word(img, "CENTURIES LATER", 540, 450, t, T["centuries"] - 0.05, size=120, col=self.INK)
        self.decode(img, (540, 560), "MANY WERE WRITTEN", t, T["story"] + 0.2, self.mono[34], self.SEC, track=6,
                    anchor="m", cps=40)

        self.push(img, t, T["centuries"] + 0.3, 1.10, 2.6)

    # ================= scene 8 =================
    def s_ask(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 3.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 720, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.decode(lay, (540, 1150), "WAS SHE REAL?", t, T["real"] - 0.2, self.A(110), self.DARK, track=6,
                    anchor="m", cps=30)
        self.black_box(lay, 540, 1290, "WE CAN'T BE SURE", t, T["sure"] - 0.2, size=60, bg=self.DARK, fg=PAPER)
        self.zoom_layer(img, lay, z)

    def s_answer(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 165, 88.3, 28.9), (t0, 132, 88.3, 28.9, 0.8),
                           (T["nepali8"] - 0.3, 150, 88.6, 29.0, 2.2)], oy=980, drift=0.02)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], 1.0, self.ACC, a=0.18, edge=False)])
        self.tibet_ink(lay, cam, 1.0, self.HI, a=0.22)
        self.sheet(img, lay)
        x, y = self.at(cam, *KTM)
        lx, ly = self.at(cam, *LHASA)
        self.crest(img, cam, t, t0 - 5)
        self.sweep_arrow(img, (x, y), (lx, ly), p01(t, t0 + 0.1, 0.9), bend=0.22, width=12, head=40)
        self.ppin(img, lx, ly, t, T["honour"] - 0.2, "temple", size=100, up=140)
        self.paint_stroke(img, 120, 1170, 840, 190, p01(t, T["nepali8"] - 0.3, 0.4), seed=21)
        self.decode(img, (540, 1320), "THE NEPALI QUEEN", t, T["queen"] - 0.35, self.A(98), PINK, track=6,
                    anchor="m", cps=30)
        self.decode(img, (540, 470), "TIBETANS STILL HONOUR HER", t, T["tibetans"] - 0.1, self.mono[34], PINK,
                    track=6, anchor="m", cps=40)

    # ================= outro =================
    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 560), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8, anchor="m")
        self.typed(img, 540, 760, ["AMSHUVERMA"], t, T["amshuverma9"] - 0.15, self.A(150), fill=self.INK, cps=24,
                   anchor="m", cursor=False)
        self.decode(img, (540, 860), "HER FATHER IN THE STORIES", t, T["father9"] - 0.2, self.mono[34], self.SEC,
                    track=4, anchor="m", cps=40)
        self.person(img, 540, 1110, t, T["amshuverma9"] + 0.2, size=200, col=self.ACC, crown=True)
        self.push(img, t, T["father9"] + 0.2, 1.10, 2.4)
