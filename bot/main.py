"""Entry point.

python -m bot.main prepare [--reel]   pick a story, draw media, write state/pending.json
python -m bot.main prepare --reel --voiceprep   17:00: same, plus voice_for/voice_text for the Mac voice job
                                      (at 18:00 `prepare --reel` reuses that post, with vo/<stamp>.wav if it came)
python -m bot.main digest             today's summary card (evening), write state/pending.json
python -m bot.main weekly             Sunday 'Week in Nepal' carousel, write state/pending.json
python -m bot.main publish            post what prepare made, record it in state/posted.json
python -m bot.main dry-run [--reel]   prepare only, nothing is saved to state
python -m bot.main cleanup            delete media files older than KEEP_MEDIA_DAYS
python -m bot.main report             write state/report.md from Instagram insights
python -m bot.main score              72 h scores per experiment arm -> state/arm_scores.json (bot/arms.py)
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
    from .tuning import max_tags
    tags = " ".join(f"#{h}" for h in post["hashtags"][:max_tags()])   # 3-5, tuned weekly
    follow = f"Follow {config.HANDLE} for Nepal news in Nepali and English."
    return f"{post['caption'].strip()}\n\n{follow}\n\n{tags}"[:2200]


VO = config.ROOT / "vo"     # voice clips the Mac pushes (scripts/daily_voice.py)
KEEP_VO_DAYS = 2
VOICE_WPS = 2.8   # voice D in scripts/daily_voice.py speaks about 2.8 words a second
# Reel style for the 08:00 and 18:00 reels (docs/reels-playbook.md): "slideshow" = calm photo
# slideshow, 4-6 s a slide (default since owner feedback, 4 Dec 2026); "fast" = the old ~2.4 s cut.
REEL_STYLE = os.environ.get("REEL_STYLE", "slideshow")


def voice_secs(text):
    """Room the voice needs on the reel: lead-in + spoken text (+15% margin) + tail."""
    from .voiceover import LEAD, TAIL
    return round(LEAD + len(text.split()) / VOICE_WPS * 1.15 + TAIL, 2)


def voice_text(post):
    """What the owner's voice says on the reel: the headline, then the 'For you' line."""
    head = post["headline_en"].strip().rstrip(".!?")
    means = (post.get("means_en") or "").strip()
    if means.lower().startswith("for you:"):
        means = "For you, " + means[8:].strip()
    text = f"{head}. {means}".strip()
    return text if text.endswith((".", "!", "?")) else text + "."


def voice_post(save=True):
    """18:00 reel: reuse the post the 17:00 voiceprep run made. If the Mac pushed its voice clip,
    put it on the reel (ducked music); if not, the reel goes out with music only.
    Returns None when there is no voiceprep post for today (then a normal prepare runs)."""
    if not config.PENDING_FILE.exists():
        return None
    post = json.loads(config.PENDING_FILE.read_text())
    if post.get("voice_for") != datetime.now(NPT).strftime("%Y-%m-%d"):
        return None
    stamp = post.get("voice_stamp")
    clip = VO / f"{stamp}.wav" if stamp else None
    if post.get("voiced"):
        print("Voice already on the reel")
    elif post.get("video") and clip and clip.exists():
        from . import reel as motion, voiceover
        out = config.MEDIA / f"{stamp}-vo.mp4"   # new name: raw.githubusercontent caches the old one
        # the calm slideshow never speeds the voice up: a long clip holds the last slide instead
        tempo = 1.0 if post.get("reel_style") == "slideshow" else voiceover.MAX_TEMPO
        # v2 calm reel: each sentence starts on its own slide (voice_cues), cut sounds kept (cut_s)
        if voiceover.remux(config.MEDIA / post["video"], clip, out, motion.mood(post), max_tempo=tempo,
                           cues=post.get("voice_cues"), cuts=post.get("cut_s"), bed=post.get("music_bed")):
            post["video"] = out.name
            post["voiced"] = True
    else:
        print("No voice clip: posting with music only")
    print(f"Prepared (from 17:00): {post['headline_en']}")
    if save:
        config.PENDING_FILE.write_text(json.dumps(post, ensure_ascii=False, indent=1))
    return post


