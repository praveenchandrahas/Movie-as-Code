"""Scene 4 — Crimson Dunes (21.75 - 29.50 s).

Deep cobalt desert sky, sweeping wind-rippled fiery crimson-orange dune ridge rising toward ridge_launch, swirling
golden sand arcs, and blazing solar glare into join_glare."""
import math

import bpy

import world as W
from movie_as_code.blender import common as C

CYCLES = dict(volume_bounces=0, volume_step=12.0, transmission=2)


def build(sc, ctx):
    ev = ctx.ev
    W.bright_sky(sc, sun_elev=20.0, sun_heading=14.0, strength=0.055, sun_energy=2.8, sun_color=(1.0, 0.90, 0.70))
    W.setup_camera(sc, ctx, lens=22.0)

    dune_mat = W.noise_mat("crimson_sand", (0.58, 0.09, 0.02), (0.90, 0.28, 0.05),
                           scale=0.22, roughness=0.62, bump_strength=0.28, emission=0.03)

    # Sculpted rising dune spine terrain matching camera climb from join_dust to join_glare
    t_a, t_b = ctx.scene.start - 0.5, ctx.scene.end + 1.5
    ny, nx = 44, 24
    verts, faces = [], []
    for iy in range(ny + 1):
        t_y = t_a + (t_b - t_a) * (iy / ny)
        cx, cy, cz = W.position(t_y)
        ridge_x = cx + 1.5 * math.sin(0.6 * t_y)
        for ix in range(nx + 1):
            u = (ix / nx) * 2.0 - 1.0
            x = ridge_x + u * 60.0
            # Crisp razor spine directly below path, sloping downward left and right
            z = cz - 2.6 - 0.36 * abs(u * 60.0) + 1.4 * math.sin(u * 4.0 + t_y * 0.4)
            verts.append((x, cy, z))
    for iy in range(ny):
        for ix in range(nx):
            a = iy * (nx + 1) + ix
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))

    me = bpy.data.meshes.new("dune_ridge")
    me.from_pydata(verts, [], faces)
    me.update()
    dunes = C.link(bpy.data.objects.new("dune_ridge", me), sc)
    dunes.data.materials.append(dune_mat)

    # Swirling golden sand streaks during sand_spiral
    streak_mat, _ = C.emissive("sand_streak", (1.0, 0.72, 0.24), 1.4)
    s0, s1 = ev["sand_spiral"]
    for k in range(10):
        tk = s0 + (s1 - s0) * (k / 9.0)
        px, py, pz = W.position(tk)
        ang = k * 1.1
        bpy.ops.mesh.primitive_torus_add(major_radius=5.0, minor_radius=0.14,
                                         location=(px + 2.0 * math.cos(ang), py + 8.0, pz + 1.2 * math.sin(ang)),
                                         rotation=(math.radians(78.0), ang, 0.0))
        st = bpy.context.object
        st.name = f"sand_arc_{k}"
        st.data.materials.append(streak_mat)
        st.visible_shadow = False

    # Radiant solar orb rising ahead of ridge_launch
    sun_mat, _ = C.emissive("dune_sun", (1.0, 0.90, 0.65), 4.0)
    p_end = W.position(ev["join_glare"])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=18.0,
                                         location=(p_end[0] + 10.0, p_end[1] + 220.0, p_end[2] + 35.0))
    orb = bpy.context.object
    orb.name = "solar_glare_orb"
    orb.data.materials.append(sun_mat)
    orb.visible_shadow = False
