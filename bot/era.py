"""Era-matched background score for the history explainers.

make(path, seconds, era, hits=(), big=())  writes a stereo 44.1 kHz 16-bit WAV.

era:  which period the episode is about; picks the instruments (see PROFILES).
hits: cut times (s); each gets a soft air whoosh.
big:  chapter cards plus the end card (s); each chapter gets a bowl/ghanta strike and a
      drum-free breakdown with bansuri, the last one gets the Sparsha sound logo.

Real recordings (public domain / CC0, see assets/music/samples/LICENSES.md): singing bowl,
ghanta, bansuri. Everything else is synthesised here: tanpura drone, santoor-style pluck,
madal-style hand drum, shaker, flute for the logo.
"""
import wave
from fractions import Fraction
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve, resample_poly, butter, sosfilt

SR = 44100
SAMPLES = Path(__file__).resolve().parent.parent / "assets" / "music" / "samples"
D4 = 293.66

# Each profile gives one episode its own character on a shared base (tanpura drone, real bowl/ghanta
# strikes, bansuri, the Sparsha sound logo at the end). Knobs:
#   bpm, root (Hz, the key), chords (semitones from root), bars (bars per chord),
#   scale (semitones, for flute phrases and water drips), lead [(kind, gain, when)], kind in
#   santoor16 | santoor8 | ostinato | bowls | flute;  when: all | pre (before the drum) | drum,
#   drum (DRUMS key or None), half (half-time drum), drum_from (drum starts 2 bars after chapter n),
#   bass (gain), bright (low-pass Hz on the melodic bus), verb (reverb secs), intro bowl|drone|horn,
#   tanpura pa|ma|ni (first string), horn (dungchen-style low drone every 4 bars), strike/layer samples.
def _hz(semis_from_d4):
    return D4 * 2 ** (semis_from_d4 / 12)


BASE = dict(bars=1, scale=[0, 2, 3, 5, 7, 9, 10], lead=[("santoor16", 1.0, "all")], drum="madal", half=False,
            drum_from=None, bass=0.22, bright=9000, verb=2.4, intro="bowl", tanpura="pa", horn=False,
            strike="bowl1.wav", layer="ghanta.wav", flute=True)
PROFILES = {
    # h02 Lumbini birth: gentle, bright. G major pentatonic, I-vi-IV-V each bar, santoor, light hand drum.
    "buddha": dict(BASE, bpm=96, root=_hz(5), chords=[[0, 4, 7, 11], [-3, 0, 4, 7], [-7, -3, 0, 4], [-5, -1, 2, 7]],
                   scale=[0, 2, 4, 7, 9], lead=[("santoor16", 0.85, "all"), ("flute", 0.6, "all")],
                   drum="soft", bass=0.18, bright=11000, intro="bowl", strike="bowl1.wav"),
    # h03 Ashoka: stately. C Dorian, i-IV every 2 bars, plucked ostinato, half-time dhimay-style drum.
    "ashoka": dict(BASE, bpm=76, root=_hz(-2), chords=[[0, 3, 7, 10], [5, 9, 12, 15], [0, 3, 7, 10], [-2, 2, 5, 9]],
                   bars=2, scale=[0, 2, 3, 5, 7, 9, 10], lead=[("ostinato", 1.0, "all"), ("santoor8", 0.6, "all")],
                   drum="dhimay", half=True, bass=0.24, bright=6500, verb=3.0, intro="drone", tanpura="ma",
                   strike="bowl2.wav"),
    # h04 Kirat: earthy, drum-forward. A minor pentatonic, 6/8 jhyaure-style madal, low ostinato.
    "kirat": dict(BASE, bpm=104, root=_hz(-5), chords=[[0, 3, 7, 10], [-2, 2, 5, 10], [0, 3, 7, 10], [-5, -2, 2, 7]],
                  scale=[0, 3, 5, 7, 10], lead=[("ostinato", 1.0, "all"), ("santoor8", 0.45, "all")],
                  drum="jhyaure", bass=0.26, bright=7000, verb=1.8, intro="bowl", strike="bowl2.wav"),
    # h05 Manadeva: solemn, then marching. B Bhairav (1 b2 3 4 5 b6 7), I-bII every 2 bars; flute and bowls
    # until the 2nd chapter, then a march drum and ostinato.
    "licchavi": dict(BASE, bpm=84, root=_hz(-3), chords=[[0, 4, 7, 11], [1, 5, 8, 12], [0, 4, 7, 11], [5, 8, 12, 13]],
                     bars=2, scale=[0, 1, 4, 5, 7, 8, 11],
                     lead=[("bowls", 0.8, "pre"), ("flute", 0.8, "pre"), ("ostinato", 0.9, "drum"),
                           ("santoor8", 0.5, "drum")],
                     drum="march", drum_from=1, bass=0.2, bright=6000, verb=3.2, intro="drone", tanpura="ma",
                     strike="bowl2.wav"),
    # h06 Bhrikuti: a journey. F Mixolydian, I-bVII-IV-I every 2 bars, walking santoor in 8ths, caravan drum,
    # dungchen-style long horn drone.
    "bhrikuti": dict(BASE, bpm=80, root=_hz(3), chords=[[0, 4, 7, 14], [-2, 2, 5, 9], [-7, -3, 0, 4], [0, 4, 7, 10]],
                     bars=2, scale=[0, 2, 4, 7, 9, 10], lead=[("santoor8", 0.9, "all"), ("flute", 0.5, "all")],
                     drum="caravan", bass=0.2, bright=7500, verb=3.0, intro="horn", horn=True, strike="bowl1.wav"),
}

