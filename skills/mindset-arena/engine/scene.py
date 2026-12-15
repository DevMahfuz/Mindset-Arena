"""Storyboard -> frames. Builds lanes, characters, props, HUD and the audio cue list."""
import math
import os
import random
import cairo
from .core import (W, H, clamp, lerp, keyed, window, noise1, hex2rgb, mix, color_for, rounded_rect,
                   EASES, ease_out_back, ease_out)
from . import figure as fig
from .envs import make_env, radial
from .props import make_prop, draw_fx

THEMES = {
    "varkyn": dict(title_font="ArenaHeavy", label_font="ArenaHeavy", say_font="ArenaBold", card_font="ArenaHeavy",
                   title_size=80, title_spacing=0, label_size=27, accent="#FF8A1F", lane_gap=8, lane_radius=0,
                   lane_border=None, figure_style="flat", header_bg=("#0D1220", "#000000"), say_size=34,
                   top=250, bottom=1760),
    "mindframe": dict(title_font="ArenaCond", label_font="ArenaCond", say_font="ArenaCond", card_font="ArenaCond",
                      title_size=62, title_spacing=3, label_size=26, accent="#E8B44A", lane_gap=18, lane_radius=16,
                      lane_border=(1, 1, 1, 0.10), figure_style="white", header_bg=("#000000", "#000000"),
                      say_size=30, top=270, bottom=1640),
    "neon": dict(title_font="ArenaHeavy", label_font="ArenaHeavy", say_font="ArenaHeavy", card_font="ArenaHeavy",
                 title_size=66, title_spacing=0, label_size=22, accent="#FFC93C", lane_gap=0, lane_radius=0,
                 lane_border=None, figure_style="neon", header_bg=("#000000", "#000000"), say_size=26,
                 top=0, bottom=1920),
}

FALLBACK_FONTS = {"ArenaHeavy": "Archivo Black", "ArenaBold": "DejaVu Sans", "ArenaCond": "Anton"}
_FONT_OK = {}


def font(ctx, family, size):
    fam = family if _FONT_OK.get(family, True) else FALLBACK_FONTS.get(family, "DejaVu Sans")
    bold = cairo.FONT_WEIGHT_BOLD if fam in ("DejaVu Sans",) else cairo.FONT_WEIGHT_NORMAL
    ctx.select_font_face(fam, cairo.FONT_SLANT_NORMAL, bold)
    ctx.set_font_size(size)


def set_font_availability(avail):
    _FONT_OK.update(avail)


def parse_markup(text):
    """'WHO REACHES THE *DIAMONDS?*' -> [(word, accent_bool), ...] tokens keeping spaces."""
    out, acc, buf = [], False, ""
    for ch in text:
        if ch == "*":
            if buf:
                out.append((buf, acc))
            buf, acc = "", not acc
        else:
            buf += ch
    if buf:
        out.append((buf, acc))
    return out


def text_width(ctx, s, spacing=0):
    e = ctx.text_extents(s)
    return e.x_advance + spacing * max(0, len(s) - 1)


def show_spaced(ctx, s, x, y, spacing):
    if not spacing:
        ctx.move_to(x, y)
        ctx.show_text(s)
        return
    for ch in s:
        ctx.move_to(x, y)
        ctx.show_text(ch)
        x += ctx.text_extents(ch).x_advance + spacing


def draw_rich_line(ctx, text, cx, y, family, size, color, accent, spacing=0, alpha=1.0, shadow=True,
                   accent_glow=False, max_w=None):
    font(ctx, family, size)
    toks = parse_markup(text)
    total = sum(text_width(ctx, t, spacing) for t, _ in toks) + spacing * max(0, len(toks) - 1)
    if max_w and total > max_w:
        size = size * max_w / total
        font(ctx, family, size)
        total = sum(text_width(ctx, t, spacing) for t, _ in toks) + spacing * max(0, len(toks) - 1)
    x = cx - total / 2
    for tok, acc in toks:
        col = accent if acc else color
        wtok = text_width(ctx, tok, spacing)
        if shadow:
            ctx.set_source_rgba(0, 0, 0, 0.55 * alpha)
            show_spaced(ctx, tok, x + 3, y + 4, spacing)
        if acc and accent_glow:
            for r in (6, 3):
                ctx.set_source_rgba(col[0], col[1], col[2], 0.12 * alpha)
                for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r)):
                    show_spaced(ctx, tok, x + dx, y + dy, spacing)
        if acc and not accent_glow:
            g = cairo.LinearGradient(0, y - size * 0.8, 0, y)
            g.add_color_stop_rgba(0, min(1, col[0] + 0.1), min(1, col[1] + 0.15), min(1, col[2] + 0.1), alpha)
            g.add_color_stop_rgba(1, col[0], col[1] * 0.85, col[2] * 0.8, alpha)
            ctx.set_source(g)
        else:
            ctx.set_source_rgba(col[0], col[1], col[2], alpha)
        show_spaced(ctx, tok, x, y, spacing)
        x += wtok + spacing
    return size


