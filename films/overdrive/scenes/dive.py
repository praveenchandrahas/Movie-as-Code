"""dive (bars 9 - 16): the build.

A dive into the Mandelbrot set, starting already deep in the valley of spirals between its two largest parts. The
zoom never stops: it lurches deeper with every kick, and through the riser it runs away, ending about four thousand
times deeper than it began, at a tiny copy of the whole set. The colours slide outward as it goes and change family with the chord."""
import math

import numpy as np

import film
import world as wd

TARGET = (-0.743643887037151, 0.131825904205330)
LUTS = {
    "Am": wd.gradient([(0.03, 0.05, 0.45), (0.05, 0.55, 0.95), (0.95, 1.0, 1.0), (1.0, 0.75, 0.15), (1.0, 0.25, 0.45), (0.45, 0.05, 0.60),
                       (0.03, 0.05, 0.45)]),
    "F": wd.gradient([(0.40, 0.02, 0.45), (1.0, 0.15, 0.55), (1.0, 0.85, 0.75), (1.0, 0.60, 0.10), (0.10, 0.60, 0.85), (0.10, 0.10, 0.55),
                      (0.40, 0.02, 0.45)]),
    "G": wd.gradient([(0.50, 0.12, 0.02), (1.0, 0.55, 0.05), (1.0, 0.98, 0.80), (0.10, 0.80, 0.85), (0.15, 0.25, 0.85), (0.60, 0.05, 0.45),
                      (0.50, 0.12, 0.02)]),
    "Em": wd.gradient([(0.02, 0.30, 0.35), (0.10, 0.85, 0.65), (0.95, 1.0, 0.85), (1.0, 0.40, 0.65), (0.55, 0.12, 0.85), (0.08, 0.10, 0.50),
                       (0.02, 0.30, 0.35)]),
}


def depth(t, start):
    """How far the dive has gone at t: the natural log of how much the frame has shrunk."""
    r = film.riser(t)
    return 0.25 * (t - start) + 0.055 * (film.kicks_so_far(t) - film.kicks_so_far(start)) + 3.3 * r * r * r


def frame(ctx, f, W, H):
    t = ctx.t(f)
    gap = film.TL.events["gap1"]
    d = depth(min(t, gap), ctx.scene.start) + (0.08 * (t - gap) if t > gap else 0.0)
    width = 0.006 * math.exp(-d)
    b, beat = film.where(t)
    now, nxt = LUTS[film.CHORDS[(b - 1) % 4]], LUTS[film.CHORDS[b % 4]]
    w = film.smooth(3.5, 4.0, beat)
    out = np.zeros((H, W, 3), np.float32)
    wd.dive(out, (now * (1 - w) + nxt * w).astype(np.float32), TARGET[0], TARGET[1], width, 0.05 * (t - ctx.scene.start),
            int(520 + 130 * d), 0.5 * d + 0.25 * film.kick(t, 0.2), 2.4)
    return wd.finish(out, film.level(t), sat=1.45, glow=0.4, glow_from=1.4, hold=1.0)
