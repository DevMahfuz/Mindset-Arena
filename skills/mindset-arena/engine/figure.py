"""Stick-figure rig: proportions, pose library, procedural actions and drawing styles.

Angles are in degrees, measured from "pointing straight down", rotating toward the
direction the figure faces (90 = forward, 180 = straight up, -90 = backward).
Arm angles are relative to the torso lean; forearm/shin angles are relative to the
upper limb (shin < 0 bends the knee naturally).
"""
import math
from .core import clamp, lerp, ease_in, ease_out, ease_in_out, keyed, noise1, mix, grey_of

# Proportions in rig units (figure ~90 units tall).
HEAD_R = 9.0
SPINE = 30.0
UA, FA = 16.0, 15.0
TH, SH = 20.0, 20.0
LW = 5.2

POSE_KEYS = ["lean", "head", "ua_n", "fa_n", "ua_f", "fa_f", "th_n", "sh_n", "th_f", "sh_f", "rot"]

STAND = dict(lean=3, head=0, ua_n=8, fa_n=10, ua_f=-8, fa_f=10, th_n=5, sh_n=-3, th_f=-5, sh_f=-2, rot=0)

ARMS = {
    "down": dict(ua_n=8, fa_n=10, ua_f=-8, fa_f=10),
    "up": dict(ua_n=165, fa_n=8, ua_f=150, fa_f=10),
    "forward": dict(ua_n=85, fa_n=5, ua_f=80, fa_f=5),
    "hips": dict(ua_n=-40, fa_n=95, ua_f=-25, fa_f=80),
    "carry": dict(ua_n=65, fa_n=55, ua_f=60, fa_f=60),
    "head": dict(ua_n=150, fa_n=125, ua_f=140, fa_f=130),
    "behind": dict(ua_n=-30, fa_n=-10, ua_f=-35, fa_f=-10),
    "fists": dict(ua_n=40, fa_n=100, ua_f=30, fa_f=110),
}


def _pose(**kw):
    p = dict(STAND)
    p.update(kw)
    return p


def _arms(p, name):
    if name and name in ARMS:
        p.update(ARMS[name])
    return p


# --------------------------------------------------------------------------- actions
# Each action: fn(tl, prm) -> dict(pose=..., grounded=bool, jump=px_units, held=str|None, anchor=None|"hands")
# `period` and `hits` describe the cycle for automatic sound effects.

def a_idle(tl, prm):
    b = math.sin(tl * 2.2)
    p = _pose(lean=3 + 1.5 * b, ua_n=8 + 2 * b, ua_f=-8 - 2 * b)
    return dict(pose=_arms(p, prm.get("arms")))


def _walk_legs(ph, amp, knee):
    s, c = math.sin(ph), math.cos(ph)
    return dict(th_n=amp * s, th_f=-amp * s,
                sh_n=-5 - knee * max(0.0, c), sh_f=-5 - knee * max(0.0, -c))


def a_walk(tl, prm):
    per = prm.get("period", 0.9)
    ph = 2 * math.pi * tl / per
    s = math.sin(ph)
    p = _pose(lean=5, ua_n=-22 * s, ua_f=22 * s, fa_n=18, fa_f=18, **_walk_legs(ph, 24, 38))
    return dict(pose=_arms(p, prm.get("arms")))


def a_run(tl, prm):
    per = prm.get("period", 0.5)
    ph = 2 * math.pi * tl / per
    s, c = math.sin(ph), math.cos(ph)
    p = _pose(lean=16, head=-6,
              th_n=18 + 44 * s, th_f=18 - 44 * s,
              sh_n=-25 - 70 * max(0.0, -c), sh_f=-25 - 70 * max(0.0, c),
              ua_n=40 - 55 * s, ua_f=40 + 55 * s, fa_n=85, fa_f=85)
    return dict(pose=_arms(p, prm.get("arms")), jump=2.5 * abs(math.cos(ph)))


def a_tired(tl, prm):
    per = prm.get("period", 1.5)
    ph = 2 * math.pi * tl / per
    s = math.sin(ph)
    p = _pose(lean=24, head=28, ua_n=14 - 6 * s, ua_f=10 + 6 * s, fa_n=8, fa_f=8, **_walk_legs(ph, 14, 25))
    return dict(pose=p)


