"""Weekly auto-tuner: small, logged tweaks inside hard limits (docs/reels-playbook.md, "Auto-tuner").

Runs on Mondays in weekly-report.yml, after `score`. Reads the 72 h scores in state/arm_scores.json
(bot/arms.py, same metric as bot/explainers/SERIES.md) and updates ONLY these live settings in
state/tuning.json:

  hook_weights   E1 hook arms, Thompson sampling, 20% of picks spread evenly (explore floor)
  slots          08:00 reel and 13:00 card start times: max 30 min a week (limit 60), inside
                 06:00-21:59 NPT, windows 60 min long and 35 min clear of each other.
                 The 18:00 voice reel is pinned (the Mac voice job runs 17:00-18:20).
  category_mix   target share of each category: max 10 points a week each, Economy cap 25%
  hashtags       how many tags go in a caption: 3-5, one step a week

It never touches design, formats, voice or brand. Big ideas go to the report as
"Suggestions that need the owner" (max 3).

Guardrails: no tuning if insights failed, fewer than MIN_SCORED scored posts in the window, or the
last tune was under 6 days ago. Every run appends to state/tuning-log.md and adds two sections
to state/report.md. Standard library only (bot/when.py reads load() before pip install).

python -m bot.tuning                 the Monday run
python -m bot.tuning --dry --ignore-status --out DIR   local test: read state, write to DIR
"""
import json
import random
import statistics
import sys
from datetime import datetime, timedelta
from pathlib import Path

from . import config

NPT = config.NPT
TUNING_FILE = config.STATE / "tuning.json"
LOG_FILE = config.STATE / "tuning-log.md"
SCORES_FILE = config.STATE / "arm_scores.json"
REPORT_FILE = config.STATE / "report.md"

WINDOW_DAYS = 28        # scored posts from the last 4 weeks
MIN_SCORED = 10         # fewer than this: no tuning
MIN_BUCKET = 3          # posts needed in a group before it can move anything
MIN_GAIN = 15           # a slot or tag count moves only if the better side wins by this many points
EXPLORE_FLOOR = 0.20    # share of hook picks spread evenly over all arms
MAX_WEIGHT_STEP = 0.25  # one hook weight moves at most this much a week
SLOT_STEP = 30          # minutes a slot moves in one week (hard limit 60)
SLOT_LIMIT = 60
SLOT_LEN = 60           # a slot is open for 60 min from its start
GAP = 35                # minutes between one slot's window and the next (bot/when.py MIN_GAP_MIN)
DAY = (6 * 60, 21 * 60 + 59)
MIX_STEP = 10           # category share points a week
ECONOMY_CAP = 25
TAGS = (3, 5)

HOOK_ARMS = ["headline", "stat", "impact"]
# movable slots: name -> (kind, earliest start, latest start). Pinned: 18:00 voice reel, 20:30 digest,
# Sunday carousel, Tue/Fri 19:00 explainer.
SLOT_RANGE = {"reel_am": ("reel", "06:00", "11:00"), "card": ("card", "10:00", "16:00")}
FIXED = {"reel_pm": ("reel", "18:00")}

DEFAULTS = {
    "version": 1,
    "updated": None,
    "last_tuned": None,
    "hook_weights": {a: round(1 / len(HOOK_ARMS), 3) for a in HOOK_ARMS},
    "slots": {"reel_am": "08:00", "card": "13:00"},
    # roughly the mix posted 26 Nov-15 Dec, Economy held at its cap
    "category_mix": {"Diaspora": 24, "Economy": 22, "Politics": 14, "Sport": 10, "Society": 8,
                     "Health": 7, "World": 5, "Education": 4, "Weather": 3, "Business": 2, "Tech": 1},
    "economy_cap": ECONOMY_CAP,
    "hashtags": 5,
}


# ---------- reading the live settings (used by when.py, main.py, summarize.py, arms.py) ----------

