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


def remux(video, voice, out, mood="serious"):
    """video + voice wav -> out (mp4). Returns out, or None on failure."""
    import imageio_ffmpeg
    from . import music
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    try:
        seconds = round(_secs(ff, video), 2)
        said = _secs(ff, voice)
        room = seconds - LEAD - TAIL
        tempo = min(MAX_TEMPO, max(1.0, said / room)) if room > 0 else MAX_TEMPO
        spoken = said / tempo
        total = max(seconds, round(LEAD + spoken + TAIL, 2))
        hold = round(total - seconds, 2)
        with tempfile.TemporaryDirectory() as tmp:
            wav = Path(tmp) / "music.wav"
            music.make(wav, total, mood, hits=())
            d = int(LEAD * 1000)
            graph = (
                f"[1:a]aresample=44100,aformat=channel_layouts=stereo,volume=0.7[m];"
                f"[2:a]aformat=channel_layouts=stereo,"
                f"{f'atempo={tempo:.3f},' if tempo > 1.0 else ''}"
                f"loudnorm=I=-14:TP=-1.5:LRA=11,aresample=44100,"
                f"adelay={d}|{d},apad,asplit=2[v][sc];"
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
                   "-i", str(voice), *vmap, "-map", "[a]", "-c:a", "aac", "-b:a", "160k", "-ar", "44100",
                   "-ac", "2", "-t", f"{total}", "-movflags", "+faststart", str(out)]
            subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(f"Voice-over: {Path(out).name} (voice {said:.1f}s, tempo {tempo:.2f}, "
              f"video {seconds:.1f}s{f', held {hold:.1f}s' if hold > 0 else ''})")
        return out
    except subprocess.CalledProcessError as e:
        print(f"Voice-over failed, music only: {e.stderr[-400:]}")
    except Exception as e:
        print(f"Voice-over failed, music only: {e}")
    Path(out).unlink(missing_ok=True)
    return None
