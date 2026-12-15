"""Props and particle effects drawn in lane-local coordinates.

Positions in specs are fractions of the lane (x of width, y of height) unless noted.
Every prop may set "layer": "back" | "front" and "show": [t_from, t_to].
"""
import math
import random
import cairo
from .core import clamp, lerp, keyed, ease_in, ease_out, noise1, rounded_rect
from .envs import radial

SFX = []  # not used at runtime; audio events come from Prop.sfx()


class Prop:
    layer = "back"

    def __init__(self, spec, lane):
        self.s = spec
        self.lane = lane
        self.w, self.h = lane.w, lane.h
        self.ground = lane.env.ground
        self.layer = spec.get("layer", self.layer)
        self.seed = spec.get("seed", hash(str(sorted(spec.items()))) & 0xFFFF)

    def X(self, f):
        return f * self.w

    def Y(self, f):
        return f * self.h

    def visible(self, t):
        sh = self.s.get("show")
        return not sh or (sh[0] <= t <= sh[1])

    def draw(self, ctx, t, chars):
        pass

    def sfx(self):
        return []

    def fx(self):
        return []


class Chain(Prop):
    layer = "front"

    def draw(self, ctx, t, chars):
        ax = self.X(self.s.get("anchor_x", 0.08))
        ay = self.Y(self.s["anchor_y"]) if "anchor_y" in self.s else self.ground - 6
        bt = self.s.get("break_t", 1e9)
        ch = chars.get(self.s.get("to"))
        if t < bt and ch is not None:
            jx, jy = ch["J"][self.s.get("joint", "an_n")]
        else:
            ln = self.s.get("loose_len", 0.12) * self.w
            jx, jy = ax + ln, self.ground - 3
        dist = math.hypot(jx - ax, jy - ay)
        sag = max(0.0, 90 - dist * 0.25) if t < bt else 0
        n = max(6, int(dist / 9))
        ctx.set_line_width(2.4)
        ctx.set_source_rgb(0.62, 0.64, 0.68)
        for i in range(n + 1):
            k = i / n
            x = lerp(ax, jx, k)
            y = lerp(ay, jy, k) + sag * 4 * k * (1 - k)
            if t >= bt:
                y = min(y, self.ground - 3)
            ang = math.atan2(jy - ay, jx - ax)
            ctx.save()
            ctx.translate(x, y)
            ctx.rotate(ang + (math.pi / 2 if i % 2 else 0))
            ctx.scale(1, 0.55)
            ctx.arc(0, 0, 5, 0, 2 * math.pi)
            ctx.restore()
            ctx.stroke()
        ctx.set_source_rgb(0.35, 0.36, 0.4)
        ctx.arc(ax, ay, 6, 0, 2 * math.pi)
        ctx.fill()

    def sfx(self):
        out = []
        if "break_t" in self.s:
            out.append((self.s["break_t"], "chain_break", 1.0))
        return out

    def fx(self):
        return []


