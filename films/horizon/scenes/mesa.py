"""Scene 3 — Vermilion Arch (14.50 - 22.25 s).

Deep azure sky, glowing terracotta sandstone cliffs and monumental arch at arch_pass, sunlit magenta & gold
wildflower ledges at bloom_bank, and warm amber dust swirls into join_dust."""
import math

import bpy

import world as W
from movie_as_code.blender import common as C

CYCLES = dict(volume_bounces=0, volume_step=12.0, transmission=2)


def build(sc, ctx):
    ev = ctx.ev
    W.bright_sky(sc, sun_elev=26.0, sun_heading=-24.0, strength=0.075, sun_energy=3.2, sun_color=(1.0, 0.92, 0.78))
    W.setup_camera(sc, ctx, lens=21.0)

    y_start = 30.0 * ctx.scene.start - 40.0
    y_end = 30.0 * ctx.scene.end + 80.0
    y_mid = 0.5 * (y_start + y_end)
    length = y_end - y_start

    sand_mat = W.noise_mat("vermilion_sandstone", (0.72, 0.20, 0.08), (0.94, 0.42, 0.14),
                           scale=0.09, roughness=0.68, bump_strength=0.35, emission=0.08)

    bpy.ops.mesh.primitive_plane_add(size=1.0, location=(0.0, y_mid, 1.5))
    floor = bpy.context.object
    floor.name = "mesa_floor"
    floor.scale = (160.0, length, 1.0)
    floor.data.materials.append(sand_mat)

    for side, sgn in (("L", -1.0), ("R", 1.0)):
        bpy.ops.mesh.primitive_cube_add(size=1.0, location=(sgn * 26.0, y_mid, 14.0))
        cliff = bpy.context.object
        cliff.name = "mesa_cliff_" + side
        cliff.scale = (16.0, length, 28.0)
        cliff.data.materials.append(sand_mat)

    # Monumental vermilion sandstone arch spanning over arch_pass
    p_arch = W.position(ev["arch_pass"])
    bpy.ops.mesh.primitive_torus_add(major_radius=14.0, minor_radius=3.2,
                                     location=(p_arch[0], p_arch[1], p_arch[2] - 1.5),
                                     rotation=(math.radians(90.0), 0.0, 0.0))
    arch = bpy.context.object
    arch.name = "vermilion_arch"
    arch.data.materials.append(sand_mat)

    # Sunlit magenta and golden wildflower ledges around bloom_bank
    p_bloom = W.position(ev["bloom_bank"])
    mag_mat = C.material("magenta_bloom", color=(0.92, 0.14, 0.56), emission=0.35, roughness=0.5)
    gold_mat = C.material("gold_bloom", color=(0.98, 0.72, 0.08), emission=0.35, roughness=0.5)
    for k in range(12):
        sgn = -1.0 if k % 2 == 0 else 1.0
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=3.5,
                                              location=(p_bloom[0] + sgn * (7.5 + (k % 3) * 2.5),
                                                        p_bloom[1] - 18.0 + k * 4.0,
                                                        p_bloom[2] - 2.6))
        patch = bpy.context.object
        patch.name = f"wildflower_{k}"
        patch.scale = (1.6, 2.2, 0.5)
        patch.data.materials.append(mag_mat if k % 2 == 0 else gold_mat)

    # Swirling amber dust rings ahead of dust_swirl
    dust_mat, _ = C.emissive("amber_dust", (1.0, 0.68, 0.28), 1.25)
    p_dust = W.position(ev["dust_swirl"])
    for k in range(5):
        bpy.ops.mesh.primitive_torus_add(major_radius=4.5 + k * 0.8, minor_radius=0.32,
                                         location=(p_dust[0], p_dust[1] + 10.0 + k * 6.0, p_dust[2] + 1.0),
                                         rotation=(math.radians(82.0), math.radians(15.0 * k), 0.0))
        ring = bpy.context.object
        ring.name = f"dust_ring_{k}"
        ring.data.materials.append(dust_mat)
        ring.visible_shadow = False
