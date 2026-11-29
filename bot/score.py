"""Story score: a Nepali-flavoured theme that follows the scenes (made from scratch, no copyright).

make(path, seconds, sections)  sections = scene start times; the last one is the outro.
Sounds: tanpura drone, bansuri-like flute hook, madal groove in 6/8, bass, soft pad, santoor-like plucks.
Arc: intro (drone + flute), build (madal enters), full groove, a breakdown on the surprise scene,
back to full, then the hook resolves on the outro. No whooshes or hits on cuts.
"""
import wave

import numpy as np

SR = 22050
EIGHTH = 60 / 84 / 3          # 6/8 at 84 dotted-quarter bpm
BAR = 6 * EIGHTH
A4 = 440.0

# chords as semitones from A (A=0); melody notes as (semitone from A4, eighths)
CH = {"Am": [0, 3, 7], "G": [-2, 2, 5], "C": [3, 7, 10], "F": [-4, 0, 3], "Em": [-5, -2, 2]}
PHRASE = {
    "A": (["Am", "G", "C", "Am"],
          [(7, 3), (5, 1), (3, 1), (5, 1),  (7, 2), (10, 1), (7, 2), (5, 1),
           (3, 2), (5, 1), (7, 2), (3, 1),  (0, 6)]),
    "B": (["F", "Em", "C", "Am"],
          [(12, 2), (10, 1), (7, 2), (5, 1),  (7, 6),
           (3, 2), (5, 1), (7, 2), (10, 1),  (12, 4), (10, 1), (7, 1)]),
}
SONG = ["A", "A", "B", "A"]   # chord plan cycles A A B A, 4 bars each


def f_of(semi, base=A4):
    return base * 2 ** (semi / 12)


def _add(buf, start, x):
    s = int(start * SR)
    if s >= len(buf):
        return
    e = min(len(buf), s + len(x))
    if s < 0:
        x, s = x[-s:], 0
    buf[s:e] += x[:e - s]


def _smooth(x, n):
    return np.convolve(x, np.ones(n) / n, "same")


def flute(f0, dur, prev=None, amp=.5):
    n = int((dur + .18) * SR)
    t = np.arange(n) / SR
    f = np.full(n, f0)
    if prev:  # meend: glide in from the last note
        g = min(n, int(.07 * SR))
        f[:g] = prev * (f0 / prev) ** (t[:g] / .07)
    vib = 1 + .007 * np.sin(2 * np.pi * 5.3 * t) * np.clip((t - .18) / .3, 0, 1)
    ph = np.cumsum(2 * np.pi * f * vib / SR)
    tone = np.sin(ph) + .22 * np.sin(2 * ph) + .07 * np.sin(3 * ph)
    breath = _smooth(np.random.uniform(-1, 1, n), 6) * (.10 + .25 * np.exp(-t * 18))
    env = np.clip(t / .05, 0, 1) * np.clip((dur + .15 - t) / .15, 0, 1) * (1 - .15 * t / max(dur, .1))
    return (tone + breath) * env * amp


def pluck(f0, seconds, amp, bright=1.0, decay=1.5):
    t = np.arange(int(seconds * SR)) / SR
    x = sum(np.sin(2 * np.pi * k * f0 * t) / k ** (1.4 / bright) * np.exp(-t * decay * (1 + .5 * k))
            for k in range(1, 9))
    return x * amp * np.clip(t / .003, 0, 1)


def dhin(amp=1.0):  # madal bass head
    t = np.arange(int(.5 * SR)) / SR
    ph = np.cumsum(2 * np.pi * 92 * (1 + .45 * np.exp(-t * 22)) / SR)
    return (np.sin(ph) + .3 * np.sin(2 * ph)) * np.exp(-t * 7) * amp


def ta(amp=1.0):  # madal treble slap
    t = np.arange(int(.18 * SR)) / SR
    n = np.random.uniform(-1, 1, len(t))
    n = n - _smooth(n, 4)
    return (np.sin(2 * np.pi * 410 * t) * np.exp(-t * 30) * .7 + n * np.exp(-t * 55)) * amp


def pad(chord, seconds, amp):
    t = np.arange(int(seconds * SR)) / SR
    x = np.zeros(len(t))
    for s in chord:
        for det in (-.1, .1):
            f = f_of(s + det, 220)
            x += sum(np.sin(2 * np.pi * k * f * t) / k ** 1.6 for k in range(1, 5))
    env = np.clip(t / .6, 0, 1) * np.clip((seconds - t) / .5, 0, 1)
    return x * env * amp