class Slab(Prop):
    """A beam/slab. Either keyframes [[t, x, y, angle], ...] or fall_t + rest."""
    layer = "front"

    def _state(self, t):
        if "keys" in self.s:
            k = self.s["keys"]
            v = keyed([[a[0], a[1:]] for a in k], t)
            return v[0], v[1], v[2]
        x = self.s.get("x", 0.5)
        ft = self.s.get("fall_t", 0)
        y0 = self.s.get("from_y", -0.25)
        rest = self.s.get("rest_y", None)
        thick = self.s.get("thick", 0.07)
        ry = rest if rest is not None else (self.ground / self.h - thick / 2)
        a1 = self.s.get("angle", 8)
        if t < ft:
            return x, y0, a1 * 0.3
        k = ease_in((t - ft) / self.s.get("fall_dur", 0.45))
        bounce = 0.0
        if k >= 1:
            dt = t - ft - self.s.get("fall_dur", 0.45)
            bounce = math.exp(-dt * 9) * abs(math.sin(dt * 18)) * 0.015
        return x, lerp(y0, ry, k) - bounce, lerp(a1 * 0.3, a1, k)

    def draw(self, ctx, t, chars):
        x, y, a = self._state(t)
        w = self.s.get("w", 0.32) * self.w
        th = self.s.get("thick", 0.07) * self.h
        col = self.s.get("color", [0.42, 0.40, 0.38])
        ctx.save()
        ctx.translate(self.X(x), self.Y(y))
        ctx.rotate(math.radians(a))
        rounded_rect(ctx, -w / 2, -th / 2, w, th, 5)
        ctx.set_source_rgb(*col)
        ctx.fill_preserve()
        ctx.set_source_rgba(0, 0, 0, 0.45)
        ctx.set_line_width(2)
        ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 0.12)
        ctx.rectangle(-w / 2 + 6, -th / 2 + 3, w - 12, 3)
        ctx.fill()
        ctx.set_source_rgba(0, 0, 0, 0.25)
        for i in range(1, 4):
            ctx.rectangle(-w / 2 + i * w / 4, -th / 2 + 2, 2, th - 4)
            ctx.fill()
        ctx.restore()

    def _land(self):
        if "fall_t" in self.s:
            return self.s["fall_t"] + self.s.get("fall_dur", 0.45)
        return None

    def sfx(self):
        lt = self._land()
        out = []
        if lt is not None:
            out += [(self.s["fall_t"] - 0.15, "creak", 0.6), (lt, "impact", 1.0)]
        return out

    def fx(self):
        lt = self._land()
        if lt is None:
            return []
        return [dict(t=lt, kind="dust", x=self.s.get("x", 0.5), y=self.ground / self.h, n=14),
                dict(t=lt, kind="debris", x=self.s.get("x", 0.5), y=self.ground / self.h - 0.02, n=12)]


class Rubble(Prop):
    layer = "front"

    def __init__(self, spec, lane):
        super().__init__(spec, lane)
        r = random.Random(self.seed)
        x, w, hh = spec.get("x", 0.5), spec.get("w", 0.22), spec.get("h", 0.6)
        self.rocks = []
        for i in range(60):
            px = r.gauss(x, w / 4)
            top = hh * (1 - abs(px - x) / (w / 1.4))
            if top <= 0:
                continue
            py = r.uniform(0, top)
            self.rocks.append((px, py, r.uniform(0.022, 0.042), r.uniform(0.36, 0.52), r.uniform(0, 6.28)))
        self.rocks.sort(key=lambda q: q[1])

    def draw(self, ctx, t, chars):
        clr = keyed(self.s.get("clear", []), t, 0.0)
        n = len(self.rocks)
        keep = int(n * (1 - clr))
        for (px, py, rr, v, rot) in self.rocks[:keep]:
            cx = self.X(px)
            cy = self.ground - py * (self.ground - 0.08 * self.h)
            R = rr * self.w
            ctx.save()
            ctx.translate(cx, cy)
            ctx.rotate(rot)
            for k in range(8):
                a = k * math.pi / 4
                rr2 = R * (0.82 + 0.18 * math.sin(k * 2.3 + rot * 3))
                px2, py2 = math.cos(a) * rr2, math.sin(a) * rr2 * 0.8
                if k == 0:
                    ctx.move_to(px2, py2)
                else:
                    ctx.line_to(px2, py2)
            ctx.close_path()
            ctx.set_source_rgb(v * 1.1, v * 0.95, v * 0.85)
            ctx.fill_preserve()
            ctx.set_source_rgba(0, 0, 0, 0.45)
            ctx.set_line_width(1.6)
            ctx.stroke()
            ctx.set_source_rgba(1, 1, 1, 0.12)
            ctx.arc(-R * 0.25, -R * 0.25, R * 0.35, 0, 2 * math.pi)
            ctx.fill()
            ctx.restore()