def a_swing(tl, prm):
    per = prm.get("period", 0.75)
    k = (tl / per) % 1.0
    ua = keyed([[0, 60], [0.45, 200], [0.58, 92], [1.0, 60]], k)
    fa = keyed([[0, 10], [0.45, 25], [0.58, 0], [1.0, 10]], k)
    lean = keyed([[0, 12], [0.45, 0], [0.58, 26], [1.0, 12]], k)
    p = _pose(lean=lean, head=-5, ua_n=ua, fa_n=fa, ua_f=ua - 8, fa_f=fa + 10,
              th_n=24, sh_n=-18, th_f=-16, sh_f=-6)
    return dict(pose=p, held=prm.get("tool", "pickaxe"))


def a_punch(tl, prm):
    per = prm.get("period", 0.42)
    k = (tl / per) % 2.0
    jn = keyed([[0, 1], [0.35, 0], [1.0, 1], [2.0, 1]], k)
    jf = keyed([[0, 1], [1.0, 1], [1.35, 0], [2.0, 1]], k)
    p = _pose(lean=14, head=-4, ua_n=lerp(80, 40, jn), fa_n=lerp(5, 115, jn),
              ua_f=lerp(80, 30, jf), fa_f=lerp(5, 120, jf),
              th_n=22, sh_n=-14, th_f=-18, sh_f=-8)
    return dict(pose=p)


def a_strain(tl, prm):
    j = noise1(tl * 14, 3) * 3
    p = _pose(lean=-22 + j, head=-10, ua_n=80, fa_n=0, ua_f=75, fa_f=5,
              th_n=32, sh_n=-6, th_f=-12, sh_f=-16)
    return dict(pose=p, shake=1.2)


def a_push(tl, prm):
    per = prm.get("period", 1.6)
    ph = 2 * math.pi * tl / per
    j = noise1(tl * 12, 5) * 2.5
    p = _pose(lean=52 + j, head=-25, ua_n=105, fa_n=-8, ua_f=100, fa_f=-5,
              th_n=-18 + 10 * math.sin(ph), sh_n=-25, th_f=14 - 10 * math.sin(ph), sh_f=-45)
    return dict(pose=p, shake=1.0)


def a_lift(tl, prm):
    j = noise1(tl * 13, 9) * 3
    p = _pose(lean=4, head=-15, ua_n=168 + j, fa_n=-25, ua_f=160 - j, fa_f=-20,
              th_n=30, sh_n=-48, th_f=-24, sh_f=-30)
    return dict(pose=p, shake=1.5)


def a_hang(tl, prm):
    sw = math.sin(tl * 1.6) * 4
    p = _pose(lean=sw * 0.3, head=8, ua_n=178, fa_n=0, ua_f=176, fa_f=2,
              th_n=6 + sw, sh_n=-12, th_f=-3 + sw, sh_f=-8)
    return dict(pose=p, grounded=False, anchor="hands")


def a_pullup(tl, prm):
    per = prm.get("period", 1.1)
    k = (tl / per) % 1.0
    up = keyed([[0, 0], [0.45, 1], [0.6, 1], [1, 0]], k)
    p = _pose(lean=0, head=-5 * up, ua_n=lerp(178, 35, up), fa_n=lerp(0, 145, up),
              ua_f=lerp(176, 30, up), fa_f=lerp(2, 150, up),
              th_n=10 + 20 * up, sh_n=-15 - 40 * up, th_f=4 + 18 * up, sh_f=-10 - 35 * up)
    return dict(pose=p, grounded=False, anchor="hands")


def a_climb(tl, prm):
    per = prm.get("period", 0.9)
    ph = 2 * math.pi * tl / per
    s = math.sin(ph)
    p = _pose(lean=-4, head=-10, ua_n=165 + 15 * s, fa_n=-10 - 25 * max(0, s),
              ua_f=165 - 15 * s, fa_f=-10 - 25 * max(0, -s),
              th_n=40 + 35 * max(0, s), sh_n=-70, th_f=40 + 35 * max(0, -s), sh_f=-70)
    return dict(pose=p, grounded=False, anchor="hands")


def a_sit_sad(tl, prm):
    b = math.sin(tl * 1.4)
    p = _pose(lean=28 + b, head=30, ua_n=68, fa_n=40, ua_f=62, fa_f=45,
              th_n=118, sh_n=-118, th_f=112, sh_f=-112)
    return dict(pose=p)


def a_sit_meditate(tl, prm):
    b = math.sin(tl * 1.2)
    p = _pose(lean=0 + b * 0.5, head=0, ua_n=28, fa_n=35, ua_f=-28, fa_f=-35,
              th_n=100, sh_n=-172, th_f=96, sh_f=-165)
    return dict(pose=p)


