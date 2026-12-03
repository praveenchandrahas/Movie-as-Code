"""Above (0-12.5 s): a glide over a field of cumulus at sunrise; from 6 s the camera tips down and dives into a cloud.
The scene ends deep inside that cloud, where the next one begins (the hidden join, 12.0-12.5 s)."""
from mathutils import Vector

import world as W
from movie_as_code.blender import common as C, parts as P

CYCLES = dict(volume_bounces=1, volume_step=8.0, transmission=2)


def build(sc, ctx):
    W.light(sc, P)
    W.clouds(sc, P)
    P.open_water(sc, z=0.0, roughness=0.14, ripple=0.02, center=(0, W.CORE[1]))
    cam = C.camera(sc, W.position(ctx.t(1)), W.look(ctx.t(1)), lens=24, clip_end=90000)
    P.look_along(cam, sc, lambda f: Vector(W.position(ctx.t(f))), lambda f: Vector(W.look(ctx.t(f))), ctx.n)
