"""What Overdrive's scenes share: the five little renderers (silk, dive, lattice, marble, cathedral), colour,
glow, lettering, and the finishing step that holds every frame to the film's level of light.

Pictures are H x W x 3 float32, scene-linear BT.709 (1.0 = 100 nits). Lengths on screen are in frame heights."""
import math

import cv2
import numpy as np
from numba import njit, prange

cv2.setNumThreads(1)
LAT = np.random.default_rng(1128).random((64, 64, 64)).astype(np.float32)
LUMA = np.array([0.2126, 0.7152, 0.0722], np.float32)
TAU = 6.283185307179586


# ------------------------------------------------------------------------------------------------ fast maths
@njit(fastmath=True, cache=True, inline="always")
def fsin(x):
    """sin(x) to about three decimals, several times faster than the exact one (shapes do not need more)."""
    x = x * 0.15915494309189535
    x = x - math.floor(x + 0.5)
    y = x * (8.0 - 16.0 * abs(x))
    return y * (0.775 + 0.225 * abs(y))


@njit(fastmath=True, cache=True, inline="always")
def fcos(x):
    return fsin(x + 1.5707963267948966)


@njit(fastmath=True, cache=True, inline="always")
def pal(h):
    """A saturated colour wheel: h 0..1 goes red, yellow, green, cyan, blue, magenta and back."""
    r = 0.5 + 0.5 * fcos(TAU * h)
    g = 0.5 + 0.5 * fcos(TAU * (h - 0.3333333))
    b = 0.5 + 0.5 * fcos(TAU * (h - 0.6666667))
    return r * math.sqrt(r), g * math.sqrt(g), b * math.sqrt(b)


@njit(fastmath=True, cache=True)
def vnoise(L, x, y, z):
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
    s = 0.0
    a = 0.5
    for _ in range(octaves):
        s += a * vnoise(L, x, y, z)
        x = x * 2.03 + 11.3
        y = y * 2.03 + 5.7
        z = z * 1.31 + 7.9
        a *= 0.5
    return s


# ------------------------------------------------------------------------------------------------ small helpers
def grid(W, H):
    xs = ((np.arange(W, dtype=np.float32) + 0.5) - W / 2) / H
    ys = (H / 2 - (np.arange(H, dtype=np.float32) + 0.5)) / H
    return np.meshgrid(xs, ys)


def wheel(h):
    """pal() for arrays."""
    h = np.asarray(h, np.float32)[..., None]
    c = 0.5 + 0.5 * np.cos(TAU * (h - np.array([0.0, 1 / 3, 2 / 3], np.float32)))
    return (c ** 1.5).astype(np.float32)


def soft_clip(img, peak=10.0, knee=0.5):
    k = knee * peak
    hi = k + (peak - k) * (1.0 - np.exp(-np.maximum(img - k, 0.0) / (peak - k)))
    return np.where(img > k, hi, img).astype(np.float32)


def bloom(img, amount=0.5, thresh=1.2, levels=5, sigma=1.6):
    H, W = img.shape[:2]
    cur = np.clip(img - thresh, 0.0, 12.0)
    acc = np.zeros_like(img)
    for _ in range(levels):
        if min(cur.shape[:2]) < 8:
            break
        cur = cv2.pyrDown(cur)
        acc += cv2.resize(cv2.GaussianBlur(cur, (0, 0), sigma), (W, H), interpolation=cv2.INTER_CUBIC)
    return img + (amount / levels) * np.maximum(acc, 0.0)


def finish(img, level, sat=1.3, glow=0.5, glow_from=1.3, hold=0.85, punch=0.0):
    """The last step of every frame: richer colour, glow round the brightest things, and the frame's mean light
    pulled towards `level` (film.level), so the film is evenly bright and its cuts and pulses are not flashes.
    punch > 0 deepens what is darker than the frame's middle and lifts what is brighter, without changing colour."""
    img = np.maximum(np.asarray(img, np.float32), 0.0)
    y = (img @ LUMA)[..., None]
    img = np.maximum(y + (img - y) * sat, 0.0)
    if punch > 0.0:
        mid = float(np.exp(np.log(y + 1e-3).mean()))
        img = img * np.clip((y + 1e-3) / mid, 0.05, 6.0) ** punch
    img = bloom(img, glow, glow_from)
    m = float((img @ LUMA).mean()) + 1e-6
    return soft_clip(img * min(4.0, max(0.1, (level / m) ** hold)))


