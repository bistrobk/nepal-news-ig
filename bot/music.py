"""Short background tracks made from scratch (no copyright, so Instagram never mutes them).

make(path, seconds, mood, hits)  writes a mono 16-bit WAV.
mood: urgent | serious | upbeat | calm | somber | dramatic | hype | tech | folk | pulse
hits: times in seconds for scene changes; each gets a whoosh, the first one an impact.
big: (pulse only) times of chapter cards; each gets a riser, a drum break and a low boom.

Standard library only. ffmpeg resamples it when the video is muxed.
"""
import array
import math
import random
import wave

SR = 22050
TAU = 2 * math.pi
N = 2048

# (bpm, chords as semitones from A2=110 Hz, drums, arp)
MOODS = {
    "urgent": (124, [[5, 8, 12], [1, 5, 8], [-2, 1, 5], [0, 4, 7]], "drive", False),   # Dm Bb Gm A
    "serious": (90, [[0, 3, 7], [-4, 0, 3], [3, 7, 10], [-2, 2, 5]], "lofi", False),  # Am F C G
    "upbeat": (116, [[-2, 2, 5], [5, 9, 12], [7, 10, 14], [3, 7, 10]], "four", True),  # G D Em C
    "calm": (80, [[6, 10, 13, 17], [3, 6, 10, 13], [-1, 3, 6, 10], [1, 5, 8, 12]], "soft", True),
    "somber": (66, [[3, 6, 10], [-1, 3, 6], [6, 10, 13], [1, 5, 8]], None, False),   # Cm Ab Eb Bb
    "dramatic": (76, [[0, 3, 7], [-4, 0, 3], [5, 8, 12], [-5, -1, 2]], "epic", False),  # Am F Dm E
    # trendier beats for slideshow Reels
    "hype": (140, [[0, 3, 7], [-4, 0, 3], [-7, -3, 0], [-5, -1, 2]], "trap", True),    # Am F Dm E, trap 808
    "tech": (112, [[0, 3, 7], [-4, 0, 3], [3, 7, 10], [-2, 2, 5]], "synth", True),     # Am F C G, synthwave
    "folk": (100, [[0, 4, 7], [5, 9, 12], [7, 11, 14], [0, 4, 7]], "folk", True),      # A D E A, madal groove
    # documentary pulse for motion-graphics explainers: 16th pluck, ticking hats, soft hits on cuts
    "pulse": (100, [[5, 8, 12, 15], [1, 5, 8, 12], [-4, 0, 3, 7], [3, 7, 10, 14]], "pulse", True),  # Dm7 Bbmaj7 Fmaj7 C
}
PENTA = (0, 2, 4, 7, 9, 12, 14, 16)   # major pentatonic, for the folk pluck


def _table(harmonics):
    t = [sum(a * math.sin(TAU * k * i / N) for k, a in harmonics) for i in range(N)]
    peak = max(abs(v) for v in t)
    return [v / peak for v in t]


SAW = _table([(k, 1 / k) for k in range(1, 9)])
SOFT = _table([(1, 1), (2, .35), (3, .15), (4, .06)])
SINE = _table([(1, 1)])


def hz(semi):
    return 110 * 2 ** (semi / 12)


def _osc(buf, start, length, f, table, amp, attack, release, decay=None):
    """Add one note to buf. decay: per-second exponential fall (plucks), else flat sustain."""
    step = f * N / SR
    ph = random.random() * N
    a_n, r_n = max(1, int(attack * SR)), max(1, int(release * SR))
    k = math.exp(-decay / SR) if decay else 1.0
    g = 1.0
    end = min(len(buf), start + length)
    for i in range(max(0, start), end):
        j = i - start
        env = min(1.0, j / a_n, (length - j) / r_n) * g
        buf[i] += table[int(ph) % N] * amp * env
        ph += step
        g *= k


def _kick(amp=1.0):
    out, ph = [], 0.0
    for i in range(int(.28 * SR)):
        t = i / SR
        f = 45 + 95 * math.exp(-t * 28)
        ph += TAU * f / SR
        out.append(math.sin(ph) * math.exp(-t * 11) * amp)
    return out


