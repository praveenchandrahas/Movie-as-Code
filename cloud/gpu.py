"""Rendering on a rented GPU with a hard spending cap: a short cost test first, then the final render.

usage (bootstrap.sh runs this for you on the rented machine):
  python cloud/gpu.py test   FILM --price 0.35 [--cap 7] [--spent 0] [--minutes 15] [--samples 128]
  python cloud/gpu.py render FILM --price 0.35 --samples 128 [--cap 7] [--spent 0] [--out frames]
                             [--drive REMOTE:PATH] [--sync-min 15] [--no-stop] [--scenes a,b]

test:   renders the hardest frames of every scene at the final size, measures how time grows with samples, and
        projects the whole film's cost at 64/128/192/256 samples against what is left under the cap.
render: every scene at the final size, one Blender process per scene, frames in OUT/SCENE/. It resumes where it left
        off (a run that was killed may have left its last frame half-written, so that one is redone), and when a scene
        is complete it checks every frame is there and writes SHA256SUMS and a DONE marker, so finished scenes can be
        downloaded while the next one renders. Progress goes to stdout and to OUT/status.json. If OptiX renders
        nothing for a scene, it tries CUDA once.
        --drive (an rclone destination) backs the frames up while rendering: each scene as soon as it is DONE and
        everything every --sync-min minutes; at the end it uploads the rest, checks every file in the backup against
        the local copy (rclone check) and stops its own Vast.ai instance, so nobody has to stay connected.

Both print the time and the money spent every few seconds and stop before the cap. Money is the instance's price per
hour times the time it has been running (booted time included); storage and bandwidth charges are not counted, so leave
a margin. A film can name its hardest moments in film.py: GPU_TEST = {"scene": [film time, ...]}; otherwise the middle
of each scene is used.

This is the method that rendered Wavefront film II (109 s at 1920 x 1080, Cycles at 192 samples) on one rented RTX 4090
in about 7.5 hours for about US$2.94 (Software-Defined-Home-Theatre, film2/cloud/render_film.py). This general copy has
not itself been run on a GPU yet.
"""
import argparse
import hashlib
import json
import os
import subprocess
import sys
import threading
import time
import urllib.request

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
ap.add_argument("--samples", type=int, default=128, help="Cycles samples")
ap.add_argument("--eevee-samples", type=int, default=64)
ap.add_argument("--res", default="1920x1080")
ap.add_argument("--gpu", default="optix", choices=["optix", "cuda", "cpu"], help="render: cpu only to test the script")
ap.add_argument("--scenes", default="", help="comma-separated scenes, in order (default: all, by start time)")
ap.add_argument("--out", default=os.path.join(ROOT, "frames"))
ap.add_argument("--drive", default="", help="render: rclone destination to back up to while rendering")
ap.add_argument("--sync-min", type=float, default=15.0)
ap.add_argument("--no-stop", action="store_true", help="render: never stop this instance (destroy it yourself)")
a = ap.parse_args()

film = filmlib.load(a.film)
TL = film.TL
START = time.time() - a.setup_sec
MARGIN = a.price * 4 / 60                      # stop with about four minutes of money left to wrap up and destroy
DEADLINE = START + a.minutes * 60 - 75 if a.mode == "test" else float("inf")
os.makedirs(a.out, exist_ok=True)
state = {"task": "starting", "since": time.time(), "finished": False, "capped": False, "proc": None,
         "scene": None, "frames_done": 0, "frames_total": 0, "last_s": None, "done": {}}
PROC_LOCK = threading.Lock()
SYNC_LOCK = threading.Lock()
SYNC_NOW = threading.Event()
log = open(os.path.join(a.out, "gpu-%s-log.jsonl" % a.mode), "a")


def money():
    here = (a.booted_min / 60 + (time.time() - START) / 3600) * a.price
    return here, a.spent + here


def hms(sec):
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


def write_status(note=""):
    here, total = money()
    st = {"time": time.strftime("%Y-%m-%d %H:%M:%S"), "elapsed_min": round((time.time() - START) / 60, 1),
          "machine_usd": round(here, 3), "film_usd": round(total, 2), "cap_usd": a.cap, "samples": a.samples,
          "scene": state["scene"], "frames_done": state["frames_done"], "frames_total": state["frames_total"],
          "last_frame_s": state["last_s"], "scenes_done": sorted(state["done"]), "finished": state["finished"], "note": note}
    tmp = os.path.join(a.out, ".status.tmp")
    with open(tmp, "w") as f:
        json.dump(st, f, indent=1)
    os.replace(tmp, os.path.join(a.out, "status.json"))


