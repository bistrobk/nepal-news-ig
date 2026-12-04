"""Paper-map look for ep5 (h05-manadeva), "look": "manadeva" in the script JSON.

Builds on the ep4 kit (bot/kirat.py -> bot/ashoka.py). New in ep5:
- real photos (Wikimedia Commons, credited on screen): archival_still (full frame, slow push-in,
  vignette, film grain) and photo_pin (white border, small tilt, overshoot pop);
- people as plain head silhouettes (no faces, no AI images), linked by dotted lines;
- slower pacing (owner feedback on ep2-4): longer shots that keep moving with slow push-ins,
  hook montage at 0.3 s per shot instead of 0.2 s.
"""
import numpy as np
from PIL import Image, ImageDraw, ImageEnhance, ImageFilter

from bot.ashoka import PAPER, PINK, FADED, eob
from bot.explainer import W, H, FPS, camera, dotted_line_draw, ease_in_out, typewriter_decode, wordmark, ease_out_back
from bot.kirat import KTM, KiratExplainer, blob
from bot.motion import U, lerp, p01
from bot.reel import clamp, ease

CHANGU = (85.428, 27.716)
GANDAKI = [(83.75, 29.05), (83.62, 28.65), (83.66, 28.25), (83.86, 27.97), (84.18, 27.82), (84.43, 27.72),
           (84.27, 27.56), (83.97, 27.45)]