def load(path=None):
    """Live settings with defaults for anything missing or out of bounds. Never raises."""
    path = path or TUNING_FILE
    try:
        got = json.loads(Path(path).read_text())
    except (OSError, ValueError):
        got = {}
    out = json.loads(json.dumps(DEFAULTS))
    for k, v in got.items():
        if k in out and isinstance(out[k], dict) and isinstance(v, dict):
            out[k].update(v)
        else:
            out[k] = v
    out["hashtags"] = min(TAGS[1], max(TAGS[0], int(out.get("hashtags") or 5)))
    out["economy_cap"] = min(ECONOMY_CAP, int(out.get("economy_cap") or ECONOMY_CAP))
    for name, (_, lo, hi) in SLOT_RANGE.items():
        m = _min(out["slots"].get(name) or DEFAULTS["slots"][name])
        if m is None or not _min(lo) <= m <= _min(hi):
            out["slots"][name] = DEFAULTS["slots"][name]
    if not _windows_ok(out["slots"]):
        out["slots"] = dict(DEFAULTS["slots"])
    return out


def _min(hhmm):
    try:
        h, m = map(int, str(hhmm).split(":"))
        return h * 60 + m
    except ValueError:
        return None


def _hhmm(m):
    return f"{m // 60:02d}:{m % 60:02d}"


def slot_table(settings=None):
    """[(name, kind, start_minute)] for every posting slot, sorted by time."""
    s = settings or load()
    rows = [(n, SLOT_RANGE[n][0], _min(s["slots"][n])) for n in SLOT_RANGE]
    rows += [(n, kind, _min(t)) for n, (kind, t) in FIXED.items()]
    return sorted(rows, key=lambda r: r[2])


def _windows_ok(slots):
    starts = sorted([_min(t) for t in slots.values()] + [_min(t) for _, t in FIXED.values()])
    if any(s is None for s in starts):
        return False
    if starts[0] < DAY[0] or starts[-1] + SLOT_LEN - 1 > DAY[1]:
        return False
    # the 17:00 voiceprep hour must stay free: no movable window may reach 17:00
    if any(_min(t) + SLOT_LEN > 17 * 60 for t in slots.values()):
        return False
    return all(b - a >= SLOT_LEN + GAP for a, b in zip(starts, starts[1:]))


def max_tags():
    return load()["hashtags"]


def mix_note(posted, settings=None):
    """One prompt line for summarize.write_post: target mix vs the last 20 posts."""
    s = settings or load()
    last = [p.get("category") for p in posted if p.get("type") not in ("digest", "explainer", "explainer-early",
                                                                     "carousel")][-20:]
    if not last:
        return ""
    under, over = [], []
    for cat, want in sorted(s["category_mix"].items(), key=lambda kv: -kv[1]):
        have = round(100 * last.count(cat) / len(last))
        if have >= want + 10:
            over.append(f"{cat} {have}% (target {want}%)")
        elif want >= 8 and have <= want - 10 and cat != "Economy":   # Economy is only ever capped
            under.append(f"{cat} {have}% (target {want}%)")
    bits = []
    if under:
        bits.append("under target, prefer when the story is as strong: " + ", ".join(under))
    if over:
        bits.append("over target, pick only if clearly bigger: " + ", ".join(over))
    return ("Topic mix over the last %d posts: " % len(last) + "; ".join(bits)) if bits else ""


def hook_pick(ok, rng=random, settings=None):
    """Sample a hook arm from the tuned weights, restricted to arms this post can show."""
    w = (settings or load())["hook_weights"]
    pool = [(a, max(0.0, float(w.get(a, 0)))) for a in ok]
    total = sum(v for _, v in pool)
    if total <= 0:
        return rng.choice(ok)
    r = rng.random() * total
    for a, v in pool:
        r -= v
        if r <= 0:
            return a
    return pool[-1][0]


# ---------- the weekly tune ----------

