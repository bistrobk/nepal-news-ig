# Auto-tuner log

Appended by `python -m bot.tuning` (weekly-report.yml, Mondays). Limits: bot/tuning.py.
Rules: docs/reels-playbook.md, "Auto-tuner".

## 2026-12-16 04:00 NPT (setup, local dry run, NOT applied)

- Live settings start at the defaults (08:00 reel, 13:00 card, 18:00 voice reel fixed; equal hook weights; 5 tags).
- Dry run on the 49 posts scored on 3 Dec (26-30 Nov), ignoring today's insights failure. It would change:
  - topic Diaspora: 24% -> 28% (n=6, mean 111 vs 95 for all)
  - topic Politics: 14% -> 13% (n=9, mean 86 vs 95 for all)
  - topic Economy 22% -> 21%, Sport 10% -> 9%, Society 8% -> 7% (rebalance, keeps the total at 100)
  - no change: hook weights (0 of 30 arm posts scored), 08:00 reel (2 posts at that time), 13:00 card
    (94 vs 94 before, 87 after), hashtags (tag count recorded from 15 Dec).
- Not applied: the live insights read fails (code 190, token invalidated). The first real tune runs on the
  first Monday after a new IG_INSIGHTS_TOKEN works.

## 2026-12-21 16:12 NPT

- Skipped: no data: insights failed (code 190, token invalidated).
- Suggestion for the owner: Format: reels reach 19x more people than cards (median 58 vs 3). Consider making the 13:00 card a reel or a carousel. Needs your OK (format change).
- Suggestion for the owner: Shares+saves are 0.3 per 100 reach (target 1+). A 'useful info' save card (fees, dates, how-to) is the usual fix. Needs your OK (new format).

## 2026-12-28 17:01 NPT

- Skipped: no data: insights failed (code 190, token invalidated).