# drum patterns on a 16-step grid (cycle = steps per pattern; 12 gives a 6/8 lilt)
DRUMS = {
    "madal": dict(cycle=16, dhin=(0, 6, 10), ta=(4, 12), ghost=(2, 7, 14), shaker=16, g=1.0, low=70),
    "soft": dict(cycle=16, dhin=(0, 10), ta=(8,), ghost=(3, 6, 14), shaker=8, g=0.6, low=78),
    "dhimay": dict(cycle=16, dhin=(0, 8), ta=(12,), ghost=(14, 15), shaker=0, g=1.1, low=55),
    "jhyaure": dict(cycle=12, dhin=(0, 7), ta=(3, 9), ghost=(2, 5, 11), shaker=16, g=1.25, low=68),
    "march": dict(cycle=16, dhin=(0, 8), ta=(4, 12), ghost=(13, 14, 15), shaker=0, g=1.0, low=60),
    "caravan": dict(cycle=16, dhin=(0, 6, 8), ta=(4, 12), ghost=(10, 14), shaker=8, g=0.85, low=72),
}


def _rng(seed):
    return np.random.default_rng(seed)


def _load(name):
    sr, x = wavfile.read(SAMPLES / name)
    x = x.astype(np.float32) / 32768.0
    if x.ndim == 1:
        x = np.stack([x, x], 1)
    assert sr == SR, (name, sr)
    return x


def _env(n, a, d):
    """attack a seconds, then exponential decay with time constant d."""
    t = np.arange(n) / SR
    return np.minimum(t / max(a, 1e-4), 1.0) * np.exp(-np.maximum(t - a, 0) / d)


def _put(buf, t, x, gain=1.0, pan=0.0):
    """add mono or stereo x into stereo buf at time t; pan -1..1."""
    s = int(t * SR)
    if s >= len(buf) or s + len(x) <= 0:
        return
    if x.ndim == 1:
        l, r = np.cos((pan + 1) * np.pi / 4), np.sin((pan + 1) * np.pi / 4)
        x = np.stack([x * l, x * r], 1) * 1.414
    if s < 0:
        x, s = x[-s:], 0
    x = x[: len(buf) - s]
    buf[s:s + len(x)] += x * gain


def _lp(x, f, order=2):
    return sosfilt(butter(order, f, "low", fs=SR, output="sos"), x, axis=0)


def _hp(x, f, order=2):
    return sosfilt(butter(order, f, "high", fs=SR, output="sos"), x, axis=0)


# ---------- synth voices ----------

def tanpura(f, dur, seed):
    """one tanpura pluck: rich harmonics, upper partials swell late (jawari buzz)."""
    n = int(dur * SR); t = np.arange(n) / SR; r = _rng(seed)
    out = np.zeros(n)
    for k in range(1, 24):
        swell = np.exp(-((t - 0.25 * k ** 0.5) ** 2) / (0.6 + 0.04 * k))   # later for higher k
        amp = (1 / k ** 0.9) * (0.35 + 0.65 * swell)
        out += amp * np.sin(2 * np.pi * f * k * (1 + 0.0004 * r.standard_normal()) * t + r.uniform(0, 6.28))
    return (out * _env(n, 0.02, dur / 2.2)).astype(np.float32)


