#!/usr/bin/env python3
"""Mindset Arena - video-by-code CLI.

  python3 arena.py setup                         # install deps + fonts, verify ffmpeg
  python3 arena.py check  storyboard.json        # validate a storyboard
  python3 arena.py stills storyboard.json --out preview.png [--times 2,8,15,25,33]
  python3 arena.py render storyboard.json --out video.mp4 [--fps 30] [--workers 2] [--draft]
  python3 arena.py audio  storyboard.json --out audio.wav
"""
import argparse
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
FONT_DIR = os.path.join(HERE, "assets", "fonts")
FONTS = ["ArenaHeavy", "ArenaBold", "ArenaCond"]


# ----------------------------------------------------------------------------- setup
def pip_install(pkgs):
    cmd = [sys.executable, "-m", "pip", "install", "-q"] + pkgs
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0 and "externally-managed" in (r.stderr + r.stdout):
        r = subprocess.run(cmd + ["--break-system-packages"], capture_output=True, text=True)
    if r.returncode != 0:
        r = subprocess.run(cmd + ["--user"], capture_output=True, text=True)
    return r.returncode == 0


def ensure_deps(verbose=True):
    missing = []
    for mod, pkg in (("numpy", "numpy"), ("scipy", "scipy"), ("cairo", "pycairo")):
        try:
            __import__(mod)
        except ImportError:
            missing.append(pkg)
    if missing:
        if verbose:
            print("Installing:", " ".join(missing))
        ok = pip_install(missing)
        if not ok:
            print("ERROR: could not pip install", missing,
                  "- on macOS run `brew install cairo pkg-config` first, on Debian/Ubuntu `apt install libcairo2-dev`.")
            sys.exit(1)
    if not shutil.which("ffmpeg"):
        print("ffmpeg not found - trying the imageio-ffmpeg wheel")
        if pip_install(["imageio-ffmpeg"]):
            import imageio_ffmpeg
            exe = imageio_ffmpeg.get_ffmpeg_exe()
            os.environ["PATH"] = os.path.dirname(exe) + os.pathsep + os.environ["PATH"]
            link = os.path.join(os.path.dirname(exe), "ffmpeg")
            if not os.path.exists(link):
                try:
                    os.symlink(exe, link)
                except OSError:
                    shutil.copy(exe, link)
        if not shutil.which("ffmpeg"):
            print("ERROR: ffmpeg is required (brew install ffmpeg / apt install ffmpeg / winget install ffmpeg).")
            sys.exit(1)


def ensure_fonts():
    sysname = platform.system()
    avail = {}
    if sysname == "Linux":
        dst = os.path.expanduser("~/.local/share/fonts/mindset-arena")
    elif sysname == "Darwin":
        dst = os.path.expanduser("~/Library/Fonts")
    else:
        dst = None
    if dst:
        os.makedirs(dst, exist_ok=True)
        for f in FONTS:
            src = os.path.join(FONT_DIR, f + ".ttf")
            d = os.path.join(dst, f + ".ttf")
            if not os.path.exists(d):
                shutil.copy(src, d)
        if sysname == "Linux" and shutil.which("fc-cache"):
            subprocess.run(["fc-cache", "-f", dst], capture_output=True)
    if sysname == "Linux" and shutil.which("fc-list"):
        out = subprocess.run(["fc-list", ":", "family"], capture_output=True, text=True).stdout
        for f in FONTS:
            avail[f] = f in out
    elif sysname == "Darwin":
        for f in FONTS:
            avail[f] = True
    else:
        for f in FONTS:
            avail[f] = False
    from engine import scene
    scene.set_font_availability(avail)
    return avail


