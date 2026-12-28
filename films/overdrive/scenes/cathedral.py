"""cathedral (bars 33 - 40): drop 2.

Out of the silence into an endless corridor of fractal stone: a Menger sponge repeated for ever, each of its folds
given a small turn so that arches and ribs grow in it, and that turn breathes with the music. The camera flies down
the middle, rolling slowly. Edges catch light and flare on the kick; bright haze fills the side galleries."""
import math

import cv2
import numpy as np

import film
import world as wd

SCALE = 1.25                    # computed larger than the frame and reduced, to keep fine stone from shimmering
FOG = {"Am": (0.10, 0.75, 0.90), "F": (1.00, 0.25, 0.65), "G": (1.00, 0.62, 0.15), "Em": (0.30, 0.45, 1.00)}      # the haze
HUE = {"Am": 0.10, "F": 0.50, "G": 0.88, "Em": 0.12}                # the stone: each bar's haze is its opposite


def blend(table, t):
    b, beat = film.where(t)
    now, nxt = np.array(table[film.CHORDS[(b - 1) % 4]]), np.array(table[film.CHORDS[b % 4]])
    w = film.smooth(3.4, 4.0, beat)
    return now * (1 - w) + nxt * w


def frame(ctx, f, W, H):
    t = ctx.t(f)
    s = t - ctx.scene.start
    z = 0.42 * s + 0.022 * (film.kicks_so_far(t) - film.kicks_so_far(ctx.scene.start))
    cam = np.array([0.05 * math.sin(0.7 * s), 0.05 * math.cos(0.53 * s), z])
    R = wd.look(cam, cam + np.array([0.10 * math.sin(0.31 * s), 0.08 * math.sin(0.23 * s + 1.0), 1.0]), 0.22 * s)
    twist = 0.05 + 0.05 * math.sin(0.42 * s) + 0.02 * film.clap(t, 0.2)
    w, h = (int(W * SCALE) // 2 * 2, int(H * SCALE) // 2 * 2) if not ctx.draft else (W, H)
    out = np.zeros((h, w, 3), np.float32)
    wd.cathedral(out, cam, R, 0.6, math.cos(twist), math.sin(twist), 5, 0.2, float(blend(HUE, t)), blend(FOG, t) * 0.36,
                 film.kick(t, 0.16), 5.0, 120)
    if w > W:
        out = cv2.resize(out, (W, H), interpolation=cv2.INTER_AREA)
    return wd.finish(wd.enlarge(out, W, H), film.level(t), glow=0.35, glow_from=1.4, hold=0.6, punch=0.55)
