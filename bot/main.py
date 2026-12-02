"""Entry point.

python -m bot.main prepare [--reel]   pick a story, draw media, write state/pending.json
python -m bot.main digest             today's summary card (evening), write state/pending.json
python -m bot.main weekly             Sunday 'Week in Nepal' carousel, write state/pending.json
python -m bot.main publish            post what prepare made, record it in state/posted.json
python -m bot.main dry-run [--reel]   prepare only, nothing is saved to state
python -m bot.main cleanup            delete media files older than KEEP_MEDIA_DAYS
python -m bot.main report             write state/report.md from Instagram insights
"""
import json
import os
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path

from . import config, fetch, render
from .poster import PALETTES

NPT = config.NPT


def caption_text(post):
    tags = " ".join(f"#{h}" for h in post["hashtags"])
    follow = f"Follow {config.HANDLE} for Nepal news in Nepali and English."
    return f"{post['caption'].strip()}\n\n{follow}\n\n{tags}"[:2200]


def prepare(reel=False, save=True):
    from .summarize import write_post
    stories, posted = fetch.fresh_stories()
    if not stories:
        print("Nothing new")
        return None
    post = write_post(stories, posted)
    if not post:
        return None
    config.MEDIA.mkdir(exist_ok=True)
    stamp = datetime.now(NPT).strftime("%Y%m%d-%H%M")
    img = config.MEDIA / f"{stamp}.jpg"
    theme = config.THEME
    if theme == "topic":  # hard news on navy, lighter topics on light
        theme = "navy" if post["category"] in config.NAVY_TOPICS else "light"
    elif theme == "mix":  # alternate navy / light, one post each
        theme = ("navy", "light")[len(posted) % 2]
    photo = None  # the story's own photo (og:image), shared by the card and the reel
    if (os.environ.get("CARD_PHOTOS", "1") == "1" or (reel and os.environ.get("REEL_PHOTOS", "1") == "1")) \
            and post.get("story", {}).get("link"):
        photo = fetch.og_image(post["story"]["link"], config.MEDIA / f"{stamp}-photo.jpg")
    if theme == "poster":  # big-number poster, colour rotates post by post (forest/bone/mint/vermilion)
        from .poster import poster, palette_for
        theme = palette_for(len(posted))
        post["no"] = len(posted) + 1
        poster(img, post.get("stat", ""), post["headline_en"], post.get("headline_ne", ""),
               label=f"No. {len(posted) + 1:03d} · {post['category']}",
               corner=datetime.now(NPT).strftime("%d %b").upper(), size=(1080, 1350), palette=theme)
        if os.environ.get("STORIES", "1") == "1":   # Story: news photo + "New reel: tap the profile"
            story = config.MEDIA / f"{stamp}-story.jpg"
            done = False
            if photo and photo.exists():
                try:
                    from .slides import story as story_slide
                    story_slide(story, str(photo), post["headline_en"], post["category"], theme)
                    done = True
                except Exception as e:
                    print(f"Photo Story failed, poster used: {e}")
            if not done:   # no photo: the tall poster (no arrow glyph, the mono font has none)
                poster(story, post.get("stat", ""), post["headline_en"], post.get("headline_ne", ""),
                       label=f"No. {len(posted) + 1:03d} · {post['category']}",
                       corner="NEW REEL" if (post.get("stat") or "").strip() else "NEW POST",
                       size=(1080, 1920), palette=theme)
            post["story_image"] = story.name
    else:
        render.card(post, img, theme, photo if os.environ.get("CARD_PHOTOS", "1") == "1" else None)
    post["theme"] = theme
    post["image"] = img.name
    # a Reel needs something to look at: the story photo or a big stat. Without either, a text-only
    # reel does badly, so the post goes out as the feed card instead.
    if (photo and photo.exists()) or (post.get("stat") or "").strip():
        audio_reel(post, img, stamp, tall=config.MEDIA / f"{stamp}-reel.jpg", photo=photo)
    else:
        print("No photo or stat: posting as a feed card, not a text-only reel")
    print(f"Prepared: {post['headline_en']} ({post['story']['source']})")
    if save:
        config.STATE.mkdir(exist_ok=True)
        config.PENDING_FILE.write_text(json.dumps(post, ensure_ascii=False, indent=1))
    else:
        print(caption_text(post))
    return post