def enlarge(img, W, H):
    """A picture computed smaller, brought to the frame's size and crisped a little."""
    if img.shape[1] == W:
        return img
    big = cv2.resize(img, (W, H), interpolation=cv2.INTER_LANCZOS4)
    soft = cv2.GaussianBlur(big, (0, 0), 1.2)
    return np.maximum(big + 0.45 * (big - soft), 0.0)


# ------------------------------------------------------------------------------------------------ silk
@njit(fastmath=True, cache=True)
def silk(acc, n, a, b, c, d, R, focal_px, lut, sym, twist):
    """A strange attractor (Clifford's), drawn by following one point for n steps and counting where it lands.
    The plane it lives in is lifted into a third dimension so it can be turned (R, 3 x 3). sym: how many times the
    whole thing is repeated round the centre. acc[..., 0:3] sums each landing's colour, acc[..., 3] counts them."""
    H, W = acc.shape[0], acc.shape[1]
    cx = W * 0.5
    cy = H * 0.5
    x = 0.1
    y = 0.1
    cs = math.cos(TAU / sym)
    sn = math.sin(TAU / sym)
    nl = lut.shape[0] - 1
    for i in range(n + 50):
        xn = fsin(a * y) + c * fcos(a * x)
        yn = fsin(b * x) + d * fcos(b * y)
        k = int((0.5 + 0.25 * (x + yn) * 0.5) * nl)
        x = xn
        y = yn
        if i < 50:
            continue
        if k < 0:
            k = 0
        if k > nl:
            k = nl
        z = 0.9 * fsin(twist * x) * fcos(twist * y)
        u = R[0, 0] * x + R[0, 1] * y + R[0, 2] * z
        v = R[1, 0] * x + R[1, 1] * y + R[1, 2] * z
        w = R[2, 0] * x + R[2, 1] * y + R[2, 2] * z
        s = focal_px / (6.0 + w)
        px = u * s
        py = v * s
        for _ in range(sym):
            ix = int(cx + px)
            iy = int(cy - py)
            if ix >= 0 and iy >= 0 and ix < W and iy < H:
                acc[iy, ix, 0] += lut[k, 0]
                acc[iy, ix, 1] += lut[k, 1]
                acc[iy, ix, 2] += lut[k, 2]
                acc[iy, ix, 3] += 1.0
            px, py = px * cs - py * sn, px * sn + py * cs


def drift(base, phases, amp, u):
    """An attractor's four numbers, wandering a little round `base` as u goes on. Small changes can make an
    attractor collapse to a few dots; the phases used in this film were searched for paths along which none does."""
    a, b, c, d = base
    return (a + amp * math.sin(2.1 * u + phases[0]), b + amp * math.cos(1.7 * u + phases[1]),
            c + 0.8 * amp * math.sin(2.6 * u + phases[2]), d + 0.8 * amp * math.cos(2.3 * u + phases[3]))


def gradient(stops, n=512):
    """A colour table from a few (r, g, b) stops."""
    stops = np.asarray(stops, np.float32)
    x = np.linspace(0, len(stops) - 1, n)
    i = np.minimum(x.astype(int), len(stops) - 2)
    f = (x - i)[:, None]
    f = f * f * (3 - 2 * f)
    return (stops[i] * (1 - f) + stops[i + 1] * f).astype(np.float32)