def _scored(scores, posted, now):
    """Scored posts in the window, joined to posted.json for category / tags."""
    by_id = {p.get("id"): p for p in posted}
    out = []
    for pid, s in scores.items():
        if s.get("score") is None or not s.get("time"):
            continue
        t = datetime.fromisoformat(s["time"]).astimezone(NPT)
        if now - t > timedelta(days=WINDOW_DAYS):
            continue
        p = by_id.get(pid, {})
        out.append({"id": pid, "score": s["score"], "type": s.get("type"), "t": t,
                    "category": p.get("category"), "arm_hook": s.get("arm_hook") or p.get("arm_hook"),
                    "n_tags": p.get("n_tags")})
    return out


def _mean(xs):
    return sum(xs) / len(xs) if xs else None


def tune_hooks(rows, old, posted, rng):
    by = {a: [r["score"] for r in rows if r["arm_hook"] == a] for a in HOOK_ARMS}
    n_posted = sum(1 for p in posted if p.get("arm_hook") in HOOK_ARMS)
    if sum(len(v) for v in by.values()) < MIN_BUCKET * len(HOOK_ARMS):
        return old, [], (f"hook arms: {sum(len(v) for v in by.values())} scored of {n_posted} posted "
                         f"with an arm; need {MIN_BUCKET} per arm. No change.")
    # Gaussian Thompson sampling: P(arm is best), prior mean 100 (the median post), sd from the data
    pooled = [x for v in by.values() for x in v]
    sd = statistics.pstdev(pooled) or 25.0
    wins = {a: 0 for a in HOOK_ARMS}
    draws = 4000
    for _ in range(draws):
        best = max(HOOK_ARMS, key=lambda a: rng.gauss(
            (100 + sum(by[a])) / (1 + len(by[a])), sd / (1 + len(by[a])) ** 0.5))
        wins[best] += 1
    k = len(HOOK_ARMS)
    target = {a: EXPLORE_FLOOR / k + (1 - EXPLORE_FLOOR) * wins[a] / draws for a in HOOK_ARMS}
    new = {a: round(min(old.get(a, 1 / k) + MAX_WEIGHT_STEP, max(old.get(a, 1 / k) - MAX_WEIGHT_STEP,
                                                                   target[a])), 3) for a in HOOK_ARMS}
    tot = sum(new.values())
    new = {a: round(max(EXPLORE_FLOOR / k, v / tot), 3) for a, v in new.items()}
    changes = [f"hook weight {a}: {old.get(a, 0):.2f} -> {new[a]:.2f} (n={len(by[a])}, "
               f"mean {(_mean(by[a]) or 0):.0f}, P(best) {wins[a] / draws:.2f})"
               for a in HOOK_ARMS if abs(new[a] - old.get(a, 0)) >= 0.01]
    return new, changes, "" if changes else "hook arms: weights already match the data. No change."


def tune_slots(rows, old):
    slots, changes, notes = dict(old), [], []
    for name, (kind, lo, hi) in SLOT_RANGE.items():
        typ = "reel" if kind == "reel" else "image"
        start = _min(slots[name])

        def bucket(a):
            return [r["score"] for r in rows if r["type"] == typ
                    and a <= r["t"].hour * 60 + r["t"].minute < a + SLOT_LEN]
        here, before, after = bucket(start), bucket(start - SLOT_LEN), bucket(start + SLOT_LEN)
        desc = (f"{name} {slots[name]}: here n={len(here)} mean {_fmt(_mean(here))}, "
                f"hour before n={len(before)} {_fmt(_mean(before))}, hour after n={len(after)} {_fmt(_mean(after))}")
        if len(here) < MIN_BUCKET:
            notes.append(desc + ". Too few posts at this time. No change.")
            continue
        best, move = _mean(here), 0
        for side, xs, step in ((before, before, -SLOT_STEP), (after, after, SLOT_STEP)):
            if len(xs) >= MIN_BUCKET and _mean(xs) >= best + MIN_GAIN:
                best, move = _mean(xs), step
        if not move:
            notes.append(desc + ". No clear winner. No change.")
            continue
        new = start + move
        trial = {**slots, name: _hhmm(new)}
        if not _min(lo) <= new <= _min(hi) or not _windows_ok(trial):
            notes.append(desc + f". Would move to {_hhmm(new)} but that breaks a limit. No change.")
            continue
        slots = trial
        changes.append(f"slot {name}: {_hhmm(start)} -> {_hhmm(new)} ({desc})")
    return slots, changes, notes


