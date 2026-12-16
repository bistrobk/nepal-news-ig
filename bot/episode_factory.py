"""Weekly episode factory: build the next 2 "History of Nepal" explainers with no hand work.

Started by launchd on Sundays 10:00 (~/Library/LaunchAgents/com.bishnu.episode-factory.plist).
See docs/EPISODE_FACTORY.md. For each of the next episodes in bot/explainers/SERIES.md that has no
media/explainer-<slug>.mp4:

  1. a headless Claude Code session (`claude -p --agent editor`, scoped --allowedTools, permission mode
     dontAsk: anything not on the list is refused, never prompted, never bypassed) writes the script,
     voices it with the Chatterbox clone (bot/explainer_voice.py), builds the look module, renders,
     checks and self-scores on the /26 rubric, and writes drafts/<slug>/factory-result.json;
  2. this runner re-measures the render (bot/factory_check.py) and gates it:
     score >= 22, no 0s, -14 LUFS, no hold over 3 s, caption and script present, no owner name;
  3. pass: copy to media/, fill the SERIES.md row, commit only that episode's files, push.
     fail: commit nothing for it, move its files to drafts/<slug>/failed-<stamp>/, write the reason
     to state/factory.md. explainer.yml then posts the next ready episode, so a fail is a missed slot.

    scripts/tts-python -m bot.episode_factory                 # the weekly run (2 episodes)
    scripts/tts-python -m bot.episode_factory --plan          # show what it would build, do nothing
    scripts/tts-python -m bot.episode_factory --no-commit     # build and gate, but leave git alone
    scripts/tts-python -m bot.episode_factory --publish <slug># commit + push an episode that passed
"""
import argparse
import fcntl
import glob
import hashlib
import json
import os
import re
import shutil
import signal
import subprocess
import sys
import time
import uuid
from datetime import date, datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SERIES = ROOT / "bot" / "explainers" / "SERIES.md"
STATE_MD = ROOT / "state" / "factory.md"
LOG = Path.home() / "Library" / "Logs" / "sparsha-factory.log"
LOCK = Path.home() / "Library" / "Caches" / "sparsha-factory.lock"
AGENT_DIR = Path.home() / ".claude" / "agents" / "editor-ref"
PASS_SCORE = 22
EP_TIMEOUT = 4 * 3600          # wall clock per editor session
RESUMES = 3                    # resumes after a usage-limit stop
MAX_LIMIT_WAIT = 8 * 3600      # longer than this (a weekly limit): give up, the episode fails
CO_AUTHOR = "Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>"
# sha256[:16] of lower-cased words that must never appear in committed text (the owner's name).
# Kept as hashes so the name itself is not written in the repo.
BANNED = {"19ba000da06917f4", "8b7a671a14de4c3b"}
HOOKS = ["shocking fact", "question", "mid-scene"]
LENGTHS = [45, 60, 75]
STOP = {"the", "a", "an", "and", "of", "with", "in", "to", "one", "how", "first", "nepal"}

# Tools the headless editor may use. Bash only through the repo wrappers and a few read-only commands.
SCRIPTS = ROOT / "scripts"
ALLOWED = ["Read", "Write", "Edit", "Glob", "Grep"] + [
    f"Bash({p} *)" for p in (
        "scripts/tts-python", "./scripts/tts-python", f"{SCRIPTS}/tts-python",
        "scripts/ffmpeg", "./scripts/ffmpeg", f"{SCRIPTS}/ffmpeg",
        "ls", "mkdir", "du", "wc", "sips")]
DENIED = ["Bash(git *)", "WebSearch", "WebFetch"]


# ---------- small helpers ----------

def log(*a):
    line = f"{datetime.now():%Y-%m-%d %H:%M:%S} " + " ".join(str(x) for x in a)
    print(line, flush=True)
    LOG.parent.mkdir(parents=True, exist_ok=True)
    with LOG.open("a") as f:
        f.write(line + "\n")


def git(*args, check=True):
    r = subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True)
    if check and r.returncode:
        raise RuntimeError(f"git {' '.join(args)}: {r.stderr.strip()[-400:]}")
    return r.stdout


def pull():
    git("pull", "--rebase", "--autostash", "-q", "origin", "main")


