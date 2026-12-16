"""Paper-map look for ep7 (h07-amshuverma), "look": "amshuverma" in the script JSON.

Reuses the ep6 kit (bot/bhrikuti.py -> bot/manadeva.py -> bot/kirat.py -> bot/ashoka.py). New in ep7:
- a reign chart (Licchavi king list, approximate dates) whose bars grow on the spoken years;
- stone tablets drawn as plain shapes, with the names that the inscriptions carry (no fake script);
- a two-region hero map: Xuanzang's route into India, then Nepal, then the Tibet link.
Facts: Licchavi inscriptions name Amshuverma as mahasamanta under Shivadeva I; from about 605 AD
he rules in his own name (Tamot & Alsop dates, approximate); Xuanzang's record praises him as learned,
author of a work on grammar; Tibetan tradition (disputed) makes him Bhrikuti's father.
"""
import numpy as np
from PIL import Image, ImageDraw

from bot.ashoka import PAPER, PINK, FADED, eob
from bot.bhrikuti import BhrikutiExplainer, LHASA
from bot.explainer import W, H, FPS, camera, dotted_line_draw, ease_in_out
from bot.kirat import KTM
from bot.motion import U, lerp, p01
from bot.reel import clamp, ease

NALANDA = (85.44, 25.14)
ROUTE0 = (74.6, 34.0)      # Kashmir side: Xuanzang came into India from the north-west


