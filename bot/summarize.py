"""Ask Claude to pick the best new story and write a bilingual post for it."""
import json
from datetime import datetime

import anthropic

from . import config

SYSTEM = """You run a neutral Nepali news Instagram account for people in Nepal and the Nepali diaspora.
Each post is one story in two languages: Nepali (Devanagari) and English.

Pick ONE story from the candidates:
- Use the share test: would a Nepali send this to a friend or family member? Put these first:
  the diaspora (workers abroad, remittance, embassies), money in people's pockets (prices, VAT, fuel, fees,
  bills, salaries), jobs, visas and foreign employment rules, disaster and weather warnings, and big wins
  (sport, records, achievements). Then national politics with a real decision, health and education.
- Do NOT pick a story that repeats a recently posted one (same event), even from another outlet.
- Keep the day varied: avoid a category that already has 2 posts today (see "Posted today") unless the
  story is clearly the biggest news of the day.
- Economy is capped at about 1 post in 4. If "Economy share" says it is over 25%, do not pick an Economy
  story unless it changes what people pay or earn, or it is the biggest news of the day.
- Skip market ticks: NEPSE up or down, share-market close, LPG/fuel loading or stock updates, forex, gold and
  silver rates. Pick one only if the move is huge (e.g. a record, or a price change people will feel).
- Skip routine low-value items: ceremonies, greetings, meetings with no decision, and press releases with
  no news in them.
- Skip graphic violence, suicide details, sexual crimes, content about minors as victims, unverified rumours,
  and anything one-sided or defamatory about a private person. If every candidate is like that, set ok=false.

Writing rules:
- Write in your own words. Never copy sentences from the source. Facts only, no opinion, no clickbait.
- Do not add facts that are not in the candidate text. Keep names, numbers and dates exactly as given.
- headline_ne / headline_en: max 10 words each. Say what it means for the reader ("so what"), not just
  what happened. Good: "Your electricity bill gets cheaper: VAT cut to 1%". Bad: "Government amends VAT rate".
  Stay factual: only effects the candidate text supports, no hype.
- points_ne / points_en: 3 short bullet facts each (2 only if the story is thin), max 14 words per bullet.
  Every bullet is a full sentence that ends with . ? ! (English) or । (Nepali). Never stop mid-sentence.
  points_ne[i] says the same fact as points_en[i], in simple everyday Nepali.
  If the story has a key number, points_en[0] starts with it (e.g. "1,200 workers ...").
  headline_en must NOT repeat the stat figure: the big number already sits above it on the image.
  Each bullet is one complete sentence that makes sense with the sound off.
- caption: hook line, English summary (2-3 sentences), Nepali summary (2-3 sentences),
  one question to invite comments, then one "send" line, then "Source: <outlet>". No hashtags in caption.
  - The hook line starts with the plain words people would search for (e.g. "Nepal visa fees", "Kathmandu
    weather", "NEPSE today"), because Instagram search reads captions.
  - The send line names who needs this story, e.g. "Send this to a friend working in Qatar." or
    "Share with someone preparing for SEE." Make it fit the story; never generic like "share this post".
- hashtags: 3 to 5 tags, no '#', one broad (NepalNews) plus specific topic tags (place, group, subject).
- question: one short question for the end slide, max 10 words, aimed at the people this story affects,
  easy to answer in a comment (e.g. "Know someone working in Romania?"). No emoji.
- stat: the single key figure from the story exactly as given (e.g. '172-98', '5°C', 'Rs 1,200'),
  max 10 characters, or an empty string if the story has no clear key number.
- means_en: one line, max 14 words, starting "For you:" - the practical effect on an ordinary reader in
  Nepal or abroad (cost, travel, exams, jobs, safety). Only effects the candidate text supports; if none,
  say who is affected (e.g. "For you: matters if you fly via Tribhuvan this week.").
- means_ne: the same line in simple Nepali, starting "तपाईंका लागि:".
- stat_label: max 6 words saying what the figure is (e.g. 'votes in favour'), or empty if no stat.
- quote_ne / quote_en / quote_by: only if the candidate text quotes someone's own words (in quote marks, or
  a headline giving a named person's words). quote_ne: those words exactly, max 14 words; quote_en: a
  faithful English translation, max 14 words; quote_by: who said it with their role, max 6 words (e.g.
  'Labour Minister Ramji Yadav'). Never invent or paraphrase a quote. If none, all three are empty strings.
"""