def santoor(f, dur=1.1, seed=0):
    """hammered string pair: decaying harmonics, slight detune between the two strings."""
    n = int(dur * SR); t = np.arange(n) / SR; out = np.zeros(n); r = _rng(seed)
    for det in (1.0, 1.0025):
        for k in range(1, 9):
            fk = f * det * k * (1 + 0.0007 * k * k)   # small inharmonicity
            if fk > 9000:
                break
            out += (1 / k ** 1.3) * np.exp(-t * (2.2 + 1.6 * k)) * np.sin(2 * np.pi * fk * t + r.uniform(0, 6.28))
    out[: int(0.002 * SR)] *= np.linspace(0, 1, int(0.002 * SR))
    return (out * 0.5).astype(np.float32)


def dhin(seed=0, low=70):
    """madal bass side: pitch-dropping membrane plus a little slap (low = resting pitch, Hz)."""
    n = int(0.45 * SR); t = np.arange(n) / SR
    f = low + 55 * np.exp(-t * 18)
    body = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 7)
    slap = _hp(_rng(seed).standard_normal(n), 800) * np.exp(-t * 90) * 0.25
    return (body + slap).astype(np.float32)


def ta(seed=0, bright=1.0):
    """madal treble side: short ringing tone plus noise."""
    n = int(0.18 * SR); t = np.arange(n) / SR
    tone = np.sin(2 * np.pi * 420 * t) * np.exp(-t * 30) + 0.5 * np.sin(2 * np.pi * 690 * t) * np.exp(-t * 45)
    nz = _hp(_rng(seed).standard_normal(n), 2000) * np.exp(-t * 70) * 0.35 * bright
    return (tone * 0.6 + nz).astype(np.float32)


def shaker(seed=0):
    n = int(0.07 * SR); t = np.arange(n) / SR
    return (_hp(_rng(seed).standard_normal(n), 6000, 4) * np.minimum(t / 0.01, 1) * np.exp(-t * 60)).astype(np.float32)


def air(dur=0.4, seed=0):
    """soft breathy whoosh for cuts: band-passed noise that rises then falls."""
    n = int(dur * SR); t = np.arange(n) / SR
    x = _lp(_hp(_rng(seed).standard_normal(n), 900), 5000)
    shape = np.sin(np.pi * t / dur) ** 2
    return (x * shape * 0.5).astype(np.float32)


def swell(dur=1.4, seed=0):
    """rising air into a chapter card."""
    n = int(dur * SR); t = np.arange(n) / SR
    x = _lp(_hp(_rng(seed).standard_normal(n), 400), 6000)
    return (x * (t / dur) ** 2.5 * 0.6).astype(np.float32)


def flute(f, dur, amp=1.0):
    """breathy flute note with gentle vibrato that grows in."""
    n = int(dur * SR); t = np.arange(n) / SR
    vib = 1 + 0.006 * np.sin(2 * np.pi * 5.2 * t) * np.minimum(t / 0.4, 1)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    tone = np.sin(ph) + 0.25 * np.sin(2 * ph) + 0.08 * np.sin(3 * ph)
    breath = _lp(_hp(_rng(int(f)).standard_normal(n), 1500), 4000) * 0.08
    e = np.minimum(t / 0.08, 1) * np.minimum((dur - t) / 0.25, 1).clip(0)
    return ((tone + breath) * e * amp * 0.5).astype(np.float32)


def pluck(f, dur=0.9, seed=0, damp=0.996):
    """Karplus-Strong plucked string (tungna/sarangi-ish), for ostinato lines."""
    n = int(dur * SR); p = max(2, int(SR / f)); r = _rng(seed)
    buf = r.uniform(-1, 1, p); out = np.empty(n)
    for i in range(n):
        out[i] = buf[i % p]
        buf[i % p] = damp * 0.5 * (buf[i % p] + buf[(i + 1) % p])
    out = _lp(out, 3500)
    out[: 40] *= np.linspace(0, 1, 40)
    return (out * 0.6).astype(np.float32)