class Door(Prop):
    def _open(self, t):
        if "open" in self.s:
            return keyed(self.s["open"], t)
        ot = self.s.get("open_t", 1e9)
        return ease_out((t - ot) / 0.6) if t >= ot else 0.0

    def draw(self, ctx, t, chars):
        o = self._open(t)
        x = self.X(self.s.get("x", 0.88))
        dw = self.s.get("w", 0.1) * self.w
        dh = self.s.get("h", 0.62) * self.h
        top = self.ground - dh
        if o > 0:
            radial(ctx, x + dw / 2, self.ground - dh / 2, dh * 1.3, (1, 0.9, 0.45), 0.55 * o)
            ctx.set_source_rgba(1, 0.93, 0.55, o)
            ctx.rectangle(x, top, dw, dh)
            ctx.fill()
            ctx.set_source_rgba(1, 0.95, 0.65, 0.25 * o)
            ctx.move_to(x, top)
            ctx.line_to(x, self.ground)
            ctx.line_to(x - dw * 3.2, self.ground)
            ctx.close_path()
            ctx.fill()
        else:
            ctx.set_source_rgb(0.06, 0.06, 0.08)
            ctx.rectangle(x, top, dw, dh)
            ctx.fill()
        pw = dw * (1 - 0.85 * o)
        style = self.s.get("style", "bars")
        if style == "bars":
            ctx.set_source_rgb(0.32, 0.34, 0.38)
            ctx.set_line_width(4)
            for i in range(5):
                bx = x + (i + 0.5) * pw / 5
                ctx.move_to(bx, top)
                ctx.line_to(bx, self.ground)
            ctx.stroke()
            ctx.rectangle(x, top, pw, dh)
            ctx.stroke()
            ctx.set_source_rgb(0.75, 0.6, 0.2)
            ctx.arc(x + pw * 0.15, top + dh * 0.55, 4, 0, 2 * math.pi)
            ctx.fill()
        else:
            ctx.set_source_rgb(0.25, 0.2, 0.17)
            ctx.rectangle(x, top, pw, dh)
            ctx.fill()
        ctx.set_source_rgb(0.15, 0.15, 0.17)
        ctx.set_line_width(5)
        ctx.rectangle(x - 3, top - 3, dw + 6, dh + 3)
        ctx.stroke()

    def sfx(self):
        if "open_t" in self.s:
            return [(self.s["open_t"], "door", 1.0), (self.s["open_t"] + 0.1, "swell", 0.8)]
        return []


class Diamonds(Prop):
    def __init__(self, spec, lane):
        super().__init__(spec, lane)
        r = random.Random(self.seed)
        x0, x1 = spec.get("x0", 0.62), spec.get("x1", 0.98)
        self.d = [(r.uniform(x0, x1), r.uniform(spec.get("y0", 0.15), spec.get("y1", 0.95)),
                   r.uniform(0.6, 1.2), r.uniform(0, 6.28)) for _ in range(spec.get("n", 26))]

    def draw(self, ctx, t, chars):
        a = keyed(self.s.get("alpha", []), t, 1.0)
        glow = keyed(self.s.get("glow", []), t, 0.0)
        for (x, y, sz, ph) in self.d:
            cx, cy = self.X(x), self.Y(y)
            S = 13 * sz * (self.h / 380)
            tw = 0.75 + 0.25 * math.sin(t * 3 + ph)
            if glow > 0:
                radial(ctx, cx, cy, S * 4, (0.6, 0.85, 1), 0.25 * glow * a)
            ctx.move_to(cx - S, cy - S * 0.35)
            ctx.line_to(cx - S * 0.55, cy - S * 0.8)
            ctx.line_to(cx + S * 0.55, cy - S * 0.8)
            ctx.line_to(cx + S, cy - S * 0.35)
            ctx.line_to(cx, cy + S * 0.9)
            ctx.close_path()
            ctx.set_source_rgba(0.62 * tw, 0.86 * tw, 1.0 * tw, 0.95 * a)
            ctx.fill()
            ctx.move_to(cx - S * 0.55, cy - S * 0.8)
            ctx.line_to(cx, cy - S * 0.35)
            ctx.line_to(cx + S * 0.55, cy - S * 0.8)
            ctx.set_source_rgba(1, 1, 1, 0.6 * a)
            ctx.set_line_width(1.2)
            ctx.stroke()


class Bar(Prop):
    def draw(self, ctx, t, chars):
        x0, x1, y = self.X(self.s.get("x0", 0.05)), self.X(self.s.get("x1", 0.95)), self.Y(self.s.get("y", 0.25))
        ctx.set_source_rgb(0.5, 0.52, 0.56)
        ctx.set_line_width(7)
        ctx.move_to(x0, self.ground)
        ctx.line_to(x0, y)
        ctx.line_to(x1, y)
        ctx.line_to(x1, self.ground)
        ctx.stroke()
        ctx.set_source_rgba(1, 1, 1, 0.25)
        ctx.set_line_width(2)
        ctx.move_to(x0, y - 2)
        ctx.line_to(x1, y - 2)
        ctx.stroke()
        for px in self.s.get("posts", []):
            ctx.set_source_rgb(0.5, 0.52, 0.56)
            ctx.set_line_width(7)
            ctx.move_to(self.X(px), y)
            ctx.line_to(self.X(px), self.ground)
            ctx.stroke()