# ----------------------------------------------------------------------------- validation
def check(sb, base_dir):
    from engine import figure, envs, props
    errs, warns = [], []
    meta = sb.get("meta", {})
    dur = meta.get("duration")
    if not dur:
        errs.append("meta.duration is required")
        dur = 1e9
    layout = sb.get("layout", "lanes")
    lanes = [sb["stage"]] if layout == "stage" and "stage" in sb else sb.get("lanes", [])
    if not lanes:
        errs.append("no lanes (or stage) defined")
    ids = set()
    for li, ln in enumerate(lanes):
        where = f"lane[{li}] {ln.get('label', ln.get('id', ''))}"
        et = ln.get("env", {}).get("type", "plain")
        if et != "custom" and et not in envs.ENVS:
            errs.append(f"{where}: unknown env '{et}' (have {sorted(envs.ENVS)})")
        if et == "custom" and not os.path.exists(os.path.join(base_dir, ln["env"].get("module", ""))):
            errs.append(f"{where}: custom env module not found")
        for p in ln.get("props", []):
            if p.get("type") not in props.PROPS:
                errs.append(f"{where}: unknown prop '{p.get('type')}' (have {sorted(props.PROPS)})")
        chars = ln.get("characters") or ([ln["character"]] if "character" in ln else [])
        if not chars:
            warns.append(f"{where}: no characters")
        for c in chars:
            cid = c.get("id", ln.get("id"))
            ids.add(cid)
            beats = c.get("beats", ln.get("beats", []))
            last = -1
            for b in beats:
                if b.get("a") not in figure.ACTIONS:
                    errs.append(f"{where}/{cid}: unknown action '{b.get('a')}' (have {sorted(figure.ACTIONS)})")
                if b.get("t", 0) < last:
                    warns.append(f"{where}/{cid}: beats not in time order at t={b.get('t')}")
                last = b.get("t", 0)
                if b.get("t", 0) > dur:
                    warns.append(f"{where}/{cid}: beat at t={b['t']} after the end")
                for k in ("x", "to_x"):
                    if k in b and not (-0.2 <= b[k] <= 1.2):
                        warns.append(f"{where}/{cid}: {k}={b[k]} is off-screen (use 0..1)")
            for s in c.get("say", ln.get("say", [])):
                if len(s.get("text", "")) > 34:
                    warns.append(f"{where}/{cid}: speech '{s['text'][:20]}...' is long (keep under ~34 chars)")
    end = sb.get("ending")
    if end and end.get("winner") and end["winner"] not in {l.get("id") for l in lanes}:
        warns.append(f"ending.winner '{end['winner']}' does not match a lane id")
    return errs, warns


# ----------------------------------------------------------------------------- rendering
def load(path):
    with open(path) as f:
        return json.load(f)


def _render_chunk(args):
    sb_path, f0, f1, fps, out, draft = args
    import cairo
    ensure_fonts()
    from engine.scene import Scene
    from engine.core import W, H
    sb = load(sb_path)
    sc = Scene(sb, os.path.dirname(os.path.abspath(sb_path)))
    k = 0.5 if draft else 1.0
    w, h = int(W * k), int(H * k)
    surf = cairo.ImageSurface(cairo.FORMAT_ARGB32, w, h)
    ctx = cairo.Context(surf)
    cmd = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{w}x{h}", "-r", str(fps),
           "-i", "-", "-c:v", "libx264", "-preset", "veryfast" if not draft else "ultrafast", "-crf", "18",
           "-pix_fmt", "yuv420p", out]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    for fi in range(f0, f1):
        ctx.save()
        ctx.scale(k, k)
        sc.render(ctx, fi / fps)
        ctx.restore()
        surf.flush()
        p.stdin.write(bytes(surf.get_data()))
    p.stdin.close()
    p.wait()
    return out


def make_audio(sb, base_dir, out_wav):
    from engine.scene import Scene
    from engine import audio
    sc = Scene(sb, base_dir)
    dur = sc.duration
    mcfg = dict(sb.get("music", {}))
    mcfg.setdefault("seed", sc.seed)
    if mcfg.get("file"):
        path = mcfg["file"] if os.path.isabs(mcfg["file"]) else os.path.join(base_dir, mcfg["file"])
        music = audio.load_music_file(path, dur, mcfg.get("offset", 0))
    elif mcfg.get("style") == "none":
        import numpy as np
        music = np.zeros(int(dur * audio.SR))
    else:
        music = audio.make_music(dur, mcfg, (sb.get("ending") or {}).get("t"))
    cues = sc.audio_cues()
    sfx = audio.make_sfx_track(dur, cues, sc.ambience())
    mix = audio.mixdown(music, sfx, mcfg.get("volume", 0.75), sb.get("sfx_volume", 0.9))
    audio.write_wav(out_wav, mix)
    return len(cues)


def render(sb_path, out, fps=None, workers=None, draft=False):
    from multiprocessing import Pool
    sb = load(sb_path)
    base = os.path.dirname(os.path.abspath(sb_path))
    errs, warns = check(sb, base)
    for w in warns:
        print("warning:", w)
    if errs:
        for e in errs:
            print("ERROR:", e)
        sys.exit(2)
    fps = fps or sb.get("meta", {}).get("fps", 30)
    dur = float(sb["meta"]["duration"])
    nfr = int(round(dur * fps))
    workers = workers or max(1, min(8, os.cpu_count() or 1))
    tmp = tempfile.mkdtemp(prefix="arena_")
    t0 = time.time()
    step = (nfr + workers - 1) // workers
    jobs = [(sb_path, i, min(nfr, i + step), fps, os.path.join(tmp, f"seg{j:02d}.mp4"), draft)
            for j, i in enumerate(range(0, nfr, step))]
    print(f"Rendering {nfr} frames at {fps} fps with {len(jobs)} worker(s)...", flush=True)
    if len(jobs) == 1:
        segs = [_render_chunk(jobs[0])]
    else:
        with Pool(len(jobs)) as pool:
            segs = pool.map(_render_chunk, jobs)
    print(f"  frames done in {time.time() - t0:.0f}s", flush=True)
    wav = os.path.join(tmp, "audio.wav")
    ncues = make_audio(sb, base, wav)
    print(f"  audio done ({ncues} sound cues)", flush=True)
    lst = os.path.join(tmp, "list.txt")
    with open(lst, "w") as f:
        for s in segs:
            f.write(f"file '{s}'\n")
    vid = os.path.join(tmp, "video.mp4")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", lst, "-c", "copy", vid],
                   check=True)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", vid, "-i", wav, "-map", "0:v", "-map", "1:a",
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-af", "loudnorm=I=-14:TP=-1.0:LRA=11",
                    "-ar", "44100", "-shortest", "-movflags", "+faststart", out], check=True)
    shutil.rmtree(tmp, ignore_errors=True)
    print(f"Done: {out}  ({time.time() - t0:.0f}s total)")