def _fmt(x):
    return "-" if x is None else f"{x:.0f}"


def tune_mix(rows, old, cap):
    by = {}
    for r in rows:
        if r["category"] in old:
            by.setdefault(r["category"], []).append(r["score"])
    usable = {c: v for c, v in by.items() if len(v) >= MIN_BUCKET}
    if len(usable) < 2:
        return old, [], f"topic mix: only {len(usable)} categories have {MIN_BUCKET}+ scored posts. No change."
    overall = _mean([x for v in usable.values() for x in v])
    want, moved = dict(old), set()
    for c, v in usable.items():
        ratio = _mean(v) / overall if overall else 1
        if abs(ratio - 1) < 0.10:
            continue
        step = max(1, min(MIX_STEP, round(old[c] * abs(ratio - 1))))
        want[c] = old[c] + (step if ratio > 1 else -step)
        moved.add(c)
    if want.get("Economy", 0) > cap:
        want["Economy"] = cap
        moved.add("Economy")
    # give back / take the difference from the categories that did not move, in proportion
    diff = 100 - sum(want.values())
    rest = [c for c in want if c not in moved] or list(want)
    base = sum(old[c] for c in rest) or 1
    for c in rest:
        want[c] += diff * old[c] / base
    want = {c: max(0.0, min(old[c] + MIX_STEP, max(old[c] - MIX_STEP, v))) for c, v in want.items()}
    if want.get("Economy", 0) > cap:
        want["Economy"] = cap
    # largest remainder: whole points that add up to 100, rounding only the rebalanced ones
    new = {c: int(v) for c, v in want.items()}
    left = 100 - sum(new.values())
    order = sorted((c for c in rest if c != "Economy" or want[c] + 1 <= cap), key=lambda c: want[c] - int(want[c]), reverse=left > 0)
    for c in (order * 100)[:abs(left)]:
        new[c] += 1 if left > 0 else -1
    changes = [f"topic {c}: {old[c]}% -> {new[c]}%" + (f" (n={len(usable[c])}, mean {_mean(usable[c]):.0f} vs "
               f"{overall:.0f} for all)" if c in moved and c in usable else " (rebalance, keeps the total at 100)")
               for c in new if new[c] != old[c]]
    return new, changes, "" if changes else "topic mix: no category is 10% off the average. No change."


def tune_tags(rows, old):
    by = {}
    for r in rows:
        if r.get("n_tags"):
            by.setdefault(int(r["n_tags"]), []).append(r["score"])
    have = {n: v for n, v in by.items() if len(v) >= MIN_BUCKET}
    if old not in have:
        return old, [], (f"hashtags: max {old}; posts record their tag count from 15 Dec 2026, "
                         f"{sum(len(v) for v in by.values())} scored so far. No change.")
    for n in (old - 1, old + 1):
        if TAGS[0] <= n <= TAGS[1] and n in have and _mean(have[n]) >= _mean(have[old]) + MIN_GAIN:
            return n, [f"hashtags: {old} -> {n} (mean {_mean(have[n]):.0f} vs {_mean(have[old]):.0f})"], ""
    return old, [], f"hashtags: {old} is as good as its neighbours. No change."


