"""Lane environments, all drawn in code.

An environment draws into lane-local coordinates (0,0)-(w,h).
  draw_static(ctx)         -> cached once per lane
  draw_back(ctx, t, st)    -> animated layer behind characters
  draw_front(ctx, t, st)   -> animated layer in front of characters (water, smoke, rain)
`st` holds the lane's keyframed parameters at time t (see ENV_PARAMS in the reference docs).
Add a new environment by subclassing Env and registering it in ENVS (or ship a custom
module next to the storyboard: {"type": "custom", "module": "my_env.py", "class": "MyEnv"}).
"""
import math
import random
import cairo
from .core import clamp, lerp, noise1, hex2rgb, mix, rounded_rect


def grad_v(ctx, x, y, w, h, stops):
    g = cairo.LinearGradient(0, y, 0, y + h)
    for o, c in stops:
        if len(c) == 3:
            g.add_color_stop_rgb(o, *c)
        else:
            g.add_color_stop_rgba(o, *c)
    ctx.set_source(g)
    ctx.rectangle(x, y, w, h)
    ctx.fill()


def radial(ctx, x, y, r, col, a0, a1=0.0):
    g = cairo.RadialGradient(x, y, 0, x, y, r)
    g.add_color_stop_rgba(0, col[0], col[1], col[2], a0)
    g.add_color_stop_rgba(1, col[0], col[1], col[2], a1)
    ctx.set_source(g)
    ctx.arc(x, y, r, 0, 2 * math.pi)
    ctx.fill()


def flame(ctx, x, base, size, t, seed=0, alpha=1.0):
    """Layered cartoon flame with flicker."""
    if size <= 1:
        return
    radial(ctx, x, base - size * 0.4, size * 1.6, (1.0, 0.45, 0.1), 0.22 * alpha)
    tongues = 4
    layers = [((0.93, 0.27, 0.08), 1.0), ((1.0, 0.55, 0.12), 0.72), ((1.0, 0.86, 0.35), 0.42)]
    for col, k in layers:
        ctx.set_source_rgba(col[0], col[1], col[2], 0.95 * alpha)
        for i in range(tongues):
            off = (i - (tongues - 1) / 2) * size * 0.32 * k
            hh = size * k * (0.75 + 0.35 * noise1(t * 6 + i * 3.1, seed + i)) * (1.15 if i in (1, 2) else 0.8)
            ww = size * 0.32 * k
            sway = noise1(t * 4 + i, seed + 11) * ww * 0.6
            bx = x + off
            ctx.move_to(bx - ww, base)
            ctx.curve_to(bx - ww, base - hh * 0.45, bx + sway - ww * 0.2, base - hh * 0.7, bx + sway, base - hh)
            ctx.curve_to(bx + sway + ww * 0.2, base - hh * 0.7, bx + ww, base - hh * 0.45, bx + ww, base)
            ctx.close_path()
            ctx.fill()


def bricks(ctx, x0, y0, w, h, bw, bh, base, var, mortar, seed, bevel=0.06):
    rnd = random.Random(seed)
    ctx.set_source_rgb(*mortar)
    ctx.rectangle(x0, y0, w, h)
    ctx.fill()
    row = 0
    y = y0
    while y < y0 + h:
        off = (bw / 2) if row % 2 else 0
        x = x0 - off
        while x < x0 + w:
            v = rnd.uniform(-var, var)
            c = tuple(clamp(cc + v) for cc in base)
            ctx.set_source_rgb(*c)
            rounded_rect(ctx, x + 2, y + 2, bw - 4, bh - 4, 3)
            ctx.fill()
            ctx.set_source_rgba(1, 1, 1, bevel)
            ctx.rectangle(x + 3, y + 3, bw - 6, 2)
            ctx.fill()
            if rnd.random() < 0.08:
                ctx.set_source_rgba(0, 0, 0, 0.35)
                ctx.set_line_width(1.2)
                cx = x + rnd.uniform(8, bw - 8)
                ctx.move_to(cx, y + 3)
                ctx.line_to(cx + rnd.uniform(-6, 6), y + bh * 0.5)
                ctx.line_to(cx + rnd.uniform(-6, 6), y + bh - 3)
                ctx.stroke()
            x += bw
        y += bh
        row += 1