def claude_bin():
    found = shutil.which("claude")
    if found:
        return found
    cands = sorted(glob.glob(str(Path.home() / ".nvm/versions/node/*/bin/claude")),
                   key=lambda p: [int(x) for x in re.findall(r"\d+", p.split("/node/")[1].split("/")[0])])
    cands += [p for p in ("/opt/homebrew/bin/claude", str(Path.home() / ".local/bin/claude")) if Path(p).exists()]
    if not cands:
        raise RuntimeError("claude CLI not found")
    return cands[-1]


def name_hits(text):
    words = set(re.findall(r"[a-z]+", text.lower()))
    return [w for w in words if hashlib.sha256(w.encode()).hexdigest()[:16] in BANNED]


# ---------- the series plan ----------

def episodes():
    """Rows of the SERIES.md table: dicts with n, title, week, day, hook, length, line (index)."""
    rows = []
    for i, line in enumerate(SERIES.read_text().splitlines()):
        m = re.match(r"^\|\s*(\d+)\s*\|(.*)\|\s*$", line)
        if m:
            cells = [c.strip() for c in m[2].split("|")]
            cells += [""] * (5 - len(cells))
            rows.append(dict(n=int(m[1]), title=cells[0], week=cells[1], day=cells[2], hook=cells[3],
                             length=cells[4], line=i))
    return rows


def built(n):
    return sorted((ROOT / "media").glob(f"explainer-h{n:02d}-*.mp4"))


def slug_for(ep):
    old = sorted((ROOT / "bot" / "explainers").glob(f"h{ep['n']:02d}-*.json"))
    if old:                       # a previous attempt already chose the slug
        return old[0].stem
    words = [w for w in re.findall(r"[a-z]+", ep["title"].lower().replace("'s", "")) if w not in STOP]
    return f"h{ep['n']:02d}-{words[0] if words else 'episode'}"


def fill_plan(rows, ep):
    """Week of / Day / Hook / Length for a row that has none: the next Tue/Fri slot after the row before,
    and the least-used hook x length pair (no explainer bandit yet, so keep exploring evenly)."""
    prev = next((r for r in reversed(rows) if r["n"] < ep["n"] and r["week"]), None)
    week, day = ep["week"], ep["day"]
    if not week and prev:
        y = date.today().year
        monday = datetime.strptime(f"{prev['week']} {y}", "%d %b %Y").date()
        if monday > date.today() + timedelta(days=200):
            monday = monday.replace(year=y - 1)
        if prev["day"] == "Tue":
            day = "Fri"
        else:
            monday, day = monday + timedelta(days=7), "Tue"
        week = f"{monday.day} {monday:%b}"
    hook, length = ep["hook"], ep["length"]
    if not hook or not length:
        used = {}
        for r in rows:
            if r["hook"] and r["length"]:
                used[(r["hook"], r["length"])] = used.get((r["hook"], r["length"]), 0) + 1
        pairs = [(h, str(l)) for l in LENGTHS for h in HOOKS]
        hook, length = min(pairs, key=lambda p: (used.get(p, 0), pairs.index(p)))
    return week, day, hook, str(length)


def post_date(week, day):
    if not week:
        return ""
    y = date.today().year
    monday = datetime.strptime(f"{week} {y}", "%d %b %Y").date()
    if monday < date.today() - timedelta(days=200):
        monday = monday.replace(year=y + 1)
    return str(monday + timedelta(days={"Tue": 1, "Fri": 4}.get(day, 0)))


def write_row(ep, week, day, hook, length):
    lines = SERIES.read_text().splitlines()
    lines[ep["line"]] = f"| {ep['n']} | {ep['title']} | {week} | {day} | {hook} | {length} |"
    SERIES.write_text("\n".join(lines) + "\n")


# ---------- the editor session ----------