def bowl_tone(f, dur=4.0, seed=0):
    """synth singing-bowl pulse: inharmonic partials, slow beating, long decay."""
    n = int(dur * SR); t = np.arange(n) / SR; r = _rng(seed); out = np.zeros(n)
    for ratio, a, dec in ((1.0, 1.0, 1.6), (2.76, 0.45, 1.0), (5.4, 0.18, 0.6)):
        for det in (-0.6, 0.6):
            out += a * np.exp(-t / dec) * np.sin(2 * np.pi * (f * ratio + det) * t + r.uniform(0, 6.28))
    return (out * _env(n, 0.04, dur) * 0.35).astype(np.float32)


def horn(f, dur=4.0, seed=0):
    """dungchen-style long horn: buzzy low tone that swells in and out."""
    n = int(dur * SR); t = np.arange(n) / SR
    vib = 1 + 0.003 * np.sin(2 * np.pi * 4.0 * t)
    ph = 2 * np.pi * np.cumsum(f * vib) / SR
    x = sum(np.sin(k * ph) / k ** 0.8 for k in range(1, 14))
    x = _lp(x, 900, 4)
    e = np.sin(np.pi * np.clip(t / dur, 0, 1)) ** 1.5
    return (x * e * 0.25).astype(np.float32)


def bansuri_clips(semis=0):
    """two clean phrases from the E bansuri, resampled to the key (semis above D)."""
    x = _load("bansuri.wav")
    a = x[int(0.25 * SR): int(3.3 * SR)]       # long E with a soft fall
    b = x[int(21.5 * SR): int(26.5 * SR)]      # strong E, then a rise
    out = []
    for c in (a, b):
        fr = Fraction(2 ** ((2 - semis) / 12)).limit_denominator(120)   # E clip -> key
        c = resample_poly(c, fr.numerator, fr.denominator, axis=0).astype(np.float32)
        f = int(0.3 * SR); c[:f] *= np.linspace(0, 1, f)[:, None]; c[-f:] *= np.linspace(1, 0, f)[:, None]
        out.append(c)
    return out


def reverb(x, secs=2.4, seed=7):
    """convolve with decorrelated stereo exponential-decay noise."""
    n = int(secs * SR); t = np.arange(n) / SR; r = _rng(seed)
    ir = np.stack([r.standard_normal(n), r.standard_normal(n)], 1) * np.exp(-t * 6.9 / secs)[:, None]
    ir = _lp(ir, 6000); ir /= np.sqrt((ir ** 2).sum(0))
    return np.stack([fftconvolve(x[:, c], ir[:, c])[: len(x)] for c in (0, 1)], 1)


# ---------- the score ----------