class Env:
    name = "plain"
    ground_frac = 0.86
    defaults = {}

    def __init__(self, w, h, opts=None, seed=0):
        self.w, self.h = w, h
        self.opts = opts or {}
        self.seed = self.opts.get("seed", seed)
        self.rnd = random.Random(self.seed)
        self.ground = h * self.opts.get("ground", self.ground_frac)
        self.scale = self.opts.get("figure_scale", None)

    def figure_scale(self):
        return self.scale or (self.ground - 0.05 * self.h) / 112.0

    def draw_static(self, ctx):
        c = hex2rgb(self.opts.get("color", "#1E2126"))
        grad_v(ctx, 0, 0, self.w, self.h, [(0, mix(c, (0, 0, 0), 0.3)), (1, c)])
        ctx.set_source_rgb(*mix(c, (1, 1, 1), 0.12))
        ctx.rectangle(0, self.ground, self.w, 3)
        ctx.fill()

    def draw_back(self, ctx, t, st):
        pass

    def draw_front(self, ctx, t, st):
        pass


# ----------------------------------------------------------------------------- prison
class Prison(Env):
    name = "prison"
    ground_frac = 0.88
    defaults = {"water": 0.0, "light": 1.0, "drip": 1.0}

    def draw_static(self, ctx):
        w, h, g = self.w, self.h, self.ground
        bricks(ctx, 0, 0, w, g, 92, 44, (0.20, 0.21, 0.24), 0.035, (0.11, 0.12, 0.14), self.seed)
        # darker cell corner on the left
        grad_v(ctx, 0, 0, w * 0.09, g, [(0, (0.03, 0.03, 0.04, 0.85)), (1, (0.03, 0.03, 0.04, 0.85))])
        ctx.set_source_rgba(0, 0, 0, 0.5)
        ctx.rectangle(w * 0.09, 0, 6, g)
        ctx.fill()
        # vignette top
        grad_v(ctx, 0, 0, w, h * 0.45, [(0, (0, 0, 0, 0.55)), (1, (0, 0, 0, 0))])
        # barred vent
        vx = w * 0.52
        ctx.set_source_rgb(0.07, 0.08, 0.1)
        ctx.rectangle(vx, 0, w * 0.075, h * 0.06)
        ctx.fill()
        ctx.set_source_rgb(0.33, 0.4, 0.55)
        for i in range(6):
            ctx.rectangle(vx + 6 + i * (w * 0.075 - 12) / 5, 2, 3, h * 0.05)
            ctx.fill()
        # hanger icon (prison flavour)
        hx, hy = w * 0.26, h * 0.13
        ctx.set_source_rgb(0.85, 0.85, 0.88)
        ctx.set_line_width(2.2)
        ctx.move_to(hx, hy - 10)
        ctx.line_to(hx, hy)
        ctx.line_to(hx - 22, hy + 16)
        ctx.line_to(hx + 22, hy + 16)
        ctx.close_path()
        ctx.stroke()
        # floor
        grad_v(ctx, 0, g, w, h - g, [(0, (0.13, 0.14, 0.16)), (1, (0.06, 0.06, 0.07))])
        ctx.set_source_rgba(1, 1, 1, 0.12)
        ctx.rectangle(0, g, w, 2)
        ctx.fill()
        # pipe
        px = w * self.opts.get("pipe_x", 0.88)
        ctx.set_source_rgb(0.25, 0.26, 0.28)
        ctx.rectangle(px - 9, 0, 18, h * 0.18)
        ctx.fill()
        ctx.set_source_rgb(0.4, 0.42, 0.45)
        ctx.rectangle(px - 13, h * 0.17, 26, 8)
        ctx.fill()

    def draw_back(self, ctx, t, st):
        w, h, g = self.w, self.h, self.ground
        lamp = (w * 0.68, h * 0.22)
        fl = 0.85 + 0.15 * noise1(t * 3, self.seed)
        radial(ctx, lamp[0], lamp[1], h * 0.5, (1.0, 0.72, 0.4), 0.22 * fl * st.get("light", 1))
        ctx.set_source_rgba(1, 0.85, 0.6, 0.9)
        ctx.arc(lamp[0], lamp[1], 3.5, 0, 2 * math.pi)
        ctx.fill()
        # light shaft from vent
        ctx.set_source_rgba(0.8, 0.85, 1.0, 0.05 * st.get("light", 1))
        vx = w * 0.52
        ctx.move_to(vx, 0)
        ctx.line_to(vx + w * 0.075, 0)
        ctx.line_to(vx + w * 0.3, g)
        ctx.line_to(vx + w * 0.12, g)
        ctx.close_path()
        ctx.fill()
        # pouring water
        px = w * self.opts.get("pipe_x", 0.88)
        if st.get("drip", 1) > 0:
            top = h * 0.18 + 8
            g2 = cairo.LinearGradient(px - 6, 0, px + 6, 0)
            g2.add_color_stop_rgba(0, 0.55, 0.75, 0.95, 0.5)
            g2.add_color_stop_rgba(0.5, 0.9, 0.97, 1.0, 0.85)
            g2.add_color_stop_rgba(1, 0.55, 0.75, 0.95, 0.5)
            ctx.set_source(g2)
            wob = 1.5 * math.sin(t * 20)
            ctx.move_to(px - 5, top)
            ctx.curve_to(px - 5 + wob, top + 60, px - 7, g - 40, px - 8 + wob, g)
            ctx.line_to(px + 8 + wob, g)
            ctx.curve_to(px + 7, g - 40, px + 5 - wob, top + 60, px + 5, top)
            ctx.close_path()
            ctx.fill()

    def draw_front(self, ctx, t, st):
        w, h, g = self.w, self.h, self.ground
        lvl = st.get("water", 0)
        if lvl <= 0.001:
            return
        top = g - lvl * (g - h * 0.12)
        ctx.move_to(0, h)
        ctx.line_to(0, top)
        n = 24
        for i in range(n + 1):
            x = w * i / n
            y = top + 3 * math.sin(i * 0.9 + t * 3.2) + 2 * math.sin(i * 1.7 - t * 2.1)
            ctx.line_to(x, y)
        ctx.line_to(w, h)
        ctx.close_path()
        gr = cairo.LinearGradient(0, top, 0, h)
        gr.add_color_stop_rgba(0, 0.22, 0.42, 0.55, 0.55)
        gr.add_color_stop_rgba(1, 0.06, 0.16, 0.24, 0.85)
        ctx.set_source(gr)
        ctx.fill_preserve()
        ctx.new_path()
        ctx.set_source_rgba(0.85, 0.95, 1.0, 0.75)
        ctx.set_line_width(2.2)
        for i in range(n + 1):
            x = w * i / n
            y = top + 3 * math.sin(i * 0.9 + t * 3.2) + 2 * math.sin(i * 1.7 - t * 2.1)
            if i == 0:
                ctx.move_to(x, y)
            else:
                ctx.line_to(x, y)
        ctx.stroke()


