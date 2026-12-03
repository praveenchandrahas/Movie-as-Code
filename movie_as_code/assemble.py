"""Put a film together: rendered EXR frames and the soundtrack -> an HDR10 file (and an SDR one if asked), with
chapters, plus a report of the checks.

usage: python -m movie_as_code.assemble FILM --frames DIR --out NAME [--audio MIX.wav | --no-audio] [--sdr]
       [--width 1920] [--final] [--allow-missing] [--any-engine]

Writes NAME-hdr10.mkv (and NAME-sdr.mkv with --sdr) and NAME-report.json. Prints a line every second of film.

Frames are found anywhere under DIR, named SCENE_ENGINE_NNNN.exr (as render.py writes them). Frames made with another
engine than the timeline gives the scene are left out and counted (a draft run can leave old frames behind, and mixing
them into a new cut is how a title ends up half one look and half another); --any-engine takes them anyway.
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

import numpy as np

from . import checks, exr, film as filmlib, hdr

LAYOUTS = {1: "mono", 2: "stereo", 6: "5.1", 8: "7.1"}


def find_frames(tl, root, any_engine=False):
    files, other = {}, 0
    for p in glob.glob(os.path.join(root, "**", "*.exr"), recursive=True):
        base = os.path.basename(p)[:-4]
        try:
            scene, engine, num = base.rsplit("_", 2)
            num = int(num)
        except ValueError:
            continue
        try:
            want = tl.scene(scene).engine
        except KeyError:
            continue
        if engine != want and not any_engine:
            other += 1
            continue
        files[(scene, num)] = p
    return files, other


def picture(tl, t, files, W, H, missing):
    """The frame at film time t in nits: one scene, or two crossfaded inside a join."""
    import cv2
    layers = []
    for s in tl.live(t):
        f = tl.scene_frame(s.name, t)
        p = files.get((s.name, f))
        if p is None:
            missing.append((s.name, f))
            continue
        x = exr.read(p) * 100.0
        if x.shape[1] != W or x.shape[0] != H:
            x = cv2.resize(x, (W, H), interpolation=cv2.INTER_AREA if x.shape[1] > W else cv2.INTER_CUBIC)
        layers.append((s, np.maximum(x, 0)))
    if not layers:
        return np.zeros((H, W, 3), np.float32), None
    if len(layers) == 1:
        return layers[0][1], None
    (sa, A), (sb, B) = layers
    j = next(j for j in tl.joins() if j.a == sa.name and j.b == sb.name)
    w = tl.join_weight(t, j)
    return A * (1 - w) + B * w, (j, A, B)


def audio_layout(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a:0", "-show_entries", "stream=channels",
                          "-of", "csv=p=0", path], capture_output=True, text=True, check=True).stdout.strip()
    n = int(out)
    if n not in LAYOUTS:
        sys.exit("the soundtrack has %d channels; use 1, 2, 6 (5.1) or 8 (7.1)" % n)
    return LAYOUTS[n]


def chapters_file(tl, path):
    with open(path, "w") as f:
        f.write(";FFMETADATA1\ntitle=%s\n" % (tl.title or "film").replace("\n", " "))
        ch = sorted(tl.chapters)
        for i, (t0, name) in enumerate(ch):
            t1 = ch[i + 1][0] if i + 1 < len(ch) else tl.duration
            f.write("[CHAPTER]\nTIMEBASE=1/1000\nSTART=%d\nEND=%d\ntitle=%s\n" % (t0 * 1000, t1 * 1000, name))


def mux(video, audio, meta, out, layout):
    cmd = ["ffmpeg", "-v", "error", "-y", "-i", video]
    if audio:
        cmd += ["-i", audio]
    cmd += ["-i", meta, "-map", "0:v"]
    if audio:
        cmd += ["-map", "1:a", "-c:a", "flac", "-sample_fmt", "s32", "-bits_per_raw_sample", "24", "-channel_layout", layout]
    k = "2" if audio else "1"
    cmd += ["-map_metadata", k, "-map_chapters", k, "-c:v", "copy", out]
    subprocess.run(cmd, check=True)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("film", help="the film folder (with film.py)")
    ap.add_argument("--frames", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--audio", help="the soundtrack: any file ffmpeg reads, 1, 2, 6 or 8 channels")
    ap.add_argument("--no-audio", action="store_true")
    ap.add_argument("--sdr", action="store_true", help="also write an SDR (BT.709) file")
    ap.add_argument("--width", type=int, default=1920)
    ap.add_argument("--peak", type=float, default=1000.0, help="HDR mastering peak in nits (the shoulder rolls off to it)")
    ap.add_argument("--final", action="store_true", help="final encode: slower, more bits")
    ap.add_argument("--allow-missing", action="store_true", help="draw missing frames black instead of stopping")
    ap.add_argument("--any-engine", action="store_true")
    a = ap.parse_args(argv)
    if not a.audio and not a.no_audio:
        sys.exit("give --audio FILE, or --no-audio for a silent cut")

    film = filmlib.load(a.film)
    tl = film.TL
    W = a.width - a.width % 2
    H = int(round(W / tl.aspect / 2)) * 2
    files, other = find_frames(tl, a.frames, a.any_engine)
    print("%s: %d frames found (%d from another engine left out), %dx%d" % (tl.title or "film", len(files), other, W, H), flush=True)
    out_dir = os.path.dirname(os.path.abspath(a.out))
    os.makedirs(out_dir, exist_ok=True)
    meta = a.out + "-chapters.txt"
    chapters_file(tl, meta)
    tmp_h, tmp_s = a.out + "-tmp-hdr.mkv", a.out + "-tmp-sdr.mkv"
    enc_h = hdr.encoder(tmp_h, W, H, tl.fps, maxcll=int(a.peak), maxfall=min(400, int(a.peak)), final=a.final)
    enc_s = hdr.sdr_encoder(tmp_s, W, H, tl.fps, a.final) if a.sdr else None
    missing, lum_full, lum_q, peaks, means, joins = [], [], [], [], [], []
    t0 = time.time()
    for n in range(tl.frames):
        t = n / tl.fps
        miss_before = len(missing)
        img, join = picture(tl, t, files, W, H, missing)
        if len(missing) > miss_before and not a.allow_missing:
            enc_h.kill()
            if enc_s:
                enc_s.kill()
            sys.exit("missing frame: scene %s frame %d (film %.3f s). Render it, or use --allow-missing for a draft."
                     % (missing[-1][0], missing[-1][1], t))
        img = img * tl.fade_gain(t)
        img = np.minimum(img, checks.HDR10_CEILING)
        y = checks.luminance(img)
        lum_full.append(float(y.mean()))
        lum_q.append(checks.quarters(y))
        peaks.append(float(np.percentile(y, 99.9)))
        if join and n == int(round(join[0].middle * tl.fps)):
            j, A, B = join
            s = checks.seam(A, B)
            joins.append({"a": j.a, "b": j.b, "at": round(t, 3), **s, "ok": checks.seam_ok(s)})
        enc_h.stdin.write(hdr.to_yuv(img, n, a.peak))
        if enc_s:
            enc_s.stdin.write(exr.to_sdr8(img).tobytes())
        if (n + 1) % tl.fps == 0 or n + 1 == tl.frames:
            print("  %6.1f s of %.1f  (%d missing so far, %.0f s elapsed)" % ((n + 1) / tl.fps, tl.duration, len(missing),
                                                                           time.time() - t0), flush=True)
        means.append(float(y.mean()))
    for e in [x for x in (enc_h, enc_s) if x]:
        e.stdin.close()
        if e.wait() != 0:
            sys.exit("the video encoder failed (is ffmpeg built with libx265 and libx264?)")
    audio = None if a.no_audio else a.audio
    layout = audio_layout(audio) if audio else None
    outs = [(tmp_h, a.out + "-hdr10.mkv")] + ([(tmp_s, a.out + "-sdr.mkv")] if a.sdr else [])
    for tmp, final in outs:
        mux(tmp, audio, meta, final, layout)
        os.remove(tmp)
    os.remove(meta)
    lq = np.array(lum_q)
    fps = tl.fps
    report = {
        "film": tl.title, "frames": tl.frames, "size": [W, H], "audio": layout or "none",
        "missing": len(missing), "missing_first": missing[:10], "other_engine_frames_left_out": other,
        "flashes_per_s_full": checks.flash_count(np.array(lum_full), fps),
        "flashes_per_s_quarter": max(checks.flash_count(lq[:, k], fps) for k in range(4)),
        "joins": joins,
        "peak_nits_p99_9": round(max(peaks), 1),
        "mean_nits_by_second": [round(float(np.mean(means[i:i + fps])), 2) for i in range(0, tl.frames, fps)],
    }
    report["flash_check"] = "pass" if max(report["flashes_per_s_full"], report["flashes_per_s_quarter"]) <= 3 else "FAIL"
    report["joins_ok"] = all(j["ok"] for j in joins)
    with open(a.out + "-report.json", "w") as f:
        json.dump(report, f, indent=1)
    print(json.dumps({k: v for k, v in report.items() if k != "mean_nits_by_second"}))
    if report["flash_check"] == "FAIL":
        print("!!! flash check failed: more than 3 flashes in a second. Fix this before anyone watches it.", flush=True)
    for j in joins:
        if not j["ok"]:
            print("!!! join %s -> %s at %.2f s may show: %.2f stops apart, fill %.2f / %.2f stops"
                  % (j["a"], j["b"], j["at"], j["stops"], j["fill_a"], j["fill_b"]), flush=True)


if __name__ == "__main__":
    main()
