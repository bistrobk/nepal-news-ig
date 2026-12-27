"""Ep 12 look: one valley becomes three kingdoms (1482 -> 1619). Paper maps, a valley that cracks in three.

Shot list: drafts/h12-valley/shots.md. Every cut comes from the real voice times (self.w).
Colour rule: red (ACC) = Kathmandu, green (HI) = Patan, dark ink = Bhaktapur and everything else.
Borders are schematic: the valley outline cut by nearest town. The screen says so.
"""
import numpy as np
from PIL import Image, ImageChops, ImageDraw, ImageFilter

from bot.ashoka import FADED, PAPER, PINK, eob
from bot.explainer import FPS, H, W, camera, dotted_line_draw, ease_in_out
from bot.motion import U, lerp as lerp_col, p01
from bot.reel import clamp, ease
from bot.shamsuddin import BHAKT, ShamsuddinExplainer

# emblem points, one per kingdom: Kathmandu, Patan, Bhaktapur (also the seeds of the three regions)
SEEDS = [(85.275, 27.735), (85.300, 27.640), (85.425, 27.690)]
NAMES = ["KATHMANDU", "PATAN", "BHAKTAPUR"]
MID = (85.35, 27.70)
K, P, B = 0, 1, 2


def lerp(a, b, p):
    """Blend two numbers, or two colours (tuples)."""
    return tuple(int(v) for v in lerp_col(a, b, clamp(p))) if isinstance(a, tuple) else a + (b - a) * p


def clip_near(ring, a, b):
    """Part of a closed ring (N x 2) that is nearer to a than to b."""
    a, b = np.array(a), np.array(b)
    n, c = b - a, (b @ b - a @ a) / 2
    f = ring @ n - c
    out = []
    for i in range(len(ring)):
        j = (i + 1) % len(ring)
        if f[i] <= 0:
            out.append(ring[i])
        if f[i] * f[j] < 0:
            out.append(ring[i] + (ring[j] - ring[i]) * f[i] / (f[i] - f[j]))
    return np.array(out)


