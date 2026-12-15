# Mindset Arena

A Claude skill/plugin that makes 30–40 s vertical (1080×1920) stick-figure shorts —
*"Motivation vs Discipline vs Obsession vs Madness: who escapes / reaches / survives X?"* —
entirely in code (Python + Cairo + FFmpeg), with procedural phonk music, sound effects and a
YouTube publish kit. No paid APIs, no stock assets.

Pipeline: **ideas → approve topic → storyboard + preview → approve → render MP4 → publish kit**.

## Requirements
- Python 3.9+ and `ffmpeg` on your PATH
- `numpy`, `scipy`, `pycairo` (installed automatically by the setup step)
- macOS: `brew install cairo ffmpeg` · Ubuntu: `sudo apt install libcairo2-dev ffmpeg`

## Install
**Claude Code (plugin):**
```bash
git clone https://github.com/YOUR-USER/mindset-arena.git
claude --plugin-dir ./mindset-arena
```
Then run `/mindset-arena:mindset-arena`.

**Claude.ai / Claude app (skill):** zip the `skills/mindset-arena` folder (so `SKILL.md` sits
at the top of the zip's single folder) and upload it in Settings → Skills.

**Standalone CLI:**
```bash
python3 skills/mindset-arena/arena.py setup
python3 skills/mindset-arena/arena.py check  skills/mindset-arena/examples/who-escapes-prison.json
python3 skills/mindset-arena/arena.py stills skills/mindset-arena/examples/who-escapes-prison.json --out preview.png
python3 skills/mindset-arena/arena.py render skills/mindset-arena/examples/who-escapes-prison.json --out prison.mp4
```

## Layout
```
.claude-plugin/plugin.json      plugin manifest
skills/mindset-arena/
  SKILL.md                      workflow Claude follows
  arena.py                      CLI: setup | check | stills | render
  engine/                       renderer, figures, environments, props, procedural audio
  references/                   style guide, story formulas, storyboard spec, publish-kit spec
  examples/                     five complete storyboards
  assets/fonts/                 Montserrat / Oswald (SIL OFL)
examples/custom-env/            two custom-environment storyboards (flooded basement, cliff climb)
```

## Custom environments
See `skills/mindset-arena/references/custom-environments.md`. The examples in
`examples/custom-env/` show a custom `Env` plus custom props:
```bash
cd examples/custom-env/flood
python ../run_with_env.py flood render storyboard.json --out flood.mp4
```

## License
MIT (see `LICENSE`). Bundled fonts are SIL OFL.
