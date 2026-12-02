# Explainer style bible (v2.1, 1 Dec 2026)

How a Sparsha explainer reel must look, move and be checked. Our reels are graphics only, with no camera footage, at 1080×1920 and 30 fps, 45–75 s long, in the Sparsha theme.

**Sources (techniques only):** the motion graphics of the Sam Ellis / Search Party channel (v1), and the early independent videos of the Johnny Harris channel (v2, the main target). We copy no footage, maps, art, music, logos or fonts. Skip his to-camera shots, because we have no camera.

**Reference frames** (outside the repo, not ours to publish), in `~/.claude/agents/editor-ref/`:
- Main look: `jh-burst-map.jpg` (year-by-year map build, 4 fps), `jh-sheet-paper.jpg`, `jh-sheet-size.jpg`, `jh-sheet-dateline.jpg`, `jh-sheet-grid.jpg`.
- Older v1 look: `strip.jpg`, `burst-map.jpg`, `burst-chapter.jpg`.

**Order of authority:** §0 hard rules, then the §9 rubric, then everything else. Where the map-explainer rules (§6–8) conflict with the general rules, the map rules win for map scenes.

---

## 0. Hard rules (any break means the reel does not ship)
1. **Shot list before render.** No render starts without a written shot list (§10). Check rhythm and variety on paper first.
2. **No still for over 2 s.** Something moves or arrives at least every 1.5 s, measured, not guessed.
3. **No empty blocks.** No shot where more than 60% of the frame is plain background for over 1 s. Every block has a subject (a map, a shape, a stat, an object). Ep2's empty temple block failed this.
4. **Never linear motion,** except dash offsets and slow push-ins.
5. **Nothing just appears.** Every element animates in (§4).
6. **At most 2 plain flat cards in a row** (title, chapter or text-on-background). The third shot must be a map, a shape or a chart.
7. **Texture is always on.** Every frame has a texture layer: paper grain, film grain or noise at 3–6% opacity. Flat digital green is not our look.
8. **Facts on screen come from sources,** named on screen or in the caption (SERIES.md rule).

## 1. Palette
- BG: deep forest `(11,42,31)`. Second plane (land on maps, card fill): about 12% lighter, `(24,66,52)`. Highlighted region: `(46,110,88)`.
- Paper (map scenes): cream `(236,226,204)` with stains and a darker vignette edge, over a dark forest or desk border.
- Ink: bone `(242,237,228)` on dark, near-black `(28,26,22)` on paper. Muted labels: `(110,133,121)`.
- One accent: vermilion `(255,74,43)`, for the subject of the scene. A second accent (`SECOND`, pale mint) is only for a compared item.
- At most **2 colours carry meaning** on any frame. Everything else is BG, paper or ink.

## 2. Type
- Titles: geometric sans, Bold, sentence case, left-aligned. Centre big text only for a single number or a chapter word.
- Labels: small caps or monospace, all caps, 26–32 px, tracked +40, in pills, black boxes or next to a pin stem.
- Year stamps: big serif, 160–240 px.
- Chapter number: `/ 03` (accent slash plus number in small mono) above a title of 2–4 words.
- Big stat: one number, 220–320 px, accent, with the unit underneath in ink at 48 px.

## 3. Rhythm (measured from 7 reference videos, first 4 min each)
| Source | Median shot | p90 | Cuts in first 30 s |
|---|---|---|---|
| Sam Ellis (3 videos) | 0.5–1.9 s | 6–12 s | 14–21 |
| JH: Britain centre of world | 0.79 s | 9.8 s | 24 |
| JH: Date Line | 0.67 s | 5.5 s | 26 |
| JH: US–Mexico | 1.38 s | 7.1 s | 0 (one long cold-open map) |
| JH: Russia size | 1.47 s | 7.9 s | 19 |

- **Two speeds, alternated.** A rapid montage of 0.5–1 s shots, then one long map build of 5–10 s that keeps building. Don't average them into steady 3 s shots. That is the slideshow look.
- **Hook (0–5 s):** at least **5 distinct shots**, or one map that visibly changes every ≤0.5 s. A slow single shot fails.
- **First 30 s:** at least **10 cuts or major changes** (a camera move, a new map state, a hard cut).
- **What counts as a shot or change:** a hard cut, a camera move of ≥15% scale or ≥200 px, a new map state (fill, year swap), or a new block. **These don't count:** text typing in, a caption changing, a slow push-in, a pulse.
- **Body:** one long build per act. Inside it, something new lands at least every 1.5 s (a pin, label, box, arrow or camera move).
- **On the word:** every cut or arrival lands on the noun it shows, within ±3 frames of the TTS word time.
- **Transitions:** mostly hard cuts. A diagonal wipe only into or out of a chapter card or the end card. No cross-dissolves, no whole-panel slide-ins.
- **Acts:** chapter cards split a 60 s reel into 2–3 acts, at about 15 s and 35 s. A 45 s reel may use one chapter card.