# ----------------------------------------------------------------------------- fire
class Fire(Env):
    name = "fire"
    ground_frac = 0.87
    defaults = {"fire": 0.4, "smoke": 0.2, "glow": 1.0}

    def __init__(self, w, h, opts=None, seed=0):
        super().__init__(w, h, opts, seed)
        r = random.Random(self.seed + 5)
        self.spots = sorted([(r.uniform(0.02, 0.98), r.uniform(0.55, 1.0), r.random(), r.random() < 0.35)
                             for _ in range(14)], key=lambda s: s[2])

    def draw_static(self, ctx):
        w, h, g = self.w, self.h, self.ground
        grad_v(ctx, 0, 0, w, g, [(0, (0.17, 0.12, 0.10)), (1, (0.30, 0.20, 0.15))])
        r = random.Random(self.seed)
        # wall panels / pillars
        for i in range(5):
            x = r.uniform(0, w)
            ctx.set_source_rgba(0, 0, 0, 0.18)
            ctx.rectangle(x, 0, r.uniform(18, 40), g)
            ctx.fill()
        # windows with brick patches
        for i in range(2):
            wx = w * (0.18 + 0.45 * i) + r.uniform(-30, 30)
            ww, wh = w * 0.13, g * 0.38
            wy = g * 0.18
            bricks(ctx, wx - 30, wy - 25, ww + 60, wh + 50, 34, 16, (0.45, 0.22, 0.16), 0.05, (0.25, 0.13, 0.1), self.seed + i, 0.03)
            ctx.set_source_rgb(0.12, 0.10, 0.12)
            ctx.rectangle(wx, wy, ww, wh)
            ctx.fill()
            ctx.set_source_rgb(0.36, 0.25, 0.22)
            ctx.set_line_width(5)
            ctx.rectangle(wx, wy, ww, wh)
            ctx.stroke()
            ctx.move_to(wx + ww / 2, wy)
            ctx.line_to(wx + ww / 2, wy + wh)
            ctx.move_to(wx, wy + wh / 2)
            ctx.line_to(wx + ww, wy + wh / 2)
            ctx.stroke()
        # shelves / cabinets silhouettes
        for i in range(3):
            sx = r.uniform(0.05, 0.9) * w
            sh = r.uniform(0.25, 0.45) * g
            ctx.set_source_rgb(0.22, 0.17, 0.15)
            ctx.rectangle(sx, g - sh, 46, sh)
            ctx.fill()
            ctx.set_source_rgba(0, 0, 0, 0.25)
            for k in range(3):
                ctx.rectangle(sx + 4, g - sh + 8 + k * sh / 3, 38, 3)
                ctx.fill()
        # exit sign
        ex = w * self.opts.get("exit_x", 0.86)
        ctx.set_source_rgb(0.1, 0.55, 0.3)
        ctx.rectangle(ex, g * 0.08, 46, 16)
        ctx.fill()
        ctx.set_source_rgb(0.75, 1, 0.8)
        ctx.select_font_face("DejaVu Sans", 0, 1)
        ctx.set_font_size(10)
        ctx.move_to(ex + 9, g * 0.08 + 12)
        ctx.show_text("EXIT")
        # floor
        grad_v(ctx, 0, g, w, h - g, [(0, (0.30, 0.24, 0.20)), (1, (0.12, 0.09, 0.08))])
        ctx.set_source_rgba(1, 0.8, 0.6, 0.18)
        ctx.rectangle(0, g, w, 2)
        ctx.fill()

    def draw_back(self, ctx, t, st):
        w, h, g = self.w, self.h, self.ground
        f = st.get("fire", 0.4)
        # warm glow pulse
        ctx.set_source_rgba(1, 0.45, 0.12, 0.10 * f * (0.8 + 0.2 * noise1(t * 2, 3)))
        ctx.rectangle(0, 0, w, h)
        ctx.fill()
        n = int(round(len(self.spots) * f))
        for i, (x, sz, _, high) in enumerate(self.spots[:n]):
            base = g if not high else g * 0.55
            flame(ctx, x * w, base, (34 + 40 * sz) * (h / 380), t, self.seed + i, 1.0)

    def draw_front(self, ctx, t, st):
        w, h, g = self.w, self.h, self.ground
        sm = st.get("smoke", 0.2)
        if sm > 0:
            grad_v(ctx, 0, 0, w, h * 0.7, [(0, (0.08, 0.07, 0.07, 0.75 * sm)), (1, (0.1, 0.08, 0.08, 0))])
            for i in range(6):
                x = (i * 0.21 + t * 0.02 * (1 + i % 3)) % 1.2 - 0.1
                radial(ctx, x * w, h * (0.15 + 0.1 * (i % 3)), h * 0.35, (0.25, 0.22, 0.22), 0.25 * sm)
        # embers
        r = random.Random(self.seed + 99)
        f = st.get("fire", 0.4)
        for i in range(int(30 * f)):
            x0 = r.uniform(0, w)
            sp = r.uniform(30, 80)
            ph = (t * sp / h + r.random()) % 1.0
            y = g - ph * g
            x = x0 + 12 * math.sin(t * 2 + i)
            ctx.set_source_rgba(1, 0.65, 0.2, 0.9 * (1 - ph))
            ctx.arc(x, y, 1.8, 0, 2 * math.pi)
            ctx.fill()