def heartbeat():
    while not state["finished"]:
        here, total = money()
        if a.mode == "render":
            print("  [%s | machine $%.3f | film $%.2f of $%.2f | %s | %s %d/%d | last frame %ss]"
                  % (hms(time.time() - START), here, total, a.cap, gpu_status(), state["scene"], state["frames_done"],
                     state["frames_total"], state["last_s"]), flush=True)
            write_status()
        else:
            print("  [%s | machine $%.3f | film $%.2f of $%.2f | %s | %s, %ds]"
                  % (hms(time.time() - START), here, total, a.cap, gpu_status(), state["task"],
                     time.time() - state["since"]), flush=True)
        if total >= a.cap - MARGIN or time.time() > DEADLINE + 60:
            why = "the film's spending is at the cap" if total >= a.cap - MARGIN else "the time limit has passed"
            print("\n!!! Stopping now: %s. Frames so far are kept." % why, flush=True)
            with PROC_LOCK:
                state["finished"] = state["capped"] = True
                if state["proc"]:
                    state["proc"].kill()
            if a.mode == "render":
                wrap_up("stopped: " + why, stop=True)
            else:
                print(">>> DESTROY THE INSTANCE NOW. A stopped instance still bills for its disk.", flush=True)
            os._exit(3)
        time.sleep(5 if a.mode == "test" else 15)


# ------------------------------------------------------------------ backup and stopping (render)
def sync(why):
    """Upload everything new under --out to --drive (rclone copy skips what is already there unchanged)."""
    if not a.drive:
        return True
    with SYNC_LOCK:
        t = time.time()
        r = subprocess.run(["rclone", "copy", a.out, a.drive, "--exclude", ".status.tmp", "--transfers", "8",
                            "--checkers", "16", "--retries", "5", "--low-level-retries", "20", "--stats", "0",
                            "--log-level", "ERROR"], capture_output=True, text=True)
        ok = r.returncode == 0
        print("  [backup] %s: %s in %.0f s%s" % (why, "uploaded" if ok else "UPLOAD FAILED", time.time() - t,
                                                "" if ok else " - " + r.stderr.strip()[-300:]), flush=True)
        return ok


def verify_upload():
    if not a.drive:
        return True
    r = subprocess.run(["rclone", "check", a.out, a.drive, "--one-way", "--exclude", ".status.tmp",
                        "--exclude", "status.json", "--log-level", "ERROR"], capture_output=True, text=True)
    print("  [backup] check: %s" % ("every file in the backup matches" if r.returncode == 0
                                    else "MISMATCH - " + r.stderr.strip()[-500:]), flush=True)
    return r.returncode == 0


def uploader():
    while not state["finished"]:
        SYNC_NOW.wait(a.sync_min * 60)
        SYNC_NOW.clear()
        if not state["finished"]:
            sync("backup during %s" % state["scene"])


def vast_env(name):
    """Vast.ai puts CONTAINER_ID and CONTAINER_API_KEY in the container's environment; an SSH session may not see
    them, so fall back to PID 1's environment."""
    if os.environ.get(name):
        return os.environ[name]
    try:
        for kv in open("/proc/1/environ", "rb").read().split(b"\0"):
            k, _, v = kv.decode(errors="replace").partition("=")
            if k == name:
                return v
    except OSError:
        pass
    return ""