def a_kneel(tl, prm):
    b = math.sin(tl * 1.3)
    p = _pose(lean=12 + b, head=22, ua_n=20, fa_n=15, ua_f=12, fa_f=15,
              th_n=88, sh_n=-88, th_f=-2, sh_f=-88)
    return dict(pose=_arms(p, prm.get("arms")))


def a_crouch(tl, prm):
    p = _pose(lean=32, head=-10, ua_n=60, fa_n=30, ua_f=50, fa_f=35,
              th_n=72, sh_n=-140, th_f=60, sh_f=-128)
    return dict(pose=_arms(p, prm.get("arms")))


def a_collapse(tl, prm):
    d = prm.get("dur_fall", 0.55)
    k = ease_in(tl / d)
    back = prm.get("back", False)
    rot = (-90 if back else 90) * k
    tw = 0 if tl < d else math.sin((tl - d) * 9) * max(0, 1 - (tl - d)) * 6
    p = _pose(lean=lerp(3, 0, k), head=lerp(0, 10, k) + tw, rot=rot,
              ua_n=lerp(8, 160, k), fa_n=10, ua_f=lerp(-8, 140, k), fa_f=15,
              th_n=lerp(5, 8, k), sh_n=-8, th_f=lerp(-5, -6, k), sh_f=-14)
    return dict(pose=p)


def a_lie(tl, prm):
    back = prm.get("back", False)
    b = math.sin(tl * 1.5) * 1.2
    p = _pose(lean=0, head=8 + b, rot=-90 if back else 90, ua_n=150, fa_n=20, ua_f=130, fa_f=10,
              th_n=8, sh_n=-10, th_f=-6, sh_f=-15)
    return dict(pose=p)


def a_crawl(tl, prm):
    per = prm.get("period", 1.2)
    ph = 2 * math.pi * tl / per
    s = math.sin(ph)
    p = _pose(lean=0, head=-25, rot=82, ua_n=150 + 30 * s, fa_n=-20 - 20 * max(0, s),
              ua_f=150 - 30 * s, fa_f=-20 - 20 * max(0, -s),
              th_n=10 + 10 * s, sh_n=-25, th_f=10 - 10 * s, sh_f=-10)
    return dict(pose=p)


def a_cheer(tl, prm):
    per = prm.get("period", 0.6)
    k = abs(math.sin(math.pi * tl / per))
    p = _pose(lean=-4, head=-18, ua_n=160 + 8 * k, fa_n=8, ua_f=148 - 8 * k, fa_f=10,
              th_n=8 + 10 * k, sh_n=-6 - 20 * k, th_f=-6, sh_f=-4 - 20 * k)
    return dict(pose=p, jump=10 * k)


def a_look(tl, prm):
    s = math.sin(tl * 2.4)
    p = _pose(lean=2, head=18 * s, **ARMS["hips"])
    return dict(pose=p, flip=s < -0.6)


def a_despair(tl, prm):
    b = math.sin(tl * 3.0) * 3
    p = _pose(lean=30 + b, head=30, th_n=88, sh_n=-88, th_f=-2, sh_f=-88, **ARMS["head"])
    return dict(pose=p)


def a_wave(tl, prm):
    s = math.sin(tl * 9)
    p = _pose(lean=0, head=-10, ua_n=160, fa_n=20 + 25 * s, ua_f=-8, fa_f=10)
    return dict(pose=p)


def a_jump(tl, prm):
    d = prm.get("dur", 0.6)
    k = clamp(tl / d)
    h = math.sin(math.pi * k) * prm.get("height", 30)
    p = _pose(lean=10, head=-10, ua_n=140, fa_n=20, ua_f=120, fa_f=20,
              th_n=60 * math.sin(math.pi * k), sh_n=-80 * math.sin(math.pi * k),
              th_f=20 * math.sin(math.pi * k), sh_f=-60 * math.sin(math.pi * k))
    return dict(pose=p, jump=h)


def a_fall(tl, prm):
    """Airborne flailing. Not grounded: beat y / to_y is the hip height (use ease "in" for gravity)."""
    s = math.sin(tl * 14)
    p = _pose(lean=-10, head=-20, ua_n=150 + 25 * s, fa_n=20, ua_f=130 - 25 * s, fa_f=25,
              th_n=30 + 15 * s, sh_n=-40, th_f=10 - 15 * s, sh_f=-30, rot=prm.get("spin", 0) * tl)
    return dict(pose=p, grounded=False)


