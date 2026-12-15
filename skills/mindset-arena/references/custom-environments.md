# Writing a custom environment

Use this when an approved idea needs a setting the built-ins don't cover (sinking ship, ice cave, jungle, space station, haunted house, office, gym). Write a small Python module **next to the storyboard** and reference it:

```json
"env": {"type": "custom", "module": "ice_cave.py", "class": "IceCave", "seed": 2}
```

```python
# ice_cave.py: lives in the project folder, next to storyboard.json
import math, random
from engine.envs import Env, grad_v, radial, draw_rain, bricks, flame   # helpers you can reuse
from engine.core import noise1

class IceCave(Env):
    name = "ice_cave"
    ground_frac = 0.87                 # floor line as a fraction of lane height
    defaults = {"freeze": 0.0, "snow": 0.5}   # animatable via env_keys

    def draw_static(self, ctx):        # cached once: background, walls, floor
        w, h, g = self.w, self.h, self.ground
        grad_v(ctx, 0, 0, w, g, [(0, (0.05, 0.1, 0.18)), (1, (0.25, 0.45, 0.6))])
        r = random.Random(self.seed)
        for i in range(12):            # icicles
            x = r.uniform(0, w); L = r.uniform(20, 70)
            ctx.set_source_rgba(0.8, 0.95, 1, 0.8)
            ctx.move_to(x - 8, 0); ctx.line_to(x + 8, 0); ctx.line_to(x, L); ctx.close_path(); ctx.fill()
        grad_v(ctx, 0, g, w, h - g, [(0, (0.75, 0.88, 0.95)), (1, (0.4, 0.55, 0.65))])

    def draw_back(self, ctx, t, st):   # animated, behind the characters
        radial(ctx, self.w * 0.7, self.h * 0.3, 200, (0.6, 0.85, 1), 0.15)

    def draw_front(self, ctx, t, st):  # animated, in front (weather, overlays)
        draw_rain(ctx, self.w, self.h, t * 0.15, st.get("snow", 0.5), self.seed)   # slow "snow"
        if st.get("freeze", 0) > 0:
            ctx.set_source_rgba(0.7, 0.9, 1, 0.35 * st["freeze"]); ctx.paint()
```

Rules:
- Draw in lane-local coordinates `(0,0)`–`(self.w, self.h)`. `self.ground` is the floor y. Use `self.seed` for deterministic randomness: **never use unseeded random** or frames will flicker.
- `draw_static` runs once, so put expensive texture there. Keep `draw_back` and `draw_front` light (< 3 ms each), since they run every frame for every lane.
- Palette: dark, desaturated backgrounds so the saturated figure colours pop. Add one warm or cool light source with `radial`.
- Test with `python3 arena.py stills storyboard.json --times 2,10,20` and look at the result before rendering.
- The engine directory must be importable: `arena.py` already puts it on `sys.path`.

Custom props: the same idea. Subclass `engine.props.Prop`, implement `draw(ctx, t, chars)` (`chars[id]["J"]` gives joint positions: head, neck, hip, wr_n, an_n, …), then register it at the top of your env module: `from engine.props import PROPS; PROPS["raft"] = Raft`.