# --------------------------------------------------------------------------- state tracks
class Track:
    """Step/fade keyed state built from [{"t":..,"key":value}, ...]."""

    def __init__(self, items, key, default, fade=0.5, kind="num"):
        self.kind, self.default, self.fade = kind, default, fade
        self.ev = sorted([(i["t"], i[key], i.get("fade", fade)) for i in items if key in i])

    def at(self, t):
        cur, prev, t0, fd = self.default, self.default, -1e9, 0
        for (et, v, f) in self.ev:
            if et <= t:
                prev, cur, t0, fd = cur, v, et, f
        if self.kind == "step" or fd <= 0:
            return cur
        k = clamp((t - t0) / fd)
        if self.kind == "num":
            return lerp(prev if prev is not None else 0, cur if cur is not None else 0, k)
        if self.kind == "color":
            a = hex2rgb(prev) if prev else None
            b = hex2rgb(cur) if cur else None
            if a is None and b is None:
                return None, 0
            if a is None:
                return b, k
            if b is None:
                return a, 1 - k
            return mix(a, b, k), 1.0
        return cur


# --------------------------------------------------------------------------- character
class Character:
    def __init__(self, spec, lane, theme):
        self.s = spec
        self.lane = lane
        self.id = spec.get("id", lane.id)
        self.name = spec.get("name", lane.label)
        self.color = color_for(self.name or "", spec.get("color") or lane.color_hex)
        self.style = spec.get("style", theme["figure_style"])
        self.face = spec.get("face", "none")
        self.scale = spec.get("scale", 1.0) * lane.env.figure_scale()
        self.beats = sorted(spec.get("beats", [{"t": 0, "a": "idle"}]), key=lambda b: b["t"])
        if self.beats[0]["t"] > 0:
            self.beats.insert(0, {"t": 0, "a": "idle"})
        self.say = spec.get("say", [])
        st = spec.get("states", [])
        self.tr_grey = Track(st, "grey", 0.0, 0.6)
        self.tr_alpha = Track(st, "alpha", 1.0, 0.4)
        self.tr_shake = Track(st, "shake", 0.0, 0.2)
        self.tr_glow = Track(st, "glow", spec.get("glow"), 0.4, "color")
        self.tr_color = Track(st, "color", None, 0.5, "color")
        self.tr_style = Track(st, "style", self.style, 0, "step")
        self.tr_face = Track(st, "face", self.face, 0, "step")
        self.tr_held = Track(st, "held", spec.get("held"), 0, "step")
        self.tr_outline = Track(st, "outline", spec.get("outline"), 0, "step")
        self._prepare(spec)

    def _prepare(self, spec):
        x = spec.get("x", 0.4)
        y = spec.get("y", 0.3)
        f = spec.get("facing", 1)
        for i, b in enumerate(self.beats):
            nxt = self.beats[i + 1]["t"] if i + 1 < len(self.beats) else 1e9
            b["_t1"] = b["t"] + b["dur"] if "dur" in b else nxt
            b["_x0"], b["_y0"] = x, y
            if "x" in b:
                b["_x0"] = x = b["x"]
            if "y" in b:
                b["_y0"] = y = b["y"]
            if "to_x" in b:
                if b["to_x"] < x - 1e-4:
                    f = -1
                elif b["to_x"] > x + 1e-4:
                    f = 1
                x = b["to_x"]
            if "to_y" in b:
                y = b["to_y"]
            if "facing" in b:
                f = b["facing"]
            b["_f"] = f
            b["_x1"], b["_y1"] = x, y

    def _beat_at(self, t):
        idx = 0
        for i, b in enumerate(self.beats):
            if b["t"] <= t:
                idx = i
        return idx

    def _pos(self, b, t):
        if b["_t1"] >= 1e8 or b["_t1"] <= b["t"]:
            k = 1.0 if ("to_x" in b or "to_y" in b) else 0.0
        else:
            ez = EASES.get(b.get("ease", "linear" if b["a"] in ("walk", "run", "tired", "crawl", "climb") else "inout"))
            k = ez((t - b["t"]) / (b["_t1"] - b["t"]))
        x = lerp(b["_x0"], b["_x1"], k)
        y = lerp(b["_y0"], b["_y1"], k)
        return x, y

    def _joints_for(self, b, t):
        name = b["a"]
        fn = fig.ACTIONS.get(name, fig.ACTIONS["idle"])[0]
        prm = dict(b.get("p", {}))
        r = fn(max(0.0, t - b["t"]), prm)
        J = fig.solve(r["pose"], b["_f"] * (-1 if r.get("flip") else 1))
        xf, yf = self._pos(b, t)
        lane = self.lane
        X = xf * lane.w
        if r.get("anchor") == "hands":
            P = fig.place(J, X, yf * lane.h, self.scale, anchor="hands")
        else:
            gy = lane.env.ground if "ground" not in b else b["ground"] * lane.h
            grounded = r.get("grounded", True)
            P = fig.place(J, X, gy if grounded else yf * lane.h, self.scale, grounded=grounded, jump=r.get("jump", 0))
        return P, r

    def at(self, t):
        i = self._beat_at(t)
        b = self.beats[i]
        P, r = self._joints_for(b, t)
        blend = b.get("blend", 0.2)
        if i > 0 and t - b["t"] < blend:
            Pp, _ = self._joints_for(self.beats[i - 1], t)
            P = fig.blend_joints(Pp, P, clamp((t - b["t"]) / blend))
        sh = self.tr_shake.at(t) + r.get("shake", 0) * 1.5
        if sh > 0:
            dx, dy = noise1(t * 30, 1) * sh * 2, noise1(t * 30, 2) * sh * 2
            P = {k: ((v[0] + dx, v[1] + dy) if isinstance(v, tuple) else v) for k, v in P.items()}
        col = self.color
        cc = self.tr_color.at(t)
        if cc and cc[0] is not None:
            col = mix(col, cc[0], cc[1])
        glow = self.tr_glow.at(t)
        held = r.get("held") or self.tr_held.at(t)
        return dict(J=P, color=col, grey=self.tr_grey.at(t), alpha=self.tr_alpha.at(t),
                    glow=glow, style=self.tr_style.at(t), face=self.tr_face.at(t), held=held,
                    outline=self.tr_outline.at(t), beat=b)

    def draw(self, ctx, st):
        glow = st["glow"]
        gcol = None
        if glow and glow[0] is not None and glow[1] > 0.01:
            gcol = glow[0]
        outline = hex2rgb(st["outline"]) if st["outline"] else None
        if st["alpha"] <= 0.01:
            return
        if gcol is not None and glow[1] < 0.99:
            # fade glow by drawing figure twice is costly; approximate by scaling alpha of glow colour
            gcol = mix((0, 0, 0), gcol, glow[1])
        fig.draw_figure(ctx, st["J"], st["color"], style=st["style"], alpha=st["alpha"], glow=gcol,
                        face=st["face"], held=st["held"], outline=outline, grey=st["grey"])

    # audio + auto fx
    def cues(self, n_chars):
        out, fx = [], []
        lane = self.lane
        step_vol = 0.22 / math.sqrt(max(1, n_chars))
        for b in self.beats:
            name = b["a"]
            spec = fig.ACTIONS.get(name, (None, None))[1]
            t0, t1 = b["t"], min(b["_t1"], lane.scene.duration)
            if spec:
                snd, phases = spec
                per = b.get("p", {}).get("period", fig.DEFAULT_PERIOD.get(name, 1.0))
                cyc = per * (2 if name == "punch" else 1)
                k = 0
                while t0 + k * cyc < t1:
                    for ph in phases:
                        tt = t0 + (k + ph) * per if name != "punch" else t0 + k * cyc + ph * per
                        if t0 <= tt < t1:
                            vol = {"step": step_vol * (1.3 if name == "run" else 1.0), "clink": 0.55, "punch": 0.5,
                                   "tick": 0.35, "grab": 0.25, "drag": 0.2}.get(snd, 0.4)
                            out.append((tt, snd, vol))
                            if snd == "clink":
                                xf, _ = self._pos(b, tt)
                                fx.append(dict(t=tt, kind="chips", x=xf + b["_f"] * 0.045,
                                               y=lane.env.ground / lane.h - 0.22, dir=-b["_f"], n=6))
                    k += 1
            if name == "collapse":
                out.append((t0 + b.get("p", {}).get("dur_fall", 0.55), "body_fall", 0.8))
                xf, _ = self._pos(b, t0 + 0.6)
                fx.append(dict(t=t0 + 0.55, kind="dust", x=xf + b["_f"] * 0.05, y=lane.env.ground / lane.h, n=8))
            if name in ("jump", "fall"):
                out.append((t0, "whoosh", 0.5))
        for s in self.say:
            out.append((s["t"], "glitch" if s.get("style") == "shout" else "pop", 0.45))
        for e in self.tr_grey.ev:
            if e[1] and e[1] > 0.5:
                out.append((e[0], "fail", 0.6))
        return out, fx


