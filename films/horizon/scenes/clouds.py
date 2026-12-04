"""Scene 6 — Golden Cloud Sea (36.25 - 44.00 s).

Golden-hour ocean of sculpted warm amber & coral cumulus billows under a rich cerulean-to-gold sky, overhead fan of
golden sun rays at halo_sweep, and an accelerating surge into the radiant solar horizon disc (join_horizon)."""
import math

import bpy

import world as W
from movie_as_code.blender import common as C

CYCLES = dict(volume_bounces=0, volume_step=12.0, transmission=2)


def build(sc, ctx):
    ev = ctx.ev
    W.bright_sky(sc, altitude=4500.0, sun_elev=6.0, sun_heading=0.0, strength=0.065,
                 sun_energy=3.2, sun_color=(1.0, 0.84, 0.56))
    W.setup_camera(sc, ctx, lens=22.0)

    cloud_mat = W.noise_mat("golden_cumulus", (0.94, 0.54, 0.26), (1.0, 0.86, 0.64),
                            scale=0.08, roughness=0.75, bump_strength=0.20, emission=0.22,
                            emission_color=(1.0, 0.70, 0.42))
    coral_mat = W.noise_mat("coral_cumulus", (0.86, 0.28, 0.24), (0.98, 0.68, 0.36),
                            scale=0.07, roughness=0.78, bump_strength=0.20, emission=0.18,
                            emission_color=(0.98, 0.48, 0.32))

    # Sculpted cloud-top deck cleanly below the camera path so camera glides over billows
    p_mid = W.position(ev["halo_sweep"])
    z_start = W.position(ctx.scene.start)[2]
    bpy.ops.mesh.primitive_plane_add(size=1400.0, location=(0.0, p_mid[1] + 60.0, z_start - 10.0))
    deck = bpy.context.object
    deck.name = "cloud_deck"
    deck.data.materials.append(coral_mat)

    for k in range(36):
        tk = ctx.scene.start + (ctx.scene.end - ctx.scene.start) * (k / 35.0)
        px, py, pz = W.position(tk)
        side = -1.0 if k % 2 == 0 else 1.0
        lat = side * (10.0 + (k % 4) * 5.0)
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=4.8 + (k % 3) * 1.4,
                                              location=(px + lat, py + 12.0, pz - 10.0 + (k % 3) * 1.0))
        billow = bpy.context.object
        billow.name = f"billow_{k}"
        billow.scale = (1.6, 1.4, 0.7)
        billow.data.materials.append(cloud_mat if k % 3 != 0 else coral_mat)

    # Golden sun-ray fan ribbons overhead around halo_sweep
    ray_mat, _ = C.emissive("sun_rays", (1.0, 0.88, 0.58), 1.45)
    ph = W.position(ev["halo_sweep"])
    for k in range(-3, 4):
        bpy.ops.mesh.primitive_plane_add(size=1.0, location=(ph[0] + k * 4.0, ph[1] + 24.0, ph[2] + 8.0),
                                         rotation=(math.radians(78.0), 0.0, math.radians(k * 9.0)))
        ray = bpy.context.object
        ray.name = f"halo_ray_{k}"
        ray.scale = (1.2, 34.0, 1.0)
        ray.data.materials.append(ray_mat)
        ray.visible_shadow = False

    # Radiant solar horizon disc growing ahead at sun_surge
    sun_mat, _ = C.emissive("horizon_sun_disc", (1.0, 0.90, 0.68), 4.2)
    pe = W.position(ev["join_horizon"])
    bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=16, radius=24.0,
                                         location=(pe[0], pe[1] + 180.0, pe[2] + 4.0))
    disc = bpy.context.object
    disc.name = "solar_horizon_disc"
    disc.data.materials.append(sun_mat)
    disc.visible_shadow = False
