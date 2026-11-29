"""Voice-over for an explainer script, in the owner's own voice (variant A).

Run with the TTS venv:  .venv-tts/bin/python -m bot.explainer_voice bot/explainers/migration.json
Stock Chatterbox voice (clear, neutral accent) -> ChatterboxVC into voice/ref.wav.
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
REF = ROOT / "voice" / "ref.wav"


def sentences(text):
    return [s.strip() for s in re.split(r"(?<=[.?!])\s+", text) if s.strip()]


def main(script_path):
    script = json.loads(Path(script_path).read_text())
    out = ROOT / "drafts" / script["slug"] / "voice"
    out.mkdir(parents=True, exist_ok=True)
    from chatterbox.tts import ChatterboxTTS
    from chatterbox.vc import ChatterboxVC
    tts = vc = None
    timing, t0 = [], time.time()
    for si, scene in enumerate(script["scenes"]):
        for ji, line in enumerate(sentences(scene["say"])):
            name = f"s{si:02d}_{ji:02d}"
            wav, txt = out / f"{name}.wav", out / f"{name}.txt"
            if not (wav.exists() and txt.exists() and txt.read_text() == line):
                if tts is None:
                    tts = ChatterboxTTS.from_pretrained(device="cpu")
                    vc = ChatterboxVC.from_pretrained(device="cpu")
                base = out / f"{name}_base.wav"
                w = tts.generate(line, exaggeration=0.7, cfg_weight=0.3, temperature=0.8)
                ta.save(str(base), w, tts.sr)
                o = vc.generate(str(base), target_voice_path=str(REF))
                ta.save(str(wav), o, vc.sr)
                base.unlink()
                txt.write_text(line)
                print(name, "%.0fs" % (time.time() - t0), line, flush=True)
            info = ta.info(str(wav))
            timing.append({"scene": si, "file": wav.name, "text": line,
                           "seconds": info.num_frames / info.sample_rate})
    (out / "timing.json").write_text(json.dumps(timing, indent=1))
    print("done", len(timing), "clips", "%.0fs" % (time.time() - t0))


if __name__ == "__main__":
    main(sys.argv[1])