class Rope(Prop):
    def draw(self, ctx, t, chars):
        x = self.X(self.s.get("x", 0.5))
        sway = 3 * math.sin(t * 1.3 + self.seed)
        ctx.set_source_rgba(0.85, 0.85, 0.88, 0.8)
        ctx.set_line_width(2.2)
        ctx.move_to(x, self.Y(self.s.get("y0", -0.05)))
        ctx.curve_to(x + sway, self.h * 0.3, x - sway, self.h * 0.6, x, self.Y(self.s.get("y1", 1.05)))
        ctx.stroke()


class Platform(Prop):
    def draw(self, ctx, t, chars):
        x0, x1, y = self.X(self.s.get("x0", 0)), self.X(self.s.get("x1", 1)), self.Y(self.s.get("y", 0.15))
        ctx.set_source_rgb(*self.s.get("color", [0.35, 0.36, 0.4]))
        ctx.rectangle(x0, y, x1 - x0, 6)
        ctx.fill()
        if "flag_x" in self.s:
            fx = self.X(self.s["flag_x"])
            ctx.set_source_rgb(0.8, 0.8, 0.82)
            ctx.set_line_width(3)
            ctx.move_to(fx, y)
            ctx.line_to(fx, y - 70)
            ctx.stroke()
            ctx.set_source_rgb(*self.s.get("flag_color", [0.2, 0.5, 1.0]))
            wv = 5 * math.sin(t * 5)
            ctx.move_to(fx, y - 70)
            ctx.curve_to(fx + 20, y - 75 + wv, fx + 30, y - 65 - wv, fx + 45, y - 68 + wv)
            ctx.line_to(fx + 45, y - 45 + wv)
            ctx.curve_to(fx + 30, y - 42 - wv, fx + 20, y - 52 + wv, fx, y - 47)
            ctx.close_path()
            ctx.fill()


class Item(Prop):
    """Small lying objects: pickaxe, key, hanger, bottle."""

    def draw(self, ctx, t, chars):
        kind = self.s.get("kind", "pickaxe")
        x, y = self.X(self.s.get("x", 0.5)), self.ground - 4
        a = math.radians(self.s.get("angle", -10))
        ctx.save()
        ctx.translate(x, y)
        ctx.rotate(a)
        sc = self.h / 380
        if kind == "pickaxe":
            ctx.set_source_rgb(0.55, 0.38, 0.22)
            ctx.set_line_width(4 * sc)
            ctx.move_to(-35 * sc, 0)
            ctx.line_to(25 * sc, 0)
            ctx.stroke()
            ctx.set_source_rgb(0.78, 0.8, 0.84)
            ctx.set_line_width(5 * sc)
            ctx.move_to(25 * sc, -18 * sc)
            ctx.curve_to(30 * sc, -5 * sc, 30 * sc, 5 * sc, 25 * sc, 18 * sc)
            ctx.stroke()
        elif kind == "key":
            ctx.set_source_rgb(0.95, 0.78, 0.25)
            ctx.set_line_width(3 * sc)
            ctx.arc(-10 * sc, -6 * sc, 6 * sc, 0, 2 * math.pi)
            ctx.stroke()
            ctx.move_to(-4 * sc, -6 * sc)
            ctx.line_to(14 * sc, -6 * sc)
            ctx.line_to(14 * sc, 0)
            ctx.stroke()
        else:
            ctx.set_source_rgb(0.6, 0.6, 0.65)
            ctx.rectangle(-8 * sc, -14 * sc, 16 * sc, 14 * sc)
            ctx.fill()
        ctx.restore()


class Blood(Prop):
    layer = "front"

    def draw(self, ctx, t, chars):
        k = keyed(self.s.get("grow", [[self.s.get("t", 0), 0], [self.s.get("t", 0) + 2, 1]]), t, 0)
        if k <= 0:
            return
        x = self.X(self.s.get("x", 0.5))
        ctx.save()
        ctx.translate(x, self.ground + 2)
        ctx.scale(1, 0.18)
        ctx.set_source_rgba(0.62, 0.02, 0.05, 0.9)
        ctx.arc(0, 0, 45 * k * (self.h / 380), 0, 2 * math.pi)
        ctx.fill()
        ctx.restore()


