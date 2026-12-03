"""Checks the assembly runs on every frame. Each one exists because a film made with this method needed it."""
import numpy as np

LUMA709 = np.array([0.2126, 0.7152, 0.0722], np.float32)
HDR10_CEILING = 10000.0      # the most PQ can carry; a rendered sun disc can be 300,000 nits and fake a flash


def luminance(nits):
    return np.minimum(nits, HDR10_CEILING) @ LUMA709


def flash_count(lum, fps, delta=20.0, dark=160.0):
    """Harding-style general-flash count: a flash is a pair of opposing changes of at least `delta` nits where the
    darker state is below `dark` nits. Returns the most flashes in any one second of this luminance series.
    More than 3 per second fails the common broadcast guideline (Ofcom / ITU-R BT.1702 style)."""
    lum = np.asarray(lum, float)
    ext = [0]
    for i in range(1, len(lum)):
        a, b = lum[ext[-1]], lum[i]
        if abs(b - a) >= delta and min(a, b) < dark:
            ext.append(i)
    tr = np.array(ext[1:])
    best = 0
    for i in range(len(lum)):
        best = max(best, int(((tr >= i) & (tr < i + fps)).sum()))
    return best / 2.0


def quarters(y):
    h, w = y.shape
    return [float(q.mean()) for q in (y[:h // 2, :w // 2], y[:h // 2, w // 2:], y[h // 2:, :w // 2], y[h // 2:, w // 2:])]


def seam(a, b):
    """How visible a hidden join would be at this frame, from the two scenes' pictures (nits).

    stops: the mean difference between them, in stops (log2 of light), over the frame. Under about 0.5 a crossfade is
    hard to see; above 1 the frame is not really filled by the same thing in both scenes.
    fill_a / fill_b: the spread of light within each picture, in stops (low means the frame is filled: cloud, dark,
    spray, haze). A join wants both low."""
    la = np.log2(luminance(a) + 0.05)
    lb = np.log2(luminance(b) + 0.05)
    return {"stops": round(float(np.mean(np.abs(la - lb))), 3),
            "fill_a": round(float(np.std(la)), 3), "fill_b": round(float(np.std(lb)), 3)}


def seam_ok(s, max_stops=0.75, max_fill=1.0):
    return s["stops"] <= max_stops and max(s["fill_a"], s["fill_b"]) <= max_fill