# --------------------------------------------------------------------------- lane
class Lane:
    def __init__(self, spec, rect, scene, theme, idx):
        self.s = spec
        self.scene = scene
        self.theme = theme
        self.idx = idx
        self.id = spec.get("id", f"lane{idx}")
        self.label = spec.get("label", self.id.upper())
        self.color_hex = spec.get("color")
        self.color = color_for(self.label, self.color_hex)
        self.x, self.y, self.w, self.h = rect
        self.env = make_env(spec.get("env", {"type": "plain"}), int(self.w), int(self.h), scene.base_dir,
                            seed=scene.seed + idx * 17)
        self.env_keys = spec.get("env_keys", {})
        self.static = cairo.ImageSurface(cairo.FORMAT_ARGB32, int(self.w), int(self.h))
        self.env.draw_static(cairo.Context(self.static))
        chars = spec.get("characters") or ([spec["character"]] if "character" in spec else [])
        self.chars = []
        for c in chars:
            c = dict(c)
            if "id" not in c:
                c["id"] = self.id
            if "name" not in c:
                c["name"] = self.label
            if "beats" not in c and "beats" in spec and len(chars) == 1:
                c["beats"] = spec["beats"]
            if "say" not in c and "say" in spec and len(chars) == 1:
                c["say"] = spec["say"]
            if "states" not in c and "states" in spec and len(chars) == 1:
                c["states"] = spec["states"]
            self.chars.append(Character(c, self, theme))
        self.props = [make_prop(p, self) for p in spec.get("props", [])]
        self.fx = []
        for f in spec.get("fx", []):
            f = dict(f)
            self.fx.append(f)
        for p in self.props:
            self.fx += p.fx()
        self.char_cues = []
        n_all = scene.n_chars
        for c in self.chars:
            cu, fx = c.cues(n_all)
            self.char_cues += cu
            self.fx += fx
        for f in self.fx:
            f.setdefault("seed", int(f["t"] * 997) + idx)
            f["_x"] = f["x"] * self.w if f["x"] <= 1.5 else f["x"]
            f["_y"] = f.get("y", 0.7) * self.h if f.get("y", 0.7) <= 1.5 else f["y"]
        self._bursts = []
        for f in self.fx:
            b = dict(t=f["t"], kind=f["kind"], x=f["_x"], y=f["_y"], dir=f.get("dir", 0), seed=f["seed"])
            if f.get("n"):
                b["n"] = f["n"]
            self._bursts.append(b)
        self.tr_grey = Track(spec.get("lane_states", []), "grey", 0.0, 0.8)
        self.tr_dim = Track(spec.get("lane_states", []), "dim", 0.0, 0.5)
        self.labels = sorted(spec.get("label_changes", []), key=lambda e: e["t"])
        self.badges = sorted(spec.get("badges", []), key=lambda e: e["t"])
        self.titles = spec.get("titles", [])
        self.shakes = spec.get("shakes", [])
        self.flashes = spec.get("flashes", [])

    def env_state(self, t):
        st = dict(self.env.defaults)
        for k, keys in self.env_keys.items():
            st[k] = keyed(keys, t, st.get(k, 0))
        return st

    def label_at(self, t):
        lab, col = self.label, self.color
        for e in self.labels:
            if e["t"] <= t:
                lab = e.get("label", lab)
                col = color_for(lab, e.get("color")) if e.get("color") else col
        return lab, col

    def draw(self, ctx, t, ending_grey=0.0):
        th = self.theme
        ctx.save()
        if th["lane_radius"]:
            rounded_rect(ctx, self.x, self.y, self.w, self.h, th["lane_radius"])
        else:
            ctx.rectangle(self.x, self.y, self.w, self.h)
        ctx.clip()
        sx = sy = 0.0
        for s in self.shakes:
            a = window(t, s["t"], s.get("dur", 0.4), 0.02, s.get("dur", 0.4)) * s.get("amp", 10)
            sx += noise1(t * 40, 7) * a
            sy += noise1(t * 40, 8) * a
        ctx.translate(self.x + sx, self.y + sy)
        ctx.set_source_surface(self.static, 0, 0)
        ctx.paint()
        st = self.env_state(t)
        self.env.draw_back(ctx, t, st)
        cstate = {}
        for c in self.chars:
            cstate[c.id] = c.at(t)
        for p in self.props:
            if p.layer == "back" and p.visible(t):
                p.draw(ctx, t, cstate)
        order = sorted(self.chars, key=lambda c: c.s.get("z", 0))
        for c in order:
            c.draw(ctx, cstate[c.id])
        for p in self.props:
            if p.layer == "front" and p.visible(t):
                p.draw(ctx, t, cstate)
        draw_fx(ctx, self._bursts, t, self.env.ground, self.env.figure_scale() / 2.8)
        self.env.draw_front(ctx, t, st)
        # speech
        for c in self.chars:
            for s in c.say:
                self._draw_say(ctx, t, c, cstate[c.id], s)
        # lane title overlay (e.g. INSANITY)
        for tt in self.titles:
            a = window(t, tt["t"], tt.get("dur", 1.2), 0.08, 0.3)
            if a > 0:
                ctx.set_source_rgba(0, 0, 0, 0.88 * a)
                ctx.paint()
                col = color_for(tt["text"], tt.get("color")) if tt.get("color") else self.color
                k = ease_out_back(clamp((t - tt["t"]) / 0.35))
                size = 64 * (0.7 + 0.3 * k) * (self.h / 380)
                font(ctx, th["title_font"], size)
                e = ctx.text_extents(tt["text"])
                cx, cy = self.w / 2, self.h / 2 + e.height / 2
                for r, al in ((7, 0.12), (4, 0.2)):
                    ctx.set_source_rgba(col[0], col[1], col[2], al * a)
                    for dx, dy in ((r, 0), (-r, 0), (0, r), (0, -r)):
                        ctx.move_to(cx - e.width / 2 - e.x_bearing + dx, cy + dy)
                        ctx.show_text(tt["text"])
                ctx.set_source_rgba(col[0], col[1], col[2], a)
                ctx.move_to(cx - e.width / 2 - e.x_bearing + noise1(t * 30, 3) * 3, cy)
                ctx.show_text(tt["text"])
        for fl in self.flashes:
            a = window(t, fl["t"], fl.get("dur", 0.25), 0.01, fl.get("dur", 0.25))
            if a > 0:
                c = hex2rgb(fl.get("color", "#FFFFFF"))
                ctx.set_source_rgba(c[0], c[1], c[2], 0.8 * a)
                ctx.paint()
        g = max(self.tr_grey.at(t), ending_grey)
        if g > 0.001:
            ctx.set_operator(cairo.OPERATOR_HSL_SATURATION)
            ctx.set_source_rgba(0.5, 0.5, 0.5, g)
            ctx.paint()
            ctx.set_operator(cairo.OPERATOR_OVER)
            ctx.set_source_rgba(0, 0, 0, 0.35 * g)
            ctx.paint()
        d = self.tr_dim.at(t)
        if d > 0:
            ctx.set_source_rgba(0, 0, 0, d)
            ctx.paint()
        self._draw_label(ctx, t, g)
        ctx.restore()
        if th["lane_border"]:
            ctx.save()
            rounded_rect(ctx, self.x + 0.5, self.y + 0.5, self.w - 1, self.h - 1, th["lane_radius"])
            ctx.set_source_rgba(*th["lane_border"])
            ctx.set_line_width(2)
            ctx.stroke()
            ctx.restore()

    def _draw_label(self, ctx, t, grey):
        if self.s.get("hide_label") or self.scene.layout == "stage":
            return
        th = self.theme
        grad = cairo.LinearGradient(0, 0, 0, 60)
        grad.add_color_stop_rgba(0, 0, 0, 0, 0.55)
        grad.add_color_stop_rgba(1, 0, 0, 0, 0)
        ctx.set_source(grad)
        ctx.rectangle(0, 0, self.w, 60)
        ctx.fill()
        lab, col = self.label_at(t)
        col = mix(col, (0.6, 0.6, 0.6), grey * 0.7)
        sz = th["label_size"]
        x, y = 16, 14 + sz
        ctx.set_source_rgb(*col)
        ctx.arc(x + 6, y - sz * 0.36, 5.5, 0, 2 * math.pi)
        ctx.fill()
        font(ctx, th["label_font"], sz)
        lab_col = col if self.theme is not THEMES["mindframe"] else (1, 1, 1)
        if self.theme is THEMES["mindframe"] and self.s.get("label_color_text"):
            lab_col = col
        ctx.set_source_rgba(0, 0, 0, 0.6)
        show_spaced(ctx, lab, x + 20 + 2, y + 2, th["title_spacing"])
        ctx.set_source_rgb(*lab_col)
        show_spaced(ctx, lab, x + 20, y, th["title_spacing"])
        w = text_width(ctx, lab, th["title_spacing"])
        bx = x + 20 + w + 10
        for b in self.badges:
            if b["t"] <= t:
                k = ease_out_back(clamp((t - b["t"]) / 0.3))
                font(ctx, th["label_font"], sz * 0.78 * k + 0.1)
                ctx.set_source_rgba(1, 1, 1, 0.92)
                ctx.move_to(bx, y - 2)
                ctx.show_text("· " + b["text"])
                bx += text_width(ctx, "· " + b["text"]) + 10

    def _draw_say(self, ctx, t, c, st, s):
        dur = s.get("dur", max(1.4, 0.32 * len(s["text"].split()) + 0.8))
        a = window(t, s["t"], dur, 0.05, 0.25)
        if a <= 0:
            return
        th = self.theme
        style = s.get("style", "talk")
        col = hex2rgb(s["color"]) if s.get("color") else mix(st["color"], (1, 1, 1), 0.15 if style != "shout" else 0)
        if style == "shout" and not s.get("color"):
            col = (0.95, 0.12, 0.2)
        raw = s["text"]
        plain = raw.replace("*", "")
        words = plain.split()
        shown = min(len(words), int((t - s["t"]) / 0.09) + 1)
        nshow = len(" ".join(words[:shown]))
        size = th["say_size"] * (self.h / 380) ** 0.5 * (1.25 if style == "shout" else 1.0) * s.get("size", 1.0)
        font(ctx, th["say_font"], size)
        full = text_width(ctx, plain)
        J = st["J"]
        hx, hy = J["head"]
        f = J["facing"]
        min_y = 70 if not self.s.get("hide_label") and self.scene.layout != "stage" else size + 8
        head_top = hy - fig.HEAD_R * J["scale"]
        side = s.get("side")
        if style == "shout" and head_top - 26 < min_y + 4 and side is None:
            side = "beside"
        if s.get("pos") == "center":
            x0, y0 = self.w / 2 - full / 2, self.h * 0.35
        elif side == "above" or (style == "shout" and side != "beside"):
            x0, y0 = hx - full / 2, head_top - (12 if style != "shout" else 26)
        else:
            off = fig.HEAD_R * J["scale"] + 16
            x0 = hx + off if f > 0 else hx - off - full
            y0 = hy + size * 0.3
            if x0 + full > self.w - 14 and f > 0:
                x0 = hx - off - full
            elif x0 < 14 and f < 0:
                x0 = hx + off
        x0 = clamp(x0, 14, max(14, self.w - full - 14))
        y0 = clamp(y0, min_y, self.h - 12)
        # tokens with accent colour (*word* -> accent)
        toks, acc, buf, count = [], False, "", 0
        for ch in raw:
            if ch == "*":
                if buf:
                    toks.append((buf, acc))
                buf, acc = "", not acc
                continue
            if count >= nshow:
                break
            buf += ch
            count += 1
        if buf:
            toks.append((buf, acc))
        acc_col = hex2rgb(s.get("accent", "#EE2A3C"))
        pop = ease_out_back(clamp((t - s["t"]) / 0.18))
        ctx.save()
        ctx.translate(x0 + full / 2, y0)
        ctx.scale(pop, pop)
        ctx.translate(-full / 2, 0)
        txt = "".join(tk for tk, _ in toks)
        if style == "shout":
            j = 3
            for dx, cc in ((-j, (0.1, 0.9, 1)), (j, (1, 0.1, 0.3))):
                ctx.set_source_rgba(cc[0], cc[1], cc[2], 0.45 * a)
                ctx.move_to(dx + noise1(t * 25, 5) * 2, noise1(t * 25, 6) * 2)
                ctx.show_text(txt)
        ctx.set_source_rgba(0, 0, 0, 0.75 * a)
        for dx, dy in ((2, 2), (-1, 2), (2, -1), (0, 3)):
            ctx.move_to(dx, dy)
            ctx.show_text(txt)
        x = 0.0
        for tk, ac in toks:
            c2 = acc_col if ac else col
            ctx.set_source_rgba(c2[0], c2[1], c2[2], a)
            ctx.move_to(x, 0)
            ctx.show_text(tk)
            x += ctx.text_extents(tk).x_advance
        ctx.restore()