## 4. Motion
- **Easing:** pops use `easeOutBack` (overshoot 1.05–1.10). Moves use `easeOutCubic`. Exits use `easeInCubic` at 60% of the entrance time.
- **One hero move at a time.** Secondary elements follow with a stagger of 0.06–0.12 s.
- **Always alive:** the background map or field drifts 1–2% in scale per shot.
- **Exits are rare.** Usually the cut removes things. Animate out only when the same shot continues.

## 5. Building blocks
Each one animates in as described.

| Block | How it enters | Time |
|---|---|---|
| **Map** | Fades up from BG (0.4 s), then a slow push-in (1.00→1.06). The region of interest lightens on its beat. | 0.4 s |
| **Camera move** | Through the rig (§6). The new region lights up only after the camera settles. | 0.6–1.0 s |
| **Photo / painting pin** | A small framed cut-out (white 8 px border, 2–4° tilt) pops with overshoot (0→1.08→1.0), then a stem draws, then a label pill. | 0.25 + 0.15 + 0.3 s |
| **Key-person pin** | As a photo pin, in an accent diamond frame with diagonal hatching. | same |
| **Label pill** | Text types or decodes letter by letter (random glyphs settling left to right), about 25 chars/s. | ≤0.5 s |
| **Link line** | A dotted line draws A→B (animated dash offset) with a small arrowhead. | 0.5–0.8 s |
| **Chapter card** | Hard cut to paper or a flat accent field. `/ 03` types in, then the title. Hold 1.2–2.0 s, then hard cut out. | 2–3 s |
| **Line chart** | Frame and axes fade in, the line draws left to right, value tags pop as it passes. Mono caps title top-left, source underneath. | 1.0–1.5 s |
| **Bar chart** | Bars grow from the baseline, 0.06 s stagger. The subject bar is accent, the rest grey. | 0.8 s |
| **Bubble stat** | A circle with a number pops (overshoot) onto its region. Two can overlap to compare. | 0.3 s |
| **Big word** | Accent, heavy, 2 words max, slams in (1.15→1.0 in 4 frames). | 0.15 s |

## 6. Map camera (the "controller" rig)
- Everything on a map (fills, labels, pins, arrows, boxes) goes through **one camera transform**, `camera(scale, cx, cy)`. Overlays move with the map and never float.
- Each move sets its anchor on the target, then animates scale and position with `easeOutBack`, a ~3% overshoot, sometimes settling with a tiny zoom-out. Move time is 0.6–1.0 s.
- Base maps are minimal: no labels, no borders unless they carry meaning. We add our own labels.
- Vertical crop: tilt the paper map so north–south fills the height. Pan vertically more than horizontally.

## 7. Map blocks
| Block | How it works | Time |
|---|---|---|
| **Paper map** | The map sits on our own generated aged-paper texture (cream, stains, darker vignette) over a dark border, sometimes with a 5–10° perspective tilt. | — |
| **Year stamp** | A big serif year sits on the map. When it changes (a hard swap or a quick roll), the map state changes on the same frame. Use it for borders over time. Keep it in the upper third (y 260–700). | swap every 0.5–1.5 s |
| **Frame box** | A thin black rectangle snaps around the region the voice names, then jumps to the next. Use it instead of an arrow for a block-shaped region. | 2–4 frames |
| **Fill wipe** | A region fill wipes on left to right (mask 0→100%), with the stroke drawing just ahead. | 0.4–0.7 s |
| **Black-box label** | White condensed caps on a solid black (or accent) box on the map. A small red tag marks the subject. | pops in 3 frames |
| **Sweep arrow** | A thick red curved arrow draws along a bezier A→B, head last. Use it for armies, people or "this went there". | 0.5–0.8 s |
| **Marker** | A small solid octagon or circle pops with overshoot. Several stagger at 0.08 s. | 0.2 s |
| **Silhouette compare** | Flat white shapes on dark grey, no detail. Shape A appears, then B slides in beside it at true scale, with a red tag on each. | 0.5 s per shape |
| **Ranked list** | Rows of `NAME ..... value` in condensed caps on bars, one row per 0.15 s, the subject row highlighted. | 1 s |
| **Ink spread** | Territory grows as an organic red ink blob with a noisy edge, not a clean polygon. Use it for empire growth or invasion. | 1–2 s |
| **Grid draw** | Latitude and longitude lines draw one by one, with degree labels at the ends. | 0.1 s stagger |
| **Distance line** | A dotted line between two points, with the distance (`3.7 KM`) typed at the midpoint. | 0.5 s |
| **Archival still** | A B&W public-domain photo or painting with a heavy vignette, a slight push-in and film grain. | 1–2 s |

## 8. Titles and reel structure
- **Glitch-decode title:** wrong letters (`LI U VJQG`) settle into the real word, big and centred, with one word in an accent box.
- **Paint-stroke word:** the key word sits on a rough red brush stroke that wipes in under it, with the rest of the title above in condensed caps. Then cut to the same title over a grey map silhouette.
- **Chapter word:** one huge distressed word fills the frame over paper. Hold 1 s, then hard cut.

