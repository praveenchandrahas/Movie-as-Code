"""spark (0 - 11 s): the speaker roll call.

The frame is the room seen from above: the seat is the centre, the screen wall is up. A point of light at the seat
sends out the first ring. Then each speaker, where it really stands around the seat, answers with one packet of
waves in its own colour, and the seat flashes that colour when the packet arrives. The subwoofer heaves the whole
surface. Last, every speaker sounds at once and the frame fills with interference: the turquoise veil of join 1."""
import math

import numpy as np

import film
import world as wd

SPAN = 2.1                      # the frame's height in map units
K0 = 2 * math.pi / 0.05         # ripple wavelength: 0.05 map units (26 pixels at 1080p)
SPREAD = 1.6                    # how far the speaker map is stretched over the frame


def where(name):
    x, y = film.speaker_map(name)
    return SPREAD * x, SPREAD * y


def frame(ctx, f, W, H):
    t, ev = ctx.t(f), ctx.ev
    px, py = wd.grid(W, H)
    gx, gy = px * SPAN, py * SPAN
    foot = np.full((H, W), SPAN / H, np.float32)
    v = film.RIPPLE_SPEED
    ch = ev["chorus"]

    rows = [(0.0, 0.0, ev["first_light"], 1.35, 1.0, 1.0, 1.0, 0.7)]
    for k, (name, tk) in enumerate(zip(film.ROLL_CALL, ev["roll_call"])):
        x, y = where(name)
        r, g, b = film.SPEAKER_TINT[name]
        rows.append((x, y, tk, 1.3, r, g, b, 0.8))
        rows.append((x, y, ch + 0.05 * k, 0.62, r, g, b, 0.0))          # the chorus: it never stops
    rows.append((0.0, 0.0, ch, 0.62, 1.0, 1.0, 1.0, 0.0))
    src = np.array([r for r in rows if t > r[2]] or [rows[0]], np.float64)

    out = np.zeros((H, W, 4), np.float32)
    wd.ripple(gx, gy, foot, src, t, K0, 0.035, v, 1.5, out)
    a, e = out[..., :3], out[..., 3]
    img = 5.0 * np.maximum(a, 0.0) ** 2.2
    img += e[..., None] * np.array([0.03, 0.09, 0.16], np.float32)             # the water the waves pass through
    still = 1.0 + 0.35 * np.sin(gx * 2.3 + 0.4 * t) * np.sin(gy * 2.9 - 0.3 * t)
    img += (still * float(wd.smooth(0.0, 3.0, t)))[..., None] * np.array([0.002, 0.005, 0.013], np.float32)

    # the subwoofer: two broad slow rings from the seat that lift everything
    ts = t - ev["sub_wake"]
    if ts > 0:
        r = np.sqrt(gx * gx + gy * gy)
        for lag, amp in ((0.0, 1.0), (0.42, 0.55)):
            if ts > lag:
                R = 1.7 * (ts - lag)
                band = np.exp(-((r - R) / 0.13) ** 2) * amp * math.exp(-0.6 * (ts - lag))
                img += band[..., None] * np.array([1.7, 0.5, 0.12], np.float32)

    # the speakers themselves: a flash when called, then a steady coloured light
    for name, tk in zip(film.ROLL_CALL, ev["roll_call"]):
        if t > tk:
            x, y = where(name)
            level = 0.9 + 9.0 * math.exp(-3.0 * (t - tk)) + (2.5 * float(wd.smooth(ch, ch + 0.5, t)))
            wd.glow_dot(img, gx, gy, x, y, 0.016, np.array(film.SPEAKER_TINT[name]) * level)

    # the seat: a white point that takes each speaker's colour as its wave arrives
    seat = np.array([1.0, 1.0, 1.0]) * (1.6 * float(wd.smooth(0.3, 1.2, t)) + 10.0 * math.exp(-2.2 * max(t - ev["first_light"], 0.0))
                                        * (t > ev["first_light"]))
    for name, tk in zip(film.ROLL_CALL, ev["roll_call"]):
        arrive = tk + math.hypot(*where(name)) / v
        if t > arrive:
            seat = seat + np.array(film.SPEAKER_TINT[name]) * 7.0 * math.exp(-3.5 * (t - arrive))
    wd.glow_dot(img, gx, gy, 0.0, 0.0, 0.013 + 0.004 * math.sin(2.2 * t), seat)

    img = wd.soft_clip(wd.bloom(img, 0.8, 1.0))
    return wd.through_veil(img, t, ev["join_caustic"], film.VEILS["join_caustic"], True, ramp=1.0, seed=1.0)
