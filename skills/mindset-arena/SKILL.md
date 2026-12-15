---
name: mindset-arena
description: Makes finished vertical "Motivation vs Discipline vs Obsession vs Madness - Who escapes / reaches / survives X?" stick-figure split-lane shorts entirely in code (Python + Cairo + FFmpeg), with procedural phonk music and sound effects, then writes the YouTube publish kit. Use when the user asks for mindset video ideas, a "who escapes" / "who reaches" / "who survives" short, a motivation vs discipline animation, a stickman mindset short, a storyboard for one, to render or re-render one, or a title/description/tags for one. Also use when the user invokes the Mindset Arena plugin with no other instruction.
---

# Mindset Arena

Produce a 30–40 s 1080×1920 short in which 3–4 personified mindsets (colour-coded stick figures) face the same challenge in stacked lanes. The pipeline is **ideas → approve topic → storyboard + preview → approve → render MP4 → publish kit**. Everything is code: no paid APIs, no stock assets, and copyright-free music.

`SKILL_DIR` = the directory containing this file (shown as the skill's base directory when it loads; in Claude Code it is `${CLAUDE_PLUGIN_ROOT}/skills/mindset-arena`). The engine CLI is `python3 SKILL_DIR/arena.py`.

Read before working:
- `references/style-guide.md`: the visual, motion and sound language (read once per session)
- `references/story-formulas.md`: idea generation, mindset behaviours, pacing
- `references/storyboard-spec.md`: the JSON the engine renders (read before writing a storyboard)
- `examples/*.json`: four complete storyboards (prison, fire, mine, pull-up stage). Start from the closest one.

## Step 0: One-time setup (silent unless it fails)
Run `python3 SKILL_DIR/arena.py setup`. It pip-installs `numpy scipy pycairo` if missing, registers the bundled fonts and checks ffmpeg. It works in the Claude app sandbox and on macOS, Linux or Windows with Claude Code. If it fails, relay the printed fix (e.g. `brew install cairo ffmpeg`) and stop.

Work in a project folder `mindset-arena-videos/<slug>/` under the current working directory. Keep `mindset-arena-videos/ideas_log.md` (a list of every pitched title with a ✅ on produced ones) so ideas never repeat.

## Step 1: Pitch 5 ideas
Follow `references/story-formulas.md`. Present exactly 5 numbered idea cards (hook title, cast, setting, what happens per mindset, winner/twist, why it hooks), keeping them short and scannable. Mix them per the formula: escape/survive, reach/achieve, time-lapse stage, wildcard. Append them to `ideas_log.md`. End with: reply with a number, "more ideas" (next 5, all new), or your own topic. If the user already gave a topic, skip to Step 2 with it.

## Step 2: Storyboard and approval
1. Write `storyboard.json` per the spec. Start from the closest example and keep the reference structure (drop on the first action at ~3 s, quitter greys out by ~12 s, one shocking beat, ranks by ~75 %, ending title for the last ~4 s). Use built-in environments where possible. If the idea truly needs a new setting, write a custom environment module per `references/custom-environments.md`.
2. Run `python3 SKILL_DIR/arena.py check storyboard.json` and fix every error and warning.
3. Run `python3 SKILL_DIR/arena.py stills storyboard.json --out preview.png --times <6-8 key moments>` and **look at the image yourself**. Fix overlaps, off-screen characters, unreadable text or empty lanes before showing it.
4. Show the user, in this order:
   - a one-line logline and the settings (theme, setting, length, music style)
   - a **storyboard table**: rows = lanes, columns = time ranges (0–3 s, 3–10 s, 10–20 s, 20–28 s, ending), cells = what that mindset does and says
   - the preview sheet (send `preview.png` with the file-sending tool available, e.g. SendUserFile / present_files; in a terminal, give the path)
   - the question: approve, or tell me what to change
5. Apply change requests as surgical edits to the JSON (don't rewrite unrelated beats), re-check, re-preview, and ask again. Do not render before an explicit approval.

## Step 3: Render
1. `python3 SKILL_DIR/arena.py render storyboard.json --out <slug>.mp4`. It renders in parallel on all cores (about 1–2× realtime on 2 cores), synthesises the music and every SFX cue, mixes and loudness-normalises to −14 LUFS, and muxes H.264 + AAC.
   - For long runs in an environment with a short command timeout, run it in the background and poll, or render with `--workers 1` per chunk.
   - Optional: `--fps 60` for the references' 60 fps; `--draft` for a fast half-resolution check.
2. **Self-check before delivering:** extract 6 frames (`ffmpeg -ss <t> -i <slug>.mp4 -frames:v 1 f<t>.png`) across the timeline and view them. Confirm the duration with ffprobe. Fix and re-render if anything looks broken (characters clipping into the header, text overlapping, wrong winner).
3. Audio is procedural (copyright-free). If the user supplies their own licensed track, set `music.file` and re-render. Remind them that trending sounds can also be added in the YouTube Shorts editor.

## Step 4: Deliver and publish kit
Write `publish_kit.md` per `references/publish-kit.md` (title + 2 alternates, description, 10–15 hashtags, 15–30 search tags, thumbnail timestamp, pinned comment). Deliver the MP4 and the publish kit with the file-sending tool (in a terminal, print the paths). Show the title, description, hashtags and search tags in the reply so they can be copied directly. Mark the idea ✅ in `ideas_log.md`. Offer one next step: a variation (different winner or setting) or the next idea from the list.

## Guardrails
- Keep violence cartoonish (small blood drops or puddles at most, nothing graphic). Keep the message constructive: discipline or purpose is the hero.
- Do not use copyrighted characters, logos, channel names or music. Only add a watermark if the user gives their own channel name (`meta.watermark`).
- Speech lines: ≤ 30 characters, staggered across lanes, max ~3 per character.
- Never claim a video is done without having rendered it and viewed extracted frames.
