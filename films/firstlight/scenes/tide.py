"""tide (10.5 - 23 s): colour and fine detail.

Out of the turquoise veil, low over a sea of light. Pairs of sources stand in the water left and right of the flight
path, each sending out waves; where the waves cross they make fringes, and because red, green and blue ride
different wavelengths the fringes split into colour. At each `beats` event the pair ahead is detuned, so its fringes
sweep sideways (what the ear hears as beating). One great crest runs in from the horizon and passes under the seat.
The sun on the horizon grows into the gold veil of join 2."""
import math

import numpy as np

import film
import world as wd

CAM_Z, PITCH, FOCAL = 0.55, 0.20, 1.1
FLY = 0.5                       # the camera's speed over the sea, units a second
LAMBDA = 0.22
K0 = 2 * math.pi / LAMBDA
SPEED = 0.32                    # the waves' own speed
HORIZON = FOCAL * math.tan(PITCH)       # where the horizon sits, frame heights above the middle

# the sources: (x, y along the flight, hue), in pairs left and right
SOURCES = [((-1) ** k * (1.25 + 0.3 * math.sin(1.7 * k)), 2.2 + 1.5 * k, (0.50 + 0.058 * k) % 1.0) for k in range(12)]


def frame(ctx, f, W, H):
    t, ev = ctx.t(f), ctx.ev
    gx, gy, foot, dist, sky, elev = wd.ground(W, H, CAM_Z, PITCH, FOCAL)
    px, py = wd.grid(W, H)
    cam_y = FLY * (t - ctx.scene.start)
    late = float(wd.smooth(15.5, 22.5, t))                                    # how far the sky has turned: teal, rose, gold

    rows = []
    for k, (x, y, hue) in enumerate(SOURCES):
        yr = y - cam_y
        if not -4.0 < yr < 26.0:
            continue
        r, g, b = wd.spectrum(hue) * 0.55 + 0.45
        # a beat: this pair's fringes sweep sideways for two seconds
        shift = 0.0
        for tb in ev["beats"]:
            ahead = y - FLY * (tb - ctx.scene.start)
            if 0.8 < ahead < 4.0 and k % 2 == 0:
                shift += 5.0 * LAMBDA / SPEED * float(wd.smooth(tb, tb + 2.2, t))
        rows.append((x, yr, -200.0 + shift, 1.0, r, g, b, 0.0))
    lights = rows
    rows = [(x, yr, t0, amp, 1.0, 1.0, 1.0, 0.0) for x, yr, t0, amp, _, _, _, _ in rows]      # the waves themselves are white
    src = np.array(rows, np.float64)
    out = np.zeros((H, W, 4), np.float32)
    wd.ripple(gx, gy, foot, src, t, K0, 0.02, SPEED, 0.9, out)
    a = out[..., :3]

    # the sea: dark water that swells with the waves, and glints of light only where they pile up
    e = out[..., 3:4]
    nrm = a / np.sqrt(e + 0.02)                                   # the wave, about the same size everywhere
    pulse = 1.0 + 0.8 * sum(math.exp(-((t - tb - 0.3) / 0.6) ** 2) for tb in ev["beats"])
    near = np.exp(-dist / 14.0)[..., None]
    level = np.minimum(np.sqrt(e), 1.6)
    mean = nrm.mean(axis=2)
    hue = 0.52 + 0.30 * np.tanh(nrm[..., 0] - nrm[..., 2]) + 0.035 * gy + 0.02 * gx + 0.30 * late
    glint = (np.clip((mean - 0.5) / 1.1, 0.0, 1.0) ** 2.5)[..., None] * (0.12 + 0.88 * wd.spectrum(hue % 1.0))
    swell = 0.5 + 0.5 * np.tanh((0.6 * nrm.mean(axis=2, keepdims=True) + 0.4 * nrm) * 0.9)
    teal, rose, gold = (np.array(c, np.float32) for c in ((0.08, 0.60, 0.66), (1.15, 0.22, 0.62), (1.5, 0.9, 0.28)))
    horizon_col = teal * (1 - min(1.0, 2 * late)) + rose * (1 - abs(2 * late - 1)) + gold * max(0.0, 2 * late - 1)
    deep = np.array([0.006, 0.03, 0.06], np.float32) * (1 - late) + np.array([0.10, 0.05, 0.03], np.float32) * late
    # the water itself shifts colour
    sea = deep * (0.4 + 2.2 * swell ** 2) * (0.5 + level) * (0.35 + 1.5 * wd.spectrum((hue + 0.08) % 1.0))
    sea += 9.0 * pulse * glint * level * near
    graze = np.clip(1.0 - CAM_Z / np.maximum(dist, CAM_Z), 0.0, 1.0)[..., None] ** 6
    sea += graze * horizon_col * 0.45
    # the sun's road on the water
    road = np.exp(-(gx / (0.10 * gy + 0.35)) ** 2)[..., None] * late
    sea *= 1.0 + 2.2 * road * np.array([1.0, 0.75, 0.4], np.float32)
    sea += road * near * np.array([0.9, 0.5, 0.12], np.float32) * 0.5

    # the great crest
    tc = ev["crest_run"]
    if tc - 3.6 < t < tc + 0.5:
        yc = 7.0 * (tc - t)
        width = 0.16 + 0.02 * np.maximum(gy, 0)
        crest = np.exp(-((gy - yc) / width) ** 2) * (0.6 + 0.4 * np.cos(gx * 2.3 + 1.0)) * float(wd.smooth(tc - 3.6, tc - 2.8, t))
        sea += crest[..., None] * np.array([2.6, 2.3, 1.8], np.float32) * np.exp(-dist / 30.0)[..., None]
        sea += (0.6 * np.exp(-((gy - yc + 1.2 * width) / (3 * width)) ** 2))[..., None] * horizon_col
    surge = math.exp(-1.2 * (t - tc)) if t > tc else 0.0
    sea *= 1.0 + 0.5 * surge

    # the sky: indigo above, a band of colour on the horizon, the sun coming up through it
    up = np.maximum(elev, 0.0)
    zen = np.array([0.004, 0.008, 0.03], np.float32)
    skyc = zen + np.exp(-up / (0.05 + 0.1 * late))[..., None] * horizon_col * 0.6 + np.exp(-up / 0.015)[..., None] * horizon_col * 0.9
    sun_d2 = px * px + (py - HORIZON + 0.02 - 0.05 * late) ** 2
    skyc += late * (np.exp(-sun_d2 / 0.0012)[..., None] * np.array([14.0, 11.0, 6.0], np.float32)
                    + (0.02 / (sun_d2 + 0.02))[..., None] * np.array([1.6, 1.0, 0.35], np.float32))
    cp, sp = math.cos(PITCH), math.sin(PITCH)
    R = np.array([[1, 0, 0], [0, sp, cp], [0, cp, -sp]], np.float32)
    stars = wd.draw_stars(W, H, R, FOCAL, gain=0.5 * (1 - 0.8 * late), t=t) * np.clip(up / 0.12, 0, 1)[..., None]
    img = np.where(sky[..., None], skyc + stars, sea).astype(np.float32)

    # the sources: lights standing in the water
    for x, yr, _, _, r, g, b, _ in lights:
        if yr < 0.4:
            continue
        zc = yr * cp + CAM_Z * sp
        sx, sy = FOCAL * x / zc, FOCAL * (yr * sp - CAM_Z * cp) / zc
        rad = 0.05 / zc
        col = np.array([r, g, b], np.float32) * (2.5 * pulse)
        wd.glow_dot(img, px, py, sx, sy, rad, col * 2.0)
        beam = np.exp(-((px - sx) / (0.25 * rad)) ** 2) * np.exp(-np.maximum(py - sy, 0.0) / (5.0 * rad)) * (py > sy - rad)
        img += beam[..., None] * col

    img = wd.soft_clip(wd.streak(wd.bloom(img, 0.5, 2.0, levels=5), 0.2, 3.0))
    img = wd.through_veil(img, t, ev["join_caustic"], film.VEILS["join_caustic"], False, ramp=1.1, seed=1.0)
    return wd.through_veil(img, t, ev["join_gold"], film.VEILS["join_gold"], True, ramp=1.5, center=(0.0, HORIZON), seed=2.0)