class AmshuvermaExplainer(BhrikutiExplainer):
    EP = "EP 7 · HISTORY OF NEPAL"
    EP_SUB = "LICCHAVI ERA · c. 605 AD"
    NEXT_LINE = "NEXT: ARANIKO AND KUBLAI KHAN"

    # ---------- helpers ----------
    def icon(self, d, name, cx, cy, s, col, bgc=None):
        if name == "book":  # open book: two pages and a spine
            d.polygon([(cx - s, cy - s * .55), (cx - s * .05, cy - s * .35), (cx - s * .05, cy + s * .75),
                       (cx - s, cy + s * .55)], fill=col)
            d.polygon([(cx + s, cy - s * .55), (cx + s * .05, cy - s * .35), (cx + s * .05, cy + s * .75),
                       (cx + s, cy + s * .55)], fill=col)
            return
        super().icon(d, name, cx, cy, s, col, bgc)

    def tablet_lay(self, w, h, col, names):
        """Stone slab with a rounded top; names = [(text, size, colour)] carved top to bottom."""
        key = ("tab", w, h, col, tuple(names))
        if key in self.cache:
            return self.cache[key]
        S = 2
        lay = Image.new("RGBA", (w * S, h * S), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        r = w * S // 2
        d.rectangle([0, r, w * S - 1, h * S - 1], fill=col)
        d.pieslice([0, 0, w * S - 1, 2 * r], 180, 360, fill=col)
        edge = lerp(col, PAPER, 0.25)
        d.arc([10 * S, 10 * S, w * S - 10 * S, 2 * r - 10 * S], 180, 360, fill=edge, width=3 * S)
        y = r * 0.95
        for text, size, c in names:
            f = self.A(size * S)
            d.text((w * S / 2, y + size * S), text, font=f, fill=c, anchor="ms")
            y += size * S * 1.35
        for k in range(5):  # plain carved rules under the names (no fake script)
            yy = y + 16 * S + k * 18 * S
            if yy < h * S - 14 * S:
                d.line([(16 * S, yy), (w * S - 16 * S, yy)], fill=edge, width=3 * S)
        lay = lay.resize((w, h), Image.LANCZOS)
        self.cache[key] = lay
        return lay

    def crown_drop(self, img, x, y_land, t, t0, cw=120, col=None):
        """Crown falls from 130 px above onto y_land with overshoot."""
        if t < t0:
            return
        u = p01(t, t0, 0.45)
        y = y_land - 130 + 130 * eob(u, 1.6)
        d = ImageDraw.Draw(img)
        pts = [(x - cw / 2, y), (x - cw / 2, y - cw * 0.55), (x - cw / 4, y - cw * 0.25), (x, y - cw * 0.7),
               (x + cw / 4, y - cw * 0.25), (x + cw / 2, y - cw * 0.55), (x + cw / 2, y)]
        d.polygon(pts, fill=col or self.ACC, outline=PINK)

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        cues = {
            0: {"minister0": "minister", "become0": "become", "king0": "king", "nepal0": "Nepal", "around": "Around",
                "six0": "six", "one0": "one", "man": "man"},
            1: {"amshu1": "Amshuverma", "served": "served", "licchavi": "Licchavi", "shivadeva": "Shivadeva",
                "stones1": "stones", "call1": "call", "maha": "Mahasamanta", "great1": "great",
                "lord": "lord"},
            2: {"then2": "Then", "stones2": "stones", "change": "change", "from2": "From", "six2": "six",
                "five2": "five", "carry": "carry", "name2": "name", "alone2": "alone"},
            3: {"he3": "He", "took": "took", "title": "title", "great3": "great", "kings3": "kings", "put": "put",
                "name3": "name", "coins": "coins"},
            4: {"even": "Even", "chinese": "Chinese", "monk": "monk", "xuan": "Xuanzang", "praised": "praised",
                "as4": "as", "learned": "learned", "book": "book", "grammar": "grammar"},
            5: {"tibetan": "Tibetan", "tradition": "tradition", "bhrikutis": "Bhrikuti's", "father": "father",
                "some": "Some", "historians": "historians", "doubt": "doubt"},
            6: {"so6": "So", "how6": "how", "minister6": "minister", "king6": "king", "slowly": "Slowly",
                "until": "until", "name6": "name", "alone6": "alone"},
            7: {"next": "Next", "araniko": "Araniko", "artist": "artist", "kublai": "Kublai", "court": "court",
                "follow": "Follow"},
        }
        for i, m in cues.items():
            for k, word in m.items():
                T[k] = w(i, word)
        T["the1"] = w(1, "the", 1)  # "The king's stones" (the first "the" is in "served the")
        T["stone6a"] = w(6, "stone", 0)
        T["stone6b"] = w(6, "stone", 1)
        T["end"] = T["follow"] - 0.05
        self.T = T
        sc = self.scenes
        self.ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", "The rise", "WHAT THE STONES SAY")
        self.ch2 = lambda img, t, t0: self.s_chapter(img, t, t0, "02", "His fame", "FROM CHINA TO TIBET")
        S = [
            (0.0, self.s_h_crown),
            (0.3, self.s_h_coin),
            (0.6, self.s_h_map),
            (0.9, self.s_h_stone),
            (1.2, self.s_h_stamp),
            (1.5, self.s_title),
            (T["nepal0"] - 0.1, self.s_title2),
            (T["around"] - 0.1, self.s_valley),
            (T["the1"] - 0.05, self.s_stone),
            (T["maha"] - 0.1, self.s_stone2),
            (sc[1][1] - 1.1, self.ch1),
            (T["then2"] - 0.05, self.s_reigns),
            (T["he3"] - 0.05, self.s_king),
            (T["put"] - 0.1, self.s_coins),
            (sc[3][1] - 1.1, self.ch2),
            (T["even"] - 0.05, self.s_monk),
            (T["praised"] - 0.1, self.s_fame),
            (T["so6"] - 0.05, self.s_ask),
            (T["slowly"] - 0.05, self.s_answer),
            (T["next"] - 0.05, self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.shots = S
        self.no_caps = [self.ch1, self.ch2, self.s_endcard]
        self.big = [sc[1][1] - 1.1, sc[3][1] - 1.1, T["end"]]

    # ================= hook montage, 5 shots x 0.3 s =================
    def s_h_crown(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        self.person(img, 540, 800, t, t0 - 0.2, size=330, col=self.INK)
        self.crown_drop(img, 540, 610, t, t0 - 0.15, cw=130)
        self.ep_strip(img, t, self.INK, self.ACC)

    def s_h_coin(self, img, t, t0):
        # vermilion field: the cut into the paper map at 0.6 s must read as a cut (paper -> paper did not)
        self.bg(img, t, t0, 1, col=self.ACC)
        self.photo_pin(img, "smith-coins.jpg", 540, 800, 860, 442, t, t0 - 0.1, tilt=-3)
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_map(self, img, t, t0):
        cam = camera(700 * (1 + 0.5 * (t - t0)), *U(*KTM), oy=860)
        lay = self.paper_map(cam)
        self.valley_ink(lay, cam, 0.5 + 2.5 * (t - t0), self.ACC, a=0.6)
        self.sheet(img, lay)
        self.terrain(img, cam)
        x, y = self.at(cam, *KTM)
        self.ppin(img, x, y, t, t0 - 1, "crown", size=110, up=150)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_stone(self, img, t, t0):
        self.bg(img, t, t0, col=self.HI)
        self.photo_pin(img, "stone.jpg", 540, 800, 470, 690, t, t0 - 0.1, tilt=3, focus=(0.5, 0.4))
        self.ep_strip(img, t, self.DARK, self.INK)

    def s_h_stamp(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        self.big_word(img, "605 AD", 540, 780, t, t0, size=260, col=self.DARK, font="D")
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_title(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 4.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        # a big ghost figure fills the card from the first frame (it was empty dark until "minister")
        self.person(lay, 540, 1080, t, t0 - 0.05, size=760, col=self.LAND)
        self.decode(lay, (540, 600), "HOW DID A", t, t0, self.A(120), self.INK, track=4, cps=40, anchor="m")
        self.paint_stroke(lay, 110, 650, 860, 230, p01(t, T["minister0"] - 0.3, 0.3), seed=9)
        self.big_word(lay, "MINISTER", 540, 765, t, T["minister0"] - 0.1, size=200, col=self.DARK)
        self.big_word(lay, "BECOME", 540, 975, t, T["become0"] - 0.1, size=150, col=self.INK)
        self.big_word(lay, "KING?", 540, 1150, t, T["king0"] - 0.1, size=190, col=self.ACC)
        self.decode(lay, (540, 1300), "OF NEPAL", t, T["nepal0"] - 0.1, self.mono[44], self.SEC, track=8,
                    anchor="m", cps=40)
        self.zoom_layer(img, lay, z)

    def s_title2(self, img, t, t0):
        """Cut on "Nepal": the same title over a dark Nepal silhouette (bible §8)."""
        self.bg(img, t, t0, 1, col=self.HI)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 1.6))
        cam = camera(132 * z, *U(84.1, 28.35), oy=930)
        m = self._mask(cam, self.geo["Nepal"])
        img.paste(Image.new("RGBA", (W, H), lerp(self.HI, self.DARK, 0.8) + (255,)), (0, 0), m)
        self.decode(img, (540, 560), "HOW DID A", t, t0 - 1, self.A(96), PAPER, track=4, anchor="m")
        self.paint_stroke(img, 110, 615, 860, 190, 1.0, seed=9)
        self.big_word(img, "MINISTER", 540, 708, t, t0 - 1, size=170, col=self.DARK)
        self.big_word(img, "BECOME", 540, 905, t, t0 - 1, size=130, col=PAPER)
        self.big_word(img, "KING?", 540, 1060, t, t0 - 1, size=170, col=self.ACC)
        self.black_box(img, 540, 1230, "OF NEPAL", t, t0, size=64, bg=PAPER, fg=PINK)
        self.snaps(img, t, [(t0 + 0.75, 1.06)], 540, 900)

    # ================= scene 0-1: act 1 hero map =================
    def s_valley(self, img, t, t0):
        """Nepal -> the valley; 600 AD stamp; one man; Licchavi kingdom; the king and his great lord."""
        T = self.T
        cam = self.rig(t, [(t0, 120, 84.2, 28.3), (t0, 135, 84.3, 28.25, 0.5),
                           (T["one0"] - 0.2, 900, 85.33, 27.74, 0.9),
                           (T["one0"] + 1.5, 1100, 85.33, 27.73, 1.0),
                           (T["licchavi"] - 0.2, 560, 85.33, 27.76, 0.8),
                           (T["shivadeva"] - 0.1, 1050, 85.33, 27.72, 0.8),
                           (T["shivadeva"] + 0.9, 1200, 85.33, 27.72, 1.6)], oy=1000, drift=0.02)
        na = 0.25 * clamp((340 - cam.scale) / 160)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], p01(t, t0, 0.6), self.ACC, a=na)]
                             if na > 0.01 else [])
        self.valley_ink(lay, cam, p01(t, T["one0"] - 0.1, 1.0), self.ACC, a=0.55)
        self.sheet(img, lay)
        self.terrain(img, cam)
        x, y = self.at(cam, *KTM)
        sc = clamp(cam.scale / 1000, 0.3, 1.3)
        if cam.scale < 300:
            self.mname(img, cam, "NEPAL", 84.0, 28.6, t, t0 + 0.1, 30)
            self.mname(img, cam, "TIBET", 86.3, 29.7, t, t0 + 0.2, 26)
            self.mname(img, cam, "INDIA", 83.2, 26.6, t, t0 + 0.25, 26)
            ImageDraw.Draw(img).ellipse([x - 11, y - 11, x + 11, y + 11], fill=self.ACC, outline=PINK, width=4)
            self.ring(img, x, y, t, t0 + 0.3, r1=120)
        # the stamp sits in the upper third on screen (rides only with the map scale)
        self.year_stamp(img, "600 AD", 540, 420, t, T["six0"] - 0.15, size=170)
        # the man (left of the valley) and, later, the king (right of it); both map-locked
        px, py = self.at(cam, KTM[0] - 0.2, KTM[1])
        if t >= T["man"] - 0.2:
            self.person(img, px, py - 60 * sc, t, T["man"] - 0.2, size=int(200 * sc), col=PINK)
            self.frame_box(img, (px - 130 * sc, py - 210 * sc, px + 130 * sc, py + 90 * sc), t, T["man"] - 0.05)
        if t >= T["amshu1"] - 0.15:
            self.black_box(img, max(250, px), py + 165 * sc, "AMSHUVERMA", t, T["amshu1"] - 0.15,
                           size=int(56 * sc) + 6, bg=self.ACC, fg=PINK)
        if t >= T["licchavi"] - 0.15:
            lx, ly = self.at(cam, KTM[0], KTM[1] + 0.28)
            self.black_box(img, lx, max(560, ly), "THE LICCHAVI KINGDOM", t, T["licchavi"] - 0.15, size=50)
        if t >= T["shivadeva"] - 0.2:
            kx, ky = self.at(cam, KTM[0] + 0.2, KTM[1] - 0.02)
            self.ppin(img, kx, ky, t, T["shivadeva"] - 0.2, "crown", size=int(130 * sc) + 20, up=int(170 * sc) + 30)
            self.black_box(img, min(830, kx), ky + 70 * sc, "KING SHIVADEVA", t, T["shivadeva"] - 0.05,
                           size=int(48 * sc) + 6)
            d = ImageDraw.Draw(img)
            ay = py - 40 * sc
            dotted_line_draw(d, [(px + 95 * sc, ay), (kx - 85 * sc, ay)], p01(t, T["shivadeva"] + 0.2, 0.5), PINK,
                             width=7, dash=14, gap=10, arrow=26)
            self.decode(img, ((px + kx) / 2, ay - 26), "SERVED", t, T["shivadeva"] + 0.45, self.mono[30], PINK,
                        track=6, anchor="m", cps=40)

    # ================= scene 1b: the stone =================
    def s_stone(self, img, t, t0):
        T = self.T
        self.archival_still(img, "stone.jpg", t, t0, focus=(0.5, 0.35), z0=1.0, z1=1.12,
                            dur=max(1.0, T["lord"] + 1.2 - t0), sat=0.55, pan=(0, 40))
        self.decode(img, (540, 430), "A LICCHAVI STONE INSCRIPTION", t, t0 + 0.05, self.mono[30], PAPER, track=3,
                    anchor="m", cps=40)
        if t >= T["stones1"] - 0.15:
            self.frame_box(img, (190, 640, 890, 1130), t, T["stones1"] - 0.15, col=self.ACC)
        self.black_box(img, 540, 1250, "THE KING'S STONES CALL HIM", t, T["call1"] - 0.15, size=50)

    def s_stone2(self, img, t, t0):
        """Cut on the noun: tight crop of the same stone, the title painted over it."""
        T = self.T
        # hard cut dark photo -> paper desk with the stone as a tilted pin (the old tight crop did not read as a cut)
        self.paper_flat(img, t, t0, 1)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.photo_pin(lay, "stone.jpg", 540, 770, 600, 470, t, t0 - 0.1, tilt=-3, focus=(0.5, 0.6), sat=0.5)
        self.decode(lay, (540, 455), "HIS TITLE UNDER THE KING", t, t0 + 0.1, self.mono[34], PINK, track=4,
                    anchor="m", cps=40)
        self.paint_stroke(lay, 110, 1030, 860, 190, p01(t, t0 - 0.05, 0.3), seed=33)
        self.big_word(lay, "MAHASAMANTA", 540, 1125, t, t0, size=140, col=self.DARK)
        self.black_box(lay, 540, 1300, "= THE GREAT LORD", t, T["great1"] - 0.1, size=60)
        self.zoom_layer(img, lay, 1 + 0.05 * ease_in_out(p01(t, t0, 2.2)))
        self.credit(img, "stone.jpg", t, t0)

    # ================= scene 2: the reign chart =================
    def s_reigns(self, img, t, t0):
        """Bar chart of reigns (approximate dates): Shivadeva, then Amshuverma's own bar from 605."""
        T = self.T
        self.bg(img, t, t0, 2)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        d = ImageDraw.Draw(lay)
        X = lambda yr: 80 + (yr - 588) * 25
        ya, yb = 745, 995    # bar centres (lifted so the lower labels clear the caption after the snaps)
        bh = 70              # half bar height
        base = 1110
        # axis
        u = ease(p01(t, t0, 0.4))
        d.line([(X(588), base), (X(588) + (X(624) - X(588)) * u, base)], fill=self.MUTED, width=5)
        for k, yr in enumerate(range(590, 625, 5)):
            if t >= t0 + 0.05 * k:
                d.line([(X(yr), base - 14), (X(yr), base + 14)], fill=self.MUTED, width=4)
                self.decode(lay, (X(yr), base + 56), str(yr), t, t0 + 0.05 * k, self.mono[30], self.MUTED, track=0,
                            anchor="m", cps=40)
        self.decode(lay, (80, 568), "LICCHAVI RULERS · DATES APPROX.", t, t0 + 0.05, self.mono[30], self.MUTED,
                    track=4, cps=50)
        # Shivadeva bar: grows at t0, dims on "alone"
        dim = ease(p01(t, T["alone2"] - 0.1, 0.5))
        g = ease(p01(t, t0 + 0.1, 0.6))
        if g > 0:
            col = lerp(self.INK, self.LAND, 0.75 * dim)
            d.rectangle([X(590), ya - bh, X(590) + (X(604) - X(590)) * g, ya + bh], fill=col)
            self.decode(lay, (X(590), ya - bh - 18), "KING SHIVADEVA I", t, t0 + 0.3, self.A(54),
                        lerp(self.INK, self.MUTED, dim), track=2, cps=40)
        # Mahasamanta: hatched strip in Amshuverma's row, 598-604, on "stones"
        hs = ease(p01(t, T["stones2"] - 0.2, 0.5))
        if hs > 0:
            x0, x1 = X(598), X(598) + (X(604) - X(598)) * hs
            d.rectangle([x0, yb - bh, x1, yb + bh], outline=self.SEC, width=5)
            for xx in range(int(x0) - 2 * bh, int(x1), 20):
                a0 = max(x0, xx)
                b0 = min(x1, xx + 2 * bh)
                if b0 > a0:
                    d.line([(a0, yb + bh - (a0 - xx)), (b0, yb + bh - (b0 - xx))], fill=self.SEC, width=4)
            self.decode(lay, (x0 - 10, yb - bh - 18), "AS MAHASAMANTA", t, T["stones2"], self.mono[30], self.SEC,
                        track=3, cps=40)
        # 605 line on "change", stamp on "six oh five"
        if t >= T["change"] - 0.2:
            dotted_line_draw(d, [(X(605), ya - bh + 4), (X(605), base + 20)], p01(t, T["change"] - 0.2, 0.5), self.ACC,
                             width=6, dash=14, gap=10, arrow=0)
        self.year_stamp(lay, "605 AD", 540, 430, t, T["six2"] - 0.15, size=170, fill=self.ACC)
        # Amshuverma's own bar 605-621
        ga = ease(p01(t, T["carry"] - 0.25, 0.8))
        if ga > 0:
            d.rectangle([X(605), yb - bh, X(605) + (X(621) - X(605)) * ga, yb + bh], fill=self.ACC)
            self.decode(lay, (X(605) + 20, yb + 20), "AMSHUVERMA", t, T["carry"], self.A(60), self.DARK, track=2,
                        cps=40)
        if t >= T["alone2"] - 0.15:
            self.black_box(lay, 540, 1228, "HIS NAME ALONE", t, T["alone2"] - 0.15, size=60, bg=self.ACC, fg=PINK)
        self.decode(lay, (540, 1302), "DATES: TAMOT & ALSOP, THE LICCHAVI KINGS", t, t0 + 0.6, self.mono[22],
                    self.MUTED, track=2, anchor="m", cps=60)
        img.alpha_composite(lay)
        # centre 930, max 1.16: the stamp stays under the wordmark and the bottom labels clear the caption
        self.snaps(img, t, [(T["six2"] - 0.1, 1.05), (T["carry"] - 0.2, 1.09), (T["alone2"] - 0.1, 1.13),
                            (T["alone2"] + 1.3, 1.16)], 540, 930)

    # ================= scene 3 =================
    def s_king(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 0)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 3.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 420), "HIS NEW TITLE", t, t0 + 0.05, self.mono[40], FADED, track=8, anchor="m",
                    cps=40)
        self.person(lay, 540, 830, t, t0, size=330, col=PINK)
        self.frame_box(lay, (330, 560, 750, 1050), t, t0 + 0.12)
        self.crown_drop(lay, 540, 622, t, T["kings3"] - 0.35, cw=130)
        self.paint_stroke(lay, 90, 1090, 900, 170, p01(t, T["title"] - 0.25, 0.35), seed=19)
        self.decode(lay, (540, 1215), "MAHARAJADHIRAJA", t, T["title"] - 0.1, self.A(118), self.DARK, track=2,
                    anchor="m", cps=40)
        self.black_box(lay, 540, 1340, "GREAT KING OF KINGS", t, T["great3"] - 0.1, size=58)
        self.zoom_layer(img, lay, z)

    def s_coins(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 1)
        self.photo_pin(img, "smith-coins.jpg", 540, 820, 900, 462, t, t0, tilt=-2)
        self.credit(img, "smith-coins.jpg", t, t0)
        self.decode(img, (540, 470), "HIS COINS", t, t0 + 0.05, self.mono[44], PINK, track=8, anchor="m", cps=40)
        if t >= T["name3"] - 0.2:
            self.ring(img, 330, 820, t, T["name3"] - 0.2, col=self.ACC, r1=250)
        self.black_box(img, 540, 1180, "STRUCK IN HIS OWN NAME", t, T["name3"] - 0.1, size=60, bg=self.ACC, fg=PINK)
        self.decode(img, (540, 1280), "7TH CENTURY AD", t, T["coins"], self.mono[34], FADED, track=6, anchor="m",
                    cps=40)
        self.push(img, t, T["coins"] + 0.2, 1.10, 2.4)

    # ================= scene 4 =================
    def s_monk(self, img, t, t0):
        T = self.T
        self.archival_still(img, "xuanzang.jpg", t, t0, focus=(0.5, 0.22), z0=1.0, z1=1.12,
                            dur=max(1.0, T["praised"] - t0 + 0.3), sat=0.65, pan=(0, -40))
        self.black_box(img, 540, 470, "A CHINESE MONK", t, T["chinese"] - 0.1, size=52)
        self.black_box(img, 540, 1190, "XUANZANG", t, T["xuan"] - 0.15, size=96, bg=self.ACC, fg=PINK)
        self.decode(img, (540, 1300), "WROTE OF NEPAL IN 646 AD", t, T["xuan"] + 0.15, self.mono[34], PAPER,
                    track=4, anchor="m", cps=40)

    # ================= scene 4-5: act 2 hero map =================
    def s_fame(self, img, t, t0):
        """India (Xuanzang's route) -> Nepal (learned king, book) -> Lhasa (Tibetan tradition, disputed)."""
        T = self.T
        cam = self.rig(t, [(t0, 52, 80.2, 29.6), (t0, 60, 80.4, 29.4, 0.5),
                           (T["learned"] - 0.2, 175, 85.33, 28.05, 0.9),
                           (T["grammar"] + 0.7, 195, 85.4, 28.1, 1.2),
                           (T["tibetan"] - 0.25, 105, 88.2, 29.1, 0.9),
                           (T["tradition"] + 0.75, 126, 88.2, 29.0, 0.7),   # fills 41.8-43.4 (was a 2.3 s hold)
                           (T["father"] - 0.2, 140, 88.2, 28.95, 0.7),
                           (T["some"] - 0.15, 118, 88.2, 29.0, 0.7),
                           (T["doubt"] + 0.4, 126, 88.2, 29.0, 2.0)], oy=1000, drift=0.018)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], p01(t, t0 + 0.4, 0.6), self.ACC, a=0.3)])
        self.tibet_ink(lay, cam, p01(t, T["tibetan"] - 0.1, 1.2), self.HI, a=0.45)
        self.sheet(img, lay)
        sc = clamp(cam.scale / 300, 0.35, 1.2)
        d = ImageDraw.Draw(img)
        x, y = self.at(cam, *KTM)
        nx, ny = self.at(cam, *NALANDA)
        lx, ly = self.at(cam, *LHASA)
        # Xuanzang's route into India (ink), Nalanda marker
        self.sweep_arrow(img, self.at(cam, *ROUTE0), (nx, ny), p01(t, t0, 0.8), col=PINK, bend=0.18,
                         width=max(5, int(11 * sc)), head=max(22, int(36 * sc)))
        if t >= t0 + 0.6:
            d.ellipse([nx - 10, ny - 10, nx + 10, ny + 10], fill=PINK)
            if cam.scale < 200 and t < T["learned"] - 0.2:  # later it sits in the caption zone (y > 1540)
                self.decode(img, (nx, ny + 46), "NALANDA", t, t0 + 0.6, self.mono[26], PINK, track=6, anchor="m")
        if cam.scale < 120 and t < T["learned"]:
            self.black_box(img, 540, 450, "XUANZANG'S ROUTE IN INDIA, 630s", t, t0 + 0.1, size=40)
        # word of him reaches the record: dotted Nalanda -> valley
        dotted_line_draw(d, [(nx, ny), (x, y)], p01(t, t0 + 0.7, 0.6), self.ACC, width=6, dash=12, gap=9, arrow=22)
        # Nepal: the learned king (callouts clear when the camera leaves for Tibet)
        tib = t >= T["tibetan"] - 0.25
        if t >= T["learned"] - 0.1:
            self.ppin(img, x, y, t, T["book"] - 0.2, "book", size=100 if not tib else 76, up=140 if not tib else 100)
            if not tib:
                self.black_box(img, x, y - 230, "A LEARNED KING", t, T["learned"] - 0.1, size=64, bg=self.ACC,
                               fg=PINK)
                if t >= T["grammar"] - 0.15:
                    self.black_box(img, x, y + 90, "WROTE A BOOK ON GRAMMAR", t, T["grammar"] - 0.15, size=52)
            else:
                self.decode(img, (x, y + 52), "AMSHUVERMA", t, T["tibetan"] - 0.1, self.mono[28], PINK, track=4,
                            anchor="m", cps=40)
        # Tibet: the tradition
        if t >= T["tradition"] - 0.3:
            self.sweep_arrow(img, (x + 14, y - 14), (lx - 14, ly + 8), p01(t, T["tradition"] - 0.3, 0.8), bend=0.25,
                             width=11, head=38)
            d.ellipse([lx - 12, ly - 12, lx + 12, ly + 12], fill=self.ACC, outline=PINK, width=4)
            self.decode(img, (lx, ly + 52), "LHASA", t, T["tradition"], self.mono[28], PINK, track=6, anchor="m")
        if tib:
            self.stamp_box(img, "TIBETAN TRADITION", 540, 470, t, T["tibetan"] - 0.1, col=PINK, size=76, rot=-6)
        if t >= T["bhrikutis"] - 0.25:
            self.person(img, lx, ly - 110, t, T["bhrikutis"] - 0.25, size=130, col=PINK)
            self.black_box(img, min(860, lx), ly - 215, "BHRIKUTI", t, T["bhrikutis"] - 0.1, size=46, bg=self.HI,
                           fg=PINK)
        mx, my = (x + lx) / 2, (y + ly) / 2
        if t >= T["father"] - 0.15:
            self.black_box(img, mx, my + 150, "HER FATHER?", t, T["father"] - 0.15, size=66, bg=self.ACC, fg=PINK)
        if t >= T["some"] - 0.1:
            # plain black box: the frame keeps two meaning colours (ACC + the Tibet green)
            self.black_box(img, 540, 1290, "SOME HISTORIANS DOUBT IT", t, T["some"] - 0.1, size=60)
        if t >= T["doubt"] - 0.1:  # a big question mark lands on the tradition arrow on "doubt"
            q = eob(p01(t, T["doubt"] - 0.1, 0.3), 1.7)
            if q > 0.01:
                self.pop(img, self.qmark(230), mx, my - 60, q)

    def qmark(self, size):
        key = ("qm", size)
        if key not in self.cache:
            lay = Image.new("RGBA", (size, int(size * 1.2)), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((size / 2, size * 1.05), "?", font=self.D(size), fill=self.ACC, anchor="ms")
            self.cache[key] = lay
        return self.cache[key]

    # ================= scene 6 =================
    def s_ask(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 2.5))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 700, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.decode(lay, (540, 1140), "HOW DID A MINISTER", t, T["how6"] - 0.1, self.A(92), self.DARK, track=4,
                    anchor="m", cps=30)
        self.decode(lay, (540, 1260), "BECOME KING?", t, T["king6"] - 0.25, self.A(110), PAPER, track=6,
                    anchor="m", cps=30)
        self.zoom_layer(img, lay, z)

    def s_answer(self, img, t, t0):
        """Stone by stone: tablets pop in a row; the king's name fades out of them, his stays."""
        T = self.T
        self.paper_flat(img, t, t0, 1)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.big_word(lay, "SLOWLY.", 540, 450, t, t0 + 0.05, size=150, col=PINK)
        stone = (88, 84, 76)
        names = [
            [("SHIVADEVA", 30, PAPER), ("mahasamanta", 18, (190, 182, 166)), ("AMSHUVERMA", 18, (190, 182, 166))],
            [("SHIVADEVA", 30, PAPER), ("AMSHUVERMA", 22, (214, 200, 172))],
            [("AMSHUVERMA", 28, self.ACC), ("SHIVADEVA", 18, (190, 182, 166))],
            [("AMSHUVERMA", 28, self.ACC)],
            [("AMSHUVERMA", 28, self.ACC)],
        ]
        times = [T["stone6a"] - 0.15, T["stone6a"] + 0.15, T["stone6b"] - 0.1, T["until"] - 0.05,
                 T["name6"] - 0.15]
        for k, (nm, tk) in enumerate(zip(names, times)):
            s = eob(p01(t, tk, 0.3), 1.7)
            if s > 0.01:
                tab = self.tablet_lay(176, 300, stone, [(a, int(b * 1.1), c) for a, b, c in nm])
                self.pop(lay, tab, 160 + k * 190, 840, s)  # edges 72-1008: still inside after the 1.14 snap
        d = ImageDraw.Draw(lay)
        d.rectangle([40, 1000, 1040, 1014], fill=PINK)
        if t >= T["alone6"] - 0.3:
            self.paint_stroke(lay, 110, 1080, 860, 180, p01(t, T["alone6"] - 0.3, 0.35), seed=27)
            self.big_word(lay, "HIS NAME ALONE", 540, 1170, t, T["alone6"] - 0.1, size=120, col=self.DARK)
            self.decode(lay, (540, 1320), "KING c. 605-621 AD", t, T["alone6"] + 0.3, self.mono[40], PINK,
                        track=6, anchor="m", cps=40)
        img.alpha_composite(lay)
        self.snaps(img, t, [(T["stone6b"] - 0.1, 1.05), (T["alone6"] - 0.1, 1.10), (T["alone6"] + 1.0, 1.14)],
                   540, 950)

    # ================= outro =================
    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 520), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8, anchor="m")
        self.typed(img, 540, 720, ["ARANIKO"], t, T["araniko"] - 0.15, self.A(150), fill=self.INK, cps=24,
                   anchor="m", cursor=False)
        self.decode(img, (540, 830), "AND KUBLAI KHAN", t, T["kublai"] - 0.2, self.A(90), self.ACC, track=4,
                    anchor="m", cps=30)
        # the artist arrives with his name (the card is not empty for 2 s); labels sit high so the snaps keep
        # them clear of the caption
        self.person(img, 300, 1010, t, T["araniko"] - 0.05, size=190, col=self.INK)
        self.person(img, 780, 1010, t, T["kublai"] - 0.1, size=220, col=self.ACC, crown=True)
        self.sweep_arrow(img, (380, 930), (690, 930), p01(t, T["court"] - 0.3, 0.6), bend=-0.25, width=10,
                         head=34)
        self.decode(img, (300, 1150), "NEPALI ARTIST", t, T["artist"] - 0.1, self.mono[26], self.SEC, track=4,
                    anchor="m", cps=40)
        self.decode(img, (780, 1150), "MONGOL EMPEROR", t, T["kublai"] + 0.1, self.mono[26], self.ACC, track=4,
                    anchor="m", cps=40)
        # stepped snaps: small pops on a dark card do not register; a 58.2-61.5 hold was measured
        self.snaps(img, t, [(T["araniko"] + 0.55, 1.07), (T["artist"] - 0.15, 1.14), (T["kublai"] - 0.1, 1.21),
                            (T["court"] + 0.1, 1.27)], 540, 820)