def stop_instance(why):
    """Stop this Vast.ai instance with its own per-instance key, so the GPU stops billing (the disk is kept, for a few
    cents an hour, until the owner destroys the instance)."""
    if a.no_stop:
        print("-- not stopping the instance (--no-stop). DESTROY it in the provider's console when done.", flush=True)
        return
    cid, key = vast_env("CONTAINER_ID"), vast_env("CONTAINER_API_KEY")
    if not cid or not key:
        print("!!! cannot stop the instance myself (no CONTAINER_ID / CONTAINER_API_KEY; not Vast.ai?). Stop or destroy it"
              " in the provider's console: it is still billing.", flush=True)
        return
    print("-- %s: stopping this instance (%s) so the GPU stops billing" % (why, cid), flush=True)
    req = urllib.request.Request("https://console.vast.ai/api/v0/instances/%s/" % cid, method="PUT",
                                 data=json.dumps({"state": "stopped"}).encode(),
                                 headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"})
    try:
        print("   Vast.ai answered: %s" % urllib.request.urlopen(req, timeout=30).read().decode()[:200], flush=True)
    except Exception as e:
        print("!!! the stop request failed (%s). Stop or destroy the instance in the console." % e, flush=True)


def wrap_up(note, stop):
    """Last upload, the backup check, the status; then stop the instance if the frames are safe elsewhere (or the
    money has run out)."""
    write_status(note)
    safe = False
    if a.drive:
        safe = sync("final upload") and verify_upload()
        if not safe:
            safe = sync("final upload, second try") and verify_upload()
        note += "; backup %s" % ("complete and verified" if safe else "INCOMPLETE - see the log")
        write_status(note)
        sync("final status")
    if safe or stop:
        stop_instance(note)
    else:
        print(">>> Download the frames (%s), then DESTROY THE INSTANCE: a stopped one still bills for its disk." % a.out,
              flush=True)


# ------------------------------------------------------------------ Blender
def blender(scene, frames, samples, gpu, label, out, resume=False, echo=True):
    """One Blender process for some frames of a scene; returns [(frame, seconds)], build seconds, error or None."""
    cmd = [sys.executable, "-m", "movie_as_code.render", film.PATH, scene, "--res", a.res, "--samples", str(samples),
           "--frames", frames, "--out", out, "--codec", "ZIP"]
    if TL.scene(scene).engine == "cycles" and gpu != "cpu":
        cmd += ["--gpu", gpu]
    if resume:
        cmd.append("--resume")
    state["task"], state["since"] = label, time.time()
    t0 = time.time()
    with PROC_LOCK:                              # never start Blender once the cap has tripped
        if state["capped"]:
            return [], None, "capped"
        p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, cwd=ROOT)
        state["proc"] = p
    got, first, tail = [], None, []
    slog = open(os.path.join(a.out, "%s.log" % scene), "a")
    for line in p.stdout:
        slog.write(line)
        tail = (tail + [line.rstrip()])[-12:]
        if line.startswith("{") and '"seconds"' in line:
            r = json.loads(line)
            got.append((r["frame"], r["seconds"]))
            log.write(line)
            log.flush()
            slog.flush()
            state["frames_done"] += 1
            state["last_s"] = r["seconds"]
            if first is None:
                first = time.time() - t0 - r["seconds"]
            if echo:
                print("    %s frame %d (film %.2f s): %.1f s" % (scene, r["frame"], r["film_time"], r["seconds"]), flush=True)
            state["since"] = time.time()
        elif line.startswith('{"gl"') and ("llvmpipe" in line.lower() or "software" in line.lower()):
            print("    !!! Eevee is drawing on the CPU (software OpenGL), not the GPU", flush=True)
    p.wait()
    slog.close()
    return got, first, None if p.returncode == 0 else "exit %d: %s" % (p.returncode, " / ".join(tail[-4:]))


def selected_scenes():
    order = [x for x in a.scenes.split(",") if x] or [s.name for s in sorted(TL.scenes, key=lambda s: s.start)]
    return [TL.scene(s) for s in order]


