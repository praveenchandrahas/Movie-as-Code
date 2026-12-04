"""Scene 2 — Emerald Falls (7.25 - 15.00 s).

Sunbeam-drenched mossy emerald canyon flanked by twin thundering waterfalls, overhead rainbow arc, and close rock
whip passes leading into golden waterfall vapour (join_vapour)."""
import math

import bpy

import world as W
from movie_as_code.blender import common as C

CYCLES = dict(volume_bounces=0, volume_step=12.0, transmission=2)


def build(sc, ctx):
    ev = ctx.ev
    W.bright_sky(sc, sun_elev=32.0, sun_heading=18.0, strength=0.08, sun_energy=3.2, sun_color=(1.0, 0.96, 0.84))
    W.setup_camera(sc, ctx, lens=21.0)

    y_start = 30.0 * ctx.scene.start - 40.0
    y_end = 30.0 * ctx.scene.end + 80.0
    y_mid = 0.5 * (y_start + y_end)
    length = y_end - y_start

    # Emerald river bed
    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, y_mid, 0.4))
    river = bpy.context.object
    river.name = "emerald_river"
    river.scale = (36.0, length, 1.0)
    river.data.materials.append(W.noise_mat("jade_river", (0.04, 0.55, 0.48), (0.08, 0.82, 0.68),
                                            scale=0.16, roughness=0.09, bump_strength=0.20, emission=0.20))

    # Steep mossy emerald canyon walls on left and right
    wall_mat = W.noise_mat("emerald_moss", (0.03, 0.28, 0.10), (0.14, 0.62, 0.22),
                           scale=0.12, roughness=0.72, bump_strength=0.40, emission=0.06)
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sgn * 15.5, y_mid, 14.0))
        wall = bpy.context.object
        wall.name = "canyon_wall_" + side
        wall.scale = (10.0, length, 32.0)
        wall.data.materials.append(wall_mat)

    # Twin bright foaming waterfall curtains
    falls_mat, _ = C.emissive("waterfall_foam", (0.86, 0.98, 0.96), 1.35)
    y_falls = 30.0 * ev["falls_entry"] + 24.0
    for side, sgn in (("L", -1.0), ("R", 1.0)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sgn * 9.8, y_falls, 11.0))
        wf = bpy.context.object
        wf.name = "waterfall_" + side
        wf.scale = (1.6, 12.0, 22.0)
        wf.data.materials.append(falls_mat)

    # Translucent glowing rainbow arc spanning overhead around rainbow_arc
    y_bow = 30.0 * ev["rainbow_arc"] + 22.0
    bow_colors = [(0.95, 0.20, 0.18), (0.98, 0.62, 0.12), (0.20, 0.88, 0.35), (0.12, 0.72, 0.96)]
    for k, col in enumerate(bow_colors):
        bpy.ops.mesh.primitive_torus_add(major_radius=10.5 - 0.55 * k, minor_radius=0.28,
                                         location=(0.0, y_bow, 1.5), rotation=(math.radians(90.0), 0.0, 0.0))
        arc = bpy.context.object
        arc.name = f"rainbow_{k}"
        arc.data.materials.append(C.material(f"rb_{k}", color=col, emission=0.9, emission_color=col,
                                             roughness=0.3, alpha=0.65))
        arc.visible_shadow = False

    # Close mossy outcrop passes on left then right at canopy_whip (kept clear of camera veil)
    whip_l, whip_r = ev["canopy_whip"]
    for label, t_w, sgn in (("L", whip_l, -1.0), ("R", whip_r, 1.0)):
        pos_w = W.position(t_w)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=2.6,
                                              location=(pos_w[0] + sgn * 5.2, pos_w[1], pos_w[2] + 0.5))
        fin = bpy.context.object
        fin.name = "whip_rock_" + label
        fin.scale = (1.0, 2.2, 3.0)
        fin.data.materials.append(wall_mat)
