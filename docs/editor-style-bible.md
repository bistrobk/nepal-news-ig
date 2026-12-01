# Explainer style bible (v1, 1 Dec 2026)

This style is studied from the motion graphics of the Sam Ellis / Search Party channel on YouTube. We copy the **techniques only**: no footage, art, music, logo or fonts. Our reels contain graphics only, with no camera footage, at 1080×1920 and 30 fps, 45–75 s long, in the Sparsha theme.

Reference frames (kept outside the repo, not ours to publish): `~/.claude/agents/editor-ref/strip.jpg`, `burst-map.jpg`, `burst-chapter.jpg`, with notes below.

## 1. Palette (already the Sparsha theme)
- BG: deep forest `(11,42,31)`. Second plane (land on maps, card fill): about 12% lighter, `(24,66,52)`. Highlighted region: `(46,110,88)`.
- Ink: bone `(242,237,228)`. Muted labels: `(110,133,121)`.
- One accent only: vermilion `(255,74,43)`, for the subject of the scene. A second accent (`SECOND`, pale mint) is used only for a compared item.
- Rule: at most **2 colours** carry meaning on any frame. Everything else is BG or ink.

## 2. Type
- Titles use a geometric sans, Bold, sentence case, left-aligned. Do not centre big text unless it is a single number.
- Labels use small caps or monospace, all caps, 26–32 px, tracked +40, set in pills or next to a pin stem.
- Chapter number: `/ 03` (accent slash plus number in small mono) above a title of 2–4 words.
- Big stat: one number, 220–320 px, accent colour, with the unit underneath in ink at 48 px.

## 3. Building blocks (each must animate in; nothing simply appears)
| Block | How it enters | Time |
|---|---|---|
| **Map** | Fades up from BG (0→1 over 0.4 s), then a slow push-in (scale 1.00→1.06 over the shot). The region of interest lightens on its beat. | 0.4 s |
| **Camera move** | Pan or zoom between two places with ease-in-out (cubic). Never linear. The new region lights up only after the camera settles. | 0.6–0.9 s |
| **Photo pin** | A small framed cut-out (white 8 px border, slight 2–4° tilt) pops in with overshoot (scale 0→1.08→1.0). Then a stem draws down, then a label pill. | 0.25 + 0.15 + 0.3 s |
| **Key-person pin** | Same as a photo pin, but in a rotated-square (diamond) frame in accent with diagonal hatching. | same |
| **Label pill** | Text **types/decodes** in letter by letter (random glyphs settling left to right), at about 25 chars/s. | ≤0.5 s |
| **Link line** | A dotted line draws from A to B (dash offset animates) with a small arrowhead at the end. | 0.5–0.8 s |
| **Chapter card** | Hard cut to flat BG (or a full accent field). The `/ 03` number types in, then the title types in. Hold 1.2–2.0 s, then hard cut out. | 2–3 s total |
| **Line chart** | The frame and axes fade in, the line draws left to right, and value tags pop at each point as the line passes. The title is mono caps at top-left, with a source line underneath. | 1.0–1.5 s |
| **Bar chart** | Bars grow from the baseline with a 0.06 s stagger; the subject bar is in accent and the rest are grey. | 0.8 s |
| **Bubble stat** | A circle with the number inside pops (overshoot) onto the region it describes; two bubbles can overlap to compare. | 0.3 s |
| **Big word over image** | Accent, heavy weight, 2 words maximum, slams in (scale 1.15→1.0, 4 frames). | 0.15 s |

## 4. Edit rhythm (measured from 3 videos, first 4 min)
- Shot length: median **0.5–1.9 s**, mean 2–5 s. The 90th percentile is 6–12 s, and those are the long animated map shots.
- **Hook (first 5 s): a new visual every 0.7–1.2 s.** There are 14–21 cuts in the first 30 s.
- Body: one animated "build" shot of 4–10 s per idea, where elements keep arriving on the voice beats. Something new lands at least every **1.5 s**: a pin, a label, a line or a camera move. Never hold a static frame for more than 2 s.
- Every cut or new element lands **on a word**: the noun it shows, within ±3 frames of that word in the TTS word timings.
- Transitions: mostly **hard cuts**. Use a diagonal wipe only into or out of a chapter card or the end card. No cross-dissolves, and no slide-ins of whole panels.
- Use chapter cards to split a 60 s reel into 2–3 acts, at about 15 s and 35 s.

## 5. Motion rules
- Easing: entrances `easeOutBack` (overshoot 1.05–1.10) for pops and `easeOutCubic` for moves; exits `easeInCubic`, at 60% of the entrance time. **Never linear**, except for the dash offset and the slow push-in.
- One hero move at a time. Secondary elements may follow with a stagger of 0.06–0.12 s.
- Motion keeps going: the background map or field is always drifting slightly, at 1–2% scale per shot.
- Exits are rare: usually the cut removes things. Animate an element out only when the same shot continues.

## 6. Vertical (9:16) adaptations
- Keep the safe area: top 220 px and bottom 380 px are kept clear of key info (UI and captions).
- Maps are cropped tall, so the camera pans vertically more than horizontally.
- Captions are small pills near y≈1560 and must not cover pins. Move the pin up rather than the caption.

## 7. Self-critique rubric (score each 0–2; ship at ≥16/20, with no 0s)
1. Hook: is there a new visual every ≤1.2 s in the first 5 s?
2. Is there no static hold over 2 s anywhere? (Check with the frame-diff tool.)
3. Does every element enter with easing and overshoot where it should? Is there no linear motion?
4. Do cuts and arrivals land on the spoken word (±3 frames)?
5. Do at most 2 meaning colours appear per frame, with accent used only for the subject?
6. Are labels typed or decoded, not faded?
7. Is there at least one map/camera move, one chart or stat, and one chapter card?
8. Is text inside the safe area, with no overlaps, and do captions avoid pins?
9. Variety: are no two adjacent shots built from the same block?
10. Does the end card match the theme, with no dead air over 0.5 s at the end?