def warm_up(scenes=None):
    """The first Cycles render on a machine loads the GPU kernels; try OptiX, then CUDA."""
    if a.gpu == "cpu":
        return "cpu"
    cyc = [s for s in (scenes or TL.scenes) if s.engine == "cycles"]
    if not cyc:
        return a.gpu
    s = cyc[0]
    f = str(TL.scene_frames(s.name) // 2 or 1)
    tmp = os.path.join(a.out, ".warmup")
    for gpu in ("optix", "cuda") if a.gpu == "optix" else ("cuda",):
        print("-- warming up the GPU with %s (kernel loading; not counted)" % gpu.upper(), flush=True)
        _, _, err = blender(s.name, f, 4, gpu, "warm-up " + gpu, tmp)
        if not err:
            return gpu
        print("   %s did not work: %s" % (gpu, err), flush=True)
    sys.exit("The GPU could not render with OptiX or CUDA. Destroy the instance and pick another host.")


# ------------------------------------------------------------------ test
def test():
    scenes = selected_scenes()
    gpu = warm_up(scenes)
    hard = getattr(film, "GPU_TEST", {})
    results = []
    tdir = os.path.join(a.out, "test")
    print("\n-- hard frames of %s at %s, %d samples" % (", ".join(s.name for s in scenes), a.res, a.samples), flush=True)
    for s in scenes:
        if time.time() > DEADLINE - 30:
            print("   skipped %s: out of time" % s.name, flush=True)
            continue
        times = hard.get(s.name, [(s.start + s.end) / 2])
        frames = ",".join(str(TL.scene_frame(s.name, t)) for t in times)
        samples = a.samples if s.engine == "cycles" else a.eevee_samples
        got, build, err = blender(s.name, frames, samples, gpu, "%s at %d samples" % (s.name, samples), tdir)
        results += [{"scene": s.name, "frame": f, "samples": samples, "seconds": sec, "build": build, "main": True}
                    for f, sec in got]
        if err:
            print("   %s: %s" % (s.name, err), flush=True)
    print("\n-- the slowest frames at 64 and 256 samples (how time grows with samples)", flush=True)
    slow = sorted([r for r in results if TL.scene(r["scene"]).engine == "cycles"], key=lambda r: -r["seconds"])[:2]
    for r in slow:
        for s in (64, 256):
            if s == a.samples or time.time() + r["seconds"] * s / a.samples + 30 > DEADLINE:
                continue
            got, _, _ = blender(r["scene"], str(r["frame"]), s, gpu, "%s at %d samples" % (r["scene"], s), tdir)
            results += [{"scene": r["scene"], "frame": f, "samples": s, "seconds": sec, "base": r["seconds"]} for f, sec in got]
    state["finished"] = True
    here, total = money()
    # time per frame at s samples relative to --samples: a cautious guess (adaptive sampling makes it sublinear),
    # replaced by the measured ratio where the test had time to measure it
    ratio = {s: (s / a.samples) ** 0.85 for s in (64, 128, 192, 256)}
    for s in (64, 256):
        m = [r["seconds"] / r["base"] for r in results if r.get("samples") == s and (r.get("base") or 0) >= 0.5]
        if m:
            ratio[s] = sum(m) / len(m)
    per = {}
    for r in results:
        if r.get("main"):
            per.setdefault(r["scene"], []).append(r["seconds"])
    build = max([r["build"] for r in results if r.get("build")] or [60.0])
    left = a.cap - total - MARGIN
    print("\n== Results ==\n%-12s %-6s %7s %10s" % ("scene", "engine", "frames", "s/frame"))
    for s in scenes:
        m = per.get(s.name)
        print("%-12s %-6s %7d %10s" % (s.name, s.engine, TL.scene_frames(s.name),
                                        "%.1f" % (sum(m) / len(m)) if m else "not measured"))
        if m and s.engine == "cycles" and sum(m) / len(m) > 4 * min(sum(v) / len(v) for v in per.values()):
            print("   !!! %s is much slower than the rest: an Ambient Occlusion or Bevel node in a material switches Cycles"
                  " to a slower kernel on NVIDIA (film II's gorge was 8x slower until its AO node was removed)" % s.name)
    rows = []
    for smp in (64, 128, 192, 256):
        sec = 0.0
        for s in scenes:
            if s.name in per:
                m = sum(per[s.name]) / len(per[s.name])
                sec += TL.scene_frames(s.name) * (m * ratio[smp] if s.engine == "cycles" else m) + build
        sec = sec * 1.10 + 15 * 60
        cost = sec / 3600 * a.price
        rows.append([smp, round(sec / 3600, 2), round(cost, 2), cost <= left * 0.85])
        print("final at %3d samples: about %5.1f GPU-hours, $%.2f  %s" % (smp, sec / 3600, cost,
                                                                          "fits (15% spare)" if rows[-1][3] else "does NOT fit"))
    print("\nspent: this test $%.3f; film total $%.2f; left under the $%.2f cap: $%.2f" % (here, total, a.cap, left))
    missing = [s.name for s in scenes if s.name not in per]
    if missing:
        print("NOT MEASURED: %s (the projection leaves them out, so it is too low)" % ", ".join(missing))
    print("\n==== RESULT (paste this back to your assistant) ====")
    print(json.dumps({"device": gpu, "price": a.price, "test_cost": round(here, 3), "film_total": round(total, 2),
                      "s_per_frame": {k: round(sum(v) / len(v), 1) for k, v in per.items()},
                      "ratio": {k: round(v, 2) for k, v in ratio.items()}, "projection": rows}))
    print("==== END ====\n>>> DESTROY THE INSTANCE NOW. A stopped instance still bills for its disk.", flush=True)


# ------------------------------------------------------------------ render
def frame_path(s, f):
    return os.path.join(a.out, s, "%s_%s_%04d.exr" % (s, TL.scene(s).engine, f))


def have(s):
    d = os.path.join(a.out, s)
    eng = TL.scene(s).engine
    return sorted(f for f in os.listdir(d) if f.startswith("%s_%s_" % (s, eng)) and f.endswith(".exr")) if os.path.isdir(d) else []


def finish_scene(s):
    """Every frame there and of a sane size, then SHA256SUMS and DONE. Returns the missing frame numbers."""
    n = TL.scene_frames(s)
    missing = [f for f in range(1, n + 1) if not os.path.exists(frame_path(s, f)) or os.path.getsize(frame_path(s, f)) < 1000]
    if missing:
        return missing
    d = os.path.join(a.out, s)
    with open(os.path.join(d, "SHA256SUMS"), "w") as out:
        for name in have(s):
            h = hashlib.sha256()
            with open(os.path.join(d, name), "rb") as f:
                for block in iter(lambda: f.read(1 << 20), b""):
                    h.update(block)
            out.write("%s  %s\n" % (h.hexdigest(), name))
    eng = TL.scene(s).engine
    with open(os.path.join(d, "DONE"), "w") as f:
        json.dump({"scene": s, "engine": eng, "frames": n, "res": a.res,
                   "samples": a.samples if eng == "cycles" else a.eevee_samples,
                   "finished": time.strftime("%Y-%m-%d %H:%M:%S")}, f)
    return []


def render_scene(s, gpu):
    d = os.path.join(a.out, s)
    os.makedirs(d, exist_ok=True)
    done = have(s)
    if done:                                     # a killed run may have left its last frame half-written
        last = max(done, key=lambda f: os.path.getmtime(os.path.join(d, f)))
        os.remove(os.path.join(d, last))
    n = TL.scene_frames(s)
    state["scene"], state["frames_total"], state["frames_done"] = s, n, len(have(s))
    eng = TL.scene(s).engine
    print("\n-- %s (%s): %d frames, %d already on disk" % (s, eng, n, state["frames_done"]), flush=True)
    _, _, err = blender(s, "all", a.samples if eng == "cycles" else a.eevee_samples, gpu, "rendering " + s, d,
                        resume=True, echo=False)
    return err


def render():
    scenes = selected_scenes()
    order = [s.name for s in scenes]
    if a.drive:
        print("   backing up to %s every %g min and after each scene" % (a.drive, a.sync_min), flush=True)
        threading.Thread(target=uploader, daemon=True).start()
    gpu = warm_up(scenes)
    for s in order:
        while state["capped"]:
            time.sleep(5)
        if os.path.exists(os.path.join(a.out, s, "DONE")):
            state["done"][s] = True
            print("-- %s: already DONE, skipped" % s, flush=True)
            continue
        for attempt in (1, 2):
            if state["capped"]:
                break
            err = render_scene(s, gpu)
            missing = finish_scene(s)
            if not missing:
                state["done"][s] = True
                print("-- %s: DONE (%d frames, checksums written)" % (s, TL.scene_frames(s)), flush=True)
                SYNC_NOW.set()
                break
            print("!!! %s: %d frames missing (first: %s) %s%s" % (s, len(missing), missing[:5], err or "",
                                                                  "; trying once more" if attempt == 1 else ""), flush=True)
            if attempt == 1 and gpu == "optix" and TL.scene(s).engine == "cycles" and len(missing) == TL.scene_frames(s):
                gpu = "cuda"                     # nothing rendered at all: OptiX itself may be the problem
                print("    switching to CUDA", flush=True)
    while state["capped"]:
        time.sleep(5)
    state["finished"] = True
    SYNC_NOW.set()
    left = [s for s in order if s not in state["done"]]
    here, total = money()
    print("\n== %s. This machine about $%.2f; film total about $%.2f ==" % (
        "All scenes DONE" if not left else "INCOMPLETE: " + ", ".join(left), here, total), flush=True)
    print("Next: python -m movie_as_code.assemble %s --frames %s ... (here or after downloading)" % (a.film, a.out),
          flush=True)
    wrap_up("finished" if not left else "finished with scenes incomplete: " + ", ".join(left), stop=False)
    sys.exit(0 if not left else 1)


if __name__ == "__main__":
    if a.price <= 0 or a.price > 3:
        sys.exit("$%.2f per hour looks wrong for one rented GPU; check it and run again" % a.price)
    print("== %s of %s: %s, %d Cycles / %d Eevee samples, $%.3f/h, film so far $%.2f, cap $%.2f =="
          % (a.mode, TL.title or a.film, a.res, a.samples, a.eevee_samples, a.price, a.spent, a.cap), flush=True)
    threading.Thread(target=heartbeat, daemon=True).start()
    try:
        test() if a.mode == "test" else render()
    except KeyboardInterrupt:
        state["finished"] = True
        print("\nInterrupted. Frames rendered so far are in %s." % a.out, flush=True)
