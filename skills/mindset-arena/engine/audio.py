"""Procedural, copyright-free soundtrack + sound effects (numpy/scipy only).

Music styles: drift_phonk (808 + melodic cowbell, like the references), dark_piano_phonk,
tension (no drums until the drop, cinematic pulse). Everything is seeded so each video differs.
"""
import math
import wave
import numpy as np
from scipy.signal import butter, sosfilt

SR = 44100
NOTE = {"C": 0, "C#": 1, "DB": 1, "D": 2, "D#": 3, "EB": 3, "E": 4, "F": 5, "F#": 6, "GB": 6, "G": 7,
        "G#": 8, "AB": 8, "A": 9, "A#": 10, "BB": 10, "B": 11}


def hz(midi):
    return 440.0 * 2 ** ((midi - 69) / 12)


def env_exp(n, decay, attack=0.002):
    t = np.arange(n) / SR
    e = np.exp(-t / max(decay, 1e-4))
    a = int(attack * SR)
    if a > 0:
        e[:a] *= np.linspace(0, 1, a)
    return e


def bp(x, lo, hi, order=2):
    return sosfilt(butter(order, [lo, min(hi, SR / 2 - 100)], btype="band", fs=SR, output="sos"), x)


def hp(x, f, order=2):
    return sosfilt(butter(order, f, btype="high", fs=SR, output="sos"), x)


def lp(x, f, order=2):
    return sosfilt(butter(order, min(f, SR / 2 - 100), btype="low", fs=SR, output="sos"), x)


def add(buf, sig, t, gain=1.0):
    i = int(t * SR)
    if i >= len(buf) or i + len(sig) <= 0:
        return
    if i < 0:
        sig = sig[-i:]
        i = 0
    n = min(len(sig), len(buf) - i)
    buf[i:i + n] += sig[:n] * gain


