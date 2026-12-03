"""Rendering on a rented GPU with a hard spending cap: a short cost test first, then the final render.

usage (bootstrap.sh runs this for you on the rented machine):
  python cloud/gpu.py test   FILM --price 0.35 [--cap 7] [--spent 0] [--minutes 15] [--samples 128]
  python cloud/gpu.py render FILM --price 0.35 --samples 128 [--cap 7] [--spent 0] [--out frames] [--chunk 24]

test:   renders the hardest frames of every scene at the final size, measures how time grows with samples, and
        projects the whole film's cost at 64/128/192/256 samples against what is left under the cap.
render: renders every frame of every scene (skipping frames already there), stops itself before the cap.

Both print the elapsed time and the money spent every 5 seconds. Money is the instance's price per hour times the
time it has been running (booted time included); storage and bandwidth charges are not counted, so leave a margin.
A film can name its hardest moments in film.py: GPU_TEST = {"scene": [film time, ...]}; otherwise the middle of
each scene is used.
"""
import argparse
import json
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, ROOT)
from movie_as_code import film as filmlib  # noqa: E402

ap = argparse.ArgumentParser()
ap.add_argument("mode", choices=["test", "render"])
ap.add_argument("film")
ap.add_argument("--price", type=float, required=True, help="the instance's price in US$ per hour")
ap.add_argument("--booted-min", type=float, default=3.0, help="minutes the instance had run before this started")
ap.add_argument("--setup-sec", type=float, default=0.0, help="seconds the setup took (bootstrap.sh passes it)")
ap.add_argument("--spent", type=float, default=0.0, help="US$ already spent on this film before this run")
ap.add_argument("--cap", type=float, default=7.0, help="the most this film may cost in total, US$")
ap.add_argument("--minutes", type=float, default=15.0, help="test: stop by this many minutes (setup included)")
ap.add_argument("--samples", type=int, default=128)
ap.add_argument("--res", default="1920x1080")
ap.add_argument("--chunk", type=int, default=24, help="render: frames per Blender process")
ap.add_argument("--out", default=os.path.join(ROOT, "frames"))
a = ap.parse_args()

film = filmlib.load(a.film)
TL = film.TL
START = time.time() - a.setup_sec
STOP_AT = a.cap - a.price * 4 / 60            # stop with about four minutes of margin to destroy the instance
DEADLINE = START + a.minutes * 60 - 75 if a.mode == "test" else float("inf")
state = {"task": "starting", "since": time.time(), "done": False, "proc": None}
os.makedirs(a.out, exist_ok=True)
log = open(os.path.join(a.out, "gpu-%s-log.jsonl" % a.mode), "a")


def spent_now():
    hours = a.booted_min / 60 + (time.time() - START) / 3600
    return hours * a.price, a.spent + hours * a.price


def mmss(sec):
    sec = max(0, int(sec))
    return "%d:%02d:%02d" % (sec // 3600, sec // 60 % 60, sec % 60)


def gpu_status():
    try:
        q = subprocess.run(["nvidia-smi", "--query-gpu=memory.used,memory.total,utilization.gpu",
                            "--format=csv,noheader,nounits"], capture_output=True, text=True, timeout=5).stdout
        used, total, util = [x.strip() for x in q.strip().splitlines()[0].split(",")]
        return "GPU %s%%, VRAM %.1f/%.0f GB" % (util, float(used) / 1024, float(total) / 1024)
    except Exception:
        return "GPU status unavailable"


def heartbeat():
    while not state["done"]:
        here, total = spent_now()
        print("  [%s | this machine $%.3f | film $%.2f of $%.2f | %s | %s, %ds]"
              % (mmss(time.time() - START), here, total, a.cap, gpu_status(), state["task"], time.time() - state["since"]),
              flush=True)
        if total >= STOP_AT or time.time() > DEADLINE + 60:
            why = "the film's spending is at the cap" if total >= STOP_AT else "the time limit has passed"
            print("\n!!! Stopping now: %s. Download what is done, then DESTROY the instance." % why, flush=True)
            if state["proc"]:
                state["proc"].kill()
            os._exit(3)
        time.sleep(5)


def blender(scene, frames, samples, gpu, label, resume=False):
    """One Blender process for some frames of a scene; returns [(frame, seconds)], build seconds, error."""
    cmd = [sys.executable, "-m", "movie_as_code.render", film.PATH, scene, "--res", a.res, "--samples", str(samples),
           "--frames", frames, "--out", a.out, "--gpu", gpu]
    if TL.scene(scene).engine == "eevee":
        cmd = cmd[:-2]
    if resume:
        cmd.append("--resume")
    state["task"], state["since"] = label, time.time()
    t0 = time.time()
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT)
    state["proc"] = p
    got, first, tail = [], None, []
    for line in p.stdout:
        tail = (tail + [line.rstrip()])[-12:]
        if line.startswith("{") and '"seconds"' in line:
            r = json.loads(line)
            got.append((r["frame"], r["seconds"]))
            log.write(line)
            log.flush()
            if first is None:
                first = time.time() - t0 - r["seconds"]
            print("    %s frame %d (film %.2f s): %.1f s" % (scene, r["frame"], r["film_time"], r["seconds"]), flush=True)
            state["since"] = time.time()
        elif line.startswith('{"gl"') and ("llvmpipe" in line.lower() or "software" in line.lower()):
            print("    !!! Eevee is drawing on the CPU (software OpenGL), not the GPU", flush=True)
    p.wait()
    return got, first, None if p.returncode == 0 else "exit %d: %s" % (p.returncode, " / ".join(tail[-4:]))


