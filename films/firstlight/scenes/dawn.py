"""dawn (50 - 63 s): highlights and bass.

Out of the core's light, high over the night side of a planet: towns below, a thin blue line of air on the limb.
The camera flies towards the day side. The air ahead warms from blue to orange, and at `sunrise` the sun's edge
clears the limb. Then daylight runs across the oceans and cloud tops towards the seat, and the sun grows until it
is the whole frame: the veil of join 5."""
import math

import numpy as np

import film
import world as wd

RC = 1.25                       # the camera's distance from the planet's centre (the planet's radius is 1)
FOCAL = 0.9
PITCH = math.radians(31.0)      # how far the camera looks down from its direction of flight
SUN_R = 0.022                   # the sun's radius in the sky, radians (a little larger than life)
PHI_RISE = math.asin(1.0 / RC)  # where on its orbit the camera first sees the sun's centre


def cam_at(t, ev):
    tau = t - ev["sunrise"]
    phi = PHI_RISE + math.radians(1.15 * tau + (0.62 * tau * tau if tau > 0 else 0.0))
    pos = RC * np.array([0.0, -math.cos(phi), math.sin(phi)])
    ahead = np.array([0.0, math.sin(phi), math.cos(phi)])
    out = pos / RC
    fwd = ahead * math.cos(PITCH) - out * math.sin(PITCH)
    up = out * math.cos(PITCH) + ahead * math.sin(PITCH)
    right = np.cross(fwd, up)
    roll = 0.10
    right, up = right * math.cos(roll) + up * math.sin(roll), up * math.cos(roll) - right * math.sin(roll)
    return pos, np.array([right, up, fwd])


def frame(ctx, f, W, H):
    t, ev = ctx.t(f), ctx.ev
    pos, R = cam_at(t, ev)
    out = np.zeros((H, W, 4), np.float32)
    wd.planet(wd.LAT, out, pos, R, FOCAL, SUN_R, 0.012 * t)
    img, sky = out[..., :3], out[..., 3:4]

    # how much of the sun is clear of the planet, and where it is on screen
    seen = float(wd.smooth(1.0 - 0.9 * SUN_R * RC, 1.0 + 1.1 * SUN_R * RC, RC * math.sin(math.atan2(pos[2], -pos[1]))))
    v = R @ np.array([0.0, 1.0, 0.0])
    sx, sy = FOCAL * v[0] / v[2], FOCAL * v[1] / v[2]
    flood = float(wd.smooth(ev["sun_flood"] - 1.0, ev["join_sun"], t))

    img = img + wd.draw_stars(W, H, R, FOCAL, gain=1.0 * (1.0 - 0.9 * seen), t=t) * sky
    px, py = wd.grid(W, H)
    if seen > 0.0:
        d2 = (px - sx) ** 2 + (py - sy) ** 2
        halo = (0.012 + 0.05 * flood) / (d2 + 0.012 + 0.05 * flood)
        img = img + (seen * (0.4 + 1.6 * flood) * halo)[..., None] * np.array([1.5, 1.15, 0.7], np.float32)
        wd.star_flare(img, px, py, sx, sy, 0.016 + 0.03 * flood, np.array([3.0, 2.5, 1.8]) * seen, spikes=6, turn=0.26)
    img = wd.soft_clip(wd.bloom(img, 0.45, 1.6))
    img = wd.through_veil(img, t, ev["join_core"], film.VEILS["join_core"], False, ramp=1.2, seed=4.0)
    return wd.through_veil(img, t, ev["join_sun"], film.VEILS["join_sun"], True, ramp=1.9, center=(sx, sy), seed=5.0)
