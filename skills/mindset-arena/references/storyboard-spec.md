# Storyboard JSON spec (engine input)

One JSON file fully describes a video. Coordinates: **x and y are fractions of the lane** (0 = left/top, 1 = right/bottom). Times are seconds. Validate with `python3 arena.py check storyboard.json`. See `examples/*.json` for four complete, working storyboards: copy the closest one and edit it.

```jsonc
{
  "meta":   {"title": "...", "duration": 35, "fps": 30, "seed": 7, "theme": "varkyn", "watermark": "MYCHANNEL", "fade_out": 0.5},
  "header": {"lines": ["WHO ESCAPES", "*PRISON?*"], "accent": "#FF8A1F", "size": 80, "hide": false},
  "layout": "lanes",                 // "lanes" (3-4 strips) or "stage" (one big scene + HUD)
  "music":  {"style": "drift_phonk", "bpm": 130, "drop": 3.0, "key": "C#", "seed": 4, "volume": 0.75},
  "sfx_volume": 0.9,
  "lanes":  [ LANE, ... ],           // layout=lanes
  "stage":  LANE,                    // layout=stage (plus optional "stage_top"/"stage_bottom" px)
  "hud":    {"y": 120, "big": [[0,"DAY 1"],[11,"DAY 30"]], "counters": [{"label":"DISCIPLINE","keys":[[0,0],[10,1348]]}]},
  "cards":  [{"t": 10, "dur": 1.6, "text": "30 DAYS LATER"}],
  "flashes":[{"t": 20, "dur": 0.3, "color": "#FFFFFF"}],
  "sfx":    [{"t": 12.0, "name": "impact", "vol": 0.8}],
  "ending": {"t": 31, "lines": ["WHICH ONE", "ARE *YOU?*"], "winner": "dis", "grey_others": true}
}
```

`*word*` in any header/ending line is drawn in the accent colour. In speech, `*word*` is drawn in red (or `"accent": "#hex"`).

## Themes (`meta.theme`)
| theme | look |
|---|---|
| `varkyn` | Navy header, heavy rounded font, flat coloured figures, full-bleed lanes. Default. |
| `mindframe` | Pure black, condensed letter-spaced font, gold accent, rounded framed lanes, white glowing figures. |
| `neon` | Black, glowing neon figures, edge-to-edge single stage. |

## LANE
```jsonc
{
  "id": "dis", "label": "DISCIPLINE", "color": "#2E6BFF",       // colour defaults from the label name
  "env": {"type": "prison", "seed": 3, "ground": 0.88, "figure_scale": null},
  "env_keys": {"water": [[0, 0.05], [30, 0.4]]},               // animated env params, see table
  "props": [ PROP, ... ],
  "character": CHAR,                       // or "characters": [CHAR, CHAR, ...] for bystanders
  "fx": [{"t": 13, "kind": "blood", "x": 0.33, "y": 0.7, "n": 14, "dir": 1}],
  "shakes": [{"t": 13, "dur": 0.4, "amp": 10}],
  "flashes": [{"t": 15, "dur": 0.25, "color": "#FFFFFF"}],
  "titles": [{"t": 15, "dur": 1.1, "text": "INSANITY", "color": "#A6EB1F"}],   // lane blackout + big glowing word
  "label_changes": [{"t": 15, "label": "INSANITY", "color": "#A6EB1F"}],
  "badges": [{"t": 20, "text": "1ST"}],
  "lane_states": [{"t": 12, "grey": 1}, {"t": 20, "grey": 0}, {"t": 5, "dim": 0.4}],
  "hide_label": false
}
```
For a single-character lane you may put `beats`, `say` and `states` directly on the lane.

## CHAR
```jsonc
{
  "id": "dis", "name": "discipline", "color": "#2E6BFF", "x": 0.3, "facing": 1,
  "style": "flat",          // flat | white | neon | outline
  "face": "none",           // none | eye | mad | sad | angry
  "scale": 1.0, "z": 0, "glow": null, "held": null, "outline": null,
  "beats":  [ BEAT, ... ],
  "say":    [{"t": 3.3, "text": "Be patient.", "dur": 1.6, "style": "talk", "side": null, "size": 1.0}],
  "states": [{"t": 3, "glow": "#FF2030"}, {"t": 12, "grey": 1}, {"t": 20, "color": "#FFF4D6"},
             {"t": 9, "shake": 2}, {"t": 30, "alpha": 0}, {"t": 15, "style": "outline", "outline": "#E0202E"},
             {"t": 5, "face": "mad"}, {"t": 6, "held": "torch"}]
}
```
`say.style`: `talk` (beside the head) or `shout` (big, red, glitchy, above the head). `side`: `above` | `beside`. `pos: "center"` centres it in the lane. Keep each line under ~30 characters.

States fade: grey 0.6 s, glow 0.4 s, colour 0.5 s; style, face, held and outline switch instantly. Add `"fade": x` to override.

## BEAT
```jsonc
{"t": 11.5, "a": "walk", "to_x": 0.77, "dur": 4, "facing": 1, "ease": "linear", "x": 0.3, "y": 0.2, "to_y": 0.1,
 "ground": 0.6, "blend": 0.2, "p": {"period": 0.9, "arms": "carry", "back": true, "tool": "pickaxe"}}
```
- A beat lasts until the next beat starts (or `dur`). `to_x` moves the character during the beat, and the facing direction follows the movement automatically.
- `x` teleports at the beat start. `y` and `to_y` set the grip height for hanging/climbing actions. `ground` puts feet on a platform.
- Moving actions default to linear easing; others to in-out.

