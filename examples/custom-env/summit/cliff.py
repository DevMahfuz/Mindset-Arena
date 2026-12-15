import math, random
from engine.envs import Env, grad_v, radial

class Cliff(Env):
    name = "cliff"
    ground_frac = 0.97
    defaults = {"fog": 0.2, "wind": 0.3}
    def draw_static(self, ctx, *a):
        w, h = self.w, self.h
        grad_v(ctx, 0, 0, w, h, [(0, (0.1, 0.13, 0.3)), (0.3, (0.45, 0.35, 0.5)), (0.5, (0.9, 0.55, 0.4)), (1, (0.12, 0.13, 0.18))])
        r = random.Random(self.seed)
        for k, c in enumerate([(0.28, 0.25, 0.4), (0.2, 0.2, 0.33)]):
            ctx.set_source_rgb(*c); ctx.move_to(0, h * 0.34)
            x = 0
            while x < w:
                ctx.line_to(x, h * (0.13 + 0.07 * k + r.uniform(0, 0.12))); x += w / 7
            ctx.line_to(w, h * 0.34); ctx.close_path(); ctx.fill()
        grad_v(ctx, 0, h * 0.34, w, h * 0.66, [(0, (0.3, 0.3, 0.36)), (1, (0.13, 0.14, 0.19))])
        ctx.set_source_rgba(0, 0, 0, 0.3); ctx.set_line_width(3)
        for i in range(70):
            y = h * 0.36 + r.uniform(0, h * 0.62); x = r.uniform(0, w)
            ctx.move_to(x, y); ctx.line_to(x + r.uniform(40, 160), y + r.uniform(-12, 12))
        ctx.stroke()
    def draw_front(self, ctx, t, st):
        w, h = self.w, self.h
        f = st.get("fog", 0.2)
        grad_v(ctx, 0, h * (1 - 0.55 * f - 0.1), w, h, [(0, (0.8, 0.85, 0.95, 0)), (1, (0.8, 0.85, 0.95, 0.5 * f + 0.1))]) if False else None
        ctx.set_source_rgba(0.85, 0.9, 1, 0.25 * f)
        ctx.rectangle(0, h * (1 - 0.6 * f), w, h); ctx.fill()
        ctx.set_source_rgba(1, 1, 1, 0.5 * st.get("wind", 0.3)); ctx.set_line_width(3)
        for i in range(14):
            x = (i * 137 + t * (260 + i * 14)) % (w + 200) - 100
            y = (i * 71) % int(h * 0.9) + h * 0.05
            ctx.move_to(x, y); ctx.line_to(x + 50, y + 4)
        ctx.stroke()
