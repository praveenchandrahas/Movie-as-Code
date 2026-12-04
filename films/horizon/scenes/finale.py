"""Scene 7 — The Wavefront (43.50 - 60.00 s, Photoreal Blender Cycles Look-Dev — Round 2).

Seamless infinite animated-wave golden-hour ocean under an off-axis sunset sky (clear horizon, zero ocean patch
seams), helical 6-biome implosion orbs into a poised anamorphic star (45.8 - 47.0 s silence), sleek dual-ring
prismatic shockwave detonation (47.0 s), and a sculpted 3D brushed champagne-gold WAVEFRONT monolith with cinema
key/rim/fill lighting and shallow depth-of-field.

Zero Ambient Occlusion or Bevel shader nodes (keeps NVIDIA OptiX on its fast kernel)."""
import math
import os

import bpy

import film
import world as W
from movie_as_code.blender import common as C, parts as P

CYCLES = dict(volume_bounces=0, volume_step=12.0, transmission=4)
FONT_BOLD = "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf"
FONT_REG = "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"


def _transparent_mix(name, bsdf_builder):
    """Build a material wrapping an arbitrary surface shader with ShaderNodeBsdfTransparent via MixShader."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    surf_out = bsdf_builder(nt)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(surf_out, mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m, mix


def _anim_emissive_obj(cam, name, color, strength, radius, loc_keys, scale_keys, alpha_keys=None,
                       shape="ico", subdivisions=3):
    def _build(nt):
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*color, 1.0)
        em.inputs["Strength"].default_value = strength
        return em.outputs[0]

    m, mix = _transparent_mix("mat_" + name, _build)
    if shape == "plane":
        bpy.ops.mesh.primitive_plane_add(size=radius)
    elif shape == "torus":
        bpy.ops.mesh.primitive_torus_add(major_segments=64, minor_segments=16, major_radius=1.0, minor_radius=radius)
    else:
        bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdivisions, radius=radius)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(m)
    o.parent = cam
    o.visible_shadow = False

    for fr, loc in loc_keys:
        C.key(o, fr, location=loc)
    for fr, scl in scale_keys:
        C.key(o, fr, scale=scl)
    C.linear_all(o)

    if alpha_keys:
        for fr, a in alpha_keys:
            mix.inputs[0].default_value = a
            mix.inputs[0].keyframe_insert("default_value", frame=fr)
        C.linear_all(m.node_tree)
    else:
        mix.inputs[0].default_value = 1.0
    return o, mix


def _infinite_wave_ocean(sc, ctx, z, center):
    """Single seamless 40 km ocean plane with 3-octave animated directional wave bump (zero patch edges)."""
    bpy.ops.mesh.primitive_plane_add(size=40000.0, location=(center[0], center[1], z))
    o = bpy.context.object
    o.name = "finale_infinite_ocean"

    m = bpy.data.materials.new("finale_ocean_mat")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (0.008, 0.16, 0.28, 1.0)
    p.inputs["Roughness"].default_value = 0.085
    p.inputs["IOR"].default_value = 1.333

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 2.8, 1.0)
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])

    # Animate wave drift smoothly along -Y
    mp.inputs["Location"].default_value = (0.0, 0.0, 0.0)
    mp.inputs["Location"].keyframe_insert("default_value", frame=1)
    mp.inputs["Location"].default_value = (0.0, -14.0, 0.0)
    mp.inputs["Location"].keyframe_insert("default_value", frame=ctx.n)
    C.linear_all(nt)

    combined = None
    for scale, weight in ((0.04, 0.55), (0.18, 0.30), (0.85, 0.15)):
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = scale
        nz.inputs["Detail"].default_value = 5.0
        nz.inputs["Roughness"].default_value = 0.58
        nt.links.new(mp.outputs[0], nz.inputs["Vector"])
        term = C.math_node(nt, "MULTIPLY", nz.outputs["Fac"], weight)
        combined = term if combined is None else C.math_node(nt, "ADD", combined, term)

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.22
    nt.links.new(combined, bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    o.data.materials.append(m)
    return o


def _area_light(cam, name, loc, target, energy_keys, color, size=1.2):
    li = bpy.data.lights.new(name, "AREA")
    li.color = color
    li.size = size
    o = C.link(bpy.data.objects.new(name, li))
    o.parent = cam
    C.aim(o, loc, target)
    for fr, en in energy_keys:
        li.energy = en
        li.keyframe_insert("energy", frame=fr)
    C.linear_all(li)
    return o, li


def _gold_bsdf(nt):
    p = nt.nodes.new("ShaderNodeBsdfPrincipled")
    p.inputs["Base Color"].default_value = (0.98, 0.80, 0.44, 1.0)
    p.inputs["Metallic"].default_value = 0.96
    p.inputs["Emission Color"].default_value = (1.0, 0.82, 0.48, 1.0)
    p.inputs["Emission Strength"].default_value = 0.22

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (3.5, 48.0, 14.0)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = 18.0
    nz.inputs["Detail"].default_value = 6.0
    nz.inputs["Roughness"].default_value = 0.65
    nt.links.new(mp.outputs[0], nz.inputs["Vector"])

    rough = C.math_node(nt, "MULTIPLY_ADD", nz.outputs["Fac"], 0.14, 0.10)
    nt.links.new(rough, p.inputs["Roughness"])

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.04
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return p.outputs[0]


def _sculpted_monolith(cam, text, size, y, keys, font_path, spacing, extrude, bevel):
    cu = bpy.data.curves.new("mono_" + text[:10], "FONT")
    cu.body = text
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.size = size
    cu.space_character = spacing
    cu.extrude = extrude
    cu.bevel_depth = bevel
    cu.bevel_resolution = 3
    if font_path and os.path.exists(font_path):
        cu.font = bpy.data.fonts.load(font_path)
    o = C.link(bpy.data.objects.new("mono_" + text[:10], cu))
    o.parent = cam
    m, mix = _transparent_mix("mat_gold_" + text[:10], _gold_bsdf)
    cu.materials.append(m)
    o.visible_shadow = True
    for fr, loc_z, alpha in keys:
        C.key(o, fr, location=(0.0, y, loc_z))
        mix.inputs[0].default_value = alpha
        mix.inputs[0].keyframe_insert("default_value", frame=fr)
    C.linear_all(o)
    C.linear_all(m.node_tree)
    return o


def build(sc, ctx):
    ev = ctx.ev
    f = ctx.f
    # Off-axis golden sunset sky (-14 deg heading) keeps rich cobalt-turquoise water cleanly behind centre text
    W.bright_sky(sc, altitude=120.0, sun_elev=3.4, sun_heading=-14.0, strength=0.052,
                 sun_energy=3.0, sun_color=(1.0, 0.84, 0.56), sun_intensity=0.03)
    cam = W.setup_camera(sc, ctx, lens=28.0, clip_end=50000.0, fstop=None if ctx.draft else 2.8)
    if not ctx.draft:
        cam.data.dof.focus_distance = 1.65

    p_end = W.position(ev["detonate"])
    _infinite_wave_ocean(sc, ctx, z=p_end[2] - 7.0, center=(0.0, p_end[1] + 100.0))

    t_imp0, t_imp1 = ev["implode"]
    t_sil1 = ev["silence"][1]
    t_det = ev["detonate"]

    # Six smooth biome-coloured optical bokeh orbs curving on helical inward paths
    biome_colors = [
        (0.08, 0.90, 0.96),   # turquoise surf
        (0.16, 0.88, 0.42),   # emerald falls
        (0.98, 0.38, 0.16),   # vermilion mesa
        (1.00, 0.68, 0.14),   # crimson-gold dunes
        (0.22, 0.62, 1.00),   # sapphire glacier
        (1.00, 0.78, 0.48),   # golden clouds
    ]
    f0_imp, f1_imp = f(t_imp0), f(t_imp1)
    n_steps = 12
    for k, col in enumerate(biome_colors):
        a0 = k * (math.pi / 3.0)
        loc_keys = [(1, (2.4 * math.cos(a0), 0.02 + 1.35 * math.sin(a0), -3.2))]
        for step in range(n_steps + 1):
            u = step / n_steps
            fr = int(round(f0_imp + (f1_imp - f0_imp) * u))
            r_x = 2.4 * (1.0 - u) ** 1.4
            r_y = 1.35 * (1.0 - u) ** 1.4
            ang = a0 + 1.8 * math.pi * u
            loc_keys.append((fr, (r_x * math.cos(ang), 0.02 + r_y * math.sin(ang), -3.2)))
        _anim_emissive_obj(
            cam, f"implode_orb_{k}", col, 2.8, 0.09,
            loc_keys=loc_keys,
            scale_keys=[(1, (0.2, 0.2, 0.2)), (f0_imp, (1.1, 1.1, 1.1)), (f1_imp, (0.08, 0.08, 0.08))],
            alpha_keys=[(1, 0.0), (f0_imp, 0.92), (f1_imp, 0.92), (f1_imp + 3, 0.0)],
            subdivisions=3,
        )

    # Smooth poised prismatic star core + outer glow halo + crisp thin anamorphic streak through silence
    star_pos = (0.0, 0.02, -3.2)
    _anim_emissive_obj(
        cam, "prismatic_star_core", (1.0, 0.96, 0.86), 4.4, 0.065,
        loc_keys=[(1, star_pos), (ctx.n, star_pos)],
        scale_keys=[(1, (0.05, 0.05, 0.05)), (f1_imp, (1.0, 1.0, 1.0)),
                    (f(t_sil1), (1.04, 1.04, 1.04)), (f(t_det + 0.35), (0.05, 0.05, 0.05))],
        alpha_keys=[(1, 0.0), (f(t_imp1 - 0.35), 0.0), (f1_imp, 1.0),
                    (f(t_sil1), 1.0), (f(t_det + 0.25), 0.0)],
        subdivisions=4,
    )
    _anim_emissive_obj(
        cam, "prismatic_star_halo", (1.0, 0.84, 0.56), 1.8, 0.14,
        loc_keys=[(1, (0.0, 0.02, -3.21)), (ctx.n, (0.0, 0.02, -3.21))],
        scale_keys=[(1, (0.05, 0.05, 0.05)), (f1_imp, (1.0, 1.0, 1.0)),
                    (f(t_sil1), (1.06, 1.06, 1.06)), (f(t_det + 0.35), (0.05, 0.05, 0.05))],
        alpha_keys=[(1, 0.0), (f(t_imp1 - 0.35), 0.0), (f1_imp, 0.35),
                    (f(t_sil1), 0.35), (f(t_det + 0.25), 0.0)],
        subdivisions=4,
    )
    _anim_emissive_obj(
        cam, "prismatic_anamorphic_flare", (1.0, 0.86, 0.58), 2.4, 1.0,
        loc_keys=[(1, (0.0, 0.02, -3.22)), (ctx.n, (0.0, 0.02, -3.22))],
        scale_keys=[(1, (0.05, 0.004, 1.0)), (f1_imp, (1.5, 0.006, 1.0)),
                    (f(t_sil1), (1.6, 0.006, 1.0)), (f(t_det + 0.40), (0.05, 0.003, 1.0))],
        alpha_keys=[(1, 0.0), (f(t_imp1 - 0.35), 0.0), (f1_imp, 0.85),
                    (f(t_sil1), 0.85), (f(t_det + 0.30), 0.0)],
        shape="plane",
    )

    # Sleek thin dual-ring prismatic shockwave on detonation (smooth 0.7 s sweep -> Harding pass)
    _anim_emissive_obj(
        cam, "shockwave_inner_gold", (1.0, 0.82, 0.44), 2.8, 0.011,
        loc_keys=[(1, star_pos), (ctx.n, star_pos)],
        scale_keys=[(1, (0.04, 0.04, 0.04)), (f(t_det), (0.08, 0.08, 0.08)), (f(t_det + 0.70), (3.8, 3.8, 1.0))],
        alpha_keys=[(1, 0.0), (f(t_det - 0.05), 0.0), (f(t_det + 0.08), 0.75), (f(t_det + 0.72), 0.0)],
        shape="torus",
    )
    _anim_emissive_obj(
        cam, "shockwave_outer_turq", (0.14, 0.86, 0.98), 2.4, 0.007,
        loc_keys=[(1, (0.0, 0.02, -3.25)), (ctx.n, (0.0, 0.02, -3.25))],
        scale_keys=[(1, (0.04, 0.04, 0.04)), (f(t_det + 0.06), (0.08, 0.08, 0.08)), (f(t_det + 0.82), (4.6, 4.6, 1.0))],
        alpha_keys=[(1, 0.0), (f(t_det + 0.02), 0.0), (f(t_det + 0.14), 0.60), (f(t_det + 0.85), 0.0)],
        shape="torus",
    )

    # Subtle glowing horizon line behind the monolith
    _anim_emissive_obj(
        cam, "horizon_glow_bar", (1.0, 0.80, 0.44), 1.6, 1.0,
        loc_keys=[(1, (0.0, 0.008, -3.30)), (ctx.n, (0.0, 0.008, -3.30))],
        scale_keys=[(1, (0.04, 0.003, 1.0)), (f(t_det), (0.04, 0.003, 1.0)), (f(t_det + 0.60), (4.2, 0.008, 1.0))],
        alpha_keys=[(1, 0.0), (f(t_det - 0.05), 0.0), (f(t_det + 0.25), 0.80), (ctx.n, 0.80)],
        shape="plane",
    )

    # Ocean swell light pulse + warm front-left specular key, golden rim, and cool turquoise fill on monolith
    _area_light(cam, "swell_pulse_light", (0.0, -0.5, -1.0), (0.0, -4.0, -4.5),
                [(1, 0.0), (f(t_det - 0.05), 0.0), (f(t_det + 0.20), 60.0), (f(t_det + 1.4), 12.0), (ctx.n, 8.0)],
                (1.0, 0.78, 0.42), size=3.0)
    _area_light(cam, "title_key_left", (-0.65, 0.35, -1.05), (0.0, 0.075, -1.65),
                [(1, 0.0), (f(ev["brand_in"]), 0.0), (f(ev["brand_in"] + 0.7), 22.0), (ctx.n, 22.0)],
                (1.0, 0.90, 0.68), size=1.1)
    _area_light(cam, "title_rim_gold", (0.4, 0.85, -1.95), (0.0, 0.075, -1.65),
                [(1, 0.0), (f(ev["brand_in"]), 0.0), (f(ev["brand_in"] + 0.7), 18.0), (ctx.n, 18.0)],
                (1.0, 0.84, 0.50), size=1.4)
    _area_light(cam, "title_fill_turq", (-0.5, -0.55, -1.10), (0.0, 0.075, -1.65),
                [(1, 0.0), (f(ev["brand_in"]), 0.0), (f(ev["brand_in"] + 0.7), 8.0), (ctx.n, 8.0)],
                (0.32, 0.88, 1.0), size=1.6)

    # Sculpted 3D brushed champagne-gold WAVEFRONT monolith + crisp subtitle & tagline
    fb_brand0, fb_brand1 = f(ev["brand_in"]), f(ev["brand_in"] + 0.85)
    _sculpted_monolith(
        cam, film.BRAND, size=0.118, y=0.075,
        keys=[(1, -2.15, 0.0), (fb_brand0, -2.15, 0.0), (fb_brand1, -1.65, 1.0), (ctx.n, -1.65, 1.0)],
        font_path=FONT_BOLD, spacing=1.24, extrude=0.018, bevel=0.0025,
    )

    font_reg = FONT_REG if os.path.exists(FONT_REG) else None
    P.title(
        cam, film.SUBTITLE, size=0.030, dist=1.65, y=-0.032, color=(0.88, 0.98, 1.0),
        keys=[(1, 0.0), (f(ev["sub_in"]), 0.0), (f(ev["sub_in"] + 0.65), 2.2), (ctx.n, 2.2)],
        font=font_reg, spacing=1.18,
    )
    P.title(
        cam, film.TAGLINE, size=0.044, dist=1.65, y=-0.095, color=(1.0, 0.88, 0.62),
        keys=[(1, 0.0), (f(ev["tag_in"]), 0.0), (f(ev["tag_in"] + 0.65), 2.6), (ctx.n, 2.6)],
        font=font_reg, spacing=1.12,
    )