def silk_light(acc, n, sym):
    """Counts to light: where the point lands often it is bright (on a log scale, so faint threads still show)."""
    H, W = acc.shape[:2]
    acc = cv2.GaussianBlur(acc, (0, 0), max(0.6, 0.75 * H / 1080.0))
    cnt = acc[..., 3]
    ref = n * sym / float(W * H)
    dens = np.log1p(cnt / ref * 2.0) / math.log1p(120.0)
    col = acc[..., :3] / np.maximum(cnt, 1e-3)[..., None]
    grey = (col @ LUMA)[..., None]
    col = np.maximum(grey + (col - grey) * 2.4, 0.0)                 # threads keep their colour where they cross
    return col * (dens ** 1.25)[..., None] * 1.9 + (np.clip(dens - 0.85, 0.0, 2.0) ** 2 * 5.0)[..., None], dens


# ------------------------------------------------------------------------------------------------ dive
@njit(parallel=True, fastmath=True, cache=True)
def dive(out, lut, cx, cy, width, rot, iters, phase, bands):
    """The Mandelbrot set round the point (cx, cy), the frame `width` tall in the set's own units. Colour comes from
    how long each point takes to escape, read on a log scale so the bands stay the same size however deep the dive
    goes, and slides with `phase`. Points that never escape are coloured by how close their orbit came to the
    origin, so the set's inside is not black. Two samples a pixel."""
    H, W = out.shape[0], out.shape[1]
    cr0 = math.cos(rot)
    sr0 = math.sin(rot)
    nl = lut.shape[0] - 1
    for j in prange(H):
        for i in range(W):
            r_ = 0.0
            g_ = 0.0
            b_ = 0.0
            for sa in range(2):
                off = 0.25 + 0.5 * sa
                px = ((i + off) - W * 0.5) / H * width
                py = (H * 0.5 - (j + 1.0 - off)) / H * width
                x0 = cx + px * cr0 - py * sr0
                y0 = cy + px * sr0 + py * cr0
                zr = 0.0
                zi = 0.0
                m2 = 0.0
                trap = 1e9
                n = 0
                q = (x0 - 0.25) * (x0 - 0.25) + y0 * y0
                inside = q * (q + (x0 - 0.25)) < 0.25 * y0 * y0 or (x0 + 1.0) * (x0 + 1.0) + y0 * y0 < 0.0625
                if inside:
                    trap = q
                else:
                    for n in range(iters):                                # noqa: B007 (n is read after the loop)
                        zr2 = zr * zr
                        zi2 = zi * zi
                        m2 = zr2 + zi2
                        if m2 > 256.0:
                            break
                        zi = 2.0 * zr * zi + y0
                        zr = zr2 - zi2 + x0
                        if n > 0 and m2 < trap:
                            trap = m2
                if inside or m2 <= 256.0:
                    v = phase * 0.5 + 0.055 * math.log(trap + 1e-10)
                    v = v - math.floor(v)
                    k = int(v * nl)
                    r_ += 0.7 * lut[k, 0]
                    g_ += 0.7 * lut[k, 1]
                    b_ += 0.7 * lut[k, 2]
                else:
                    sm = n + 1.0 - math.log(0.5 * math.log(m2)) * 1.4426950408889634
                    v = bands * math.log(sm + 4.0) + phase
                    v = v - math.floor(v)
                    f = v * nl
                    k = int(f)
                    f -= k
                    k2 = k + 1 if k < nl else 0
                    hot = float(n) / iters                                # points that nearly stayed: the set's glowing edge
                    hot = 3.0 * hot * hot * hot
                    r_ += lut[k, 0] * (1.0 - f) + lut[k2, 0] * f + hot
                    g_ += lut[k, 1] * (1.0 - f) + lut[k2, 1] * f + hot * 0.85
                    b_ += lut[k, 2] * (1.0 - f) + lut[k2, 2] * f + hot * 0.55
            out[j, i, 0] = 0.5 * r_
            out[j, i, 1] = 0.5 * g_
            out[j, i, 2] = 0.5 * b_


# ------------------------------------------------------------------------------------------------ lattice
@njit(fastmath=True, cache=True, inline="always")
def lat_field(x, y, z, s, k):
    """A triply periodic surface: the gyroid (k = 0) melting into Schwarz's P surface (k = 1)."""
    X = x * s
    Y = y * s
    Z = z * s
    sx = math.sin(X)                 # exact here: the fast sine's small kinks show as rings on smooth surfaces
    cx = math.cos(X)
    sy = math.sin(Y)
    cy = math.cos(Y)
    sz = math.sin(Z)
    cz = math.cos(Z)
    return (sx * cy + sy * cz + sz * cx) * (1.0 - k) + (cx + cy + cz) * k