PROMPT = """You are running headless inside the weekly episode factory. Nobody will answer questions:
decide, build, check and finish on your own. Build ONE episode of the "History of Nepal" explainer series,
to the same standard and in the same way as ep3-ep6.

EPISODE
- Ep {n}: "{title}". Slug: {slug}. Hook type: {hook}. Target length: {length} s (the voice decides the
  real length; the cloned voice speaks about 1.9 words a second, so write about {length} x 1.9 words of
  "say" text in total; the length must land within 40-90 s).
- It posts on {when} at 19:00 Nepal time. The outro teases the next episode: "{next_title}".
- EP pill: "EP {n} · HISTORY OF NEPAL". Series rules: bot/explainers/SERIES.md (real photos from
  Wikimedia Commons with credits, maps, text, charts; no AI images of real events; facts only from
  sources, named on screen or in the caption; hook 0-3 s, the question, the story, a one-line answer,
  a teaser).

HOW (follow your agent instructions: read the style bible, lessons.md and the reference sheets first)
1. Study the ep6 build as the model: bot/explainers/h06-bhrikuti.json, bot/bhrikuti.py,
   drafts/h06-bhrikuti/shots.md, drafts/h06-bhrikuti/photos/credits.json, explainers/h06-bhrikuti.txt.
   Ep5 (manadeva) and ep4 (kirat) are the other models.
2. Research. You have no web tools; use Python (requests) through scripts/tts-python to read Wikipedia /
   Wikimedia Commons API pages, and keep only facts a source supports. Name the sources in the script's
   "source" field and in the caption. Where the record is tradition or disputed, say so on screen.
3. Photos: download 2-5 real photos from Wikimedia Commons into drafts/{slug}/photos/ with a
   credits.json like ep6's (artist, license, page, title, what). Only free licences (PD, CC0, CC BY,
   CC BY-SA). If no good photo exists, use maps, shapes and text instead.
4. Script: bot/explainers/{slug}.json, same fields as ep6 ("look": "{look}", "theme": "sparsha",
   "captions": "clean", gap 0.35, scene_gap 0.7, "series": {{"ep": {n}, "hook": "{hook}", "length": {length}}}).
   Music: put the profile inline as "era": {{...}} (a dict of overrides on BASE in bot/era.py, e.g. bpm,
   root, chords, scale, lead, drum, intro); give the episode its own key and mood, as ep2-ep6 each have.
5. Voice (the owner's Chatterbox clone, do not change bot/explainer_voice.py or its settings):
   scripts/tts-python -m bot.explainer_voice bot/explainers/{slug}.json
   It takes 5-8 minutes; call Bash with timeout 600000. Clips are cached per sentence, so if it times
   out just run it again and it continues.
6. Shot list: drafts/{slug}/shots.md (bible §10) on the real voice times, before any render.
7. Look module: bot/{look}.py with one class named {cls}, subclassing a committed kit
   (bot.bhrikuti.BhrikutiExplainer, bot.manadeva.ManadevaExplainer, ...). Set EP, EP_SUB, NEXT_LINE.
   The renderer finds it from "look" by itself; do not edit the dispatch in bot/explainer.py.
   Do not edit other episodes' modules or bot/explainers/*.json of other episodes. Change a shared
   module only if there is no other way, and then keep ep3-ep6 rendering exactly as before.
8. Render: scripts/tts-python -m bot.explainer bot/explainers/{slug}.json  (timeout 600000)
   It writes drafts/{slug}/{slug}.mp4 with the voice mixed and loudness-normalised to -14 LUFS.
   Single frames: scripts/tts-python -c "..." building bot.explainer.Explainer-style objects, as in
   your instructions. ffmpeg: scripts/ffmpeg ...
9. Measure: scripts/tts-python -m bot.factory_check drafts/{slug}/{slug}.mp4  (duration, LUFS, holds,
   cuts in 0-5 s and 0-30 s, end silence). Make the contact sheets and bursts, look at them (images
   <= 250 KB), score the /26 rubric honestly with evidence, fix everything below 2, and do at least
   2 passes. The factory only ships at >= {pass_score}/26 with no 0s, and it re-measures LUFS, holds and
   end silence itself, so an inflated score just fails later.
10. Caption: explainers/{slug}.txt in exactly the ep6 format (question hook line, "History of Nepal,
   episode {n}.", story, bullets, answer, comment prompt, share line, "Next: ...", Sources, Photos
   credits, Map credit, the follow line, hashtags).
11. Finish by writing drafts/{slug}/factory-result.json:
   {{"slug": "{slug}", "score": <total>, "items": {{"1": 0-2, ..., "13": 0-2}},
     "evidence": {{"1": "...", ..., "13": "..."}}, "measured": <factory_check output>,
     "files": [every repo file you created or changed], "weak": "what is still weak"}}
   If you learned something, write 1-2 lesson lines ("- YYYY-MM-DD (ep{n}): ...") to
   drafts/{slug}/lessons.txt; the factory appends them to lessons.md (you cannot write that file).

- If files from an earlier attempt exist (script, voice clips, shots.md, photos, bot/{look}.py, caption),
  read them and continue from there instead of starting over.

LIMITS
- Bash: only scripts/tts-python, scripts/ffmpeg, ls, mkdir, du, wc, sips. One command per call: no cd,
  no env-var prefixes, no pipes or && chains. Everything else is refused automatically.
- No git, no commits, no posting, do not touch media/, SERIES.md or state/. The factory does that.
- Never write the owner's name anywhere.
- If the episode cannot reach the bar, still write factory-result.json with the honest score and say
  why in "weak". Do not pretend.
"""