### Actions
| action | notes / params (`p`) | auto SFX |
|---|---|---|
| `idle` / `stand` | breathing; `arms` | – |
| `walk` | `period` 0.9, `arms` (`carry` to carry someone) | steps |
| `run` | `period` 0.5 | steps |
| `tired` | slumped slow walk, `period` 1.5 | steps |
| `swing` | pickaxe/tool swing, `period` 0.75, `tool`: pickaxe/hammer | clink + rock chips |
| `punch` | alternating punches, `period` 0.42 | punch |
| `strain` | lean back pulling (chains, ropes) | – |
| `push` | lean into something heavy | – |
| `lift` | hold something overhead (pair with a beam `keys`) | – |
| `hang` | hands on bar/ledge at `y` | – |
| `pullup` | reps on bar at `y`, `period` 1.1 | tick |
| `climb` | rope/ladder climb, move with `to_y` | grab |
| `sit_sad`, `sit_meditate`, `kneel`, `crouch`, `despair` | static-ish poses | – |
| `collapse` | falls flat (`back`: true to fall backwards), `dur_fall` 0.55 | body fall + dust |
| `lie` | lying (`back`) | – |
| `crawl` | prone crawl, `period` 1.2 | drag |
| `cheer` | arms up, bouncing | – |
| `look` | looks around confused, hands on hips | – |
| `wave` | waving one arm | – |
| `jump` | `dur` 0.6, `height` 30 | whoosh |
| `fall` | airborne flail, not grounded: `y`/`to_y` = hip height, use `"ease": "in"`, then `lie`/`collapse`; `spin` deg/s | whoosh |
| `pose` | custom: `p.pose` = angle overrides (lean, head, ua_n, fa_n, ua_f, fa_f, th_n, sh_n, th_f, sh_f, rot) | – |

Arms presets for `idle`/`walk`/`run`/`kneel`/`crouch`/`pose`: `down, up, forward, hips, carry, head, behind, fists`.

## Environments (`env.type`) and animated params (`env_keys`)
| type | params (default) | ambience |
|---|---|---|
| `prison` | `water` 0 (0–1 level), `light` 1, `drip` 1; opt `pipe_x` | water |
| `fire` | `fire` 0.4 (amount of flames), `smoke` 0.2; opt `exit_x` | fire crackle |
| `mine` | `wall` 0.55 (rock face x), `lamp` 1, `dust` 0 | cave rumble |
| `night_park` | `rain` 0, `lamps` 1, `dim` 0; opt `lamps_x` | rain if used |
| `neon_void` | `fog` 0.4, `scroll` 0 (vertical scroll, for climbs) | – |
| `storm` | `rain` 0.8, `wind` 0.5, `flash` 0 (lightning, key it briefly to 1) | rain |
| `desert` | `heat` 0.5, `sand` 0 (sandstorm haze) | wind |
| `plain` | opt `color` | – |
| `custom` | `module`, `class`; see custom-environments.md | – |

## Props (`type`)
| type | key fields | auto |
|---|---|---|
| `chain` | `anchor_x`, `anchor_y`, `to` (char id), `joint` (an_n/wr_n), `break_t`, `loose_len` | chain break SFX |
| `beam` / `slab` | `x`, `w`, `thick`, `fall_t`, `fall_dur`, `from_y`, `rest_y`, `angle` **or** `keys` [[t,x,y,angle],...] | creak, impact, dust and debris |
| `rubble` | `x`, `w`, `h`, `clear` [[t,0..1]] | – (add fx debris while clearing) |
| `door` | `x`, `w`, `h`, `style` bars/plain, `open_t` or `open` keys | door creak, light swell |
| `diamonds` | `x0`, `x1`, `y0`, `y1`, `n`, `glow` keys, `alpha` keys | – |
| `bar` | `x0`, `x1`, `y`, `posts` | – |
| `rope` | `x`, `y0`, `y1` | – |
| `platform` | `x0`, `x1`, `y`, `flag_x`, `flag_color` | – |
| `item` | `kind` pickaxe/key/box, `x`, `angle` | – |
| `blood` | `x`, `grow` keys (keep it small and cartoonish) | – |
| `sign` | `text`, `x`, `y`, `bg`, `fg`, `size` | – |
| `wall_block` | `x`, `w`, `h`, `crack` keys, `break_t`, `dir` | crumble + impact, debris |
| `crate` | `x`, `size` | – |
| `ladder` | `x`, `y0` | – |
Common: `layer` back/front, `show` [t0, t1].

### FX kinds
`debris, chips, sparks, dust, smoke, splash, blood, stars, tears`: `{"t","kind","x","y","n","dir"(-1/0/1)}`. Debris, splash, blood and stars also trigger matching SFX.

## Music (`music`)
- `style`: `drift_phonk` (808 + melodic cowbell, the reference sound), `dark_piano_phonk`, `tension` (cinematic pulse), `none`.
- `drop`: second where the beat drops; put it on the first big action (usually 2.5–4 s).
- `bpm` 125–135, `key` (C, C#, D, ...; default is picked from the seed), `seed` (change it for a new melody), `volume` 0.75.
- `file`: path to the user's own licensed track (relative to the storyboard); `offset` seconds to skip.

## SFX names (for manual `sfx` cues)
`step clink punch tick grab drag body_fall whoosh pop glitch fail ding chime boom impact swell creak chain_break door crumble splash splat zap heartbeat rumble thunder`