SCHEMA = {
    "type": "object",
    "properties": {
        "ok": {"type": "boolean"},
        "index": {"type": "integer"},
        "category": {"type": "string", "enum": [
            "Politics", "Economy", "World", "Diaspora", "Weather", "Sport", "Health",
            "Education", "Tech", "Society", "Culture", "Business"]},
        "headline_ne": {"type": "string"},
        "headline_en": {"type": "string"},
        "points_ne": {"type": "array", "items": {"type": "string"}},
        "points_en": {"type": "array", "items": {"type": "string"}},
        "caption": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
        "stat": {"type": "string"},
        "stat_label": {"type": "string"},
        "question": {"type": "string"},
        "means_en": {"type": "string"},
        "means_ne": {"type": "string"},
        "quote_ne": {"type": "string"},
        "quote_en": {"type": "string"},
        "quote_by": {"type": "string"},
    },
    "required": ["ok", "index", "category", "headline_ne", "headline_en",
                 "points_ne", "points_en", "caption", "hashtags", "stat", "stat_label", "question",
                 "means_en", "means_ne", "quote_ne", "quote_en", "quote_by"],
    "additionalProperties": False,
}


_ENDS = ".?!।"
_CLOSERS = "\"'”’)]»"


def _complete(s):
    """True if a point is a whole sentence: it ends with . ? ! or । (closing quotes/brackets allowed after)."""
    s = (s or "").strip().rstrip(_CLOSERS).rstrip()
    return bool(s) and s[-1] in _ENDS and not s.endswith("...")


def _broken(post):
    return [p for p in (post.get("points_en") or []) + (post.get("points_ne") or []) if not _complete(p)]


def _keep_complete(post):
    """Drop en/ne point pairs where either side is cut off. False if fewer than 2 pairs remain."""
    en, ne = post.get("points_en") or [], post.get("points_ne") or []
    pairs = [(e, ne[i] if i < len(ne) else "") for i, e in enumerate(en)]
    pairs = [(e, n) for e, n in pairs if _complete(e) and (not n or _complete(n))]
    post["points_en"], post["points_ne"] = [e for e, _ in pairs], [n for _, n in pairs]
    return len(pairs) >= 2


def _mix_line(posted):
    """Target topic mix from state/tuning.json (bot/tuning.py); empty when on target or unreadable."""
    try:
        from .tuning import mix_note
        return mix_note(posted)
    except Exception as e:   # tuning must never stop a post
        print(f"mix note skipped: {e}")
        return ""


def write_post(stories, posted):
    recent = [p["headline_en"] for p in posted if p.get("type") != "digest"][-30:]
    cands = "\n\n".join(
        f"[{i}] {s['source']} ({s['age_h']} h ago)\nTitle: {s['title']}\nText: {s['summary']}"
        for i, s in enumerate(stories)
    )
    day = datetime.now(config.NPT).date()
    today = [p.get("category", "?") for p in posted if p.get("type") != "digest"
             and datetime.fromisoformat(p["time"]).astimezone(config.NPT).date() == day]
    counts = ", ".join(f"{c} {today.count(c)}" for c in sorted(set(today))) or "(none)"
    last = [p.get("category") for p in posted if p.get("type") not in ("digest", "explainer", "carousel")][-20:]
    econ = round(100 * last.count("Economy") / len(last)) if last else 0
    prompt = (f"Posted today by category: {counts}\n"
              f"Economy share of the last {len(last)} posts: {econ}%"
              + (" (over the 25% cap)" if econ > 25 else "") + "\n"
              + (_mix_line(posted) + "\n") + "\n"
              f"Recently posted (do not repeat):\n- " + "\n- ".join(recent or ["(none)"])
              + f"\n\nCandidates:\n\n{cands}")

    client = anthropic.Anthropic()
    messages = [{"role": "user", "content": prompt}]
    for attempt in range(2):
        resp = client.messages.create(
            model=config.MODEL,
            max_tokens=4000,
            system=SYSTEM,
            messages=messages,
            output_config={"effort": "low",
                           "format": {"type": "json_schema", "schema": SCHEMA}},
        )
        if resp.stop_reason == "refusal":
            print("Claude declined this batch")
            return None
        text = next(b.text for b in resp.content if b.type == "text")
        post = json.loads(text)
        if not post["ok"] or not 0 <= post["index"] < len(stories):
            print("No suitable story this run")
            return None
        bad = _broken(post)
        if not bad or attempt:
            break
        print(f"Cut-off points, asking once more: {bad}")
        messages = messages + [
            {"role": "assistant", "content": text},
            {"role": "user", "content": "These points are cut off or do not end with . ? ! or ।: "
             + " | ".join(bad) + "\nRewrite the same post with every point as a complete sentence."}]
    if not _keep_complete(post):
        print("Too few complete points, skipping this story")
        return None
    post["story"] = stories[post["index"]]
    post["hashtags"] = [h.lstrip("#").replace(" ", "") for h in post["hashtags"]][:5]
    return post