def a_hold_pose(tl, prm):
    p = dict(STAND)
    p.update(prm.get("pose", {}))
    return dict(pose=_arms(p, prm.get("arms")))


ACTIONS = {
    "idle": (a_idle, None), "stand": (a_idle, None),
    "walk": (a_walk, ("step", [0.0, 0.5])),
    "run": (a_run, ("step", [0.0, 0.5])),
    "tired": (a_tired, ("step", [0.0, 0.5])),
    "swing": (a_swing, ("clink", [0.56])),
    "punch": (a_punch, ("punch", [0.35, 1.35])),
    "strain": (a_strain, None),
    "push": (a_push, None),
    "lift": (a_lift, None),
    "hang": (a_hang, None),
    "pullup": (a_pullup, ("tick", [0.5])),
    "climb": (a_climb, ("grab", [0.25, 0.75])),
    "sit_sad": (a_sit_sad, None),
    "sit_meditate": (a_sit_meditate, None),
    "kneel": (a_kneel, None),
    "crouch": (a_crouch, None),
    "collapse": (a_collapse, None),
    "lie": (a_lie, None),
    "crawl": (a_crawl, ("drag", [0.0, 0.5])),
    "cheer": (a_cheer, None),
    "look": (a_look, None),
    "despair": (a_despair, None),
    "wave": (a_wave, None),
    "jump": (a_jump, None),
    "fall": (a_fall, None),
    "pose": (a_hold_pose, None),
}

DEFAULT_PERIOD = {"walk": 0.9, "run": 0.5, "tired": 1.5, "swing": 0.75, "punch": 0.42,
                  "pullup": 1.1, "climb": 0.9, "crawl": 1.2}


# --------------------------------------------------------------------------- skeleton
def _v(a, f):
    r = math.radians(a)
    return (math.sin(r) * f, math.cos(r))


def solve(pose, facing=1):
    """Joint positions in rig units relative to the hip."""
    f = facing
    lean = pose["lean"]
    lr = math.radians(lean)
    up = (math.sin(lr) * f, -math.cos(lr))
    neck = (up[0] * SPINE, up[1] * SPINE)
    sh = (up[0] * SPINE * 0.9, up[1] * SPINE * 0.9)
    hr = math.radians(lean + pose["head"])
    head = (neck[0] + math.sin(hr) * f * (HEAD_R + 2.5), neck[1] - math.cos(hr) * (HEAD_R + 2.5))
    J = {"hip": (0.0, 0.0), "neck": neck, "sh": sh, "head": head}
    for s in ("n", "f"):
        a = pose["ua_" + s] + lean
        d1 = _v(a, f)
        el = (sh[0] + d1[0] * UA, sh[1] + d1[1] * UA)
        d2 = _v(a + pose["fa_" + s], f)
        wr = (el[0] + d2[0] * FA, el[1] + d2[1] * FA)
        J["el_" + s], J["wr_" + s] = el, wr
        J["fa_ang_" + s] = a + pose["fa_" + s]
        t = pose["th_" + s]
        d3 = _v(t, f)
        kn = (d3[0] * TH, d3[1] * TH)
        d4 = _v(t + pose["sh_" + s], f)
        an = (kn[0] + d4[0] * SH, kn[1] + d4[1] * SH)
        J["kn_" + s], J["an_" + s] = kn, an
    rot = pose.get("rot", 0)
    if rot:
        th = math.radians(rot * f)
        c, si = math.cos(th), math.sin(th)
        for k, v in list(J.items()):
            if isinstance(v, tuple):
                J[k] = (v[0] * c - v[1] * si, v[0] * si + v[1] * c)
        for s in ("n", "f"):
            J["fa_ang_" + s] += rot
    J["facing"] = f
    return J


def lowest(J):
    ys = [J["an_n"][1] + LW / 2, J["an_f"][1] + LW / 2, J["kn_n"][1] + LW / 2, J["kn_f"][1] + LW / 2,
          J["hip"][1] + LW / 2, J["wr_n"][1] + LW / 2, J["wr_f"][1] + LW / 2, J["head"][1] + HEAD_R,
          J["el_n"][1] + LW / 2, J["el_f"][1] + LW / 2, J["neck"][1] + LW / 2]
    return max(ys)