# ----------------------------------------------------------------------------- mine
class Mine(Env):
    name = "mine"
    ground_frac = 0.9
    defaults = {"wall": 0.55, "lamp": 1.0, "dust": 0.0}

    def __init__(self, w, h, opts=None, seed=0):
        super().__init__(w, h, opts, seed)
        r = random.Random(self.seed)
        self.rocks = [(r.uniform(0, w), r.uniform(0, h), r.uniform(10, 34), r.uniform(0.07, 0.15)) for _ in range(130)]
        self.edge = [r.uniform(-14, 14) for _ in range(20)]
        self.top = h * 0.1

    def _rock(self, ctx):
        for x, y, rr, v in self.rocks:
            ctx.set_source_rgb(v, v * 0.92, v * 0.85)
            ctx.arc(x, y, rr, 0, 2 * math.pi)
            ctx.fill()

    def draw_static(self, ctx):
        w, h = self.w, self.h
        ctx.set_source_rgb(0.06, 0.055, 0.05)
        ctx.paint()
        self._rock(ctx)
        grad_v(ctx, 0, 0, w, h, [(0, (0, 0, 0, 0.35)), (0.5, (0, 0, 0, 0.0)), (1, (0, 0, 0, 0.35))])

    def draw_back(self, ctx, t, st):
        w, h, g = self.w, self.h, self.ground
        wall = st.get("wall", 0.55) * w
        # carved tunnel (left of the wall)
        ctx.move_to(0, self.top)
        n = len(self.edge)
        for i in range(n):
            ctx.line_to(wall * i / (n - 1), self.top + self.edge[i] * 0.5)
        for i in range(n):
            yy = self.top + (g - self.top) * i / (n - 1)
            ctx.line_to(wall + self.edge[i], yy)
        ctx.line_to(wall, g + 4)
        ctx.line_to(0, g + 4)
        ctx.close_path()
        ctx.set_source_rgb(0.02, 0.02, 0.02)
        ctx.fill_preserve()
        ctx.set_source_rgba(0.5, 0.45, 0.4, 0.3)
        ctx.set_line_width(2)
        ctx.stroke()
        # warm lamp glow at the rock face
        radial(ctx, wall - 30, g - h * 0.3, h * 0.6, (1.0, 0.6, 0.25), 0.18 * st.get("lamp", 1))
        # floor rubble line
        ctx.set_source_rgba(0.45, 0.42, 0.38, 0.6)
        r = random.Random(self.seed + 3)
        for i in range(40):
            x = r.uniform(0, wall)
            ctx.arc(x, g + 2, r.uniform(1.5, 4), math.pi, 2 * math.pi)
            ctx.fill()

    def draw_front(self, ctx, t, st):
        d = st.get("dust", 0)
        if d > 0:
            wall = st.get("wall", 0.55) * self.w
            radial(ctx, wall - 20, self.ground - self.h * 0.25, self.h * 0.35, (0.7, 0.62, 0.5), 0.25 * d)


