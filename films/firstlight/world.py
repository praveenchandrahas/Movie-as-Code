"""What First Light's scenes share: noise, waves, points of light, glow, stars, and the veils of the hidden joins.

Everything returns or works on H x W x 3 float32 pictures in scene-linear BT.709 light (1.0 = 100 nits). Lengths on
screen are given in units of the frame height, so a draft at any size shows the same picture."""
import math

import cv2
import numpy as np
from numba import njit, prange

cv2.setNumThreads(1)
LAT = np.random.default_rng(2026).random((64, 64, 64)).astype(np.float32)      # the lattice all the noise reads


# ------------------------------------------------------------------------------------------------ noise
@njit(fastmath=True, cache=True)
def vnoise(L, x, y, z):
    """Smooth value noise in 0..1, period 64."""
    xf = math.floor(x)
    yf = math.floor(y)
    zf = math.floor(z)
    fx = x - xf
    fy = y - yf
    fz = z - zf
    ux = fx * fx * fx * (fx * (fx * 6.0 - 15.0) + 10.0)
    uy = fy * fy * fy * (fy * (fy * 6.0 - 15.0) + 10.0)
    uz = fz * fz * fz * (fz * (fz * 6.0 - 15.0) + 10.0)
    x0 = int(xf) & 63
    y0 = int(yf) & 63
    z0 = int(zf) & 63
    x1 = (x0 + 1) & 63
    y1 = (y0 + 1) & 63
    z1 = (z0 + 1) & 63
    a = L[x0, y0, z0] + (L[x1, y0, z0] - L[x0, y0, z0]) * ux
    b = L[x0, y1, z0] + (L[x1, y1, z0] - L[x0, y1, z0]) * ux
    c = L[x0, y0, z1] + (L[x1, y0, z1] - L[x0, y0, z1]) * ux
    d = L[x0, y1, z1] + (L[x1, y1, z1] - L[x0, y1, z1]) * ux
    ab = a + (b - a) * uy
    cd = c + (d - c) * uy
    return ab + (cd - ab) * uz


@njit(fastmath=True, cache=True)
def fbm(L, x, y, z, octaves):
    """Fractal noise, roughly 0..1 with a mean near 0.5."""
    s = 0.0
    a = 0.5
    for _ in range(octaves):
        s += a * vnoise(L, x, y, z)
        x = x * 2.03 + 11.3
        y = y * 2.03 + 5.7
        z = z * 2.03 + 7.9
        a *= 0.5
    return s


# ------------------------------------------------------------------------------------------------ small helpers
def smooth(a, b, x):
    """Smoothstep from 0 at a to 1 at b (a may be above b for a falling edge)."""
    u = np.clip((np.asarray(x, np.float32) - a) / (b - a), 0.0, 1.0)
    return u * u * (3.0 - 2.0 * u)


def soft_clip(img, peak=10.0, knee=0.6):
    """Roll highlights off smoothly so nothing passes `peak` (10 = 1000 nits)."""
    k = knee * peak
    hi = k + (peak - k) * (1.0 - np.exp(-np.maximum(img - k, 0.0) / (peak - k)))
    return np.where(img > k, hi, img).astype(np.float32)


def grid(W, H):
    """Pixel centres in frame-height units: x right from the centre, y up from the centre."""
    xs = ((np.arange(W, dtype=np.float32) + 0.5) - W / 2) / H
    ys = (H / 2 - (np.arange(H, dtype=np.float32) + 0.5)) / H
    return np.meshgrid(xs, ys)


def spectrum(h):
    """A saturated colour wheel for h in 0..1 (0 red, 1/3 green, 2/3 blue), as an (..., 3) array, brightest 1."""
    h = np.asarray(h, np.float32)[..., None]
    c = 0.5 + 0.5 * np.cos(2 * np.pi * (h - np.array([0.0, 1 / 3, 2 / 3], np.float32)))
    return (c ** 1.6).astype(np.float32)


def bloom(img, amount=0.6, thresh=0.8, levels=6, sigma=1.6):
    """Glow around bright things: the light above `thresh`, blurred at several sizes and added back."""
    H, W = img.shape[:2]
    cur = np.clip(img - thresh, 0.0, 14.0)
    acc = np.zeros_like(img)
    for _ in range(levels):
        if min(cur.shape[:2]) < 8:
            break
        cur = cv2.pyrDown(cur)
        acc += cv2.resize(cv2.GaussianBlur(cur, (0, 0), sigma), (W, H), interpolation=cv2.INTER_CUBIC)
    return img + (amount / levels) * np.maximum(acc, 0.0)