def place(J, x, y, scale, grounded=True, anchor=None, jump=0.0):
    """Convert rig joints to screen coords. Grounded: y is the floor; anchor='hands': y is the grip."""
    if anchor == "hands":
        ax = (J["wr_n"][0] + J["wr_f"][0]) / 2
        ay = min(J["wr_n"][1], J["wr_f"][1])
        ox, oy = x - ax * scale, y - ay * scale
    elif grounded:
        ox, oy = x, y - lowest(J) * scale - jump * scale
    else:
        ox, oy = x, y
    out = {}
    for k, v in J.items():
        if isinstance(v, tuple):
            out[k] = (ox + v[0] * scale, oy + v[1] * scale)
        else:
            out[k] = v
    out["scale"] = scale
    return out


def blend_joints(A, B, k):
    out = dict(B)
    for key, v in B.items():
        if isinstance(v, tuple) and key in A:
            a = A[key]
            out[key] = (lerp(a[0], v[0], k), lerp(a[1], v[1], k))
        elif key.startswith("fa_ang") and key in A:
            out[key] = lerp(A[key], v, k)
    return out


# --------------------------------------------------------------------------- drawing
def _line(ctx, a, b):
    ctx.move_to(*a)
    ctx.line_to(*b)


def _limbs(J):
    return [
        ("f", [J["sh"], J["el_f"], J["wr_f"]]),
        ("f", [J["hip"], J["kn_f"], J["an_f"]]),
        ("n", [J["hip"], J["neck"]]),
        ("n", [J["hip"], J["kn_n"], J["an_n"]]),
        ("n", [J["sh"], J["el_n"], J["wr_n"]]),
    ]


def _stroke_path(ctx, pts):
    ctx.move_to(*pts[0])
    for p in pts[1:]:
        ctx.line_to(*p)


def draw_held(ctx, J, held, col, s):
    if not held:
        return
    import cairo
    wr = J["wr_n"]
    ang = math.radians(J["fa_ang_n"])
    f = J["facing"]
    d = (math.sin(ang) * f, math.cos(ang))
    if held == "pickaxe":
        base = (wr[0] - d[0] * 6 * s, wr[1] - d[1] * 6 * s)
        tip = (wr[0] + d[0] * 26 * s, wr[1] + d[1] * 26 * s)
        ctx.set_line_cap(cairo.LINE_CAP_ROUND)
        ctx.set_source_rgb(0.55, 0.38, 0.22)
        ctx.set_line_width(2.6 * s)
        _line(ctx, base, tip)
        ctx.stroke()
        n = (-d[1], d[0])
        ctx.set_source_rgb(0.78, 0.8, 0.84)
        ctx.set_line_width(3.0 * s)
        ctx.move_to(tip[0] + n[0] * 12 * s - d[0] * 4 * s, tip[1] + n[1] * 12 * s - d[1] * 4 * s)
        ctx.curve_to(tip[0] + n[0] * 4 * s + d[0] * 2 * s, tip[1] + n[1] * 4 * s + d[1] * 2 * s,
                     tip[0] - n[0] * 4 * s + d[0] * 2 * s, tip[1] - n[1] * 4 * s + d[1] * 2 * s,
                     tip[0] - n[0] * 12 * s - d[0] * 4 * s, tip[1] - n[1] * 12 * s - d[1] * 4 * s)
        ctx.stroke()
    elif held in ("hammer", "stick", "torch", "sword"):
        tip = (wr[0] + d[0] * 22 * s, wr[1] + d[1] * 22 * s)
        ctx.set_source_rgb(0.5, 0.36, 0.2)
        ctx.set_line_width(2.6 * s)
        _line(ctx, wr, tip)
        ctx.stroke()
        if held == "hammer":
            n = (-d[1], d[0])
            ctx.set_source_rgb(0.6, 0.62, 0.66)
            ctx.set_line_width(6 * s)
            _line(ctx, (tip[0] - n[0] * 6 * s, tip[1] - n[1] * 6 * s), (tip[0] + n[0] * 6 * s, tip[1] + n[1] * 6 * s))
            ctx.stroke()
        if held == "torch":
            g = cairo.RadialGradient(tip[0], tip[1], 0, tip[0], tip[1], 30 * s)
            g.add_color_stop_rgba(0, 1, 0.8, 0.3, 0.9)
            g.add_color_stop_rgba(1, 1, 0.4, 0.1, 0)
            ctx.set_source(g)
            ctx.arc(tip[0], tip[1], 30 * s, 0, 2 * math.pi)
            ctx.fill()


