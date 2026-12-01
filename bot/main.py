"""Entry point.

python -m bot.main prepare [--reel]   pick a story, draw media, write state/pending.json
python -m bot.main digest             today's summary card (evening), write state/pending.json
python -m bot.main publish            post what prepare made, record it in state/posted.json
python -m bot.main dry-run [--reel]   prepare only, nothing is saved to state
python -m bot.main cleanup            delete media files older than KEEP_MEDIA_DAYS
python -m bot.main report             write state/report.md from Instagram insights
"""
import json
import os
import sys
import time
from datetime import datetime

from . import config, fetch, render
from .poster import PALETTES

NPT = config.NPT


def caption_text(post):
    tags = " ".join(f"#{h}" for h in post["hashtags"])
    return f"{post['caption'].strip()}\n\n{tags}"[:2200]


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
        if os.environ.get("STORIES", "1") == "1":   # same poster, tall, for the Story
            story = config.MEDIA / f"{stamp}-story.jpg"
            poster(story, post.get("stat", ""), post["headline_en"], post.get("headline_ne", ""),
                   label=f"No. {len(posted) + 1:03d} · {post['category']}",
                   corner="NEW POST ↓", size=(1080, 1920), palette=theme)
            post["story_image"] = story.name
    else:
        render.card(post, img, theme, photo if os.environ.get("CARD_PHOTOS", "1") == "1" else None)
    post["theme"] = theme
    post["image"] = img.name
    # every post goes out as a Reel: headline slide, key-point slides, then the poster
    audio_reel(post, img, stamp, tall=config.MEDIA / f"{stamp}-reel.jpg", photo=photo)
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
    if len(entries) < 3:
        print(f"Only {len(entries)} posts today, no summary")
        return None
    out = write_digest(entries)
    if not out or len(out["items"]) < 3:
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
            render.slideshow(pics, vid, mood=mood, each=2.4 if len(pics) > 3 else 3.0)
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
    if post.get("video"):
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


def report():
    from . import publish as ig
    rows = ig.recent_insights()
    posted = {p["id"]: p for p in fetch.load_posted()}
    lines = ["# Weekly Instagram report", "",
             f"Generated {datetime.now(NPT):%Y-%m-%d} (Nepal time)", "",
             "| Date | Type | Category | Reach | Views | Likes | Comments | Saves | Shares | Headline |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    by_cat = {}
    for r in rows:
        p = posted.get(r["id"], {})
        cat = p.get("category", "?")
        reach = r.get("reach") or 0
        by_cat.setdefault(cat, []).append(reach)
        lines.append(f"| {r['timestamp'][:10]} | {r['media_type']} | {cat} | {reach} | {r.get('views', '')} | "
                     f"{r.get('like_count', '')} | {r.get('comments_count', '')} | {r.get('saved', '')} | "
                     f"{r.get('shares', '')} | {p.get('headline_en', (r.get('caption') or '')[:50])} |")
    lines += ["", "## Average reach by category", ""]
    for cat, v in sorted(by_cat.items(), key=lambda kv: -sum(kv[1]) / len(kv[1])):
        lines.append(f"- {cat}: {sum(v) // len(v)} ({len(v)} posts)")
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
    elif cmd == "publish":
        publish()
    elif cmd == "cleanup":
        cleanup()
    elif cmd == "report":
        report()
    else:
        print(__doc__)