# --------------------------------------------------------------------------- scene
class Scene:
    def __init__(self, sb, base_dir="."):
        self.sb = sb
        self.base_dir = base_dir
        meta = sb.get("meta", {})
        self.duration = float(meta.get("duration", 35))
        self.fps = int(meta.get("fps", 30))
        self.seed = int(meta.get("seed", 1))
        self.theme_name = meta.get("theme", "varkyn")
        self.theme = dict(THEMES[self.theme_name])
        self.theme.update(sb.get("theme_overrides", {}))
        if self.theme_name in THEMES and not sb.get("theme_overrides"):
            self.theme = THEMES[self.theme_name]
        self.layout = sb.get("layout", "lanes")
        self.header = sb.get("header", {})
        self.accent = hex2rgb(self.header.get("accent", self.theme["accent"]))
        lanes = sb.get("lanes", [])
        if self.layout == "stage":
            lanes = [sb["stage"]] if "stage" in sb else lanes[:1]
        self.n_chars = sum(len(l.get("characters") or [1]) for l in lanes)
        top = self.header.get("top", self.theme["top"] if self.layout == "lanes" else sb.get("stage_top", 330))
        bottom = self.header.get("bottom", self.theme["bottom"] if self.layout == "lanes" else sb.get("stage_bottom", 1640))
        gap = self.theme["lane_gap"]
        margin = 14 if self.theme["lane_radius"] else 0
        n = max(1, len(lanes))
        lh = (bottom - top - gap * (n - 1)) / n
        self.lanes = []
        for i, ls in enumerate(lanes):
            rect = (margin, top + i * (lh + gap), W - 2 * margin, lh)
            if self.layout == "stage":
                rect = (margin, top, W - 2 * margin, bottom - top)
            self.lanes.append(Lane(ls, rect, self, self.theme, i))
        self.cards = sb.get("cards", [])
        self.ending = sb.get("ending")
        self.hud = sb.get("hud", {})
        self.flashes = sb.get("flashes", [])
        self.watermark = meta.get("watermark")

    # ---------------------------------------------------------------- frame
    def render(self, ctx, t):
        ctx.set_source_rgb(0, 0, 0)
        ctx.paint()
        hb = self.theme["header_bg"]
        g = cairo.LinearGradient(0, 0, 0, self.theme["top"] if self.layout == "lanes" else 330)
        g.add_color_stop_rgb(0, *hex2rgb(hb[0]))
        g.add_color_stop_rgb(1, *hex2rgb(hb[1]))
        ctx.set_source(g)
        ctx.rectangle(0, 0, W, self.theme["top"] if self.layout == "lanes" else 330)
        ctx.fill()
        e_grey = 0.0
        e_k = 0.0
        if self.ending:
            e_k = clamp((t - self.ending["t"]) / 0.6)
        for ln in self.lanes:
            eg = 0.0
            if self.ending and self.ending.get("grey_others", True) and ln.id != self.ending.get("winner"):
                eg = e_k * self.ending.get("grey_amount", 0.85)
            ln.draw(ctx, t, eg)
        self._draw_header(ctx, t, e_k)
        self._draw_hud(ctx, t)
        for c in self.cards:
            a = window(t, c["t"], c.get("dur", 1.6), 0.25, 0.3)
            if a > 0:
                ctx.set_source_rgba(0, 0, 0, a)
                ctx.paint()
                font(ctx, self.theme["card_font"], c.get("size", 64))
                sp = 6
                w = text_width(ctx, c["text"], sp)
                k = ease_out(clamp((t - c["t"]) / 0.6))
                ctx.set_source_rgba(1, 1, 1, a)
                show_spaced(ctx, c["text"], W / 2 - w / 2, H / 2 + 20 - 14 * (1 - k), sp)
                ctx.set_source_rgba(1, 1, 1, 0.5 * a)
                ctx.rectangle(W / 2 - w * 0.35 * k, H / 2 + 50, w * 0.7 * k, 2)
                ctx.fill()
        for fl in self.flashes:
            a = window(t, fl["t"], fl.get("dur", 0.3), 0.01, fl.get("dur", 0.3))
            if a > 0:
                c = hex2rgb(fl.get("color", "#FFFFFF"))
                ctx.set_source_rgba(c[0], c[1], c[2], 0.85 * a)
                ctx.paint()
        fo = self.sb.get("meta", {}).get("fade_out", 0.5)
        if t > self.duration - fo:
            ctx.set_source_rgba(0, 0, 0, clamp((t - (self.duration - fo)) / fo))
            ctx.paint()

    def _draw_header(self, ctx, t, e_k):
        th = self.theme
        lines = self.header.get("lines", ["WHO *WINS?*"])
        top = th["top"] if self.layout == "lanes" else 330
        if self.layout == "stage" and self.header.get("hide"):
            return
        alpha_main = 1 - e_k
        if "until" in self.header:
            alpha_main *= clamp(1 - (t - self.header["until"]) / 0.5)
        size = self.header.get("size", th["title_size"])
        accent_glow = self.theme_name == "mindframe"
        white = hex2rgb(self.header.get("color", "#FFFFFF"))
        if self.theme_name == "mindframe":
            white = (0.88, 0.88, 0.88)

        def block(lines, alpha):
            n = len(lines)
            lh = size * 1.08
            y0 = top / 2 - (n * lh) / 2 + size * 0.82 + self.header.get("y_offset", 0)
            for i, ln in enumerate(lines):
                draw_rich_line(ctx, ln, W / 2 + self.header.get("x_offset", 0), y0 + i * lh, th["title_font"], size,
                               white, self.accent, th["title_spacing"], alpha, shadow=True, accent_glow=accent_glow,
                               max_w=W - 200)
        if alpha_main > 0:
            block(lines, alpha_main)
        if self.ending and e_k > 0:
            block(self.ending.get("lines", ["WHICH ONE ARE *YOU?*"]), e_k)
        if self.watermark:
            font(ctx, "ArenaHeavy", 17)
            wm = self.watermark
            ew = text_width(ctx, wm)
            ctx.set_source_rgba(1, 1, 1, 0.85)
            ctx.move_to(W - 60 - ew / 2, 72)
            ctx.show_text(wm)
            # tiny stick mascot under the watermark
            J = fig.place(fig.solve(dict(fig.STAND, lean=-4, ua_n=-20, fa_n=40, th_n=60, sh_n=-100, th_f=50,
                                         sh_f=-95), -1), W - 60, 160, 0.72)
            fig.draw_figure(ctx, J, (0.05, 0.05, 0.05), style="outline", outline=(1, 1, 1), face="eye")

    def _draw_hud(self, ctx, t):
        hud = self.hud
        if not hud:
            return
        th = self.theme
        big = hud.get("big")
        y = hud.get("y", 130)
        if big:
            txt = keyed(big, t, "")
            if txt:
                draw_rich_line(ctx, txt, W / 2, y, th["title_font"], hud.get("big_size", 72),
                               (0.88, 0.88, 0.88), self.accent, 5, 1.0, shadow=True)
        cs = hud.get("counters", [])
        n = len(cs)
        for i, c in enumerate(cs):
            cx = W * c.get("x", (i + 0.5) / max(1, n))
            col = color_for(c["label"], c.get("color"))
            lab_col = col if c.get("label_colored", False) else (0.85, 0.85, 0.85)
            font(ctx, th["label_font"], 22)
            wl = text_width(ctx, c["label"], 2)
            ctx.set_source_rgb(*lab_col)
            show_spaced(ctx, c["label"], cx - wl / 2, y + 60, 2)
            v = keyed(c["keys"], t, 0, ease=c.get("ease", "linear"))
            s = f"{int(round(v)):,}"
            font(ctx, th["title_font"], 40)
            wv = text_width(ctx, s)
            ctx.set_source_rgb(*(col if c.get("value_colored", True) else (1, 1, 1)))
            ctx.move_to(cx - wv / 2, y + 108)
            ctx.show_text(s)

    # ---------------------------------------------------------------- audio cues
    def audio_cues(self):
        cues = []
        for ln in self.lanes:
            cues += ln.char_cues
            for p in ln.props:
                cues += p.sfx()
            for f in ln.fx:
                snd = {"debris": "crumble", "splash": "splash", "blood": "splat", "stars": "chime",
                       "sparks": "zap"}.get(f["kind"])
                if snd and not f.get("silent"):
                    cues.append((f["t"], snd, f.get("vol", 0.5)))
            for b in ln.badges:
                cues.append((b["t"], "ding", 0.7))
            for tt in ln.titles:
                cues += [(tt["t"], "glitch", 0.7), (tt["t"], "boom", 0.6)]
            for s in ln.shakes:
                cues.append((s["t"], "impact", s.get("vol", 0.6)))
            for lc in ln.labels:
                if lc.get("sound", True):
                    cues.append((lc["t"], "glitch", 0.5))
            for e in ln.tr_grey.ev:
                if e[1] and e[1] > 0.5:
                    cues.append((e[0], "fail", 0.5))
        for c in self.cards:
            cues.append((c["t"], "whoosh", 0.7))
        for f in self.flashes:
            cues.append((f["t"], "boom", 0.7))
        if self.ending:
            cues += [(self.ending["t"], "boom", 0.9), (self.ending["t"] - 0.6, "swell", 0.6)]
        for s in self.sb.get("sfx", []):
            cues.append((s["t"], s["name"], s.get("vol", 0.7)))
        cues = [c for c in cues if 0 <= c[0] < self.duration]
        return sorted(cues)

    def ambience(self):
        """[(loop_name, [[t, vol], ...]), ...] built from lane environments."""
        out = []
        n = max(1, len(self.lanes))
        for ln in self.lanes:
            typ = ln.env.name
            k = ln.env_keys
            if typ == "fire":
                keys = [[a, 0.3 * v / n] for a, v in k.get("fire", [[0, 0.4]])]
                out.append(("fire_loop", keys))
            elif typ == "prison":
                out.append(("water_loop", [[0, 0.12 / n]]))
            elif typ in ("storm",) or (typ == "night_park" and "rain" in k):
                keys = [[a, 0.3 * v / n] for a, v in k.get("rain", [[0, 0.8]])]
                out.append(("rain_loop", keys))
            elif typ == "desert":
                out.append(("wind_loop", [[0, 0.25 / n]]))
            elif typ == "mine":
                out.append(("cave_loop", [[0, 0.25 / n]]))
        return out
