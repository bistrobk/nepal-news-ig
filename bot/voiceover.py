"""Put the owner's voice clip (vo/<stamp>.wav, made on the Mac) on a finished news reel.

The music is rebuilt at the same length and ducked under the voice. The picture is copied
as it is (-c:v copy). A voice that is too long is sped up (atempo, at most 1.2x); if it is
still too long the last frame is held so no words are cut (only then is the video re-encoded).
Any failure returns None and the reel keeps its music-only audio.
"""
import subprocess
import tempfile
from pathlib import Path

from . import config

VO = config.ROOT / "vo"
LEAD = 0.4          # seconds of music before the voice starts
TAIL = 0.6          # seconds of music after the voice ends
MAX_TEMPO = 1.2


def _secs(ff, path):
    out = subprocess.run([ff, "-hide_banner", "-i", str(path)], capture_output=True, text=True).stderr
    for line in out.splitlines():
        if "Duration:" in line:
            h, m, s = line.split("Duration:")[1].split(",")[0].strip().split(":")
            return int(h) * 3600 + int(m) * 60 + float(s)
    raise RuntimeError(f"no duration for {path}")


def sentence_bounds(ff, voice, n):
    """Split points (s) between the n sentences of a voice clip: the middles of its n-1 longest
    pauses (scripts/daily_voice.py puts a 0.25 s gap between sentences). None if not found."""
    import re
    if n <= 1:
        return []
    err = subprocess.run([ff, "-hide_banner", "-i", str(voice), "-af", "silencedetect=noise=-38dB:d=0.15",
                          "-f", "null", "-"], capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", err)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", err)]
    gaps = [(e - s, (s + e) / 2) for s, e in zip(starts, ends) if s > 0.3]
    if len(gaps) < n - 1:
        return None
    return sorted(m for _, m in sorted(gaps, reverse=True)[:n - 1])


def remux(video, voice, out, mood="serious", max_tempo=MAX_TEMPO, cues=None, cuts=None, bed=None):
    """video + voice wav -> out (mp4). Returns out, or None on failure.
    cues: start second of each sentence on the video (v2 calm reel: the "For you" sentence starts
    on the "For you" slide). The clip is split at its pauses; a sentence never starts before the one
    before it ends. cuts: slide-change seconds, so the soft cut sounds stay under the new music."""
    import imageio_ffmpeg
    from . import music
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    try:
        seconds = round(_secs(ff, video), 2)
        said = _secs(ff, voice)
        room = seconds - LEAD - TAIL
        bounds = sentence_bounds(ff, voice, len(cues)) if cues and len(cues) > 1 else None
        if bounds:   # place each sentence on its cue, at normal speed
            tempo, edges, places, end = 1.0, [0.0, *bounds, said], [], 0.0
            for i, c in enumerate(cues):
                at = max(float(c), end + (0.15 if i else 0.0))
                places.append(at)
                end = at + edges[i + 1] - edges[i]
            spoken_end = end
        else:
            tempo = min(max_tempo, max(1.0, said / room)) if room > 0 else max_tempo
            spoken_end = LEAD + said / tempo
        total = max(seconds, round(spoken_end + TAIL, 2))
        hold = round(total - seconds, 2)
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "music.wav"
            if bed:   # the same bed the 17:00 render picked (bot/beds.py)
                from . import beds
                beds.make(wav, total, bed)
            else:
                music.make(wav, total, mood, hits=())
            extra_in, fx = [], ""
            if cuts:
                from .render import sfx_wav
                extra_in = ["-i", str(sfx_wav(Path(tmp) / "sfx.wav", total, cuts))]
                fx = "[3:a]aresample=44100,aformat=channel_layouts=stereo[fx];[mu][fx]amix=inputs=2:duration=first:normalize=0,"
            if bounds:
                parts = []
                for i, at in enumerate(places):
                    d = int(at * 1000)
                    parts.append(f"[vs{i}]atrim=start={edges[i]:.3f}:end={edges[i + 1]:.3f},asetpts=PTS-STARTPTS,"
                                 f"adelay={d}|{d}[vp{i}]")
                split = f"[2:a]aformat=channel_layouts=stereo,aresample=44100,asplit={len(places)}" + \
                    "".join(f"[vs{i}]" for i in range(len(places)))
                voice_chain = (split + ";" + ";".join(parts) + ";" + "".join(f"[vp{i}]" for i in range(len(places)))
                               + f"amix=inputs={len(places)}:duration=longest:normalize=0,"
                               f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100,apad,asplit=2[v][sc];")
            else:
                d = int(LEAD * 1000)
                voice_chain = (f"[2:a]aformat=channel_layouts=stereo,"
                               f"{f'atempo={tempo:.3f},' if tempo > 1.0 else ''}"
                               f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100,"
                               f"adelay={d}|{d},apad,asplit=2[v][sc];")
            music_chain = (f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.7[mu];"
                           + (fx + "anull[m];" if cuts else "[mu]anull[m];"))
            graph = (
                music_chain + voice_chain +
                f"[m][sc]sidechaincompress=threshold=0.02:ratio=8:attack=20:release=300[md];"
                f"[md][v]amix=inputs=2:duration=first:normalize=0,"
                f"afade=t=in:d=0.3,afade=t=out:st={total - 1.2:.2f}:d=1.2,alimiter=limit=0.95[a]"
            )
            if hold > 0:   # hold the last frame so the sentence can finish
                vmap = ["-filter_complex", graph + f";[0:v]tpad=stop_mode=clone:stop_duration={hold}[vv]",
                        "-map", "[vv]", "-c:v", "libx264", "-preset", "veryfast", "-profile:v", "high",
                        "-pix_fmt", "yuv420p", "-color_range", "tv"]
            else:
                vmap = ["-filter_complex", graph, "-map", "0:v", "-c:v", "copy"]
            cmd = [ff, "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-i", str(wav),
                   "-i", str(voice), *extra_in, *vmap, "-map", "[a]", "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
                   "-ac", "2", "-t", f"{total}", "-movflags", "+faststart", str(out)]
            subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(f"Voice-over: {Path(out).name} (voice {said:.1f}s, tempo {tempo:.2f}, "
              f"{f'sentences at {[round(x, 2) for x in places]}, ' if bounds else ''}"
              f"video {seconds:.1f}s{f', held {hold:.1f}s' if hold > 0 else ''})")
        return out
    except subprocess.CalledProcessError as e:
        print(f"Voice-over failed, music only: {e.stderr[-400:]}")
    except Exception as e:
        print(f"Voice-over failed, music only: {e}")
    Path(out).unlink(missing_ok=True)
    return None