def warm_up():
    """The first Cycles render on a machine compiles or loads the GPU kernels; try OptiX, then CUDA."""
    cyc = [s for s in TL.scenes if s.engine == "cycles"]
    if not cyc:
        return "optix"
    s = cyc[0]
    f = str(TL.scene_frames(s.name) // 2 or 1)
    for gpu in ("optix", "cuda"):
        print("-- warming up the GPU with %s (kernel loading; not counted)" % gpu.upper(), flush=True)
        _, _, err = blender(s.name, f, 4, gpu, "warm-up " + gpu)
        if not err:
            return gpu
        print("   %s did not work: %s" % (gpu, err), flush=True)
    sys.exit("The GPU could not render with OptiX or CUDA. Destroy the instance.")


def test():
    gpu = warm_up()
    hard = getattr(film, "GPU_TEST", {})
    results = []
    print("\n-- hard frames of every scene at %s, %d samples" % (a.res, a.samples), flush=True)
    for s in sorted(TL.scenes, key=lambda s: s.start):
        if time.time() > DEADLINE - 30:
            print("   skipped %s: out of time" % s.name, flush=True)
            continue
        times = hard.get(s.name, [(s.start + s.end) / 2])
        frames = ",".join(str(TL.scene_frame(s.name, t)) for t in times)
        samples = a.samples if s.engine == "cycles" else 64
        got, build, err = blender(s.name, frames, samples, gpu, "%s at %d samples" % (s.name, samples))
        results += [{"scene": s.name, "frame": f, "samples": samples, "seconds": sec, "build": build, "main": True} for f, sec in got]
        if err:
            print("   %s: %s" % (s.name, err), flush=True)
    print("\n-- the slowest frames at 64 and 256 samples (how time grows with samples)", flush=True)
    slow = sorted([r for r in results if TL.scene(r["scene"]).engine == "cycles"], key=lambda r: -r["seconds"])[:2]
    for r in slow:
        for s in (64, 256):
            if s == a.samples or time.time() + r["seconds"] * s / a.samples + 30 > DEADLINE:
                continue
            got, _, _ = blender(r["scene"], str(r["frame"]), s, gpu, "%s at %d samples" % (r["scene"], s))
            results += [{"scene": r["scene"], "frame": f, "samples": s, "seconds": sec, "base": r["seconds"]} for f, sec in got]
    state["done"] = True
    here, total = spent_now()
    # time per frame at s samples relative to --samples: a cautious guess (adaptive sampling makes it sublinear),
    # replaced by the measured ratio where the test had time to measure it
    ratio = {s: (s / a.samples) ** 0.85 for s in (64, 128, 192, 256)}
    for s in (64, 256):
        m = [r["seconds"] / r["base"] for r in results if r.get("samples") == s and r.get("base")]
        if m:
            ratio[s] = sum(m) / len(m)
    per = {}
    for r in results:
        if r.get("main"):
            per.setdefault(r["scene"], []).append(r["seconds"])
    build = max([r["build"] for r in results if r.get("build")] or [60.0])
    left = a.cap - total - a.price * 4 / 60
    print("\n== Results ==\n%-12s %-6s %7s %10s" % ("scene", "engine", "frames", "s/frame"))
    for s in TL.scenes:
        m = per.get(s.name)
        print("%-12s %-6s %7d %10s" % (s.name, s.engine, TL.scene_frames(s.name), "%.1f" % (sum(m) / len(m)) if m else "not measured"))
    rows = []
    for smp in (64, 128, 192, 256):
        sec = 0.0
        for s in TL.scenes:
            if s.name in per:
                m = sum(per[s.name]) / len(per[s.name])
                n = TL.scene_frames(s.name)
                sec += n * (m * ratio[smp] if s.engine == "cycles" else m) + build * (n // a.chunk + 1)
        sec = sec * 1.10 + 15 * 60
        cost = sec / 3600 * a.price
        rows.append([smp, round(sec / 3600, 2), round(cost, 2), cost <= left * 0.85])
        print("final at %3d samples: about %5.1f GPU-hours, $%.2f  %s" % (smp, sec / 3600, cost,
                                                                          "fits (15% spare)" if rows[-1][3] else "does NOT fit"))
    print("\nspent: this test $%.3f; film total $%.2f; left under the $%.2f cap: $%.2f" % (here, total, a.cap, left))
    missing = [s.name for s in TL.scenes if s.name not in per]
    if missing:
        print("NOT MEASURED: %s (the projection leaves them out, so it is too low)" % ", ".join(missing))
    print("\n==== RESULT (paste this back to your assistant) ====")
    print(json.dumps({"device": gpu, "price": a.price, "test_cost": round(here, 3), "film_total": round(total, 2),
                      "s_per_frame": {k: round(sum(v) / len(v), 1) for k, v in per.items()},
                      "ratio": {k: round(v, 2) for k, v in ratio.items()}, "projection": rows}))
    print("==== END ====\n>>> DESTROY THE INSTANCE NOW. A stopped instance still bills for its disk.", flush=True)


def render():
    gpu = warm_up()
    todo = []
    for s in sorted(TL.scenes, key=lambda s: s.start):
        n = TL.scene_frames(s.name)
        for f0 in range(1, n + 1, a.chunk):
            f1 = min(n, f0 + a.chunk - 1)
            have = all(os.path.exists(os.path.join(a.out, "%s_%s_%04d.exr" % (s.name, s.engine, f))) for f in range(f0, f1 + 1))
            if not have:
                todo.append((s.name, f0, f1))
    total_frames = TL.frames
    print("\n-- final render: %d chunks to do, %s, %d samples, into %s" % (len(todo), a.res, a.samples, a.out), flush=True)
    for i, (name, f0, f1) in enumerate(todo):
        _, _, err = blender(name, "%d:%d" % (f0, f1), a.samples, gpu, "%s %d-%d (chunk %d of %d)" % (name, f0, f1, i + 1, len(todo)),
                            resume=True)
        if err:
            print("   %s %d-%d: %s (carrying on; re-run to retry)" % (name, f0, f1, err), flush=True)
    state["done"] = True
    done = len([x for x in os.listdir(a.out) if x.endswith(".exr")])
    here, total = spent_now()
    print("\n== render finished: %d EXR files for %d film frames (joins render both scenes); this run $%.2f, film $%.2f =="
          % (done, total_frames, here, total))
    print("Next: assemble here (python -m movie_as_code.assemble ...) or download %s, then DESTROY the instance." % a.out,
          flush=True)


if __name__ == "__main__":
    if a.price <= 0 or a.price > 3:
        sys.exit("$%.2f per hour looks wrong for one rented GPU; check it and run again" % a.price)
    print("== %s of %s: $%.3f/h, film spending so far $%.2f, cap $%.2f ==" % (a.mode, TL.title or a.film, a.price, a.spent, a.cap),
          flush=True)
    threading.Thread(target=heartbeat, daemon=True).start()
    try:
        test() if a.mode == "test" else render()
    except KeyboardInterrupt:
        state["done"] = True
        print("\nInterrupted. Frames rendered so far are in %s." % a.out, flush=True)