**A 45–75 s reel:**
| Time | What |
|---|---|
| 0–1.5 s | Hook line plus the first visual. A title effect or a mid-scene moment (per the episode's hook type in SERIES.md). |
| 1.5–5 s | 4–6 rapid shots (silhouette, year stamp, marker, archival still, map flash). |
| Each act | **One hero paper-map build of 6–10 s.** Stamps, boxes, fills and arrows arrive on the nouns, and the rig pushes between regions. |
| Between acts | A chapter card or chapter word (≤2 s). |
| Comparisons | Silhouette compare or ranked list. Time goes to year stamps. |
| Last 3–5 s | One-line answer, then the teaser for the next episode, then the end card. No dead air over 0.5 s. |

Safe area: keep the top 220 px and bottom 380 px free of key info. Captions are small pills near y≈1560 and must not cover pins. Move the pin up, not the caption.

## 9. Rubric (/26): ship at ≥21 with no 0s
Score each item honestly, with evidence (timestamps or frame numbers). If a measured item has no measurement, it scores 0.

| # | Item | 2 = pass | 1 | 0 | How to measure |
|---|---|---|---|---|---|
| 1 | Hook density | ≥5 distinct shots in 0–5 s | 3–4 | ≤2 | Cut list (`gt(scene,0.3)`) over 0–5 s, plus a 4 fps contact sheet to count rig moves |
| 2 | No dead holds | No gap >2.0 s between changes | one gap 2–3 s | any gap >3 s | Hold check (`gt(scene,0.003)`), list the gaps |
| 3 | Easing | All pops overshoot, all moves eased, no linear | 1–2 slips | stiff or linear moves | 0.2 s bursts at each hero move |
| 4 | On the word | ≥90% of cuts within ±3 frames of their noun | 70–89% | <70% | Compare cut frames with TTS word times |
| 5 | Colour | ≤2 meaning colours on every frame, accent only on the subject | 1 slip | often | Contact sheet |
| 6 | Typed labels | All labels type or decode in | most | faded or popped | Bursts |
| 7 | Coverage | ≥1 map with a rig move, ≥1 stat or chart, ≥1 chapter card | 2 of 3 | ≤1 | Shot list |
| 8 | Safe area | No key info in the top 220 / bottom 380 px, no overlaps, captions clear of pins | 1 slip | more | Contact sheet with safe-area lines drawn |
| 9 | Variety | No two adjacent shots use the same block, ≤2 flat cards in a row | 1 repeat | more | Shot list |
| 10 | Ending | Answer, teaser and end card, ≤0.5 s of silence at the end | 0.5–1.5 s | >1.5 s or missing | Audio tail plus the last frames |
| 11 | Hero map build | ≥1 per act, each ≥6 s, ≥2 overshoot rig moves | one, ≥5 s | none | Shot list plus a contact sheet over the build |
| 12 | Locked overlays | Nothing drifts against the map during moves | slight drift | floats | Bursts during camera moves |
| 13 | Two speeds | Montage and long build alternate, ≥10 changes in the first 30 s | 6–9 | ≤5, or steady pacing | Cut list over 0–30 s |

Items 2, 3 and 10 also need texture (rule 0.7) and no empty blocks (rule 0.3). A break of either caps the total at 20.

**Commands.** Use the ffmpeg at `.venv-tts/lib/python3.11/site-packages/imageio_ffmpeg/binaries/ffmpeg-macos-aarch64-v9.0`:
- Cuts: `ffmpeg -i X.mp4 -vf "select='gt(scene,0.3)',showinfo" -f null -`
- Holds: the same with `gt(scene,0.003)`. Any gap of more than 2 s between frames fails item 2.

**To build (scoring script):** `bot/score_reel.py X.mp4 --script <slug>.json`. It prints cuts in 0–5 s and 0–30 s, the hold gaps, median and p90 shot length, cut-to-word offsets, and the last-frame silence. It scores items 1, 2, 4, 10 and 13 itself, and the editor scores the rest by eye.

## 10. Shot list (required before every render)
One row per beat. Save it as `drafts/<slug>/shots.md`:

| t (s) | Word it lands on | Block | Motion | New? |
|---|---|---|---|---|
| 0.0 | "249 BC" | year stamp on paper map | stamp slams, rig push to Lumbini | cut |

Before you render, check on paper:
- 0–5 s has ≥5 "cut" rows.
- No gap of more than 1.5 s between rows.
- There is one hero build per act.
- No two adjacent rows use the same block.
- There are no more than 2 flat cards in a row.

## 11. Worked example: ep2 Lumbini (what not to repeat)
- **Shipped version, about 11/26.** Zeros on items 1, 2, 10, 11 and 13. The hook was one slow title. Holds ran 3–4 s, and the plain cards were all the same. There was no map build. The audio tailed off at the end.
- **v2 demo (e07f929), about 18/26.** A zero on item 11. The cuts were better, but the look was a flat green infographic. The temple block was mostly empty. The map was a static official outline with no rig move or year stamp.
- **Lessons.** Typing text is not a shot. Several plain cards in a row read as a slideshow. A real map with no camera rig is still a slide. Add the paper texture before judging the look.
