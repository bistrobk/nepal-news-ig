"""Background beds for the daily calm reels (owner, 4 Dec 2026: "have a better collection of
background music").

Ten calm news beds with a Nepali feel, each in its own key, tempo and instruments. Everything is
synthesised here (instrument voices from bot/era.py) except the singing bowl and bansuri, which are
public-domain recordings (assets/music/samples/LICENSES.md). So there is no licence risk and
Instagram has nothing to match or mute. Source and licence of every bed: BEDS below and
docs/reels-playbook.md.

make(path, seconds, bed)        writes a stereo 44.1 kHz 16-bit WAV, about -19 dBFS RMS.
pick(post, stamp, history)      the bed for a reel: matches the story's mood (serious / neutral /
                                upbeat), never the bed used last, and not one used in the last 3 days
                                when another fits.
history()                       [(time, bed)] from state/posted.json.
"""
import hashlib
import json
import wave
from datetime import datetime, timedelta, timezone

import numpy as np

from . import era
from .era import (SR, _env, _hp, _lp, _put, _rng, bansuri_clips, bowl_tone, dhin, flute, pluck, reverb,
                  santoor, shaker, ta, tanpura)

D4 = era.D4
NPT = timezone(timedelta(hours=5, minutes=45))


def _hz(semis_from_d4):
    return D4 * 2 ** (semis_from_d4 / 12)


# name: mood, bpm, root (semitones from D4), chords (semitones from root), bars per chord, scale,
#       layers, drum, what it sounds like. Licence for all: own synthesis (public domain dedication),
#       bowl/bansuri layers use the public-domain samples listed in assets/music/samples/LICENSES.md.
BEDS = {
    "dusk-piano": dict(mood="serious", bpm=68, root=-2, bars=2,
                       chords=[[0, 3, 7, 10], [-4, 0, 3, 7], [-7, -3, 0, 3], [-5, -1, 2, 5]],
                       scale=[0, 2, 3, 5, 7, 8, 10], layers=["pad", "piano_low", "bowl"], drum=None,
                       desc="C minor, 68 bpm: low piano and a warm pad, one bowl at the start; no drums"),
    "sarangi-lament": dict(mood="serious", bpm=64, root=2, bars=2,
                           chords=[[0, 3, 7], [1, 5, 8], [0, 3, 7], [-2, 1, 5]],
                           scale=[0, 1, 3, 5, 7, 8, 10], layers=["drone", "sarangi", "pad"], drum=None,
                           desc="E Bhairavi, 64 bpm: sarangi-style bowed line over tanpura drone"),
    "low-strings": dict(mood="serious", bpm=72, root=-3, bars=2,
                        chords=[[0, 3, 7], [-4, 0, 3], [-2, 2, 5], [-5, -2, 2]],
                        scale=[0, 2, 3, 5, 7, 8, 10], layers=["pad", "ostinato"], drum="dhimay",
                        desc="B minor, 72 bpm: plucked low ostinato, pad, slow dhimay-style drum"),
    "bansuri-dawn": dict(mood="neutral", bpm=76, root=5, bars=1,
                         chords=[[0, 4, 7, 11], [-3, 0, 4, 7], [-7, -3, 0, 4], [-5, -1, 2, 7]],
                         scale=[0, 2, 4, 7, 9], layers=["pad", "bansuri", "piano_arp"], drum="shaker",
                         desc="G major pentatonic, 76 bpm: real bansuri phrases, soft piano, shaker"),
    "valley-pads": dict(mood="neutral", bpm=60, root=3, bars=2,
                        chords=[[0, 4, 7, 14], [-3, 0, 4, 7], [5, 9, 12, 16], [-5, -1, 2, 7]],
                        scale=[0, 2, 4, 7, 9], layers=["pad", "bowls", "drone"], drum=None,
                        desc="F major, 60 bpm: ambient pads and synth singing-bowl pulses; no drums"),
    "santoor-rain": dict(mood="neutral", bpm=84, root=-4, bars=1,
                         chords=[[0, 4, 7, 11], [5, 9, 12, 16], [-3, 0, 4, 7], [7, 11, 14, 17]],
                         scale=[0, 2, 4, 7, 9], layers=["pad", "santoor16"], drum=None,
                         desc="Bb major, 84 bpm: quiet santoor 16ths over a pad"),
    "tabla-pulse": dict(mood="neutral", bpm=90, root=-2, bars=1,
                        chords=[[0, 3, 7, 10], [5, 8, 12, 15], [3, 7, 10, 14], [-2, 2, 5, 9]],
                        scale=[0, 2, 3, 5, 7, 10], layers=["pad", "piano_block"], drum="tabla",
                        desc="C Dorian, 90 bpm: light tabla theka and soft piano chords"),
    "city-lofi": dict(mood="upbeat", bpm=86, root=2, bars=1,
                      chords=[[0, 3, 7, 10], [5, 8, 12, 15], [-4, 0, 3, 7], [-2, 2, 5, 9]],
                      scale=[0, 3, 5, 7, 10], layers=["piano_block", "pad", "santoor8"], drum="lofi",
                      desc="E minor, 86 bpm: lo-fi kick and hat, piano, sparse santoor"),
    "madal-walk": dict(mood="upbeat", bpm=100, root=-5, bars=1,
                       chords=[[0, 4, 7], [-2, 2, 5], [5, 9, 12], [0, 4, 7]],
                       scale=[0, 2, 4, 7, 9, 10], layers=["santoor8", "ostinato", "pad"], drum="madal",
                       desc="A Mixolydian, 100 bpm: madal groove, santoor, plucked bass"),
    "hill-folk": dict(mood="upbeat", bpm=104, root=0, bars=1,
                      chords=[[0, 4, 7], [5, 9, 12], [7, 11, 14], [0, 4, 7]],
                      scale=[0, 2, 4, 7, 9], layers=["drone", "ostinato", "flute", "santoor8"], drum="jhyaure",
                      desc="D major, 104 bpm: 6/8 jhyaure-style madal, flute phrases, pluck"),
}
LICENCE = "own synthesis (bot/beds.py), no third-party audio; bowl/bansuri: public domain (Wikimedia Commons)"


