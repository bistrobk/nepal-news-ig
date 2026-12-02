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
from pathlib import Path

import numpy as np
from scipy.io import wavfile
from scipy.signal import fftconvolve, resample_poly, butter, sosfilt

SR = 44100
SAMPLES = Path(__file__).resolve().parent.parent / "assets" / "music" / "samples"
D4 = 293.66

# chords as semitones from the key root (D): Dm7, Bbmaj7, Fmaj7, C
PROFILES = {
    "buddha": dict(bpm=100, root=D4, chords=[[0, 3, 7, 10], [-4, 0, 3, 7], [3, 7, 10, 14], [-2, 2, 5, 10]],
                   drum="madal", strike="bowl1.wav", layer="ghanta.wav", flute=True),
}
PROFILES["ashoka"] = PROFILES["buddha"]
# ep4, the Kirat kings: slower, a tone lower (C), i - bVII - bVI - bVII, the other bowl
PROFILES["kirat"] = dict(bpm=92, root=D4 * 2 ** (-2 / 12), chords=[[0, 3, 7, 10], [-2, 2, 5, 9], [-4, 0, 3, 7],
                                                                [-2, 2, 5, 10]],
                         drum="madal", strike="bowl2.wav", layer="ghanta.wav", flute=True)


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


def dhin(seed=0):
    """madal bass side: pitch-dropping membrane plus a little slap."""
    n = int(0.45 * SR); t = np.arange(n) / SR
    f = 70 + 55 * np.exp(-t * 18)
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


def bansuri_clips():
    """two clean phrases from the E bansuri, resampled down a whole tone to D."""
    x = _load("bansuri.wav")
    a = x[int(0.25 * SR): int(3.3 * SR)]       # long E with a soft fall
    b = x[int(21.5 * SR): int(26.5 * SR)]      # strong E, then a rise
    out = []
    for c in (a, b):
        c = resample_poly(c, 55, 49, axis=0).astype(np.float32)   # ~2 semitones down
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
    p = PROFILES[era]
    total = int((seconds + 0.5) * SR)
    dry = np.zeros((total, 2), np.float32)      # drums, fx: little reverb
    wet = np.zeros((total, 2), np.float32)      # melodic: through the reverb
    beat = 60 / p["bpm"]; bar = 4 * beat; step = beat / 4
    root = p["root"]
    big = sorted(big); chapters = big[:-1] if len(big) > 1 else []
    end_card = big[-1] if big else seconds - 2.0

    def in_break(t):            # drum-free windows: first bar, one beat before each chapter, 2 bars after
        if t < bar:
            return True
        return any(c - beat <= t < c + 2 * bar for c in chapters) or t >= end_card

    # tanpura cycle: Pa Sa Sa Sa (A3 D4 D4 D3), one pluck per beat, through the whole piece
    pat = [root * 0.749, root, root, root / 2]
    cache = {}
    t, i = 0.0, 0
    while t < seconds:
        f = pat[i % 4]
        if f not in cache:
            cache[f] = tanpura(f / 2, 4.0, i)
        _put(wet, t, cache[f], 0.16, pan=(-0.5, 0.5, 0.2, -0.2)[i % 4])
        t += beat; i += 1

    # santoor walking the chord in 16ths (order 0,2,1,3,2,0,3,1), accent every 3rd note; quiet in breaks
    order = (0, 2, 1, 3, 2, 0, 3, 1)
    notes = {}
    k = 0; t = 0.0
    while t < seconds - 0.5:
        ch = p["chords"][int(t // bar) % 4]
        semi = ch[order[k % 8]] + 12 * (k % 16 >= 8)
        f = root * 2 ** (semi / 12)
        if semi not in notes:
            notes[semi] = santoor(f, 1.1, semi + 50)
        g = (0.13 if k % 3 == 0 else 0.08) * (0.45 if in_break(t) else 1.0)
        _put(wet, t, notes[semi], g, pan=0.35 * np.sin(k * 0.7))
        t += step; k += 1

    # soft bass: root of each chord, beats 1 and 3, a low sine with 2nd harmonic
    t = 0.0
    while t < seconds - 0.5:
        ch = p["chords"][int(t // bar) % 4]
        f = root / 4 * 2 ** (ch[0] / 12)
        n = int(beat * 1.8 * SR); tt = np.arange(n) / SR
        b = (np.sin(2 * np.pi * f * tt) + 0.3 * np.sin(4 * np.pi * f * tt)) * _env(n, 0.01, 0.5)
        _put(dry, t, b.astype(np.float32), 0.0 if in_break(t) else 0.22)
        t += 2 * beat

    # madal groove (16 steps a bar): dhin 0,6,10; ta 4,12; ghost ta 2,7,14; shaker on every 16th
    D, T = dhin(1), ta(2)
    Tg = ta(3, 0.6)
    for s in range(int(seconds / step)):
        t = s * step
        if in_break(t):
            continue
        j = s % 16
        if j in (0, 6, 10):
            _put(dry, t, D, 0.42)
        if j in (4, 12):
            _put(dry, t, T, 0.30, pan=0.15)
        if j in (2, 7, 14):
            _put(dry, t, Tg, 0.12, pan=0.15)
        _put(dry, t, shaker(s), 0.05 if j % 2 else 0.08, pan=-0.3)

    # bansuri (real recording) over the drone-only windows: intro and after each chapter card
    ba, bb = bansuri_clips()
    _put(wet, 0.35, ba, 0.55, pan=-0.1)
    for c in chapters:
        _put(wet, c + 0.6, bb, 0.5, pan=-0.1)

    # cuts: soft air, never a bell on every cut
    for h in hits:
        if any(abs(h - c) < 0.5 for c in big):
            continue
        _put(dry, h - 0.2, air(0.4, int(h * 100)), 0.20, pan=0.4 * np.sin(h))

    # hook and chapter cards: real bowl strike (+ ghanta on chapters) after a rising swell
    bowl = _load(p["strike"]); gh = _load(p["layer"])[int(0.9 * SR): int(4.0 * SR)]
    _put(wet, 0.0, bowl[: int(6 * SR)], 0.45)
    for c in chapters:
        _put(dry, c - 1.4, swell(1.4, int(c)), 0.35)
        _put(wet, c, bowl[: int(6 * SR)], 0.55)
        _put(wet, c, gh, 0.22)

    # Sparsha sound logo on the end card: flute D5 - A4 - D5, then a bowl
    if big:
        L = end_card + 0.15
        for dt, f, d in ((0.0, 2 * root, 0.32), (0.34, 1.5 * root, 0.32), (0.68, 2 * root, 1.1)):
            _put(wet, L + dt, flute(f, d, 1.0), 0.32)
        _put(wet, L + 0.68, bowl[: int(4 * SR)], 0.4)

    mix = dry + 0.75 * wet + 0.28 * reverb(wet) + 0.08 * reverb(dry, 1.2, 9)
    # fades
    fi = int(0.25 * SR); mix[:fi] *= np.linspace(0, 1, fi)[:, None]
    fo = int(1.2 * SR); e = int(seconds * SR)
    mix[e - fo:e] *= np.linspace(1, 0, fo)[:, None]; mix[e:] = 0
    mix = np.tanh(mix / (np.abs(mix).max() or 1) * 1.2) * 0.9
    pcm = (mix[:e] * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes(pcm.tobytes())
    return path
