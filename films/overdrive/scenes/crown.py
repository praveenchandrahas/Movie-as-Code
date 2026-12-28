"""crown (bars 41 - 48): the last drop and the title.

The silk again, at full strength: two attractors at once, one inside the other, turning in opposite senses and
punching outward with every kick. On the last hit (bar 45) they settle and WAVEFRONT is written across them from
the middle outward."""
import math

import cv2
import numpy as np

import film
import world as wd

SETS = ((1.7, 1.7, 0.6, 1.2), (-1.4, 1.6, 1.0, 0.7))
PHASES = ((3.93, 5.63, 4.87, 1.41), (6.07, 4.13, 2.69, 3.29))
LUT = wd.gradient([(1.0, 0.75, 0.2), (1.0, 0.3, 0.55), (1.0, 1.0, 0.9), (0.25, 0.85, 1.0), (0.8, 0.35, 1.0), (1.0, 0.8, 0.25)])
LUT2 = wd.gradient([(0.2, 0.9, 1.0), (0.5, 1.0, 0.6), (1.0, 1.0, 0.85), (1.0, 0.6, 0.15), (1.0, 0.25, 0.5), (0.2, 0.9, 1.0)])


def lettering(W, H, t, ev):
    px, py = wd.grid(W, H)
    out = np.zeros((H, W, 3), np.float32)
    tb = t - ev["last_hit"]
    if tb > 0:
        m = wd.text_mask(W, H, film.BRAND, film.FONT_BOLD, 0.115, 0.03, 0.22)
        reach = 1.9 * tb
        shown = np.clip((reach - np.abs(px)) / 0.10, 0.0, 1.0)
        split = int(round(0.012 * H * math.exp(-2.5 * tb)))
        rgb = np.stack([np.roll(m, split, 1), m, np.roll(m, -split, 1)], 2) * shown[..., None]
        out += rgb * np.array([5.0, 4.7, 4.0], np.float32)
        out += (m * np.exp(-((np.abs(px) - reach) / 0.04) ** 2) * (reach < 1.2) * 9.0)[..., None]
    ts = t - ev["sub_in"]
    if ts > 0:
        m = wd.text_mask(W, H, film.SUBTITLE, film.FONT_REG, 0.0245, -0.115, 0.36)
        out += m[..., None] * np.array([2.6, 2.6, 2.7], np.float32) * film.smooth(0.0, 0.8, ts)
    tg = t - ev["tag_in"]
    if tg > 0:
        m = wd.text_mask(W, H, film.TAGLINE, film.FONT_REG, 0.031, -0.205, 0.10)
        out += m[..., None] * np.array([3.2, 2.5, 1.1], np.float32) * film.smooth(0.0, 1.0, tg)
    return out


def frame(ctx, f, W, H):
    t, ev = ctx.t(f), ctx.ev
    s = t - ctx.scene.start
    settle = film.smooth(ev["last_hit"], ev["last_hit"] + 2.0, t)
    n = int(1.6e7 * (W * H) / (1920.0 * 1080.0))
    punch = 1.0 + 0.06 * film.kick(t, 0.13)
    spin = 0.45 * s - 0.32 * settle * (t - ev["last_hit"])
    acc = np.zeros((H, W, 4), np.float32)
    u = 1.8 * s / (8 * film.BAR)
    a, bb, c, d = wd.drift(SETS[1], PHASES[1], 0.04, u)
    wd.silk(acc, n, a, bb, c, d, wd.turn(0.3 * math.sin(0.5 * s), 0.45 + 0.2 * math.sin(0.37 * s), spin), H * 3.3 * punch, LUT, 1, 1.3)
    a, bb, c, d = wd.drift(SETS[0], PHASES[0], 0.04, 0.6 * s / (8 * film.BAR))
    inner = wd.turn(0.3 * math.cos(0.4 * s), 0.6 + 0.2 * math.cos(0.3 * s), 1.0 - 0.8 * spin)
    wd.silk(acc, n, a, bb, c, d, inner, H * 1.9 * punch, LUT2, 1, 1.3)
    light, dens = wd.silk_light(acc, 2 * n, 1)
    px, py = wd.grid(W, H)
    rad = np.sqrt(px * px + py * py)
    ground = wd.wheel(0.74 + 0.14 * rad + 0.008 * s) * (0.42 - 0.2 * np.clip(rad, 0, 1))[..., None]
    img = ground * (1.0 - 0.6 * np.clip(dens, 0, 1))[..., None] + light
    text = lettering(W, H, t, ev)
    if settle > 0:
        band = (np.exp(-((py - 0.03) / 0.13) ** 2) + 0.8 * np.exp(-((py + 0.16) / 0.09) ** 2)) * settle      # calm behind the words
        img = img * (1.0 - 0.62 * np.clip(band, 0, 1))[..., None]
        img = img + text + cv2.GaussianBlur(text, (0, 0), 0.012 * H) * 0.25
    return wd.finish(img, film.level(t), hold=0.6)
