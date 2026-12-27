"""Ep 11 look: Jayasthiti Malla's caste code (1382). Paper maps, job tiles, a palm leaf, a ladder that gets levelled.

Shot list: drafts/h11-jayasthiti/shots.md. Every cut comes from the real voice times (self.w).
Tradition is labelled on screen; the job icons are examples, not named castes.
"""
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from bot.ashoka import FADED, PAPER, PINK, eob
from bot.explainer import FPS, H, W, camera, dotted_line_draw, ease_in_out
from bot.kirat import KTM, blob
from bot.motion import U, lerp as lerp_col, p01
from bot.reel import ease
from bot.shamsuddin import BHAKT, PATAN, SWAY, ShamsuddinExplainer

MITHILA = (85.95, 26.78)
ROUTE = [MITHILA, (85.86, 27.02), (85.66, 27.25), (85.58, 27.45), BHAKT]
JOBS = [("temple", "PRIEST"), ("crown", "RULER"), ("sack", "TRADER"), ("hoe", "FARMER"),
        ("pot", "POTTER"), ("brush", "PAINTER"), ("shears", "TAILOR"), ("flower", "FLORIST")]
HEADS = [(80.9, 29.2), (82.2, 29.3), (81.9, 28.2), (83.5, 28.4), (84.4, 28.1), (85.3, 27.6), (86.4, 27.3),
         (87.5, 27.2)]


def lerp(a, b, p):
    """Blend two numbers, or two colours (tuples)."""
    return lerp_col(a, b, p) if isinstance(a, tuple) else a + (b - a) * p


