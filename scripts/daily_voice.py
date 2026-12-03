"""Mac job: say today's 18:00 reel text in the owner's own voice and push vo/<stamp>.wav.

Started by launchd (~/Library/LaunchAgents/com.bishnu.news-voice.plist) before 17:00 Nepal time.
The 17:00 Actions run (`voiceprep`) writes state/pending.json with voice_for, voice_stamp and
voice_text. Every 2 minutes until 18:20 Nepal time this script pulls a separate clone
(~/nepal-news-ig-voice, so the working repo is never touched), and once that text is there it runs
Chatterbox TTS -> ChatterboxVC (voice/ref.wav, same as bot/explainer_voice.py), saves 16-bit mono
vo/<stamp>.wav, commits "voice: <stamp>" and pushes. The 18:00 run puts it on the reel; if the clip
is not there by 18:25 the reel goes out with music only.

Run with the TTS venv:  .venv-tts/bin/python scripts/daily_voice.py [--once]
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent          # main working repo (has voice/ref.wav)
REF = ROOT / "voice" / "ref.wav"
CLONE = Path(os.environ.get("NEWS_VOICE_CLONE", Path.home() / "nepal-news-ig-voice"))
NPT = timezone(timedelta(hours=5, minutes=45))
STOP = (18, 20)        # give up after this (the reel posts music-only from 18:25)
EVERY = 120            # seconds between pulls
GAP = 0.25             # silence between sentences


def log(*a):
    print(f"{datetime.now(NPT):%H:%M:%S} NPT", *a, flush=True)


def git(*args, check=True):
    return subprocess.run(["git", "-C", str(CLONE), *args], check=check, capture_output=True, text=True)


def sync():
    """Make the clone match GitHub main exactly (it holds no work of its own)."""
    git("fetch", "-q", "origin", "main")
    git("reset", "-q", "--hard", "origin/main")


def job():
    """Today's voice job from pending.json, or None."""
    p = CLONE / "state" / "pending.json"
    try:
        post = json.loads(p.read_text())
    except (OSError, ValueError):
        return None
    if post.get("voice_for") != datetime.now(NPT).strftime("%Y-%m-%d") or post.get("voiced"):
        return None
    if not (post.get("voice_stamp") and post.get("voice_text")):
        return None
    return post["voice_stamp"], post["voice_text"]


class Voice:
    def __init__(self):
        import torchaudio as ta
        from chatterbox.tts import ChatterboxTTS
        from chatterbox.vc import ChatterboxVC
        t = time.time()
        self.ta = ta
        self.tts = ChatterboxTTS.from_pretrained(device="cpu")
        self.vc = ChatterboxVC.from_pretrained(device="cpu")
        log(f"models loaded in {time.time() - t:.0f}s")

    def say(self, text, out):
        import torch
        t = time.time()
        parts = [s.strip() for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]
        gap = torch.zeros(1, int(GAP * self.tts.sr))
        waves = []
        for s in parts:
            waves += [self.tts.generate(s, exaggeration=0.7, cfg_weight=0.3, temperature=0.8), gap]
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp) / "base.wav"
            self.ta.save(str(base), torch.cat(waves[:-1], dim=1), self.tts.sr)
            o = self.vc.generate(str(base), target_voice_path=str(REF))
        if o.dim() == 1:
            o = o.unsqueeze(0)
        o = o.mean(dim=0, keepdim=True).clamp(-1, 1)          # mono
        self.ta.save(str(out), o, self.vc.sr, encoding="PCM_S", bits_per_sample=16)
        log(f"voice made in {time.time() - t:.0f}s, {o.shape[1] / self.vc.sr:.1f}s long")


def push(wav, stamp):
    for attempt in range(4):
        sync()
        dest = CLONE / "vo" / f"{stamp}.wav"
        if dest.exists():
            return True
        dest.parent.mkdir(exist_ok=True)
        shutil.copy(wav, dest)
        git("add", f"vo/{stamp}.wav")
        git("commit", "-q", "-m", f"voice: {stamp}")
        r = git("push", "-q", "origin", "HEAD:main", check=False)
        if r.returncode == 0:
            log(f"pushed vo/{stamp}.wav")
            return True
        log(f"push failed (try {attempt + 1}): {r.stderr.strip()[-200:]}")
        time.sleep(10)
    return False


def main(once=False):
    if not REF.exists():
        log(f"missing {REF}")
        return 1
    voice = None
    made = {}
    while True:
        now = datetime.now(NPT)
        if (now.hour, now.minute) >= STOP:
            log("past 18:20 Nepal time, stopping")
            return 0
        try:
            sync()
            j = job()
            if j:
                stamp, text = j
                if (CLONE / "vo" / f"{stamp}.wav").exists():
                    log(f"vo/{stamp}.wav is already on GitHub")
                    return 0
                if stamp not in made:
                    voice = voice or Voice()
                    log(f"saying: {text}")
                    tmp = Path(tempfile.mkdtemp()) / f"{stamp}.wav"
                    voice.say(text, tmp)
                    made[stamp] = tmp
                if push(made[stamp], stamp):
                    return 0
            else:
                log("no voice job yet")
                if voice is None and now.hour >= 17:   # load early, so the clip is quick once the text comes
                    voice = Voice()
        except Exception as e:
            log(f"error: {e}")
        if once:
            return 0
        time.sleep(EVERY)


if __name__ == "__main__":
    sys.exit(main(once="--once" in sys.argv))
