"""nebula (36 - 50.5 s): gradients and the ceiling.

Out of the magenta veil into a cloud of glowing gas, computed by marching every pixel's ray through fractal noise:
magenta, teal and gold gas, with dark lanes of dust across it. Four stars ignite ahead, each where film.STAR_BIRTHS
puts it as seen from the seat, and light the gas around them. At `canopy` the camera looks up into the gas overhead.
Then it accelerates into the bright core: the warm white veil of join 4. The gas is marched at half size and
enlarged (it is soft); the stars are drawn at full size."""
import math

import cv2
import numpy as np

import film
import world as wd

FOCAL = 0.85
STAR_COL = ((0.75, 0.9, 1.5), (1.5, 1.0, 0.45), (0.8, 1.3, 1.4), (1.5, 0.6, 1.0))
STAR_REACH = 2.6            # the stars ignite this many times further away than film.STAR_BIRTHS says


def cam_at(t, ev, start):
    tau = t - start
    y = 1.5 * tau + 0.9 * max(t - ev["core_dive"], 0.0) ** 2
    pos = np.array([0.5 * math.sin(0.21 * tau), y, 0.35 * math.sin(0.16 * tau + 1.0)])
    tc = ev["canopy"]
    pitch = 0.27 * float(wd.smooth(tc - 0.5, tc + 0.9, t) * (1.0 - wd.smooth(tc + 2.2, tc + 4.2, t)))
    yaw = 0.06 * math.sin(0.33 * tau)
    roll = 0.05 * math.sin(0.27 * tau + 0.5)
    fwd = np.array([math.sin(yaw) * math.cos(pitch), math.cos(yaw) * math.cos(pitch), math.sin(pitch)])
    right = np.array([math.cos(yaw), -math.sin(yaw), 0.0])
    up = np.cross(right, fwd)
    right, up = right * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - right * math.sin(roll)
    return pos, np.array([right, up, fwd])


def frame(ctx, f, W, H):
    t, ev = ctx.t(f), ctx.ev
    start = ctx.scene.start
    pos, R = cam_at(t, ev, start)
    end_pos, _ = cam_at(ev["join_core"] + 0.3, ev, start)
    core_pos = end_pos + np.array([0.0, 1.2, 0.0])
    core = np.array([core_pos[0], core_pos[1], core_pos[2], 4.2, 1.0])

    lights, flares = [], []
    for k, tk in enumerate(ev["star_births"]):
        if t <= tk:
            continue
        p0, R0 = cam_at(tk, ev, start)
        rel = np.array(film.STAR_BIRTHS[k]) * STAR_REACH
        wpos = p0 + R0[0] * rel[0] + R0[2] * rel[1] + R0[1] * rel[2]
        level = float(wd.smooth(tk, tk + 0.12, t)) * (1.0 + 3.0 * math.exp(-(t - tk) / 0.45))
        col = np.array(STAR_COL[k]) * level
        lights.append([*wpos, *(col * 0.3)])
        v = R @ (wpos - pos)
        if v[2] > 0.15:
            flares.append((FOCAL * v[0] / v[2], FOCAL * v[1] / v[2], min(0.03, 0.022 / v[2] + 0.004), col * 2.5))
    lights = np.array(lights, np.float64).reshape(-1, 6)

    h, w = H // 2, W // 2
    out = np.zeros((h, w, 4), np.float32)
    wd.nebula(wd.LAT, out, pos, R, FOCAL, 44 if ctx.draft else 60, lights, core, float(f) * 1.37)
    out = cv2.GaussianBlur(out, (0, 0), 0.9)
    out = cv2.resize(out, (W, H), interpolation=cv2.INTER_CUBIC)
    gas, T = np.maximum(out[..., :3], 0.0), np.clip(out[..., 3:4], 0.0, 1.0)

    px, py = wd.grid(W, H)
    img = gas + (wd.draw_stars(W, H, R, FOCAL, gain=1.1, t=t) + np.array([0.004, 0.003, 0.012], np.float32)) * T
    # the core ahead, seen from far off as a warm star
    v = R @ (core_pos - pos)
    if v[2] > 0.3:
        d = float(np.linalg.norm(v))
        cx, cy = FOCAL * v[0] / v[2], FOCAL * v[1] / v[2]
        seen = float(T[int(np.clip(H / 2 - cy * H, 0, H - 1)), int(np.clip(W / 2 + cx * H, 0, W - 1)), 0])
        wd.star_flare(img, px, py, cx, cy, min(0.04, 0.008 + 0.1 / d),
                      np.array([2.6, 2.0, 1.2]) * min(4.0, 22.0 / (d * d + 1.0) + 0.25) * (0.15 + 0.85 * seen), spikes=6, turn=0.3)
    for sx, sy, size, col in flares:
        wd.star_flare(img, px, py, sx, sy, size, col, spikes=4, turn=0.6)
    img = wd.soft_clip(wd.streak(wd.bloom(img, 0.5, 1.3), 0.15, 4.0))
    img = wd.through_veil(img, t, ev["join_magenta"], film.VEILS["join_magenta"], False, ramp=1.3, seed=3.0)
    return wd.through_veil(img, t, ev["join_core"], film.VEILS["join_core"], True, ramp=1.3, seed=4.0)