@njit(fastmath=True, cache=True, inline="always")
def lat_axis(z):
    """Where the tunnel's middle is at depth z."""
    return 0.9 * fsin(z * 0.31), 0.7 * fsin(z * 0.23 + 1.3)


@njit(fastmath=True, cache=True, inline="always")
def lat_sdf(x, y, z, s, k, th, rt):
    """Distance to the solid side of the surface: everything where the field is above th, which for the P surface
    is a lattice of round nodes joined by struts. A tunnel of radius rt can be cut through it (rt > 0).
    Also says whether the nearest thing is the tunnel's cut wall (1) or the lattice's own skin (0)."""
    d = (th - lat_field(x, y, z, s, k)) / (s * 1.75)
    ax, ay = lat_axis(z)
    hole = rt - math.sqrt((x - ax) * (x - ax) + (y - ay) * (y - ay))
    if hole > d:
        return hole, 1.0
    return d, 0.0


@njit(parallel=True, fastmath=True, cache=True)
def lattice(out, cam, R, focal, s, k, th, rt, hue0, fog, pulse, rings, tmax, steps):
    """Fly down the tunnel: march each pixel's ray to the first surface, light it, and lose it in bright haze with
    distance. Rings of light run along the surface (rings is their phase) and flare with pulse (0..1); where a
    tunnel is cut (rt > 0) its walls show the surface's inside as glowing contour lines."""
    H, W = out.shape[0], out.shape[1]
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
            t = 0.03
            hit = False
            cut = 0.0
            near = 0.0
            for _ in range(steps):
                d, c = lat_sdf(cam[0] + dx * t, cam[1] + dy * t, cam[2] + dz * t, s, k, th, rt)
                if d < 0.0012 * (1.0 + 3.0 * t):
                    hit = True
                    cut = c
                    break
                near += 1.0 / (1.0 + d * d * 900.0)
                t += d * 0.9
                if t > tmax:
                    break
            x = cam[0] + dx * t
            y = cam[1] + dy * t
            z = cam[2] + dz * t
            r = fog[0]
            g = fog[1]
            b = fog[2]
            if hit:
                e = 0.002 * (1.0 + t)
                a1, _c = lat_sdf(x + e, y - e, z - e, s, k, th, rt)
                a2, _c = lat_sdf(x - e, y - e, z + e, s, k, th, rt)
                a3, _c = lat_sdf(x - e, y + e, z - e, s, k, th, rt)
                a4, _c = lat_sdf(x + e, y + e, z + e, s, k, th, rt)
                nx = a1 - a2 - a3 + a4
                ny = -a1 - a2 + a3 + a4
                nz = -a1 + a2 - a3 + a4
                nn = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
                nx *= nn
                ny *= nn
                nz *= nn
                f = lat_field(x, y, z, s, k)
                hue = hue0 + 0.10 * fsin(x * s * 0.45 + y * s * 0.33 + 0.6 * z) + 0.06 * fsin(0.35 * z)
                cr_, cg_, cb_ = pal(hue)
                facing = -(nx * dx + ny * dy + nz * dz)
                if facing < 0.0:
                    facing = 0.0
                sun = nx * 0.35 + ny * 0.75 + nz * -0.55
                if sun < 0.0:
                    sun = 0.0
                o1, _c = lat_sdf(x + nx * 0.07, y + ny * 0.07, z + nz * 0.07, s, k, th, rt)
                ao = 0.45 + 0.55 * min(1.0, max(0.0, o1 / 0.07))
                rim = (1.0 - facing) ** 3
                rr, rg, rb = pal(hue + 0.45)
                if cut > 0.5:
                    w = fsin(f / th * 7.85)
                    line = (1.0 - abs(w)) ** 10
                    l2 = (1.0 - abs(fsin(f / th * 1.5708))) ** 3
                    glow = line * (1.6 + 5.0 * pulse) + 0.5 * l2
                    lit = 0.06 + 0.4 * facing
                    r = cr_ * lit * ao + (0.55 * rr + 0.45) * glow
                    g = cg_ * lit * ao + (0.55 * rg + 0.45) * glow
                    b = cb_ * lit * ao + (0.55 * rb + 0.45) * glow
                else:
                    lit = (0.03 + 0.55 * facing * facing + 1.0 * sun) * ao * ao
                    ring = (1.0 - abs(fsin(z * s * 1.0 - rings))) ** 44 * (1.2 + 5.0 * pulse) * ao
                    rim += ring * 2.6
                    hx = 0.35 - dx
                    hy = 0.75 - dy
                    hz = -0.55 - dz
                    hn = 1.0 / math.sqrt(hx * hx + hy * hy + hz * hz)
                    sp = (nx * hx + ny * hy + nz * hz) * hn
                    if sp < 0.0:
                        sp = 0.0
                    sp = sp ** 90.0 * 1.8 * ao
                    r = cr_ * lit + rr * rim * 0.45 * ao + sp
                    g = cg_ * lit + rg * rim * 0.45 * ao + sp
                    b = cb_ * lit + rb * rim * 0.45 * ao + sp
            fk = 1.0 - math.exp(-t * t * 0.02)
            gl = near * 0.002
            close = min(1.0, t / 0.7)                               # nothing big and bright right against the lens
            close = 0.35 + 0.65 * close * close
            out[j, i, 0] = r * close * (1.0 - fk) + fog[0] * fk + gl * fog[0]
            out[j, i, 1] = g * close * (1.0 - fk) + fog[1] * fk + gl * fog[1]
            out[j, i, 2] = b * close * (1.0 - fk) + fog[2] * fk + gl * fog[2]