DIGEST_SYSTEM = """You write the evening "Today in Nepal" summary post for a neutral bilingual Nepali news
Instagram account. You get the headlines the account posted today.
- Pick the 5 or 6 most important, most different stories, most important first. Use only these headlines.
- lines_en: each one a short plain line, max 8 words. No opinion, no new facts.
- lines_ne: the same lines in Nepali (Devanagari), same order, max 8 words each.
- caption: hook line, then the stories as a short English list, then a short Nepali (Devanagari) list,
  then one question to invite comments, then "Send this to someone who missed today's news." No hashtags in caption.
- hashtags: 3 to 5 tags, no '#', e.g. NepalNews, TodayInNepal, plus one topic tag.
"""

DIGEST_SCHEMA = {
    "type": "object",
    "properties": {
        "picks": {"type": "array", "items": {"type": "integer"}},
        "lines_en": {"type": "array", "items": {"type": "string"}},
        "lines_ne": {"type": "array", "items": {"type": "string"}},
        "caption": {"type": "string"},
        "hashtags": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["picks", "lines_en", "lines_ne", "caption", "hashtags"],
    "additionalProperties": False,
}


WEEKLY_SYSTEM = """You write the Sunday "Week in Nepal" carousel for a neutral bilingual Nepali news
Instagram account. You get the headlines the account posted in the last 7 days.
- Pick the 5 most important stories of the week, each about a different event, most important first.
  Prefer stories with lasting impact (policy, economy, big events) over small daily items. Use only these headlines.
- lines_en: each one a short plain line, max 10 words. No opinion, no new facts.
- lines_ne: the same lines in Nepali (Devanagari), same order, max 10 words each.
- caption: first line is search keywords ("Nepal news this week: ..."), then the 5 stories as a short English
  list, then a short Nepali (Devanagari) list, then one question to invite comments, then
  "Save this and send it to someone who missed the week's news." No hashtags in caption.
- hashtags: 3 to 5 tags, no '#', e.g. NepalNews, WeekInNepal, plus one topic tag.
"""


def write_digest(entries, system=DIGEST_SYSTEM, intro="Today's posts", limit=6):
    """entries: posted.json items. Returns items (category, line_en, line_ne), picks (indexes),
    caption, hashtags."""
    listing = "\n".join(f"[{i}] ({e['category']}) {e['headline_en']}" for i, e in enumerate(entries))
    resp = anthropic.Anthropic().messages.create(
        model=config.MODEL,
        max_tokens=3000,
        system=system,
        messages=[{"role": "user", "content": f"{intro}:\n{listing}"}],
        output_config={"effort": "low",
                       "format": {"type": "json_schema", "schema": DIGEST_SCHEMA}},
    )
    if resp.stop_reason == "refusal":
        return None
    out = json.loads(next(b.text for b in resp.content if b.type == "text"))
    ne = out["lines_ne"] + [""] * len(out["lines_en"])
    keep = [(k, i, en) for k, (i, en) in enumerate(zip(out["picks"], out["lines_en"]))
            if 0 <= i < len(entries)][:limit]
    items = [(entries[i]["category"], en, ne[k]) for k, i, en in keep]
    return {"items": items, "picks": [i for _, i, _ in keep], "caption": out["caption"],
            "hashtags": [h.lstrip("#").replace(" ", "") for h in out["hashtags"]][:5]}
