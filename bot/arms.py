"""Design experiments (docs/reels-playbook.md): pick an arm per post, score posts at 72 h.

One experiment live at a time (LIVE). Arms are picked as a bandit:
  explore  round-robin (fewest posts so far) until every arm has EXPLORE scored posts
  exploit  E1 (arm_hook): sample from state/tuning.json hook_weights (weekly Thompson sampling,
           20% explore floor, bot/tuning.py). Other experiments: best mean 70%, the rest 30%.
An arm the post cannot show (no stat, no "For you" line) is skipped for that post, and the arm
actually used is what gets recorded.

Score (same as bot/explainers/SERIES.md), per post vs the account median for that post type:
  retention 40 (reels: avg watch time / video length) · shares+saves 35 · comments 15 · likes 10
  each part = value / median, capped at 3; 100 = the median post.
If insights fail (#10 permission or any error), nothing is stored and nothing is scored.

python -m bot.main score     read 72 h insights, write state/arm_scores.json
"""
import json
import random
import statistics
from datetime import datetime, timedelta

from . import config

NPT = config.NPT
EXPLORE = 8          # scored posts per arm before the bandit exploits
BEST_SHARE = 0.7
LIVE = {"id": "E1", "key": "arm_hook", "arms": ["headline", "stat", "impact"]}
WEIGHTS = {"retention": 40, "shares_saves": 35, "comments": 15, "likes": 10}
CAP = 3.0
AGE_H = 72
INSIGHTS_FILE = config.STATE / "insights72.json"   # raw numbers, frozen at the first read >= 72 h
SCORES_FILE = config.STATE / "arm_scores.json"     # scores + per-arm summary (read by pick())


# ---------- picking ----------

def can_show(post, arm, photo):
    """Arms only change the photo hook slide (slides.hook); the stat and impact arms need content."""
    if not photo:
        return False
    if arm == "stat":
        return bool((post.get("stat") or "").strip())
    if arm == "impact":
        means = (post.get("means_en") or "").strip()
        body = means.split(":", 1)[1].strip() if means.lower().startswith("for you:") else means
        return bool(body)
    return True


def _load(path, default):
    try:
        return json.loads(path.read_text())
    except (OSError, ValueError):
        return default


def pick(post, posted, photo, rng=random):
    """Return (arm, mode) for this post, or (None, reason) when no arm applies."""
    key, arms = LIVE["key"], LIVE["arms"]
    ok = [a for a in arms if can_show(post, a, photo)]
    if not ok:
        return None, "no photo hook"
    summary = _load(SCORES_FILE, {}).get("arms", {}).get(key, {})
    scored = {a: summary.get(a, {}).get("n", 0) for a in arms}
    if all(scored[a] >= EXPLORE for a in arms):
        if key == "arm_hook":   # weekly Thompson weights with a 20% explore floor (bot/tuning.py)
            from . import tuning
            return tuning.hook_pick(ok, rng), "thompson"
        best = max(arms, key=lambda a: summary[a]["mean"])
        if rng.random() < BEST_SHARE:
            want = [best] + [a for a in arms if a != best]
            mode = "exploit"
        else:
            others = [a for a in arms if a != best]
            rng.shuffle(others)
            want = others + [best]
            mode = "explore 30%"
        return next(a for a in want if a in ok), mode
    # explore: the arm with the fewest posts so far (scored or not), ties in list order
    used = {a: 0 for a in arms}
    for p in posted:
        if p.get(key) in used:
            used[p[key]] += 1
    return min(ok, key=lambda a: (used[a], arms.index(a))), "explore"


# ---------- scoring ----------

class NoInsights(RuntimeError):
    pass


def _get(url, params):
    import requests
    r = requests.get(url, params=params, timeout=30)
    if not r.ok:
        raise NoInsights(f"{r.status_code} {r.text[:200]}")
    return r.json()


def fetch(media_id):
    """Raw numbers for one post. Raises NoInsights on any API error (never guesses)."""
    from . import publish as ig
    base = f"{config.IG_API}/{media_id}"
    m = _get(base, ig._params(fields="like_count,comments_count,media_product_type"))
    metrics = ["reach", "saved", "shares"]
    reel = m.get("media_product_type") == "REELS"
    if reel:
        metrics.append("ig_reels_avg_watch_time")
    data = _get(f"{base}/insights", ig._stat_params(metric=",".join(metrics))).get("data", [])
    vals = {d["name"]: ig._value(d) for d in data}
    missing = [k for k in metrics if vals.get(k) is None]
    if missing or m.get("like_count") is None or m.get("comments_count") is None:
        raise NoInsights(f"missing {missing or 'likes/comments'}")
    return {"likes": m["like_count"], "comments": m["comments_count"], "reach": vals["reach"],
            "saves": vals["saved"], "shares": vals["shares"],
            "watch_s": vals["ig_reels_avg_watch_time"] / 1000 if reel else None}