class JayasthitiExplainer(ShamsuddinExplainer):
    EP = "EP 11 · HISTORY OF NEPAL"
    EP_SUB = "MALLA NEPAL · 1382-1395"
    NEXT_LINE = "NEXT: ONE VALLEY BECOMES THREE KINGDOMS"

    def __init__(self, script, scenes, caps, end, spoken=None):
        r = np.random.default_rng(11)
        self.mith = blob(85.95, 26.68, 0.75, 0.3, seed=12)
        self.order = r.permutation(64)                       # which sorted slot each scattered tile belongs to
        self.scatter = [(r.uniform(-26, 26), r.uniform(-26, 26)) for _ in range(64)]
        super().__init__(script, scenes, caps, end, spoken)

    # ---------- helpers ----------
    def icon(self, d, name, cx, cy, s, col, bgc=None):
        lw = max(3, int(s * .16))
        if name == "pot":
            d.ellipse([cx - s * .85, cy - s * .35, cx + s * .85, cy + s * .95], fill=col)
            d.rectangle([cx - s * .35, cy - s * .65, cx + s * .35, cy - s * .2], fill=col)
            d.rounded_rectangle([cx - s * .6, cy - s * .9, cx + s * .6, cy - s * .62], radius=s * .12, fill=col)
            if bgc is not None:
                d.arc([cx - s * .62, cy - s * .12, cx + s * .62, cy + s * .55], 20, 160, fill=bgc, width=lw)
        elif name == "hoe":
            d.line([(cx - s * .55, cy + s * .95), (cx + s * .3, cy - s * .8)], fill=col, width=int(lw * 1.4))
            d.polygon([(cx + s * .12, cy - s * .95), (cx + s * .5, cy - s * .8), (cx + s * .9, cy + s * .1),
                       (cx + s * .45, cy + s * .05)], fill=col)
        elif name == "brush":
            d.line([(cx + s * .8, cy - s * .9), (cx - s * .15, cy + s * .2)], fill=col, width=int(lw * 1.5))
            d.polygon([(cx - s * .35, cy - s * .05), (cx + s * .1, cy + s * .38), (cx - s * .25, cy + s * .8),
                       (cx - s * .9, cy + s * .95), (cx - s * .72, cy + s * .35)], fill=col)
        elif name == "shears":
            for k in (-1, 1):
                d.line([(cx + k * s * .5, cy - s * .95), (cx - k * s * .38, cy + s * .4)], fill=col,
                       width=int(lw * 1.4))
                d.ellipse([cx + k * s * .48 - s * .34, cy + s * .32, cx + k * s * .48 + s * .34, cy + s], outline=col,
                          width=lw)
        elif name == "flower":
            for k in range(6):
                a = k * np.pi / 3
                x, y = cx + np.cos(a) * s * .55, cy + np.sin(a) * s * .55
                d.ellipse([x - s * .38, y - s * .38, x + s * .38, y + s * .38], fill=col)
            if bgc is not None:
                d.ellipse([cx - s * .27, cy - s * .27, cx + s * .27, cy + s * .27], fill=bgc)
        else:
            super().icon(d, name, cx, cy, s, col, bgc)

    def route(self, img, cam, p):
        xy = [cam(*U(*a)) for a in ROUTE]
        dotted_line_draw(ImageDraw.Draw(img), xy, p, self.ACC, width=9, dash=20, gap=13, arrow=0)

    def on_route(self, cam, u):
        xy = [cam(*U(*a)) for a in ROUTE]
        seg = np.cumsum([0] + [np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(xy, xy[1:])])
        L = seg[-1] * u
        k = min(len(xy) - 2, int(np.searchsorted(seg, L, side="right")) - 1)
        f = (L - seg[k]) / max(1e-6, seg[k + 1] - seg[k])
        return lerp(xy[k][0], xy[k + 1][0], f), lerp(xy[k][1], xy[k + 1][1], f)

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        cues = {
            0: {"who0": "Who", "decided": "decided", "your": "your", "job0": "job", "before": "before",
                "born": "born"},
            1: {"wrote1": "wrote", "caste1": "caste", "into1": "into", "law1": "law"},
            2: {"thirteen": "thirteen", "account": "account", "noble": "noble", "boy": "boy", "came": "came",
                "bhaktapur": "Bhaktapur", "mithila": "Mithila", "eightytwo": "eighty-two",
                "jaya2": "Jayasthiti", "malla2": "Malla", "king": "king", "valley": "valley"},
            3: {"caste3": "Caste", "already": "already", "centuries": "centuries", "old": "old",
                "tradition3": "tradition", "five": "five", "brahmins": "Brahmins", "helped": "helped",
                "write": "write", "law3": "law", "sixtyfour": "sixty-four", "castes": "castes", "sorted": "sorted",
                "job3": "job"},
            4: {"eighteen": "eighteen", "fiftyfour4": "fifty-four", "new": "new", "code": "code",
                "spread": "spread", "across": "across", "nepal4": "Nepal", "nineteen": "nineteen",
                "sixtythree": "sixty-three", "caste4b": "discrimination", "banned": "banned"},
            5: {"who5": "who", "wrote5": "wrote", "tradition5": "tradition", "jaya5": "Jayasthiti",
                "malla5": "Malla", "not5": "not", "invent": "invent", "caste5": "caste", "rules": "rules",
                "down": "down"},
            6: {"next": "Next", "one": "one", "valley6": "valley", "becomes": "becomes", "three": "three",
                "kingdoms": "kingdoms", "follow": "Follow"},
        }
        for i, m in cues.items():
            for k, word in m.items():
                T[k] = w(i, word)
        T["thirteen2"] = w(2, "thirteen", 1)
        T["caste4"] = w(4, "caste", 1)
        T["still"] = T["banned"] + 0.95
        T["end"] = T["follow"] - 0.05
        self.T = T
        sc = self.scenes
        self.ch1_t = sc[2][0] - 1.1
        self.ch2_t = T["caste3"] - 1.38
        self.ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", "The king", "BHAKTAPUR, 1354")
        self.ch2 = lambda img, t, t0: self.s_chapter(img, t, t0, "02", "The code", "CASTE, WRITTEN DOWN")
        self.shots = [
            (0.0, self.s_h_potter),
            (0.3, self.s_h_tiles),
            (0.6, self.s_h_king),
            (0.9, self.s_h_64),
            (1.2, self.s_h_map),
            (1.5, self.s_title),
            (T["job0"] - 0.1, self.s_jobs),
            (T["born"] - 0.1, self.s_birth),
            (T["caste1"] - 0.1, self.s_q),
            (self.ch1_t, self.ch1),
            (T["thirteen"] - 0.1, self.s_boy),
            (T["jaya2"] - 0.1, self.s_king),
            (T["king"] - 0.1, self.s_valley),
            (self.ch2_t, self.ch2),
            (T["caste3"] - 0.1, self.s_older),
            (T["tradition3"] - 0.1, self.s_leaf),
            (T["sixtyfour"] - 0.1, self.s_grid),
            (T["eighteen"] - 0.1, self.s_nepal),
            (T["caste4"] - 0.1, self.s_ladder),
            (T["still"], self.s_still),
            (T["who5"] - 0.1, self.s_ask),
            (T["tradition5"] - 0.1, self.s_answer),
            (T["invent"] - 0.1, self.s_line),
            (T["rules"] - 0.1, self.s_folio),
            (T["next"] - 0.1, self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.no_caps = [self.ch1, self.ch2, self.s_endcard]
        self.big = [self.ch1_t, self.ch2_t, T["end"]]

    # ================= hook montage, 5 shots x 0.3 s =================
    def s_h_potter(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.ACC)
        self.photo_pin(img, "potter.jpg", 540, 800, 780, 650, t, t0 - 0.1, tilt=-3, focus=(0.4, 0.4), sat=0.85)
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_tiles(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        for k, nm in enumerate(("temple", "hoe", "brush", "shears")):
            s = eob(p01(t, t0 - 0.1 + 0.04 * k, 0.2), 1.7)
            self.pop(img, self.tile9(nm, 300, self.INK if k != 2 else self.ACC, self.DARK), 370 + 340 * (k % 2),
                     640 + 340 * (k // 2), s)
        self.ep_strip(img, t, self.INK, self.ACC)

    def s_h_king(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.HI)
        self.photo_pin(img, "king.jpg", 540, 800, 520, 690, t, t0 - 0.1, tilt=3, focus=(0.5, 0.3), sat=0.8)
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_map(self, img, t, t0):
        cam = camera(2500 * (1 + 0.4 * (t - t0)), *U(85.36, 27.70), oy=900)
        self.valley_sheet(img, cam, 1.0, self.ACC, 0.35)
        x, y = self.at(cam, *BHAKT)
        self.ppin(img, x, y, t, t0 - 0.1, "crown", size=110, up=150, col=self.ACC)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_64(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        self.big_word(img, "64", 540, 760, t, t0, size=520, col=self.DARK)
        self.big_word(img, "CASTES", 540, 1120, t, t0 + 0.05, size=150, col=PAPER)
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_title(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 2.3))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 480), "NEPAL, SIX CENTURIES AGO", t, t0 + 0.05, self.mono[34], self.SEC, track=5,
                    anchor="m", cps=40)
        self.decode(lay, (540, 650), "WHO DECIDED", t, t0 + 0.2, self.A(140), self.INK, track=4, anchor="m", cps=26)
        self.paint_stroke(lay, 150, 730, 780, 270, p01(t, T["who0"] - 0.35, 0.3), col=self.ACC, seed=9)
        self.big_word(lay, "YOUR JOB", 540, 868, t, T["who0"] - 0.1, size=220, col=self.DARK)
        self.decode(lay, (540, 1110), "BEFORE YOU", t, T["decided"] - 0.1, self.mono[48], self.SEC, track=8,
                    anchor="m", cps=30)
        self.big_word(lay, "WERE BORN?", 540, 1215, t, T["decided"] + 0.25, size=130, col=self.INK)
        self.zoom_layer(img, lay, z)
        self.snaps(img, t, [(T["decided"] + 0.45, 1.04)], 540, 975)

    # ================= scene 0: job tiles, a selector hops =================
    def s_jobs(self, img, t, t0):
        self.bg(img, t, t0, 2, col=self.HI)
        self.black_box(img, 540, 420, "PICKED FOR YOU", t, t0, size=80, bg=PINK, fg=PAPER)
        six = [JOBS[k] for k in (0, 3, 6, 5, 4, 7)]
        cells = [(230 + 310 * (k % 3), 700 + 370 * (k // 3)) for k in range(6)]
        hop = min(4, max(0, int((t - t0 - 0.16) / 0.17)))
        for k, ((nm, lab), (x, y)) in enumerate(zip(six, cells)):
            hit = hop == 4 and k == 4
            s = eob(p01(t, t0 - 0.05 + 0.03 * k, 0.2), 1.7) * (1 + (0.12 * (1 - p01(t, t0 + 0.84, 0.25)) if hit else 0))
            self.pop(img, self.tile9(nm, 230, self.ACC if hit else PINK, PAPER), x, y, s)
            self.decode(img, (x, y + 162), lab, t, t0 + 0.05 + 0.03 * k, self.mono[30], PAPER, track=3, anchor="m",
                        cps=40)
        x, y = cells[hop]
        px, py = cells[max(0, hop - 1)]
        self.frame_box(img, (x - 132, y - 132, x + 132, y + 132), t, t0 + 0.16 + 0.17 * hop,
                       prev=(px - 132, py - 132, px + 132, py + 132) if hop else None, col=self.ACC, width=10)

    # ================= scene 0-1: where =================
    def s_birth(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 118, 84.2, 28.3), (t0, 132, 84.2, 28.3, 0.5),
                           (t0 + 0.75, 2500, 85.36, 27.69, 1.1), (T["wrote1"] - 0.4, 2850, 85.36, 27.69, 0.5)],
                       oy=900, drift=0.015)
        near = cam.scale > 900
        fills = [] if near else self.nepal_fill(cam, 0.28, 1)
        lay = self.paper_map(cam, fills)
        if near:
            self.valley_ink(lay, cam, p01(t, t0 + 1.15, 0.9), self.ACC, a=0.35)
        self.sheet(img, lay)
        if near:
            self.terrain(img, cam)
        self.black_box(img, 540, 430, "SET AT BIRTH", t, t0, size=80)
        kx, ky = self.at(cam, 85.36, 27.69)
        if not near:
            self.ring(img, kx, ky, t, t0 + 0.1, col=self.ACC, r1=140)
            self.mname(img, cam, "NEPAL", 83.2, 28.3, t, t0 + 0.1, 34)
        else:
            for k, (lo, la, nm) in enumerate(((85.278, 27.645, "pot"), (85.36, 27.672, "temple"), (85.442, 27.642, "hoe"))):
                q = t0 + 1.05 + 0.13 * k
                self.ppin(img, *self.at(cam, lo, la), t, q, nm, size=110, up=150, col=PINK if k != 1 else self.ACC)
            self.black_box(img, 540, 1250, "KATHMANDU VALLEY", t, t0 + 1.0, size=64, bg=self.ACC, fg=PINK)

    # ================= scene 1: the question =================
    def s_q(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 1.8))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 660, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.big_word(lay, "WHO WROTE CASTE", 540, 1090, t, t0, size=118, col=self.DARK)
        self.big_word(lay, "INTO LAW?", 540, 1250, t, T["into1"] - 0.1, size=150, col=PAPER)
        self.zoom_layer(img, lay, z)
        self.snaps(img, t, [(T["law1"] - 0.05, 1.05)], 540, 975)

    # ================= scene 2: act 1 hero map, Mithila -> Bhaktapur, 1354 -> 1382 =================
    def s_boy(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 230, 85.2, 27.6), (t0, 330, 85.6, 27.2, 0.7),
                           (T["account"] - 0.1, 385, 85.72, 27.2, 0.6),
                           (T["noble"] - 0.15, 445, 85.78, 27.15, 0.7),
                           (T["came"] - 0.15, 400, 85.68, 27.22, 0.7),
                           (T["mithila"] + 0.1, 425, 85.68, 27.22, 0.4),
                           (T["thirteen2"] - 0.15, 2700, BHAKT[0] - 0.03, BHAKT[1] + 0.01, 1.0),
                           (T["eightytwo"] + 0.55, 3000, BHAKT[0] - 0.03, BHAKT[1] + 0.01, 0.4)],
                       oy=1010, drift=0.012)
        close = cam.scale > 1100
        fills = [] if close else self.nepal_fill(cam, 0.13, 1)
        if not close and t >= T["account"] + 0.1:
            fills.append(self.ink_spread([self.mith], MITHILA, p01(t, T["account"] + 0.1, 1.1), self.ACC, a=0.42,
                                         seed=5))
        lay = self.paper_map(cam, fills)
        if close:
            self.valley_ink(lay, cam, p01(t, T["eightytwo"] - 0.1, 1.0), self.ACC, a=0.3, centre=BHAKT)
        self.sheet(img, lay)
        if close:
            self.terrain(img, cam)
        d = ImageDraw.Draw(img)
        bx, by = self.at(cam, *BHAKT)
        mx, my = self.at(cam, *MITHILA)
        if not close:
            d.ellipse([bx - 12, by - 12, bx + 12, by + 12], fill=PINK)
            self.decode(img, (bx + 34, by + 10), "BHAKTAPUR", t, t0 + 0.35, self.mono[34], PINK, track=4, cps=40)
            if t >= T["account"] + 0.3:
                d.ellipse([mx - 12, my - 12, mx + 12, my + 12], fill=self.ACC, outline=PINK, width=4)
                self.decode(img, (mx + 34, my + 10), "MITHILA", t, T["account"] + 0.3, self.mono[34], PINK, track=4,
                            cps=40)
            u = ease_in_out(p01(t, T["came"] - 0.1, 1.3))
            if u > 0:
                self.route(img, cam, u)
            px, py = self.on_route(cam, u)
            self.person(img, px, py - 66, t, T["noble"] - 0.12, size=112, col=PINK, crown=False)
            for q in (0.55, 1.05):    # the year lands on Bhaktapur
                self.ring(img, bx, by, t, t0 + q, col=PINK, n=1, r1=130)
            self.ring(img, bx, by, t, T["came"] + 1.15, col=self.ACC, r1=150)
            self.ring(img, mx, my, t, T["mithila"] - 0.1, col=self.ACC, r1=150)
            self.black_box(img, 540, 590, "ONE ACCOUNT SAYS", t, T["account"] - 0.1, size=56, bg=self.ACC, fg=PINK)
            if t < T["bhaktapur"] - 0.1:
                self.black_box(img, 540, 1320, "A NOBLE BOY, AGE 9", t, T["noble"] - 0.1, size=64)
            else:
                self.black_box(img, 540, 1320, "BROUGHT TO BHAKTAPUR", t, T["bhaktapur"] - 0.1, size=64, bg=self.ACC,
                               fg=PINK)
                self.decode(img, (540, 1394), "HIS ORIGIN IS DEBATED", t, T["mithila"] + 0.4, self.mono[28], PINK,
                            track=3, anchor="m", cps=40)
        else:
            if t < T["eightytwo"] - 0.1:
                self.ppin(img, bx, by, t, T["thirteen2"] + 0.1, "house", size=100, up=140, col=PINK)
            self.ppin(img, bx, by, t, T["eightytwo"] - 0.1, "crown", size=120, up=165, col=self.ACC)
            self.ring(img, bx, by, t, T["eightytwo"], col=self.ACC, r1=190)
            self.black_box(img, 540, 1290, "28 YEARS LATER", t, T["thirteen2"] + 0.25, size=68)
        if t < T["eightytwo"] - 0.1:
            self.year_stamp(img, "1354", 540, 450, t, t0 + 0.05, size=190)
        else:
            self.year_stamp(img, "1382", 540, 450, t, T["eightytwo"] - 0.1, prev="1354", size=190, fill=self.ACC)

    # ================= scene 2b: the king =================
    def s_king(self, img, t, t0):
        T = self.T
        self.archival_still(img, "king.jpg", t, t0, focus=(0.5, 0.25), z0=1.0, z1=1.12, dur=1.6, sat=0.6,
                            pan=(0, -60))
        self.black_box(img, 540, 1130, "JAYASTHITI MALLA", t, t0, size=104, bg=self.ACC, fg=PINK)
        self.black_box(img, 540, 1260, "LATER PAINTING, NOT FROM LIFE", t, T["malla2"] - 0.35, size=44, cps=60)
        self.snaps(img, t, [(T["malla2"] - 0.05, 1.05)], 540, 975)

    def s_valley(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 2300, 85.36, 27.69), (t0, 3000, 85.36, 27.69, 0.6),
                           (T["valley"] + 0.1, 3300, 85.36, 27.69, 0.4)], oy=900, drift=0.015)
        self.valley_sheet(img, cam, 0.25 + 0.75 * p01(t, t0, 0.8), self.ACC, 0.42)
        self.black_box(img, 540, 430, "KING OF THE VALLEY", t, t0, size=84)
        for k, pl in enumerate((SWAY, BHAKT, PATAN)):
            x, y = self.at(cam, *pl)
            self.ppin(img, x, y, t, t0 + 0.1 + 0.12 * k, "crown" if k == 1 else "temple", size=78, up=100,
                      col=self.ACC if k == 1 else PINK)
        self.black_box(img, 540, 1300, "1382-1395", t, T["valley"] - 0.1, size=92, bg=self.ACC, fg=PINK)

    # ================= scene 3a: caste is older =================
    def s_older(self, img, t, t0):
        T = self.T
        self.archival_still(img, "gate.jpg", t, t0, focus=(0.52, 0.5), z0=1.02, z1=1.14, dur=3.4, sat=0.7,
                            pan=(40, 0))
        self.black_box(img, 540, 440, "CASTE WAS ALREADY HERE", t, t0, size=80)
        self.black_box(img, 540, 550, "BHAKTAPUR, PHOTO FROM 1921", t, t0 + 0.25, size=38, bg=PAPER, fg=PINK, cps=60)
        if t >= T["centuries"] - 0.1:
            u = ease(p01(t, T["centuries"] - 0.1, 0.6))
            s = 1.2 - 0.2 * eob(p01(t, T["centuries"] - 0.1, 0.2), 1.8)
            self.paint_stroke(img, 200, 950, 680, 250, p01(t, T["centuries"] - 0.2, 0.3), col=self.ACC, seed=4)
            self.counter(img, f"~{int(round(900 * u / 10)) * 10}", 540, 1075, 210, PINK, s)
            self.black_box(img, 540, 1270, "YEARS BEFORE HIM", t, T["old"] - 0.1, size=64)
            self.black_box(img, 540, 1365, "EARLIEST DETAILED RECORD: 400s", t, T["old"] + 0.25, size=38, bg=PAPER,
                           fg=PINK, cps=60)
        self.snaps(img, t, [(T["already"] + 0.1, 1.04), (T["old"] + 0.6, 1.08)], 540, 975)

    # ================= scene 3b: five Brahmins, one leaf =================
    def s_leaf(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 2)
        self.stamp_box(img, "BY TRADITION", 540, 430, t, t0, col=self.ACC, size=100, rot=-3)
        for k in range(5):
            self.person(img, 180 + 180 * k, 640, t, T["five"] - 0.12 + 0.1 * k, size=150, col=PINK)
        self.black_box(img, 540, 790, "FIVE BRAHMINS", t, T["brahmins"] - 0.1, size=70)
        s = eob(p01(t, t0 + 0.1, 0.3), 1.6)
        self.pop(img, self.leaf(860, 220, 5), 540, 985, s)
        u = p01(t, T["helped"] - 0.1, T["law3"] - T["helped"] + 0.1)
        if u > 0:   # the king's pen fills the leaf with ink strokes, line by line
            d = ImageDraw.Draw(img)
            r = np.random.default_rng(3)
            x0, x1, y0 = 540 - 860 * 0.42, 540 + 860 * 0.42, 985 - 110
            n = 5
            for ln in range(n):
                p = min(1, max(0, u * n - ln))
                y = y0 + 220 * (0.24 + ln * 0.52 / (n - 1)) - 9
                x = x0
                while x < x0 + (x1 - x0) * p:
                    ww = r.uniform(12, 34)
                    if not any(abs(x + ww / 2 - (540 - 430 + 860 * h)) < 36 for h in (0.3, 0.7)):
                        d.line([(x, y - 5), (min(x + ww, x1), y - 5)], fill=PINK, width=4)
                        d.line([(x + ww * .5, y - 5), (x + ww * .5, y + 9)], fill=PINK, width=4)
                    x += ww + 7
                if 0 < p < 1:
                    q = x0 + (x1 - x0) * p
                    d.polygon([(q, y + 4), (q + 26, y - 62), (q + 50, y - 50)], fill=self.ACC)
        self.stamp_box(img, "LAW", 540, 1235, t, T["law3"] - 0.1, col=self.ACC, size=150, rot=-6)
        self.snaps(img, t, [(T["write"] - 0.1, 1.04)], 540, 975)

    # ================= scene 3c: 64 tiles, scattered then sorted =================
    def s_grid(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 3, col=self.DARK)
        ts = T["sorted"] - 0.1
        n = int(round(64 * ease(p01(t, t0, 0.75))))
        self.counter(img, f"{max(1, n)}", 330, 385, 190, self.ACC, 1.2 - 0.2 * eob(p01(t, t0, 0.2), 1.8))
        self.decode(img, (480, 425), "CASTES", t, T["castes"] - 0.1, self.A(100), self.INK, track=4, cps=30)
        self.decode(img, (480, 478), "BY TRADITION", t, T["castes"] + 0.2, self.mono[30], self.SEC, track=4, cps=40)
        x0, y0, st = 211, 590, 94
        lit = int((t - T["job3"] + 0.05) / 0.16) if t > T["job3"] - 0.05 else -1
        for k in range(64):
            a = eob(p01(t, t0 - 0.05 + 0.7 * k / 64, 0.18), 1.6)
            if a <= 0.02:
                continue
            slot = int(self.order[k])
            ax, ay = x0 + st * (k % 8) + self.scatter[k][0], y0 + st * (k // 8) + self.scatter[k][1]
            bx, by = x0 + st * (slot % 8), y0 + st * (slot // 8)
            u = p01(t, ts + 0.02 * (slot // 8) * 2, 0.45)
            v = eob(u, 1.4) if u > 0 else 0
            row = slot // 8
            col = self.INK
            if lit >= 0 and (row == lit or lit >= 8 and row % 2 == (lit // 3) % 2):
                col = self.ACC
            self.pop(img, self.tile9(JOBS[row][0], 80, col, self.DARK), lerp(ax, bx, v), lerp(ay, by, v), a)
        self.black_box(img, 540, 1350, "SORTED BY JOB", t, T["job3"] - 0.35, size=66, bg=self.ACC, fg=PINK)
        self.snaps(img, t, [(T["castes"] + 0.35, 1.025), (T["job3"] + 1.4, 1.05)], 540, 975)

    # ================= scene 4a: act 2 hero map, 1854 -> 1963 =================
    def s_nepal(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 1500, 85.33, 27.70), (t0, 2300, 85.33, 27.70, 0.7),
                           (T["new"] - 0.1, 2700, 85.33, 27.70, 0.5),
                           (T["spread"] - 0.15, 122, 84.2, 28.3, 1.0),
                           (T["nepal4"] - 0.1, 134, 84.2, 28.3, 0.5),
                           (T["nepal4"] + 0.75, 146, 84.2, 28.3, 0.5),
                           (T["sixtythree"] - 0.1, 126, 84.2, 28.3, 0.6),
                           (T["sixtythree"] + 0.6, 136, 84.2, 28.3, 0.4)], oy=900, drift=0.012)
        wide = cam.scale < 900
        ban = t >= T["sixtythree"] - 0.1
        fills = []
        if wide:
            fills.append(self.ink_spread(self.geo["Nepal"], KTM, p01(t, T["spread"] + 0.05, 1.5), self.ACC, a=0.5,
                                         seed=6))
            if ban:
                fills = [self.ink_spread(self.geo["Nepal"], KTM, 1.0, self.ACC, a=0.5 * (1 - p01(t, T["sixtythree"],
                                                                                                 0.7)), seed=6),
                         self.ink_spread(self.geo["Nepal"], KTM, p01(t, T["sixtythree"] - 0.1, 0.9), self.HI, a=0.6,
                                         seed=8)]
        lay = self.paper_map(cam, fills)
        if not wide:
            self.valley_ink(lay, cam, 1.0, self.ACC, a=0.4)
        self.sheet(img, lay)
        if not wide:
            self.terrain(img, cam)
        kx, ky = self.at(cam, *KTM)
        if t < T["spread"] + 0.6:
            self.ppin(img, kx, ky, t, t0 + 0.1, "crown", size=110, up=150, col=PINK)
        if not wide:
            self.black_box(img, 540, 1230, "A NEW LAW CODE", t, T["new"] - 0.1, size=74, bg=self.ACC, fg=PINK)
            self.decode(img, (540, 1335), "THE MULUKI AIN, UNDER JUNG BAHADUR", t, T["code"] - 0.05, self.mono[28], PINK,
                        track=2, anchor="m", cps=60)
        else:
            for k, pl in enumerate(HEADS):   # people everywhere fall under it
                x, y = self.at(cam, *pl)
                q = T["across"] - 0.35 + 0.09 * k
                self.person(img, x, y, t, q, size=74, col=PINK)
                if not ban and t > T["nepal4"] + 0.5:
                    if int((t - T["nepal4"] - 0.5) / 0.2) % 8 == k:
                        self.ring(img, x, y, t, T["nepal4"] + 0.5 + 0.2 * k, col=self.ACC, n=1, r1=90, dur=0.4)
            if not ban:
                self.black_box(img, 540, 1230, "CASTE LAW FOR ALL NEPAL", t, T["across"] - 0.1, size=70, bg=self.ACC,
                               fg=PINK)
            else:
                self.black_box(img, 540, 1230, "THE LAW TURNS", t, T["sixtythree"] + 0.1, size=74, bg=self.HI, fg=PINK)
            self.decode(img, (540, 1335), "TODAY'S BORDER SHOWN", t, T["spread"] + 0.9, self.mono[24], FADED, track=3,
                        anchor="m", cps=50)
        if not ban:
            self.year_stamp(img, "1854", 540, 450, t, t0 + 0.08, size=190)
        else:
            self.year_stamp(img, "1963", 540, 450, t, T["sixtythree"] - 0.1, prev="1854", size=190, fill=PINK)

    # ================= scene 4b: the ladder gets levelled =================
    def s_ladder(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        self.decode(img, (540, 440), "RANKED BY BIRTH", t, t0 + 0.02, self.A(110), self.INK, track=4, anchor="m", cps=40)
        d = ImageDraw.Draw(img)
        tb = T["banned"] - 0.1
        hs = (520, 390, 260, 130)
        for k, h in enumerate(hs):
            x = 225 + 210 * k
            g = eob(p01(t, t0 + 0.06 * k, 0.35), 1.4)
            v = p01(t, tb + 0.05 * k, 0.35)
            hh = lerp(h * g, 260, eob(v, 1.7) if v > 0 else 0)
            step = int((t - t0 - 0.45) / 0.2)
            hot = v <= 0 and step == k
            col = lerp(self.INK, self.HI, v) if v > 0 else (self.ACC if hot or k == 0 and step > 3 else self.INK)
            col = tuple(int(c) for c in col)
            d.rectangle([x - 90, 1230 - hh, x + 90, 1230], fill=col + (255,))
            self.person(img, x, 1230 - hh - 82, t, t0 + 0.08 + 0.06 * k, size=130, col=col)
        d.rectangle([100, 1230, 980, 1240], fill=self.SEC)
        if t >= T["caste4b"] - 0.1 and t < tb:
            self.black_box(img, 700, 700, "DISCRIMINATION", t, T["caste4b"] - 0.1, size=64, bg=self.ACC, fg=PINK)
        self.stamp_box(img, "BANNED", 540, 655, t, tb, col=self.ACC, size=170, rot=-7)
        self.black_box(img, 540, 1340, "EQUAL IN LAW, 1963", t, tb + 0.35, size=68, bg=self.HI, fg=PINK)
        self.snaps(img, t, [(T["caste4b"] + 0.35, 1.03), (tb + 0.6, 1.05)], 540, 975)

    def s_still(self, img, t, t0):
        self.archival_still(img, "aerial.jpg", t, t0, focus=(0.62, 0.5), z0=1.0, z1=1.12, dur=1.8, sat=0.7, pan=(40, 30))
        self.black_box(img, 540, 450, "THE LAW CHANGED", t, t0, size=92, bg=self.HI, fg=PINK, cps=45)
        self.black_box(img, 540, 600, "CASTE DID NOT VANISH", t, t0 + 0.55, size=84, bg=self.ACC, fg=PINK, cps=45)
        self.black_box(img, 540, 715, "BHAKTAPUR, 1962", t, t0 + 0.3, size=38, bg=PAPER, fg=PINK, cps=60)
        self.snaps(img, t, [(t0 + 1.1, 1.04)], 540, 975)

    # ================= scene 5: the answer =================
    def s_ask(self, img, t, t0):
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 1.5))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 680, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        self.decode(lay, (540, 1110), "SO WHO", t, t0 + 0.02, self.A(110), self.DARK, track=6, anchor="m", cps=30)
        self.big_word(lay, "WROTE IT?", 540, 1260, t, self.T["wrote5"] - 0.05, size=150, col=PAPER)
        self.zoom_layer(img, lay, z)
        self.snaps(img, t, [(t0 + 0.8, 1.04)], 540, 975)

    def s_answer(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 1900, 85.36, 27.70), (t0, 2500, 85.36, 27.70, 0.7),
                           (T["jaya5"] - 0.1, 3000, 85.36, 27.70, 0.6),
                           (T["malla5"] + 0.55, 3500, 85.38, 27.69, 0.6)], oy=900, drift=0.02)
        self.valley_sheet(img, cam, p01(t, t0 + 0.1, 1.2), self.ACC, 0.42)
        self.stamp_box(img, "BY TRADITION", 540, 400, t, t0, col=self.ACC, size=100, rot=-3)
        self.photo_pin(img, "king.jpg", 540, 780, 440, 590, t, t0 + 0.4, tilt=-3, focus=(0.5, 0.3), sat=0.7)
        self.credit(img, "king.jpg", t, t0 + 0.4)
        self.black_box(img, 540, 1190, "JAYASTHITI MALLA", t, T["jaya5"] - 0.1, size=110)
        self.black_box(img, 540, 1335, "1382-1395", t, T["malla5"] - 0.1, size=72, bg=self.ACC, fg=PINK)
        self.snaps(img, t, [(T["jaya5"] + 0.1, 1.03), (T["malla5"] + 0.9, 1.06)], 540, 975)

    def s_line(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        self.decode(img, (540, 420), "HE DID NOT", t, t0, self.mono[44], self.SEC, track=6, anchor="m", cps=50)
        self.big_word(img, "INVENT CASTE", 540, 520, t, t0 + 0.05, size=140, col=self.INK)
        ya, yb = 700, 1230
        x = 330
        u = ease_in_out(p01(t, t0 + 0.2, 1.0))
        d = ImageDraw.Draw(img)
        y = lerp(ya, yb, u)
        if u > 0:
            d.line([(x, ya), (x, y)], fill=self.SEC, width=14)
            for k in range(9):    # one tick per century
                yy = ya + (yb - ya) * (k + 0.5) / 9.3
                if yy < y:
                    d.line([(x - 22, yy), (x + 22, yy)], fill=self.SEC, width=6)
        self.year_stamp(img, "400s", 180, 700, t, t0 + 0.15, size=80, fill=self.INK)
        self.black_box(img, 390, 700, "CASTE IN RECORDS", t, T["caste5"] - 0.1, size=60, anchor="l", bg=self.SEC,
                       fg=self.DARK)
        self.decode(img, (390, 960), "~900 YEARS", t, T["caste5"] + 0.3, self.A(90), self.SEC, track=4, cps=40)
        q = t0 + 1.15
        self.year_stamp(img, "1382", 180, 1230, t, q, size=90, fill=self.ACC)
        if t >= q:
            self.pop(img, self.tile9("crown", 110, self.ACC, PINK), x, 1230, eob(p01(t, q, 0.25), 1.7))
        self.black_box(img, 410, 1230, "HIS CODE", t, q + 0.1, size=84, anchor="l", bg=self.ACC, fg=PINK)
        self.snaps(img, t, [(q + 0.45, 1.04), (q + 1.0, 1.07)], 540, 975)

    def s_folio(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 3)
        self.big_word(img, "HE WROTE", 540, 400, t, t0, size=120, col=PINK)
        self.paint_stroke(img, 190, 470, 700, 170, p01(t, T["down"] - 0.35, 0.3), col=self.ACC, seed=5)
        self.big_word(img, "THE RULES DOWN", 540, 555, t, T["down"] - 0.15, size=120, col=PINK)
        self.photo_pin(img, "folio.jpg", 540, 820, 860, 300, t, t0, tilt=-1.5, focus=(0.5, 0.5), sat=0.85)
        self.credit(img, "folio.jpg", t, t0)
        # a lens runs along the leaf and shows the writing large below
        key = "folio_big"
        if key not in self.cache:
            self.cache[key] = self._photo("folio.jpg", 2000, 698, (0.5, 0.5), 0.85)
        u = ease_in_out(p01(t, t0 + 0.35, 1.7))
        lx = lerp(250, 830, u)
        self.frame_box(img, (lx - 110, 750, lx + 110, 890), t, t0 + 0.3, col=self.ACC, width=8)
        s = eob(p01(t, t0 + 0.35, 0.25), 1.5)
        if s > 0.02:
            big = self.cache[key]
            cx = int((lx - 110) / 860 * 2000)
            crop = big.crop((max(0, min(1250, cx - 100)), 190, max(0, min(1250, cx - 100)) + 750, 190 + 270))
            card = Image.new("RGBA", (770, 290), self.ACC + (255,))
            card.paste(crop, (10, 10))
            self.pop(img, card, 540, 1170, s)
        self.black_box(img, 540, 1375, "REAL PAGE FROM HIS REIGN, 1386 (NOT THE CODE)", t, t0 + 0.6, size=40, cps=70)
        self.snaps(img, t, [(T["down"] + 0.35, 1.02), (T["down"] + 1.25, 1.045)], 540, 975)

    # ================= outro =================
    def _pieces(self, cam):
        """The valley blob cut into three by nearest town: masks + sprites (static camera, cached)."""
        if "pieces" not in self.cache:
            m = np.asarray(self._mask(cam, [self.valley]))
            yy, xx = np.mgrid[0:H, 0:W]
            pts = [self.at(cam, *p) for p in ((85.28, 27.735), (85.30, 27.635), (85.425, 27.69))]
            near = np.argmin([np.hypot(xx - x, yy - y) for x, y in pts], axis=0)
            self.cache["pieces"] = [Image.fromarray(np.where(near == k, m, 0).astype(np.uint8)).filter(
                ImageFilter.MinFilter(3)) for k in range(3)], pts
        return self.cache["pieces"]

    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 400), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8, anchor="m")
        cam = camera(2050, *U(85.36, 27.69), oy=985)
        ms, pts = self._pieces(cam)
        a = ease(p01(t, t0 + 0.05, 0.4))
        v = eob(p01(t, T["three"] - 0.1, 0.4), 1.6) if t > T["three"] - 0.1 else 0
        cols = (self.ACC, PAPER, self.HI)
        off = ((-36, -26), (-28, 46), (44, 4))
        if v <= 0:   # still one valley: no cracks yet
            c = tuple(int(q) for q in lerp(self.DARK, self.INK, a))
            img.paste(c + (255,), (0, 0), self._mask(cam, [self.valley]))
            vx, vy = self.at(cam, 85.35, 27.70)
            self.ppin(img, vx, vy + 40, t, t0 + 0.4, "crown", size=120, up=165, col=self.ACC)
            self.ring(img, vx, vy + 40, t, t0 + 0.9, col=self.ACC, r1=200)
            self.black_box(img, vx, vy + 105, "KATHMANDU VALLEY", t, t0 + 0.65, size=48)
        for k in range(3 if v > 0 else 0):
            c = lerp(self.DARK, lerp(self.INK, cols[k], min(1, v)), a)
            c = tuple(int(q) for q in c)
            m = ImageChops.offset(ms[k], int(off[k][0] * v), int(off[k][1] * v))
            img.paste(c + (255,), (0, 0), m)
        for k, nm in enumerate(("KATHMANDU", "PATAN", "BHAKTAPUR")):
            x, y = pts[k][0] + off[k][0], pts[k][1] + off[k][1]
            q = T["three"] + 0.05 + 0.1 * k
            if t >= q:
                self.pop(img, self.tile9("crown", 84, PINK, cols[k]), x, y, eob(p01(t, q, 0.25), 1.7))
                self.black_box(img, x, y + 74, nm, t, q, size=36, cps=50)
        self.typed(img, 540, 520, ["ONE VALLEY"], t, T["one"] - 0.25, self.A(110), fill=self.INK, cps=30, anchor="m",
                   cursor=False)
        self.big_word(img, "THREE KINGDOMS", 540, 625, t, T["three"] - 0.1, size=130, col=self.ACC)
        self.year_stamp(img, "1482", 540, 1375, t, T["kingdoms"] - 0.1, size=120, fill=self.INK)
        self.snaps(img, t, [(T["one"] - 0.6, 1.03), (T["becomes"] - 0.05, 1.05), (T["kingdoms"] + 0.4, 1.07)], 540, 975)