def suggestions(rows, raw, scores_doc):
    """Big ideas for the owner, from the numbers (max 3). Never applied automatically."""
    out = []
    reach = {}
    for r in raw.values():
        reach.setdefault(r.get("type"), []).append(r.get("reach") or 0)
    if reach.get("reel") and reach.get("image") and len(reach["reel"]) >= 5:
        rr, ri = statistics.median(reach["reel"]), statistics.median(reach["image"]) or 1
        if rr >= 5 * ri:
            out.append(f"Format: reels reach {rr / ri:.0f}x more people than cards (median {rr:.0f} vs "
                       f"{ri:.0f}). Consider making the 13:00 card a reel or a carousel. Needs your OK "
                       "(format change).")
    if raw and len(raw) >= 20:
        ss = sum((r.get("shares") or 0) + (r.get("saves") or 0) for r in raw.values())
        tot = sum(r.get("reach") or 0 for r in raw.values())
        if tot and 100 * ss / tot < 0.5:
            out.append(f"Shares+saves are {100 * ss / tot:.1f} per 100 reach (target 1+). A 'useful info' "
                       "save card (fees, dates, how-to) is the usual fix. Needs your OK (new format).")
    arms = scores_doc.get("arms", {}).get("arm_hook", {})
    if arms and all(arms.get(a, {}).get("n", 0) >= 8 for a in HOOK_ARMS):
        best = max(HOOK_ARMS, key=lambda a: arms[a]["mean"])
        out.append(f"E1 has 8+ scored posts per hook; '{best}' leads ({arms[best]['mean']}). Ready to start E2 "
                   "(end-card ask). Needs your OK (design experiment).")
    return out[:3]


def insights_alert(error):
    """The plain first line of the report when the stats token fails, with the fix steps."""
    e = error or "unknown error"
    if "190" in e:
        why = ("the insights token was cancelled by Facebook (code 190, session invalidated: "
               "a password change or a security reset)")
        steps = ("make a new Page token (docs/INSIGHTS_SETUP.md Part B), check it shows "
                 "instagram_manage_insights and Expires: Never (Part C), paste it into the GitHub secret "
                 "IG_INSIGHTS_TOKEN and re-run weekly-report (Part D)")
    elif "(#10)" in e or "permission" in e.lower():
        why = "the insights token lacks instagram_manage_insights (code 10)"
        steps = ("add the permission (docs/INSIGHTS_SETUP.md Part A step 3), make a new Page token (Part B), "
                 "check it (Part C), update IG_INSIGHTS_TOKEN and re-run weekly-report (Part D)")
    else:
        why = f"the insights API failed: {e[:120]}"
        steps = "see the table at the end of docs/INSIGHTS_SETUP.md, then re-run weekly-report"
    return (f"> **STATS ARE BROKEN: {why}. Every number below is 0 and nothing was scored or tuned.** "
            f"Fix: {steps}. Posting is not affected.")


def _report_sections(changes, notes, sugg, status_line):
    lines = ["", "## What the bot changed this week", ""]
    lines += [f"- {c}" for c in changes] or [f"- Nothing. {status_line}"]
    if notes:
        lines += ["", "<details><summary>Checked, not changed</summary>", ""] + [f"- {n}" for n in notes] + \
                 ["", "</details>"]
    lines += ["", "## Suggestions that need the owner", ""]
    lines += [f"{i}. {s}" for i, s in enumerate(sugg, 1)] or ["- None this week."]
    return lines


def _write_report(path, alert, sections):
    try:
        text = Path(path).read_text()
    except OSError:
        text = "# Weekly growth scorecard\n"
    for head in ("## What the bot changed this week", "## Suggestions that need the owner"):
        if head in text:   # re-run: replace the old sections
            text = text[:text.index(head)].rstrip() + "\n"
    if alert and "STATS ARE BROKEN" not in text:
        text = alert + "\n\n" + text
    Path(path).write_text(text.rstrip() + "\n" + "\n".join(sections) + "\n")