def digest(save=True):
    """Evening 'Today in Nepal' card from what was posted earlier today (Nepal date)."""
    from .summarize import write_digest
    today = datetime.now(NPT).date()
    todays = [p for p in fetch.load_posted()
              if datetime.fromisoformat(p["time"]).astimezone(NPT).date() == today]
    if any(p.get("type") == "digest" for p in todays):
        print("Summary already posted today")
        return None
    entries = [p for p in todays if p.get("type") != "digest"]
    if len(entries) < 2:
        print(f"Only {len(entries)} posts today, no summary")
        return None
    out = write_digest(entries)
    if not out or len(out["items"]) < 2:
        print("No summary this run")
        return None
    config.MEDIA.mkdir(exist_ok=True)
    stamp = datetime.now(NPT).strftime("%Y%m%d-%H%M")
    img = config.MEDIA / f"{stamp}.jpg"
    sources = len({p["source"] for p in entries})
    render.digest_card(out["items"], img, sources)
    post = {"type": "digest", "category": "Digest", "headline_en": "Today in Nepal",
            "caption": out["caption"], "hashtags": out["hashtags"], "items": out["items"],
            "story": {"source": config.BRAND, "link": ""}, "theme": "navy", "image": img.name}
    audio_reel(post, img, stamp, mood="serious")   # headline slide + one slide per story
    print(f"Prepared summary of {len(out['items'])} stories")
    if save:
        config.STATE.mkdir(exist_ok=True)
        config.PENDING_FILE.write_text(json.dumps(post, ensure_ascii=False, indent=1))
    else:
        print(caption_text(post))
    return post


def weekly(save=True):
    """Sunday 'Week in Nepal' carousel: the week's top 5 stories from what we posted."""
    from .summarize import write_digest, WEEKLY_SYSTEM
    now = datetime.now(NPT)
    posted = fetch.load_posted()
    if any(p.get("type") == "carousel" and datetime.fromisoformat(p["time"]).astimezone(NPT).date() == now.date()
           for p in posted):
        print("Week in Nepal already posted today")
        return None
    since = now - timedelta(days=7)
    entries = [p for p in posted if p.get("type") not in ("digest", "explainer", "carousel")
               and datetime.fromisoformat(p["time"]).astimezone(NPT) >= since]
    if len(entries) < 5:
        print(f"Only {len(entries)} posts this week, no carousel")
        return None
    out = write_digest(entries, system=WEEKLY_SYSTEM, intro="This week's posts", limit=5)
    if not out or len(out["items"]) < 3:
        print("No weekly summary this run")
        return None
    items = [(*it, entries[i]["source"]) for it, i in zip(out["items"], out["picks"])]
    config.MEDIA.mkdir(exist_ok=True)
    stamp = now.strftime("%Y%m%d-%H%M")
    paths = [config.MEDIA / f"{stamp}-w{n}.jpg" for n in range(len(items) + 2)]
    dates = f"{since + timedelta(days=1):%d %b} - {now:%d %b %Y}"
    render.week_slides(items, paths, dates)
    post = {"type": "carousel", "category": "Week", "headline_en": "Week in Nepal",
            "caption": out["caption"], "hashtags": out["hashtags"], "items": out["items"],
            "story": {"source": config.BRAND, "link": ""}, "theme": "sparsha",
            "slides": [p.name for p in paths], "image": paths[0].name}
    print(f"Prepared Week in Nepal with {len(items)} stories")
    if save:
        config.STATE.mkdir(exist_ok=True)
        config.PENDING_FILE.write_text(json.dumps(post, ensure_ascii=False, indent=1))
    else:
        print(caption_text(post))
    return post


def audio_reel(post, img, stamp, tall=None, mood=None, seconds=9, photo=None):
    """Turn a still post into a short Reel with music (mood from the headline). For poster
    posts `tall` is a 1080x1920 copy of the poster that fills the frame; the 4:5 card stays
    the grid cover. Any failure leaves the post as a plain image."""
    from . import reel as motion
    vid = config.MEDIA / f"{stamp}.mp4"
    try:
        mood = mood or motion.mood(post)
        if tall:
            from .poster import poster
            poster(tall, post.get("stat", ""), post["headline_en"], post.get("headline_ne", ""),
                   label=f"No. {post['no']:03d} · {post['category']}" if post.get("no") else post["category"],
                   corner=datetime.now(NPT).strftime("%d %b").upper(), size=(1080, 1920), palette=post["theme"])
        from . import slides
        pics = slides.make(post, stamp, photo, tall)
        if len(pics) >= 2:   # headline + detail pictures in one Reel, ~2.4 s each
            try:
                render.slideshow(pics, vid, mood=mood, each=2.4 if len(pics) > 3 else 3.0)
            finally:   # the -bg/-fg layers only feed the animation; don't commit them
                for p in pics:
                    for extra in (p[:-4] + "-bg.jpg", p[:-4] + "-fg.png"):
                        Path(extra).unlink(missing_ok=True)
        elif tall:
            render.reel(tall, vid, seconds, mood=mood, tall=True)
        else:
            render.reel(img, vid, seconds, mood=mood)
        post["video"] = vid.name
        post["cover"] = img.name
        post["type"] = post.get("type") or "reel"
        print(f"Audio reel: {vid.name} ({mood})")
    except Exception as e:
        print(f"Audio reel failed, posting the image: {e}")


