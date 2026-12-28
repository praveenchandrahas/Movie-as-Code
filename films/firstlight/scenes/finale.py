"""finale (74 - 90 s): silence, then everything.

The white of join 6 falls inward (its edge splitting into colours) until it is one star on a black frame. The star
holds perfectly still for the 1.2 s of digital silence. At `detonate` a prismatic shockwave opens outward and,
behind it, the last world: the sea of light from `tide`, the gas from `nebula` in the sky, the first light on the
horizon. WAVEFRONT is written from its middle outward by a white-hot edge, and lies reflected in the moving water."""
import math

import cv2
import numpy as np

import film
import world as wd

FOCAL = 1.0
HZ = -0.15                                  # the horizon, frame heights below the middle
PITCH = -math.atan(-HZ / FOCAL)
CAM_Z = 0.5
LAMBDA = 0.30
K0 = 2 * math.pi / LAMBDA
WAVE = 2.0                                  # the speed of the waves on the last sea


def lettering(W, H, t, ev):
    """The three lines of the title as light, and how bright each is."""
    px, _ = wd.grid(W, H)
    out = np.zeros((H, W, 3), np.float32)
    tb = t - ev["brand_in"]
    if tb > 0:
        m = wd.text_mask(W, H, film.BRAND, film.FONT_BOLD, 0.105, 0.165, 0.22)
        reach = 1.55 * tb
        shown = wd.smooth(0.0, 0.10, reach - np.abs(px))
        split = int(round(0.012 * H * math.exp(-2.2 * tb)))
        rgb = np.stack([np.roll(m, split, 1), m, np.roll(m, -split, 1)], 2) * shown[..., None]
        _, py = wd.grid(W, H)
        shade = (0.85 + 1.6 * (py - 0.1125))[..., None]                         # a little brighter towards the top
        out += rgb * np.array([4.2, 3.8, 3.0], np.float32) * shade
        edge = np.exp(-((np.abs(px) - reach) / 0.035) ** 2) * (reach < 1.2)
        out += (m * edge * 9.0)[..., None]
        ts = t - ev["tag_in"]
        if 0 < ts < 1.8:                                                        # one glint crossing the letters
            out += (m * np.exp(-((px - (-0.95 + 1.2 * ts)) / 0.07) ** 2) * 5.0)[..., None]
    ts = t - ev["sub_in"]
    if ts > 0:
        m = wd.text_mask(W, H, film.SUBTITLE, film.FONT_REG, 0.0235, 0.032, 0.36)
        out += m[..., None] * np.array([1.7, 1.7, 1.85], np.float32) * float(wd.smooth(0.0, 1.0, ts))
    tg = t - ev["tag_in"]
    if tg > 0:
        m = wd.text_mask(W, H, film.TAGLINE, film.FONT_REG, 0.030, -0.052, 0.10)
        out += m[..., None] * np.array([2.6, 1.9, 0.8], np.float32) * float(wd.smooth(0.0, 1.2, tg))
    return out