def _result(transcript):
    """The last 'result' event of a stream-json transcript, or {}."""
    try:
        for line in transcript.read_text().splitlines()[::-1]:
            if '"type":"result"' in line.replace(" ", ""):
                return json.loads(line)
    except (OSError, ValueError):
        pass
    return {}


def limit_wait(text):
    """Seconds to wait if the session stopped on a usage limit ("... limit · resets 2:40am ..."), else None."""
    if "limit" not in text.lower():
        return None
    m = re.search(r"resets\s+(?:at\s+)?(\d{1,2})(?::(\d{2}))?\s*([ap]m)", text, re.I)
    if not m:
        return 3600 if re.search(r"(usage|rate|5-hour|weekly) limit", text, re.I) else None
    h = int(m[1]) % 12 + (12 if m[3].lower() == "pm" else 0)
    now = datetime.now()
    at = now.replace(hour=h, minute=int(m[2] or 0), second=0, microsecond=0)
    if at <= now:
        at += timedelta(days=1)
    return (at - now).total_seconds() + 180


def run_editor(ep, slug, week, day, hook, length, next_title):
    """One editor session for the episode. If it stops on a usage limit, sleep until the reset and
    resume the same session (up to RESUMES times)."""
    look = slug.split("-", 1)[1].replace("-", "_")
    cls = look.replace("_", "").capitalize() + "Explainer"
    prompt = PROMPT.format(n=ep["n"], title=ep["title"], slug=slug, hook=hook, length=length,
                           when=f"{day} {post_date(week, day)}".strip(), next_title=next_title,
                           look=look, cls=cls, pass_score=PASS_SCORE)
    out = ROOT / "drafts" / slug
    out.mkdir(parents=True, exist_ok=True)
    (out / "factory-result.json").unlink(missing_ok=True)
    cb = claude_bin()
    env = {k: v for k, v in os.environ.items() if not k.startswith(("CLAUDE", "AI_AGENT"))}  # a fresh session
    env["PATH"] = f"{Path(cb).parent}:/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin"
    sid = str(uuid.uuid4())
    common = ["--agent", "editor", "--permission-mode", "dontAsk", "--permission-prompts", "none",
              "--allowedTools", *ALLOWED, "--disallowedTools", *DENIED, "--add-dir", str(AGENT_DIR),
              "--output-format", "stream-json", "--verbose", "--effort", "high"]
    cmd = [cb, "-p", prompt, "--session-id", sid, *common]
    rc = None
    for attempt in range(RESUMES + 1):
        transcript = out / f"factory-claude-{datetime.now():%Y%m%d-%H%M}.jsonl"
        log(f"ep{ep['n']} {slug}: editor session {'starts' if attempt == 0 else 'resumes'} ({sid}), "
            f"transcript {transcript}")
        t0 = time.time()
        with transcript.open("w") as f:
            p = subprocess.Popen(cmd, cwd=ROOT, env=env, stdout=f, stderr=subprocess.STDOUT,
                                 stdin=subprocess.DEVNULL, start_new_session=True)
            try:
                p.wait(timeout=EP_TIMEOUT)
            except subprocess.TimeoutExpired:
                os.killpg(p.pid, signal.SIGTERM)
                time.sleep(10)
                if p.poll() is None:
                    os.killpg(p.pid, signal.SIGKILL)
                p.wait()
                log(f"ep{ep['n']} {slug}: editor session timed out after {EP_TIMEOUT // 3600} h")
        rc = p.returncode
        r = _result(transcript)
        log(f"ep{ep['n']} {slug}: editor session ended, exit {rc}, {(time.time() - t0) / 60:.0f} min, "
            f"{r.get('subtype')} turns={r.get('num_turns')}: {str(r.get('result', ''))[:120]!r}")
        if (out / "factory-result.json").exists():
            break
        wait = limit_wait(str(r.get("result", "")) + transcript.read_text()[-3000:])
        if wait is None or attempt == RESUMES or wait > MAX_LIMIT_WAIT:
            break
        log(f"ep{ep['n']} {slug}: usage limit; sleeping {wait / 60:.0f} min, then resuming the session")
        time.sleep(wait)
        cmd = [cb, "-p", "You were stopped by a usage limit. Continue the episode from where you stopped, "
               "re-checking the files on disk, and finish with drafts/" + slug + "/factory-result.json.",
               "--resume", sid, *common]
    return rc