def streak(img, amount=0.25, thresh=2.0, length=0.25):
    """A horizontal lens streak through the brightest things (length in frame heights)."""
    H, W = img.shape[:2]
    small = cv2.resize(np.clip(img - thresh, 0.0, 14.0), (W // 4, H // 4), interpolation=cv2.INTER_AREA)
    k = max(3, int(length * H / 4) | 1)
    small = cv2.blur(cv2.blur(small, (k, 1)), (k, 3))
    return img + amount * cv2.resize(small, (W, H), interpolation=cv2.INTER_CUBIC) * np.array([0.7, 0.85, 1.0], np.float32)


@njit(fastmath=True, cache=True)
def splat(buf, xs, ys, cr, cg, cb):
    """Add points of light at pixel positions (bilinear)."""
    H, W = buf.shape[0], buf.shape[1]
    for k in range(xs.shape[0]):
        x = xs[k]
        y = ys[k]
        if x < 0.0 or y < 0.0 or x >= W - 1.0 or y >= H - 1.0:
            continue
        i = int(x)
        j = int(y)
        fx = x - i
        fy = y - j
        w00 = (1.0 - fx) * (1.0 - fy)
        w10 = fx * (1.0 - fy)
        w01 = (1.0 - fx) * fy
        w11 = fx * fy
        buf[j, i, 0] += cr[k] * w00
        buf[j, i, 1] += cg[k] * w00
        buf[j, i, 2] += cb[k] * w00
        buf[j, i + 1, 0] += cr[k] * w10
        buf[j, i + 1, 1] += cg[k] * w10
        buf[j, i + 1, 2] += cb[k] * w10
        buf[j + 1, i, 0] += cr[k] * w01
        buf[j + 1, i, 1] += cg[k] * w01
        buf[j + 1, i, 2] += cb[k] * w01
        buf[j + 1, i + 1, 0] += cr[k] * w11
        buf[j + 1, i + 1, 1] += cg[k] * w11
        buf[j + 1, i + 1, 2] += cb[k] * w11


def glow_dot(img, gx, gy, x, y, radius, rgb):
    """Add a soft round light at (x, y) in the units of gx, gy."""
    d2 = (gx - x) ** 2 + (gy - y) ** 2
    img += (np.exp(-d2 / (radius * radius)) + 0.12 * radius * radius / (d2 + radius * radius))[..., None] * np.asarray(rgb, np.float32)


def star_flare(img, px, py, x, y, size, rgb, spikes=4, turn=0.0):
    """A bright star at (x, y) in frame-height units: a hot core, a wide halo and thin diffraction spikes."""
    dx, dy = px - x, py - y
    d2 = dx * dx + dy * dy
    v = np.exp(-d2 / (size * size)) * 6.0 + 0.9 * size * size / (d2 + 0.35 * size * size) * np.exp(-np.sqrt(d2) / (14.0 * size))
    for k in range(spikes // 2):
        a = turn + math.pi * k / (spikes // 2)
        u = dx * math.cos(a) + dy * math.sin(a)
        w = -dx * math.sin(a) + dy * math.cos(a)
        v += 1.1 * np.exp(-(w / (0.22 * size)) ** 2) * np.exp(-np.abs(u) / (7.0 * size))
    img += v[..., None] * np.asarray(rgb, np.float32)


# ------------------------------------------------------------------------------------------------ stars
def star_catalog(n=9000, seed=5):
    """Stars all over the sky: unit directions, colours, brightness (a few bright, many faint)."""
    rng = np.random.default_rng(seed)
    v = rng.standard_normal((n, 3))
    v /= np.linalg.norm(v, axis=1, keepdims=True)
    mag = (rng.pareto(1.6, n) + 0.15) * 0.35
    temp = rng.random(n)
    col = np.stack([0.75 + 0.35 * temp, 0.85 + 0.1 * np.sin(temp * 3), 1.15 - 0.45 * temp], 1)
    return v.astype(np.float32), (col * np.minimum(mag, 30.0)[:, None]).astype(np.float32), rng.random(n).astype(np.float32)


STARS = star_catalog()


def draw_stars(W, H, R, focal, gain=1.0, t=0.0, twinkle=0.25):
    """The star field seen by a camera with rows of R = (right, up, forward) and a focal length in frame heights."""
    dirs, col, ph = STARS
    v = dirs @ np.asarray(R, np.float32).T
    m = v[:, 2] > 0.05
    v, c, ph = v[m], col[m], ph[m]
    xs = W / 2 + focal * H * v[:, 0] / v[:, 2] - 0.5
    ys = H / 2 - focal * H * v[:, 1] / v[:, 2] - 0.5
    g = (gain * (H / 1080.0) ** 2 * (1.0 + twinkle * np.sin(t * (3.0 + 5.0 * ph) + 40.0 * ph)))[:, None]
    c = (c * g).astype(np.float32)
    buf = np.zeros((H, W, 3), np.float32)
    splat(buf, xs.astype(np.float32), ys.astype(np.float32), c[:, 0].copy(), c[:, 1].copy(), c[:, 2].copy())
    return cv2.GaussianBlur(buf, (0, 0), max(0.55, 0.75 * H / 1080.0)) * 6.0


# ------------------------------------------------------------------------------------------------ waves
@njit(parallel=True, fastmath=True, cache=True)
def ripple(gx, gy, foot, src, t, k0, disp, speed, decay, out):
    """Travelling circular waves from many sources, summed per colour so they interfere.

    gx, gy: where each pixel looks on the surface. foot: the size of a pixel there (waves finer than that fade out
    instead of shimmering). src rows: x, y, start time, amplitude, r, g, b, life (seconds a source emits; 0 = it never
    stops). Red, green and blue ride slightly different wavelengths (disp), so a wave is white where it starts and
    splits into colours as it travels. out[..., 0:3] is the summed wave, out[..., 3] the energy passing through."""
    H, W = gx.shape
    n = src.shape[0]
    edge = 0.5 * 6.2831853 / k0
    for j in prange(H):
        for i in range(W):
            x = gx[j, i]
            y = gy[j, i]
            ar = 0.0
            ag = 0.0
            ab = 0.0
            e = 0.0
            for s in range(n):
                dt = t - src[s, 2]
                if dt <= 0.0:
                    continue
                dx = x - src[s, 0]
                dy = y - src[s, 1]
                r = math.sqrt(dx * dx + dy * dy)
                R = speed * dt
                if r >= R:
                    continue
                env = (R - r) / edge
                if env < 1.0:
                    env = env * env * (3.0 - 2.0 * env)
                else:
                    env = 1.0
                life = src[s, 7]
                if life > 0.0:
                    tail = (R - r) / (speed * life)
                    if tail >= 1.0:
                        continue
                    env *= (1.0 - tail) * (1.0 - tail)
                env *= src[s, 3] / math.sqrt(1.0 + r * decay)
                ar += env * src[s, 4] * math.cos(k0 * (r - R))
                ag += env * src[s, 5] * math.cos(k0 * (r * (1.0 + disp) - R))
                ab += env * src[s, 6] * math.cos(k0 * (r * (1.0 + 2.0 * disp) - R))
                e += env * env
            q = k0 * foot[j, i]
            att = math.exp(-0.18 * q * q)
            out[j, i, 0] = ar * att
            out[j, i, 1] = ag * att
            out[j, i, 2] = ab * att
            out[j, i, 3] = e


def ground(W, H, cam_z, pitch, focal):
    """Where each pixel of a camera at height cam_z looks on the flat surface z = 0, in the camera's own ground axes
    (x right, y ahead). pitch is how far the camera looks down (radians); focal is in frame heights.
    Returns gx, gy, foot (the pixel's size on the surface), dist, and sky (True where the pixel is above the horizon),
    plus the ray's elevation (radians above the horizon, for the sky)."""
    px, py = grid(W, H)
    cp, sp = math.cos(pitch), math.sin(pitch)
    dy = focal * cp + py * sp                # ahead
    dz = -focal * sp + py * cp               # up
    dx = px
    n = np.sqrt(dx * dx + dy * dy + dz * dz)
    sky = dz >= -1e-4
    tt = cam_z / np.maximum(-dz, 1e-4)
    gx = dx * tt
    gy = dy * tt
    dist = tt * n
    foot = dist * dist / (cam_z * focal * H)
    elev = np.arcsin(np.clip(dz / n, -1, 1))
    return gx.astype(np.float32), gy.astype(np.float32), foot.astype(np.float32), dist.astype(np.float32), sky, elev.astype(np.float32)


# ------------------------------------------------------------------------------------------------ veils (hidden joins)
def veil(W, H, t, rgb, seed=0.0):
    """The full-frame light of a hidden join: one colour, breathing very slightly. Both scenes of a join call this
    with the same arguments, so at the join they are the same picture."""
    h, w = 27, 48
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    v = 1.0 + 0.05 * (np.sin(xx * 0.21 + t * 0.7 + seed) * np.cos(yy * 0.27 - t * 0.5 + 1.7 * seed)
                      + 0.5 * np.sin((xx + yy) * 0.13 + t * 0.9 + seed))
    return cv2.resize(v[..., None] * np.asarray(rgb, np.float32), (W, H), interpolation=cv2.INTER_CUBIC).astype(np.float32)


def through_veil(img, t, t_mid, rgb, leaving, ramp=1.3, center=(0.0, 0.0), seed=0.0):
    """Blend a scene into the veil of its join (leaving=True: fully veil from t_mid on) or out of it (leaving=False:
    fully veil until t_mid). The veil grows from, or shrinks back to, `center` (frame-height units from the middle)."""
    H, W = img.shape[:2]
    w = float(smooth(t_mid - ramp, t_mid, t)) if leaving else 1.0 - float(smooth(t_mid, t_mid + ramp, t))
    if w <= 0.0:
        return img
    V = veil(W, H, t, rgb, seed)
    if w >= 1.0:
        return V
    img = np.minimum(img, V * (1.0 + 12.0 * (1.0 - w) ** 2))       # the scene's own highlights settle to the veil's level
    px, py = grid(W, H)
    d = np.sqrt((px - center[0]) ** 2 + (py - center[1]) ** 2) / 1.1
    a = 1.3
    wp = np.clip(w * (1.0 + a) - a * d, 0.0, 1.0)
    wp = (wp * wp * (3.0 - 2.0 * wp))[..., None]
    return (img * (1.0 - wp) + V * wp).astype(np.float32)


# ------------------------------------------------------------------------------------------------ the swarm
@njit(fastmath=True, cache=True)
def swarm(bufs, a0, rr, zz, ph, member, cr, cg, cb, t, t0, period, lift, shrink, pour, pitch, focal_px, sub, dt_sub, gain):
    """Points of light circling the camera (at the origin, looking along +y), drawn with short trails.

    a0, rr, zz: each point's starting azimuth (radians, 0 ahead, positive to the right), radius and height.
    member: how much a point belongs to the swarm's head (1) or the scattered rest (0): the head lifts, the rest
    mostly stays. lift, shrink: the ascent. pour: 0..1, the whole swarm funnelling to the front and falling through
    the frame. pitch: how far the camera looks up (radians). bufs: three pictures (near, middle, far) that the caller
    blurs by different amounts."""
    H, W = bufs.shape[1], bufs.shape[2]
    n = a0.shape[0]
    cp = math.cos(pitch)
    sp = math.sin(pitch)
    for k in range(sub):
        tk = t - k * dt_sub
        wk = (1.0 - k / sub) ** 1.5 / sub * gain
        for i in range(n):
            om = 6.2831853 / period * (1.0 + 0.05 * (ph[i] - 0.5))
            az = a0[i] + om * (tk - t0)
            az = az - 6.2831853 * math.floor(az / 6.2831853 + 0.5)           # -pi .. pi
            m = member[i]
            r = rr[i] * (1.0 - shrink * m) + 0.25 * math.sin(1.7 * tk + 6.28 * ph[i]) + 0.3 * math.sin(3.0 * az - 2.2 * tk)
            z = zz[i] + 0.3 * math.sin(1.1 * tk + 17.0 * ph[i]) + 0.25 * math.cos(2.0 * az + 1.3 * tk) + lift * (0.25 + 0.75 * m)
            if pour > 0.0:
                pk = pour - 0.6 * k * dt_sub
                if pk < 0.0:
                    pk = 0.0
                az = az * (1.0 - 0.85 * pk)
                r = r * (1.0 - 0.72 * pk)
                z = z - 4.4 * pk * (0.7 + 0.6 * ph[i])
            x = r * math.sin(az)
            yw = r * math.cos(az)
            y = yw * cp + z * sp
            z = z * cp - yw * sp
            if y < 0.1:
                continue
            sx = W * 0.5 + focal_px * x / y - 0.5
            sy = H * 0.5 - focal_px * z / y - 0.5
            if sx < 0.0 or sy < 0.0 or sx >= W - 1.0 or sy >= H - 1.0:
                continue
            b = wk / (y * y + 0.12)
            layer = 0 if y < 0.9 else (1 if y < 2.2 else 2)
            ix = int(sx)
            iy = int(sy)
            fx = sx - ix
            fy = sy - iy
            for dj in range(2):
                wy = fy if dj == 1 else 1.0 - fy
                for di in range(2):
                    w = b * wy * (fx if di == 1 else 1.0 - fx)
                    bufs[layer, iy + dj, ix + di, 0] += cr[i] * w
                    bufs[layer, iy + dj, ix + di, 1] += cg[i] * w
                    bufs[layer, iy + dj, ix + di, 2] += cb[i] * w


# ------------------------------------------------------------------------------------------------ the nebula
@njit(parallel=True, fastmath=True, cache=True)
def nebula(L, out, cam, R, focal, steps, lights, core, seedf):
    """A flight through glowing gas: march each pixel's ray through a field of fractal noise, adding the light the
    gas gives off and losing the light it blocks. lights rows: x, y, z, r, g, b (stars inside the gas, which light
    it up). core: x, y, z, radius, strength of the bright core ahead. out[..., 0:3] is the picture, out[..., 3]
    how much of what is behind still shows."""
    h, w = out.shape[0], out.shape[1]
    nl = lights.shape[0]
    for j in prange(h):
        for i in range(w):
            px = (i + 0.5 - w * 0.5) / h
            py = (h * 0.5 - j - 0.5) / h
            dx = R[0, 0] * px + R[1, 0] * py + R[2, 0] * focal
            dy = R[0, 1] * px + R[1, 1] * py + R[2, 1] * focal
            dz = R[0, 2] * px + R[1, 2] * py + R[2, 2] * focal
            dn = 1.0 / math.sqrt(dx * dx + dy * dy + dz * dz)
            dx *= dn
            dy *= dn
            dz *= dn
            hsh = math.sin(i * 12.9898 + j * 78.233 + seedf) * 43758.5453
            hsh = hsh - math.floor(hsh)
            T = 1.0
            cr = 0.0
            cg = 0.0
            cb = 0.0
            s = 0.25
            ds = 0.14
            s += hsh * ds
            for _ in range(steps):
                x = cam[0] + dx * s
                y = cam[1] + dy * s
                z = cam[2] + dz * s
                cx = x - core[0]
                cy = y - core[1]
                cz = z - core[2]
                cglow = core[4] * math.exp(-(cx * cx + cy * cy + cz * cz) / (core[3] * core[3]))
                dens = fbm(L, x * 0.21, y * 0.21, z * 0.21, 3) - 0.555 + 0.4 * cglow
                if dens > -0.07:
                    wv = vnoise(L, x * 0.5 + 31.0, y * 0.5, z * 0.5)
                    rd = fbm(L, x * 0.83 + 2.0 * wv, y * 0.83, z * 0.83 + 2.0 * wv, 3) / 0.875
                    rd = 1.0 - abs(2.0 * rd - 1.0)                       # ridges: the gas gathers into filaments
                    dens += 0.20 * (rd - 0.72)
                if dens > 0.0:
                    dd = dens * 7.0
                    if dd > 1.0:
                        dd = 1.0
                    if s < 1.6:
                        dd *= (s - 0.25) / 1.35                           # no fog on the lens
                    dd *= 1.0 - s / 24.0                                  # and the far gas thins away to stars
                    a = 1.0 - math.exp(-dd * ds * 0.9)
                    u = vnoise(L, x * 0.09 + 5.0, y * 0.09 + 9.0, z * 0.09)
                    v = vnoise(L, x * 0.16 + 40.0, y * 0.16, z * 0.16 + 20.0)
                    # three gases: magenta hydrogen, teal oxygen, gold dust; and dark lanes where v is low
                    w1 = (u - 0.36) / 0.26                                # magenta gas below, teal gas above
                    if w1 < 0.0:
                        w1 = 0.0
                    if w1 > 1.0:
                        w1 = 1.0
                    w1 = w1 * w1 * (3.0 - 2.0 * w1)
                    er = 1.30 * (1.0 - w1) + 0.04 * w1
                    eg = 0.06 * (1.0 - w1) + 0.80 * w1
                    eb = 0.48 * (1.0 - w1) + 1.00 * w1
                    g2 = v - 0.55
                    if g2 > 0.0:
                        g2 = min(1.0, g2 * 2.6)
                        er = er * (1.0 - g2) + 1.5 * g2
                        eg = eg * (1.0 - g2) + 0.62 * g2
                        eb = eb * (1.0 - g2) + 0.08 * g2
                    lane = (v - 0.2) * 4.0
                    if lane < 0.08:
                        lane = 0.08
                    if lane > 1.0:
                        lane = 1.0
                    e0 = (0.24 + 2.1 * dd) * lane
                    er *= e0
                    eg *= e0
                    eb *= e0
                    for q in range(nl):
                        lx = x - lights[q, 0]
                        ly = y - lights[q, 1]
                        lz = z - lights[q, 2]
                        f = 1.0 / (lx * lx + ly * ly + lz * lz + 0.08)
                        er += lights[q, 3] * f
                        eg += lights[q, 4] * f
                        eb += lights[q, 5] * f
                    er += cglow * 3.6
                    eg += cglow * 2.8
                    eb += cglow * 1.6
                    cr += T * a * er
                    cg += T * a * eg
                    cb += T * a * eb
                    T *= 1.0 - a
                    if T < 0.02:
                        break
                s += ds
                if s > 23.5:
                    break
                ds = ds * 1.045 + 0.004
            out[j, i, 0] = cr
            out[j, i, 1] = cg
            out[j, i, 2] = cb
            out[j, i, 3] = T


# ------------------------------------------------------------------------------------------------ the planet
@njit(parallel=True, fastmath=True, cache=True)
def planet(L, out, cam, R, focal, sun_r, drift):
    """A planet of radius 1 at the origin, lit by a sun far along +y, seen from `cam`. out[..., 0:3] is the picture
    (ground, clouds, the air along the limb, the sun's disc); out[..., 3] is 1 where the pixel is open sky (so the
    caller can put stars there) and 0 on the planet."""
    H, W = out.shape[0], out.shape[1]
    cc = cam[0] * cam[0] + cam[1] * cam[1] + cam[2] * cam[2]
    cos_sun = math.cos(sun_r)
    for j in prange(H):
        for i in range(W):
            px = (i + 0.5 - W * 0.5) / H
            py = (H * 0.5 - j - 0.5) / H
            dx = R[0, 0] * px + R[1, 0] * py + R[2, 0] * focal
            dy = R[0, 1] * px + R[1, 1] * py + R[2, 1] * focal
            dz = R[0, 2] * px + R[1, 2] * py + R[2, 2] * focal
            dn = 1.0 / math.sqrt(dx * dx + dy * dy + dz * dz)
            dx *= dn
            dy *= dn
            dz *= dn
            b = cam[0] * dx + cam[1] * dy + cam[2] * dz
            disc = b * b - (cc - 1.0)
            if disc > 0.0 and b < 0.0:
                th = -b - math.sqrt(disc)
                nx = cam[0] + dx * th
                ny = cam[1] + dy * th
                nz = cam[2] + dz * th
                mu = ny
                day = (mu + 0.10) / 0.30
                if day < 0.0:
                    day = 0.0
                if day > 1.0:
                    day = 1.0
                day = day * day * (3.0 - 2.0 * day)
                warm = mu / 0.35
                if warm < 0.0:
                    warm = 0.0
                if warm > 1.0:
                    warm = 1.0
                land = fbm(L, nx * 2.6 + 7.0, ny * 2.6 + 3.0, nz * 2.6, 5)
                wv = vnoise(L, nx * 3.0 + 20.0, ny * 3.0, nz * 3.0)
                cl = fbm(L, nx * 5.0 + 1.6 * wv + drift, ny * 5.0 + 1.6 * wv, nz * 5.0, 5)
                cm = (cl - 0.47) / 0.17
                if cm < 0.0:
                    cm = 0.0
                if cm > 1.0:
                    cm = 1.0
                lm = (land - 0.50) / 0.03
                if lm < 0.0:
                    lm = 0.0
                if lm > 1.0:
                    lm = 1.0
                hgt = (land - 0.5) * 6.0
                if hgt > 1.0:
                    hgt = 1.0
                ar = 0.012 * (1.0 - lm) + (0.07 + 0.16 * hgt) * lm
                ag = 0.050 * (1.0 - lm) + (0.12 + 0.05 * hgt) * lm
                ab = 0.140 * (1.0 - lm) + (0.04 + 0.03 * hgt) * lm
                sr = 1.6 - 0.5 * warm
                sg = 0.55 + 0.65 * warm
                sb = 0.18 + 0.92 * warm
                lum = day * 2.6 * (0.25 + 0.75 * max(mu, 0.0) ** 0.5)
                # cloud tops stand high: they catch the sun before the ground does, and catch it red
                dc = (mu + 0.24) / 0.30
                if dc < 0.0:
                    dc = 0.0
                if dc > 1.0:
                    dc = 1.0
                dc = dc * dc * (3.0 - 2.0 * dc)
                wc = (mu + 0.12) / 0.4
                if wc < 0.0:
                    wc = 0.0
                if wc > 1.0:
                    wc = 1.0
                lc = dc * (1.2 + 2.6 * wc) * cm
                vr = ar * sr * lum * (1.0 - cm) + lc * (1.7 - 0.7 * wc)
                vg = ag * sg * lum * (1.0 - cm) + lc * (0.50 + 0.48 * wc)
                vb = ab * sb * lum * (1.0 - cm) + lc * (0.22 + 0.80 * wc)
                # the sun's glint on open water
                hx = -dx
                hy = 1.0 - dy
                hz = -dz
                hn = math.sqrt(hx * hx + hy * hy + hz * hz) + 1e-9
                sp = (nx * hx + ny * hy + nz * hz) / hn
                if sp > 0.0:
                    g = sp ** 140.0 * (1.0 - cm) * (1.0 - lm) * day * 22.0
                    vr += g * 1.2
                    vg += g * 0.9
                    vb += g * 0.55
                # towns on the night side
                if lm > 0.5:
                    tw = vnoise(L, nx * 190.0, ny * 190.0, nz * 190.0) * vnoise(L, nx * 12.0 + 3.0, ny * 12.0, nz * 12.0 + 8.0)
                    if tw > 0.30:
                        nite = (tw - 0.30) * 16.0 * (1.0 - day) * (1.0 - cm)
                        vr += 1.6 * nite
                        vg += 1.0 * nite
                        vb += 0.35 * nite
                # the air over the ground, thickest towards the limb
                rim = 1.0 + (dx * nx + dy * ny + dz * nz)
                rim = rim * rim * rim
                air = (mu + 0.22) / 0.4
                if air < 0.0:
                    air = 0.0
                if air > 1.0:
                    air = 1.0
                vr += rim * air * (0.14 + 0.40 * (1.0 - warm))
                vg += rim * air * (0.34 + 0.02 * (1.0 - warm))
                vb += rim * air * (0.80 - 0.45 * (1.0 - warm))
                nl = 0.010 + 0.05 * cm                                    # starlight on the night side's cloud tops
                vr += 0.35 * nl
                vg += 0.55 * nl
                vb += 1.00 * nl
                out[j, i, 0] = vr
                out[j, i, 1] = vg
                out[j, i, 2] = vb
                out[j, i, 3] = 0.0
            else:
                vr = 0.0
                vg = 0.0
                vb = 0.0
                if b < 0.0:
                    bimp = math.sqrt(max(cc - b * b, 1e-9))
                    h = bimp - 1.0
                    glow = 1.6 * math.exp(-h / 0.012) + 0.30 * math.exp(-h / 0.05)
                    mu = (cam[1] - dy * b) / bimp
                    lit = (mu + 0.42) / 0.5
                    if lit < 0.0:
                        lit = 0.0
                    if lit > 1.0:
                        lit = 1.0
                    lit = lit * lit * (3.0 - 2.0 * lit)
                    fwd = dy
                    if fwd < 0.0:
                        fwd = 0.0
                    f8 = fwd ** 10.0
                    low = math.exp(-h / 0.01)
                    vr = glow * lit * (0.16 + 2.8 * f8 * low + 0.5 * f8)
                    vg = glow * lit * (0.42 + 0.75 * f8 * low + 0.4 * f8)
                    vb = glow * lit * (1.00 + 0.10 * f8 * low + 0.3 * f8)
                if dy > cos_sun:
                    edge = (dy - cos_sun) / (1.0 - cos_sun)
                    lim = 0.55 + 0.45 * math.sqrt(edge)
                    if edge < 0.08:
                        lim *= edge / 0.08
                    vr += 90.0 * lim
                    vg += 78.0 * lim
                    vb += 60.0 * lim
                out[j, i, 0] = vr
                out[j, i, 1] = vg
                out[j, i, 2] = vb
                out[j, i, 3] = 1.0


# ------------------------------------------------------------------------------------------------ the tunnel of light
@njit(parallel=True, fastmath=True, cache=True)
def tunnel(L, out, dist, stretch, hue0, level):
    """The walls of the warp: streaks of coloured light rushing out from the vanishing point at the frame's centre."""
    H, W = out.shape[0], out.shape[1]
    for j in prange(H):
        for i in range(W):
            px = (i + 0.5 - W * 0.5) / H
            py = (H * 0.5 - j - 0.5) / H
            rho = math.sqrt(px * px + py * py) + 1e-4
            ux = px / rho
            uy = py / rho
            w = 0.5 / (rho + 0.03)
            n = fbm(L, ux * 5.5 + 20.0, uy * 5.5 + 20.0, (w + dist) * stretch, 3)
            m = fbm(L, ux * 13.0 + 7.0, uy * 13.0 + 3.0, (w + dist) * stretch * 1.7 + 9.0, 2)
            s = (n - 0.44) / 0.2
            if s < 0.0:
                s = 0.0
            if s > 1.0:
                s = 1.0
            f = (m - 0.33) / 0.2
            if f < 0.0:
                f = 0.0
            if f > 1.0:
                f = 1.0
            v = (s * s * 0.55 + f * f * f * 2.4) * level * min(1.0, rho * rho * 4.0 + 0.02)
            h = hue0 + 0.75 * n + 0.10 * w
            out[j, i, 0] = v * (0.5 + 0.5 * math.cos(6.2831853 * h)) ** 1.5
            out[j, i, 1] = v * (0.5 + 0.5 * math.cos(6.2831853 * (h - 0.3333))) ** 1.5
            out[j, i, 2] = v * (0.5 + 0.5 * math.cos(6.2831853 * (h - 0.6667))) ** 1.5


# ------------------------------------------------------------------------------------------------ lettering
_MASKS = {}


def text_mask(W, H, text, font_path, cap, y, tracking):
    """Letters as an H x W picture, 0..1. cap: the capitals' height; y: their middle (both in frame heights, y up
    from the frame's middle); tracking: extra space between letters, in ems. Drawn at twice the size and reduced."""
    key = (W, H, text, font_path, cap, y, tracking)
    if key not in _MASKS:
        from PIL import Image, ImageDraw, ImageFont
        S = 2
        size = cap * H * S / 0.729                          # DejaVu's capitals are 0.729 em tall
        font = ImageFont.truetype(font_path, int(round(size)))
        adv = [font.getlength(c) for c in text]
        total = sum(adv) + tracking * size * (len(text) - 1)
        im = Image.new("L", (W * S, H * S), 0)
        dr = ImageDraw.Draw(im)
        x = (W * S - total) / 2
        base = (0.5 - (y - cap / 2)) * H * S
        for c, a in zip(text, adv):
            dr.text((x, base), c, font=font, fill=255, anchor="ls")
            x += a + tracking * size
        _MASKS[key] = cv2.resize(np.asarray(im, np.float32) / 255.0, (W, H), interpolation=cv2.INTER_AREA)
    return _MASKS[key]


@njit(parallel=True, fastmath=True, cache=True)
def wisps(L, out, t):
    """Slow coloured gas across a sky, for a small picture the caller enlarges. out is h x w x 3."""
    h, w = out.shape[0], out.shape[1]
    for j in prange(h):
        for i in range(w):
            x = (i - w * 0.5) / h
            y = (h * 0.5 - j) / h
            wv = fbm(L, x * 1.3 + 4.0, y * 1.3, 0.05 * t, 3)
            n = fbm(L, x * 2.2 + 2.5 * wv, y * 3.4 + 2.5 * wv, 0.03 * t + 7.0, 4)
            v = (n - 0.42) / 0.3
            if v < 0.0:
                v = 0.0
            if v > 1.0:
                v = 1.0
            v = v * v
            u = (vnoise(L, x * 0.9 + 30.0, y * 0.9, 0.02 * t) - 0.38) / 0.24
            if u < 0.0:
                u = 0.0
            if u > 1.0:
                u = 1.0
            out[j, i, 0] = v * (1.25 * (1.0 - u) + 0.02 * u)
            out[j, i, 1] = v * (0.05 * (1.0 - u) + 0.70 * u)
            out[j, i, 2] = v * (0.60 * (1.0 - u) + 0.90 * u)