def publish():
    from . import publish as ig
    if not config.PENDING_FILE.exists():
        print("No pending post")
        return
    post = json.loads(config.PENDING_FILE.read_text())
    cap = caption_text(post)
    if post.get("slides"):
        media_id = ig.post_carousel([f"{config.MEDIA_BASE}/{s}" for s in post["slides"]], cap)
    elif post.get("video"):
        media_id = ig.post_reel(config.MEDIA / post["video"], cap,
                                video_url=f"{config.MEDIA_BASE}/{post['video']}",
                                cover_url=post.get("cover") and f"{config.MEDIA_BASE}/{post['cover']}")
    else:
        media_id = ig.post_image(f"{config.MEDIA_BASE}/{post['image']}", cap)
    if post.get("story_image"):   # a failed Story never blocks the feed post
        try:
            print(f"Story {ig.post_story(f'{config.MEDIA_BASE}/{post['story_image']}')}")
        except Exception as e:
            print(f"Story failed: {e}")
    posted = fetch.load_posted()
    other = crosspost_news(post, cap, posted)
    posted.append({
        "time": datetime.now(NPT).isoformat(timespec="minutes"),
        "id": media_id,
        "type": post.get("type") or ("reel" if post.get("video") else "image"),
        "category": post["category"],
        "headline_en": post["headline_en"],
        "headline_ne": post.get("headline_ne", ""),
        "source": post["story"]["source"],
        "link": post["story"]["link"],
        **other,
    })
    config.POSTED_FILE.write_text(json.dumps(posted[-600:], ensure_ascii=False, indent=1))
    config.PENDING_FILE.unlink()
    print(f"Published {media_id}")


YT_NEWS_PER_DAY = 4   # YouTube's free quota is ~6 uploads a day; leave room for explainers


def crosspost_news(post, cap, posted):
    """Same Reel to Facebook, YouTube Shorts and TikTok. Never blocks the Instagram post."""
    if not post.get("video"):
        return {}
    from . import crosspost
    today = datetime.now(NPT).strftime("%Y-%m-%d")
    yt_today = sum(1 for p in posted if p.get("time", "").startswith(today) and p.get("type") != "explainer"
                   and p.get("youtube") and not str(p["youtube"]).startswith("error"))
    only = [k for k in crosspost.PLATFORMS if k != "youtube" or yt_today < YT_NEWS_PER_DAY]
    try:
        return crosspost.post_all(config.MEDIA / post["video"], cap, only,
                                  yt={"ai_voice": False, "category": "25"})   # 25 = News & Politics
    except Exception as e:
        print(f"cross-post failed: {e}")
        return {}


def cleanup():
    # Use the date in the file name (YYYYMMDD-HHMM): a fresh CI checkout resets mtimes.
    cutoff = time.time() - config.KEEP_MEDIA_DAYS * 86400
    for f in config.MEDIA.glob("*"):
        if not f.is_file() or f.name == ".gitkeep":
            continue
        try:
            made = datetime.strptime(f.stem, "%Y%m%d-%H%M").replace(tzinfo=NPT).timestamp()
        except ValueError:
            made = f.stat().st_mtime
        if made < cutoff:
            f.unlink()
            print(f"deleted {f.name}")


def _n(x):
    return x if isinstance(x, (int, float)) else 0


def _pct(a, b):
    return f"{100 * a / b:.1f}%" if b else "-"


