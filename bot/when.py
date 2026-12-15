"""Decide what this run should do, from the Nepal clock and the post log.

GitHub runs scheduled jobs late (often hours) and drops some, so the cron line
that fired says nothing reliable about the time. The workflow wakes every 20
minutes and this script picks: skip, card, reel, digest, carousel or voiceprep.

voiceprep (17:00 hour): prepare the 18:00 reel early, so the Mac voice job (scripts/daily_voice.py)
can say its text in the owner's voice and push vo/<stamp>.wav. At 18:00 the reel waits for that
clip until :25, then goes out with music only.

python -m bot.when    prints the action, and writes action=... to $GITHUB_OUTPUT

Standard library only: it runs before the pip install step.
"""
import json
import os
from datetime import datetime, timedelta

from . import config, tuning

FIRST_HOUR = 6          # first post at 06:00 Nepal time
LAST_HOUR = 21          # last post in the 21:00 hour; nothing from 22:00
# Slots open for 60 min from their start. The 08:00 reel and 13:00 card start times come from
# state/tuning.json (bot/tuning.py moves them at most 60 min a week); the 18:00 voice reel is fixed.
# 2 reels + 1 card + digest = 3-4 posts a day.
# Fewer, better posts: routine stories go only into the 21:00 digest.
CAROUSEL_DAY = 6               # Sunday: 'Week in Nepal' carousel
CAROUSEL_HOURS = {10, 11, 12}  # first free run in this window (GitHub runs late)
DIGEST_FROM = (20, 30)  # 'Today in Nepal' from 20:30 until LAST_HOUR ends
MIN_GAP_MIN = 35        # never two posts closer than this (late runs bunch up)
VOICE_PREP_HOUR = 17   # make the 18:00 reel's post now; the Mac adds the voice
VOICE_HOUR = 18        # the reel that gets the voice
VOICE_WAIT_UNTIL = 25  # at 18:xx wait for the clip until this minute, then post music-only


def _pending():
    try:
        return json.loads(config.PENDING_FILE.read_text())
    except (OSError, ValueError):
        return {}


def decide(now=None, posted=None, pending=None, vo_dir=None):
    now = now or datetime.now(config.NPT)
    if posted is None:
        posted = json.loads(config.POSTED_FILE.read_text()) if config.POSTED_FILE.exists() else []
    if pending is None:
        pending = _pending()
    vo_dir = vo_dir or config.ROOT / "vo"
    if not FIRST_HOUR <= now.hour <= LAST_HOUR:
        return "skip", f"{now:%H:%M} is outside posting hours"
    day = now.strftime("%Y-%m-%d")
    if now.hour == VOICE_PREP_HOUR:   # posts nothing, so it comes before the gap rule
        if pending.get("voice_for") != day:
            return "voiceprep", "make the 18:00 reel now so the voice can be added"
        return "skip", "18:00 reel already prepared, waiting for the voice"
    times = [(datetime.fromisoformat(p["time"]).astimezone(config.NPT), p.get("type")) for p in posted]
    if times:
        last = max(t for t, _ in times)
        if now - last < timedelta(minutes=MIN_GAP_MIN):
            return "skip", f"last post was at {last:%H:%M}"
    today = [(t, kind) for t, kind in times if t.date() == now.date()]
    if (now.hour, now.minute) >= DIGEST_FROM and not any(k == "digest" for _, k in today):
        if sum(k != "digest" for _, k in today) >= 2:
            return "digest", "evening summary not posted yet"
    if now.weekday() == CAROUSEL_DAY and now.hour in CAROUSEL_HOURS \
            and not any(k == "carousel" for _, k in today):
        return "carousel", "Sunday 'Week in Nepal' not posted yet"
    slot = current_slot(now)
    if slot is None:
        return "skip", f"{now:%H:%M} is not in a posting slot"
    name, kind, start = slot
    opened = now.replace(hour=start // 60, minute=start % 60, second=0, microsecond=0)
    if any(opened <= t <= now and k not in ("digest", "explainer", "explainer-early") for t, k in today):
        return "skip", f"already posted in the {opened:%H:%M} slot"
    if now.hour == VOICE_HOUR and pending.get("voice_for") == day and pending.get("voice_stamp") \
            and not pending.get("voiced") and now.minute < VOICE_WAIT_UNTIL \
            and not (vo_dir / f"{pending['voice_stamp']}.wav").exists():
        return "skip", "waiting for the voice clip"
    return kind, f"{opened:%H:%M} {name} slot is free"


def current_slot(now, settings=None):
    """(name, kind, start minute) of the slot open at `now`, or None."""
    m = now.hour * 60 + now.minute
    for name, kind, start in tuning.slot_table(settings):
        if start <= m < start + tuning.SLOT_LEN:
            return name, kind, start
    return None


if __name__ == "__main__":
    action, why = decide()
    print(f"{action}: {why}")
    if os.environ.get("GITHUB_OUTPUT"):
        with open(os.environ["GITHUB_OUTPUT"], "a") as f:
            f.write(f"action={action}\n")