def prepare(reel=False, save=True, voiceprep=False):
    if reel and not voiceprep and datetime.now(NPT).hour >= 18:
        post = voice_post(save)
        if post:
            return post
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
    extra = []   # the article's other real photos, for the calm v2 reel (one visual per slide)
    if reel and REEL_STYLE == "slideshow" and photo and post.get("story", {}).get("link"):
        extra = fetch.article_images(post["story"]["link"], config.MEDIA / stamp, first=photo)
    if theme == "poster":  # big-number poster, colour rotates post by post (forest/bone/mint/vermilion)
        from .poster import poster, palette_for
        theme = palette_for(len(posted))
        post["no"] = len(posted) + 1
        poster(img, post.get("stat", ""), post["headline_en"], post.get("headline_ne", ""),
               label=f"No. {len(posted) + 1:03d} · {post['category']}",
               corner=datetime.now(NPT).strftime("%d %b").upper(), size=(1080, 1350), palette=theme,
               means=post.get("means_en", ""), source=(post.get("story") or {}).get("source", ""))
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
        set_arm(post, posted, photo)
        style = REEL_STYLE if reel else "fast"   # 13:00 card-hour reels keep the old cut for now
        need = voice_secs(voice_text(post)) if voiceprep else 0.0   # 18:00 reel: room for the voice
        audio_reel(post, img, stamp, tall=config.MEDIA / f"{stamp}-reel.jpg", photo=photo,
                   style=style, min_secs=need, extra=extra)
        for p in extra:   # only the reel uses them; don't commit them
            p.unlink(missing_ok=True)
    else:
        print("No photo or stat: posting as a feed card, not a text-only reel")
    print(f"Prepared: {post['headline_en']} ({post['story']['source']})")
    if voiceprep:   # the Mac job reads these, says voice_text and pushes vo/<voice_stamp>.wav
        post["voice_for"] = datetime.now(NPT).strftime("%Y-%m-%d")
        if post.get("video"):
            post["voice_stamp"] = Path(post["video"]).stem
            post["voice_text"] = voice_text(post)
            print(f"Voice text: {post['voice_text']}")
        else:
            print("No reel, so no voice today")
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


def set_arm(post, posted, photo):
    """Live experiment (docs/reels-playbook.md, bot/arms.py): pick this reel's hook arm.
    The 18:00 voice reel reuses the 17:00 post, so it keeps the arm chosen here."""
    from . import arms
    arm, mode = arms.pick(post, posted, photo if photo and photo.exists() else None)
    if arm:
        post[arms.LIVE["key"]] = arm
        post["experiment"] = arms.LIVE["id"]
    print(f"Experiment {arms.LIVE['id']}: {arms.LIVE['key']}={arm} ({mode})")


def audio_reel(post, img, stamp, tall=None, mood=None, seconds=9, photo=None, style="fast", min_secs=0.0,
               extra=()):
    """Turn a still post into a short Reel with music (mood from the headline). For poster
    posts `tall` is a 1080x1920 copy of the poster that fills the frame; the 4:5 card stays
    the grid cover. Any failure leaves the post as a plain image.
    style "slideshow": calm photo slideshow (render.slideshow_calm), 4-6 s a slide by text length,
    at least min_secs long (the voice); "fast": the old ~2.4 s a slide cut (render.slideshow).
    The calm reel uses the v2 look (bot/cards.py: a different visual per slide, colour, lines that
    reveal, cut sounds) and falls back to the v1 calm slides, then the fast cut, if it fails."""
    from . import reel as motion
    vid = config.MEDIA / f"{stamp}.mp4"
    try:
        mood = mood or motion.mood(post)
        if tall:
            from .poster import poster
            poster(tall, post.get("stat", ""), post["headline_en"], post.get("headline_ne", ""),
                   label=f"No. {post['no']:03d} · {post['category']}" if post.get("no") else post["category"],
                   corner=datetime.now(NPT).strftime("%d %b").upper(), size=(1080, 1920), palette=post["theme"],
                   means=post.get("means_en", ""), source=(post.get("story") or {}).get("source", ""))
        from . import slides
        if style == "slideshow" and post.get("type") != "digest" and \
                v2_reel(post, stamp, vid, mood, [photo, *extra] if photo else [], min_secs):
            pics = []
        else:
            pics = slides.make(post, stamp, photo, tall)
        if not pics:
            pass   # v2 reel done
        elif len(pics) >= 2:   # headline + detail pictures in one Reel
            try:
                done = False
                if style == "slideshow":   # calm: 4-6 s a slide (owner feedback, 4 Dec 2026)
                    try:
                        durs = calm_plan(post, pics, tall, photo, min_secs)
                        render.slideshow_calm(pics, vid, durs, mood=mood)
                        post["reel_style"], post["slide_s"], done = "slideshow", durs, True
                    except Exception as e:
                        print(f"Calm reel failed, fast cut used: {e}")
                if not done:   # the old fast cut, ~2.4 s a slide
                    render.slideshow(pics, vid, mood=mood, each=2.4 if len(pics) > 3 else 3.0)
                    post["reel_style"] = "fast"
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
        post.pop("arm_hook", None)   # no reel, no hook arm
        post.pop("experiment", None)