# ------------------------------------------------------------------------- instruments
def kick(dur=0.45, punch=1.0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = 45 + 120 * np.exp(-t * 32)
    ph = 2 * np.pi * np.cumsum(f) / SR
    x = np.sin(ph) * env_exp(n, 0.16) * 1.1
    click = hp(np.random.default_rng(1).normal(0, 1, n), 2500) * env_exp(n, 0.004) * 0.35 * punch
    return np.tanh((x + click) * 1.6)


def bass808(freq, dur, glide_from=None, drive=2.4):
    n = int(dur * SR)
    t = np.arange(n) / SR
    f = np.full(n, freq)
    if glide_from:
        g = np.exp(-t * 18)
        f = freq + (glide_from - freq) * g
    ph = 2 * np.pi * np.cumsum(f) / SR
    e = np.minimum(1, t / 0.004) * np.exp(-t / min(0.32, max(0.12, dur * 0.6)))
    rel = int(0.03 * SR)
    if n > rel:
        e[-rel:] *= np.linspace(1, 0, rel)
    return np.tanh(np.sin(ph) * drive) * e * 0.8


def clap(seed=0):
    n = int(0.25 * SR)
    r = np.random.default_rng(seed)
    nz = bp(r.normal(0, 1, n), 900, 3200)
    e = np.zeros(n)
    for off in (0, 0.011, 0.022):
        i = int(off * SR)
        e[i:] += env_exp(n - i, 0.012 if off < 0.02 else 0.11)
    return nz * e * 0.6


def hat(open_=False, seed=0):
    n = int((0.22 if open_ else 0.05) * SR)
    r = np.random.default_rng(seed)
    return hp(r.normal(0, 1, n), 7500) * env_exp(n, 0.07 if open_ else 0.012) * 0.22


def cowbell(freq, dur=0.22):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.sign(np.sin(2 * np.pi * freq * t)) + 0.7 * np.sign(np.sin(2 * np.pi * freq * 1.48 * t))
    x = lp(bp(x, freq * 0.9, freq * 3.0), 2800)
    return x * env_exp(n, 0.11) * 0.55


def piano(freq, dur=0.9):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for k, (a, d) in enumerate(((1, 0.8), (0.45, 0.5), (0.22, 0.3), (0.1, 0.2), (0.05, 0.12))):
        x += a * np.sin(2 * np.pi * freq * (k + 1) * t * (1 + 0.0004 * k)) * np.exp(-t / d)
    x *= np.minimum(1, t / 0.003)
    return x * 0.28


def pluck(freqs, dur=0.25):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f in freqs:
        x += 2 * ((t * f) % 1.0) - 1 + 0.5 * (2 * ((t * f * 1.005) % 1.0) - 1)
    return lp(x / len(freqs), 2600) * env_exp(n, 0.07) * 0.5


def pad(freqs, dur, bright=1200, seed=0):
    n = int(dur * SR)
    t = np.arange(n) / SR
    x = np.zeros(n)
    for f in freqs:
        for d in (-0.15, 0.0, 0.17):
            ff = f * 2 ** (d / 12)
            x += 2 * ((t * ff) % 1.0) - 1
    x = lp(x / (len(freqs) * 3), bright)
    a = np.minimum(1, t / 0.6) * np.minimum(1, (dur - t) / 0.4).clip(0, 1)
    return x * a * 0.35


def riser(dur):
    n = int(dur * SR)
    t = np.arange(n) / SR
    r = np.random.default_rng(9).normal(0, 1, n)
    out = np.zeros(n)
    seg = 2048
    for i in range(0, n, seg):
        k = i / n
        f = 400 + 7000 * k ** 2
        out[i:i + seg] = bp(r[i:i + seg], f * 0.7, f * 1.3, 1)
    return out * (t / dur) ** 2 * 0.5


def soft_sidechain(n, kick_times, depth=0.55, rel=0.18):
    g = np.ones(n)
    L = int(rel * SR)
    curve = 1 - depth * np.exp(-np.arange(L) / (L / 4))
    for kt in kick_times:
        i = int(kt * SR)
        if 0 <= i < n:
            m = min(L, n - i)
            g[i:i + m] = np.minimum(g[i:i + m], curve[:m])
    return g


# ------------------------------------------------------------------------- music
SCALES = {"minor": [0, 2, 3, 5, 7, 8, 10], "phrygian": [0, 1, 3, 5, 7, 8, 10], "harmonic": [0, 2, 3, 5, 7, 8, 11]}
PROGS = [[0, 5, 6, 4], [0, 0, 5, 6], [0, 3, 5, 4], [0, 5, 3, 6], [0, 6, 5, 4]]


def make_music(duration, cfg, ending_t=None):
    style = cfg.get("style", "drift_phonk")
    bpm = float(cfg.get("bpm", 130))
    drop = float(cfg.get("drop", 3.0))
    seed = int(cfg.get("seed", 1))
    rng = np.random.default_rng(seed)
    key = cfg.get("key", ["C#", "D", "E", "F", "F#", "G", "A"][seed % 7]).upper().rstrip("M")
    root = 36 + NOTE.get(key, 1)  # bass octave
    scale = SCALES[cfg.get("scale", "phrygian" if style == "drift_phonk" else "harmonic")]
    prog = PROGS[seed % len(PROGS)]
    beat = 60.0 / bpm
    bar = 4 * beat
    s16 = beat / 4
    n = int((duration + 1.0) * SR)
    drums = np.zeros(n)
    bass = np.zeros(n)
    mel = np.zeros(n)
    padb = np.zeros(n)
    fx = np.zeros(n)
    end_music = duration if not cfg.get("stop_at_ending") or ending_t is None else ending_t + 1.5

    def deg(d, octave=0):
        return root + scale[d % 7] + 12 * (d // 7) + 12 * octave

    # melodic riff (2 bars of 16ths)
    riff = []
    pool = [0, 2, 4, 3, 1, 4, 6, 7, 5]
    for i in range(32):
        if rng.random() < (0.62 if style == "drift_phonk" else 0.45) or i % 8 == 0:
            riff.append((i, int(rng.choice(pool))))
    # 808 rhythm (per bar, in 16ths)
    bass_pats = [[0, 6, 8, 11, 14], [0, 3, 8, 10, 13], [0, 7, 8, 12], [0, 6, 10, 14]]
    bpat = bass_pats[seed % len(bass_pats)]
    kick_pats = [[0, 6, 8, 10], [0, 7, 8], [0, 3, 8, 11], [0, 6, 8, 14]]
    kpat = kick_pats[(seed // 2) % len(kick_pats)]

    first_bar = -int(math.ceil(drop / bar))
    nbars = int(math.ceil((duration - drop) / bar)) + 1
    kick_times = []
    for b in range(first_bar, nbars):
        t0 = drop + b * bar
        if t0 + bar < 0 or t0 > end_music:
            continue
        chord = prog[(b % 4 + 4) % 4]
        intro = b < 0
        # pad (whole bar)
        if intro or style != "drift_phonk" or b % 8 >= 4:
            ch = [hz(deg(chord, 2)), hz(deg(chord + 2, 2)), hz(deg(chord + 4, 2))]
            add(padb, pad(ch, bar + 0.05, 900 if intro else 1600), max(0, t0), 0.9 if intro else 0.5)
        # melody
        for (i, d) in riff:
            if i // 16 != (b % 2 + 2) % 2:
                continue
            tt = t0 + (i % 16) * s16
            if tt < 0 or tt > end_music:
                continue
            f = hz(deg(d + chord * 0, 3 if style == "drift_phonk" else 2))
            if style == "drift_phonk":
                sig = cowbell(f, 0.2)
                if intro:
                    sig = lp(sig, 3500)
                add(mel, sig, tt, 1.0 if not intro else 0.8)
            elif style == "dark_piano_phonk":
                add(mel, piano(f * 2, 0.7), tt, 0.8 if not intro else 0.6)
            else:
                if i % 4 == 0:
                    add(mel, piano(f, 1.2), tt, 0.5)
        if intro:
            if style != "tension":
                for q in range(4):
                    add(drums, hat(False, q), t0 + q * beat, 0.35)
            continue
        # drums after drop
        for k in kpat:
            kt = t0 + k * s16
            add(drums, kick(), kt, 1.0)
            kick_times.append(kt)
        for q in (1, 3):
            add(drums, clap(b * 4 + q), t0 + q * beat, 0.9)
        roll = rng.random() < 0.3
        for i in range(16 if roll else 8):
            step = s16 if roll else 2 * s16
            if roll and i >= 12:
                for r in range(2):
                    add(drums, hat(False, i * 3 + r), t0 + i * step + r * s16 / 2, 0.3)
            else:
                add(drums, hat(i % 4 == 2 and not roll, i), t0 + i * step, 0.45)
        # mid pluck stabs (offbeats) for body in the 500-2k range
        if style != "tension":
            for q in (2, 6, 10, 14) if seed % 2 else (3, 6, 11, 14):
                ch = [hz(deg(chord, 2)), hz(deg(chord + 2, 2)), hz(deg(chord + 4, 2))]
                add(mel, pluck(ch, 0.22), t0 + q * s16, 0.55)
        # 808
        prev = None
        for j, k in enumerate(bpat):
            bt = t0 + k * s16
            nxt = bpat[j + 1] if j + 1 < len(bpat) else 16
            ln = (nxt - k) * s16
            note = deg(chord, 0) + (12 if (k == 14 and rng.random() < 0.5) else 0)
            f = hz(note)
            add(bass, bass808(f, ln + 0.02, glide_from=prev if rng.random() < 0.35 else None), bt, 1.0)
            prev = f
    # riser + gap into the drop
    if drop > 1.2:
        rd = min(drop - 0.2, 2 * bar)
        add(fx, riser(rd), drop - rd, 0.8)
        g0 = int((drop - s16 * 2) * SR)
        g1 = int(drop * SR)
        for arr in (drums, mel, padb):
            arr[g0:g1] *= 0.15
    sc = soft_sidechain(n, kick_times, 0.5)
    mix = drums * 0.85 + bass * 0.6 * sc + mel * 1.25 + padb * 0.7 * sc + fx * 0.7
    # fade
    fo = int(min(1.2, duration * 0.05) * SR)
    end_i = int(min(duration, end_music) * SR)
    mix[end_i:] = 0
    mix[max(0, end_i - fo):end_i] *= np.linspace(1, 0, end_i - max(0, end_i - fo))
    pk = np.max(np.abs(mix)) + 1e-9
    return (mix / pk * 0.9)[: int(duration * SR)]


def load_music_file(path, duration, offset=0.0):
    """Decode any audio file via ffmpeg to mono float array."""
    import subprocess
    cmd = ["ffmpeg", "-v", "error", "-ss", str(max(0, offset)), "-i", path, "-t", str(duration), "-ac", "1",
           "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    x = np.frombuffer(raw, dtype=np.float32).astype(np.float64)
    out = np.zeros(int(duration * SR))
    out[:min(len(x), len(out))] = x[:len(out)]
    fo = int(1.0 * SR)
    out[-fo:] *= np.linspace(1, 0, fo)
    return out / (np.max(np.abs(out)) + 1e-9) * 0.9


# ------------------------------------------------------------------------- sound effects
def _noise(n, seed):
    return np.random.default_rng(seed).normal(0, 1, n)


def sfx(name, seed=0):
    r = np.random.default_rng(seed)
    if name == "step":
        n = int(0.09 * SR)
        return lp(_noise(n, seed), 900) * env_exp(n, 0.02) * 0.6
    if name == "clink":
        n = int(0.35 * SR)
        t = np.arange(n) / SR
        x = sum(np.sin(2 * np.pi * f * t) * np.exp(-t / d) for f, d in
                ((1850 + r.uniform(-80, 80), 0.09), (3120, 0.06), (4630, 0.04)))
        x += bp(_noise(n, seed), 1500, 6000) * env_exp(n, 0.01) * 1.5
        x += lp(_noise(n, seed + 1), 400) * env_exp(n, 0.05) * 1.2
        return x * 0.35
    if name == "punch":
        n = int(0.2 * SR)
        t = np.arange(n) / SR
        return (np.sin(2 * np.pi * (90 + 120 * np.exp(-t * 40)) * t) * env_exp(n, 0.05)
                + lp(_noise(n, seed), 1500) * env_exp(n, 0.015)) * 0.7
    if name in ("tick",):
        n = int(0.05 * SR)
        t = np.arange(n) / SR
        return np.sin(2 * np.pi * 1600 * t) * env_exp(n, 0.008) * 0.5
    if name in ("grab", "drag"):
        n = int(0.15 * SR)
        return bp(_noise(n, seed), 300, 2500) * env_exp(n, 0.04 if name == "grab" else 0.08) * 0.4
    if name == "body_fall":
        n = int(0.5 * SR)
        t = np.arange(n) / SR
        return (np.sin(2 * np.pi * (60 + 60 * np.exp(-t * 20)) * t) * env_exp(n, 0.12)
                + lp(_noise(n, seed), 700) * env_exp(n, 0.06)) * 0.9
    if name == "whoosh":
        n = int(0.5 * SR)
        t = np.arange(n) / SR
        x = bp(_noise(n, seed), 500, 3500)
        return x * np.sin(np.pi * t / t[-1]) ** 2 * 0.45
    if name == "pop":
        n = int(0.08 * SR)
        t = np.arange(n) / SR
        return np.sin(2 * np.pi * (500 + 900 * np.exp(-t * 60)) * t) * env_exp(n, 0.02) * 0.4
    if name == "glitch":
        n = int(0.35 * SR)
        x = np.zeros(n)
        for i in range(0, n, 900):
            seg = min(900, n - i)
            tt = np.arange(seg) / SR
            x[i:i + seg] = np.sign(np.sin(2 * np.pi * r.uniform(80, 900) * tt)) * r.uniform(0.2, 0.6)
        return lp(x, 4000) * env_exp(n, 0.2) * 0.35
    if name == "fail":
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        f = 420 * np.exp(-t * 1.1)
        x = np.sin(2 * np.pi * np.cumsum(f) / SR) + 0.3 * np.sin(4 * np.pi * np.cumsum(f) / SR)
        return lp(x, 1500) * env_exp(n, 0.45) * 0.35
    if name == "ding":
        n = int(1.0 * SR)
        t = np.arange(n) / SR
        return (np.sin(2 * np.pi * 1318.5 * t) + 0.5 * np.sin(2 * np.pi * 1975.5 * t)) * env_exp(n, 0.35) * 0.35
    if name == "chime":
        n = int(1.2 * SR)
        t = np.arange(n) / SR
        x = sum(np.sin(2 * np.pi * f * t) * np.exp(-(t - i * 0.07).clip(0) / 0.4) * (t > i * 0.07)
                for i, f in enumerate((1046.5, 1318.5, 1568, 2093)))
        return x * 0.22
    if name == "boom":
        n = int(2.0 * SR)
        t = np.arange(n) / SR
        x = np.sin(2 * np.pi * (38 + 70 * np.exp(-t * 6)) * t) * env_exp(n, 0.7)
        x += lp(_noise(n, seed), 600) * env_exp(n, 0.25) * 0.6
        return np.tanh(x * 1.5) * 0.9
    if name == "impact":
        n = int(0.9 * SR)
        t = np.arange(n) / SR
        x = np.sin(2 * np.pi * (50 + 90 * np.exp(-t * 15)) * t) * env_exp(n, 0.2)
        x += lp(_noise(n, seed), 2500) * env_exp(n, 0.08) * 0.8
        return np.tanh(x * 1.4) * 0.8
    if name == "swell":
        n = int(1.6 * SR)
        t = np.arange(n) / SR
        x = sum(np.sin(2 * np.pi * f * t) for f in (220, 277.2, 329.6, 440))
        return lp(x, 2000) * (t / t[-1]) ** 2 * np.minimum(1, (t[-1] - t) / 0.1) * 0.12
    if name == "creak":
        n = int(0.6 * SR)
        t = np.arange(n) / SR
        f = 140 + 40 * np.sin(2 * np.pi * 3 * t)
        x = np.sign(np.sin(2 * np.pi * np.cumsum(f) / SR)) * (np.sin(2 * np.pi * 37 * t) > 0)
        return bp(x, 200, 1800) * np.sin(np.pi * t / t[-1]) * 0.25
    if name == "chain_break":
        n = int(0.6 * SR)
        x = np.zeros(n)
        for k in range(6):
            c = sfx("clink", seed + k)
            i = int(r.uniform(0, 0.25) * SR)
            m = min(len(c), n - i)
            x[i:i + m] += c[:m] * r.uniform(0.4, 1.0)
        return x * 0.6
    if name == "door":
        n = int(1.0 * SR)
        x = sfx("creak", seed)
        out = np.zeros(n)
        out[:len(x)] += x
        out += np.pad(sfx("impact", seed), (int(0.5 * SR), 0))[:n] * 0.4
        return out
    if name == "crumble":
        n = int(0.9 * SR)
        x = np.zeros(n)
        for k in range(14):
            i = int(r.uniform(0, 0.6) * SR)
            g = lp(_noise(int(0.08 * SR), seed + k), r.uniform(600, 2500)) * env_exp(int(0.08 * SR), 0.02)
            x[i:i + len(g)] += g[: n - i] * r.uniform(0.3, 0.8)
        return x * 0.6
    if name == "splash":
        n = int(0.7 * SR)
        return bp(_noise(n, seed), 400, 6000) * env_exp(n, 0.18) * 0.5
    if name == "splat":
        n = int(0.25 * SR)
        return lp(_noise(n, seed), 1200) * env_exp(n, 0.05) * 0.6
    if name == "zap":
        n = int(0.2 * SR)
        t = np.arange(n) / SR
        return np.sign(np.sin(2 * np.pi * (2000 - 6000 * t) * t)) * env_exp(n, 0.05) * 0.2
    if name == "heartbeat":
        n = int(0.8 * SR)
        x = np.zeros(n)
        for off in (0, 0.22):
            k = kick(0.3, 0.2)
            i = int(off * SR)
            x[i:i + len(k)] += k[: n - i] * (1 if off == 0 else 0.7)
        return lp(x, 200) * 0.9
    if name == "rumble":
        n = int(2.0 * SR)
        t = np.arange(n) / SR
        return lp(_noise(n, seed), 120) * np.sin(np.pi * t / t[-1]) * 2.0
    if name == "thunder":
        n = int(2.5 * SR)
        return lp(_noise(n, seed), 400) * env_exp(n, 0.8) * (1 + 0.5 * np.sin(np.arange(n) / SR * 20)) * 1.2
    return np.zeros(int(0.1 * SR))


def loop(name, n, seed=0):
    r = np.random.default_rng(seed)
    if name == "fire_loop":
        base = lp(_noise(n, seed), 500) * 0.5
        x = base.copy()
        cr = np.zeros(n)
        idx = r.integers(0, n, size=int(n / SR * 18))
        cr[idx] = r.uniform(0.3, 1.0, size=len(idx))
        x += hp(np.convolve(cr, np.exp(-np.arange(200) / 30), mode="same"), 1500) * 1.2
        return x * 0.6
    if name == "water_loop":
        return bp(_noise(n, seed), 600, 5000) * (0.6 + 0.4 * np.sin(np.arange(n) / SR * 1.3)) * 0.35
    if name == "rain_loop":
        return hp(_noise(n, seed), 1500) * 0.3
    if name == "wind_loop":
        x = _noise(n, seed)
        return bp(x, 200, 900) * (0.6 + 0.4 * np.sin(np.arange(n) / SR * 0.6)) * 0.6
    if name == "cave_loop":
        return lp(_noise(n, seed), 160) * 0.9
    return np.zeros(n)


def make_sfx_track(duration, cues, ambience):
    n = int(duration * SR)
    buf = np.zeros(n)
    cache = {}
    for i, (t, name, vol) in enumerate(cues):
        key = (name, i % 4)
        if key not in cache:
            cache[key] = sfx(name, seed=hash(key) & 0xFFFF)
        add(buf, cache[key], t, vol)
    for j, (name, keys) in enumerate(ambience):
        x = loop(name, n, seed=j + 5)
        tt = np.arange(n) / SR
        ks = np.array(keys, dtype=float)
        vol = np.interp(tt, ks[:, 0], ks[:, 1])
        buf += x * vol
    return buf


def mixdown(music, sfxbuf, music_gain=0.75, sfx_gain=0.9):
    n = max(len(music), len(sfxbuf))
    m = np.zeros(n)
    m[:len(music)] += music * music_gain
    m[:len(sfxbuf)] += sfxbuf * sfx_gain
    m = np.tanh(m * 1.1) * 0.92
    return m


def write_wav(path, mono):
    st = np.stack([mono, mono], axis=1)
    # tiny Haas widening
    d = int(0.006 * SR)
    st[d:, 1] = 0.85 * st[d:, 1] + 0.15 * mono[:-d]
    data = (np.clip(st, -1, 1) * 32767).astype(np.int16)
    with wave.open(path, "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(data.tobytes())