# ------------------------------------------------------------------------------------------------ marble
@njit(parallel=True, fastmath=True, cache=True)
def marble(L, out, lut, t, zoom, rot, sym, hue0, warp, veins):
    """Ink in water: noise pushed around by noise pushed around by noise, folded into a kaleidoscope, with thin
    bright veins where the pattern's bands meet."""
    H, W = out.shape[0], out.shape[1]
    seg = TAU / sym
    for j in prange(H):
        for i in range(W):
            px = (i + 0.5 - W * 0.5) / H / zoom
            py = (H * 0.5 - j - 0.5) / H / zoom
            rad = math.sqrt(px * px + py * py)
            ang = math.atan2(py, px) + rot
            if sym > 1:
                ang = ang - seg * math.floor(ang / seg)
                ang = abs(ang - 0.5 * seg)
            x = rad * math.cos(ang) * 2.2 + 3.0
            y = rad * math.sin(ang) * 2.2 + 7.0
            q1 = fbm(L, x, y, 0.11 * t, 4)
            q2 = fbm(L, x + 5.2, y + 1.3, 0.11 * t + 2.0, 4)
            r1 = fbm(L, x + warp * q1 + 1.7, y + warp * q2 + 9.2, 0.13 * t, 4)
            r2 = fbm(L, x + warp * q1 + 8.3, y + warp * q2 + 2.8, 0.13 * t + 4.0, 4)
            f = fbm(L, x + warp * r1, y + warp * r2, 0.07 * t, 5)
            hue = hue0 + 1.6 * f + 0.6 * r1
            hue = hue - math.floor(hue)
            kk = int(hue * (lut.shape[0] - 1))
            cr_ = lut[kk, 0]
            cg_ = lut[kk, 1]
            cb_ = lut[kk, 2]
            body = 0.12 + 2.3 * r2 * r2 + 0.5 * q1
            band = f * veins
            band = band - math.floor(band)
            v = 1.0 - abs(2.0 * band - 1.0)
            vein = v ** 26 * (0.5 + 2.2 * q2)
            out[j, i, 0] = cr_ * body + vein * 3.2
            out[j, i, 1] = cg_ * body + vein * 2.3
            out[j, i, 2] = cb_ * body + vein * 0.9