def report():
    """Weekly growth scorecard: account numbers, week-on-week change, per-post table."""
    from . import publish as ig
    rows = ig.recent_insights()
    acct = ig.account_stats()
    posted = {p["id"]: p for p in fetch.load_posted()}
    hist_path = config.STATE / "growth.json"
    hist = json.loads(hist_path.read_text()) if hist_path.exists() else []
    prev = hist[-1] if hist else {}

    reach = sum(_n(r.get("reach")) for r in rows)
    shares = sum(_n(r.get("shares")) for r in rows)
    saves = sum(_n(r.get("saved")) for r in rows)
    likes = sum(_n(r.get("like_count")) for r in rows)
    watch = [_n(r.get("ig_reels_avg_watch_time")) / 1000 for r in rows if r.get("ig_reels_avg_watch_time")]
    week = {"date": f"{datetime.now(NPT):%Y-%m-%d}", "followers": _n(acct.get("followers_count")),
            "account_reach": _n(acct.get("reach")), "profile_views": _n(acct.get("profile_views")),
            "posts": len(rows), "post_reach": reach, "shares": shares, "saves": saves, "likes": likes,
            "avg_watch_s": round(sum(watch) / len(watch), 1) if watch else 0}
    hist = [h for h in hist if h["date"] != week["date"]] + [week]
    hist_path.write_text(json.dumps(hist, indent=1) + "\n")

    def delta(k):
        if k not in prev:
            return ""
        d = week[k] - prev[k]
        return f" ({'+' if d >= 0 else ''}{round(d, 1)})"

    lines = ["# Weekly growth scorecard", "", f"Generated {week['date']} (Nepal time)", "",
             "| Measure | This week | Target |", "|---|---|---|",
             f"| Followers | {week['followers']}{delta('followers')} | +5% a week |",
             f"| Account reach | {week['account_reach']}{delta('account_reach')} | rising |",
             f"| Profile views | {week['profile_views']}{delta('profile_views')} | rising |",
             f"| Shares per 100 reach | {_pct(shares, reach)} | 1%+ |",
             f"| Saves per 100 reach | {_pct(saves, reach)} | 1%+ |",
             f"| Likes per 100 reach | {_pct(likes, reach)} | 3%+ |",
             f"| Avg Reel watch time | {week['avg_watch_s']}s{delta('avg_watch_s')} | 5s+ |",
             f"| Posts | {week['posts']} | |", ""]
    if not reach:
        lines += ["> Reach is 0 for every post: insights could not be read. Check the token has "
                  "`instagram_manage_insights` and see the workflow log for the API error.", ""]

    top = sorted(rows, key=lambda r: -(_n(r.get("shares")) * 3 + _n(r.get("saved")) * 2 + _n(r.get("reach")) / 100))[:5]
    lines += ["## Top 5 posts (shares, saves, reach)", ""]
    for r in top:
        p = posted.get(r["id"], {})
        lines.append(f"- {p.get('headline_en', (r.get('caption') or '')[:60])}: reach {_n(r.get('reach'))}, "
                     f"shares {_n(r.get('shares'))}, saves {_n(r.get('saved'))} ({r.get('permalink', '')})")

    by_cat = {}
    for r in rows:
        cat = posted.get(r["id"], {}).get("category", "?")
        by_cat.setdefault(cat, []).append(r)
    lines += ["", "## By category", "", "| Category | Posts | Avg reach | Shares/100 reach |", "|---|---|---|---|"]
    for cat, rs in sorted(by_cat.items(), key=lambda kv: -sum(_n(r.get("reach")) for r in kv[1]) / len(kv[1])):
        cr = sum(_n(r.get("reach")) for r in rs)
        lines.append(f"| {cat} | {len(rs)} | {cr // len(rs)} | {_pct(sum(_n(r.get('shares')) for r in rs), cr)} |")

    lines += ["", "## All posts", "",
              "| Date | Type | Category | Reach | Views | Likes | Saves | Shares | Watch s | Headline |",
              "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        p = posted.get(r["id"], {})
        w = r.get("ig_reels_avg_watch_time")
        lines.append(f"| {r['timestamp'][:10]} | {r.get('media_product_type', r['media_type'])} | "
                     f"{p.get('category', '?')} | {_n(r.get('reach'))} | {r.get('views', '')} | "
                     f"{r.get('like_count', '')} | {r.get('saved', '')} | {r.get('shares', '')} | "
                     f"{round(w / 1000, 1) if w else ''} | {p.get('headline_en', (r.get('caption') or '')[:50])} |")
    out = config.STATE / "report.md"
    out.write_text("\n".join(lines) + "\n")
    print(out.read_text())


if __name__ == "__main__":
    cmd = sys.argv[1] if len(sys.argv) > 1 else "dry-run"
    reel = "--reel" in sys.argv
    if cmd == "prepare":
        prepare(reel)
    elif cmd == "dry-run":
        prepare(reel, save=False)
    elif cmd == "digest":
        digest(save="--dry" not in sys.argv)
    elif cmd == "weekly":
        weekly(save="--dry" not in sys.argv)
    elif cmd == "publish":
        publish()
    elif cmd == "cleanup":
        cleanup()
    elif cmd == "report":
        report()
    else:
        print(__doc__)