# ---------- gate ----------

def gate(ep, slug):
    """(ok, reasons, result). Re-measures what can be measured; never trusts the self-score alone."""
    out = ROOT / "drafts" / slug
    reasons = []
    try:
        res = json.loads((out / "factory-result.json").read_text())
    except (OSError, ValueError) as e:
        return False, [f"no readable factory-result.json ({e.__class__.__name__})"], {}
    items = {str(k): v for k, v in (res.get("items") or {}).items()}
    if sorted(items, key=int) != [str(i) for i in range(1, 14)] or not all(v in (0, 1, 2) for v in items.values()):
        return False, ["factory-result.json items are not 13 scores of 0-2"], res
    mp4 = out / f"{slug}.mp4"
    if not mp4.exists():
        return False, [f"no render at drafts/{slug}/{slug}.mp4"], res
    from bot.factory_check import check
    m = check(mp4)
    res["remeasured"] = m
    # measured items can only go down
    if m["max_hold"] > 3.0:
        items["2"] = 0
    elif m["max_hold"] > 2.0:
        items["2"] = min(items["2"], 1)
    if m["tail_silence"] > 1.5:
        items["10"] = 0
    elif m["tail_silence"] > 0.5:
        items["10"] = min(items["10"], 1)
    score = sum(items.values())
    res["gated_items"], res["gated_score"] = items, score
    if score != res.get("score"):
        reasons.append(f"score {res.get('score')} -> {score} after re-measuring")
    zeros = [k for k, v in items.items() if v == 0]
    if zeros:
        reasons.append(f"rubric item(s) {', '.join(zeros)} scored 0")
    if score < PASS_SCORE:
        reasons.append(f"score {score}/26 is under {PASS_SCORE}")
    if m["lufs"] is None or abs(m["lufs"] + 14) > 1.0:
        reasons.append(f"loudness {m['lufs']} LUFS, not -14")
    if m["true_peak"] is not None and m["true_peak"] > -1.0:
        reasons.append(f"true peak {m['true_peak']} dBFS over -1")
    if not 40 <= m["duration"] <= 95:
        reasons.append(f"length {m['duration']} s outside 40-95")
    script_p = ROOT / "bot" / "explainers" / f"{slug}.json"
    cap_p = ROOT / "explainers" / f"{slug}.txt"
    try:
        script = json.loads(script_p.read_text())
        if (script.get("series") or {}).get("ep") != ep["n"] or script.get("slug") != slug:
            reasons.append("script JSON has the wrong slug or episode number")
    except (OSError, ValueError):
        reasons.append(f"no readable bot/explainers/{slug}.json")
    cap = cap_p.read_text() if cap_p.exists() else ""
    if f"episode {ep['n']}" not in cap.lower():
        reasons.append(f"caption explainers/{slug}.txt missing or has no 'episode {ep['n']}' line")
    return not reasons, reasons, res


# ---------- file snapshots (so a failed episode leaves nothing behind) ----------

WATCH = ["bot", "explainers"]


def snapshot():
    snap = {}
    for top in WATCH:
        for p in (ROOT / top).rglob("*"):
            if p.is_file() and "__pycache__" not in p.parts and p.stat().st_size < 20_000_000:
                snap[p.relative_to(ROOT).as_posix()] = p.read_bytes()
    return snap


def changed_since(snap):
    now = snapshot()
    return sorted(k for k in now if k not in snap or snap[k] != now[k]), now