class Sign(Prop):
    def draw(self, ctx, t, chars):
        x, y = self.X(self.s.get("x", 0.5)), self.Y(self.s.get("y", 0.2))
        txt = self.s.get("text", "EXIT")
        ctx.select_font_face("DejaVu Sans", 0, 1)
        ctx.set_font_size(self.s.get("size", 14))
        e = ctx.text_extents(txt)
        bg = self.s.get("bg", [0.1, 0.55, 0.3])
        ctx.set_source_rgb(*bg)
        rounded_rect(ctx, x - e.width / 2 - 8, y - e.height - 6, e.width + 16, e.height + 12, 3)
        ctx.fill()
        ctx.set_source_rgb(*self.s.get("fg", [0.9, 1, 0.9]))
        ctx.move_to(x - e.width / 2 - e.x_bearing, y)
        ctx.show_text(txt)


class WallBlock(Prop):
    """Brick wall that cracks (crack keys 0..1) and bursts at break_t."""
    layer = "front"

    def draw(self, ctx, t, chars):
        bt = self.s.get("break_t", 1e9)
        if t >= bt:
            return
        x, w = self.X(self.s.get("x", 0.6)), self.s.get("w", 0.06) * self.w
        top = self.ground - self.s.get("h", 0.8) * self.h
        ctx.set_source_rgb(*self.s.get("color", [0.42, 0.24, 0.18]))
        ctx.rectangle(x, top, w, self.ground - top)
        ctx.fill()
        ctx.set_source_rgba(0, 0, 0, 0.35)
        ctx.set_line_width(1.5)
        yy = top
        row = 0
        while yy < self.ground:
            ctx.move_to(x, yy)
            ctx.line_to(x + w, yy)
            off = w / 2 if row % 2 else 0
            ctx.move_to(x + off + w / 4, yy)
            ctx.line_to(x + off + w / 4, yy + 16)
            yy += 16
            row += 1
        ctx.stroke()
        c = keyed(self.s.get("crack", []), t, 0)
        if c > 0:
            r = random.Random(self.seed)
            ctx.set_source_rgba(0, 0, 0, 0.8)
            ctx.set_line_width(2)
            for i in range(int(6 * c) + 1):
                px, py = x + r.uniform(0, w), r.uniform(top, self.ground)
                ctx.move_to(px, py)
                for _ in range(3):
                    px += r.uniform(-10, 10)
                    py += r.uniform(-14, 14)
                    ctx.line_to(px, py)
                ctx.stroke()

    def sfx(self):
        if "break_t" in self.s:
            return [(self.s["break_t"], "crumble", 1.0), (self.s["break_t"], "impact", 0.8)]
        return []

    def fx(self):
        if "break_t" in self.s:
            x = self.s.get("x", 0.6) + self.s.get("w", 0.06) / 2
            return [dict(t=self.s["break_t"], kind="debris", x=x, y=0.6, n=26, dir=self.s.get("dir", 1)),
                    dict(t=self.s["break_t"], kind="dust", x=x, y=0.7, n=12)]
        return []


class Crate(Prop):
    def draw(self, ctx, t, chars):
        x, sz = self.X(self.s.get("x", 0.5)), self.s.get("size", 0.18) * self.h
        y = self.ground - sz
        ctx.set_source_rgb(0.5, 0.36, 0.22)
        ctx.rectangle(x - sz / 2, y, sz, sz)
        ctx.fill()
        ctx.set_source_rgb(0.32, 0.22, 0.13)
        ctx.set_line_width(4)
        ctx.rectangle(x - sz / 2, y, sz, sz)
        ctx.move_to(x - sz / 2, y)
        ctx.line_to(x + sz / 2, y + sz)
        ctx.stroke()


class Ladder(Prop):
    def draw(self, ctx, t, chars):
        x = self.X(self.s.get("x", 0.5))
        y0, y1 = self.Y(self.s.get("y0", 0.1)), self.ground
        ctx.set_source_rgb(0.55, 0.4, 0.25)
        ctx.set_line_width(4)
        for dx in (-14, 14):
            ctx.move_to(x + dx, y0)
            ctx.line_to(x + dx, y1)
        yy = y0 + 10
        while yy < y1:
            ctx.move_to(x - 14, yy)
            ctx.line_to(x + 14, yy)
            yy += 22
        ctx.stroke()


