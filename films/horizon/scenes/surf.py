"""Scene 1 — Turquoise Surge (0.00 - 7.75 s).

Blazing morning sun skimming electric-turquoise swells, a translucent wave arch curling overhead, and a sunlit white
foam burst leading seamlessly into join_spray."""
import math

import bpy

import world as W
from movie_as_code.blender import common as C

CYCLES = dict(volume_bounces=0, volume_step=12.0, transmission=2)


def _wave_arch(sc, y_mid, f_curl, f_slam):
    """Sculpted curling turquoise wave arch sweeping from left (-x) overhead (+z) to right (+x)."""
    verts, faces = [], []
    nu, nv = 22, 10
    for i in range(nu + 1):
        u = i / nu
        ang = math.pi * (0.1 + 0.85 * u)
        cx = -5.5 * math.cos(ang)
        cz = 0.2 + 6.2 * math.sin(ang)
        rad = 1.6 + 1.0 * math.sin(math.pi * u)
        for j in range(nv + 1):
            v = j / nv
            y = y_mid - 14.0 + 28.0 * v + 3.0 * math.sin(u * math.pi)
            r_bump = 0.35 * math.sin(6.0 * v + 4.0 * u)
            verts.append((cx + r_bump, y, cz + rad * (0.3 * math.sin(v * math.pi))))
    for i in range(nu):
        for j in range(nv):
            a = i * (nv + 1) + j
            b = a + 1
            c = a + nv + 2
            d = a + nv + 1
            faces.append((a, b, c, d))
    me = bpy.data.meshes.new("wave_arch")
    me.from_pydata(verts, [], faces)
    me.update()
    o = C.link(bpy.data.objects.new("wave_arch", me), sc)
    m = C.material("wave_glass", color=(0.04, 0.78, 0.86), emission=0.28, emission_color=(0.06, 0.85, 0.92),
                   roughness=0.08, transmission=0.65, ior=1.33)
    o.data.materials.append(m)
    C.key(o, 1, location=(0.0, 0.0, -3.5))
    C.key(o, max(1, f_curl - 10), location=(0.0, 0.0, 0.0))
    C.key(o, f_slam + 18, location=(0.6, 0.0, -0.4))
    C.linear_all(o)
    return o


def build(sc, ctx):
    ev = ctx.ev
    W.bright_sky(sc, sun_elev=14.0, sun_heading=-12.0, strength=0.06, sun_energy=2.6, sun_color=(1.0, 0.95, 0.85))
    W.setup_camera(sc, ctx, lens=22.0)

    # Luminous shallow turquoise reef glow under translucent ocean surface
    bpy.ops.mesh.primitive_plane_add(size=1200.0, location=(0.0, 120.0, -1.6))
    reef = bpy.context.object
    reef.name = "reef_glow"
    reef.data.materials.append(W.noise_mat("reef", (0.01, 0.42, 0.56), (0.04, 0.72, 0.78),
                                           scale=0.05, roughness=0.7, emission=0.22))

    bpy.ops.mesh.primitive_plane_add(size=1200.0, location=(0.0, 120.0, 0.0))
    sea = bpy.context.object
    sea.name = "turquoise_sea"
    sea.data.materials.append(W.noise_mat("sea_top", (0.01, 0.34, 0.54), (0.03, 0.68, 0.82),
                                          scale=0.14, roughness=0.08, bump_strength=0.28, emission=0.10))

    _wave_arch(sc, 30.0 * ev["wave_curl"] + 16.0, ctx.f(ev["wave_curl"]), ctx.f(ev["crest_slam"]))

    # Bright sunlit foam/spray orbs expanding near crest_slam
    foam_mat, _ = C.emissive("sunlit_foam", (0.90, 0.98, 1.0), 1.05)
    y_slam = 30.0 * ev["crest_slam"] + 14.0
    f_slam = ctx.f(ev["crest_slam"])
    for k in range(10):
        ang = k * 0.628
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=1.2,
                                              location=(5.5 * math.cos(ang), y_slam + 3.0 * k, 1.8 + 1.5 * math.sin(ang)))
        orb = bpy.context.object
        orb.name = f"spray_{k}"
        orb.data.materials.append(foam_mat)
        orb.visible_shadow = False
        C.key(orb, 1, scale=(0.1, 0.1, 0.1))
        C.key(orb, max(1, f_slam - 8), scale=(0.4, 0.4, 0.4))
        C.key(orb, min(ctx.n, f_slam + 18), scale=(2.2, 2.2, 1.8))
        C.linear_all(orb)