def resume_files(slug):
    """If the last attempt was interrupted (not a quality fail), put its files back so the editor continues."""
    tries = sorted((ROOT / "drafts" / slug).glob("failed-*"))
    if not tries or not (tries[-1] / "interrupted").exists():
        return
    for src in tries[-1].rglob("*"):
        rel = src.relative_to(tries[-1])
        if src.is_file() and rel.parts[0] in WATCH and not (ROOT / rel).exists():
            (ROOT / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, ROOT / rel)
    (tries[-1] / "interrupted").rename(tries[-1] / "resumed")
    log(f"{slug}: restored the interrupted attempt from {tries[-1].name}")


def roll_back(snap, paths, keep_dir):
    keep_dir.mkdir(parents=True, exist_ok=True)
    for rel in paths:
        src = ROOT / rel
        if src.exists():
            dst = keep_dir / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(src, dst)
        if rel in snap:
            src.write_bytes(snap[rel])
        else:
            src.unlink(missing_ok=True)


# ---------- state/factory.md ----------

def note(lines):
    head = "# Episode factory\n\nNewest run first. Written by bot/episode_factory.py (docs/EPISODE_FACTORY.md).\n"
    old = STATE_MD.read_text() if STATE_MD.exists() else head
    body = old[len(head):] if old.startswith(head) else "\n" + old
    STATE_MD.write_text(head + "\n" + "\n".join(lines) + "\n" + body)


# ---------- commit ----------

def commit(paths, msg):
    for attempt in range(4):
        try:
            pull()
            git("add", "--", *paths)
            if not git("diff", "--cached", "--name-only", "--", *paths, check=False).strip():
                log("nothing to commit")
                return True
            git("commit", "-q", "-m", msg + "\n\n" + CO_AUTHOR, "--", *paths)
            git("push", "-q", "origin", "HEAD:main")
            return True
        except RuntimeError as e:
            log(f"commit/push try {attempt + 1} failed: {e}")
            time.sleep(20)
    return False


def publish(ep, slug, week, day, hook, length, extra, res, do_commit):
    media = ROOT / "media" / f"explainer-{slug}.mp4"
    shutil.copy2(ROOT / "drafts" / slug / f"{slug}.mp4", media)
    if do_commit:
        pull()
    rows = {r["n"]: r for r in episodes()}
    write_row(rows[ep["n"]], week, day, hook, length)
    paths = sorted(set(extra) | {f"media/explainer-{slug}.mp4", "bot/explainers/SERIES.md",
                                 f"bot/explainers/{slug}.json", f"explainers/{slug}.txt"})
    texts = "".join((ROOT / p).read_text(errors="ignore") for p in paths
                    if not p.endswith(".mp4") and (ROOT / p).exists())
    if name_hits(texts):
        media.unlink()
        return False, "a committed file contains the owner's name"
    if not do_commit:
        return True, "built and copied to media/, not committed (--no-commit)"
    ok = commit(paths, f"explainer: ep{ep['n']} {slug} (episode factory, {res.get('gated_score')}/26)")
    return ok, "committed and pushed" if ok else "commit or push failed (files left in the working tree)"


# ---------- main ----------

def plan(count):
    rows = episodes()
    todo = [r for r in rows if not built(r["n"])][:count]
    out = []
    for ep in todo:
        nxt = next((r for r in rows if r["n"] == ep["n"] + 1), None)
        week, day, hook, length = fill_plan(rows, ep)
        out.append((ep, slug_for(ep), week, day, hook, length, nxt["title"] if nxt else "the end of the series"))
        ep.update(week=week, day=day, hook=hook, length=length)   # so the next one's slot follows this one
    return out


def add_lessons(slug):
    """Append the editor's drafts/<slug>/lessons.txt to lessons.md (pass or fail, lessons count)."""
    src = ROOT / "drafts" / slug / "lessons.txt"
    dst = AGENT_DIR / "lessons.md"
    if src.exists() and dst.exists():
        new = [l for l in src.read_text().splitlines() if l.startswith("- ") and not name_hits(l)]
        if new:
            with dst.open("a") as f:
                f.write("\n".join(new[:3]) + "\n")
            log(f"{slug}: added {len(new[:3])} lesson(s) to lessons.md")
        src.rename(src.with_suffix(".added"))