# ---------- extra voices (piano, pad, sarangi, tabla, lo-fi kit) ----------
def piano(f, dur=2.5, seed=0, soft=1.0):
    """soft felt piano: slightly inharmonic partials, faster decay up top, a little hammer."""
    n = int(dur * SR); t = np.arange(n) / SR; r = _rng(seed); out = np.zeros(n)
    for k in range(1, 10):
        fk = f * k * (1 + 0.0004 * k * k)
        if fk > 7000:
            break
        out += (0.9 / k ** 1.5) * np.exp(-t * (0.9 + 0.7 * k)) * np.sin(2 * np.pi * fk * t + r.uniform(0, 6.28))
    out += _hp(r.standard_normal(n), 1500) * np.exp(-t * 120) * 0.03
    out *= np.minimum(t / 0.004, 1) * np.minimum((dur - t) / 0.3, 1).clip(0)
    return (_lp(out, 2600 * soft) * 0.45).astype(np.float32)


def pad(fs, dur, seed=0):
    """warm pad: detuned saws per note, slow attack and release, dark low-pass."""
    n = int(dur * SR); t = np.arange(n) / SR; r = _rng(seed); out = np.zeros(n)
    for f in fs:
        for det in (-0.12, 0.0, 0.12):
            ph = 2 * np.pi * f * 2 ** (det / 12) * t + r.uniform(0, 6.28)
            out += sum(np.sin(k * ph) / k for k in range(1, 7)) * 0.33
    e = np.minimum(t / min(1.2, dur / 3), 1) * np.minimum((dur - t) / min(1.2, dur / 3), 1).clip(0)
    return (_lp(out, 1100, 2) * e * 0.06).astype(np.float32)


def sarangi(f, dur, seed=0, prev=None):
    """bowed, nasal: saw with growing vibrato, a slide in from the previous note, formant-ish band."""
    n = int(dur * SR); t = np.arange(n) / SR
    f0 = prev if prev else f * 0.97
    glide = f + (f0 - f) * np.exp(-t / 0.09)
    vib = 1 + 0.009 * np.sin(2 * np.pi * 5.6 * t) * np.minimum(t / 0.5, 1)
    ph = 2 * np.pi * np.cumsum(glide * vib) / SR
    x = sum(np.sin(k * ph) / k ** 1.1 for k in range(1, 16))
    x = _lp(_hp(x, 350), 2800, 2) + 0.4 * _lp(_hp(x, 900), 1600, 2)
    bow = _lp(_rng(seed).standard_normal(n), 3000) * 0.04
    e = np.minimum(t / 0.18, 1) * np.minimum((dur - t) / 0.35, 1).clip(0)
    return ((x * 0.22 + bow) * e).astype(np.float32)


