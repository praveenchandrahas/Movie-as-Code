"""silk (bars 1 - 8): the intro.

One point is followed through a strange attractor for up to 35 million steps a frame, and where it lands most the
light is brightest: ribbons of silk. The frame starts with a few million points and fills as the music opens up. A
new attractor every two bars, each drifting a little so the ribbons flow, each turning slowly in space."""
import math

import numpy as np

import film
import world as wd

SETS = ((-1.4, 1.6, 1.0, 0.7), (1.7, 1.7, 0.6, 1.2), (2.01, -2.53, 1.61, -0.33), (1.5, -1.8, 1.6, 0.9))
PHASES = ((1.89, 5.49, 0.03, 5.16), (3.93, 5.63, 4.87, 1.41), (3.93, 5.63, 4.87, 1.41), (1.89, 5.49, 0.03, 5.16))
LUTS = [wd.gradient(s) for s in (
    [(1.0, 0.25, 0.55), (1.0, 0.75, 0.25), (1.0, 1.0, 0.9), (0.3, 0.9, 1.0), (1.0, 0.3, 0.8)],
    [(0.2, 0.9, 1.0), (0.4, 1.0, 0.6), (1.0, 1.0, 0.8), (1.0, 0.5, 0.2), (0.3, 0.6, 1.0)],
    [(1.0, 0.8, 0.2), (1.0, 0.35, 0.3), (1.0, 0.95, 0.85), (0.9, 0.3, 1.0), (1.0, 0.7, 0.2)],
    [(0.9, 0.3, 1.0), (0.3, 0.7, 1.0), (0.9, 1.0, 1.0), (1.0, 0.8, 0.3), (1.0, 0.3, 0.6)])]
GROUND = (((0.30, 0.02, 0.42), (0.03, 0.06, 0.45)), ((0.02, 0.14, 0.42), (0.22, 0.02, 0.38)),
          ((0.42, 0.05, 0.20), (0.16, 0.03, 0.42)), ((0.05, 0.05, 0.46), (0.02, 0.26, 0.38)))


def frame(ctx, f, W, H):
    t = ctx.t(f)
    b, _ = film.where(t)
    k = min((b - 1) // 2, 3)
    u = (t - film.bar(1 + 2 * k)) / (2 * film.BAR)
    a, bb, c, d = wd.drift(SETS[k], PHASES[k], 0.05, u)
    grow = film.smooth(0.0, film.bar(5), t)
    n = int((2.5e6 + 3.3e7 * grow) * (W * H) / (1920.0 * 1080.0))
    R = wd.turn(0.55 * math.sin(0.33 * t + k), 0.55 + 0.25 * math.sin(0.21 * t), 0.10 * t + 1.3 * k)
    acc = np.zeros((H, W, 4), np.float32)
    wd.silk(acc, n, a, bb, c, d, R, H * (2.5 + 0.5 * u), LUTS[k], 1, 1.3)
    light, dens = wd.silk_light(acc, n, 1)
    px, py = wd.grid(W, H)
    lo, hi = (np.array(v, np.float32) for v in GROUND[k])
    mix = np.clip(0.5 + py + 0.25 * px * math.sin(0.2 * t), 0.0, 1.0)[..., None]
    ground = lo * (1 - mix) + hi * mix
    img = ground * (1.0 - 0.6 * np.clip(dens, 0, 1))[..., None] + light
    return wd.finish(img, film.level(t), hold=0.5)