# ------------------------------------------------------------------------------------------------ cathedral
@njit(fastmath=True, cache=True, inline="always")
def kifs_sdf(x, y, z, c1, s1, iters, rt):
    """An endless square column of Menger sponge along z, each fold given a small turn (c1, s1 = its cosine and
    sine) so the stone grows arches. A tunnel of radius rt is kept clear down the middle. Returns the distance, how
    close the folded point came to the centre (for colour), and whether the tunnel wall was nearest."""
    x0 = x
    y0 = y
    z = z - 2.0 * math.floor(z * 0.5 + 0.5)
    trap = 1e9
    sc = 1.0
    for _ in range(iters):
        x = abs(x)
        y = abs(y)
        z = abs(z)
        if x < y:
            x, y = y, x
        if x < z:
            x, z = z, x
        if y < z:
            y, z = z, y
        x, y = c1 * x - s1 * y, s1 * x + c1 * y
        x = 3.0 * x - 2.0
        y = 3.0 * y - 2.0
        z = 3.0 * z - 2.0
        if z < -1.0:
            z += 2.0
        sc *= 3.0
        r2 = x * x + y * y + z * z
        if r2 < trap:
            trap = r2
    dx = abs(x) - 1.0
    dy = abs(y) - 1.0
    dz = abs(z) - 1.0
    ox = max(dx, 0.0)
    oy = max(dy, 0.0)
    oz = max(dz, 0.0)
    d = (math.sqrt(ox * ox + oy * oy + oz * oz) + min(max(dx, max(dy, dz)), 0.0)) / sc
    hole = rt - math.sqrt(x0 * x0 + y0 * y0)
    if hole > d:
        return hole, trap, 1.0
    return d, trap, 0.0


