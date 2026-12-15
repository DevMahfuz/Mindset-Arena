"""Shared math, easing, colour and keyframe helpers for the Mindset Arena engine."""
import math
import random

W, H = 1080, 1920


def clamp(v, a=0.0, b=1.0):
    return a if v < a else b if v > b else v


def lerp(a, b, t):
    return a + (b - a) * t


def ease_in_out(t):
    t = clamp(t)
    return t * t * (3 - 2 * t)


def ease_out(t):
    t = clamp(t)
    return 1 - (1 - t) ** 3


def ease_in(t):
    t = clamp(t)
    return t * t * t


def ease_out_back(t, s=1.70158):
    t = clamp(t) - 1
    return t * t * ((s + 1) * t + s) + 1


EASES = {"linear": clamp, "inout": ease_in_out, "out": ease_out, "in": ease_in, "back": ease_out_back}


def hex2rgb(h):
    if isinstance(h, (list, tuple)):
        return tuple(h[:3])
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def mix(c1, c2, t):
    return tuple(lerp(a, b, t) for a, b in zip(c1, c2))


def grey_of(c):
    g = 0.3 * c[0] + 0.59 * c[1] + 0.11 * c[2]
    g = 0.45 + 0.35 * g
    return (g, g, g)


def keyed(keys, t, default=0.0, ease="inout"):
    """Interpolate [[t, value], ...] keyframes. Values may be numbers or lists."""
    if not keys:
        return default
    if t <= keys[0][0]:
        return keys[0][1]
    for (t0, v0), (t1, v1) in zip(keys, keys[1:]):
        if t0 <= t <= t1:
            k = EASES.get(ease, ease_in_out)((t - t0) / max(1e-6, t1 - t0))
            if isinstance(v0, (list, tuple)):
                return [lerp(a, b, k) for a, b in zip(v0, v1)]
            if isinstance(v0, str):
                return v0 if k < 0.5 else v1
            return lerp(v0, v1, k)
    return keys[-1][1]


def window(t, t0, dur, fade_in=0.15, fade_out=0.2):
    """0..1 envelope for something shown from t0 for dur seconds."""
    if t < t0 or t > t0 + dur:
        return 0.0
    a = clamp((t - t0) / max(fade_in, 1e-6))
    b = clamp((t0 + dur - t) / max(fade_out, 1e-6))
    return min(a, b)


def noise1(x, seed=0):
    """Smooth 1D value noise in [-1, 1]."""
    i = math.floor(x)
    f = x - i

    def h(n):
        r = random.Random((n * 7919 + seed * 104729) & 0xFFFFFFFF)
        return r.uniform(-1, 1)
    u = f * f * (3 - 2 * f)
    return lerp(h(i), h(i + 1), u)


def rounded_rect(ctx, x, y, w, h, r):
    r = min(r, w / 2, h / 2)
    ctx.new_sub_path()
    ctx.arc(x + w - r, y + r, r, -math.pi / 2, 0)
    ctx.arc(x + w - r, y + h - r, r, 0, math.pi / 2)
    ctx.arc(x + r, y + h - r, r, math.pi / 2, math.pi)
    ctx.arc(x + r, y + r, r, math.pi, 1.5 * math.pi)
    ctx.close_path()


# Default mindset palette (flat "Varkyn" style) – storyboards can override.
PALETTE = {
    "motivation": "#F7C31B",
    "discipline": "#2E6BFF",
    "obsession": "#EE2A3C",
    "madness": "#A6EB1F",
    "insanity": "#A6EB1F",
    "mania": "#E0202E",
    "anger": "#FF5A6E",
    "purpose": "#FFF4D6",
    "ego": "#FF4B4B",
    "fear": "#9B7BFF",
    "laziness": "#9AA3AD",
    "patience": "#2FD6B4",
    "consistency": "#36C2FF",
    "greed": "#FFB020",
    "hope": "#FFD966",
    "confidence": "#FF8A1F",
    "focus": "#4FD1FF",
    "doubt": "#B48CFF",
    "talent": "#FF7AD9",
    "hard work": "#3DDC84",
    "regret": "#8899AA",
}


def color_for(name, override=None):
    if override:
        return hex2rgb(override)
    return hex2rgb(PALETTE.get(name.lower().strip(), "#FFFFFF"))