def tabla(stroke, seed=0):
    """na (bright rim), tin (soft open), ge (bass, pitch bends up a little), ke (dry slap)."""
    r = _rng(seed)
    if stroke == "ge":
        n = int(0.5 * SR); t = np.arange(n) / SR
        f = 95 + 25 * (1 - np.exp(-t * 10))
        return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6) * 0.8).astype(np.float32)
    if stroke == "ke":
        n = int(0.08 * SR); t = np.arange(n) / SR
        return (_lp(r.standard_normal(n), 1800) * np.exp(-t * 80) * 0.5).astype(np.float32)
    n = int(0.6 * SR); t = np.arange(n) / SR
    f, dec, a = (560, 9, 0.6) if stroke == "na" else (470, 6, 0.4)
    x = sum(np.sin(2 * np.pi * f * k * t) * np.exp(-t * dec * k ** 0.5) / k for k in (1, 2, 3, 4))
    x = x + _hp(r.standard_normal(n), 3000) * np.exp(-t * 150) * 0.3
    return (x * a).astype(np.float32)


def kick():
    n = int(0.35 * SR); t = np.arange(n) / SR
    f = 48 + 70 * np.exp(-t * 30)
    return (np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 9)).astype(np.float32)


def hat(seed=0):
    n = int(0.05 * SR); t = np.arange(n) / SR
    return (_hp(_rng(seed).standard_normal(n), 7000, 4) * np.exp(-t * 90) * 0.35).astype(np.float32)


# ---------- drums ----------
TABLA = ["ge", None, "na", None, "tin", None, "na", "ke", "ge", None, "na", None, "tin", "ke", "na", None]


