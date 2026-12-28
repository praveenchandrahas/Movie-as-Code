"""Render frames of one pure-code scene to scene-linear EXR (1.0 = 100 nits). No Blender and no GPU: the scene
computes its own picture.

usage: python -m movie_as_code.shade FILM SCENE --frames A[:B] --out DIR [--res 1920x1080] [--resume] [--draft]
       [--shard K/N]

A scene whose engine in the timeline is "code" has, in scenes/SCENE.py,
    frame(ctx, f, W, H) -> H x W x 3 float32, scene-linear BT.709 (1.0 = 100 nits)
ctx is the same as a Blender scene gets (ctx.t(f), ctx.f(t), ctx.ev, ctx.n, ctx.draft). A frame must depend only on
its own number, never on the frame before, so any frame can be rendered alone, resumed, or split over processes.

--frames takes a range (1:24), one frame (7), a list (12,240,301), or "all".
--shard K/N renders only the frames whose number leaves K when divided by N (run N processes, K = 0 .. N-1).
Prints one JSON line per frame with the time it took. Files are named SCENE_code_NNNN.exr.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

from . import exr, film as filmlib
from .render import parse_frames


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("film")
    ap.add_argument("scene")
    ap.add_argument("--frames", default="1")
    ap.add_argument("--out", default="out")
    ap.add_argument("--res", default="1920x1080")
    ap.add_argument("--resume", action="store_true", help="skip frames already in --out")
    ap.add_argument("--draft", action="store_true", help="tell the scene this is a draft (it may use cheaper settings)")
    ap.add_argument("--shard", default="0/1", help="K/N: only frames with number %% N == K")
    a = ap.parse_args(argv)

    film = filmlib.load(a.film)
    mod = filmlib.scene_module(film, a.scene)
    ctx = filmlib.context(film, a.scene, draft=a.draft)
    if ctx.scene.engine != "code" or not hasattr(mod, "frame"):
        sys.exit("scene %s is not a pure-code scene (engine %r); render it with movie_as_code.render" % (a.scene, ctx.scene.engine))
    W, H = (int(v) for v in a.res.lower().split("x"))
    k, n = (int(v) for v in a.shard.split("/"))
    os.makedirs(a.out, exist_ok=True)
    for f in parse_frames(a.frames, ctx.n):
        if f % n != k:
            continue
        path = os.path.join(a.out, "%s_code_%04d.exr" % (a.scene, f))
        if a.resume and os.path.exists(path):
            continue
        t0 = time.time()
        img = np.asarray(mod.frame(ctx, f, W, H), np.float32)
        if img.shape != (H, W, 3):
            sys.exit("scene %s frame %d: frame() returned shape %s, expected (%d, %d, 3)" % (a.scene, f, img.shape, H, W))
        if not np.isfinite(img).all():
            sys.exit("scene %s frame %d: the picture has NaN or infinite values" % (a.scene, f))
        exr.write(path + ".part", np.clip(img, 0.0, 600.0))      # half floats; a finished name only for a whole file
        os.replace(path + ".part", path)
        print(json.dumps({"scene": a.scene, "frame": f, "film_time": round(ctx.t(f), 3), "seconds": round(time.time() - t0, 2),
                          "res": a.res, "engine": "code", "peak_nits": round(float(img.max()) * 100, 0),
                          "mean_nits": round(float(img.mean()) * 100, 1)}), flush=True)


if __name__ == "__main__":
    main()
