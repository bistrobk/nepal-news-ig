# Episode factory

Builds the next 2 "History of Nepal" explainers every week on the Mac, with no hand work.

## What runs when
- **Sundays 10:00 Mac time (Europe/Dublin)**: launchd job `com.bishnu.episode-factory`
  (`~/Library/LaunchAgents/com.bishnu.episode-factory.plist`, RunAtLoad false) runs
  `caffeinate -i scripts/tts-python -m bot.episode_factory`.
- The runner (`bot/episode_factory.py`):
  1. takes a lock (`~/Library/Caches/sparsha-factory.lock`), so two runs never overlap;
  2. `git pull --rebase --autostash`;
  3. picks the next 2 episodes in `bot/explainers/SERIES.md` that have no `media/explainer-h<NN>-*.mp4`;
  4. for each, runs a headless Claude Code session as the **editor** agent
     (`claude -p --agent editor --permission-mode dontAsk --permission-prompts none`, with a scoped
     `--allowedTools`: Read, Write, Edit, Glob, Grep and Bash only for `scripts/tts-python`,
     `scripts/ffmpeg`, `ls`, `mkdir`, `du`, `wc`, `sips`; git and web tools are denied; anything else is
     refused, never bypassed). It researches, writes `bot/explainers/<slug>.json`, voices it with the
     Chatterbox clone (`bot/explainer_voice.py`), writes the shot list, builds `bot/<look>.py`, renders
     (-14 LUFS), writes the caption `explainers/<slug>.txt`, self-scores the /26 rubric and writes
     `drafts/<slug>/factory-result.json`. Up to 4 h per episode;
  5. re-measures the render (`bot/factory_check.py`: LUFS, true peak, holds, end silence, length).
     Measured items can only lower the score;
  6. **pass** (score >= 22, no 0s, -14 +/-1 LUFS, 40-95 s, caption and script present, no owner name):
     copies to `media/explainer-<slug>.mp4`, fills the SERIES.md row, commits only that episode's files
     and pushes. `explainer.yml` then posts it in its Tue/Fri slot;
  7. **fail**: commits nothing for it, moves its files to `drafts/<slug>/failed-<stamp>/` and writes the
     reason to `state/factory.md`. The posting workflow takes the next ready episode, so a fail is just a
     missed slot. Next Sunday the factory tries that episode again.
- Ep 9 onward: if the SERIES.md row has no hook/length, the factory picks the least-used hook x length
  pair (there is no explainer bandit yet) and the next Tue/Fri slot.

## Commands
```
scripts/tts-python -m bot.episode_factory --plan          # what the next run would build
scripts/tts-python -m bot.episode_factory --no-commit     # build and gate, leave git alone
scripts/tts-python -m bot.episode_factory --publish <slug># commit + push an episode that passed
launchctl start com.bishnu.episode-factory                # run now
```

## How to stop it
```
launchctl unload ~/Library/LaunchAgents/com.bishnu.episode-factory.plist
```
To stop a run in progress: `pkill -f bot.episode_factory` and `pkill -f "claude -p"`.
To turn it back on: `launchctl load ~/Library/LaunchAgents/com.bishnu.episode-factory.plist`.

## Where to look
- Run log: `~/Library/Logs/sparsha-factory.log` (stray output: `sparsha-factory.out.log`).
- Results per run: `state/factory.md` (pass/fail, score, reason, what is weak).
- Per episode: `drafts/<slug>/` (shot list, renders, `factory-result.json`, the full editor transcript
  `factory-claude-<stamp>.jsonl`).

## Needs
The Mac awake and logged in on Sunday morning (a closed lid can still sleep it), Claude Code signed in,
the `.venv-tts` venv and `voice/ref_long.wav`.