@njit(parallel=True, fastmath=True, cache=True)
def cathedral(out, cam, R, focal, c1, s1, iters, rt, hue0, fog, pulse, tmax, steps):
    """Fly down the corridor. Stone coloured by its own folding, lit from ahead and from the side, edges picked out
    in light, everything dissolving into bright haze with distance."""
    H, W = out.shape[0], out.shape[1]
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
            t = 0.01
            hit = False
            trap = 1.0
            near = 0.0
            cnt = 0
            for cnt in range(steps):                         # noqa: B007 (cnt is read after the loop)
                d, tr, _c = kifs_sdf(cam[0] + dx * t, cam[1] + dy * t, cam[2] + dz * t, c1, s1, iters, rt)
                if d < 0.0014 * (0.15 + t):                      # about a pixel wide: finer detail would only shimmer
                    hit = True
                    trap = tr
                    break
                near += 1.0 / (1.0 + d * d * 4000.0)
                t += d * 0.92
                if t > tmax:
                    break
            r = fog[0]
            g = fog[1]
            b = fog[2]
            if hit:
                x = cam[0] + dx * t
                y = cam[1] + dy * t
                z = cam[2] + dz * t
                e = 0.0015 * (0.2 + t)
                a1, _t, _c = kifs_sdf(x + e, y - e, z - e, c1, s1, iters, rt)
                a2, _t, _c = kifs_sdf(x - e, y - e, z + e, c1, s1, iters, rt)
                a3, _t, _c = kifs_sdf(x - e, y + e, z - e, c1, s1, iters, rt)
                a4, _t, _c = kifs_sdf(x + e, y + e, z + e, c1, s1, iters, rt)
                nx = a1 - a2 - a3 + a4
                ny = -a1 - a2 + a3 + a4
                nz = -a1 + a2 - a3 + a4
                nn = 1.0 / math.sqrt(nx * nx + ny * ny + nz * nz + 1e-14)
                nx *= nn
                ny *= nn
                nz *= nn
                hue = hue0 + 0.035 * math.sqrt(trap) + 0.03 * abs(ny) - 0.03 * abs(nx)
                cr_, cg_, cb_ = pal(hue)
                facing = -(nx * dx + ny * dy + nz * dz)
                if facing < 0.0:
                    facing = 0.0
                sun = nx * 0.55 + ny * 0.65 + nz * 0.45
                if sun < 0.0:
                    sun = 0.0
                o1, _t, _c = kifs_sdf(x + nx * 0.02, y + ny * 0.02, z + nz * 0.02, c1, s1, iters, rt)
                o2, _t, _c = kifs_sdf(x + nx * 0.07, y + ny * 0.07, z + nz * 0.07, c1, s1, iters, rt)
                ao = 0.25 + 0.75 * min(1.0, max(0.0, 0.5 * o1 / 0.02 + 0.5 * o2 / 0.07))
                if sun > 0.0:                                      # is the side light blocked on its way here?
                    st = 0.012
                    sh = 1.0
                    for _k in range(34):
                        sd, _t, _c = kifs_sdf(x + nx * 0.004 + 0.55 * st, y + ny * 0.004 + 0.65 * st, z + nz * 0.004 + 0.45 * st,
                                              c1, s1, iters, -1.0)
                        if sd < 0.0006:
                            sh = 0.0
                            break
                        pen = 9.0 * sd / st
                        if pen < sh:
                            sh = pen
                        st += sd
                        if st > 1.6:
                            break
                    sun *= sh
                wear = 1.0 - float(cnt) / steps                    # rays that crawled along an edge: light the edge
                edge = (1.0 - wear) ** 2
                rr, rg, rb = pal(hue + 0.5)
                lit = (0.02 + 0.85 * facing * facing / (1.0 + 0.25 * t * t) + 1.8 * sun) * ao * ao
                glow = edge * (1.4 + 4.0 * pulse)
                shade = (0.02 + 0.14 * (1.0 - facing)) * ao
                r = (0.8 * cr_ + 0.2) * lit + fog[0] * shade + rr * glow + 0.25 * glow
                g = (0.8 * cg_ + 0.18) * lit + fog[1] * shade + rg * glow + 0.22 * glow
                b = (0.8 * cb_ + 0.15) * lit + fog[2] * shade + rb * glow + 0.18 * glow
            fk = 1.0 - math.exp(-t * t * 0.03)
            gl = near * 0.0006
            out[j, i, 0] = r * (1.0 - fk) + fog[0] * fk + gl * fog[0]
            out[j, i, 1] = g * (1.0 - fk) + fog[1] * fk + gl * fog[1]
            out[j, i, 2] = b * (1.0 - fk) + fog[2] * fk + gl * fog[2]


def look(pos, target, roll=0.0):
    """Camera rows (right, up, forward) looking from pos to target, rolled about the view."""
    f = np.asarray(target, float) - np.asarray(pos, float)
    f /= np.linalg.norm(f)
    r = np.cross(f, np.array([0.0, 1.0, 0.0]))
    r /= np.linalg.norm(r)
    u = np.cross(r, f)
    c, s = math.cos(roll), math.sin(roll)
    return np.array([r * c + u * s, u * c - r * s, f])


def turn(yaw, pitch, spin):
    """A rotation: spin about the view, then pitch, then yaw."""
    cy, sy, cp, sp, cs, ss = math.cos(yaw), math.sin(yaw), math.cos(pitch), math.sin(pitch), math.cos(spin), math.sin(spin)
    rz = np.array([[cs, -ss, 0], [ss, cs, 0], [0, 0, 1.0]])
    rx = np.array([[1.0, 0, 0], [0, cp, -sp], [0, sp, cp]])
    ry = np.array([[cy, 0, sy], [0, 1.0, 0], [-sy, 0, cy]])
    return ry @ rx @ rz


# ------------------------------------------------------------------------------------------------ lettering
_MASKS = {}


def text_mask(W, H, text, font_path, cap, y, tracking):
    """Letters as an H x W picture, 0..1. cap: the capitals' height; y: their middle (frame heights, up from the
    frame's middle); tracking: extra space between letters, in ems. Drawn at twice the size and reduced."""
    key = (W, H, text, font_path, cap, y, tracking)
    if key not in _MASKS:
        from PIL import Image, ImageDraw, ImageFont
        S = 2
        size = cap * H * S / 0.729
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
