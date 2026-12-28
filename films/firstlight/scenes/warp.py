"""warp (62.5 - 74.5 s): speed, front-to-back and overhead.

Out of the sun's light among still stars. At `warp_engage` the flight's speed starts to grow without limit
(film.warp_speed): the stars stretch into lines, walls of coloured light form a tunnel, and eight six-sided gates
fly past, each one sooner than the last and each a step further along the spectrum, each passing closest on the
side film.GATE_SIDE says (the sound passes on that side too). At `lightspeed` the white ahead begins to grow until
it is the whole frame: the veil of join 6."""
import math

import cv2
import numpy as np

import film
import world as wd

FOCAL = 0.8
N = 7000
BOX = 60.0                      # the stars repeat every BOX units of flight
_rng = np.random.default_rng(64)
_r = 0.35 + 7.0 * np.sqrt(_rng.random(N))
_a = _rng.uniform(0, 2 * math.pi, N)
SX, SY, SZ = _r * np.cos(_a), _r * np.sin(_a), _rng.uniform(0, BOX, N)
_temp = _rng.random(N)
SCOL = np.stack([0.7 + 0.5 * _temp, 0.85 + 0.1 * _temp, 1.25 - 0.6 * _temp], 1) * (0.4 + _rng.pareto(2.0, N)[:, None]).clip(0.3, 8.0)
GATE_R = 1.15                   # a gate's radius, in the same units as the flight


def frame(ctx, f, W, H):
    t, ev = ctx.t(f), ctx.ev
    dist, speed = film.warp_distance(t), film.warp_speed(t)
    rs = H / 1080.0
    px, py = wd.grid(W, H)
    going = float(wd.smooth(ev["warp_engage"], ev["warp_engage"] + 2.5, t))

    # the walls of light
    img = np.zeros((H, W, 3), np.float32)
    if going > 0.0:
        wd.tunnel(wd.LAT, img, dist, 0.30 / (1.0 + 0.05 * speed), 0.22 + 0.04 * (t - ev["warp_engage"]), 1.5 * going)
    img += np.array([0.004, 0.005, 0.014], np.float32)

    # the stars: each one drawn from where it is to where it was a moment ago
    K = min(72, 14 + int(3.0 * speed))               # more points along a line as the lines get longer
    streak = 0.02 + 0.055 * (speed - 1.0)
    buf = np.zeros((H, W, 3), np.float32)
    z0 = (SZ - dist) % BOX + 0.25
    for k in range(K):
        z = z0 + streak * k / (K - 1)
        xs = (W / 2 + FOCAL * H * SX / z - 0.5).astype(np.float32)
        ys = (H / 2 - FOCAL * H * SY / z - 0.5).astype(np.float32)
        b = (30.0 * rs * rs / K) / (z * z + 1.5) * np.clip((BOX - z0) / 8.0, 0, 1) * np.clip(z0 / 0.8, 0, 1) ** 2
        c = (SCOL * b[:, None]).astype(np.float32)
        wd.splat(buf, xs, ys, c[:, 0].copy(), c[:, 1].copy(), c[:, 2].copy())
    img += cv2.GaussianBlur(buf, (0, 0), max(0.55, 0.8 * rs)) * 6.0

    # the gates
    for k, tg in enumerate(ev["gates"]):
        z = film.warp_distance(tg) - dist
        if not 0.02 < z < 45.0:
            continue
        ox, oz = film.GATE_SIDE[k]
        cx, cy = -0.28 * ox * FOCAL / z, -0.28 * oz * FOCAL / z           # the gate's centre: we pass off its middle
        dx, dy = px - cx, py - cy
        a = np.arctan2(dy, dx) + 0.26 * k
        hexr = np.sqrt(dx * dx + dy * dy) * np.cos(np.mod(a, math.pi / 3) - math.pi / 6) / math.cos(math.pi / 6)
        rad = GATE_R * FOCAL / z
        width = 0.012 * rad + 0.0015
        ring = np.exp(-((hexr - rad) / width) ** 2) + 0.22 * np.exp(-np.abs(hexr - rad) / (6.0 * width))
        col = wd.spectrum(0.02 + 0.105 * k) * 0.85 + 0.15
        level = 5.5 * float(wd.smooth(45.0, 20.0, z)) * min(1.0, 0.35 + 2.5 / (z + 0.6))
        img += (ring * level)[..., None] * col

    # the white ahead
    ahead = float(wd.smooth(ev["lightspeed"] - 1.5, ev["join_white"], t))
    d2 = px * px + py * py
    white = (0.004 + 0.05 * ahead ** 2) / (d2 + 0.004 + 0.05 * ahead ** 2) * (0.5 * going + 2.2 * ahead)
    img += white[..., None] * np.array([1.0, 1.0, 1.08], np.float32)
    img = wd.soft_clip(wd.bloom(img, 0.5, 1.4))
    img = wd.through_veil(img, t, ev["join_sun"], film.VEILS["join_sun"], False, ramp=1.3, seed=5.0)
    return wd.through_veil(img, t, ev["join_white"], film.VEILS["join_white"], True, ramp=1.7, seed=6.0)