def _drums(dry, seconds, p, step):
    kind = p["drum"]
    if not kind:
        return
    if kind == "tabla":
        cache = {}
        i, t = 0, 16 * step       # come in after 1 bar
        while t < seconds - 0.3:
            s = TABLA[i % 16]
            if s:
                cache.setdefault((s, i % 3), tabla(s, i % 3))
                _put(dry, t, cache[(s, i % 3)], 0.22 if s != "ke" else 0.12, pan=0.15)
            t += step; i += 1
        return
    if kind == "lofi":
        k, hats = kick(), [hat(j) for j in range(4)]
        i, t = 0, 16 * step
        while t < seconds - 0.3:
            pos = i % 16
            if pos in (0, 7, 10):
                _put(dry, t, k, 0.32)
            if pos in (4, 12):
                _put(dry, t, tabla("na", pos), 0.14, pan=-0.1)   # tabla "na" where a snare would be
            if pos % 2 == 0:
                _put(dry, t + (0.02 if pos % 4 else 0), hats[pos % 4], 0.10 if pos % 4 else 0.16, pan=0.3)
            t += step; i += 1
        return
    if kind == "shaker":
        sh = [shaker(j) for j in range(4)]
        i, t = 0, 32 * step
        while t < seconds - 0.3:
            _put(dry, t, sh[i % 4], 0.10 if i % 2 else 0.06, pan=0.4)
            t += 2 * step; i += 1
        return
    d = era.DRUMS[kind]
    dh = [dhin(j, d["low"]) for j in range(3)]
    tt = [ta(j) for j in range(3)]
    sh = [shaker(j) for j in range(3)]
    i, t = 0, 16 * step
    g = d["g"] * 0.55
    while t < seconds - 0.3:
        pos = i % d["cycle"]
        if pos in d["dhin"]:
            _put(dry, t, dh[i % 3], 0.34 * g)
        if pos in d["ta"]:
            _put(dry, t, tt[i % 3], 0.22 * g, pan=0.2)
        if pos in d["ghost"]:
            _put(dry, t, tt[(i + 1) % 3], 0.08 * g, pan=-0.2)
        if d["shaker"] and i % (16 // d["shaker"] if d["shaker"] <= 16 else 1) == 0:
            _put(dry, t, sh[i % 3], 0.05 * g, pan=0.4)
        t += step; i += 1


# ---------- the bed ----------
def make(path, seconds, bed="dusk-piano"):
    p = BEDS[bed]
    seconds = float(seconds)
    total = int((seconds + 0.5) * SR)
    dry = np.zeros((total, 2), np.float32)
    wet = np.zeros((total, 2), np.float32)
    beat = 60 / p["bpm"]; bar = 4 * beat; step = beat / 4
    root = _hz(p["root"])
    clen = bar * p["bars"]

    def chord(t):
        return p["chords"][int(t // clen) % len(p["chords"])]

    def note(sm):
        return root * 2 ** (sm / 12)

    L = p["layers"]
    seed = int(hashlib.md5(bed.encode()).hexdigest()[:6], 16)
    r = _rng(seed)
    if "drone" in L:
        pat = [root * 0.749, root, root, root / 2]
        cache = {}
        t, i = 0.0, 0
        while t < seconds:
            f = pat[i % 4]
            cache.setdefault(f, tanpura(f / 2, 4.0, i))
            _put(wet, t, cache[f], 0.12, pan=(-0.5, 0.5, 0.2, -0.2)[i % 4])
            t += beat; i += 1
    if "pad" in L:
        t = 0.0
        while t < seconds:
            ch = chord(t)
            _put(wet, t, pad([note(s - 12) for s in ch], clen + 1.2, int(t)), 1.0)
            t += clen
    for kind in ("piano_low", "piano_block", "piano_arp"):
        if kind not in L:
            continue
        cache = {}
        t, k = 0.0, 0
        while t < seconds - 0.5:
            ch = chord(t)
            if kind == "piano_low":       # root then fifth, half notes, one octave down
                sm = ch[0] - 12 if k % 2 == 0 else ch[2] - 12
                cache.setdefault(sm, piano(note(sm), 3.0, sm + 30, 0.8))
                _put(wet, t, cache[sm], 0.55, pan=-0.1)
                if k % 4 == 1:            # a high answer note now and then
                    hs = p["scale"][int(r.integers(len(p["scale"])))] + 12
                    cache.setdefault(hs, piano(note(hs), 2.5, hs + 30))
                    _put(wet, t + beat, cache[hs], 0.22, pan=0.25)
                t += 2 * beat
            elif kind == "piano_block":   # soft chord on beat 1 and the "and" of 2
                for j, s in enumerate(ch):
                    cache.setdefault(s, piano(note(s), 2.2, s + 30, 0.7))
                    _put(wet, t + 0.012 * j, cache[s], 0.20, pan=-0.2 + 0.13 * j)
                t += beat * (1.5 if k % 2 == 0 else 2.5)
            else:                         # gentle 8th-note arpeggio
                order = (0, 1, 2, 3, 2, 1, 2, 3)
                s = ch[order[k % 8] % len(ch)] + (12 if k % 16 >= 8 else 0)
                cache.setdefault(s, piano(note(s), 1.8, s + 30))
                _put(wet, t, cache[s], 0.17 if k % 4 else 0.24, pan=0.3 * np.sin(k * 0.6))
                t += 2 * step
            k += 1
    for kind in ("santoor16", "santoor8"):
        if kind not in L:
            continue
        order = (0, 2, 1, 3, 2, 0, 3, 1)
        st = step if kind == "santoor16" else 2 * step
        notes = {}
        k, t = 0, (0.0 if kind == "santoor16" else 2 * bar)
        while t < seconds - 0.5:
            ch = chord(t)
            sm = ch[order[k % 8] % len(ch)] + 12 * (k % 16 >= 8)
            notes.setdefault(sm, santoor(note(sm), 1.3, sm + 50))
            g = (0.10 if k % 3 == 0 else 0.06) * (0.7 if kind == "santoor16" else 1.0)
            if kind == "santoor8" and "piano_block" in L and k % 4 == 3:
                g = 0     # sparse when the piano carries the chords
            _put(wet, t, notes[sm], g, pan=0.35 * np.sin(k * 0.7))
            t += st; k += 1
    if "ostinato" in L:
        seq = (0, 0, 2, 0, 1, 0, 2, 1); plk = {}
        k, t = 0, bar
        while t < seconds - 0.5:
            ch = chord(t); sm = ch[seq[k % 8] % len(ch)] - 12 - (12 if ch[seq[k % 8] % len(ch)] > 6 else 0)
            plk.setdefault(sm, pluck(note(sm), 0.8, sm + 90))
            _put(dry, t, plk[sm], 0.24 if k % 4 == 0 else 0.16, pan=-0.2)
            t += 2 * step; k += 1
    if "sarangi" in L:   # one slow phrase every 2 bars from the 2nd bar: 3 long notes, then rest
        t, prev = bar, None
        while t < seconds - 2.0:
            for j in range(3):
                sm = p["scale"][int(r.integers(len(p["scale"])))] + 12
                d = beat * (2 if j < 2 else 3)
                _put(wet, t, sarangi(note(sm), min(d + 0.2, seconds - t), seed + j, prev), 0.55, pan=0.1)
                prev = note(sm); t += d
            t += bar * 2 - 7 * beat
            prev = None
    if "flute" in L:     # short pentatonic answer phrases
        t = 2 * bar
        while t < seconds - 2.0:
            for j in range(4):
                sm = p["scale"][int(r.integers(len(p["scale"])))] + 12
                d = beat * (1 if j < 3 else 2)
                _put(wet, t, flute(note(sm), d * 0.95, 0.45), 1.0, pan=0.2)
                t += d
            t += 2 * bar - 5 * beat
    if "bansuri" in L:   # the real public-domain bansuri, tuned to the key, every 4 bars
        clips = bansuri_clips(p["root"])
        t, i = bar, 0
        while t < seconds - 2.5:
            _put(wet, t, clips[i % 2], 0.42, pan=0.15)
            t += 4 * bar; i += 1
    if "bowls" in L:
        bw = {}; k, t = 0, 0.0
        while t < seconds - 1.0:
            ch = chord(t); sm = (ch[0] if k % 2 == 0 else ch[2]) % 12
            bw.setdefault(sm, bowl_tone(note(sm) * 2, 4.0, sm))
            _put(wet, t, bw[sm], 0.30, pan=(-0.3, 0.3)[k % 2])
            t += 2 * beat; k += 1
    if "bowl" in L:      # one real bowl strike at the top
        _put(wet, 0.0, era._load("bowl1.wav")[: int(6 * SR)], 0.18)
    _drums(dry, seconds, p, step)

    mix = dry + reverb(wet, 2.6, seed % 97) * 0.55 + wet * 0.6
    mix = _hp(mix, 35)
    mix = mix[: int(seconds * SR)]
    f = int(0.4 * SR)
    mix[:f] *= np.linspace(0, 1, f)[:, None]
    rms = float(np.sqrt((mix ** 2).mean())) or 1.0
    mix *= 10 ** (-19 / 20) / rms
    peak = float(np.abs(mix).max())
    if peak > 0.89:
        mix = np.tanh(mix / 0.89 * 1.0) * 0.89 if peak > 1.2 else mix * (0.89 / peak)
    pcm = (np.clip(mix, -1, 1) * 32767).astype("<i2")
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    return path


# ---------- picking ----------
MOOD_OF = {"somber": "serious", "urgent": "serious", "serious": "serious", "dramatic": "serious",
           "calm": "neutral", "pulse": "neutral", "tech": "neutral",
           "hype": "upbeat", "folk": "upbeat", "upbeat": "upbeat"}
NO_UPBEAT = ("somber",)   # sad news never gets a bright bed


def history():
    """[(datetime, bed)] of past reels from state/posted.json, oldest first."""
    from . import config
    try:
        posted = json.loads(config.POSTED_FILE.read_text())
    except (OSError, ValueError):
        return []
    out = []
    for p in posted:
        if p.get("music_bed") and p.get("time"):
            try:
                out.append((datetime.fromisoformat(p["time"]).replace(tzinfo=None), p["music_bed"]))
            except ValueError:
                pass
    return out


def pick(post, stamp="", hist=None, now=None):
    """The bed for this reel. Mood from reel.mood (keywords + category). Rules, in order:
    never the bed used last; prefer beds of the story's mood not used in the last 3 days; then any
    bed not used in 3 days (never an upbeat bed for sad news); then the least recently used."""
    from .reel import mood as story_mood
    raw = story_mood(post)
    want = MOOD_OF.get(raw, "neutral")
    if raw == "folk" and post.get("category") not in ("Culture", "Religion"):
        want = "neutral"   # reel.mood calls all Diaspora news "folk"; only festivals and culture get bright beds
    hist = history() if hist is None else hist
    now = now or datetime.now(NPT).replace(tzinfo=None)   # posted.json times are Nepal time
    last = hist[-1][1] if hist else None
    recent = {b for t, b in hist if now - t < timedelta(days=3)}
    names = [b for b in BEDS if b != last]
    ok = [b for b in names if not (raw in NO_UPBEAT and BEDS[b]["mood"] == "upbeat")]
    for pool in ([b for b in ok if BEDS[b]["mood"] == want and b not in recent],
                 [b for b in ok if b not in recent and BEDS[b]["mood"] != "upbeat"] if want != "upbeat" else [],
                 [b for b in ok if b not in recent]):
        if pool:
            h = int(hashlib.md5(f"{stamp}{post.get('headline_en', '')}".encode()).hexdigest()[:8], 16)
            return pool[h % len(pool)]
    used = {b: t for t, b in hist}
    return min(ok, key=lambda b: used.get(b, datetime.min))
