"""Voice-over for an explainer script, in the owner's own voice (variant D, picked 3 Dec 2026).

Run with the TTS venv:  .venv-tts/bin/python -m bot.explainer_voice bot/explainers/migration.json
Chatterbox TTS prompted with voice/ref_long.wav (calm: exaggeration 0.35, cfg 0.4), no VC.
Scored 0.90 vs 0.73 for the old stock-voice + VC method (drafts/voice-test/).
One wav per sentence in drafts/<slug>/voice/, plus timing.json (scene, sentence, seconds).
Clips already made are reused, so a rerun only redoes what changed.
"""
import json
import re
import sys
import time
from pathlib import Path

import torchaudio as ta

ROOT = Path(__file__).resolve().parent.parent
REF = ROOT / "voice" / "ref_long.wav"
VOICE = "D"   # bump to re-voice cached clips
GEN = dict(exaggeration=0.35, cfg_weight=0.4, temperature=0.8)


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]


def main(script_path):
    script = json.loads(Path(script_path).read_text())
    out = ROOT / "drafts" / script["slug"] / "voice"
    out.mkdir(parents=True, exist_ok=True)
    from chatterbox.tts import ChatterboxTTS
    tts = None
    timing, t0 = [], time.time()
    for si, scene in enumerate(script["scenes"]):
        for ji, line in enumerate(sentences(scene["say"])):
            name = f"s{si:02d}_{ji:02d}"
            wav, txt = out / f"{name}.wav", out / f"{name}.txt"
            if not (wav.exists() and txt.exists() and txt.read_text() == f"{VOICE}|{line}"):
                if tts is None:
                    tts = ChatterboxTTS.from_pretrained(device="cpu")
                w = tts.generate(line, audio_prompt_path=str(REF), **GEN)
                ta.save(str(wav), w, tts.sr)
                txt.write_text(f"{VOICE}|{line}")
                print(name, "%.0fs" % (time.time() - t0), line, flush=True)
            info = ta.info(str(wav))
            timing.append({"scene": si, "file": wav.name, "text": line,
                           "seconds": info.num_frames / info.sample_rate})
    (out / "timing.json").write_text(json.dumps(timing, indent=1))
    print("done", len(timing), "clips", "%.0fs" % (time.time() - t0))


if __name__ == "__main__":
    main(sys.argv[1])
