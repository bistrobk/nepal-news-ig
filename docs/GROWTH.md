# Sparsha growth plan

Written 2026-12-01. Start point: 9 Instagram followers, 16 posts a day, cross-posting to Facebook and YouTube Shorts.

The idea: the bot does the work. Every Monday it writes `state/report.md`, a scorecard that says what worked. The owner reads it once a week (5 minutes) and does nothing else unless the report flags a problem.

## What the platforms reward (from the Nov 2026 research in `reports/`)

1. **Sends** (people forwarding a post to a friend) count most for reaching new people, then watch time, then likes per view.
2. **Repeating other outlets' news gets pushed down.** A page that only reposts headlines is treated as an aggregator. Our own cards, our own summaries and our own explainers count as original work.
3. **Carousels and Reels** reach the most people. Single images reach the least.
4. **Search matters.** Instagram reads the caption, so keywords like "Nepal visa fees" should come first. Use 5 hashtags or fewer.
5. **Facebook reaches about 4 times more people in Nepal** than Instagram, so Facebook is the main place to grow.

## Pathway

### Stage 0: measure (done 1 Dec)
- Weekly scorecard: followers, reach, shares, saves, likes, watch time, top 5 posts, results by category. It keeps a history in `state/growth.json`.
- **Blocked:** the Instagram token has no insights permission (API error #10), so every reach number reads 0. The owner has to fix this once (see "Owner jobs").

### Stage 1: December, goal 100 followers
- Done: every caption opens with search keywords, has a "send this to..." line that fits the story, and ends with a follow line.
- Done: every news Reel also goes to Facebook and YouTube Shorts.
- Next: post fewer news items a day (16 now) and only the strongest stories, so the page looks like an editor chose them and not a feed.
- Next: from 28 Dec, the "History of Nepal" explainers post on their own (Tue and Fri, 19:00 NPT).

### Stage 2: January, goal 500 followers
- A "Week in Nepal" carousel every Sunday (the top 5 stories of the week). This is the strongest format for saves and sends.
- Trial Reels: show each explainer to non-followers first.
- Use the scorecard to drop the categories that get no shares, and post more of the ones that do.
- Collabs: co-post explainers with 2 or 3 Nepali pages (diaspora, travel, student pages). This needs the owner to send one DM to each page.

### Stage 3: February to May, goal 2,000 followers
- TikTok live once the owner finishes the TikTok auth.
- YouTube uploads made public once the owner submits the YouTube audit form.
- Series hooks aimed at the diaspora (Gulf, Malaysia, Korea, Europe): visas, remittance, jobs.

## Weekly targets (shown in the scorecard)

| Measure | Target |
|---|---|
| Followers | +5% a week |
| Shares / reach | 1% or more |
| Saves / reach | 1% or more |
| Likes / reach | 3% or more |
| Reel average watch time | 5 s or more |

## Owner jobs (the only manual work)

1. **Once, about 5 minutes:** add the `instagram_manage_insights` permission to the Meta system-user token, make a new token, and replace the `IG_ACCESS_TOKEN` secret in GitHub. Without this the scorecard is blind.
2. **Once:** submit the YouTube audit form (`docs/YT_AUDIT_FORM.md`) and run the TikTok auth (`docs/TIKTOK_APP.md`).
3. **Weekly, 5 minutes:** read `state/report.md` on Monday.
4. **Optional:** DM 2 or 3 pages about Collabs.

## Rules that stay
- No AI footage of real events. Real photos are used with credits.
- Only the owner's own voice is cloned.
- The bot never pays for anything, never signs up for anything, and never messages anyone.