def run(now=None, ignore_status=False, force=False, out_dir=None, dry=False, seed=None):
    now = now or datetime.now(NPT)
    out_dir = Path(out_dir) if out_dir else config.STATE
    tuning_path, log_path, report_path = out_dir / "tuning.json", out_dir / "tuning-log.md", out_dir / "report.md"
    if out_dir != config.STATE and not report_path.exists() and REPORT_FILE.exists():
        report_path.write_text(REPORT_FILE.read_text())
    old = load(TUNING_FILE)
    try:
        doc = json.loads(SCORES_FILE.read_text())
    except (OSError, ValueError):
        doc = {"status": "error", "error": "state/arm_scores.json missing", "scores": {}}
    try:
        raw = json.loads((config.STATE / "insights72.json").read_text())
    except (OSError, ValueError):
        raw = {}
    posted = json.loads(config.POSTED_FILE.read_text()) if config.POSTED_FILE.exists() else []
    rows = _scored(doc.get("scores", {}), posted, now)
    raw = {k: r for k, r in raw.items() if r.get("time")
           and now - datetime.fromisoformat(r["time"]).astimezone(NPT) <= timedelta(days=WINDOW_DAYS)}
    sugg = suggestions(rows, raw, doc)

    skip, alert = "", ""
    if doc.get("status") != "ok":
        alert = insights_alert(doc.get("error"))
        if not ignore_status:
            err = doc.get("error") or ""
            code = "code 190, token invalidated" if "190" in err else "code 10, no permission" if "(#10)" in err \
                else err[:80]
            skip = f"no data: insights failed ({code})"
    if not skip and len(rows) < MIN_SCORED:
        skip = f"no data: {len(rows)} scored posts in the last {WINDOW_DAYS} days (need {MIN_SCORED})"
    if not skip and old.get("last_tuned") and not force:
        last = datetime.fromisoformat(old["last_tuned"])
        if now - last < timedelta(days=6):
            skip = f"already tuned on {last:%Y-%m-%d}; next tune from {last + timedelta(days=6):%Y-%m-%d}"

    changes, notes, new = [], [], dict(old)
    if not skip:
        rng = random.Random(seed if seed is not None else now.strftime("%Y%W"))
        new["hook_weights"], c, n = tune_hooks(rows, old["hook_weights"], posted, rng)
        changes += c; notes += [n] if n else []
        new["slots"], c, n = tune_slots(rows, old["slots"])
        changes += c; notes += n
        new["category_mix"], c, n = tune_mix(rows, old["category_mix"], old["economy_cap"])
        changes += c; notes += [n] if n else []
        new["hashtags"], c, n = tune_tags(rows, old["hashtags"])
        changes += c; notes += [n] if n else []
        new["last_tuned"] = now.isoformat(timespec="minutes")
        new["updated"] = now.isoformat(timespec="minutes")
        new["based_on"] = f"{len(rows)} scored posts, {WINDOW_DAYS} days to {now:%Y-%m-%d}"

    stamp = f"{now:%Y-%m-%d %H:%M} NPT"
    entry = [f"## {stamp}" + (" (dry run)" if dry else ""), ""]
    if skip:
        entry += [f"- Skipped: {skip}."]
    else:
        entry += [f"- Based on {len(rows)} scored posts ({WINDOW_DAYS} days)."]
        entry += [f"- CHANGED {c}" for c in changes] or ["- No change: nothing beat the limits."]
        entry += [f"- checked: {n}" for n in notes]
    entry += [f"- Suggestion for the owner: {s}" for s in sugg]
    print("\n".join(entry))

    if not skip and (changes or not tuning_path.exists()):
        tuning_path.write_text(json.dumps(new, indent=1) + "\n")
    prev = log_path.read_text() if log_path.exists() else (
        "# Auto-tuner log\n\nAppended by `python -m bot.tuning` (weekly-report.yml). Limits: bot/tuning.py.\n")
    log_path.write_text(prev.rstrip() + "\n\n" + "\n".join(entry) + "\n")
    _write_report(report_path, alert, _report_sections(changes, notes, sugg, skip or "No change beat the limits."))
    return {"skip": skip, "changes": changes, "notes": notes, "suggestions": sugg, "settings": new}


if __name__ == "__main__":
    a = sys.argv[1:]
    out = a[a.index("--out") + 1] if "--out" in a else None
    run(ignore_status="--ignore-status" in a, force="--force" in a, out_dir=out, dry="--dry" in a)
