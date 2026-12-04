"""Scene 5 — Sapphire Glacier (29.00 - 36.75 s).

Crisp high-altitude Alpine sky, sunlit snow ridges split by a glowing sapphire meltwater channel, translucent blue
ice spires with fracture-glint bursts at ice_cracks, and a sunlit cumulus wall ahead at cloud_punch."""
import math

import bpy

import world as W
from movie_as_code.blender import common as C

CYCLES = dict(volume_bounces=0, volume_step=12.0, transmission=2)


def build(sc, ctx):
    ev = ctx.ev
    W.bright_sky(sc, altitude=2400.0, sun_elev=24.0, sun_heading=-15.0, strength=0.06,
                 sun_energy=2.4, sun_color=(0.98, 0.98, 1.0))
    W.setup_camera(sc, ctx, lens=21.0)

    snow_mat = W.noise_mat("alpine_snow", (0.62, 0.74, 0.88), (0.86, 0.92, 0.98),
                           scale=0.15, roughness=0.42, bump_strength=0.22, emission=0.04)
    sapphire_mat = W.noise_mat("sapphire_water", (0.01, 0.22, 0.82), (0.04, 0.56, 0.98),
                               scale=0.22, roughness=0.06, bump_strength=0.18, emission=0.18)
    ice_mat = C.material("sapphire_ice", color=(0.06, 0.48, 0.98), emission=0.14, emission_color=(0.12, 0.62, 1.0),
                         roughness=0.08, transmission=0.65, ior=1.31)

    # Sloped meltwater gorge + flanking snow cliffs matching camera climb
    t_a, t_b = ctx.scene.start - 0.5, ctx.scene.end + 1.0
    ny, nx = 38, 16
    verts, faces = [], []
    for iy in range(ny + 1):
        t_y = t_a + (t_b - t_a) * (iy / ny)
        cx, cy, cz = W.position(t_y)
        for ix in range(nx + 1):
            u = (ix / nx) * 2.0 - 1.0
            x = cx + u * 45.0
            if abs(u) < 0.22:
                z = cz - 3.0
            else:
                z = cz - 2.5 + 14.0 * ((abs(u) - 0.22) / 0.78) ** 1.2
            verts.append((x, cy, z))
    for iy in range(ny):
        for ix in range(nx):
            a = iy * (nx + 1) + ix
            faces.append((a, a + 1, a + nx + 2, a + nx + 1))
    me = bpy.data.meshes.new("glacier_terrain")
    me.from_pydata(verts, [], faces)
    me.update()
    terr = C.link(bpy.data.objects.new("glacier_terrain", me), sc)
    terr.data.materials.append(snow_mat)

    # Glowing sapphire meltwater strip following the gorge floor
    w_verts, w_faces = [], []
    for iy in range(ny + 1):
        t_y = t_a + (t_b - t_a) * (iy / ny)
        cx, cy, cz = W.position(t_y)
        w_verts += [(cx - 10.0, cy, cz - 2.85), (cx + 10.0, cy, cz - 2.85)]
    for iy in range(ny):
        a = iy * 2
        w_faces.append((a, a + 1, a + 3, a + 2))
    w_me = bpy.data.meshes.new("sapphire_channel")
    w_me.from_pydata(w_verts, [], w_faces)
    w_me.update()
    water = C.link(bpy.data.objects.new("sapphire_channel", w_me), sc)
    water.data.materials.append(sapphire_mat)

    # Translucent sapphire ice spires along the valley sides
    for k in range(14):
        tk = ctx.scene.start + 0.6 + k * 0.48
        px, py, pz = W.position(tk)
        sgn = -1.0 if k % 2 == 0 else 1.0
        bpy.ops.mesh.primitive_cone_add(vertices=6, radius1=2.2, radius2=0.1, depth=12.0 + (k % 3) * 3.0,
                                        location=(px + sgn * (7.5 + (k % 3) * 1.8), py + 6.0, pz + 2.0))
        spire = bpy.context.object
        spire.name = f"ice_spire_{k}"
        spire.data.materials.append(ice_mat)

    # Three pinpoint crystalline glint bursts aligned with ice_cracks (SL, TFR, FR cues)
    glint_mat, _ = C.emissive("ice_glint", (0.75, 0.96, 1.0), 3.2)
    offsets = [(-5.0, 12.0, 2.5), (4.5, 12.0, 4.5), (5.5, 12.0, 1.0)]
    for idx_c, (tc, off) in enumerate(zip(ev["ice_cracks"], offsets)):
        px, py, pz = W.position(tc)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=0.9,
                                              location=(px + off[0], py + off[1], pz + off[2]))
        gl = bpy.context.object
        gl.name = f"ice_crack_glint_{idx_c}"
        gl.data.materials.append(glint_mat)
        gl.visible_shadow = False
        fc = ctx.f(tc)
        C.key(gl, max(1, fc - 4), scale=(0.05, 0.05, 0.05))
        C.key(gl, fc, scale=(1.4, 1.4, 1.4))
        C.key(gl, min(ctx.n, fc + 8), scale=(0.05, 0.05, 0.05))
        C.linear_all(gl)

    # Bright sunlit white cumulus wall ahead at cloud_punch (kept clear of lens before join_cloud takes over)
    wall_mat, _ = C.emissive("cumulus_wall", (0.98, 0.96, 0.92), 1.08)
    pc = W.position(ev["cloud_punch"])
    for k in range(9):
        ang = k * 0.7
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=10.0,
                                              location=(pc[0] + 10.0 * math.cos(ang), pc[1] + 65.0 + 4.0 * k,
                                                        pc[2] + 6.0 * math.sin(ang)))
        cb = bpy.context.object
        cb.name = f"cloud_wall_{k}"
        cb.data.materials.append(wall_mat)
        cb.visible_shadow = False