def v2_reel(post, stamp, vid, mood, photos, min_secs=0.0):
    """Calm slideshow, v2 look (owner feedback 4 Dec 2026 on v1: "bland"). True when the reel is made."""
    from . import cards
    specs = []
    keep = {k: post.get(k) for k in ("arm_hook", "experiment")}
    try:
        corner = datetime.now(NPT).strftime("%d %b").upper()
        specs = cards.make(post, stamp, photos, voiced=bool(min_secs), corner=corner)
        durs = calm_plan_v2(post, specs, min_secs)
        from . import beds
        bed = beds.pick(post, stamp)   # rotating bed: story mood, never the last one, not within 3 days
        render.slideshow_v2(specs, vid, durs, mood=mood, bed=bed)
        post.update(reel_style="slideshow", reel_look="v3", music_bed=bed, slide_s=durs, cut_s=render.cut_times(durs),
                    slide_kinds=[s["kind"] for s in specs])
        print(f"Calm v3 reel: {[s['kind'] for s in specs]}, music {bed}")
        return True
    except Exception as e:
        import traceback
        print(f"Calm v2 reel failed, v1 calm used: {e}")
        traceback.print_exc()
        for k, v in keep.items():   # slides.make sets the arm again
            if v is None:
                post.pop(k, None)
            else:
                post[k] = v
        post.pop("voice_cues", None)
        return False
    finally:   # the layers only feed the animation; don't commit them
        for s in specs:
            for extra in [s["bg"], s["plate"], *[ln["png"] for ln in s["lines"]]]:
                Path(extra).unlink(missing_ok=True)


def calm_plan_v2(post, specs, min_secs=0.0):
    """Seconds per slide for the v2 calm reel, and line reveal times. Too long: key-point slides are
    cut from the end (never sped up). 18:00 voiced reel: the hook holds until the headline is said,
    "For you" (slide 2) holds for its sentence, its lines reveal as the voice reaches them, and
    post["voice_cues"] tells voiceover.remux where each sentence starts."""
    from .voiceover import LEAD
    fade = render.CALM_FADE
    durs = [render.calm_hold(s["words"], s["ne"]) for s in specs]
    fy = next((i for i, s in enumerate(specs) if s["kind"] == "foryou"), None)
    voiced = bool(min_secs)
    body = (post.get("means_en") or "").split(":", 1)[-1].split()
    if voiced:
        durs[0] = max(durs[0], round(LEAD + len(post["headline_en"].split()) / VOICE_WPS * 1.1 + 0.3, 2))
        if fy:
            durs[fy] = max(durs[fy], round(fade / 2 + 0.15 + (2 + len(body)) / VOICE_WPS * 1.15 + 0.8, 2))
    while render.calm_total(durs) > max(render.CALM_TOTAL[1], min_secs):
        story = [i for i, s in enumerate(specs) if i > 0 and s["story"]]
        if len(story) <= 1:
            break
        cut = story[-1]
        print(f"Calm reel too long: slide {specs[cut]['kind']} cut")
        for f in [specs[cut]["bg"], specs[cut]["plate"], *[ln["png"] for ln in specs[cut]["lines"]]]:
            Path(f).unlink(missing_ok=True)
        del specs[cut], durs[cut]
        fy = next((i for i, s in enumerate(specs) if s["kind"] == "foryou"), None)
    durs = render.calm_fit(durs, min_secs)
    starts = render.slide_starts(durs)
    cues = [LEAD]
    if voiced and fy:
        cue = round(starts[fy] + fade / 2 + 0.1, 2)
        cues.append(cue)
        local = cue - starts[fy]
        last = local
        for ln in specs[fy]["lines"]:
            if ln["voice"]:   # shown as the voice reaches its first word ("For you," = 2 words)
                ln["at"] = round(local + ln["wb"] / VOICE_WPS, 2)
            else:             # Nepali: right after the spoken lines
                ln["at"] = round(last + render.LINE_IN + 0.1, 2)
            last = ln["at"]
    if voiced:
        post["voice_cues"] = cues
    print(f"Calm v2 plan: {len(durs)} slides, {render.calm_total(durs)} s, holds {durs}"
          + (f", voice cues {cues}" if voiced else ""))
    return durs


