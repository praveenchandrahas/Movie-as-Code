"""Contact sheets for a long video, with the time stamped on every thumbnail, so a segment can be found by looking.

usage: python -m movie_as_code.sheet VIDEO --out DIR [--every 4] [--cols 8] [--rows 6] [--width 320]
Writes DIR/NAME-sheet-NN.jpg (one sheet per cols*rows thumbnails) and DIR/NAME-light.json
(per-sample mean light, brightest 0.1 % of pixels, and how dark the top third of the frame is).
Prints a line every sheet so a long run shows progress."""
import argparse
import json
import os
import subprocess
import time

import numpy as np


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--out", required=True)
    ap.add_argument("--every", type=float, default=4.0)
    ap.add_argument("--cols", type=int, default=8)
    ap.add_argument("--rows", type=int, default=6)
    ap.add_argument("--width", type=int, default=320)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)
    name = os.path.splitext(os.path.basename(a.video))[0][:40].replace(" ", "_")
    w, h = a.width, a.width * 9 // 16
    t0 = time.time()
    print(f"sheet {name}: one frame every {a.every} s ...", flush=True)
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", a.video, "-vf",
                          f"fps=1/{a.every},scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:-1:-1,format=rgb24",
                          "-f", "rawvideo", "-"], stdout=subprocess.PIPE)
    per = a.cols * a.rows
    thumbs, stats, sheet_no, i = [], [], 0, 0

    def flush():
        nonlocal thumbs, sheet_no
        if not thumbs:
            return
        while len(thumbs) < per:
            thumbs.append(np.zeros((h, w, 3), np.uint8))
        grid = np.concatenate([np.concatenate(thumbs[r * a.cols:(r + 1) * a.cols], 1) for r in range(a.rows)], 0)
        raw = os.path.join(a.out, f"{name}-sheet-{sheet_no:02d}.rgb")
        grid.tofile(raw)
        jpg = raw[:-4] + ".jpg"
        subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{grid.shape[1]}x{grid.shape[0]}",
                        "-i", raw, "-q:v", "3", jpg], check=True)
        os.remove(raw)
        print(f"  sheet {sheet_no:02d} written ({i} frames, {time.time() - t0:.0f} s)", flush=True)
        thumbs, sheet_no = [], sheet_no + 1

    while True:
        buf = p.stdout.read(w * h * 3)
        if len(buf) < w * h * 3:
            break
        f = np.frombuffer(buf, np.uint8).reshape(h, w, 3).copy()
        t = i * a.every
        y = f.mean(2)
        stats.append(dict(t=round(t, 1), mean=round(float(y.mean()), 1), top=round(float(np.percentile(y, 99.9)), 1),
                          top_third_dark=round(float((y[: h // 3] < 12).mean()), 2)))
        # time stamp in the corner (needs OpenCV; without it the sheet has no stamps)
        try:
            import cv2
            label = f"{int(t // 60)}:{t % 60:04.1f}"
            cv2.rectangle(f, (0, 0), (92, 20), (0, 0, 0), -1)
            cv2.putText(f, label, (4, 15), cv2.FONT_HERSHEY_SIMPLEX, 0.5, (255, 255, 0), 1, cv2.LINE_AA)
        except ImportError:
            pass
        thumbs.append(f)
        i += 1
        if len(thumbs) == per:
            flush()
    flush()
    p.wait()
    json.dump(stats, open(os.path.join(a.out, f"{name}-light.json"), "w"), indent=0)
    print(f"sheet {name}: {i} frames, {sheet_no} sheets, {time.time() - t0:.0f} s", flush=True)


if __name__ == "__main__":
    main()
