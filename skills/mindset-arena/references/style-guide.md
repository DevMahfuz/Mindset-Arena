# Style guide — "Mindset Arena" shorts

Distilled from frame-by-frame and audio analysis of five reference shorts (Varkyn "Who Escapes Prison / The Fire", MindFrame "The Mine / 365 Days on One Bar", vishal king "Who Reaches the Top"). Use this as the north star when writing storyboards.

## Format
- Vertical 1080×1920, 30–50 s (sweet spot 32–38 s), 30 fps renders fine (references are 60 fps; pass `--fps 60` if asked).
- No narration. Story is told by motion, on-screen speech text, lane labels and rank badges.
- Loop-friendly: ends on a title swap ("WHICH ONE ARE *YOU?*") and a fade, which invites comments ("I'm discipline!").

## Layout
- **Header (top ~250 px):** big bold uppercase question, 1–2 lines, last word(s) in an orange/gold accent. "WHO ESCAPES / *PRISON?*", "WHO REACHES THE *DIAMONDS?*". At the ending it swaps to "WHICH ONE ARE *YOU?*".
- **Lanes:** 3–4 horizontal strips stacked (one per mindset), equal height, thin black gaps. Each lane is the *same* environment and challenge with slight variations, so the viewer compares behaviour. A small coloured label sits top-left ("● DISCIPLINE"). Rank badges are appended when someone finishes ("· 1ST", "· 3RD · 1 SAVED").
- **Stage layout (alternative):** one big shared scene (e.g. three figures on one pull-up bar) with a HUD on top: "DAY 1" and per-mindset counters that tick up; full-screen black cards "30 DAYS LATER" for time jumps.
- Bottom ~160 px stays black (YouTube Shorts UI safe zone).

## Character design
- Classic stick figure: filled circle head, thick round-capped limbs (~1/3.5 of head diameter), no hands/feet, no face by default. Sometimes one eye or a manic grin (Madness).
- **Colour = personality:**
  - Motivation: yellow `#F7C31B` (bright start, quits, turns grey)
  - Discipline: blue `#2E6BFF` (calm, steady, usually wins or saves others)
  - Obsession: red `#EE2A3C`, often with a red glow aura (relentless, self-destructive, sometimes wins at a cost)
  - Madness/Insanity: lime `#A6EB1F` (laughs, takes absurd shortcuts, oddly succeeds)
  - Mania: black body with red outline; Anger: pink-red; Purpose: cream white with warm glow (the "true winner" twist); Ego: red with crown; bystanders: grey.
- Three render styles: **flat** (solid colour, Varkyn), **white** (white body + coloured glow, MindFrame), **neon** (white core + strong coloured glow on black), **outline** (dark body, coloured edge).
- A character who gives up desaturates to grey; often the whole lane goes grey.

## Animation style
- Snappy 2D rig animation: clear key poses, short eased transitions (~0.2 s), procedural cycles (walk, run, swing, punch, pull-up, climb, crawl).
- Personality through tempo: Motivation starts fast then slows (tired walk, sit, despair). Discipline uses a medium constant rhythm (pickaxe 0.8 s per swing), pauses to think, never panics. Obsession uses a frantic rhythm (0.3–0.5 s), shakes, collapses, keeps crawling. Madness is erratic: looks around, laughs, does something shocking, then breezes through.
- Camera is static per lane; impacts give a short lane shake. Flash frames punctuate big moments (label switch "INSANITY", final reveal).

## Environments (drawn in code, warm/dark palettes)
- **Prison:** dark slate bricks, barred vent and light shaft, hanging lamp, pipe pouring water, rising water, ankle chain anchored to the wall, barred door that bursts into yellow light when opened.
- **Fire:** warm brown interior, brick-patched windows, shelves, EXIT sign, layered cartoon flames that spread, embers, smoke darkening the top, falling beams, rubble piles.
- **Mine:** pitch-black carved tunnel against a rocky textured wall, warm lamp glow at the rock face, the face recedes as they dig, glowing blue diamonds behind.
- **Night park:** dark city silhouette, fence, street lamps with light cones, pull-up bar, optional rain (time jumps add rain to show hardship).
- **Neon void:** black with faint markings and drifting fog, for glowing figures on ropes (vertical climb race).
- Extra in this engine: **storm**, **desert**, **plain**; anything else becomes a custom environment module.

## Props
Chain (attached to an ankle, breaks), beams/slabs that fall and can be lifted, rubble piles that get cleared, barred doors that open with light, diamonds, pull-up bar, rope, platform with a flag, pickaxe/key items, blood puddle (keep it cartoon-minimal), signs, brick wall blocks that crack and burst, crates, ladders.

## On-screen speech
- Short lines (2–6 words), bold sans, character-coloured, dark shadow, appearing word-by-word next to the head. Examples: "Easy! I've got this!", "Why won't it work?!", "Be patient.", "I can't stop now!", "HAHAHA!", "Hold still.", "Damn it...", "Perfect fit.", "I'll *never* make it." (accent word in red).
- Shouts: larger, red, glitchy chromatic offset ("YOU WILL OPEN.", "I'LL BREAK THROUGH!").

## Sound design
- **Music:** dark drift-phonk / phonk at ~128–132 BPM: 1–4 s filtered intro (melodic cowbell or dark piano riff + pad), riser and a short gap, then the **drop lands on the first big action** with pumping 808 bass, hard kick, clap on 2 & 4, hats with rolls. Sub-bass carries ~50 % of the energy. The track stays loud and constant to the end.
- **SFX (quiet under music):** footsteps, pickaxe clinks and rock chips, chain rattle/break, punches, body falls, beam impacts, crumbling rubble, water/fire/rain ambience, door creak and light swell, pop for each speech line, glitch for shouts and label switches, a sad falling tone when someone quits, a chime/ding for rank badges, a big boom on the final title.

## Story structure (35 s template)
| Time | Beat |
|---|---|
| 0–3 s | Setup: everyone in position, title visible, music intro. |
| ~3 s | Drop: everyone starts. Motivation brags ("Easy!"). |
| 5–12 s | Divergence: Obsession goes all-in; Discipline is methodical; Madness laughs; Motivation struggles. |
| 10–14 s | First casualty: Motivation quits and goes grey (lane greys). |
| 12–20 s | Big moments: a shocking Madness move (label flips to INSANITY), Obsession collapses then crawls, Discipline makes steady progress, sometimes helping a bystander. |
| 18–28 s | Finishes: rank badges pop (1ST/2ND/3RD) and doors open to light. Optional twist: a grey lane returns as PURPOSE and saves everyone. |
| 28–33 s | Ending: title swaps to "WHICH ONE ARE *YOU?*", losers' lanes grey, boom. |
| last 0.5 s | Fade out. |

Keep a **moral but not preachy**: discipline or purpose wins; obsession and madness may "win" with a visible cost; motivation alone fades.
