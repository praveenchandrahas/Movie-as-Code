"""Google Flow hybrid anchor, take-review, and EXR-ingest toolkit for Wavefront: Horizon Rush.

Usage:
  python films/horizon/tools/flow_kit.py anchors --out out/horizon-lookdev/anchors
  python films/horizon/tools/flow_kit.py review SCENE MP4 --anchors DIR --out DIR [--id t1]
  python films/horizon/tools/flow_kit.py ingest --takes-dir DIR --out-frames DIR [--scenes a,b]
"""
import argparse
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
import os
import subprocess
import sys
import time

import cv2
import numpy as np
from PIL import Image, ImageDraw
from scipy.ndimage import gaussian_filter1d

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..", ".."))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from movie_as_code import checks, exr, film as filmlib  # noqa: E402

W, H = 1920, 1080
MANIFEST = os.path.join(ROOT, "films", "horizon", "takes.json")

# Backlit mist/spray/vapour/dust/glare/cloud plates matching world.JOIN_VEILS (nominal sRGB base + warm bloom)
MIST_PLATES = {
    "01-join-spray.png": dict(rgb=(220, 246, 255), sun=(255, 253, 242), seed=11, scale=2.8, var=14.0),
    "02-join-vapour.png": dict(rgb=(248, 236, 186), sun=(255, 248, 224), seed=22, scale=2.4, var=16.0),
    "03-join-dust.png": dict(rgb=(252, 192, 104), sun=(255, 224, 156), seed=33, scale=3.2, var=18.0),
    "04-join-glare.png": dict(rgb=(255, 238, 194), sun=(255, 252, 236), seed=44, scale=2.0, var=14.0),
    "05-join-cloud.png": dict(rgb=(248, 243, 232), sun=(255, 252, 246), seed=55, scale=2.2, var=12.0),
}


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 20):
            h.update(chunk)
    return h.hexdigest()


def sdr8_to_linear_nits(rgb8, peak=100.0, lift=220.0):
    """Convert 8-bit sRGB to scene-linear nits with smooth specular headroom lift above 78% SDR."""
    u = np.clip(np.asarray(rgb8, np.float32) / 255.0, 0.0, 1.0) ** 2.4
    hi = np.maximum(u - 0.78, 0.0) / 0.22
    return u * peak + (hi ** 1.6) * lift


def _fit_1080p(src_path, dst_path):
    im = Image.open(src_path).convert("RGB")
    sw, sh = im.size
    if (sw, sh) == (W, H):
        im.save(dst_path)
        return
    scale = max(W / sw, H / sh)
    nw, nh = int(round(sw * scale)), int(round(sh * scale))
    im = im.resize((nw, nh), Image.Resampling.LANCZOS)
    x0, y0 = (nw - W) // 2, (nh - H) // 2
    im.crop((x0, y0, x0 + W, y0 + H)).save(dst_path)