def _808(buf, start, length, f):
    """Trap 808: sine that drops from 2x into f, then rings."""
    ph = 0.0
    end = min(len(buf), start + length)
    rel = int(.05 * SR)
    for i in range(max(0, start), end):
        j = i - start
        t = j / SR
        ph += TAU * f * (1 + 1.0 * math.exp(-t * 40)) / SR
        env = min(1.0, j / 30, (length - j) / rel) * (0.55 + 0.45 * math.exp(-t * 2))
        buf[i] += math.tanh(2.2 * math.sin(ph)) * .32 * env


def _tom(amp=1.0, f0=70, length=.6):
    """Low drum: pitched sine that bends down, with a soft noise skin hit."""
    out, ph = [], 0.0
    for i in range(int(length * SR)):
        t = i / SR
        f = f0 * (1 + .6 * math.exp(-t * 18))
        ph += TAU * f / SR
        skin = random.uniform(-1, 1) * math.exp(-t * 60) * .25
        out.append((math.sin(ph) * math.exp(-t * 5.5) + skin) * amp)
    return out


def _noise(seconds, decay, hp=True, amp=1.0, lp=0.0):
    out, prev, low = [], 0.0, 0.0
    for i in range(int(seconds * SR)):
        x = random.uniform(-1, 1)
        y = x - prev if hp else x
        prev = x
        if lp:
            low += lp * (y - low)
            y = low
        out.append(y * math.exp(-i / SR * decay) * amp)
    return out


def _add(buf, start, sample):
    for j, v in enumerate(sample):
        i = start + j
        if 0 <= i < len(buf):
            buf[i] += v


def _whoosh(seconds=.7):
    """Filtered noise that rises and stops at the cut (reversed swell)."""
    n = int(seconds * SR)
    out, low = [], 0.0
    for i in range(n):
        p = i / n
        low += (0.02 + 0.25 * p) * (random.uniform(-1, 1) - low)
        out.append(low * p ** 2 * 1.6)
    return out


def _lowpass(buf, alpha):
    y = 0.0
    for i, v in enumerate(buf):
        y += alpha * (v - y)
        buf[i] = y


