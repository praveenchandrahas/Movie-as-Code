"""marble (bars 25 - 32): the break.

Ink in water, with veins of gold. It moves slowly while the sound goes round the room,
gathers pace as the track climbs again, and then stops dead (film.frozen) for the 1.2 s of silence."""
import numpy as np

import film
import world as wd


INK = wd.gradient([(0.04, 0.06, 0.55), (0.05, 0.55, 0.85), (0.95, 0.98, 1.0), (1.0, 0.12, 0.55), (1.0, 0.50, 0.08), (0.45, 0.04, 0.50),
                   (0.04, 0.06, 0.55)])


def frame(ctx, f, W, H):
    t = ctx.t(f)
    tt = film.frozen(t)
    s = tt - ctx.scene.start
    climb = film.smooth(film.bar(29), film.bar(33) - 1.2, tt)
    out = np.zeros((H, W, 3), np.float32)
    wd.marble(wd.LAT, out, INK, 1.4 * s + 2.5 * climb * climb * 4.0, 0.9 + 0.03 * s + 0.2 * climb, 0.02 * s, 1,
              0.52 + 0.012 * s, 3.2 + 0.9 * climb, 5.0)
    return wd.finish(out, film.level(tt), glow=0.45)