class ManadevaExplainer(KiratExplainer):
    EP = "EP 5 · HISTORY OF NEPAL"
    EP_SUB = "LICCHAVI ERA · 464 AD"
    NEXT_LINE = "NEXT: A PRINCESS GOES TO TIBET"

    def __init__(self, script, scenes, caps, end, spoken=None):
        super().__init__(script, scenes, caps, end, spoken)
        for sz in (20, 56, 64, 72):
            if sz not in self.mono:
                from bot.render import font
                self.mono[sz] = font("DejaVuSansMono.ttf", sz, None)

    # ================= shared helpers (ep5, ep6) =================
    def ep_strip(self, img, t, fg, sub):
        self.decode(img, (90, 1300), self.EP, t, 0.05, self.mono[44], fg, track=6, cps=40)
        self.decode(img, (90, 1360), self.EP_SUB, t, 0.25, self.mono[30], sub, track=6, cps=40)

    def _photo(self, name, w, h, focus=(0.5, 0.5), sat=0.55, warm=True):
        """Cover-crop a credited photo to w x h, muted and warm (archive look). Cached."""
        key = ("photo", name, w, h, focus, sat)
        if key in self.cache:
            return self.cache[key]
        im = Image.open(self.photos / name).convert("RGB")
        r = max(w / im.width, h / im.height)
        im = im.resize((max(w, int(im.width * r + 1)), max(h, int(im.height * r + 1))), Image.LANCZOS)
        x0 = int((im.width - w) * focus[0])
        y0 = int((im.height - h) * focus[1])
        im = im.crop((x0, y0, x0 + w, y0 + h))
        im = ImageEnhance.Color(im).enhance(sat)
        if warm:  # lift reds, drop blues: an aged-print tone
            r_, g_, b_ = im.split()
            im = Image.merge("RGB", (r_.point(lambda v: min(255, int(v * 1.04 + 6))), g_,
                                     b_.point(lambda v: int(v * 0.9))))
        self.cache[key] = im
        return im

    def _vignette(self):
        if "vig" not in self.cache:
            yy, xx = np.mgrid[0:H, 0:W]
            v = np.hypot((xx - W / 2) / (W * 0.62), (yy - H * 0.47) / (H * 0.55))
            a = np.clip((v - 0.45) * 1.5, 0, 0.88) * 255
            self.cache["vig"] = Image.fromarray(a.astype(np.uint8))
        return self.cache["vig"]

    def archival_still(self, img, name, t, t0, focus=(0.5, 0.5), z0=1.0, z1=1.10, dur=5.0, sat=0.55, pan=(0, 0)):
        """Full-frame credited photo: slow push-in (allowed linear-ish ease), heavy vignette, credit line."""
        base = self._photo(name, int(W * 1.16), int(H * 1.16), focus, sat)
        u = ease_in_out(p01(t, t0, dur))
        z = z0 + (z1 - z0) * u
        cw, ch = W * 1.16 / z, H * 1.16 / z
        cx = base.width / 2 + pan[0] * u
        cy = base.height / 2 + pan[1] * u
        crop = base.crop((int(cx - cw / 2), int(cy - ch / 2), int(cx + cw / 2), int(cy + ch / 2))).resize((W, H),
                                                                                                          Image.BILINEAR)
        img.paste(crop.convert("RGBA"), (0, 0))
        img.paste((0, 0, 0, 255), (0, 0), self._vignette())
        self.credit(img, name, t, t0)

    def credit(self, img, name, t, t0, y=1712):
        c = self.credits.get(name)
        if not c or t < t0:
            return
        txt = f"PHOTO: {c['artist'][:34].upper()} / WIKIMEDIA COMMONS · {c['license'].upper()}"
        f = self.mono[20]
        d = ImageDraw.Draw(img)
        wdt = d.textlength(txt, font=f)
        a = clamp((t - t0) / 0.3)
        box = Image.new("RGBA", (int(wdt + 28), 34), (0, 0, 0, int(150 * a)))
        img.alpha_composite(box, (int(W / 2 - wdt / 2 - 14), y - 24))
        d.text((W / 2, y), txt, font=f, fill=(220, 214, 200, int(255 * a)), anchor="ms")

    def photo_pin(self, img, name, cx, cy, w, h, t, t0, tilt=3.0, focus=(0.5, 0.5), sat=0.6, border=10):
        """Framed photo cut-out: white border, small tilt, pops 0 -> 1.08 -> 1 (0.25 s), soft shadow."""
        if t < t0:
            return
        key = ("ppin_photo", name, w, h, tilt, focus)
        if key not in self.cache:
            ph = self._photo(name, w, h, focus, sat)
            card = Image.new("RGBA", (w + 2 * border, h + 2 * border), (246, 242, 232, 255))
            card.paste(ph, (border, border))
            pad = 30
            lay = Image.new("RGBA", (card.width + 2 * pad, card.height + 2 * pad), (0, 0, 0, 0))
            sh = Image.new("RGBA", lay.size, (0, 0, 0, 0))
            ImageDraw.Draw(sh).rectangle([pad + 8, pad + 12, pad + card.width + 8, pad + card.height + 12],
                                         fill=(0, 0, 0, 120))
            lay.alpha_composite(sh.filter(ImageFilter.GaussianBlur(10)))
            lay.alpha_composite(card, (pad, pad))
            self.cache[key] = lay.rotate(tilt, resample=Image.BICUBIC, expand=True)
        self.pop(img, self.cache[key], cx, cy, eob(p01(t, t0, 0.25), 1.7))

    def person(self, img, x, y, t, t0, size=170, col=None, crown=False, dim=0.0):
        """Plain head-and-shoulders silhouette (no face). Pops with overshoot; optional small crown."""
        if t < t0:
            return
        col = col or PINK
        if dim > 0:
            col = lerp(col, self.MUTED if col != PINK else FADED, dim)
        s = eob(p01(t, t0, 0.3), 1.6)
        self.pop(img, self.head(size, tuple(int(c) for c in col)), x, y, s)
        if crown and s > 0.3:
            d = ImageDraw.Draw(img)
            cw = size * 0.34 * min(s, 1.06)
            top = y - size * 0.65 * 1.3 * 0.5 - size * 0.02
            pts = [(x - cw / 2, top), (x - cw / 2, top - cw * 0.55), (x - cw / 4, top - cw * 0.25),
                   (x, top - cw * 0.65), (x + cw / 4, top - cw * 0.25), (x + cw / 2, top - cw * 0.55), (x + cw / 2, top)]
            d.polygon(pts, fill=self.ACC)

    def big_word(self, img, text, cx, cy, t, t0, size=180, col=None, font="A"):
        """Accent word that slams in 1.2 -> 1 in 4 frames (cached sprite)."""
        if t < t0:
            return
        col = col or PINK
        key = ("bw", text, size, col, font)
        if key not in self.cache:
            f = self.A(size) if font == "A" else self.D(size)
            d0 = ImageDraw.Draw(img)
            wdt = int(d0.textlength(text, font=f)) + 40
            lay = Image.new("RGBA", (wdt, int(size * 1.3)), (0, 0, 0, 0))
            ImageDraw.Draw(lay).text((wdt / 2, size * 1.05), text, font=f, fill=col, anchor="ms")
            self.cache[key] = lay
        self.pop(img, self.cache[key], cx, cy, 1.2 - 0.2 * eob(p01(t, t0, 4 / FPS), 1.8))

    def zoom_layer(self, img, lay, z, oy=0.47):
        if z > 1.001:
            lay = lay.resize((int(W * z), int(H * z)), Image.BILINEAR).crop(
                (int((W * z - W) / 2), int((H * z - H) * oy), int((W * z - W) / 2) + W, int((H * z - H) * oy) + H))
        img.alpha_composite(lay)

    def river(self, img, cam, pts, p, col=(92, 118, 128), width=7):
        q = ease_in_out(clamp(p))
        if q <= 0:
            return
        xy = [cam(*U(*a)) for a in pts]
        seg = np.cumsum([0] + [np.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(xy, xy[1:])])
        L = seg[-1] * q
        out = [xy[0]]
        for k in range(1, len(xy)):
            if seg[k] <= L:
                out.append(xy[k])
            else:
                f = (L - seg[k - 1]) / max(1e-6, seg[k] - seg[k - 1])
                out.append((xy[k - 1][0] + (xy[k][0] - xy[k - 1][0]) * f, xy[k - 1][1] + (xy[k][1] - xy[k - 1][1]) * f))
                break
        ImageDraw.Draw(img).line(out, fill=col, width=width, joint="curve")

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
        self.decode(card, (540, 1170), self.NEXT_LINE, t, t0 + 0.9, self.mono[26], self.SEC, track=4, anchor="m",
                    cps=40)
        src = self.s.get("source", "")
        import textwrap
        lines = [w for x in src.split(" · ") if x.strip() for w in textwrap.wrap(x.strip(), 50)]
        for i, line in enumerate(lines[:9]):
            self.decode(card, (540, 1380 + 32 * i), line, t, t0 + 1.1, self.mono[22], self.MUTED, track=1,
                        anchor="m", cps=80)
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

    # ================= ep5 shot list =================
    def punch(self, img, z, cx, cy):
        """Crop-zoom the finished frame by z around (cx, cy), crop kept inside the frame."""
        if z <= 1.001:
            return
        cw, ch = W / z, H / z
        x0 = min(max(cx - cw / 2, 0), W - cw)
        y0 = min(max(cy - ch / 2, 0), H - ch)
        img.paste(img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.BILINEAR), (0, 0))

    def push(self, img, t, t0, z1, dur):
        """Late push-in on a finished flat shot (keeps the tail of a long shot moving)."""
        z = 1 + (z1 - 1) * ease_in_out(p01(t, t0, dur))
        if z <= 1.001:
            return
        cw, ch = W / z, H / z
        x0, y0 = (W - cw) / 2, (H - ch) / 2 - 40 * (z - 1)
        img.paste(img.crop((int(x0), int(y0), int(x0 + cw), int(y0 + ch))).resize((W, H), Image.BILINEAR), (0, 0))

    def _build_shots(self):
        w = self.w
        T = {}
        cues = {
            0: {"nepals0": "Kathmandu", "oldest": "oldest", "dated0": "dated", "words": "words", "queen0": "queen",
                "die": "die"},
            1: {"they": "They", "carved": "carved", "stone1": "stone", "pillar1": "pillar", "changu": "Changu",
                "hill": "hill", "east1": "east", "kathmandu1": "Kathmandu"},
            2: {"year": "year", "stone2": "stone", "three": "three", "six2": "six", "calendar": "calendar",
                "four2": "four", "ad2": "AD"},
            3: {"the3": "The", "dharmadeva": "Dharmadeva", "died": "died", "his3": "His", "rajyavati": "Rajyavati",
                "follow": "follow", "death": "death"},
            4: {"their": "Their", "manadeva": "Manadeva", "begged": "begged", "live": "live", "she4": "She",
                "agreed": "agreed", "rule": "rule"},
            5: {"so5": "So", "young": "young", "marched": "marched", "first5": "First", "east5": "east",
                "west": "west", "gandaki": "Gandaki", "river": "river"},
            6: {"before6": "Before", "legends": "legends", "chronicles": "chronicles", "from6": "From",
                "licchavi": "Licchavi", "dated6": "dated", "stones6": "stones"},
            7: {"so7": "So", "where": "where", "written7": "written", "begin": "begin", "on7": "On",
                "pillar7": "pillar", "four7": "four", "ad7": "AD"},
            8: {"next": "Next", "princess": "princess", "tibet": "Tibet", "follow8": "Follow"},
        }
        for i, m in cues.items():
            for k, word in m.items():
                T[k] = w(i, word)
        T["stone2"] = w(2, "stone")
        T["end"] = T["follow8"] - 0.05
        self.T = T
        self.ch1 = lambda img, t, t0: self.s_chapter(img, t, t0, "01", "The queen", "WHAT THE STONE SAYS")
        self.ch2 = lambda img, t, t0: self.s_chapter(img, t, t0, "02", "The march", "EAST, THEN WEST")
        S = [
            (0.0, self.s_h_year),
            (0.3, self.s_h_photo),
            (0.6, self.s_h_map),
            (0.9, self.s_h_crown),
            (1.2, self.s_h_glyph),
            (1.5, self.s_title),
            (T["queen0"] - 0.1, self.s_queen0),
            (T["they"] - 0.05, self.s_pillar_photo),
            (T["changu"] - 0.1, self.s_map1),
            (T["year"] - 0.1, self.s_year),
            (self.scenes[2][1] - 1.1, self.ch1),
            (T["the3"] - 0.05, self.s_family),
            (T["their"] - 0.05, self.s_son),
            (self.scenes[4][1] - 1.1, self.ch2),
            (T["so5"] - 0.05, self.s_march),
            (T["before6"] - 0.05, self.s_timeline),
            (T["so7"] - 0.05, self.s_ask),
            (T["on7"] - 0.1, self.s_answer),
            (T["next"] - 0.05, self.s_next),
            (T["end"], self.s_endcard),
        ]
        self.shots = S
        self.no_caps = [self.ch1, self.ch2, self.s_endcard]
        self.big = [self.scenes[2][1] - 1.1, self.scenes[4][1] - 1.1, T["end"]]

    # ================= hook (no voice yet), 5 shots x 0.3 s =================
    def s_h_year(self, img, t, t0):
        self.bg(img, t, t0, col=self.ACC)
        self.big_word(img, "464", 540, 760, t, t0, size=420, col=self.DARK, font="D")
        self.ep_strip(img, t, self.DARK, self.BG)

    def s_h_photo(self, img, t, t0):
        self.paper_flat(img, t, t0, 1)
        self.photo_pin(img, "pillar.jpg", 540, 800, 520, 760, t, t0, tilt=-3, focus=(0.3, 0.4))
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_map(self, img, t, t0):
        cam = camera(600 * (1 + 0.5 * (t - t0)), *U(*CHANGU), oy=860)
        lay = self.paper_map(cam)
        self.valley_ink(lay, cam, 0.6 + 2.5 * (t - t0), self.ACC, a=0.6)
        self.sheet(img, lay)
        x, y = self.at(cam, *CHANGU)
        self.ppin(img, x, y, t, t0 - 1, "pillar", size=110, up=150)
        self.ep_strip(img, t, PINK, self.ACC)

    def s_h_crown(self, img, t, t0):
        self.bg(img, t, t0, 1, col=self.DARK)
        self.person(img, 540, 800, t, t0 - 0.2, size=330, col=self.ACC, crown=True)
        self.ep_strip(img, t, self.INK, self.ACC)

    def s_h_glyph(self, img, t, t0):
        self.bg(img, t, t0, col=self.HI)
        d = ImageDraw.Draw(img)
        for k in range(4):
            self.glyphs(d, 120, 560 + k * 130, 840, 100, 8, 2 + 30 * (t - t0) - k * 2, self.DARK, seed=50 + k, lw=9)
        self.ep_strip(img, t, self.DARK, self.INK)

    def s_title(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 1, col=self.DARK)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 2.4))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.decode(lay, (540, 560), "THE KATHMANDU VALLEY'S", t, t0, self.A(76), self.SEC, track=4, cps=12, anchor="m")
        dotted_line_draw(ImageDraw.Draw(lay), [(150, 618), (930, 618)], p01(t, T["nepals0"] - 0.15, 0.4), self.ACC,
                         width=7, dash=16, gap=10, arrow=0)
        self.decode(lay, (540, 690), "OLDEST", t, T["oldest"] - 0.15, self.A(120), self.INK, track=4, cps=40, anchor="m")
        self.paint_stroke(lay, 170, 735, 740, 220, p01(t, T["dated0"] - 0.3, 0.3), seed=7)
        self.big_word(lay, "DATED", 540, 845, t, T["dated0"] - 0.15, size=200, col=self.DARK)
        self.big_word(lay, "WORDS", 540, 1060, t, T["words"] - 0.15, size=200, col=self.INK)
        self.decode(lay, (540, 1230), "CARVED IN 464 AD", t, T["words"] + 0.25, self.mono[40], self.SEC, track=6,
                    anchor="m", cps=40)
        self.zoom_layer(img, lay, z)

    def s_queen0(self, img, t, t0):
        """Hard cut: a queen silhouette, framed; WHO WANTED TO DIE lands on 'die'."""
        T = self.T
        self.paper_flat(img, t, t0, 0)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 3.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.person(lay, 540, 760, t, t0, size=340, col=PINK, crown=True)
        self.frame_box(lay, (300, 470, 780, 1010), t, t0 + 0.15)
        self.decode(lay, (540, 400), "A QUEEN", t, t0 + 0.05, self.mono[48], PINK, track=8, anchor="m", cps=30)
        self.black_box(lay, 540, 1120, "WHO WANTED TO DIE", t, T["die"] - 0.35, size=70, bg=self.ACC, fg=PINK)
        self.zoom_layer(img, lay, z)

    # ================= scene 1 =================
    def s_pillar_photo(self, img, t, t0):
        T = self.T
        self.archival_still(img, "pillar.jpg", t, t0, focus=(0.22, 0.35), z0=1.0, z1=1.12,
                            dur=max(1.0, T["changu"] - t0), pan=(-30, 40))
        self.black_box(img, 300, 1180, "A STONE PILLAR", t, T["stone1"] - 0.2, size=64, anchor="l", bg=PAPER, fg=PINK)
        self.black_box(img, 300, 1270, "CARVED IN SANSKRIT", t, T["pillar1"] + 0.1, size=46, anchor="l")

    def s_map1(self, img, t, t0):
        """Hero map 1: Nepal -> valley -> Changu Narayan. Hill, east, ~10 km line to Kathmandu."""
        T = self.T
        cam = self.rig(t, [(t0, 120, 84.2, 28.2), (t0, 150, 84.4, 28.1, 0.6),
                           (t0 + 0.9, 700, 85.36, 27.72, 0.9),
                           (T["hill"] - 0.1, 1350, 85.40, 27.73, 0.8),
                           (T["kathmandu1"] - 0.2, 1100, 85.37, 27.71, 0.7),
                           (T["kathmandu1"] + 0.7, 1300, 85.39, 27.72, 1.8),
                           (T["kathmandu1"] + 2.5, 1480, 85.40, 27.725, 1.9)], oy=1000, drift=0.02)
        na = 0.3 * clamp((320 - cam.scale) / 160)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], p01(t, t0, 0.5), self.ACC, a=na, edge=False)]
                             if na > 0.01 else [])
        self.valley_ink(lay, cam, p01(t, t0 + 0.9, 1.0), self.HI, a=0.45)
        self.sheet(img, lay)
        self.terrain(img, cam)
        d = ImageDraw.Draw(img)
        cx, cy = self.at(cam, *CHANGU)
        kx, ky = self.at(cam, 85.307, 27.704)
        if cam.scale < 300:
            d.ellipse([cx - 12, cy - 12, cx + 12, cy + 12], fill=self.ACC, outline=PINK, width=4)
            self.ring(img, cx, cy, t, t0 + 0.3, r1=120)
            self.mname(img, cam, "INDIA", 83.0, 26.5, t, t0 + 0.1, 28)
            self.mname(img, cam, "TIBET", 86.0, 29.6, t, t0 + 0.2, 26)
        if t >= T["changu"] + 0.1:
            self.ppin(img, cx, cy, t, T["changu"] + 0.1, "pillar", size=100, up=150)
            self.black_box(img, cx, cy - 250, "CHANGU NARAYAN", t, T["changu"] + 0.3, size=52)
        if t >= T["hill"] - 0.1:  # the hill: rings of hachures around the site
            sc = cam.scale / 1000
            u = ease(p01(t, T["hill"], 0.6))
            for k in range(3):
                rr = (40 + 34 * k) * sc * u
                if rr > 2:
                    d.arc([cx - rr * 1.3, cy - rr, cx + rr * 1.3, cy + rr], 200, 340, fill=PINK, width=4)
            self.black_box(img, cx + 40, cy + 110, "ON A HILL", t, T["hill"] + 0.05, size=44, anchor="l",
                           bg=self.ACC, fg=PINK)
        if t >= T["east1"] - 0.15:
            dotted_line_draw(d, [(kx, ky), (cx, cy)], p01(t, T["east1"] - 0.15, 0.7), PINK, width=6, dash=14, gap=10,
                             arrow=24)
            d.ellipse([kx - 10, ky - 10, kx + 10, ky + 10], fill=PINK)
            mx, my = (kx + cx) / 2, (ky + cy) / 2
            self.decode(img, (mx, my + 70), "≈10 KM EAST", t, T["east1"] + 0.2, self.mono[34], PINK, track=4,
                        anchor="m", cps=30)
            self.black_box(img, kx, ky + 100, "KATHMANDU", t, T["kathmandu1"] - 0.15, size=44)

    # ================= scene 2: the date (stat) =================
    def s_year(self, img, t, t0):
        """The date: pillar drawn on paper, YEAR 386 stamp; the number rolls +78 to 464 AD."""
        T = self.T
        self.paper_flat(img, t, t0, 1)
        z = 1 + 0.04 * ease_in_out(p01(t, t0, 5.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        rise = eob(p01(t, t0, 0.4), 1.4)
        if rise > 0.01:
            pl = self.pillar_lay(760, glyph_p=p01(t, t0 + 0.2, 1.4))
            hh = max(1, int(pl.height * min(rise, 1.0)))
            sub = pl.crop((0, pl.height - hh, pl.width, pl.height))
            lay.alpha_composite(sub, (230 - pl.width // 2, 1330 - hh))
        d = ImageDraw.Draw(lay)
        d.rectangle([60, 1330, 1020, 1346], fill=PINK)
        self.decode(lay, (420, 560), "THE YEAR", t, T["year"] + 0.1, self.mono[40], FADED, track=8, cps=30)
        self.decode(lay, (420, 610), "ON THE STONE", t, T["stone2"], self.mono[40], FADED, track=8, cps=30)
        if t < T["four2"] - 0.15:
            self.year_stamp(lay, "386", 690, 800, t, T["three"] - 0.1, size=260)
        else:
            self.year_stamp(lay, "464", 690, 800, t, T["four2"] - 0.15, prev="386", size=260, roll=0.45)
        if t >= T["calendar"] - 0.3:
            self.black_box(lay, 690, 1000, "+78 YEARS", t, T["calendar"] - 0.3, size=56, bg=self.ACC, fg=PINK)
            self.decode(lay, (690, 1090), "OLD ERA → OUR CALENDAR", t, T["calendar"], self.mono[30], PINK, track=2,
                        anchor="m", cps=40)
        self.big_word(lay, "AD", 690, 1215, t, T["ad2"] - 0.1, size=120, col=self.ACC)
        self.zoom_layer(img, lay, z)

    # ================= scene 3 =================
    def s_family(self, img, t, t0):
        """King and queen silhouettes; the king fades out on 'died'; dotted line queen -> king on 'follow'."""
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 6.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        dk = ease(p01(t, T["died"] - 0.05, 0.6))
        self.person(lay, 300, 820, t, t0 + 0.1, size=260, col=self.INK, crown=True, dim=0.75 * dk)
        self.black_box(lay, 300, 1040, "DHARMADEVA", t, T["dharmadeva"] - 0.1, size=52, bg=self.INK, fg=self.DARK)
        if dk > 0:
            self.decode(lay, (300, 1120), "THE KING · DIED", t, T["died"] - 0.05, self.mono[30], self.MUTED, track=4,
                        anchor="m", cps=40)
        self.person(lay, 780, 820, t, T["his3"], size=260, col=self.ACC, crown=True)
        self.black_box(lay, 780, 1040, "RAJYAVATI", t, T["rajyavati"] - 0.1, size=52, bg=self.ACC, fg=PINK)
        if t >= T["follow"] - 0.2:
            d = ImageDraw.Draw(lay)
            dotted_line_draw(d, [(660, 700), (540, 640), (420, 700)], p01(t, T["follow"] - 0.2, 0.7), self.ACC,
                             width=8, dash=16, gap=12, arrow=30)
            self.decode(lay, (540, 580), "TO FOLLOW HIM", t, T["follow"] + 0.1, self.mono[40], self.INK, track=6,
                        anchor="m", cps=35)
        if t >= T["death"] - 0.15:
            self.big_word(lay, "INTO DEATH", 540, 1250, t, T["death"] - 0.15, size=120, col=self.ACC)
        self.decode(lay, (540, 420), "WHAT THE STONE SAYS", t, t0 + 0.2, self.mono[34], self.SEC, track=8,
                    anchor="m", cps=40)
        self.zoom_layer(img, lay, z)

    # ================= scene 4 =================
    def s_son(self, img, t, t0):
        """The son: MANADEVA on a paint stroke; BEGGED HER TO LIVE; on 'rule' a crown drops onto his head."""
        T = self.T
        self.paper_flat(img, t, t0, 0)
        z = 1 + 0.05 * ease_in_out(p01(t, t0, 6.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        qa = ease(p01(t, T["agreed"] - 0.1, 0.4))
        self.person(lay, 780, 900, t, t0 + 0.1, size=200, col=lerp(FADED, self.ACC, qa))
        self.person(lay, 360, 860, t, T["manadeva"] - 0.2, size=300, col=PINK)
        if t >= T["begged"] - 0.15:
            d = ImageDraw.Draw(lay)
            dotted_line_draw(d, [(480, 780), (590, 740), (690, 800)], p01(t, T["begged"] - 0.15, 0.6), PINK,
                             width=7, dash=14, gap=10, arrow=26)
        self.paint_stroke(lay, 110, 1050, 640, 170, p01(t, T["manadeva"] - 0.2, 0.4), seed=19)
        self.big_word(lay, "MANADEVA", 430, 1135, t, T["manadeva"] - 0.05, size=150, col=self.DARK)
        self.black_box(lay, 540, 560, "BEGGED HER TO LIVE", t, T["begged"] - 0.1, size=62)
        if t >= T["agreed"] - 0.1:
            self.black_box(lay, 780, 1060, "SHE AGREED", t, T["agreed"] - 0.1, size=46, bg=self.ACC, fg=PINK)
        if t >= T["rule"] - 0.45:  # crown drops onto the son's head
            u = p01(t, T["rule"] - 0.45, 0.45)
            y = 560 + (690 - 560) * eob(u, 1.6)
            d = ImageDraw.Draw(lay)
            cw = 120
            pts = [(360 - cw / 2, y), (360 - cw / 2, y - cw * 0.55), (360 - cw / 4, y - cw * 0.25), (360, y - cw * 0.7),
                   (360 + cw / 4, y - cw * 0.25), (360 + cw / 2, y - cw * 0.55), (360 + cw / 2, y)]
            d.polygon(pts, fill=self.ACC, outline=PINK)
            self.decode(lay, (540, 1300), "TOLD HIM TO RULE", t, T["rule"] - 0.2, self.mono[40], PINK, track=6,
                        anchor="m", cps=40)
        self.zoom_layer(img, lay, z)

    # ================= scene 5: act 2 hero =================
    def s_march(self, img, t, t0):
        """Hero map 2: the valley, then Nepal; sweep east, sweep west, Gandaki draws, arrow crosses it."""
        T = self.T
        cam = self.rig(t, [(t0, 700, 85.36, 27.72), (t0, 600, 85.36, 27.72, 0.4),
                           (T["first5"] - 0.2, 260, 85.9, 27.8, 0.9),
                           (T["west"] - 0.2, 230, 84.7, 28.0, 0.9),
                           (T["gandaki"] - 0.1, 330, 84.3, 27.95, 0.7),
                           (T["river"] + 0.4, 430, 84.35, 27.9, 1.8)], oy=1000, drift=0.018)
        lay = self.paper_map(cam, [self.fill_wipe(self.geo["Nepal"], 1.0, self.ACC, a=0.12, edge=False)])
        self.valley_ink(lay, cam, 1.0, self.ACC, a=0.65)
        self.sheet(img, lay)
        self.terrain(img, cam)
        x, y = self.at(cam, *KTM)
        self.river(img, cam, GANDAKI, p01(t, T["gandaki"] - 0.25, 0.9), width=max(5, int(cam.scale / 40)))
        sc = cam.scale / 300
        ex, ey = self.at(cam, 87.4, 27.2)
        self.sweep_arrow(img, (x + 20, y), (ex, ey), p01(t, T["east5"] - 0.25, 0.7), bend=-0.25, width=int(12 * sc),
                         head=int(40 * sc))
        if t >= T["east5"] - 0.1:
            self.black_box(img, ex, ey + 90 * sc, "EAST", t, T["east5"] - 0.1, size=52)
        wx, wy = self.at(cam, 83.7, 28.15)
        self.sweep_arrow(img, (x - 20, y), (wx, wy), p01(t, T["west"] - 0.2, 0.8), bend=0.3, width=int(12 * sc),
                         head=int(40 * sc))
        if t >= T["west"]:
            self.black_box(img, wx, wy - 100 * sc, "WEST", t, T["west"], size=52)
        if t >= T["gandaki"] - 0.1:
            gx, gy = self.at(cam, 84.0, 27.62)
            self.black_box(img, gx, gy + 70, "GANDAKI RIVER", t, T["gandaki"] - 0.1, size=48, bg=(92, 118, 128),
                           fg=PAPER)
        self.ppin(img, x, y, t, t0 + 0.1, "crown", size=90, up=130)
        self.black_box(img, 540, 470, "THE YOUNG KING MARCHES", t, T["young"] + 0.1, size=52)

    # ================= scene 6: timeline =================
    def s_timeline(self, img, t, t0):
        """Before / after: fuzzy legend zone on the left, the 464 pillar, then dated stones pop along the line."""
        T = self.T
        self.bg(img, t, t0, 2, col=self.HI)
        pan = 260 * (1 - ease_in_out(p01(t, t0, 1.6))) - 120 * ease_in_out(p01(t, T["from6"] - 0.2, 1.4))
        X = lambda v: v + pan
        d = ImageDraw.Draw(img)
        y = 1000
        d.line([(X(-200), y), (X(1700), y)], fill=self.DARK, width=8)
        for k in range(-2, 18):
            d.line([(X(k * 100), y - 14), (X(k * 100), y + 14)], fill=self.DARK, width=4)
        # fuzzy legend zone
        ql = ease(p01(t, min(T["legends"] - 0.2, t0 + 0.9), 1.0))
        if ql > 0:
            for k in range(7):
                yy = y - 120 - k * 34
                xx0, xx1 = X(60), X(60 + 360 * ql)
                for xx in np.arange(xx0, xx1, 26):
                    d.line([(xx, yy), (xx + 12, yy)], fill=lerp(self.HI, self.DARK, 0.75), width=8)
            self.black_box(img, X(330), y + 100, "LEGENDS", t, min(T["legends"] - 0.1, t0 + 1.2), size=46, bg=self.DARK, fg=self.INK)
            self.black_box(img, X(330), y + 170, "CHRONICLES", t, T["chronicles"] - 0.1, size=46, bg=self.DARK,
                           fg=self.INK)
        # the 464 pillar
        s = eob(p01(t, t0 + 0.05, 0.35), 1.6)
        if s > 0.01:
            self.pop(img, self.pillar_lay(300, col=self.DARK).resize((60, 200)), X(520), y - 110, s)
        self.decode(img, (X(520), y + 90), "464", t, t0 + 0.15, self.D(80), self.DARK, track=0, anchor="m")
        # dated stones after it
        for k in range(8):
            tk = T["dated6"] - 0.3 + k * 0.15
            s = eob(p01(t, tk, 0.3), 1.6)
            if s > 0.01:
                self.pop(img, self.pillar_lay(300, col=self.ACC).resize((40, 130)), X(660 + k * 110), y - 75, s)
        if t >= T["licchavi"] - 0.2:
            self.black_box(img, X(930), y + 110, "LICCHAVI KINGS", t, T["licchavi"] - 0.2, size=50, bg=self.ACC,
                           fg=PINK)
        self.black_box(img, X(930), y + 190, "DATED STONES", t, T["dated6"] - 0.1, size=50, bg=self.DARK, fg=self.INK)
        # hard punch-ins on the legend zone (cuts inside the graphic), eased back out on "From here on"
        t1 = min(T["legends"] - 0.1, t0 + 1.2)
        if t1 <= t < T["from6"] + 0.6:
            z = 1.18 if t < T["chronicles"] - 0.1 else 1.32
            z = 1 + (z - 1) * (1 - ease_in_out(p01(t, T["from6"] - 0.2, 0.8)))
            self.punch(img, z, 400, 900)
        self.big_word(img, "BEFORE", 540, 520, t, t0 + 0.1, size=160, col=self.DARK)
        if t >= T["from6"] - 0.1:
            self.decode(img, (540, 650), "AND AFTER", t, T["from6"] - 0.1, self.mono[48], self.INK, track=8,
                        anchor="m", cps=30)

    # ================= scene 7 =================
        self.push(img, t, T["stones6"] + 0.3, 1.05, 3.0)

    def s_ask(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 0, col=self.ACC)
        z = 1 + 0.06 * ease_in_out(p01(t, t0, 3.0))
        lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        self.pop(lay, self.cache.get("hq") or self._hq(), 540, 720, 1.15 - 0.15 * eob(p01(t, t0, 4 / FPS), 1.8))
        if t >= T["begin"] + 0.9:  # second beat: the "?" turns paper-white and kicks
            q = Image.new("RGBA", lay.size, (0, 0, 0, 0))
            self.pop(q, self.cache.get("hq") or self._hq(), 540, 720, 1.12 - 0.12 * eob(p01(t, T["begin"] + 0.9, 0.3), 1.8))
            r, g, b_, al = q.split()
            lay.alpha_composite(Image.merge("RGBA", (r.point(lambda v: PAPER[0]), g.point(lambda v: PAPER[1]),
                                                      b_.point(lambda v: PAPER[2]), al)))
        self.paint_stroke(lay, 60, 1200, 960, 120, p01(t, T["begin"] - 0.15, 0.35), col=self.DARK, seed=17)
        self.decode(lay, (540, 1150), "WHERE DOES", t, T["where"] - 0.1, self.A(100), self.DARK, track=6,
                    anchor="m", cps=30)
        self.decode(lay, (540, 1270), "WRITTEN HISTORY BEGIN?", t, T["written7"] - 0.1, self.A(84), PAPER, track=4,
                    anchor="m", cps=30)
        self.zoom_layer(img, lay, z)
        self.push(img, t, T["begin"] + 0.2, 1.10, 2.2)

    def s_answer(self, img, t, t0):
        T = self.T
        self.archival_still(img, "temple.jpg", t, t0, focus=(0.5, 0.45), z0=1.12, z1=1.0, dur=4.0, sat=0.5)
        self.photo_pin(img, "pillar.jpg", 330, 880, 300, 440, t, T["pillar7"] - 0.15, tilt=4, focus=(0.25, 0.35))
        self.credit(img, "pillar.jpg", t, T["pillar7"], y=1676)
        self.paint_stroke(img, 500, 760, 480, 200, p01(t, T["four7"] - 0.2, 0.4), seed=23)
        self.big_word(img, "464 AD", 740, 860, t, T["four7"] - 0.05, size=150, col=self.DARK)
        self.black_box(img, 740, 1020, "ON A PILLAR", t, T["pillar7"] - 0.1, size=56, bg=PAPER, fg=PINK)

    # ================= outro =================
        self.push(img, t, T["ad7"] + 0.2, 1.10, 2.4)

    def s_next(self, img, t, t0):
        T = self.T
        self.bg(img, t, t0, 2, col=self.DARK)
        self.decode(img, (540, 560), "NEXT TIME", t, t0, self.mono[48], self.ACC, track=8, anchor="m")
        self.typed(img, 540, 760, ["A PRINCESS", "GOES TO TIBET"], t, t0 + 0.15, self.A(130),
                   fill=self.INK, cps=24, lh=150, anchor="m", cursor=False)
        d = ImageDraw.Draw(img)
        self.ridge(d, 80, 1000, 1220, p01(t, T["princess"], 1.2), self.SEC, 10, seed=4)
        u = p01(t, T["tibet"] - 0.2, 0.7)
        self.sweep_arrow(img, (200, 1250), (880, 1100), u, bend=0.3, width=10, head=36)
        self.push(img, t, T["tibet"] + 0.3, 1.10, 2.4)