def calm_plan(post, pics, tall, photo, min_secs=0.0):
    """Seconds per slide for the calm slideshow. Too long (over render.CALM_TOTAL[1]): drop story
    slides from the end (pics is cut in place) rather than speed up. Then stretch to fit the voice."""
    from . import slides
    durs = [render.calm_hold(w, ne) for w, ne in slides.slide_texts(post, pics, tall, photo)]
    if min_secs:   # the voice reads the headline first: hold the hook until it is said
        durs[0] = max(durs[0], round(0.4 + len(post["headline_en"].split()) / VOICE_WPS + 0.3, 2))
    while render.calm_total(durs) > max(render.CALM_TOTAL[1], min_secs):
        story = [i for i, p in enumerate(pics) if i > 0 and Path(p).stem.rsplit("-", 1)[-1][1:].isdigit()]
        if len(story) <= 1:
            break
        cut = story[-1]
        print(f"Calm reel too long: slide {Path(pics[cut]).name} cut")
        for extra in (pics[cut][:-4] + "-bg.jpg", pics[cut][:-4] + "-fg.png"):
            Path(extra).unlink(missing_ok=True)
        del pics[cut], durs[cut]
    durs = render.calm_fit(durs, min_secs)
    print(f"Calm reel: {len(durs)} slides, {render.calm_total(durs)} s, holds {durs}")
    return durs


def publish():
    from . import publish as ig, tuning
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
        **{k: post[k] for k in ("experiment", "arm_hook", "arm_cta", "reel_style", "reel_look", "music_bed") if post.get(k)},
        "n_tags": min(len(post.get("hashtags") or []), tuning.max_tags()),
        **video_secs(post),
        **other,
    })
    config.POSTED_FILE.write_text(json.dumps(posted[-600:], ensure_ascii=False, indent=1))
    config.PENDING_FILE.unlink()
    print(f"Published {media_id}")


def video_secs(post):
    """Reel length, so the scorer can turn avg watch time into watch %."""
    if not post.get("video"):
        return {}
    try:
        import imageio_ffmpeg
        from .voiceover import _secs
        return {"video_s": round(_secs(imageio_ffmpeg.get_ffmpeg_exe(), config.MEDIA / post["video"]), 2)}
    except Exception as e:
        print(f"video length unknown: {e}")
        return {}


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
    # Use the date in the file name (YYYYMMDD-HHMM...): a fresh CI checkout resets mtimes.
    for folder, days in ((config.MEDIA, config.KEEP_MEDIA_DAYS), (VO, KEEP_VO_DAYS)):
        cutoff = time.time() - days * 86400
        for f in folder.glob("*"):
            if not f.is_file() or f.name == ".gitkeep":
                continue
            try:
                made = datetime.strptime(f.stem[:13], "%Y%m%d-%H%M").replace(tzinfo=NPT).timestamp()
            except ValueError:
                made = f.stat().st_mtime
            if made < cutoff:
                f.unlink()
                print(f"deleted {folder.name}/{f.name}")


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
    if not reach:   # loud first line, with the fix steps (bot/tuning.py, docs/INSIGHTS_SETUP.md)
        from .tuning import insights_alert
        lines = [insights_alert(ig._errors[0] if ig._errors else "reach is 0 for every post"), ""] + lines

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
        prepare(reel, voiceprep="--voiceprep" in sys.argv)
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
    elif cmd == "score":
        from . import arms
        arms.run()
    else:
        print(__doc__)
