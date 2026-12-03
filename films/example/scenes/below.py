"""Below (12.0-24 s): from inside the cloud, out of its base over the sea, levelling out towards the low sun.
The title rises in front of it at 18.2 s; the picture fades out from 22.6 s (the timeline's fade)."""
from mathutils import Vector

import film
import world as W
from movie_as_code.blender import common as C, parts as P

CYCLES = dict(volume_bounces=1, volume_step=8.0, transmission=2)


def build(sc, ctx):
    W.light(sc, P)
    W.clouds(sc, P)
    P.open_water(sc, z=0.0, roughness=0.14, ripple=0.02, center=(0, W.CORE[1]))
    cam = C.camera(sc, W.position(ctx.t(1)), W.look(ctx.t(1)), lens=24, clip_end=90000)
    P.look_along(cam, sc, lambda f: Vector(W.position(ctx.t(f))), lambda f: Vector(W.look(ctx.t(f))), ctx.n)
    ev = ctx.ev
    f = ctx.f
    # the title: 2.2 (220 nits) over a sea of a few tens of nits; it rises a little as it fades in
    _, _ = P.title(cam, film.TITLE, size=0.062, dist=1.0, y=0.035, color=(1.0, 0.97, 0.92),
                   keys=[(1, 0.0), (f(ev["title_in"]), 0.0), (f(ev["title_in"] + 1.2), 2.2)], spacing=1.35)
    _, _ = P.title(cam, film.SUBTITLE, size=0.022, dist=1.0, y=-0.03, color=(1.0, 0.9, 0.78),
                   keys=[(1, 0.0), (f(ev["sub_in"]), 0.0), (f(ev["sub_in"] + 1.0), 1.1)], spacing=1.15)