def make(path, seconds, mood="serious", hits=(), big=()):
    random.seed(7)
    bpm, chords, drums, arp = MOODS.get(mood, MOODS["serious"])
    total = int(seconds * SR)
    beat = 60 / bpm
    bar = int(4 * beat * SR)
    pad = [0.0] * total
    music = [0.0] * total
    duck = [1.0] * total

    # pad: two detuned saws per note, one chord per bar, low-passed later
    for b, start in enumerate(range(0, total, bar)):
        for s in chords[b % len(chords)]:
            for det in (-0.08, 0.08):
                _osc(pad, start, bar + int(.15 * SR), hz(s + 12 + det), SAW, .07, .35, .5)
        root = chords[b % len(chords)][0]
        if drums == "epic":  # low 8th-note ostinato, accent on the beat, plus a held sub
            for k in range(8):
                _osc(music, start + int(k * beat / 2 * SR), int(beat / 2 * SR * .8), hz(root - 12),
                     SAW if k % 2 == 0 else SOFT, .16 if k % 2 == 0 else .10, .004, .06)
            _osc(music, start, bar, hz(root - 24), SINE, .30, .2, .5)
            top = chords[b % len(chords)][-1] + 24  # slow high string line
            for det in (-0.06, 0.06):
                _osc(pad, start, bar + int(.15 * SR), hz(top + det), SAW, .035, .8, .6)
        elif drums == "trap":  # 808: long sine with a pitch drop, hits on 1 and the 'and' of 2
            for pos, ln in ((0, 1.5), (1.5, 1.0), (3, .75)):
                _808(music, start + int(pos * beat * SR), int(ln * beat * SR), hz(root - 24))
        elif drums == "synth":  # octave-bouncing 8ths
            for k in range(8):
                _osc(music, start + int(k * beat / 2 * SR), int(beat / 2 * SR * .8),
                     hz(root - 12 + (12 if k % 2 else 0)), SAW, .14, .004, .05)
        elif drums == "pulse":  # muted 8th bass, accent on the beat, plus a soft sub
            for k in range(8):
                _osc(music, start + int(k * beat / 2 * SR), int(beat / 2 * SR * .55), hz(root - 12),
                     SOFT, .22 if k % 2 == 0 else .13, .004, .04)
            _osc(music, start, bar, hz(root - 24), SINE, .12, .3, .5)
        elif drums == "drive":  # pulsing 8th-note bass
            for k in range(8):
                _osc(music, start + int(k * beat / 2 * SR), int(beat / 2 * SR * .9), hz(root - 12),
                     SOFT, .30, .005, .05)
        else:
            _osc(music, start, bar, hz(root - 12), SOFT, .26 if drums else .18, .05, .4)
        if arp and drums == "folk":  # bright pentatonic pluck, like a sarangi/flute riff
            for k in range(8):
                n = root + 24 + PENTA[(k * 3 + b * 2) % len(PENTA)]
                _osc(music, start + int(k * beat / 2 * SR), int(beat * SR), hz(n), SOFT,
                     .10, .002, .1, decay=12)
        elif arp and drums == "trap":  # sparse bell melody, quarter notes
            notes = chords[b % len(chords)]
            for k in (0, 1, 2, 3):
                _osc(music, start + int(k * beat * SR), int(beat * SR), hz(notes[k % len(notes)] + 36),
                     SINE, .07, .002, .2, decay=6)
        elif arp and drums == "pulse":  # 16th pluck that walks the chord, accents every 3rd note
            notes = chords[b % len(chords)]
            order = (0, 2, 1, 3, 2, 0, 3, 1)
            for k in range(16):
                n = notes[order[k % 8] % len(notes)] + 24 + (12 if k % 8 == 7 else 0)
                _osc(music, start + int(k * beat / 4 * SR), int(beat / 2 * SR), hz(n), SOFT,
                     .075 if k % 3 == 0 else .045, .002, .06, decay=14)
        elif arp:  # 8th-note arpeggio pluck, up an octave
            notes = chords[b % len(chords)]
            for k in range(8):
                n = notes[k % len(notes)] + 24 + (12 if k in (3, 7) else 0)
                _osc(music, start + int(k * beat / 2 * SR), int(beat * SR), hz(n), SOFT,
                     .09, .003, .1, decay=9)
        if not drums:  # somber: slow piano-like notes instead of drums
            for k, n in enumerate(chords[b % len(chords)]):
                _osc(music, start + int(k * beat * SR), int(beat * 2 * SR), hz(n + 24), SOFT,
                     .11, .004, .2, decay=3)
    _lowpass(pad, 0.10 if mood in ("calm", "somber") else 0.16)

    # drums
    kick, hat = _kick(.9), _noise(.04, 90, amp=.25)
    tom, boom, tom_lo = _tom(.8), _tom(1.0, 55), _tom(.5, 80)
    snare = _noise(.18, 22, hp=False, amp=.32, lp=.5)
    clap = [a + b for a, b in zip(_noise(.2, 18, amp=.30), _noise(.2, 30, hp=False, amp=.15, lp=.6))]
    open_hat = _noise(.16, 20, amp=.18)
    dha, tin = _tom(.55, 95, .45), _tom(.35, 190, .22)
    nbeats = int(seconds / beat) + 1
    if drums == "pulse":
        p_kick, p_tick = _kick(.75), _noise(.025, 140, amp=.16)
        p_rim = [a + b for a, b in zip(_noise(.09, 45, amp=.20), _tom(.25, 330, .09))]
        quiet = [False] * nbeats  # one-beat drum break before each chapter card
        for t in big:
            q = int(t / beat) - 1
            if 0 <= q < nbeats:
                quiet[q] = True
    for k in range(nbeats):
        t0 = int(k * beat * SR)
        if drums is None:
            continue
        if drums == "epic":  # taiko-like toms: boom on 1, rolling hits into bar 2 and 4
            pat = k % 8
            if pat in (0, 4):
                _add(music, t0, boom)
            if pat in (6, 7):
                for h in (0, .5):
                    _add(music, t0 + int(h * beat * SR), tom if pat == 7 or h else tom_lo)
            if pat in (2, 6) and k % 16 >= 8:
                _add(music, t0, [v * .7 for v in snare])
        if drums == "trap":
            if k % 4 == 2:
                _add(music, t0, clap)
            roll = k % 8 == 7
            for h in ((0, 1 / 6, 2 / 6, .5, 4 / 6, 5 / 6) if roll else (0, .25, .5, .75)):
                _add(music, t0 + int(h * beat * SR), [v * (.8 if h else 1.0) for v in hat])
        if drums == "synth":
            _add(music, t0 + int(.5 * beat * SR), open_hat)
        if drums == "pulse":
            if quiet[k] or k < 4:  # first bar: no drums, the music breathes in
                continue
            for h, a in ((0, .6), (.25, .35), (.5, 1.0), (.75, .45)):  # ticking 16th hats
                _add(music, t0 + int(h * beat * SR), [v * a for v in p_tick])
            if k % 2 == 1:
                _add(music, t0, p_rim)
            hits_k = (0,) if k % 4 == 0 else ((.5,) if k % 4 == 2 else ())
            for h in hits_k:  # kick on 1 and the 'and' of 3
                s0 = t0 + int(h * beat * SR)
                _add(music, s0, p_kick)
                for j in range(int(.2 * SR)):
                    if s0 + j < total:
                        duck[s0 + j] = min(duck[s0 + j], .45 + .55 * j / (.2 * SR))
            continue
        if drums == "folk":  # madal: dha . tin tin | dha . tin tin(soft), in 8ths
            for h, slot in ((0, 2 * k % 8), (.5, (2 * k + 1) % 8)):
                hit = {0: dha, 2: tin, 3: tin, 4: dha, 6: tin, 7: [v * .5 for v in tin]}.get(slot)
                if hit:
                    _add(music, t0 + int(h * beat * SR), hit)
        on_kick = {"drive": True, "four": True, "lofi": k % 4 in (0, 2) or k % 8 == 7,
                   "soft": k % 4 == 0, "epic": k % 8 in (0, 4), "trap": k % 4 == 0,
                   "synth": True, "folk": k % 4 == 0}[drums]
        if on_kick:
            _add(music, t0, kick)
            for j in range(int(.22 * SR)):  # sidechain the pad under each kick
                if t0 + j < total:
                    duck[t0 + j] = min(duck[t0 + j], .35 + .65 * j / (.22 * SR))
        if drums in ("lofi", "four", "drive") and k % 2 == 1:
            _add(music, t0, snare)
        if drums == "synth" and k % 2 == 1:
            _add(music, t0, clap)
        if drums in ("lofi", "four", "drive"):
            for h in (0, .5):
                _add(music, t0 + int(h * beat * SR), hat if h else [v * .5 for v in hat])

    # sound design synced to the cuts
    sfx = [0.0] * total
    epic = drums == "epic"
    if drums == "pulse":  # short air on every cut, a low tick under it; bigger on chapter cards
        for t in hits:
            w = _whoosh(.32)
            _add(sfx, int(t * SR) - len(w), [v * .30 for v in w])
            _add(sfx, int(t * SR), [v * .35 for v in _tom(1.0, 120, .12)])
        for t in big:
            w = _whoosh(1.4)
            _add(sfx, int(t * SR) - len(w), [v * .55 for v in w])
            _add(sfx, int(t * SR), _tom(1.0, 46, 1.4))
            _add(sfx, int(t * SR), _noise(1.0, 4, hp=False, amp=.12, lp=.05))
        hits = ()
    for n, t in enumerate(hits):
        w = _whoosh(1.2 if epic else .7)
        _add(sfx, int(t * SR) - len(w), [v * (.6 if epic else .45) for v in w])
        if epic:  # boom + rumble on every cut
            _add(sfx, int(t * SR), _tom(1.1, 42, 1.2))
            _add(sfx, int(t * SR), _noise(.9, 4, hp=False, amp=.14, lp=.04))
        elif n == 0:
            _add(sfx, int(t * SR), [v * 1.1 for v in _kick()])
            _add(sfx, int(t * SR), _noise(.5, 6, hp=False, amp=.18, lp=.08))

    fade_in, fade_out = int(.25 * SR), int(1.2 * SR)
    mix = []
    for i in range(total):
        v = pad[i] * duck[i] + music[i] + sfx[i]
        v *= min(1.0, i / fade_in, (total - i) / fade_out)
        mix.append(v)
    peak = max(1e-9, max(abs(v) for v in mix))
    gain = 0.89 / peak
    data = array.array("h", (int(math.tanh(v * gain * 1.2) / math.tanh(1.2) * 32000) for v in mix))
    with wave.open(str(path), "wb") as f:
        f.setnchannels(1)
        f.setsampwidth(2)
        f.setframerate(SR)
        f.writeframes(data.tobytes())
    return path