def build_one(item, do_commit):
    ep, slug, week, day, hook, length, next_title = item
    stamp = datetime.now().strftime("%Y%m%d-%H%M")
    snap = snapshot()
    reasons, res = [], {}
    resume_files(slug)
    try:
        run_editor(ep, slug, week, day, hook, length, next_title)
        ok, reasons, res = gate(ep, slug)
    except Exception as e:      # noqa: BLE001 - any crash is a failed episode, not a failed run
        ok, reasons = False, [f"factory error: {e!r}"[:300]]
    changed, _ = changed_since(snap)
    add_lessons(slug)
    score = res.get("gated_score", res.get("score"))
    if ok:
        ok, how = publish(ep, slug, week, day, hook, length, changed, res, do_commit)
        if not ok:
            reasons = [how]
    if ok:
        log(f"ep{ep['n']} {slug}: PASS {score}/26, {how}")
        return [f"- ep{ep['n']} {slug}: PASS {score}/26, posts {day} {post_date(week, day)}. {how}. "
                f"Weak: {str(res.get('weak', '')).strip()[:300]}"]
    keep = ROOT / "drafts" / slug / f"failed-{stamp}"
    roll_back(snap, changed, keep)
    if not res:     # stopped before it finished (limit, timeout, crash): the next run picks up these files
        (keep / "interrupted").write_text("; ".join(reasons) + "\n")
    (ROOT / "media" / f"explainer-{slug}.mp4").unlink(missing_ok=True)
    if res:
        keep.mkdir(parents=True, exist_ok=True)
        (keep / "factory-result.json").write_text(json.dumps(res, indent=1))
    log(f"ep{ep['n']} {slug}: FAIL ({'; '.join(reasons)}); files kept in {keep}")
    return [f"- ep{ep['n']} {slug}: FAIL, score {score}/26. {'; '.join(reasons)}. Nothing committed; "
            f"its slot ({day} {post_date(week, day)}) goes to the next ready episode. Files: drafts/{slug}/failed-{stamp}/"]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--count", type=int, default=2)
    ap.add_argument("--plan", action="store_true", help="print the plan and stop")
    ap.add_argument("--no-commit", action="store_true", help="build and gate, but do not commit or push")
    ap.add_argument("--publish", metavar="SLUG", help="commit + push an episode already built and passed")
    a = ap.parse_args()

    LOCK.parent.mkdir(parents=True, exist_ok=True)
    lock = LOCK.open("w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except BlockingIOError:
        log("another factory run holds the lock; exiting")
        return 0
    lock.write(str(os.getpid()))
    lock.flush()

    if not a.plan:
        try:
            pull()
        except RuntimeError as e:
            log(f"git pull failed, continuing on the local copy: {e}")

    if a.publish:
        slug = a.publish
        n = int(slug[1:3])
        item = next((i for i in plan(60) if i[0]["n"] == n), None)
        if not item:
            log(f"{slug}: not in the queue (already in media/?)")
            return 1
        ok, reasons, res = gate(item[0], slug)
        if not ok:
            log(f"{slug}: does not pass: {'; '.join(reasons)}")
            return 1
        extra = [f for f in (res.get("files") or []) if (ROOT / f).exists() and not f.startswith(("drafts/", "media/"))]
        ok, how = publish(item[0], slug, *item[2:6], extra, res, True)
        log(f"{slug}: {how}")
        return 0 if ok else 1

    todo = plan(a.count)
    log(f"factory run: {len(todo)} to build: " + ", ".join(f"ep{i[0]['n']} {i[1]}" for i in todo))
    if a.plan:
        for ep, slug, week, day, hook, length, nxt in todo:
            print(f"ep{ep['n']} {slug}: {ep['title']} | {day} {post_date(week, day)} | {hook} | {length} s | next: {nxt}")
        return 0
    lines = [f"## {datetime.now():%Y-%m-%d %H:%M} run"]
    if not todo:
        lines.append("- nothing to build: every SERIES.md episode has a video")
    for item in todo:
        lines += build_one(item, not a.no_commit)
    note(lines)
    if not a.no_commit:
        commit(["state/factory.md"], "state: episode factory run")
    log("factory run done")
    return 0


if __name__ == "__main__":
    sys.exit(main())