def make(path, seconds, era="buddha", hits=(), big=()):
    # era: a PROFILES name, or a dict of overrides on BASE (new episodes keep their profile in the script JSON)
    p = dict(BASE, **era) if isinstance(era, dict) else PROFILES[era]
    total = int((seconds + 0.5) * SR)
    dry = np.zeros((total, 2), np.float32)      # drums, fx: little reverb
    wet = np.zeros((total, 2), np.float32)      # melodic: through the reverb
    beat = 60 / p["bpm"]; bar = 4 * beat; step = beat / 4
    root = p["root"]; semis = 12 * np.log2(root / D4)
    big = sorted(big); chapters = big[:-1] if len(big) > 1 else []
    end_card = big[-1] if big else seconds - 2.0
    intro_bars = 2 if p["intro"] in ("drone", "horn") else 1
    drum_on = 0.0
    if p["drum_from"] is not None and len(chapters) > p["drum_from"]:
        drum_on = chapters[p["drum_from"]] + 2 * bar

    def chord(t):
        return p["chords"][int(t // (bar * p["bars"])) % len(p["chords"])]

    def in_break(t):            # drum-free: intro, one beat before each chapter, 2 bars after, end card
        if t < intro_bars * bar or t < drum_on:
            return True
        return any(c - beat <= t < c + 2 * bar for c in chapters) or t >= end_card

    def active(when, t):
        if when == "pre":
            return t < drum_on
        if when == "drum":
            return t >= drum_on
        return True

    # tanpura cycle: first string Pa / Ma / Ni, then Sa Sa Sa(low), one pluck per beat, the whole piece
    first = {"pa": 0.749, "ma": 0.667, "ni": 0.944}[p["tanpura"]]
    pat = [root * first, root, root, root / 2]
    cache = {}
    t, i = 0.0, 0
    while t < seconds:
        f = pat[i % 4]
        if f not in cache:
            cache[f] = tanpura(f / 2, 4.0, i)
        g = 0.16 * (min(1.0, 0.25 + t / (2 * bar)) if p["intro"] == "drone" else 1.0)
        _put(wet, t, cache[f], g, pan=(-0.5, 0.5, 0.2, -0.2)[i % 4])
        t += beat; i += 1

    r = _rng(int(p["bpm"] * 7 + p["root"]))
    notes = {}
    for kind, lg, when in p["lead"]:
        if kind in ("santoor16", "santoor8"):
            # santoor walking the chord (order 0,2,1,3,2,0,3,1), accent every 3rd note; quiet in breaks
            order = (0, 2, 1, 3, 2, 0, 3, 1)
            st = step if kind == "santoor16" else 2 * step
            k = 0; t = 0.0
            while t < seconds - 0.5:
                if active(when, t):
                    ch = chord(t)
                    sm = ch[order[k % 8]] + 12 * (k % 16 >= 8)
                    if sm not in notes:
                        notes[sm] = santoor(root * 2 ** (sm / 12), 1.4 if st > step else 1.1, sm + 50)
                    g = (0.13 if k % 3 == 0 else 0.08) * (0.45 if in_break(t) else 1.0) * lg
                    _put(wet, t, notes[sm], g, pan=0.35 * np.sin(k * 0.7))
                t += st; k += 1
        elif kind == "ostinato":
            # plucked low line in 8ths on chord tones: R R 5 R 7 R 5 3
            seq = (0, 0, 2, 0, 3, 0, 2, 1); plk = {}
            k = 0; t = 0.0
            while t < seconds - 0.5:
                if active(when, t) and not (in_break(t) and t < intro_bars * bar):
                    ch = chord(t); sm = ch[seq[k % 8]] - 12 - (12 if ch[seq[k % 8]] > 6 else 0)
                    if sm not in plk:
                        plk[sm] = pluck(root * 2 ** (sm / 12), 0.8, sm + 90)
                    _put(dry, t, plk[sm], (0.32 if k % 4 == 0 else 0.22) * lg * (0.5 if in_break(t) else 1),
                         pan=-0.2)
                t += 2 * step; k += 1
        elif kind == "bowls":
            # synth bowl pulses on root / fifth, every 2 beats, alternate pan
            bw = {}; k = 0; t = 0.0
            while t < seconds - 1.0:
                if active(when, t):
                    ch = chord(t); sm = ch[0] if k % 2 == 0 else ch[2]
                    sm = (sm % 12)
                    if sm not in bw:
                        bw[sm] = bowl_tone(root * 2 ** (sm / 12), 4.0, sm)
                    _put(wet, t, bw[sm], 0.22 * lg, pan=0.4 if k % 2 else -0.4)
                t += 2 * beat; k += 1
        elif kind == "flute":
            # sparse bansuri-like phrases from the scale, one every 4 bars (offset 2 bars), 3-4 notes
            t = 2 * bar
            while t < seconds - 3.0:
                if active(when, t) and not any(c - 1.0 <= t < c + 4.0 for c in chapters):
                    n_notes = int(r.integers(3, 5)); deg = int(r.integers(2, len(p["scale"])))
                    tt = t
                    for j in range(n_notes):
                        deg = int(np.clip(deg + r.choice((-1, -1, 1, 2)), 0, len(p["scale"]) - 1))
                        d = beat * (2.5 if j == n_notes - 1 else float(r.choice((0.5, 1.0, 1.0))))
                        f = root * 2 ** ((p["scale"][deg] + 12) / 12)
                        _put(wet, tt, flute(f, d + 0.1, 1.0), 0.16 * lg, pan=0.25)
                        tt += d
                t += 4 * bar

    # soft bass: root of each chord, beats 1 and 3, a low sine with 2nd harmonic
    t = 0.0
    while t < seconds - 0.5:
        f = root / 4 * 2 ** (chord(t)[0] / 12)
        while f < 45:
            f *= 2
        n = int(beat * 1.8 * SR); tt = np.arange(n) / SR
        b = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * _env(n, 0.01, 0.5)
        _put(dry, t, b.astype(np.float32), 0.0 if in_break(t) else p["bass"])
        t += 2 * beat

    # dungchen-style horn: a long low drone on the root every 4 bars, also at the very start
    if p["horn"]:
        hf = root / 4
        while hf < 55:
            hf *= 2
        hn = horn(hf, 4.5 * beat)
        t = 0.0 if p["intro"] == "horn" else 4 * bar
        while t < end_card - 2.0:
            _put(wet, t, hn, 0.30, pan=0.0)
            t += 8 * bar if t > 0 else 4 * bar

    # drum (16-step grid; half-time doubles the step)
    if p["drum"]:
        dp = DRUMS[p["drum"]]; dst = step * (2 if p["half"] else 1)
        D, T = dhin(1, dp["low"]), ta(2)
        Tg = ta(3, 0.6); g = dp["g"]
        for s in range(int(seconds / dst)):
            t = s * dst
            if in_break(t):
                continue
            j = s % dp["cycle"]
            if j in dp["dhin"]:
                _put(dry, t, D, 0.42 * g)
            if j in dp["ta"]:
                _put(dry, t, T, 0.30 * g, pan=0.15)
            if j in dp["ghost"]:
                _put(dry, t, Tg, 0.12 * g, pan=0.15)
            if dp["shaker"] == 16 or (dp["shaker"] == 8 and j % 2 == 0):
                _put(dry, t, shaker(s), (0.05 if j % 2 else 0.08) * min(g, 1.0), pan=-0.3)

    # bansuri (real recording) over the drone-only windows: intro and after each chapter card
    ba, bb = bansuri_clips(semis)
    _put(wet, 0.35 if p["intro"] == "bowl" else bar, ba, 0.55, pan=-0.1)
    for c in chapters:
        _put(wet, c + 0.6, bb, 0.5, pan=-0.1)

    # cuts: soft air, never a bell on every cut
    for h in hits:
        if any(abs(h - c) < 0.5 for c in big):
            continue
        _put(dry, h - 0.2, air(0.4, int(h * 100)), 0.20, pan=0.4 * np.sin(h))

    # hook and chapter cards: real bowl strike (+ ghanta on chapters) after a rising swell
    bowl = _load(p["strike"]); gh = _load(p["layer"])[int(0.9 * SR): int(4.0 * SR)]
    _put(wet, 0.0, bowl[: int(6 * SR)], 0.45 if p["intro"] != "drone" else 0.3)
    for c in chapters:
        _put(dry, c - 1.4, swell(1.4, int(c)), 0.35)
        _put(wet, c, bowl[: int(6 * SR)], 0.55)
        _put(wet, c, gh, 0.22)

    # Sparsha sound logo on the end card (common to all episodes): flute Sa' - Pa - Sa', then a bowl
    if big:
        L = end_card + 0.15
        lr = root                                    # same motif, in the episode key
        for dt, f, d in ((0.0, 2 * lr, 0.32), (0.34, 1.5 * lr, 0.32), (0.68, 2 * lr, 1.1)):
            _put(wet, L + dt, flute(f, d, 1.0), 0.32)
        _put(wet, L + 0.68, bowl[: int(4 * SR)], 0.4)

    wet = _lp(wet, p["bright"]).astype(np.float32)
    mix = dry + 0.75 * wet + 0.28 * reverb(wet, p["verb"]) + 0.08 * reverb(dry, 1.2, 9)
    # fades
    fi = int(0.25 * SR); mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    fo = int(1.2 * SR); e = int(seconds * SR)
    mix[e - fo:e] *= np.linspace(1, 0, fo)[:, None]; mix[e:] = 0
    mix = np.tanh(mix / (np.abs(mix).max() or 1) * 1.2) * 0.9
    rms = np.sqrt((mix[:e] ** 2).mean()) or 1        # same loudness for every profile (old scores ~0.17)
    mix *= min(0.17 / rms, 0.98 / (np.abs(mix).max() or 1))
    pcm = (mix[:e] * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return path
