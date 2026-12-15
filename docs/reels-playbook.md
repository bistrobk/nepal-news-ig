# Reels playbook (daily news posts, reels, Sunday carousel)

Owner: the reels agent (`~/.claude/agents/reels.md`). Read this first, keep it current.
Last updated: 2026-12-16.

## Status of the numbers

Metrics cannot be read yet. The weekly report run on 2026-12-03 (09:54 UTC, run 47080660072) got
`(#10) Application does not have permission for this action` for every media and account insight.
`IG_INSIGHTS_TOKEN` lacks `instagram_manage_insights`. Until that is fixed: no scores, no bandit
decisions, every arm stays in explore mode. Nothing below is a measured result for this account.

## Findings (each with its source)

Strength key: **A** = platform statement or large study, **B** = large vendor dataset,
**C** = creator/blog claim, directional only.

1. **Sends per reach is the signal Instagram leans on most for reach, with watch time and likes
   per reach next.** Mosseri: "sends per reach correlate more ... with overall reach than anything
   else"; the rate counts, not the raw number. (A, quoted in
   [Social Media Today](https://www.socialmediatoday.com/news/instagram-chief-post-share-rates-key-driver-reach/),
   [Buffer algorithm guide](https://buffer.com/resources/instagram-algorithms/))
2. **Original content gets more distribution than reposts.** (A,
   [Social Media Today, Sept 2026](https://www.socialmediatoday.com/news/instagram-chief-shares-algorithm-insights-and-posting-tips/831326/))
3. **Reels win reach, carousels win engagement.** Reels get 1.36x the reach of carousels and 2.25x
   that of single images; carousels have the highest median engagement rate (6.9% vs 3.3% for
   reels, 4.4% images) and 109% more engagement per person reached. (B,
   [Buffer, data on 45M+ posts](https://buffer.com/resources/data-best-content-format-social-media/))
   Carousels also get about 9x the saves of single images. (B,
   [Metricool 2026 study](https://metricool.com/press-release-instagram-study-2026/))
4. **Instagram re-shows a carousel someone scrolled past, opened at slide 2.** So slide 2 is a
   second cover and must make sense alone. (A, Mosseri, reported by
   [ccstartup](https://ccstartup.com/blog/2024/10/21/why-instagram-carousels-sometimes-start-on-the-second-slide/)
   and [Planoly](https://planoly.com/blog/instagram-carousels-are-making-a-comeback))
5. **Most feed video is watched muted.** Meta's figure is about 85% of Facebook video with sound
   off; captions raised view time 12%. Every frame must work as text. (B, secondary:
   [Kapwing](https://kapwing.com/resources/subtitle-statistics),
   [3Play Media](https://www.3playmedia.com/blog/captions-increase-viewership-for-facebook-video-ads/),
   [Digiday](https://digiday.com/media/silent-world-facebook-video/))
6. **The decision to stay is made in the first 1-3 seconds; Instagram now shows "skip rate"
   (leaves within 3 s).** Short reels (7-15 s) hold the highest average retention; a visual change
   every 1.5-3 s helps. (C,
   [Metricool](https://metricool.com/instagram-reel-analytics/),
   [Opus](https://www.opus.pro/blog/ideal-instagram-reels-length)); Meta's own advice: "a strong
   hook or payoff". (A, [Meta creators](https://creators.facebook.com/reels-best-practices-tips-tricks))
7. **Reels UI covers the top ~14% and bottom ~35% of a 9:16 frame, and the like/comment/share
   column sits on the right.** Text there gets hidden. (B, Meta Ads guide figures via
   [Lilach Bullock](https://www.lilachbullock.com/instagram-reels-safe-zone/),
   [Sirency](https://www.sirency.com/blog/instagram-reels-safe-zone))
8. **The profile grid is now 3:4.** A 9:16 reel cover shows only the middle ~1013x1350 slice; a
   4:5 post loses a strip on each side. Text along the bottom edge gets cut. (B,
   [Kapwing](https://www.kapwing.com/resources/instagrams-new-grid-layout-size-and-dimensions-2025/),
   [Buffer size guide](https://buffer.com/resources/instagram-image-size/))
9. **Negative words lift clicks a little, sad words most; anger does nothing, fear and joy lower
   clicks.** Each negative word: +2.3% CTR. (A, Robertson et al., *Nature Human Behaviour* 2023,
   105k Upworthy headline tests, via
   [Nieman Lab](https://www.niemanlab.org/2023/03/negative-words-in-news-headlines-generate-more-clicks-but-sad-words-are-more-effective-than-angry-or-scary-ones/))
   Classic "clickbait" headlines show little or no effect in experiments. (A,
   [Stanford, POQ](https://pacscenter.stanford.edu/wp-content/uploads/2019/05/clickbait_POQ-71.pdf/))
10. **In Nepal, sensational headlines get more engagement (most of all comments) but cost trust.**
    300 Facebook headlines from Onlinekhabar, Kathmandu Post and Himalayan Times: 43% were
    sensational; readers then cross-check more and avoid repeat offenders. (A-, small survey,
    [NJDRS 2025](https://nepjol.info/index.php/njdrs/article/view/99390))
11. **Nepal's biggest social news page (Routine of Nepal Banda) wins on speed, 2-3 sentence posts,
    chat-style language and useful everyday info (schedules, appeals); it loses on sources, photo
    credits and 5W1H.** (A-, [Kathmandu Post, Feb 2026](https://kathmandupost.com/national/2026/02/16/what-routine-of-nepal-banda-gets-right-and-what-it-gets-wrong))
    Our room: same brevity and usefulness, plus the sourcing it lacks.
12. **Young audiences are social-first; social video use for news rose from 52% (2020) to 65%
    (2025).** (A, [Reuters Institute DNR 2025](https://reutersinstitute.politics.ox.ac.uk/digital-news-report/2025/dnr-executive-summary))
    Publishers who do well use a punchy hook, high content density and a peer-to-peer tone, and
    don't pretend to be something they aren't. (A, Vice/BBC/TNM editors,
    [Reuters Institute](https://reutersinstitute.politics.ox.ac.uk/news/how-go-viral-tiktok-and-elsewhere-and-keep-young-audiences-informed))
13. **South Asian explainers (Dhruv Rathee style) succeed by taking a topic people already care
    about but find confusing and resolving it with evidence; titles are often questions.** (C,
    [The Print](https://theprint.in/india/travel-vlogger-to-political-influencer-how-dhruv-rathee-is-adding-to-ringside-frenzy-this-election/2053782),
    [Al Jazeera](https://www.aljazeera.com/amp/features/2024/5/29/who-is-dhruv-rathee-from-modi-fan-to-indian-pms-most-formidable-critic))
14. **BBC News grew on Instagram with text on images and explainers.** (A-,
    [Press Gazette](https://pressgazette.co.uk/news/bbc-instagram-strategy-tiktok/))
15. **Cover claims (faces +38%, 3-6 words +31%) are unsourced.** Treat as ideas to test, not rules.
    (C, [Hootsuite](https://blog.hootsuite.com/instagram-reels-cover/),
    [Kapwing](https://www.kapwing.com/resources/7-tips-for-choosing-a-cover-photo-on-instagram/))
16. **Owner feedback, 4 Dec 2026: the daily news reel is "too fast"; asked for a photo post with
    music.** The Graph API cannot put music on a photo or carousel (app only), so the equivalent is a
    slow photo-slideshow reel. Measured on the last four reels before the change: 6-7 slides, 2.4 s
    hold with 0.35 s fades (a new slide every 2.05 s), 12.7-14.7 s long, 5.5-6.0 English words a
    second on screen (9.0-9.9 with the Nepali lines), busiest slide 6.8-10.2 words a second.
    (Owner direction; the pacing numbers are measured from our files, not from insights.)
17. **Subtitles should not run faster than about 160-180 words a minute (2.7-3 words a second);
    about 140 a minute (2.3/s) is often given as the comfortable rate.** (B, UK regulator guidance:
    [Ofcom access services guideline](https://www.ofcom.org.uk/siteassets/resources/documents/consultations/category-2-6-weeks/178126-review-of-access-services-code/associated-documents/provision-of-tv-access-services-guideline.pdf);
    [IBC paper on subtitle rate](https://ibc.org/the-impact-of-subtitle-display-rate-on-enjoyment-under-normal-television-viewing-conditions/1031.article))
    Our old reels ran about twice the upper limit; the calm slideshow test runs 2.4/s.

Gaps: no public data on Nepali-language reel retention, and Instagram pages themselves cannot be
read without a browser. Engagement counts for Kathmandu Post, Setopati, Onlinekhabar, BBC Nepali
and Al Jazeera reels were not collected this round.

## Design rules

### All formats
- **One idea per frame, readable muted** (5, 6). English first, Nepali under it.
- **Lead with the fact that changes something for the viewer**: a number, a price, a date, who is
  affected (1, 11). The "For you" line exists for this.
- **Calm, sad-leaning facts over alarm words.** No "shocking", no fear framing, no curiosity-gap
  teasers (9, 10). The headline says what happened.
- **Always credit the source on the image** (11): `SOURCE · <OUTLET>` in mono.
- **Minimum text size at 1080 px wide**: body 40 px, small print 24 px; mono labels 28-34 px.
- Our own look only (forest / bone / mint / vermilion, स badge). Never another outlet's style.

### Reels (1080x1920)
- **Safe band** (7, 8): all words between y=270 and y=1380 (`slides.SAFE_TOP/SAFE_BOT`, poster
  `foot = 0.72 h`); right margin 150 px (`slides.RPAD`). The handle/date footer may sit lower; it
  is decoration.
- **Frame 1 is the hook and shows at full strength from frame 0** (6): no fade-in on slide 0.
- **Calm slideshow is the default for the 08:00 and 18:00 reels** (16, 17): each slide holds 4-6 s
  by its text (`render.calm_hold`: 2.5 s + English words / 4.5, +0.6 s with a Nepali line),
  0.7 s cross-fades, a slow push-in (photo 4%, flat cards 2% about the middle of the safe band, so
  words stay inside it; never over 5%), words still over the moving photo. Reel 20-45 s; too
  long = cut story slides from the end, never speed up. Same music level; the 18:00 voice is
  ducked over it and never sped up (the reel is built long enough for it at 17:00).
- The old fast cut (2.4 s a slide) stays as the `fast` arm (`REEL_STYLE=fast`). 13:00 card-hour
  reels and the 21:00 digest still use it for now.
- One visual change per slide (6); slide 0 still shows at full strength from frame 0.
- "For you" appears once, as its own slide near the end (no repeat on the stat slide).
- End card asks one thing (comment, or send in the CTA experiment).
- **Look v3 (`bot/cards.py`, `reel_look="v3"`)**. History: v1 was "bland" and v2 "diverts from our
  channel theme" (owner, 4 Dec 2026). So v3 keeps v2's motion and variety in the house look.
  - House look on every slide, with the exact brand values from `poster.PALETTES["forest"]`:
    - forest ground with the soft glow (`poster.field`);
    - vermilion (255,74,43) progress line and dot;
    - mono kicker in mint (185,220,203);
    - bone (242,237,228) Noto text;
    - the स avatar and @handle footer.
    Every slide should look like it belongs with the live cards and explainer covers. No cream
    cards, no coloured question cards, no per-category colours.
  - One visual per slide, picked in this order:
    - hook photo;
    - stat number card;
    - quote card (only words the source quotes; `quote_ne/en/by` from summarize);
    - number card for the first point with a figure;
    - map (Natural Earth, public domain) for the first point that names a place;
    - photo points (og:image plus in-article photos from `fetch.article_images`), else a text card.
    The same photo never shows on back-to-back slides. A repeat photo is shown whole. No AI images.
  - Photos are bright and clear in the top ~52%. The words sit on a dark forest panel below, with a
    "PHOTO · SOURCE" tag on the photo.
  - The key word or number in each line is in house vermilion: a number first, then the hashtag
    phrase, then a name. The big figure is in bone with a vermilion dot, like the poster's big number.
  - Lines reveal one by one: a fade plus a 26 px rise over 0.3 s, 0.32 s apart. Slide 0 stays static.
  - The 18:00 voiced reel:
    - "For you" moves to slide 2, and its red rule and label show as the voice says "For you".
    - The 17:00 run guesses the timing at 2.8 words a second (`voice_cues`).
    - At 18:00 the clip is split at its pauses and each sentence is placed on its cue, never sped up.
  - A soft whoosh and tick at each cut, mixed low under the music (`render.SFX_GAIN` 0.22).
  - A source credit on every slide, including photo, map ("MAP · NATURAL EARTH") and "For you".
  - The E1 hook arms still work on the v3 hook. The fast arm is unchanged.
- **Music for the calm reels: `bot/beds.py`** (owner: "have a better collection of background music").
  - There are ten beds, all made in our own code, so there is no licence risk and Instagram has
    nothing to match. The bowl and bansuri layers use public-domain recordings
    (`assets/music/samples/LICENSES.md`).
  - Rotation rules (`beds.pick`):
    - never the bed used last;
    - prefer a bed of the story's mood that hasn't been used in 3 days;
    - sad news never gets an upbeat bed;
    - Diaspora news gets neutral, not folk.
  - `music_bed` is saved in the post and in posted.json, and the 18:00 voice remux rebuilds the
    same bed.
  - The music ducks under the voice through the existing sidechain (ratio 8).
  - The fast arm and the explainers keep `music.py` and `era.py`.

  | Bed | Mood | Key, tempo | Instruments | Source / licence |
  |---|---|---|---|---|
  | dusk-piano | serious | C minor, 68 | low piano, warm pad, one real bowl strike | own synthesis; bowl PD |
  | sarangi-lament | serious | E Bhairavi, 64 | sarangi-style bowed line, tanpura drone, pad | own synthesis |
  | low-strings | serious | B minor, 72 | plucked low ostinato, pad, slow dhimay-style drum | own synthesis |
  | bansuri-dawn | neutral | G major pent., 76 | real bansuri phrases, soft piano arpeggio, shaker | own synthesis; bansuri PD |
  | valley-pads | neutral | F major, 60 | ambient pads, synth singing-bowl pulses, drone | own synthesis |
  | santoor-rain | neutral | Bb major, 84 | quiet santoor 16ths over a pad | own synthesis |
  | tabla-pulse | neutral | C Dorian, 90 | light tabla theka, soft piano chords | own synthesis |
  | city-lofi | upbeat | E minor, 86 | lo-fi kick and hat, tabla "na", piano, sparse santoor | own synthesis |
  | madal-walk | upbeat | A Mixolydian, 100 | madal groove, santoor, plucked bass | own synthesis |
  | hill-folk | upbeat | D major, 104 | 6/8 jhyaure-style madal, flute, pluck, drone | own synthesis |

  Preview: `drafts/music-preview/daily-beds.m4a` (8 s of each bed in the order above, with a 1 s gap).

### Feed card / reel cover (1080x1350)
- Grid crops to 3:4 (8): keep words 84 px from the sides (already).
- Big stat or big title, headline, Nepali, "For you" bar, source, footer.

### Sunday carousel
- **Cover = one story in big type** (headline 60-92 px), the other stories named by topic, and
  "Swipe for all 5" (3).
- **Slide 2 stands alone** (4): "01 of 05 · Week in Nepal" next to the number.
- Close with save + send ask (1, 3).

## The metric (copied from reels.md)

Score each post 72 h after posting, against the account median for that post type:
- retention / avg watch % 40 (for cards and carousels, use reach-to-profile-visit or swipe-through
  instead, and say so)
- shares + saves 35
- comments 15
- likes 10

Each part is that post's value divided by the median, capped at 3, then weighted. A score over 100
beats the median. Run it as a bandit on one design choice at a time (hook type, cover style, length,
voice or no voice, text density). The first 8 posts of a new arm explore. After that, pick the best
arm 70% of the time. Stats come from the Instagram insights API using `IG_INSIGHTS_TOKEN` (GitHub
secret; weekly-report.yml). If the token lacks `instagram_manage_insights`, say so plainly and score
nothing. Never make up numbers.

## Experiment plan

One variable at a time. Arms are read from post keys by `bot/slides.py`; unset = baseline.

| # | Variable | Arms | Key | Main metric part |
|---|---|---|---|---|
| E1 | Reel hook (frame 1) | `headline` (baseline) · `stat` (big number over headline) · `impact` ("For you" line as the hook, headline small) | `post["arm_hook"]` | retention 40 (skip rate if available) |
| E2 | End-card ask | `comment` (baseline) · `send` ("Send this to someone it affects") | `post["arm_cta"]` | shares+saves 35, comments 15 |
| E3 | Reel length | 3 points vs 2 points (about 17 s vs 14 s) | needs `summarize.py` | retention |
| E4 | Cover style | stat card vs photo + headline cover | needs `main.py` cover choice | reach-to-profile-visit |
| E5 | Voice | music only vs voiceover | needs `main.py` | retention |
| E6 | Reel pace | `slideshow` (default from 4 Dec 2026) · `fast` (old 2.4 s cut) | `post["reel_style"]`, env `REEL_STYLE` | avg watch seconds, shares+saves |

Order: E1 first (biggest lever per finding 6), then E2. E1 only applies to posts with a photo;
`stat` falls back to `headline` when there is no stat, `impact` when there is no "For you" line.

Bandit rules: round-robin arms until each has 8 scored posts (explore). Then 70% best mean score,
30% split over the others. One experiment live at a time. Record arm per post.

### E1 status: LIVE (wired 2026-12-03, exploring, no scores yet)
- `bot/arms.py` holds the live experiment (`LIVE = E1, arm_hook, [headline, stat, impact]`) and the
  bandit. `main.prepare()` calls `set_arm()` just before `audio_reel()`, for every post that becomes
  a reel.
- Explore: the arm with the fewest posts in `state/posted.json` (ties go headline, stat, impact) until
  every arm has 8 *scored* posts. Then 70% best mean score, 30% the others (random order).
- An arm the post can't show is skipped: `stat` needs a stat, `impact` needs a "For you" line. Arms
  only change the photo hook slide, so a reel without a photo gets no arm (`arm_hook` unset, not
  counted). `slides.make` writes back the arm actually shown; a failed hook or failed reel clears it.
- The 18:00 voice reel reuses the 17:00 post, so it keeps the 17:00 arm.
- `publish()` writes `experiment`, `arm_hook` and `video_s` (reel length) to `state/posted.json`.
- Scorer: `python -m bot.main score` (runs in weekly-report.yml after the report,
  continue-on-error). Reads posts 72 h to 30 days old not read yet, freezes their raw numbers in
  `state/insights72.json`, rescores all vs the median of the same post type, writes
  `state/arm_scores.json` (per-post scores and per-arm n/mean). `pick()` reads that file.
  Retention = avg watch time / `video_s`. Cards and carousels have no watch time: their score uses
  the other three parts, re-weighted to 100. A median of 0: a 0 value scores 1, anything above it 3.
- Any insights error stops the run: nothing new is stored, status says `no permission` on #10.
- Known limits: (1) the weekly run reads posts at 3-10 days old, not exactly 72 h; a daily score step
  in post.yml would be truer (needs IG_INSIGHTS_TOKEN in that workflow). (2) The `stat` arm drops the
  separate stat slide, so its reels run ~2 s shorter; watch % (not seconds) handles part of this.
  (3) 18:00 reels also carry the voice; arms rotate across slots, so voice spreads over all arms.
- `arm_cta` stays unset (baseline `comment`) until E1 is decided. Then set `LIVE` to E2.
- From 4 Dec 2026 E1 runs on top of the calm slideshow (the hook slide is the same in both styles).
  E1 posts from 3-4 Dec were the fast cut; `reel_style` is saved per post so they can be split out.

### E6 status: owner default, recorded, not randomised
- The owner asked for slower reels, so `slideshow` is the default, not a bandit arm yet (only one
  experiment live at a time; E1 is live). Every reel saves `reel_style` in `state/posted.json`, and
  the scorer lists per-style n/mean in `state/arm_scores.json` (`arms.reel_style`; older reels
  count as `fast`).
- Watch % is unfair here: a 29 s reel will have a lower watch % than a 13 s one. Compare styles on
  average watch seconds and shares+saves too, not on the score alone.
- Before/after is the first read; a fair test needs `REEL_STYLE=fast` on some slots after E1.

Still open: fix the insights token (`instagram_manage_insights`); consider the tall poster as the reel
`cover_url` (a 4:5 cover may crop in the Reels tab).

## Auto-tuner (live from 2026-12-16, waiting for a working insights token)

The owner chose: the bot applies small tweaks itself inside hard limits, logs every change, and asks
only for big changes (new formats, design). Code: `bot/tuning.py`. Runs Mondays in weekly-report.yml
after `score`. Live settings: `state/tuning.json` (defaults in code if missing or out of bounds).
Log: `state/tuning-log.md`. The Monday `state/report.md` gets "What the bot changed this week" and
"Suggestions that need the owner" (max 3, big ideas only, never applied).

| Setting | Read by | Limit per week | Hard bounds |
|---|---|---|---|
| E1 hook weights | `arms.pick` (after 8 scored posts per arm) | 0.25 per arm | Gaussian Thompson sampling, prior = median post (100); 20% of picks spread evenly |
| 08:00 reel, 13:00 card start | `when.decide` | 30 min (limit 60) | reel 06:00-11:00, card 10:00-16:00, 60 min windows, 35 min apart, 17:00 voiceprep hour free. 18:00 voice reel, 20:30 digest, Sunday carousel, Tue/Fri explainer are fixed |
| Topic mix targets | `summarize.write_post` prompt line (soft) | 10 points per category | sums to 100; Economy never above 25% and never pushed up |
| Max hashtags | `main.caption_text` | 1 | 3-5; tag count saved per post as `n_tags` from 2026-12-15 |

Guardrails: no tuning when insights failed, when fewer than 10 posts were scored in the last 28 days,
or when the last tune was under 6 days ago. A group (arm, hour, category, tag count) needs 3+ scored
posts before it can move anything; a slot or tag count moves only on a 15-point lead; a category
moves only when its mean is 10%+ off the average. Never touched: design, formats, voice, brand.
When the stats token fails, the report's first line says so with the fix steps (docs/INSIGHTS_SETUP.md).

First change set (local dry run on the 49 posts scored 3 Dec, not applied because insights fail):
Diaspora 24 -> 28%, Politics 14 -> 13%, Economy 22 -> 21%, Sport 10 -> 9%, Society 8 -> 7%.
No hook, slot or hashtag change (too few scored posts).

## Changes log

- 2026-12-03: Safe-band layout for all reel slides and the tall poster (words y 270-1380, right
  margin 150); hook text moved up from the bottom (it sat under the caption and outside the grid
  crop); stat slide redrawn without the duplicate "For you"; tall title can use 6 lines; source
  credit sits under the words on tall frames; bigger small print (labels, source, chips, footers,
  "For you" on cards). Carousel cover redesigned (one big story + swipe cue), slide labels "01 of 05".
  Arm support added for E1 and E2 (inactive until main.py sets the keys). No scores yet.

- 2026-12-03: E1 wired live: `bot/arms.py` (bandit + 72 h scorer), `set_arm()` in `main.prepare()`,
  arm + reel length saved in `state/posted.json`, `score` step in weekly-report.yml. Tested on fake
  posts in a sandbox (rotation, stat fallback, 17:00/18:00 voice path, #10 failure, 70/30 split).

- 2026-12-04: Calm slideshow reel (owner feedback "too fast"): `render.slideshow_calm`,
  `render.calm_hold/calm_fit`, `slides.slide_texts`, `main.calm_plan`; default for 08:00/18:00
  (`REEL_STYLE`), old cut kept as `fast`. Push-in uses ffmpeg `perspective` (sub-pixel) because
  `zoompan` rounding made the words wobble about 0.5 px every 6 frames. 18:00: the 17:00 run sizes
  the reel for the voice (24 words / 2.8 w/s +15% + lead/tail); the voice is never sped up
  (`remux(max_tempo=1.0)`). Test on the 4 Dec 18:00 post: 6 slides, 29.0 s, holds 4.7/6.0/6.0/6.0/
  5.8/4.1 s, 2.4 English words a second on screen (was 12.7 s, 5.5/s).

- 2026-12-04: Look v2 (owner: "this looks bland"): `bot/cards.py` (new), `render.slideshow_v2`
  (layered slides, line reveals, cut sounds), `main.v2_reel/calm_plan_v2` (falls back to v1 calm,
  then fast), `fetch.article_images`, `voiceover.remux(cues, cuts)` + `sentence_bounds`, summarize
  quote fields, `reel_look` saved in posted.json. Test on the 4 Dec 18:00 post: 6 slides, 29.8 s
  (hook photo, For you, quote, photo, number "7", question); voice cues 0.4/4.4 s. Locally Nepali
  needs raqm: run with `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib` (Actions has it). This is a
  design change: compare v2 against older calm reels on watch seconds and shares+saves once the
  insights token works. No scores yet.

- 2026-12-04: Look v3 plus daily music beds. The owner said v2 "diverts from our channel theme" and
  asked for "a better collection of background music".
  - `cards.py` now uses the house theme: brand values from `poster.PALETTES["forest"]` and
    `poster.field`, vermilion highlights, mint kickers, and the forest "For you" and "YOUR TURN" cards.
  - New `bot/beds.py`: 10 synthesised beds with mood-matched rotation.
  - Wired into `render.slideshow_v2(bed=)`, `main.v2_reel` and `voiceover.remux(bed=)`. `music_bed`
    is saved in posted.json.
  - Panel height is fixed on the map and photo slides (the credit overlapped the last line).
  - Test on the 4 Dec 18:00 post: same 6 slides, 29.8 s, bed santoor-rain.
  - In a 40-reel simulation: no repeat back-to-back, no bed reused within 3 days, and never an
    upbeat bed for sad news.
  - No scores yet.

- 2026-12-16: Auto-tuner (`bot/tuning.py`, `state/tuning.json`, `state/tuning-log.md`, weekly-report.yml
  step). `when.py` reads slot start times (default 08:00/13:00, same decisions as before: a simulated week
  matched the old code exactly); `arms.pick` samples E1 hooks from the tuned weights once each arm has 8
  scored posts; `summarize` adds a topic-mix line to the prompt; `caption_text` caps tags; `publish` saves
  `n_tags`; the report opens with a plain "STATS ARE BROKEN" line and fix steps when insights fail.
  Not a design change. No scores yet.

## Results

None yet: insights not readable (see top). E1 is exploring (round-robin) from 2026-12-04.

2026-12-16: insights read fails with code 190 (token invalidated) since at least 15 Dec. The 49 posts
scored on 3 Dec (26-30 Nov, before E1) are the only numbers: reels median reach 58, cards 3; shares+saves
0.3 per 100 reach. No E1 arm post has been scored yet (30 posted).
