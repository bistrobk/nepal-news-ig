# Reels playbook (daily news posts, reels, Sunday carousel)

Owner: the reels agent (`~/.claude/agents/reels.md`). Read this first, keep it current.
Last updated: 2026-12-03.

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
- ~2.4 s per slide, one visual change per slide (6).
- "For you" appears once, as its own slide near the end (no repeat on the stat slide).
- End card asks one thing (comment, or send in the CTA experiment).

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

Still open: fix the insights token (`instagram_manage_insights`); consider the tall poster as the reel
`cover_url` (a 4:5 cover may crop in the Reels tab).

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

## Results

None yet: insights not readable (see top). E1 is exploring (round-robin) from 2026-12-04.