PROPS = {"chain": Chain, "beam": Slab, "slab": Slab, "rubble": Rubble, "door": Door, "diamonds": Diamonds,
         "bar": Bar, "rope": Rope, "platform": Platform, "item": Item, "blood": Blood, "sign": Sign,
         "wall_block": WallBlock, "crate": Crate, "ladder": Ladder}


def make_prop(spec, lane):
    typ = spec.get("type")
    if typ not in PROPS:
        raise ValueError(f"Unknown prop '{typ}'. Available: {sorted(PROPS)}")
    return PROPS[typ](spec, lane)


# ----------------------------------------------------------------------------- particles
FX_KINDS = {
    #        n, speed, gravity, life, size, colour
    "debris": (16, 420, 1400, 1.2, (3, 8), [(0.45, 0.4, 0.36), (0.32, 0.28, 0.25)]),
    "chips": (6, 300, 1300, 0.6, (1.5, 3.5), [(0.6, 0.55, 0.48), (0.4, 0.36, 0.3)]),
    "sparks": (14, 520, 900, 0.45, (1.2, 2.4), [(1, 0.8, 0.3), (1, 0.55, 0.15)]),
    "dust": (10, 120, -40, 1.4, (18, 40), [(0.55, 0.5, 0.45)]),
    "smoke": (8, 60, -120, 2.2, (20, 45), [(0.3, 0.3, 0.32)]),
    "splash": (16, 380, 1300, 0.8, (2, 4.5), [(0.7, 0.88, 1.0), (0.5, 0.72, 0.9)]),
    "blood": (10, 260, 1300, 0.9, (2, 4), [(0.7, 0.02, 0.05)]),
    "stars": (18, 300, 0, 1.0, (2, 4), [(1, 1, 1), (1, 0.95, 0.6)]),
    "tears": (2, 40, 600, 0.8, (1.5, 2.5), [(0.6, 0.8, 1.0)]),
}


def draw_fx(ctx, bursts, t, ground, scale=1.0):
    for b in bursts:
        dt = t - b["t"]
        kind = FX_KINDS.get(b["kind"], FX_KINDS["debris"])
        n0, sp, grav, life, (s0, s1), cols = kind
        if dt < 0 or dt > life:
            continue
        r = random.Random(b.get("seed", int(b["t"] * 1000) + int(b["x"])))
        n = b.get("n", n0)
        d = b.get("dir", 0)
        for i in range(n):
            if b["kind"] in ("dust", "smoke"):
                ang = r.uniform(math.pi * 1.05, math.pi * 1.95)
            elif d > 0:
                ang = r.uniform(-math.pi * 0.45, 0.05)
            elif d < 0:
                ang = r.uniform(math.pi * 0.95, math.pi * 1.45)
            else:
                ang = r.uniform(-math.pi * 0.95, -math.pi * 0.05)
            v = sp * r.uniform(0.4, 1.0) * scale
            x = b["x"] + math.cos(ang) * v * dt
            y = b["y"] + math.sin(ang) * v * dt + 0.5 * grav * scale * dt * dt
            if grav > 0:
                y = min(y, ground - 2)
            k = dt / life
            sz = r.uniform(s0, s1) * scale * (1 + (1.6 * k if b["kind"] in ("dust", "smoke") else 0))
            c = cols[i % len(cols)]
            a = (1 - k) * (0.5 if b["kind"] in ("dust", "smoke") else 1.0)
            if b["kind"] in ("dust", "smoke"):
                radial(ctx, x, y, sz, c, a)
            elif b["kind"] == "stars":
                ctx.set_source_rgba(c[0], c[1], c[2], a)
                ctx.move_to(x - sz * 2, y)
                ctx.line_to(x + sz * 2, y)
                ctx.move_to(x, y - sz * 2)
                ctx.line_to(x, y + sz * 2)
                ctx.set_line_width(1.5)
                ctx.stroke()
            else:
                ctx.set_source_rgba(c[0], c[1], c[2], a)
                if b["kind"] in ("debris", "chips"):
                    ctx.rectangle(x - sz / 2, y - sz / 2, sz, sz * 0.8)
                else:
                    ctx.arc(x, y, sz, 0, 2 * math.pi)
                ctx.fill()
