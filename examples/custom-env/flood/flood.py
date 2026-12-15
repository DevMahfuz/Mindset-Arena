import math, random
from engine.envs import Env, grad_v, radial, bricks
from engine.core import keyed, ease_out
from engine.props import Prop, PROPS

class Flood(Env):
    name = "flood"
    ground_frac = 0.9
    defaults = {"level": 0.9}
    def draw_static(self, ctx):
        w, h, g = self.w, self.h, self.ground
        grad_v(ctx, 0, 0, w, g, [(0, (0.07, 0.09, 0.13)), (1, (0.17, 0.2, 0.26))])
        r = random.Random(self.seed)
        ctx.set_source_rgba(0, 0, 0, 0.25); ctx.set_line_width(2)
        for row in range(int(g / 34) + 1):
            y = row * 34
            ctx.move_to(0, y); ctx.line_to(w, y)
            x = r.uniform(0, 70)
            while x < w:
                ctx.move_to(x, y); ctx.line_to(x, y + 34); x += 90
        ctx.stroke()
        ctx.set_source_rgb(0.12, 0.1, 0.09); ctx.rectangle(0, g, w, h - g); ctx.fill()
    def draw_back(self, ctx, t, st):
        w, h = self.w, self.h
        radial(ctx, w * 0.82, 0, h * 0.8, (0.6, 0.75, 1), 0.18)
        ctx.set_source_rgba(0.35, 0.65, 0.85, 0.5)      # burst pipe
        ctx.rectangle(w * 0.045, h * 0.3, 10 + 3 * math.sin(t * 17), st.get("level", 0.9) * h - h * 0.3); ctx.fill()
        ctx.set_source_rgb(0.35, 0.37, 0.4); ctx.rectangle(0, h * 0.27, w * 0.065, 18); ctx.fill()
    def draw_front(self, ctx, t, st):
        w, h = self.w, self.h
        y = st.get("level", 0.9) * h
        ctx.move_to(0, h)
        for i in range(41):
            x = w * i / 40
            ctx.line_to(x, y + 4 * math.sin(x * 0.03 + t * 3 + self.seed))
        ctx.line_to(w, h); ctx.close_path()
        ctx.set_source_rgba(0.1, 0.42, 0.62, 0.5); ctx.fill()
        ctx.set_source_rgba(0.65, 0.88, 1, 0.7); ctx.set_line_width(3)
        for i in range(41):
            x = w * i / 40
            (ctx.line_to if i else ctx.move_to)(x, y + 4 * math.sin(x * 0.03 + t * 3 + self.seed))
        ctx.stroke()

class Hatch(Prop):
    def draw(self, ctx, t, chars):
        ot = self.s.get("open_t", 1e9)
        o = ease_out(min(1, (t - ot) / 0.6)) if t >= ot else 0
        x, y, wd, hd = self.X(0.74), self.Y(0.03), self.X(0.15), self.Y(0.17)
        if o > 0: radial(ctx, x + wd / 2, y + hd, self.h * 0.7, (1, 0.9, 0.5), 0.5 * o)
        ctx.set_source_rgb(0.28 + 0.72 * o, 0.3 + 0.62 * o, 0.34 + 0.2 * o)
        ctx.rectangle(x, y, wd, hd); ctx.fill()
        ctx.set_source_rgb(0.6, 0.62, 0.68); ctx.set_line_width(5); ctx.rectangle(x, y, wd, hd); ctx.stroke()
        if o < 1:
            ctx.new_sub_path(); ctx.arc(x + wd / 2, y + hd / 2, hd * 0.25, 0, 7); ctx.stroke()

class Stack(Prop):
    def draw(self, ctx, t, chars):
        sz = self.Y(0.13)
        for i, at in enumerate(self.s["at"]):
            if t < at: continue
            x, y = self.X(self.s["x"]), self.ground - sz * (i + 1)
            ctx.set_source_rgb(0.55, 0.39, 0.22); ctx.rectangle(x - sz, y, sz * 2, sz); ctx.fill()
            ctx.set_source_rgb(0.3, 0.2, 0.11); ctx.set_line_width(4)
            ctx.rectangle(x - sz, y, sz * 2, sz); ctx.move_to(x - sz, y); ctx.line_to(x + sz, y + sz); ctx.stroke()

class Tub(Prop):
    layer = "front"
    def draw(self, ctx, t, chars):
        x = self.X(keyed(self.s["xk"], t)); y = self.Y(keyed(self.s["yk"], t))
        a, b = self.X(0.085), self.Y(0.11)
        ctx.move_to(x - a, y - b * 0.55); ctx.line_to(x + a, y - b * 0.55)
        ctx.curve_to(x + a * 0.9, y + b * 0.7, x - a * 0.9, y + b * 0.7, x - a, y - b * 0.55)
        ctx.set_source_rgb(0.88, 0.9, 0.93); ctx.fill()
        ctx.set_source_rgb(0.55, 0.6, 0.68); ctx.set_line_width(6)
        ctx.move_to(x - a - 8, y - b * 0.55); ctx.line_to(x + a + 8, y - b * 0.55); ctx.stroke()

PROPS.update(hatch=Hatch, stack=Stack, tub=Tub)
