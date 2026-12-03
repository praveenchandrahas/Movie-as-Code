"""Render frames of one scene of a film to scene-linear EXR (1.0 = 100 nits). Runs where `bpy` is installed.

usage: python -m movie_as_code.render FILM SCENE --frames A[:B] --out DIR [--res 1920x1080] [--samples 128]
       [--engine cycles|eevee] [--gpu optix|cuda] [--resume] [--draft]

--frames takes a range (1:24), one frame (7), a list (12,240,301), or "all".
Prints one JSON line per frame with the time it took. Files are named SCENE_ENGINE_NNNN.exr.
"""
import argparse
import json
import os
import sys
import time


def parse_frames(spec, n):
    if spec == "all":
        return list(range(1, n + 1))
    if "," in spec:
        return [int(x) for x in spec.split(",")]
    f0, _, f1 = spec.partition(":")
    return list(range(int(f0), min(int(f1 or f0), n) + 1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("film")
    ap.add_argument("scene")
    ap.add_argument("--frames", default="1")
    ap.add_argument("--out", default="out")
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--samples", type=int, default=128)
    ap.add_argument("--engine", choices=["cycles", "eevee"], help="default: the engine the timeline gives the scene")
    ap.add_argument("--codec", default="ZIP", choices=["ZIP", "DWAA", "PIZ"])
    ap.add_argument("--threads", type=int, default=0)
    ap.add_argument("--resume", action="store_true", help="skip frames already in --out")
    ap.add_argument("--draft", action="store_true", help="tell the scene this is a draft (it may use cheaper settings)")
    ap.add_argument("--gpu", choices=["optix", "cuda", "hip", "metal", "oneapi"], help="render Cycles on a GPU")
    a = ap.parse_args(argv)

    import bpy
    from . import film as filmlib
    from .blender import common as C

    film = filmlib.load(a.film)
    mod = filmlib.scene_module(film, a.scene)
    ctx = filmlib.context(film, a.scene, draft=a.draft)
    engine = a.engine or ctx.scene.engine
    res = tuple(int(v) for v in a.res.lower().split("x"))
    sc = C.reset(ctx.fps)
    if engine == "cycles":
        C.cycles(sc, res, a.samples, **getattr(mod, "CYCLES", {}))
    else:
        C.eevee(sc, res, a.samples, final=not a.draft)
    sc.frame_start, sc.frame_end = 1, ctx.n
    mod.build(sc, ctx)
    if sc.camera is None:
        sys.exit("scene %s built no camera (C.camera(...) sets one)" % a.scene)
    if a.gpu and engine == "cycles":
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = a.gpu.upper()
        prefs.get_devices()
        used = [d.name for d in prefs.devices if d.type == a.gpu.upper()]
        for d in prefs.devices:
            d.use = d.type == a.gpu.upper()
        if not used:
            sys.exit("no %s device found" % a.gpu.upper())
        sc.cycles.device = "GPU"
        print(json.dumps({"gpu": a.gpu, "devices": used}), flush=True)
    sc.render.image_settings.exr_codec = a.codec
    if a.threads:
        sc.render.threads_mode = "FIXED"
        sc.render.threads = a.threads
    os.makedirs(a.out, exist_ok=True)
    frames = parse_frames(a.frames, ctx.n)
    for f in frames:
        sc.frame_set(f)
        sc.render.filepath = os.path.join(a.out, "%s_%s_%04d.exr" % (a.scene, engine, f))
        if a.resume and os.path.exists(sc.render.filepath):
            continue
        t = time.time()
        bpy.ops.render.render(write_still=True)
        print(json.dumps({"scene": a.scene, "frame": f, "film_time": round(ctx.t(f), 3), "seconds": round(time.time() - t, 1),
                          "res": a.res, "samples": a.samples, "engine": engine}), flush=True)
        if engine == "eevee" and f == frames[0]:
            try:                     # which OpenGL Eevee drew with: the GPU, or Mesa's llvmpipe on the CPU
                import gpu
                print(json.dumps({"gl": gpu.platform.renderer_get()}), flush=True)
            except Exception as e:
                print(json.dumps({"gl": "unknown (%s)" % e}), flush=True)


if __name__ == "__main__":
    main()
