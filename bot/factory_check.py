"""Measured checks for a rendered explainer (used by the episode factory and by the editor).

    scripts/tts-python -m bot.factory_check drafts/<slug>/<slug>.mp4

Prints JSON: duration, loudness (integrated LUFS, true peak), the longest gaps between frame changes
(rubric item 2, scene > 0.003), cuts in 0-5 s and 0-30 s (items 1 and 13, scene > 0.3) and the silence
at the end (item 10). These are measurements, not a score; the editor still scores the rest by eye.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

import imageio_ffmpeg

FF = imageio_ffmpeg.get_ffmpeg_exe()


def _run(args):
    return subprocess.run([FF, "-hide_banner", *args], capture_output=True, text=True).stderr


def duration(mp4):
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", _run(["-i", str(mp4)]))
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


def loudness(mp4):
    err = _run(["-i", str(mp4), "-af", "ebur128=peak=true", "-f", "null", "-"])
    tail = err[err.rfind("Summary:"):]
    i = re.search(r"I:\s+(-?[\d.]+) LUFS", tail)
    tp = re.search(r"Peak:\s+(-?[\d.]+) dBFS", tail)
    return (float(i[1]) if i else None), (float(tp[1]) if tp else None)


def changes(mp4, thresh):
    err = _run(["-i", str(mp4), "-vf", f"select='gt(scene,{thresh})',showinfo", "-f", "null", "-"])
    return [float(x) for x in re.findall(r"pts_time:([\d.]+)", err)]


def tail_silence(mp4, dur):
    err = _run(["-i", str(mp4), "-af", "silencedetect=n=-45dB:d=0.1", "-f", "null", "-"])
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    if starts and (len(ends) < len(starts) or ends[-1] >= dur - 0.05):
        return round(dur - starts[-1], 2)
    return 0.0


def check(mp4):
    mp4 = Path(mp4)
    dur = duration(mp4)
    lufs, tp = loudness(mp4)
    ch = [0.0] + changes(mp4, 0.003) + [dur]
    gaps = sorted(((round(b - a, 2), round(a, 2)) for a, b in zip(ch, ch[1:])), reverse=True)
    cuts = changes(mp4, 0.3)
    return {
        "file": str(mp4), "duration": round(dur, 2), "lufs": lufs, "true_peak": tp,
        "max_hold": gaps[0][0] if gaps else dur, "holds_over_2s": [g for g in gaps if g[0] > 2.0],
        "cuts_0_5": sum(t < 5 for t in cuts), "cuts_0_30": sum(t < 30 for t in cuts),
        "tail_silence": tail_silence(mp4, dur),
    }


if __name__ == "__main__":
    print(json.dumps(check(sys.argv[1]), indent=1))
