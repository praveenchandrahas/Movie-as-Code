"""lattice (bars 17 - 24): drop 1.

A flight through the solid side of Schwarz's P surface: an endless lattice of round nodes joined six ways by
struts, with straight channels between them, and the camera goes down one. Rings of light run across it and flare on each kick;
the camera lurches forward on each kick too. Every two bars the lattice leans a quarter of the way towards the
gyroid and back, so its junctions twist. Haze the colour of the chord fills the distance: the far end is light."""
import math

import numpy as np

import film
import world as wd

SPEED = 2.4                     # units a second
CELLS = 3.0                     # the lattice repeats every 2 pi / CELLS units (about 2.1)
SCALE = 1.0                     # computed at this fraction of the frame's size, then enlarged
FOG = {"Am": (0.95, 0.12, 0.55), "F": (1.00, 0.50, 0.08), "G": (0.10, 0.45, 1.00), "Em": (0.60, 0.12, 0.95)}      # the haze
HUE = {"Am": 0.52, "F": 0.60, "G": 0.08, "Em": 0.14}                # the lattice: against each bar's haze


def axis(z):
    return 0.9 * math.sin(z * 0.31), 0.7 * math.sin(z * 0.23 + 1.3)


def blend(table, t):
    """A chord's value, sliding to the next chord's over the last sixth of the bar."""
    b, beat = film.where(t)
    now, nxt = np.array(table[film.CHORDS[(b - 1) % 4]]), np.array(table[film.CHORDS[b % 4]])
    w = film.smooth(3.4, 4.0, beat)
    return now * (1 - w) + nxt * w


def frame(ctx, f, W, H):
    t = ctx.t(f)
    s = t - ctx.scene.start
    z = SPEED * s + 0.16 * (film.kicks_so_far(t) - film.kicks_so_far(ctx.scene.start))
    mid = math.pi / CELLS                                                  # the middle of one of the straight channels
    cam = np.array([mid + 0.16 * math.sin(0.9 * s), mid + 0.14 * math.cos(0.7 * s), z])
    aim = cam + np.array([0.22 * math.sin(0.37 * s), 0.18 * math.sin(0.29 * s + 1.0), 1.0])
    R = wd.look(cam, aim, 0.5 * math.sin(0.45 * s) + 0.12 * s)
    k = 1.0 - 0.20 * (0.5 - 0.5 * math.cos(math.pi * s / (2 * film.BAR)))   # never far enough to close the channel
    w, h = (int(W * SCALE) // 2 * 2, int(H * SCALE) // 2 * 2) if not ctx.draft else (W, H)
    out = np.zeros((h, w, 3), np.float32)
    fog = blend(FOG, t) * 0.42
    wd.lattice(out, cam, R, 0.62, CELLS, k, 0.55 - 0.12 * film.kick(t, 0.15), -1.0, float(blend(HUE, t)), fog, film.kick(t, 0.16),
               5.0 * s, 17.0, 90)
    return wd.finish(wd.enlarge(out, W, H), film.level(t), glow=0.4, glow_from=1.3, hold=0.9, punch=0.3)