# ----------------------------------------------------------------------------- night park / stage
class NightPark(Env):
    name = "night_park"
    ground_frac = 0.86
    defaults = {"rain": 0.0, "lamps": 1.0, "dim": 0.0}

    def draw_static(self, ctx):
        w, h, g = self.w, self.h, self.ground
        grad_v(ctx, 0, 0, w, g, [(0, (0.03, 0.03, 0.04)), (1, (0.09, 0.09, 0.1))])
        r = random.Random(self.seed)
        x = 0
        ctx.set_source_rgb(0.07, 0.07, 0.08)
        while x < w:
            bw = r.uniform(30, 80)
            bh = r.uniform(0.08, 0.22) * g
            ctx.rectangle(x, g * 0.78 - bh, bw, bh + g * 0.22)
            ctx.fill()
            x += bw + r.uniform(0, 10)
        # fence
        ctx.set_source_rgba(0.35, 0.35, 0.38, 0.5)
        ctx.set_line_width(2)
        fy = g * 0.84
        ctx.move_to(0, fy)
        ctx.line_to(w, fy)
        ctx.stroke()
        for i in range(0, int(w), 60):
            ctx.move_to(i, fy - 4)
            ctx.line_to(i, g)
            ctx.stroke()
        grad_v(ctx, 0, g, w, h - g, [(0, (0.12, 0.12, 0.13)), (1, (0.04, 0.04, 0.05))])

    def draw_back(self, ctx, t, st):
        w, h, g = self.w, self.h, self.ground
        for i, lx in enumerate(self.opts.get("lamps_x", [0.12, 0.5, 0.88])):
            x = lx * w
            ctx.set_source_rgb(0.18, 0.18, 0.2)
            ctx.rectangle(x - 2, g * 0.35, 4, g * 0.65)
            ctx.fill()
            fl = st.get("lamps", 1) * (0.9 + 0.1 * noise1(t * 2 + i, 4))
            ctx.set_source_rgba(1, 0.72, 0.38, 0.11 * fl)
            ctx.move_to(x - 6, g * 0.35)
            ctx.line_to(x + 6, g * 0.35)
            ctx.line_to(x + 70, g)
            ctx.line_to(x - 70, g)
            ctx.close_path()
            ctx.fill()
            radial(ctx, x, g * 0.35, 40, (1, 0.75, 0.4), 0.55 * fl)

    def draw_front(self, ctx, t, st):
        rain = st.get("rain", 0)
        if rain > 0:
            draw_rain(ctx, self.w, self.h, t, rain, self.seed)
        dim = st.get("dim", 0)
        if dim > 0:
            ctx.set_source_rgba(0, 0, 0, dim)
            ctx.paint()