def stills(sb_path, out, times=None, cols=None):
    import cairo
    ensure_fonts()
    from engine.scene import Scene
    from engine.core import W, H
    sb = load(sb_path)
    sc = Scene(sb, os.path.dirname(os.path.abspath(sb_path)))
    if not times:
        d = sc.duration
        times = [round(d * k, 1) for k in (0.06, 0.2, 0.38, 0.55, 0.75, 0.95)]
    k = 0.32
    tw, th = int(W * k), int(H * k)
    cols = cols or min(len(times), 6)
    rows = (len(times) + cols - 1) // cols
    sheet = cairo.ImageSurface(cairo.FORMAT_ARGB32, cols * (tw + 10) + 10, rows * (th + 46) + 10)
    sc_ctx = cairo.Context(sheet)
    sc_ctx.set_source_rgb(0.1, 0.1, 0.12)
    sc_ctx.paint()
    frame = cairo.ImageSurface(cairo.FORMAT_ARGB32, W, H)
    fctx = cairo.Context(frame)
    for i, t in enumerate(times):
        sc.render(fctx, t)
        x = 10 + (i % cols) * (tw + 10)
        y = 10 + (i // cols) * (th + 46)
        sc_ctx.save()
        sc_ctx.translate(x, y)
        sc_ctx.scale(k, k)
        sc_ctx.set_source_surface(frame, 0, 0)
        sc_ctx.paint()
        sc_ctx.restore()
        sc_ctx.set_source_rgb(1, 1, 1)
        sc_ctx.select_font_face("DejaVu Sans", 0, 1)
        sc_ctx.set_font_size(18)
        sc_ctx.move_to(x + 4, y + th + 28)
        sc_ctx.show_text(f"{t:.1f}s")
    sheet.write_to_png(out)
    print("Wrote", out)


def main():
    ap = argparse.ArgumentParser(description="Mindset Arena video-by-code renderer")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("setup")
    c = sub.add_parser("check")
    c.add_argument("storyboard")
    s = sub.add_parser("stills")
    s.add_argument("storyboard")
    s.add_argument("--out", default="preview.png")
    s.add_argument("--times", default=None)
    s.add_argument("--cols", type=int, default=None)
    r = sub.add_parser("render")
    r.add_argument("storyboard")
    r.add_argument("--out", default="video.mp4")
    r.add_argument("--fps", type=int, default=None)
    r.add_argument("--workers", type=int, default=None)
    r.add_argument("--draft", action="store_true")
    a = sub.add_parser("audio")
    a.add_argument("storyboard")
    a.add_argument("--out", default="audio.wav")
    args = ap.parse_args()

    ensure_deps(verbose=args.cmd == "setup")
    if args.cmd == "setup":
        av = ensure_fonts()
        print("Fonts:", ", ".join(f"{k}={'ok' if v else 'fallback'}" for k, v in av.items()))
        print("ffmpeg:", shutil.which("ffmpeg"))
        import cairo
        print("pycairo:", cairo.version, "| python:", sys.version.split()[0])
        print("Mindset Arena is ready.")
    elif args.cmd == "check":
        sb = load(args.storyboard)
        errs, warns = check(sb, os.path.dirname(os.path.abspath(args.storyboard)))
        for w in warns:
            print("warning:", w)
        for e in errs:
            print("ERROR:", e)
        print("OK" if not errs else f"{len(errs)} error(s)")
        sys.exit(1 if errs else 0)
    elif args.cmd == "stills":
        times = [float(x) for x in args.times.split(",")] if args.times else None
        stills(args.storyboard, args.out, times, args.cols)
    elif args.cmd == "render":
        render(args.storyboard, args.out, args.fps, args.workers, args.draft)
    elif args.cmd == "audio":
        sb = load(args.storyboard)
        make_audio(sb, os.path.dirname(os.path.abspath(args.storyboard)), args.out)
        print("Wrote", args.out)


if __name__ == "__main__":
    main()