def draw_figure(ctx, J, color, style="flat", alpha=1.0, glow=None, face="none", held=None,
                outline=None, grey=0.0):
    import cairo
    s = J["scale"]
    col = mix(color, grey_of(color), grey)
    if glow is not None:
        glow = mix(glow, grey_of(glow), grey)
    ctx.save()
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    hx, hy = J["head"]
    # soft aura / neon glow
    if glow is not None or style == "neon":
        gc = glow if glow is not None else col
        cx, cy = J["neck"]
        R = 70 * s
        g = cairo.RadialGradient(cx, cy, 0, cx, cy, R)
        g.add_color_stop_rgba(0, gc[0], gc[1], gc[2], 0.45 * alpha)
        g.add_color_stop_rgba(0.5, gc[0], gc[1], gc[2], 0.16 * alpha)
        g.add_color_stop_rgba(1, gc[0], gc[1], gc[2], 0)
        ctx.set_source(g)
        ctx.arc(cx, cy, R, 0, 2 * math.pi)
        ctx.fill()
        for wmul, a in ((3.2, 0.10), (2.1, 0.18)):
            ctx.set_source_rgba(gc[0], gc[1], gc[2], a * alpha)
            ctx.set_line_width(LW * s * wmul)
            for _, pts in _limbs(J):
                _stroke_path(ctx, pts)
                ctx.stroke()
            ctx.arc(hx, hy, HEAD_R * s * 1.25, 0, 2 * math.pi)
            ctx.fill()

    body = col
    edge = None
    if style == "outline":
        edge = outline if outline is not None else col
        body = (0.06, 0.06, 0.07)
    elif style in ("neon", "white"):
        body = mix(col, (1, 1, 1), 0.78 if style == "neon" else 0.92)
        body = mix(body, grey_of(body), grey)

    if edge is not None:
        ctx.set_source_rgba(edge[0], edge[1], edge[2], alpha)
        ctx.set_line_width(LW * s + 3.2 * s)
        for _, pts in _limbs(J):
            _stroke_path(ctx, pts)
            ctx.stroke()
        ctx.arc(hx, hy, HEAD_R * s + 1.6 * s, 0, 2 * math.pi)
        ctx.fill()

    for side, pts in _limbs(J):
        shade = 0.78 if (side == "f" and style == "flat") else 1.0
        ctx.set_source_rgba(body[0] * shade, body[1] * shade, body[2] * shade, alpha)
        ctx.set_line_width(LW * s)
        _stroke_path(ctx, pts)
        ctx.stroke()
    ctx.set_source_rgba(body[0], body[1], body[2], alpha)
    ctx.arc(hx, hy, HEAD_R * s, 0, 2 * math.pi)
    ctx.fill()

    if face and face != "none":
        f = J["facing"]
        ex = hx + f * HEAD_R * s * 0.45
        ey = hy - HEAD_R * s * 0.1
        dark = (0.08, 0.08, 0.1) if style != "outline" else edge
        ctx.set_source_rgba(dark[0], dark[1], dark[2], alpha)
        if face == "mad":
            ctx.set_source_rgba(1, 1, 1, alpha)
            ctx.arc(ex, ey, HEAD_R * s * 0.34, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_source_rgba(0.05, 0.05, 0.05, alpha)
            ctx.arc(ex + f * 1.2 * s, ey, HEAD_R * s * 0.13, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_line_width(1.3 * s)
            ctx.arc(hx + f * 2 * s, hy + 2.5 * s, HEAD_R * s * 0.45, 0.15 * math.pi, 0.85 * math.pi)
            ctx.stroke()
        elif face == "sad":
            ctx.arc(ex, ey + 1.5 * s, HEAD_R * s * 0.12, 0, 2 * math.pi)
            ctx.fill()
        elif face == "angry":
            ctx.arc(ex, ey, HEAD_R * s * 0.14, 0, 2 * math.pi)
            ctx.fill()
            ctx.set_line_width(1.4 * s)
            ctx.move_to(ex - f * 3 * s, ey - 4 * s)
            ctx.line_to(ex + f * 3 * s, ey - 2 * s)
            ctx.stroke()
        else:
            ctx.arc(ex, ey, HEAD_R * s * 0.14, 0, 2 * math.pi)
            ctx.fill()
    draw_held(ctx, J, held, col, s)
    ctx.restore()
