"""swarm (22.5 - 36.5 s): motion and surround.

The camera sits at the seat. A swarm of 140,000 points of light circles it, clockwise seen from above, once every
film.SWARM_PERIOD seconds: its head crosses the screen left to right, leaves on the right, goes round behind (the
sound follows it there) and comes back in on the left. On the third turn the head spirals up over the ceiling, and
then the whole swarm funnels to the front and pours down through the frame: the magenta veil of join 3. During the
climb the camera looks up after the head
(film.swarm_look_up), so the spiral is seen from below while the sound is in the ceiling speakers."""
import math

import cv2
import numpy as np

import film
import world as wd

N = 140000
FOCAL = 0.75
_rng = np.random.default_rng(31)
_kind = _rng.random(N)
A0 = np.where(_kind < 0.2, _rng.normal(0.0, 0.16, N),
              np.where(_kind < 0.74, _rng.normal(-0.15, 0.6, N), _rng.uniform(-math.pi, math.pi, N)))
MEMBER = np.where(_kind < 0.74, 1.0, 0.0)
RR = np.clip(2.6 + _rng.normal(0, 0.55, N) - 1.2 * (_rng.random(N) < 0.08), 0.7, 5.0)
ZZ = 0.15 + _rng.normal(0, 0.42, N) * (0.6 + 0.4 * (RR / 2.6))
PH = _rng.random(N)
_hue = np.where(_kind < 0.2, 0.10 + 0.05 * _rng.random(N),
                np.where(_kind < 0.74, 0.86 + 0.22 * np.abs(A0 + 0.15) / 1.2, 0.55 + 0.12 * _rng.random(N)))
_col = wd.spectrum(_hue % 1.0) * 0.8 + 0.2
_col[_kind < 0.2] = _col[_kind < 0.2] * 0.5 + 0.6
_col *= (0.5 + _rng.pareto(2.5, N)[:, None]).clip(0.3, 6.0)
_col[_kind >= 0.74] *= 2.4                       # the scattered rest: what is on screen while the head is behind you
A0, RR, ZZ, PH, MEMBER = (v.astype(np.float64) for v in (A0, RR, ZZ, PH, MEMBER))
CR, CG, CB = (np.ascontiguousarray(_col[:, k], np.float64) for k in range(3))


def frame(ctx, f, W, H):
    t, ev = ctx.t(f), ctx.ev
    _, height, radius = film.swarm_head(t)
    lift = height - 0.15
    shrink = 1.0 - radius / 2.6
    pour = float(wd.smooth(ev["pour"] - 0.25, ev["pour"] + 1.0, t))
    rs = H / 1080.0
    bufs = np.zeros((3, H, W, 3), np.float32)
    pitch = film.swarm_look_up(t)
    wd.swarm(bufs, A0, RR, ZZ, PH, MEMBER, CR, CG, CB, t, ev["orbit"][0], film.SWARM_PERIOD, lift, shrink, pour, pitch,
             FOCAL * H, 10, 1.0 / (ctx.fps * 3.5), 62.0 * rs * rs)
    pts = (cv2.GaussianBlur(bufs[0], (0, 0), 5.0 * rs) + cv2.GaussianBlur(bufs[1], (0, 0), 1.7 * rs)
           + cv2.GaussianBlur(bufs[2], (0, 0), max(0.5, 0.8 * rs)))

    # the dark the swarm flies in: violet below, indigo above, a few stars
    px, py = wd.grid(W, H)
    back = np.array([0.007, 0.003, 0.022], np.float32) * (0.9 - py)[..., None] ** 2
    az = math.radians(film.swarm_head(t)[0])
    front = 0.5 + 0.5 * math.cos(az)                                    # 1 when the head is ahead
    back = (back * (1.0 + 2.0 * front)
            + (np.exp(-(px * px + (py + 0.1) ** 2) / 0.5) * 0.03 * front)[..., None] * np.array([1.0, 0.3, 0.9], np.float32))
    R = np.array([[1, 0, 0], [0, -math.sin(pitch), math.cos(pitch)], [0, math.cos(pitch), math.sin(pitch)]], np.float32)
    img = back + wd.draw_stars(W, H, R, FOCAL, gain=0.45, t=t) + pts
    img = wd.soft_clip(wd.bloom(img, 0.35, 1.5))
    img = wd.through_veil(img, t, ev["join_gold"], film.VEILS["join_gold"], False, ramp=1.2, seed=2.0)
    return wd.through_veil(img, t, ev["join_magenta"], film.VEILS["join_magenta"], True, ramp=0.9, seed=3.0)