def world_after(W, H, t, ev):
    """The last world: sky, first light, sea, title and its reflection."""
    td = ev["detonate"]
    px, py = wd.grid(W, H)
    gx, gy, foot, dist, sky, elev = wd.ground(W, H, CAM_Z, PITCH, FOCAL)
    rs = H / 1080.0

    # sky
    up = np.maximum(elev, 0.0)
    small = np.zeros((H // 4, W // 4, 3), np.float32)
    wd.wisps(wd.LAT, small, t)
    gas = cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC) * (1.0 * np.clip((up - 0.03) / 0.25, 0, 1))[..., None]
    gas = gas * (1.0 - 0.55 * np.exp(-((py - 0.12) / 0.15) ** 2))[..., None]          # thinner behind the lettering
    skyc = np.array([0.006, 0.008, 0.03], np.float32) + gas
    skyc = (skyc + np.exp(-up / 0.07)[..., None] * np.array([0.34, 0.14, 0.10], np.float32)
            + np.exp(-up / 0.016)[..., None] * np.array([1.0, 0.55, 0.22], np.float32))
    R = np.array([[1, 0, 0], [0, math.sin(PITCH), math.cos(PITCH)], [0, math.cos(PITCH), -math.sin(PITCH)]], np.float32)
    skyc = skyc + wd.draw_stars(W, H, R, FOCAL, gain=1.0, t=t) * np.clip(up / 0.1, 0, 1)[..., None]
    d2 = px * px + (py - HZ - 0.004) ** 2
    skyc = (skyc + np.exp(-d2 / 0.0011)[..., None] * np.array([12.0, 9.5, 5.5], np.float32)
            + (0.012 / (d2 + 0.012))[..., None] * np.array([1.3, 0.8, 0.32], np.float32))

    # sea
    rows = [(0.0, 7.0, td, 1.3, 1, 1, 1, 0.0), (-2.6, 5.0, -200.0, 0.55, 1, 1, 1, 0.0), (3.1, 8.0, -200.0, 0.55, 1, 1, 1, 0.0)]
    out = np.zeros((H, W, 4), np.float32)
    wd.ripple(gx, gy, foot, np.array(rows, np.float64), t, K0, 0.02, WAVE, 0.5, out)
    a, e = out[..., :3], out[..., 3:4]
    nrm = a / np.sqrt(e + 0.02)
    mean = nrm.mean(axis=2)
    near = np.exp(-dist / 14.0)[..., None]
    level = np.minimum(np.sqrt(e), 1.6)
    hue = 0.08 + 0.2 * np.tanh(nrm[..., 0] - nrm[..., 2]) + 0.01 * gy
    glint = (np.clip((mean - 0.55) / 1.1, 0.0, 1.0) ** 2.5)[..., None] * (0.4 + 0.6 * wd.spectrum(hue % 1.0))
    swell = 0.5 + 0.5 * np.tanh((0.6 * mean[..., None] + 0.4 * nrm) * 0.9)
    sea = np.array([0.030, 0.028, 0.055], np.float32) * (0.4 + 2.2 * swell ** 2) * (0.5 + level) + 7.0 * glint * level * near
    graze = np.clip(1.0 - CAM_Z / np.maximum(dist, CAM_Z), 0.0, 1.0)[..., None] ** 6
    sea = sea + graze ** 3 * np.array([1.5, 0.85, 0.40], np.float32) * 0.35
    road = np.exp(-(gx / (0.10 * gy + 0.3)) ** 2)[..., None]
    sea = sea * (1.0 + 1.6 * road * np.array([1.0, 0.75, 0.4], np.float32)) + road * near * np.array([0.5, 0.28, 0.08], np.float32)

    text = lettering(W, H, t, ev)
    # the title in the water: mirrored about the horizon, stretched, and moved by the waves
    cols, rws = np.meshgrid(np.arange(W, dtype=np.float32), np.arange(H, dtype=np.float32))
    mirror_py = HZ + (HZ - py) / 0.40
    mapy = (0.5 - mirror_py) * H - 0.5 + 9.0 * rs * mean
    mapx = cols + 7.0 * rs * mean
    refl = cv2.remap(cv2.GaussianBlur(text, (0, 0), 4.0 * rs), mapx.astype(np.float32), mapy.astype(np.float32), cv2.INTER_LINEAR,
                     borderMode=cv2.BORDER_CONSTANT)
    sea = sea + 0.30 * refl * np.clip(1.0 - (HZ - py) / 0.36, 0.0, 1.0)[..., None]

    img = np.where(sky[..., None], skyc, sea).astype(np.float32)
    glow = cv2.GaussianBlur(text, (0, 0), 0.010 * H) * 0.22 + cv2.GaussianBlur(text, (0, 0), 0.05 * H) * 0.16
    return img + text + glow * np.array([1.0, 0.85, 0.6], np.float32)


def frame(ctx, f, W, H):
    t, ev = ctx.t(f), ctx.ev
    px, py = wd.grid(W, H)
    rho = np.sqrt(px * px + py * py)
    td = ev["detonate"]
    s0, s1 = ev["silence"]
    star_col = np.array([3.0, 3.0, 3.3])

    if t < s0:
        # the implosion: the white disc shrinks to nothing; its edge splits red outside, blue inside
        u = float(wd.smooth(ev["implode"][0] - 0.15, s0 - 0.05, t))
        V = wd.veil(W, H, t, film.VEILS["join_white"], 6.0)
        if u <= 0.0:
            return V                                                    # still the veil of join 6, exactly
        r = 1.25 * (1.0 - u) ** 1.25
        V = V * (1.0 + 2.5 * u * u + 3.0 * u ** 6)                                         # the light gets denser as it is squeezed
        soft = 0.07 * r + 0.003
        disc = np.stack([wd.smooth(soft, 0.0, rho - r * k) for k in (1.05, 1.0, 0.95)], 2)
        img = V * disc
        if u > 0.0:
            rays = np.zeros((H, W, 3), np.float32)
            wd.tunnel(wd.LAT, rays, -6.0 * (t - ev["implode"][0]), 0.3, 0.6, 0.8)          # light falling inward
            img += rays * (np.exp(-np.maximum(rho - r, 0.0) / (0.12 + 0.3 * r)) * (rho > r * 0.95) * (1.0 - u) * u * 2.0)[..., None]
            wd.star_flare(img, px, py, 0.0, 0.0, 0.007, star_col * float(wd.smooth(0.55, 0.95, u)), spikes=4, turn=0.0)
        return wd.soft_clip(wd.bloom(img, 0.35, 3.0))

    if t < td:
        # the silence: one star, perfectly still
        img = np.zeros((H, W, 3), np.float32)
        wd.star_flare(img, px, py, 0.0, 0.0, 0.007, star_col, spikes=4, turn=0.0)
        return wd.soft_clip(wd.bloom(img, 0.5, 2.0))

    # the detonation and the last world
    tau = t - td
    shock = 2.5 * (1.0 - math.exp(-1.5 * tau))
    img = world_after(W, H, t, ev) * wd.smooth(0.10, 0.0, rho - shock)[..., None]
    if tau < 3.0:
        width = 0.02 + 0.05 * shock
        ring = np.stack([np.exp(-((rho - shock * k) / width) ** 2) for k in (1.06, 1.0, 0.94)], 2)
        img += ring * np.array([6.5, 5.8, 6.5], np.float32) * math.exp(-1.6 * tau)
        flash = np.exp(-rho * rho / (0.01 + 0.5 * tau) ** 2) * 5.5 * math.exp(-5.0 * tau)
        img += flash[..., None] * np.array([1.0, 0.97, 0.9], np.float32)
        if tau < 0.5:
            wd.star_flare(img, px, py, 0.0, 0.0, 0.007 + 0.05 * tau, star_col * (1.0 - 2.0 * tau), spikes=4, turn=0.0)
    return wd.soft_clip(wd.bloom(img, 0.3, 4.5))