def _part(v, med):
    if v is None or med is None:
        return None
    if med <= 0:
        return 1.0 if v <= 0 else CAP
    return min(CAP, v / med)


def score_all(raw):
    """raw = {id: record}. Returns {id: {score, parts, ...}} vs the median of the same type."""
    def values(r):
        ret = None
        if r.get("watch_s") is not None:
            ret = r["watch_s"] / r["video_s"] if r.get("video_s") else r["watch_s"]
        return {"retention": ret, "shares_saves": r["shares"] + r["saves"],
                "comments": r["comments"], "likes": r["likes"]}
    vals = {i: values(r) for i, r in raw.items()}
    out = {}
    for i, r in raw.items():
        same = [vals[j] for j, q in raw.items() if q["type"] == r["type"]]
        parts, total, wsum = {}, 0.0, 0
        for k, w in WEIGHTS.items():
            pool = [v[k] for v in same if v[k] is not None]
            p = _part(vals[i][k], statistics.median(pool) if pool else None)
            if p is None:
                continue
            parts[k] = round(p, 3)
            total, wsum = total + p * w, wsum + w
        # cards have no watch time: the other parts are re-weighted to 100 (said in the playbook)
        out[i] = {"score": round(100 * total / wsum, 1) if wsum else None, "parts": parts,
                  "type": r["type"], "n_type": len(same), **{k: r.get(k) for k in ("time", "arm_hook", "arm_cta", "reel_style", "reel_look", "music_bed")}}
    return out


def summarize(scores):
    arms = {}
    for key in ("arm_hook", "arm_cta", "reel_style", "reel_look", "music_bed"):   # style, look (v3), bed
        by = {}
        for s in scores.values():
            if s.get(key) and s["score"] is not None:
                by.setdefault(s[key], []).append(s["score"])
        if by:
            arms[key] = {a: {"n": len(v), "mean": round(sum(v) / len(v), 1)} for a, v in by.items()}
    return arms


def run(posted=None, now=None, fetcher=fetch):
    """Read insights for posts that are >= 72 h old and not read yet; rescore; write state."""
    from . import fetch as feed
    posted = feed.load_posted() if posted is None else posted
    now = now or datetime.now(NPT)
    raw = _load(INSIGHTS_FILE, {})
    status, err, new = "ok", "", 0
    for p in posted:
        if p.get("id") in raw or not p.get("id") or p.get("type") not in ("reel", "image", "carousel"):
            continue
        try:
            age = (now - datetime.fromisoformat(p["time"])).total_seconds() / 3600
        except (KeyError, ValueError):
            continue
        if age < AGE_H or age > 24 * 30:
            continue
        try:
            r = fetcher(p["id"])
        except NoInsights as e:
            err = str(e)
            status = "no permission" if "(#10)" in err or "permission" in err.lower() else "error"
            print(f"Insights failed ({status}): {err}")
            print("Nothing scored. IG_INSIGHTS_TOKEN needs instagram_manage_insights." if status == "no permission"
                  else "Nothing scored this run.")
            break   # one failure = stop; never store partial or guessed numbers
        raw[p["id"]] = {**r, "type": p["type"], "time": p["time"], "age_h": round(age),
                        "video_s": p.get("video_s"), "arm_hook": p.get("arm_hook"), "arm_cta": p.get("arm_cta"),
                        "reel_style": p.get("reel_style") or ("fast" if p["type"] == "reel" else None),
                        "reel_look": p.get("reel_look"), "music_bed": p.get("music_bed")}   # reels before 4 Dec 2026: fast cut
        new += 1
    if status == "ok":
        INSIGHTS_FILE.write_text(json.dumps(raw, indent=1) + "\n")
    scores = score_all(raw)
    out = {"updated": now.isoformat(timespec="minutes"), "status": status, "error": err[:200],
           "experiment": LIVE["id"], "new": new, "arms": summarize(scores), "scores": scores}
    SCORES_FILE.write_text(json.dumps(out, indent=1) + "\n")
    print(f"Scores: {new} new, {len(scores)} total, status {status}")
    for key, arms in out["arms"].items():
        for a, s in arms.items():
            print(f"  {key}={a}: n={s['n']} mean={s['mean']}")
    return out