def make(path, seconds, sections):
    np.random.seed(7)
    total = int(seconds * SR)
    out = np.zeros(total + SR * 3)
    nbars = int(np.ceil(seconds / BAR))
    starts = list(sections)
    surprise = starts[7] if len(starts) > 8 else None
    outro = starts[-1]

    def level(t):  # 0 intro, 1 build, 2 full, 3 breakdown
        k = sum(1 for s in starts if s <= t + 1e-6) - 1
        if surprise is not None and surprise <= t < surprise + 2 * BAR:
            return 3
        return 0 if k <= 0 else 1 if k <= 2 else 2

    last_bars = 2  # final bars: resolve on Am, no drums
    prev = None
    for b in range(nbars):
        t0 = b * BAR
        lv = level(t0)
        ending = b >= nbars - last_bars
        p = b // 4
        name = SONG[p % len(SONG)]
        chord = "Am" if ending else PHRASE[name][0][b % 4]
        root = CH[chord][0]

        # tanpura: Pa Sa' Sa' Sa over two bars, always
        for i, s in enumerate([7, 12, 12, 0]):
            if b % 2 == 0:
                _add(out, t0 + i * BAR / 2, pluck(f_of(s - 12, 110), 3.2, .10, bright=1.6, decay=.6))

        if lv >= 1 or ending:
            _add(out, t0, pad(CH[chord], BAR + .5, .035 if lv == 3 else .05))
        if lv in (1, 2) and not ending:  # bass on 1 and 4
            for e in (0, 3):
                _add(out, t0 + e * EIGHTH, pluck(f_of(root, 55 * 2), 3 * EIGHTH * 1.1, .30, bright=.6, decay=1.8))
        if ending and b == nbars - last_bars:
            _add(out, t0, pluck(f_of(0, 110), 4, .3, bright=.6, decay=.5))

        # madal
        if not ending:
            if lv == 3:
                _add(out, t0, dhin(.8))                         # heartbeat only
                if b == int((surprise + 2 * BAR) / BAR) - 1:      # fill back in
                    for e in range(6):
                        _add(out, t0 + e * EIGHTH, ta(.2 + .1 * e))
            elif lv == 1:
                _add(out, t0, dhin(.6))
                _add(out, t0 + 3 * EIGHTH, ta(.35))
            elif lv == 2:
                fill = b % 8 == 7
                for e, (kind, a) in enumerate([("d", .9), (None, 0), ("t", .55), ("d", .6), ("t", .45), ("t", .25)]):
                    if fill and e >= 3:
                        _add(out, t0 + e * EIGHTH, ta(.5))
                        _add(out, t0 + (e + .5) * EIGHTH, ta(.3))
                    elif kind == "d":
                        _add(out, t0 + e * EIGHTH, dhin(a))
                    elif kind == "t":
                        _add(out, t0 + e * EIGHTH, ta(a))

        # santoor-like plucks in the full groove
        if lv == 2 and not ending:
            cs = CH[chord]
            for e, i in enumerate([0, 2, 1, 2, 0, 2]):
                _add(out, t0 + e * EIGHTH, pluck(f_of(cs[i] + 12), .6, .06, bright=1.3, decay=4))

        # flute hook: phrase starts only
        if b % 4 == 0 and b + 4 <= nbars:
            play = {0: True, 1: p % 2 == 0, 2: p % 2 == 0, 3: False}[lv] or t0 >= outro - BAR
            if play:
                e = 0
                for semi, ln in PHRASE[name][1]:
                    f = f_of(semi)
                    _add(out, t0 + e * EIGHTH, flute(f, ln * EIGHTH * .95, prev, .16))
                    prev, e = f, e + ln
            else:
                prev = None

    # final flute A held over the last chord
    _add(out, (nbars - last_bars) * BAR, flute(A4, 2.2, prev, .16))

    x = out[:total]
    fi, fo = int(.3 * SR), int(1.5 * SR)
    x[:fi] *= np.linspace(0, 1, fi)
    x[-fo:] *= np.linspace(1, 0, fo)
    x = np.tanh(x / (np.abs(x).max() or 1) * 1.3) / np.tanh(1.3)
    data = (x * 30000).astype("<i2")
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(data.tobytes())
    return path
