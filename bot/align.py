"""Word timings for each voice clip, by forced alignment (we know the text, so no guessing).

    .venv-tts/bin/python -m bot.align drafts/<slug>/voice

Reads timing.json, writes words.json: {file: [[word, start_s, end_s], ...]}.
Clips already aligned with the same text are kept. bot.explainer uses words.json
to time captions and photo changes; without it, it falls back to estimates.
"""
import json
import re
import sys
from pathlib import Path

import numpy as np
import soundfile as sf


def _load(path):
    x, sr = sf.read(str(path), dtype="float32", always_2d=True)
    return np.ascontiguousarray(x.mean(1)), sr


def words_of(text):
    """Words as shown in captions, plus the letters the model can match."""
    out = []
    for w in text.split():
        key = re.sub(r"[^A-Z']", "", w.upper())
        out.append((w, key))
    return out


class Aligner:
    def __init__(self):
        import torch
        import torchaudio
        self.torch, self.ta = torch, torchaudio
        b = torchaudio.pipelines.WAV2VEC2_ASR_BASE_960H
        self.model = b.get_model().eval()
        self.sr = b.sample_rate
        self.idx = {c: i for i, c in enumerate(b.get_labels())}  # 0 = blank, '|' = word gap

    def __call__(self, wav, text):
        torch, F = self.torch, self.ta.functional
        x, sr = _load(wav)
        x = torch.from_numpy(x)[None]
        if sr != self.sr:
            x = F.resample(x, sr, self.sr)
        with torch.inference_mode():
            em, _ = self.model(x)
        em = torch.log_softmax(em, -1)
        ws = words_of(text)
        spoken = [(i, k) for i, (_, k) in enumerate(ws) if k]
        tokens = []
        for j, (_, k) in enumerate(spoken):
            if j:
                tokens.append(self.idx["|"])
            tokens += [self.idx[c] for c in k]
        sec = x.shape[1] / self.sr / em.shape[1]
        if not tokens or em.shape[1] < len(tokens):
            return None
        al, _ = F.forced_align(em, torch.tensor([tokens], dtype=torch.int32), blank=0)
        al = al[0].tolist()
        # walk frames: each non-blank, non-repeat frame starts the next token
        spans, ti, prev = [], 0, 0
        for f, tok in enumerate(al):
            if tok != 0 and tok != prev:
                spans.append((ti, f))
                ti += 1
            prev = tok
        starts, ends, wi, first = {}, {}, 0, True
        for ti, f in spans:
            tok = tokens[ti]
            if tok == self.idx["|"]:
                wi += 1
                first = True
                continue
            if first:
                starts[wi] = f
                first = False
            ends[wi] = f + 1
        out, times = [], {}
        for j, (i, _) in enumerate(spoken):
            if j in starts:
                times[i] = (starts[j] * sec, ends[j] * sec)
        # words with no letters (e.g. a lone dash) borrow the next word's start
        last = 0.0
        for i, (w, _) in enumerate(ws):
            a, b = times.get(i, (last, last))
            out.append([w, round(a, 3), round(b, 3)])
            last = b
        return out


def run(voice_dir):
    voice_dir = Path(voice_dir)
    clips = json.loads((voice_dir / "timing.json").read_text())
    path = voice_dir / "words.json"
    have = json.loads(path.read_text()) if path.exists() else {}
    al = None
    out = {}
    for c in clips:
        old = have.get(c["file"])
        if old and " ".join(w for w, *_ in old) == " ".join(c["text"].split()):
            out[c["file"]] = old
            continue
        al = al or Aligner()
        r = al(voice_dir / c["file"], c["text"])
        if r:
            out[c["file"]] = r
            print(f"{c['file']}: " + " ".join(f"{w}@{a:.2f}" for w, a, _ in r))
    path.write_text(json.dumps(out, indent=1))
    return out


if __name__ == "__main__":
    run(sys.argv[1])