def _make_mist_plate(cfg):
    """Build a photographic sunlit backlit mist/glare 1080p plate with < 0.25 stops luminance spread."""
    rng = np.random.default_rng(cfg["seed"])
    # Low-res multi-octave smooth noise upsampled to 1080p for soft optical scatter
    acc = np.zeros((H // 8, W // 8), np.float32)
    weight = 0.0
    for gw, amp in ((12, 0.55), (28, 0.30), (64, 0.15)):
        gh = max(4, int(round(gw * 9 / 16)))
        grid = rng.normal(0.0, 1.0, (gh, gw)).astype(np.float32)
        up = cv2.resize(grid, (W // 8, H // 8), interpolation=cv2.INTER_CUBIC)
        acc += amp * up
        weight += amp
    acc = acc / max(weight, 1e-6)
    acc = np.clip(acc * 0.35 + 0.5, 0.0, 1.0)
    field = cv2.resize(acc, (W, H), interpolation=cv2.INTER_CUBIC)

    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    rad = np.sqrt(((xx - W * 0.50) / (W * 0.55)) ** 2 + ((yy - H * 0.44) / (H * 0.55)) ** 2)
    bloom = np.exp(-2.2 * rad * rad)[..., None]

    base = np.array(cfg["rgb"], np.float32)[None, None, :]
    sun = np.array(cfg["sun"], np.float32)[None, None, :]
    img = base + (field[..., None] - 0.5) * cfg["var"]
    img = img * (1.0 - 0.55 * bloom) + sun * (0.55 * bloom)
    dither = rng.uniform(-0.4, 0.4, (H, W, 1)).astype(np.float32)
    return np.clip(img + dither, 0, 255).astype(np.uint8)


def _anchor_sheet(out_dir, paths, out_png):
    ims = []
    tw, th = 640, 360
    for name in paths:
        p = os.path.join(out_dir, name)
        if not os.path.exists(p):
            continue
        im = Image.open(p).convert("RGB").resize((tw, th), Image.Resampling.LANCZOS)
        dr = ImageDraw.Draw(im)
        dr.rectangle((6, 6, 310, 30), fill=(0, 0, 0))
        dr.text((12, 11), name, fill=(255, 220, 110))
        ims.append(im)
    cols = 2
    rows = (len(ims) + cols - 1) // cols
    canvas = Image.new("RGB", (tw * cols, th * max(rows, 1)), (18, 18, 22))
    for i, im in enumerate(ims):
        canvas.paste(im, ((i % cols) * tw, (i // cols) * th))
    canvas.save(out_png)


def cmd_anchors(args):
    out_dir = args.out
    os.makedirs(out_dir, exist_ok=True)
    raw0 = os.path.join(out_dir, "00-surf-start-raw.png")
    dst0 = os.path.join(out_dir, "00-surf-start.png")
    if os.path.exists(raw0) and (not os.path.exists(dst0) or os.path.getmtime(raw0) >= os.path.getmtime(dst0)):
        print(f"Fitting {raw0} -> {dst0} ({W}x{H}) ...", flush=True)
        _fit_1080p(raw0, dst0)

    for fname, cfg in MIST_PLATES.items():
        p = os.path.join(out_dir, fname)
        print(f"Generating mist plate {fname} ...", flush=True)
        Image.fromarray(_make_mist_plate(cfg)).save(p)

    all_anchors = ["00-surf-start.png", *MIST_PLATES.keys(), "06-join-horizon.png"]
    man = json.load(open(MANIFEST))
    man.setdefault("anchors", {})
    for fname in all_anchors:
        p = os.path.join(out_dir, fname)
        if not os.path.exists(p):
            print(f"WARNING: missing anchor {p}", flush=True)
            continue
        w, h = Image.open(p).size
        if (w, h) != (W, H):
            raise SystemExit(f"anchor {p} is {w}x{h}, expected {W}x{H}")
        arr = np.asarray(Image.open(p).convert("RGB"), np.uint8)
        nits = sdr8_to_linear_nits(arr)
        fill_stops = float(np.std(np.log2(checks.luminance(nits) + 0.05)))
        man["anchors"][fname] = {
            "sha256": sha256_file(p),
            "bytes": os.path.getsize(p),
            "width": w,
            "height": h,
            "fill_stops": round(fill_stops, 3),
        }
        print(f"  {fname}: {w}x{h}, fill={fill_stops:.3f} stops, sha256={man['anchors'][fname]['sha256'][:12]}", flush=True)

    with open(MANIFEST, "w") as f:
        json.dump(man, f, indent=1)
    sheet_path = os.path.join(out_dir, "anchors-sheet.png")
    _anchor_sheet(out_dir, all_anchors, sheet_path)
    print(f"Wrote {sheet_path} and updated {MANIFEST}", flush=True)


def _decode_mp4(path):
    meta = json.loads(subprocess.run(
        ["ffprobe", "-v", "error", "-show_streams", "-show_format", "-of", "json", path],
        capture_output=True, text=True, check=True,
    ).stdout)
    vs = [s for s in meta["streams"] if s["codec_type"] == "video"][0]
    num, den = vs["r_frame_rate"].split("/")
    raw = subprocess.run(
        ["ffmpeg", "-v", "error", "-i", path, "-vf", f"scale={W}:{H}:flags=lanczos,format=rgb24", "-f", "rawvideo", "-"],
        capture_output=True, check=True,
    ).stdout
    frames = np.frombuffer(raw, np.uint8).reshape(-1, H, W, 3)
    probe = {
        "width": int(vs["width"]),
        "height": int(vs["height"]),
        "fps": round(int(num) / int(den), 3),
        "frames": len(frames),
        "duration": round(float(meta["format"]["duration"]), 3),
        "audio": any(s["codec_type"] == "audio" for s in meta["streams"]),
    }
    return frames, probe


def _small_gray(rgb8):
    g = cv2.cvtColor(rgb8, cv2.COLOR_RGB2GRAY)
    return cv2.GaussianBlur(cv2.resize(g, (W // 4, H // 4), interpolation=cv2.INTER_AREA), (5, 5), 0)


def _ssim(a8, b8):
    a, b = _small_gray(a8).astype(np.float64), _small_gray(b8).astype(np.float64)
    c1, c2 = (0.01 * 255) ** 2, (0.03 * 255) ** 2
    ma, mb = cv2.GaussianBlur(a, (11, 11), 1.5), cv2.GaussianBlur(b, (11, 11), 1.5)
    va = cv2.GaussianBlur(a * a, (11, 11), 1.5) - ma ** 2
    vb = cv2.GaussianBlur(b * b, (11, 11), 1.5) - mb ** 2
    cov = cv2.GaussianBlur(a * b, (11, 11), 1.5) - ma * mb
    return float((((2 * ma * mb + c1) * (2 * cov + c2)) / ((ma ** 2 + mb ** 2 + c1) * (va + vb + c2))).mean())


def _radial_flow(a8, b8):
    a, b = _small_gray(a8), _small_gray(b8)
    flow = cv2.calcOpticalFlowFarneback(a, b, None, 0.5, 4, 21, 3, 7, 1.5, 0)
    h, w = a.shape
    y, x = np.mgrid[0:h, 0:w].astype(np.float32)
    rx, ry = x - w / 2.0, y - h / 2.0
    r2 = rx * rx + ry * ry
    ok = r2 > (0.1 * h) ** 2
    radial = float(np.median(((flow[..., 0] * rx + flow[..., 1] * ry) / np.maximum(r2, 1.0))[ok]))
    mag = float(np.mean(np.hypot(flow[..., 0], flow[..., 1])))
    return radial, mag


def cmd_review(args):
    man = json.load(open(MANIFEST))
    if args.scene not in man["scenes"]:
        raise SystemExit(f"unknown scene {args.scene!r}")
    sc_entry = man["scenes"][args.scene]
    tid = args.id or f"t{len(sc_entry['takes']) + 1}"
    print(f"Decoding {args.mp4} for {args.scene} ({tid}) ...", flush=True)
    frames, probe = _decode_mp4(args.mp4)
    a0 = np.asarray(Image.open(os.path.join(args.anchors, sc_entry["start_anchor"])).convert("RGB"), np.uint8)
    a1 = np.asarray(Image.open(os.path.join(args.anchors, sc_entry["end_anchor"])).convert("RGB"), np.uint8)

    s0 = checks.seam(sdr8_to_linear_nits(frames[0]), sdr8_to_linear_nits(a0))
    s1 = checks.seam(sdr8_to_linear_nits(frames[-1]), sdr8_to_linear_nits(a1))
    ends = {
        "first_stops": s0["stops"],
        "first_ssim": round(_ssim(frames[0], a0), 3),
        "last_stops": s1["stops"],
        "last_ssim": round(_ssim(frames[-1], a1), 3),
    }

    lum_full, lum_q = [], []
    for k in range(len(frames)):
        if k % 24 == 0:
            print(f"  scoring frame {k}/{len(frames)} ...", flush=True)
        y = checks.luminance(sdr8_to_linear_nits(frames[k]))
        lum_full.append(float(y.mean()))
        lum_q.append(checks.quarters(y))
    lum_arr = np.array(lum_full)
    lq = np.array(lum_q)
    flicker = float(np.max(np.abs(np.diff(lum_arr)))) if len(lum_arr) > 1 else 0.0
    fps_i = int(round(probe["fps"])) or 24
    flashes_full = checks.flash_count(lum_arr, fps_i)
    flashes_q = max(checks.flash_count(lq[:, q], fps_i) for q in range(4))

    radial_curve, energy_curve = [], []
    for k in range(0, len(frames) - 1, 2):
        rad, mag = _radial_flow(frames[k], frames[k + 1])
        radial_curve.append(round(rad, 5))
        energy_curve.append(round(mag, 3))

    os.makedirs(args.out, exist_ok=True)
    # 12-frame strip sheet
    idx12 = np.linspace(0, len(frames) - 1, 12, dtype=int)
    tw, th = 320, 180
    tiles = []
    for idx in idx12:
        im = Image.fromarray(frames[idx]).resize((tw, th), Image.Resampling.LANCZOS)
        dr = ImageDraw.Draw(im)
        dr.rectangle((2, 2, 76, 18), fill=(0, 0, 0))
        dr.text((5, 4), f"{idx / probe['fps']:.2f}s", fill=(255, 230, 100))
        tiles.append(im)
    sheet = Image.new("RGB", (tw * 4, th * 3))
    for i, im in enumerate(tiles):
        sheet.paste(im, ((i % 4) * tw, (i // 4) * th))
    sheet_path = os.path.join(args.out, f"{args.scene}-{tid}-sheet.jpg")
    sheet.save(sheet_path, quality=92)

    ends_im = Image.new("RGB", (tw * 2, th * 2))
    for pos, (lbl, arr) in enumerate([("anchor start", a0), ("take start", frames[0]),
                                      ("anchor end", a1), ("take end", frames[-1])]):
        im = Image.fromarray(arr).resize((tw, th), Image.Resampling.LANCZOS)
        dr = ImageDraw.Draw(im)
        dr.rectangle((2, 2, 110, 18), fill=(0, 0, 0))
        dr.text((5, 4), lbl, fill=(255, 230, 100))
        ends_im.paste(im, ((pos % 2) * tw, (pos // 2) * th))
    ends_path = os.path.join(args.out, f"{args.scene}-{tid}-ends.jpg")
    ends_im.save(ends_path, quality=92)

    motion_path = os.path.join(args.out, f"{args.scene}-{tid}-motion.json")
    with open(motion_path, "w") as f:
        json.dump({"scene": args.scene, "id": tid, "step_frames": 2, "radial_flow": radial_curve, "energy": energy_curve}, f)

    rec = {
        "id": tid,
        "file": os.path.basename(args.mp4),
        "sha256": sha256_file(args.mp4),
        "bytes": os.path.getsize(args.mp4),
        "probe": probe,
        "ends": ends,
        "flicker_max_nits": round(flicker, 2),
        "flashes_per_s_full": flashes_full,
        "flashes_per_s_quarter": flashes_q,
        "median_radial_flow": round(float(np.median(radial_curve)) if radial_curve else 0.0, 5),
        "mean_flow_energy": round(float(np.mean(energy_curve)) if energy_curve else 0.0, 3),
        "flash_ok": max(flashes_full, flashes_q) <= 3.0,
        "ends_ok": ends["first_stops"] <= 0.35 and ends["last_stops"] <= 0.35,
    }
    sc_entry["takes"] = [t for t in sc_entry["takes"] if t["id"] != tid] + [rec]
    with open(MANIFEST, "w") as f:
        json.dump(man, f, indent=1)
    print(json.dumps(rec, indent=1), flush=True)
    print(f"Wrote {sheet_path}, {ends_path}, {motion_path}", flush=True)


def _smoothstep(u):
    u = float(np.clip(u, 0.0, 1.0))
    return u * u * (3.0 - 2.0 * u)


def deflicker_gains(means, sigma=2.0, min_gain=0.84, max_gain=1.18):
    """Compute per-frame clamped Gaussian exposure-smoothing gains from mean nits."""
    m = np.asarray(means, dtype=np.float32)
    smooth = gaussian_filter1d(m, sigma=sigma, mode="nearest")
    return np.clip(smooth / np.maximum(m, 1e-3), min_gain, max_gain).astype(np.float32)


def temporal_deflicker(frames_nits, sigma=2.0, min_gain=0.84, max_gain=1.18):
    """Smooth rapid frame-to-frame exposure dips across an (N, H, W, 3) linear nits sequence."""
    out = np.array(frames_nits, dtype=np.float32, copy=True)
    means = [float(checks.luminance(f).mean()) for f in out]
    for i, g in enumerate(deflicker_gains(means, sigma=sigma, min_gain=min_gain, max_gain=max_gain)):
        out[i] *= g
    return out


def join_blend_weights(n, has_in=False, has_out=False):
    """Return (w_start, w_end) weight arrays of length n for mist-veil hidden-join easing."""
    w_start = np.zeros(n, dtype=np.float32)
    w_end = np.zeros(n, dtype=np.float32)
    if has_in:
        for i in range(min(8, n)):
            w_start[i] = 1.0
        for i in range(7, min(30, n)):
            w_start[i] = 1.0 - _smoothstep((i - 7) / 22.0)
    if has_out:
        for i in range(154, min(179, n)):
            w_end[i] = _smoothstep((i - 154) / 24.0)
        for i in range(178, n):
            w_end[i] = 1.0
    return w_start, w_end


def apply_join_eases(frames_nits, start_nits=None, end_nits=None):
    """Blend scene boundaries smoothly into mist-veil join anchors at indices 0..18 and 164..N-1."""
    out = np.array(frames_nits, dtype=np.float32, copy=True)
    w_start, w_end = join_blend_weights(len(out), has_in=start_nits is not None, has_out=end_nits is not None)
    s_arr = np.asarray(start_nits, dtype=np.float32) if start_nits is not None else None
    e_arr = np.asarray(end_nits, dtype=np.float32) if end_nits is not None else None
    for i in range(len(out)):
        if s_arr is not None and w_start[i] > 0.0:
            out[i] = (1.0 - w_start[i]) * out[i] + w_start[i] * s_arr
        if e_arr is not None and w_end[i] > 0.0:
            out[i] = (1.0 - w_end[i]) * out[i] + w_end[i] * e_arr
    return out


def _load_anchor_nits(anchors_dir, filename):
    im = np.asarray(Image.open(os.path.join(anchors_dir, filename)).convert("RGB"))
    if filename in MIST_PLATES:
        # Soft sunlit mist luminance (~65-75 nits) avoids >3/s flash spikes across join crossfades
        return sdr8_to_linear_nits(im, peak=78.0, lift=0.0).astype(np.float32)
    return sdr8_to_linear_nits(im).astype(np.float32)


def cmd_ingest(args):
    tl = filmlib.load(os.path.join(ROOT, "films", "horizon")).TL
    man = json.load(open(MANIFEST))
    only = [s for s in args.scenes.split(",") if s] if args.scenes else list(man["scenes"].keys())
    os.makedirs(args.out_frames, exist_ok=True)
    for sc_name in only:
        sc_entry = man["scenes"][sc_name]
        tid = sc_entry.get("chosen")
        if not tid:
            raise SystemExit(f"scene {sc_name!r} has no chosen take in {MANIFEST}")
        take = next(t for t in sc_entry["takes"] if t["id"] == tid)
        mp4 = os.path.join(args.takes_dir, take["file"])
        if sha256_file(mp4) != take["sha256"]:
            raise SystemExit(f"sha256 mismatch on {mp4}")
        target_n = tl.scene_frames(sc_name)
        print(f"Ingesting {sc_name} ({tid}: {take['file']}) -> {target_n} EXR frames ...", flush=True)
        frames, _ = _decode_mp4(mp4)
        idx = np.arange(target_n) if len(frames) >= target_n and abs(len(frames) - target_n) <= 4 \
            else np.linspace(0, len(frames) - 1, target_n, dtype=int)

        start_nits = _load_anchor_nits(args.anchors, sc_entry["start_anchor"]) \
            if args.anchors and sc_entry.get("join_in") is not None else None
        end_nits = _load_anchor_nits(args.anchors, sc_entry["end_anchor"]) \
            if args.anchors and sc_entry.get("join_out") is not None else None

        means = [float(checks.luminance(sdr8_to_linear_nits(frames[src_i])).mean()) for src_i in idx]
        gains = deflicker_gains(means)
        w_start, w_end = join_blend_weights(target_n, has_in=start_nits is not None, has_out=end_nits is not None)

        t0 = time.time()

        def _write_one(pos):
            src_i = idx[pos]
            lin = (sdr8_to_linear_nits(frames[src_i]) * gains[pos]).astype(np.float32)
            if start_nits is not None and w_start[pos] > 0.0:
                lin = (1.0 - w_start[pos]) * lin + w_start[pos] * start_nits
            if end_nits is not None and w_end[pos] > 0.0:
                lin = (1.0 - w_end[pos]) * lin + w_end[pos] * end_nits
            exr.write(os.path.join(args.out_frames, f"{sc_name}_cycles_{pos + 1:04d}.exr"), (lin / 100.0).astype(np.float32))
            return pos + 1

        with ThreadPoolExecutor(max_workers=4) as pool:
            done = 0
            for _ in pool.map(_write_one, range(target_n)):
                done += 1
                if done % 32 == 0 or done == target_n:
                    print(f"  {sc_name}: {done}/{target_n} frames ({time.time() - t0:.1f} s)", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)

    p_anc = sub.add_parser("anchors")
    p_anc.add_argument("--out", required=True)

    p_rev = sub.add_parser("review")
    p_rev.add_argument("scene")
    p_rev.add_argument("mp4")
    p_rev.add_argument("--anchors", required=True)
    p_rev.add_argument("--out", required=True)
    p_rev.add_argument("--id", default="")

    p_ing = sub.add_parser("ingest")
    p_ing.add_argument("--takes-dir", required=True)
    p_ing.add_argument("--out-frames", required=True)
    p_ing.add_argument("--anchors", default="")
    p_ing.add_argument("--scenes", default="")

    args = ap.parse_args()
    if args.cmd == "anchors":
        cmd_anchors(args)
    elif args.cmd == "review":
        cmd_review(args)
    elif args.cmd == "ingest":
        cmd_ingest(args)


if __name__ == "__main__":
    main()