def draw_rain(ctx, w, h, t, amount, seed):
    r = random.Random(seed + 77)
    ctx.set_source_rgba(0.75, 0.8, 0.9, 0.35)
    ctx.set_line_width(1.2)
    for i in range(int(160 * amount)):
        x0 = r.uniform(0, w + 100)
        sp = r.uniform(900, 1300)
        y = (r.uniform(0, h) + t * sp) % (h + 40) - 20
        x = x0 - (y * 0.15)
        ctx.move_to(x, y)
        ctx.line_to(x - 4, y + 18)
    ctx.stroke()


# ----------------------------------------------------------------------------- neon void
class NeonVoid(Env):
    name = "neon_void"
    ground_frac = 0.95
    defaults = {"fog": 0.4, "scroll": 0.0}

    def draw_static(self, ctx):
        ctx.set_source_rgb(0.015, 0.015, 0.02)
        ctx.paint()

    def draw_back(self, ctx, t, st):
        w, h = self.w, self.h
        sc = st.get("scroll", 0) * h
        r = random.Random(self.seed)
        ctx.set_source_rgba(1, 1, 1, 0.07)
        for i in range(40):
            x = r.uniform(0, w)
            y = (r.uniform(0, h) + sc) % h
            ctx.rectangle(x, y, 6, 2)
            ctx.fill()
        fog = st.get("fog", 0.4)
        for i in range(5):
            x = ((i * 0.27 + t * 0.015 * (1 + i % 2)) % 1.3 - 0.15) * w
            y = ((i * 0.31) % 1.0) * h + sc * 0.3 % h
            ctx.save()
            ctx.translate(x, y % h)
            ctx.scale(1, 0.3)
            radial(ctx, 0, 0, 160, (0.4, 0.4, 0.45), 0.35 * fog)
            ctx.restore()

    def draw_front(self, ctx, t, st):
        pass