class ValleyExplainer(ShamsuddinExplainer):
    EP = "EP 12 · HISTORY OF NEPAL"
    EP_SUB = "MALLA NEPAL · 1482-1619"
    NEXT_LINE = "NEXT: PRATAP MALLA"

    # ---------- helpers ----------
    @property
    def KC(self):
        return (self.ACC, self.HI, PINK)

    def regions(self):
        """Three rings (map units) and the border paths between them, each from the shared point outward."""
        if "regions" not in self.cache:
            s = [np.array(U(*p)) for p in SEEDS]
            rings = []
            for i in range(3):
                r = np.asarray(self.valley, float)
                for j in range(3):
                    if j != i:
                        r = clip_near(r, s[i], s[j])
                rings.append(r)
            borders = {}
            for i, j in ((K, P), (K, B), (P, B)):
                q = [p for p in rings[i] if abs(np.hypot(*(p - s[i])) - np.hypot(*(p - s[j]))) < 1e-7]
                k = 3 - i - j
                q.sort(key=lambda p: abs(np.hypot(*(p - s[k])) - np.hypot(*(p - s[i]))))
                a, b = q[0], q[-1]
                rg = np.random.default_rng(20 + i * 3 + j)
                u = np.linspace(0, 1, 11)[:, None]
                n = np.array([-(b - a)[1], (b - a)[0]]) / np.hypot(*(b - a))
                jit = rg.uniform(-0.006, 0.006, (11, 1))
                jit[0] = jit[-1] = 0
                borders[(i, j)] = a + (b - a) * u + n * jit
            torn = []
            for i, ring in enumerate(rings):
                out, m = [], len(ring)
                for a in range(m):
                    p0, p1 = ring[a], ring[(a + 1) % m]
                    out.append(p0)
                    for path in borders.values():
                        for q in (path, path[::-1]):
                            if np.hypot(*(p0 - q[0])) < 1e-6 and np.hypot(*(p1 - q[-1])) < 1e-6:
                                out.extend(q[1:-1])
                torn.append(np.array(out))
            self.cache["regions"] = (torn, borders)
        return self.cache["regions"]

    def region_ink(self, k, p, col, a=0.55, centre=None, seed=3):
        """Fill for paper_map: ink that bleeds from a point through one kingdom (noisy edge)."""
        def f(lay, cam, land):
            if p <= 0 or a <= 0.01:
                return
            m = self._mask(cam, [self.regions()[0][k]])
            if p < 1:
                cx, cy = self.at(cam, *(centre or SEEDS[k]))
                r = np.random.default_rng(seed)
                ph, amp = r.uniform(0, 2 * np.pi, 7), r.uniform(0.03, 0.08, 7)
                th = np.linspace(0, 2 * np.pi, 160, endpoint=False)
                rad = (20 + 0.27 * cam.scale * ease_in_out(p)) * (
                    1 + sum(amp[q] * np.sin((q + 2) * th + ph[q] + p * 3) for q in range(7)))
                c = Image.new("L", (W, H), 0)
                ImageDraw.Draw(c).polygon(list(zip((cx + rad * np.cos(th)).tolist(), (cy + rad * np.sin(th)).tolist())),
                                          fill=255)
                m = ImageChops.multiply(m, c.filter(ImageFilter.GaussianBlur(3)))
            self.tint(lay, m, col, a)
        return f

    def outline(self, img, cam, p=1.0, col=PINK, width=6):
        """The valley rim, inked round over p."""
        r = np.asarray(self.valley, float)
        r = np.vstack([r, r[:1]])
        n = max(2, int(len(r) * ease_in_out(clamp(p))))
        xs, ys = cam(r[:n, 0], r[:n, 1])
        ImageDraw.Draw(img).line(list(zip(xs.tolist(), ys.tolist())), fill=col, width=width, joint="curve")

    def border(self, img, cam, pair, p, col=PINK, width=9):
        """Jagged crack along a kingdom border, from the middle of the valley outward."""
        if p <= 0:
            return
        path = self.regions()[1][pair]
        xs, ys = cam(path[:, 0], path[:, 1])
        q = ease(clamp(p)) * (len(path) - 1)
        k = int(q)
        pts = list(zip(xs.tolist(), ys.tolist()))
        part = pts[:k + 1]
        if k < len(pts) - 1:
            part.append((lerp(pts[k][0], pts[k + 1][0], q - k), lerp(pts[k][1], pts[k + 1][1], q - k)))
        d = ImageDraw.Draw(img)
        d.line(part, fill=PAPER, width=width + 10, joint="curve")
        d.line(part, fill=col, width=width, joint="curve")

    def vmap(self, img, cam, fills=(), rim=1.0):
        lay = self.paper_map(cam, list(fills)).convert("RGBA")
        self.terrain(lay, cam)
        self.outline(lay, cam, rim)
        self.sheet(img, lay.convert("RGB"))

    def blur_bg(self, img, name, t, t0, dark=0.42, focus=(0.5, 0.5)):
        """A painting blown up, blurred and darkened: a textured stage for cards."""
        key = ("blur", name, dark)
        if key not in self.cache:
            im = self._photo(name, 324, 576, focus, 0.7).filter(ImageFilter.GaussianBlur(5))
            im = im.resize((int(W * 1.12), int(H * 1.12)), Image.BICUBIC)
            self.cache[key] = Image.blend(Image.new("RGB", im.size, self.DARK), im, dark)
        im = self.cache[key]
        u = ease_in_out(p01(t, t0 - 0.4, 4.5))
        x, y = int((im.width - W) * u), int((im.height - H) * (1 - u))
        img.paste(im.crop((x, y, x + W, y + H)).convert("RGBA"), (0, 0))
        img.paste((0, 0, 0, 255), (0, 0), self._vignette())

    def crown(self, img, x, y, t, t0, size=90, col=None, a=1.0, rot=0.0):
        """Loose crown sprite, pops with overshoot."""
        if t < t0:
            return
        col = col or PINK
        key = ("crown12", size, col)
        if key not in self.cache:
            S = size * 2
            lay = Image.new("RGBA", (S * 2, S * 2), (0, 0, 0, 0))
            self.icon(ImageDraw.Draw(lay), "crown", S, S, S * 0.45, col)
            self.cache[key] = lay.resize((S, S), Image.LANCZOS)
        lay = self.cache[key]
        if abs(rot) > 0.2:
            lay = lay.rotate(rot, resample=Image.BICUBIC)
        self.pop(img, lay, x, y, eob(p01(t, t0, 0.25), 1.7), a=a)

    def royal(self, img, x, y, t, t0, size=130, col=None, crown_t=None):
        """Head and shoulders; the crown (same ink) lands at crown_t."""
        self.person(img, x, y, t, t0, size=size, col=col or PINK)
        if crown_t is not None:
            self.crown(img, x, y - size * 0.76, t, crown_t, size=int(size * 0.42), col=col or PINK)

    def note(self, img, text, y, t, t0, col=None, cps=60):
        self.decode(img, (540, y), text, t, t0, self.mono[26], col or PINK, track=2, anchor="m", cps=cps)

    def pagoda(self, img, cx, base, tiers, p, col, line, w0=280):
        """Stepped plinth, then `tiers` roofs; the top one pops in over p."""
        d = ImageDraw.Draw(img)
        for k in range(3):
            hw = w0 * (0.56 - 0.06 * k)
            d.rectangle([cx - hw, base - 22 * (k + 1), cx + hw, base - 22 * k - 3], fill=col)
        y = base - 66
        for k in range(tiers):
            s = eob(clamp(p), 1.8) if k == tiers - 1 else 1.0
            if s <= 0.02:
                break
            w = w0 * 0.82 ** k
            wall, roof = 46 * s, 54 * s
            d.rectangle([cx - w * 0.29 * s, y - wall, cx + w * 0.29 * s, y], fill=line)
            for q in (-0.17, 0, 0.17):
                d.line([(cx + w * q * s, y - wall), (cx + w * q * s, y)], fill=col, width=6)
            yr = y - wall
            d.polygon([(cx - w * 0.53 * s, yr + 8), (cx + w * 0.53 * s, yr + 8), (cx + w * 0.24 * s, yr - roof),
                       (cx - w * 0.24 * s, yr - roof)], fill=col)
            y = yr - roof + 2
        d.polygon([(cx - 13, y), (cx + 13, y), (cx, y - 46)], fill=col)
        return y - 46

    # ---------- shot list ----------
    def _build_shots(self):
        w = self.w
        T = {}
        cues = {
            0: {"fourteen0": "Fourteen", "eightytwo": "eighty-two", "king": "king", "dead": "dead", "six": "six",
                "sons": "sons", "share": "share", "one0": "one", "valley0": "valley"},
            1: {"how1": "How", "become": "become", "three1": "three", "kingdoms": "kingdoms"},
            2: {"at2": "At", "first": "first", "brothers2": "brothers", "ruled": "ruled", "together": "together",
                "then2": "Then", "fourteen2": "fourteen", "eightyfour": "eighty-four", "ratna": "Ratna",
                "took": "took", "ktm2": "Kathmandu", "brother2": "brother", "raya": "Raya", "kept": "kept",
                "bhak2": "Bhaktapur"},
            3: {"nobles": "Nobles", "ran": "ran", "patan": "Patan", "ktm3": "Kathmandu", "seized": "seized",
                "then3": "Then", "sixteen": "sixteen", "nineteen": "nineteen", "two": "two",
                "brothers3": "brothers", "split": "split", "again": "again"},
            4: {"three4": "Three", "courts": "courts", "one4": "one", "valley4": "valley", "fought": "fought",
                "married": "married", "tried": "tried", "outbuild": "outbuild", "other": "other"},
            5: {"so": "So", "how5": "how", "cracked": "cracked", "valley5": "valley", "finished": "finished",
                "hundred": "hundred", "thirty": "thirty-seven", "years": "years", "later": "later"},
            6: {"next": "Next", "pratap": "Pratap", "malla6": "Malla", "follow": "Follow"},
        }
        for i, m in cues.items():
            for k, word in m.items():
                T[k] = w(i, word)
        T["broA"], T["broB"] = w(5, "Brothers"), w(5, "brothers", 1)
        T["end"] = T["follow"] - 0.05
        self.T = T
        sc = self.scenes
        self.ch1_t, self.ch2_t = sc[2][0] - 1.1, sc[3][0] - 1.1
        self.ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", "The brothers", "BHAKTAPUR, 1482")
        self.ch2 = lambda img, t, t0: self.s_chapter(img, t, t0, "02", "The nobles", "PATAN, NEXT DOOR")
        self.shots = [
            (0.0, self.s_h_ktm),
            (0.3, self.s_h_map),
            (0.6, self.s_h_crowns),
            (0.9, self.s_h_six),
            (1.2, self.s_h_bhak),
            (1.5, self.s_title),
            (T["king"] - 0.1, self.s_king),
            (T["sons"] - 0.1, self.s_sons),
            (T["how1"] - 0.1, self.s_q),
            (T["three1"] - 0.1, self.s_panels),
            (self.ch1_t, self.ch1),
            (T["at2"] - 0.1, self.s_together),
            (T["then2"] - 0.1, self.s_split1),
            (self.ch2_t, self.ch2),
            (T["nobles"] - 0.1, self.s_nobles),
            (T["ktm3"] - 0.1, self.s_split2),
            (T["three4"] - 0.1, self.s_courts),
            (T["fought"] - 0.1, self.s_fought),
            (T["tried"] - 0.1, self.s_build),
            (T["so"] - 0.1, self.s_ask),
            (T["broA"] - 0.1, self.s_crack),
            (T["broB"] - 0.1, self.s_line),
            (T["hundred"] - 0.1, self.s_years),
            (T["next"] - 0.1, self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.no_caps = [self.ch1, self.ch2, self.s_endcard]
        self.big = [self.ch1_t, self.ch2_t, T["end"]]

    # ================= hook montage, 5 shots x 0.3 s =================
    def s_h_ktm(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        self.photo_pin(img, "ktm.jpg", 540, 780, 900, 700, t, t0 - 0.12, tilt=-3, sat=0.95)
        self.ep_strip(img, t, self.INK, self.SEC)

    def s_h_map(self, img, t, t0):
        cam = camera(2650 * (1 + 0.4 * (t - t0)), *U(*MID), oy=800)
        self.vmap(img, cam, [self.region_ink(k, 1, (self.ACC, self.HI, FADED)[k], 0.5) for k in range(3)])
        for q, pr in enumerate(((K, P), (K, B), (P, B))):
            self.border(img, cam, pr, p01(t, t0 - 0.08 + 0.03 * q, 0.22), width=14)
        self.ep_strip(img, t, PINK, PINK)

    def s_h_crowns(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        for k, col in enumerate((self.ACC, PAPER, self.HI)):
            self.pop(img, self.tile9("crown", 290, col, PINK if k == 1 else PAPER), 220 + 320 * k, 790,
                     eob(p01(t, t0 - 0.1 + 0.05 * k, 0.2), 1.7))
        self.ep_strip(img, t, self.INK, self.SEC)

    def s_h_six(self, img, t, t0):
        self.paper_flat(img, t, t0, 1)
        self.big_word(img, "6 SONS", 540, 650, t, t0, size=360, col=PINK)
        for k in range(6):
            self.person(img, 165 + 150 * k, 1060, t, t0 - 0.12 + 0.03 * k, size=150)
        self.ep_strip(img, t, PINK, PINK)

    def s_h_bhak(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        self.photo_pin(img, "bhak.jpg", 540, 780, 900, 700, t, t0 - 0.12, tilt=3, sat=0.95)
        self.ep_strip(img, t, self.INK, self.SEC)

    # ================= scene 0 =================
    def s_title(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 1)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.outline(lay, camera(2700, *U(*MID), oy=860), p01(t, t0 - 0.12, 0.85), col=FADED, width=8)
        self.decode(lay, (540, 440), "KATHMANDU VALLEY, NEPAL", t, t0, self.mono[36], PINK, track=5, anchor="m", cps=45)
        rot = -14 * ease_in_out(p01(t, T["eightytwo"] + 0.75, 0.6))
        self.crown(lay, 540 - rot * 3, 640, t, t0 - 0.06, size=230, rot=rot)
        self.big_word(lay, "1482", 540, 970, t, T["fourteen0"] - 0.1, size=400, col=PINK, font="D")
        self.black_box(lay, 540, 1260, "ONE KING, ONE VALLEY", t, t0 + 0.3, size=88)
        self.zoom_layer(img, lay, 1 + 0.05 * ease_in_out(p01(t, t0, 2.7)))
        self.snaps(img, t, [(T["eightytwo"] + 0.3, 1.03), (T["eightytwo"] + 0.8, 1.06)], 540, 900)

    def s_king(self, img, t, t0):
        T = self.T
        self.archival_still(img, "temple.jpg", t, t0, focus=(0.5, 0.5), z0=1.0, z1=1.13, dur=1.7, sat=0.75, pan=(0, -40))
        self.black_box(img, 540, 1110, "KING YAKSHA MALLA", t, t0, size=104, cps=45)
        self.stamp_box(img, "DEAD, 1482", 540, 480, t, T["dead"] - 0.1, col=PAPER, size=170, rot=-6)
        self.black_box(img, 540, 1245, "HIS WIDOW'S TEMPLE TO HIM, BHAKTAPUR", t, T["dead"] + 0.2, size=48, bg=PAPER,
                       fg=PINK, cps=80)
        self.snaps(img, t, [(T["dead"] + 0.45, 1.05)], 540, 975)

    def s_sons(self, img, t, t0):
        T = self.T
        cam = self.rig(t, [(t0, 2200, *MID), (t0, 2650, *MID, 0.6), (T["one0"] - 0.1, 3000, *MID, 0.6),
                           (T["valley0"] + 0.75, 2750, *MID, 0.7)], oy=880, drift=0.012)
        self.vmap(img, cam, [self.region_ink(k, 1, FADED, 0.3 * p01(t, T["one0"] - 0.1, 0.4)) for k in range(3)])
        x0, y0 = self.at(cam, *MID)
        z = cam.scale / 2650
        d = ImageDraw.Draw(img)
        for k in range(6):
            a = -np.pi / 2 + (k + 0.5) * np.pi / 3
            x, y = x0 + 300 * z * np.cos(a), y0 + 225 * z * np.sin(a)
            q = T["valley0"] + 0.35 + 0.16 * k
            if t > q:                      # each son pulls a line to the one crown
                dotted_line_draw(d, [(x, y + 20), (x0, y0)], ease_in_out(p01(t, q, 0.35)), PINK, width=8, dash=16,
                                 gap=11, arrow=0)
        self.pop(img, self.tile9("crown", 150, PINK, PAPER), x0, y0,
                 eob(p01(t, T["one0"] - 0.1, 0.25), 1.7) * (1 + 0.1 * np.sin(p01(t, T["valley0"] + 1.3, 0.4) * np.pi)))
        for k in range(6):
            a = -np.pi / 2 + (k + 0.5) * np.pi / 3
            self.person(img, x0 + 300 * z * np.cos(a), y0 + 225 * z * np.sin(a), t, t0 - 0.05 + 0.07 * k, size=140)
        self.black_box(img, 540, 410, "SIX SONS", t, t0, size=120)
        self.black_box(img, 540, 1310, "ONE VALLEY", t, T["one0"] - 0.1, size=96)
        self.ring(img, x0, y0, t, T["one0"], col=PINK, r1=230)

    # ================= scene 1: the question =================
    def s_q(self, img, t, t0):
        T = self.T
        self.blur_bg(img, "ktm.jpg", t, t0, 0.62)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.big_word(lay, "?", 540, 640, t, t0, size=560, col=self.INK, font="D")
        self.big_word(lay, "HOW DID IT", 540, 1080, t, t0 + 0.1, size=140, col=self.INK)
        self.big_word(lay, "BECOME", 540, 1240, t, T["become"] - 0.1, size=190, col=self.INK)
        self.zoom_layer(img, lay, 1 + 0.05 * ease_in_out(p01(t, t0, 1.9)))
        self.snaps(img, t, [(T["become"] + 0.45, 1.05)], 540, 975)

    def s_panels(self, img, t, t0):
        """Three panels, three colours: the colour code for the whole film."""
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        d = ImageDraw.Draw(img)
        for k, (col, fg, nm) in enumerate(((self.ACC, PINK, "KATHMANDU"), (self.HI, PAPER, "PATAN"),
                                           (PAPER, PINK, "BHAKTAPUR"))):
            q = t0 - 0.12 + 0.13 * k
            s = eob(p01(t, q, 0.32), 1.1)
            y0 = 260 + 380 * k
            x1 = W * min(1.0, s)
            if x1 > 2:
                d.rectangle([0, y0, x1, y0 + 372], fill=col)
                bump = 1 + 0.16 * np.sin(np.pi * p01(t, T["kingdoms"] - 0.05 + 0.14 * k, 0.3))
                self.pop(img, self.tile9("crown", 200, fg, col), 190, y0 + 186, eob(p01(t, q + 0.12, 0.25), 1.6) * bump)
                self.decode(img, (330, y0 + 236), nm, t, q + 0.14, self.A(136), fg, track=4, cps=36)
        self.snaps(img, t, [(T["kingdoms"] + 0.45, 1.04)], 540, 900)

    # ================= scene 2 =================
    def s_together(self, img, t, t0):
        T = self.T
        self.blur_bg(img, "bhak.jpg", t, t0, 0.6)
        self.photo_pin(img, "bhak.jpg", 540, 690, 860, 590, t, t0 - 0.03, tilt=-2, sat=0.9)
        self.black_box(img, 540, 385, "BHAKTAPUR, THE CAPITAL", t, t0 + 0.05, size=72)
        self.black_box(img, 540, 985, "PAINTED LATER, IN 1854", t, T["first"] + 0.2, size=38, cps=60)
        for k in range(6):
            x = 190 + 140 * k
            hop = -26 * np.sin(np.pi * p01(t, T["ruled"] - 0.05 + 0.06 * k, 0.3))
            self.person(img, x, 1135 + hop, t, T["brothers2"] - 0.45 + 0.07 * k, size=130, col=PAPER)
        d = ImageDraw.Draw(img)
        u = ease(p01(t, T["together"] - 0.15, 0.35))
        if u > 0:                      # one bar under all six
            d.rectangle([540 - 420 * u, 1222, 540 + 420 * u, 1236], fill=self.INK)
        self.black_box(img, 540, 1310, "THEY RULE TOGETHER", t, T["together"] - 0.1, size=84, bg=PAPER, fg=PINK)
        self.credit(img, "bhak.jpg", t, t0)
        self.snaps(img, t, [(t0 + 0.55, 1.03), (T["together"] + 0.45, 1.06)], 540, 975)

    def s_split1(self, img, t, t0):
        """Hero map 1: 1482 -> 1484. Ratna walks to Kathmandu; Raya keeps Bhaktapur."""
        T = self.T
        cam = self.rig(t, [(t0, 2300, *MID), (t0, 2700, 85.365, 27.70, 0.6),
                           (T["eightyfour"] - 0.1, 2950, 85.375, 27.695, 0.5),
                           (T["ratna"] - 0.1, 2650, 85.35, 27.70, 0.6),
                           (T["ktm2"] - 0.1, 3000, 85.33, 27.705, 0.7),
                           (T["raya"] - 0.15, 2900, 85.375, 27.695, 0.7),
                           (T["bhak2"] + 0.1, 2650, *MID, 0.6)], oy=880, drift=0.012)
        took, bh = T["took"] - 0.05, T["bhak2"] - 0.1
        z = cam.scale / 2700
        self.vmap(img, cam, [self.region_ink(K, p01(t, took, 0.9), self.ACC, 0.62, seed=4),
                             self.region_ink(B, p01(t, bh, 0.8), FADED, 0.6, seed=6)])
        self.border(img, cam, (K, B), p01(t, took + 0.25, 0.5))
        self.border(img, cam, (K, P), p01(t, took + 0.35, 0.5))
        self.border(img, cam, (P, B), p01(t, bh, 0.5))
        bx, by = self.at(cam, 85.425, 27.69)
        kx, ky = self.at(cam, *SEEDS[K])
        # the brothers stand in Bhaktapur; Ratna leaves
        for k in range(5):
            gone = 1 - p01(t, T["raya"] - 0.1, 0.25)
            if gone > 0:
                x, y = bx + (-95 + 95 * (k % 3) + 47 * (k // 3)) * z, by + (-60 + 95 * (k // 3)) * z
                self.pop(img, self.head(100, PINK), x, y, eob(p01(t, t0 + 0.04 * k, 0.25), 1.6) * gone)
        u = ease_in_out(p01(t, T["ratna"] - 0.1, took - T["ratna"] + 0.2))
        sx, sy = bx - 175 * z, by + 20 * z
        hx, hy = lerp(sx, kx, u), lerp(sy, ky, u) - 70 * np.sin(np.pi * u)
        hy -= abs(np.sin(u * np.pi * 4)) * 14
        if 0 < u and t < T["raya"] - 0.1:
            dotted_line_draw(ImageDraw.Draw(img), [(sx, sy + 50), (lerp(sx, kx, u), lerp(sy, ky, u) + 50)], 1.0, self.ACC,
                             width=8, dash=16, gap=11, arrow=0)
        self.royal(img, hx, hy, t, t0 + 0.2, size=145, crown_t=took + 0.1)
        self.ring(img, kx, ky, t, took + 0.1, col=self.ACC, r0=100, r1=240)
        if t >= T["raya"] - 0.1:
            self.royal(img, bx, by - 10, t, T["raya"] - 0.1, size=145, crown_t=T["raya"] + 0.15)
            self.ring(img, bx, by, t, bh, col=PINK, r1=220)
        self.black_box(img, kx, ky + 118, "RATNA", t, T["ratna"] + 0.75, size=54)
        self.black_box(img, bx, by + 108, "RAYA", t, T["raya"] + 0.1, size=54)
        if t < T["eightyfour"] - 0.1:
            self.year_stamp(img, "1482", 540, 420, t, t0, size=190)
        else:
            self.year_stamp(img, "1484", 540, 420, t, T["eightyfour"] - 0.1, prev="1482", size=190)
        if t < T["raya"] - 0.1:
            self.black_box(img, 540, 1305, "RATNA TAKES KATHMANDU", t, T["took"] - 0.1, size=80, bg=self.ACC, fg=PINK)
        else:
            self.black_box(img, 540, 1305, "RAYA KEEPS BHAKTAPUR", t, T["raya"] - 0.1, size=80)
        self.note(img, "BORDERS SIMPLIFIED", 1392, t, took + 0.5) if t < T["raya"] + 0.35 else \
            self.note(img, "BANEPA, A 4TH PIECE, WAS SOON ABSORBED", 1392, t, T["raya"] + 0.35, cps=95)

    # ================= scene 3 =================
    def s_nobles(self, img, t, t0):
        T = self.T
        self.blur_bg(img, "patan.jpg", t, t0, 0.6)
        self.photo_pin(img, "patan.jpg", 540, 690, 860, 590, t, t0 - 0.03, tilt=2, sat=0.9)
        self.black_box(img, 540, 385, "PATAN, 1500s", t, t0 + 0.05, size=88)
        for k in range(5):
            self.person(img, 220 + 160 * k, 1120, t, T["nobles"] + 0.1 + 0.09 * k, size=140, col=PAPER)
        self.black_box(img, 540, 1290, "NOBLES RUN PATAN", t, T["patan"] - 0.1, size=96, bg=self.HI, fg=PAPER)
        lit = int((t - T["patan"] - 0.35) / 0.2)
        if 0 <= lit < 5:
            self.ring(img, 220 + 160 * lit, 1105, t, T["patan"] + 0.35 + 0.2 * lit, col=self.INK, n=1, r1=100, dur=0.35)
        self.black_box(img, 540, 985, "PAINTED LATER, IN 1855", t, T["patan"] + 0.45, size=38, cps=60)
        self.credit(img, "patan.jpg", t, t0)
        self.snaps(img, t, [(T["patan"] + 0.45, 1.04), (T["patan"] + 1.1, 1.07)], 540, 900)

    def s_split2(self, img, t, t0):
        """Hero map 2: Kathmandu takes Patan (c. 1600), then two brothers split them (1619)."""
        T = self.T
        cam = self.rig(t, [(t0, 2500, *MID), (t0, 3050, 85.32, 27.70, 0.6),
                           (T["seized"] - 0.1, 3000, 85.335, 27.695, 0.6),
                           (T["then3"] - 0.1, 2850, 85.335, 27.70, 0.7),
                           (T["two"] - 0.1, 3000, 85.335, 27.695, 0.6),
                           (T["again"] + 0.6, 2650, *MID, 0.8)], oy=872, drift=0.012)
        se, sp = T["seized"] - 0.1, T["split"] - 0.1
        z = cam.scale / 2700
        took, green = p01(t, se, 0.9), p01(t, sp, 0.9)
        self.vmap(img, cam, [
            self.region_ink(K, 1, self.ACC, 0.62), self.region_ink(B, 1, FADED, 0.6),
            self.region_ink(P, 1, self.HI, 0.6 * (1 - took)),
            self.region_ink(P, took, self.ACC, 0.62 * (1 - green), centre=(85.28, 27.69), seed=5),
            self.region_ink(P, green, self.HI, 0.68, seed=8)])
        self.border(img, cam, (K, B), 1)
        self.border(img, cam, (P, B), 1)
        self.border(img, cam, (K, P), 1 - took if t < sp else p01(t, sp, 0.4), width=9 if t < sp else 13)
        kx, ky = self.at(cam, *SEEDS[K])
        px, py = self.at(cam, *SEEDS[P])
        bx, by = self.at(cam, *SEEDS[B])
        two = T["two"] - 0.1
        self.pop(img, self.tile9("crown", 104, PINK, PAPER), bx, by, eob(p01(t, t0 + 0.15, 0.25), 1.6)
                 * (1 + 0.18 * np.sin(np.pi * p01(t, T["again"] + 1.0, 0.3))))
        self.black_box(img, bx, by + 84, "BHAKTAPUR", t, t0 + 0.2, size=44)
        if t < two:
            self.pop(img, self.tile9("crown", 116, PINK, PAPER), kx, ky, eob(p01(t, t0, 0.25), 1.6))
            self.black_box(img, kx, ky + 92, "KATHMANDU", t, t0 + 0.05, size=46)
            if t < se + 0.45:
                self.pop(img, self.tile9("house", 104, PINK, PAPER), px, py, eob(p01(t, t0 + 0.1, 0.25), 1.6))
            self.black_box(img, px, py + 80, "PATAN", t, t0 + 0.15, size=46)
            self.sweep_arrow(img, (kx - 130 * z, ky + 30 * z), (px - 90 * z, py + 10 * z), p01(t, se, 0.45), col=PINK,
                             bend=0.35, width=14, head=48)
            self.ring(img, px, py, t, se + 0.35, col=self.ACC, r1=230)
            if t >= se + 0.45:
                self.pop(img, self.tile9("crown", 104, PINK, PAPER), px, py, eob(p01(t, se + 0.45, 0.25), 1.7))
            for q in (T["then3"] - 0.1, T["nineteen"] + 0.1):
                self.ring(img, (kx + px) / 2, (ky + py) / 2, t, q, col=PINK, n=1, r1=260)
        else:
            u = eob(p01(t, sp, 0.45), 1.3) if t >= sp else 0
            mx, my = (kx + px) / 2, (ky + py) / 2
            self.royal(img, lerp(mx - 80 * z, kx, u), lerp(my, ky - 45, u), t, two, size=124,
                       crown_t=sp + 0.25)
            self.royal(img, lerp(mx + 80 * z, px, u), lerp(my, py + 14, u), t, two + 0.12, size=124,
                       crown_t=sp + 0.35)
            self.black_box(img, max(kx, 260), ky + 62, "LAKSHMI NARASIMHA", t, sp + 0.35, size=46)
            self.black_box(img, max(px, 260), py + 122, "SIDDHI NARASIMHA", t, sp + 0.55, size=46)
            for k, (x, y) in enumerate(((kx, ky), (px, py), (bx, by))):
                self.ring(img, x, y, t, T["again"] + 1.15 + 0.2 * k, col=self.KC[k], n=1, r1=200, dur=0.6)
        if t < T["sixteen"] - 0.1:
            self.year_stamp(img, "1597", 540, 368, t, se, size=160)
            self.black_box(img, 540, 474, "OR ABOUT 1600", t, se + 0.35, size=44, bg=PAPER, fg=PINK)
        else:
            self.year_stamp(img, "1619", 540, 368, t, T["sixteen"] - 0.1, prev="1597", size=160)
        if t < se:
            pass
        elif t < T["sixteen"] - 0.1:
            self.black_box(img, 540, 1305, "KATHMANDU SEIZES PATAN", t, se, size=80, bg=self.ACC, fg=PINK)
        elif t < two:
            self.black_box(img, 540, 1305, "KING SHIVASIMHA DIES", t, T["sixteen"] - 0.1, size=84, cps=50)
        elif t < T["again"] + 1.05:
            self.black_box(img, 540, 1305, "TWO MORE BROTHERS", t, two, size=84)
        else:
            self.black_box(img, 540, 1300, "THREE KINGDOMS", t, T["again"] + 1.05, size=100)
        self.note(img, "BORDERS SIMPLIFIED", 1392, t, t0 + 0.3)

    # ================= scene 4 =================
    def s_courts(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        close = eob(p01(t, T["one4"] - 0.1, 0.35), 1.6) if t > T["one4"] - 0.1 else 0
        for k, (nm, lab, col, fg) in enumerate((("ktm.jpg", "KATHMANDU", self.ACC, PINK),
                                                ("patan.jpg", "PATAN", self.HI, PAPER),
                                                ("bhak.jpg", "BHAKTAPUR", PAPER, PINK))):
            s = eob(p01(t, t0 - 0.14 + 0.13 * k, 0.35), 1.1)
            if s <= 0:
                continue
            strip = self._photo(nm, 1010, 316, (0.5, 0.62), 0.9)
            pan = int(28 * ease_in_out(p01(t, t0, 2.8)) * (1 if k % 2 else -1))
            x = int(lerp(W if k % 2 else -W, 70, s))
            y = int(400 + 340 * k + (1 - k) * 12 * close)
            img.paste(strip.crop((35 + pan, 0, 975 + pan, 316)), (x, y))
            ImageDraw.Draw(img).rectangle([x - 28, y, x - 1, y + 316], fill=col)
            self.black_box(img, x + 24, y + 262, lab, t, t0 + 0.15 + 0.13 * k, size=66, bg=col, fg=fg, anchor="l")
        if t < T["one4"] - 0.1:
            self.black_box(img, 540, 310, "THREE COURTS", t, t0 + 0.05, size=104, bg=PAPER, fg=PINK)
        else:
            self.black_box(img, 540, 310, "ONE VALLEY", t, T["one4"] - 0.1, size=104, bg=PAPER, fg=PINK)
            self.frame_box(img, (30, 394, 1024, 1404), t, T["one4"] - 0.05, col=PAPER, width=9)
        self.credit(img, "ktm.jpg", t, t0)
        self.snaps(img, t, [(T["courts"] + 0.1, 1.02), (T["valley4"] + 0.55, 1.05)], 540, 930)

    def swords(self, img, x, y, t, t0, size=120, col=PINK):
        if t < t0:
            return
        key = ("swords", size, col)
        if key not in self.cache:
            S = size * 2
            lay = Image.new("RGBA", (S, S), (0, 0, 0, 0))
            d = ImageDraw.Draw(lay)
            for k in (-1, 1):
                a, b = np.array([S / 2 - k * S * .36, S * .86]), np.array([S / 2 + k * S * .36, S * .1])
                d.line([tuple(a), tuple(b)], fill=PAPER, width=int(S * .13))
            for k in (-1, 1):
                a, b = np.array([S / 2 - k * S * .36, S * .86]), np.array([S / 2 + k * S * .36, S * .1])
                d.line([tuple(a), tuple(b)], fill=col, width=int(S * .07))
                g = a + (b - a) * .22
                n = np.array([-(b - a)[1], (b - a)[0]]) / np.hypot(*(b - a)) * S * .13
                d.line([tuple(g - n), tuple(g + n)], fill=col, width=int(S * .06))
            self.cache[key] = lay.resize((size, size), Image.LANCZOS)
        jolt = 8 * np.sin((t - t0) * 40) * (1 - p01(t, t0, 0.4))
        self.pop(img, self.cache[key], x + jolt, y, 1.5 - 0.5 * eob(p01(t, t0, 0.2), 1.8))

    def rings2(self, img, x, y, t, t0, r=38):
        """Two linked wedding rings."""
        s = eob(p01(t, t0, 0.25), 1.8)
        if s <= 0.02:
            return
        d = ImageDraw.Draw(img)
        for wd, col in ((22, PAPER), (11, PINK)):
            for k in (-1, 1):
                rr, c = r * s + wd / 2, x + k * r * 0.62 * s
                d.ellipse([c - rr, y - rr, c + rr, y + rr], outline=col, width=wd)

    def s_fought(self, img, t, t0):
        T = self.T
        wed = T["married"] - 0.1
        cam = self.rig(t, [(t0, 3100, *MID), (t0, 2750, *MID, 0.5), (wed, 3000, *MID, 0.5)], oy=880, drift=0.015)
        self.vmap(img, cam, [self.region_ink(K, 1, self.ACC, 0.62), self.region_ink(P, 1, self.HI, 0.66),
                             self.region_ink(B, 1, FADED, 0.6)])
        borders = self.regions()[1]
        for q, pr in enumerate(((K, P), (K, B), (P, B))):
            self.border(img, cam, pr, 1)
        for k in range(3):
            x, y = self.at(cam, *SEEDS[k])
            self.pop(img, self.tile9("crown", 110, self.KC[k], PINK if k == K else PAPER), x, y,
                     eob(p01(t, t0 - 0.1, 0.2), 1.6))
        for q, pr in enumerate(((K, P), (K, B), (P, B))):
            m = borders[pr][6]
            x, y = cam(m[0], m[1])
            if t < wed + 0.08 * q:
                self.swords(img, x, y, t, t0 - 0.03 + 0.09 * q, size=175)
            else:
                self.rings2(img, x, y, t, wed + 0.08 * q)
        if t < wed:
            self.black_box(img, 540, 420, "THEY FOUGHT", t, t0, size=120, cps=45)
        else:
            self.black_box(img, 540, 420, "THEY MARRIED", t, wed, size=120, bg=PAPER, fg=PINK, cps=45)

    def s_build(self, img, t, t0):
        """A building race: roofs land out of turn on three pagodas."""
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        order = [K, P, B, P, K, B, K, B, P, B, P, K]
        st = 0.155
        n, last = [1, 1, 1], [t0 - 0.2, t0 - 0.15, t0 - 0.1]
        for q, k in enumerate(order):
            if t >= t0 + 0.12 + st * q:
                n[k] += 1
                last[k] = t0 + 0.12 + st * q
        done = t0 + 0.12 + st * len(order)
        d = ImageDraw.Draw(img)
        d.rectangle([60, 1250, 1020, 1260], fill=self.SEC)
        cols = (self.ACC, lerp(self.HI, self.SEC, 0.25), PAPER)
        for k in range(3):
            cx = 215 + 325 * k
            top = self.pagoda(img, cx, 1250, n[k], p01(t, last[k], 0.2), cols[k], lerp(cols[k], self.DARK, 0.62), w0=290)
            self.black_box(img, cx, 1318, NAMES[k], t, t0 + 0.05 * k, size=54, bg=cols[k], fg=PAPER if k == P else PINK)
            self.crown(img, cx, top - 34, t, done + 0.1 * k, size=62, col=cols[k])
        self.black_box(img, 540, 400, "OUTBUILD EACH OTHER", t, T["outbuild"] - 0.15, size=100, bg=PAPER, fg=PINK)
        self.note(img, "NOT TO SCALE", 1395, t, t0 + 0.3, self.SEC)
        self.snaps(img, t, [(T["other"] + 0.2, 1.03), (done + 0.45, 1.06)], 540, 950)

    # ================= scene 5: the answer =================
    def s_ask(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 0)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.big_word(lay, "SO,", 300, 500, t, t0, size=230, col=PINK)
        self.big_word(lay, "HOW", 385, 850, t, T["how5"] - 0.1, size=330, col=PINK)
        self.big_word(lay, "?", 850, 790, t, T["how5"], size=600, col=PINK, font="D")
        for k in range(3):
            self.pop(lay, self.tile9("crown", 150, self.KC[k], PINK if k == K else PAPER), 330 + 210 * k, 1230,
                     eob(p01(t, t0 + 0.12 + 0.1 * k, 0.25), 1.7))
        self.zoom_layer(img, lay, 1 + 0.05 * ease_in_out(p01(t, t0, 1.9)))
        self.snaps(img, t, [(T["how5"] + 0.45, 1.05)], 540, 950)

    def s_crack(self, img, t, t0):
        """Paper cut-out of the valley: it cracks, then the three pieces drift apart."""
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        cam = camera(2480, *U(*MID), oy=825)
        key = "cut12"
        if key not in self.cache:
            self.cache[key] = [self._mask(cam, [r]) for r in self.regions()[0]]
        ms = self.cache[key]
        light = self.paper_texture()[0]
        v = eob(p01(t, T["valley5"] - 0.1, 0.45), 1.5) if t > T["valley5"] - 0.1 else 0
        v += 0.35 * ease_in_out(p01(t, T["valley5"] + 0.4, 0.8))
        off = ((-34, -34), (-22, 50), (42, 4))
        cols = (self.ACC, self.HI, PAPER)
        z0 = ease(p01(t, t0 - 0.1, 0.3))
        for k in range(3):
            tex = light.copy()
            if v > 0 and k != B:
                tex = Image.blend(tex, ImageChops.multiply(tex, Image.new("RGB", (W, H), cols[k])), min(1, v) * 0.8)
            dx, dy = int(off[k][0] * v), int(off[k][1] * v) + int(60 * (1 - z0))
            sh = ImageChops.offset(ms[k], dx + 10, dy + 16)
            img.paste((0, 0, 0, 255), (0, 0), sh.point(lambda q: int(q * 0.45)))
            img.paste(tex.convert("RGBA"), (0, 0), ImageChops.offset(ms[k], dx, dy))
        if v <= 0:
            for q, pr in enumerate(((K, P), (K, B), (P, B))):
                self.border(img, cam, pr, p01(t, T["cracked"] - 0.1 + 0.06 * q, 0.35), width=12)
            self.pop(img, self.tile9("crown", 130, PINK, PAPER), *self.at(cam, 85.355, 27.70), eob(p01(t, t0, 0.25), 1.6)
                     * (1 - p01(t, T["cracked"] - 0.05, 0.12)))
        else:
            for k in range(3):
                x, y = self.at(cam, *SEEDS[k])
                q = T["valley5"] - 0.02 + 0.1 * k
                x, y = x + off[k][0] * v, y + off[k][1] * v
                self.pop(img, self.tile9("crown", 96, PINK, PAPER), x, y - 10, eob(p01(t, q, 0.25), 1.7))
                self.black_box(img, x, y + 72, NAMES[k], t, q + 0.05, size=44, cps=50)
        self.big_word(img, "BROTHERS", 540, 385, t, t0, size=150, col=self.INK)
        self.black_box(img, 540, 1300, "CRACKED THE VALLEY", t, T["cracked"] - 0.1, size=92, bg=PAPER, fg=PINK)
        self.snaps(img, t, [(T["valley5"] + 0.65, 1.03)], 540, 900)

    def s_line(self, img, t, t0):
        T = self.T
        self.paper_flat(img, t, t0, 2)
        d = ImageDraw.Draw(img)
        x0, x1, y = 240, 840, 920
        u = ease_in_out(p01(t, t0, 0.65))
        d.line([(x0, y), (lerp(x0, x1, u), y)], fill=PINK, width=14)
        for k in range(1, 14):         # one tick per ten years
            x = x0 + (x1 - x0) * k * 10 / 137
            if x < lerp(x0, x1, u):
                d.line([(x, y - 20), (x, y + 20)], fill=PINK, width=6)
        fin = T["finished"] - 0.1
        for x, yr, q, c in ((x0, "1482", t0, (PINK, PINK)), (x1, "1619", fin, (self.ACC, self.HI))):
            if t < q:
                continue
            d.ellipse([x - 24, y - 24, x + 24, y + 24], fill=PINK)
            self.year_stamp(img, yr, x, 1060, t, q, size=130)
            for k in (0, 1):
                self.person(img, x - 62 + 124 * k, 780, t, q + 0.07 * k, size=140, col=c[k])
        for x, q, ls in ((x0, t0 + 0.15, ("YAKSHA'S", "SONS")), (x1, fin + 0.15, ("SHIVASIMHA'S", "GRANDSONS"))):
            for k, ln in enumerate(ls):
                self.black_box(img, x, 1200 + 78 * k, ln, t, q + 0.08 * k, size=58, cps=45)
        self.big_word(img, "BROTHERS START IT", 540, 430, t, t0, size=110, col=PINK)
        self.big_word(img, "BROTHERS FINISH IT", 540, 570, t, fin, size=110, col=PINK)
        self.snaps(img, t, [(fin + 0.5, 1.05)], 540, 900)

    def s_years(self, img, t, t0):
        T = self.T
        self.blur_bg(img, "patan.jpg", t, t0, 0.6)
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        u = ease(p01(t, t0, T["thirty"] - t0))
        self.counter(lay, f"{int(round(100 + 37 * u))}", 540, 640, 460, self.INK,
                     (1.2 - 0.2 * eob(p01(t, t0, 0.2), 1.8)) * (1 + 0.06 * np.sin(np.pi * p01(t, T["thirty"], 0.25))))
        self.black_box(lay, 540, 930, "YEARS, FIRST SPLIT TO LAST", t, T["years"] - 0.1, size=72, bg=PAPER, fg=PINK, cps=45)
        self.big_word(lay, "BROTHERS SPLIT IT.", 540, 1110, t, T["later"] + 0.25, size=130, col=self.INK)
        self.big_word(lay, "TWICE.", 540, 1290, t, T["later"] + 0.95, size=190, col=self.INK)
        self.zoom_layer(img, lay, 1 + 0.03 * ease_in_out(p01(t, t0, 3.4)))
        self.snaps(img, t, [(T["later"] + 1.35, 1.05)], 540, 950)

    # ================= outro =================
    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 340), "NEXT TIME", t, t0, self.mono[48], self.INK, track=8, anchor="m")
        self.photo_pin(img, "pratap.jpg", 540, 730, 480, 690, t, t0 + 0.05, tilt=-3, focus=(0.0, 0.1), sat=0.3)
        self.black_box(img, 540, 1165, "PRATAP MALLA", t, T["pratap"] - 0.1, size=150, bg=self.ACC, fg=PINK)
        self.black_box(img, 540, 1315, "KING OF KATHMANDU, 1641-1674", t, T["malla6"] - 0.05, size=60, bg=PAPER, fg=PINK,
                       cps=50)
        self.credit(img, "pratap.jpg", t, t0 + 0.05)
        self.snaps(img, t, [(t0 + 0.5, 1.03), (T["malla6"] + 0.5, 1.06)], 540, 900)
