"""Split a film's scenes into render jobs (chunks of frames) and print them as a JSON matrix for CI.

usage: python -m movie_as_code.plan FILM [--res 640x360] [--samples 8] [--chunk 48] [--scenes a,b] [--max-jobs 200]
"""
import argparse
import json

from . import film as filmlib


def jobs(tl, res, samples, chunk, only=None):
    out = []
    for s in sorted(tl.scenes, key=lambda s: s.start):
        if only and s.name not in only:
            continue
        n = tl.scene_frames(s.name)
        for f0 in range(1, n + 1, chunk):
            f1 = min(n, f0 + chunk - 1)
            out.append({"scene": s.name, "engine": s.engine, "frames": "%d:%d" % (f0, f1),
                        "id": "%s-%04d" % (s.name, f0), "res": res, "samples": samples})
    return out


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("film")
    ap.add_argument("--res", default="640x360")
    ap.add_argument("--samples", type=int, default=8)
    ap.add_argument("--chunk", type=int, default=48)
    ap.add_argument("--scenes", default="")
    ap.add_argument("--max-jobs", type=int, default=200, help="GitHub allows 256 jobs in one matrix")
    a = ap.parse_args(argv)
    tl = filmlib.load(a.film).TL
    j = jobs(tl, a.res, a.samples, a.chunk, [x for x in a.scenes.split(",") if x])
    if len(j) > a.max_jobs:
        raise SystemExit("%d jobs is more than %d: use a bigger --chunk" % (len(j), a.max_jobs))
    print(json.dumps({"include": j}))


if __name__ == "__main__":
    main()