# ----------------------------------------------------------------------------- storm
class Storm(Env):
    name = "storm"
    ground_frac = 0.87
    defaults = {"rain": 0.8, "wind": 0.5, "flash": 0.0}

    def draw_static(self, ctx):
        w, h, g = self.w, self.h, self.ground
        grad_v(ctx, 0, 0, w, g, [(0, (0.05, 0.07, 0.11)), (1, (0.12, 0.15, 0.2))])
        r = random.Random(self.seed)
        ctx.set_source_rgb(0.07, 0.09, 0.12)
        ctx.move_to(0, g)
        x = 0
        while x <= w:
            ctx.line_to(x, g * r.uniform(0.6, 0.78))
            x += r.uniform(40, 120)
        ctx.line_to(w, g)
        ctx.close_path()
        ctx.fill()
        grad_v(ctx, 0, g, w, h - g, [(0, (0.18, 0.15, 0.12)), (1, (0.07, 0.06, 0.05))])

    def draw_back(self, ctx, t, st):
        w, h = self.w, self.h
        for i in range(4):
            x = ((i * 0.3 + t * 0.03) % 1.3 - 0.15) * w
            ctx.save()
            ctx.translate(x, h * 0.12)
            ctx.scale(1, 0.35)
            radial(ctx, 0, 0, 220, (0.15, 0.18, 0.24), 0.8)
            ctx.restore()

    def draw_front(self, ctx, t, st):
        draw_rain(ctx, self.w, self.h, t, st.get("rain", 0.8), self.seed)
        fl = st.get("flash", 0)
        if fl > 0:
            ctx.set_source_rgba(0.85, 0.9, 1, 0.5 * fl)
            ctx.paint()


# ----------------------------------------------------------------------------- desert
class Desert(Env):
    name = "desert"
    ground_frac = 0.86
    defaults = {"heat": 0.5, "sand": 0.0}

    def draw_static(self, ctx):
        w, h, g = self.w, self.h, self.ground
        grad_v(ctx, 0, 0, w, g, [(0, (0.95, 0.55, 0.25)), (0.7, (0.98, 0.78, 0.45)), (1, (1.0, 0.86, 0.6))])
        radial(ctx, w * 0.78, g * 0.3, 70, (1, 0.97, 0.8), 1.0, 0.0)
        r = random.Random(self.seed)
        for k, (c, base) in enumerate([((0.85, 0.55, 0.3), 0.78), ((0.78, 0.48, 0.25), 0.9)]):
            ctx.set_source_rgb(*c)
            ctx.move_to(0, g)
            x = 0
            ph = r.uniform(0, 6)
            while x <= w + 20:
                ctx.line_to(x, g * base - 30 * math.sin(x / 140 + ph) - 15 * math.sin(x / 57))
                x += 20
            ctx.line_to(w, g)
            ctx.close_path()
            ctx.fill()
        grad_v(ctx, 0, g, w, h - g, [(0, (0.82, 0.58, 0.32)), (1, (0.55, 0.36, 0.2))])

    def draw_front(self, ctx, t, st):
        s = st.get("sand", 0)
        if s > 0:
            ctx.set_source_rgba(0.85, 0.65, 0.4, 0.45 * s)
            ctx.paint()


ENVS = {c.name: c for c in (Env, Prison, Fire, Mine, NightPark, NeonVoid, Storm, Desert)}


def make_env(spec, w, h, base_dir=None, seed=0):
    spec = dict(spec or {})
    typ = spec.get("type", "plain")
    if typ == "custom":
        import importlib.util
        import os
        path = os.path.join(base_dir or ".", spec["module"])
        sp = importlib.util.spec_from_file_location("custom_env_" + str(abs(hash(path))), path)
        mod = importlib.util.module_from_spec(sp)
        sp.loader.exec_module(mod)
        cls = getattr(mod, spec.get("class", "CustomEnv"))
    else:
        if typ not in ENVS:
            raise ValueError(f"Unknown environment '{typ}'. Available: {sorted(ENVS)} or 'custom'.")
        cls = ENVS[typ]
    return cls(w, h, spec, seed)
