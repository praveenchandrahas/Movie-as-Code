"""Shared camera path, bright W1070 sky/material helpers, and seamless hidden-join veils for Horizon Rush.

Coordinates in metres: x right, y forward (+y), z up.
All event times are read from film.TL so picture and sound never disagree."""
import math

import bpy
from mathutils import Quaternion, Vector

from film import TL
from movie_as_code.blender import common as C, parts as P


def _smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3.0 - 2.0 * x)


def _pulse(t, t0, t1):
    """Smooth 0 -> 1 -> 0 bell over [t0, t1]."""
    if t <= t0 or t >= t1:
        return 0.0
    u = (t - t0) / (t1 - t0)
    return math.sin(math.pi * u) ** 2


# ------------------------------------------------------------------ shared camera trajectory
def position(t):
    """Continuous camera position (x, y, z) over 0..60 s.
    Advances forward along +y (~30 m/s over 0..44 s, tapering to a gentle glide in finale),
    with gentle canyon/mesa S-curves and altitude rises across dunes, glacier, and clouds."""
    ev = TL.events
    if t <= ev["join_horizon"]:
        y = 30.0 * t
    else:
        # Smoothly decelerate from 30 m/s to 4 m/s over 2.0 s into the finale horizon
        dt = t - ev["join_horizon"]
        k = min(1.0, dt / 2.0)
        y = 30.0 * ev["join_horizon"] + 30.0 * dt - 26.0 * (dt - 1.0 * math.sin(0.5 * math.pi * k) if k < 1.0 else dt - 1.0)

    # Gentle lateral S-curves in canyon & mesa
    x = 0.0
    if ev["join_spray"] - 1.0 < t < ev["join_dust"] + 1.0:
        x += 3.2 * math.sin(0.55 * (t - ev["join_spray"])) * _pulse(t, ev["join_spray"] - 1.0, ev["join_dust"] + 1.0)

    # Base altitude per biome phase, smoothly blended so adjacent scenes match inside every join
    z = 3.2
    # Slight drop to skim ocean waves, rise in canyon, bank in mesa, climb up dunes -> glacier -> clouds -> finale
    z -= 1.2 * _pulse(t, 0.5, ev["join_spray"] + 0.5)
    z += 6.0 * _smooth((t - ev["join_vapour"]) / 6.0)
    z += 18.0 * _smooth((t - ev["ridge_launch"]) / 6.0)
    z += 28.0 * _smooth((t - ev["cloud_punch"]) / 5.0)
    return (x, y, z)


def _pitch_deg(t):
    ev = TL.events
    p = -2.5
    # Dip slightly toward surf wave, lift at ridge_launch, cloud_punch, sun_surge, then level in finale
    p -= 3.5 * _pulse(t, ev["sun_glint"], ev["crest_slam"])
    p += 11.0 * _pulse(t, ev["ridge_launch"] - 0.8, ev["join_glare"] + 0.8)
    p += 12.0 * _pulse(t, ev["cloud_punch"] - 0.6, ev["join_cloud"] + 0.6)
    p += 8.0 * _pulse(t, ev["sun_surge"] - 0.5, ev["join_horizon"] + 0.6)
    if t > ev["join_horizon"]:
        p *= 1.0 - _smooth((t - ev["join_horizon"]) / 1.5)
    return p


def look(t, ahead=40.0):
    """Look target ahead along the path with smooth pitch modulation."""
    x0, y0, z0 = position(t)
    dt = 0.05
    x1, y1, z1 = position(min(TL.duration, t + dt))
    dx, dy = x1 - x0, max(y1 - y0, 1e-3)
    horiz = math.hypot(dx, dy)
    ux, uy = dx / horiz, dy / horiz
    pitch = math.radians(_pitch_deg(t))
    return (
        x0 + ahead * ux * math.cos(pitch),
        y0 + ahead * uy * math.cos(pitch),
        z0 + ahead * math.sin(pitch),
    )


def bank_rad(t):
    """Smooth camera roll (radians) during canyon S-turns and wildflower mesa bank."""
    ev = TL.events
    roll = 0.0
    roll += 0.14 * math.sin(0.65 * (t - ev["falls_entry"])) * _pulse(t, ev["falls_entry"] - 0.5, ev["join_vapour"] + 0.4)
    roll -= 0.22 * _pulse(t, ev["bloom_bank"] - 1.2, ev["bloom_bank"] + 1.4)
    return roll


# ------------------------------------------------------------------ seamless bright hidden-join veils
JOIN_VEILS = [
    ("join_spray", (0.82, 0.95, 1.00), 1.05),
    ("join_vapour", (0.98, 0.90, 0.68), 1.00),
    ("join_dust", (1.00, 0.70, 0.34), 0.95),
    ("join_glare", (1.00, 0.90, 0.68), 1.25),
    ("join_cloud", (0.98, 0.94, 0.88), 1.15),
    ("join_horizon", (1.00, 0.84, 0.58), 1.20),
]


def _raw_frame(ctx, t):
    return 1.0 + (t - ctx.scene.start) * ctx.fps


def join_veils(cam, sc, ctx):
    """Attach identical sunlit mist/glare veils to both scenes around each join midpoint.
    Animates only the Mix Shader factor (never strength), and spaces each veil in Z to prevent coplanar Z-fighting."""
    t_a, t_b = ctx.scene.start, ctx.scene.end
    for idx, (ev_name, color, strength) in enumerate(JOIN_VEILS):
        mid = TL.events[ev_name]
        if mid + 0.75 < t_a or mid - 0.75 > t_b:
            continue

        m = bpy.data.materials.new("veil_" + ev_name)
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.remove(nt.nodes["Principled BSDF"])

        tc = nt.nodes.new("ShaderNodeTexCoord")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 3.2
        nz.inputs["Detail"].default_value = 3.0
        nz.inputs["Roughness"].default_value = 0.55
        nt.links.new(tc.outputs["Object"], nz.inputs["Vector"])

        # Strength stays within +-10% of nominal so fill < 0.15 stops and both scenes match identically at mid
        mod_strength = C.math_node(nt, "MULTIPLY_ADD", nz.outputs["Fac"], strength * 0.20, strength * 0.90)

        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        em = nt.nodes.new("ShaderNodeEmission")
        em.inputs["Color"].default_value = (*color, 1.0)
        nt.links.new(mod_strength, em.inputs["Strength"])

        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(tr.outputs[0], mix.inputs[1])
        nt.links.new(em.outputs[0], mix.inputs[2])
        nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])

        bpy.ops.mesh.primitive_plane_add(size=2.0)
        plane = bpy.context.object
        plane.name = "veil_" + ev_name
        plane.data.materials.append(m)
        plane.parent = cam
        plane.location = (0.0, 0.0, -(0.24 + 0.005 * idx))
        plane.scale = (0.90, 0.90, 1.0)
        plane.visible_shadow = False

        keys = [
            (mid - 0.65, 0.0),
            (mid - 0.42, 0.5),
            (mid - 0.18, 1.0),
            (mid + 0.18, 1.0),
            (mid + 0.42, 0.5),
            (mid + 0.65, 0.0),
        ]
        for t_k, fac in keys:
            fr = _raw_frame(ctx, t_k)
            mix.inputs[0].default_value = fac
            mix.inputs[0].keyframe_insert("default_value", frame=fr)
        C.linear_all(nt)


def setup_camera(sc, ctx, lens=22.0, clip_end=50000.0, fstop=None):
    """Create and animate the shared camera with smooth banking and matching join veils."""
    t0 = ctx.t(1)
    cam = C.camera(sc, position(t0), look(t0), lens=lens, clip_end=clip_end, fstop=fstop)
    frames = list(range(1, ctx.n + 1, 2))
    if frames[-1] != ctx.n:
        frames.append(ctx.n)
    for f in frames:
        t = ctx.t(f)
        pos = Vector(position(t))
        tgt = Vector(look(t))
        d = tgt - pos
        q = d.to_track_quat("-Z", "Y") @ Quaternion((0.0, 0.0, -1.0), bank_rad(t))
        cam.location = pos
        cam.keyframe_insert("location", frame=f)
        cam.rotation_euler = q.to_euler()
        cam.keyframe_insert("rotation_euler", frame=f)
    C.linear_all(cam)
    join_veils(cam, sc, ctx)
    return cam


# ------------------------------------------------------------------ W1070 bright sky & procedural material helpers
def bright_sky(sc, sun_elev=22.0, sun_heading=10.0, strength=0.065, sun_energy=2.8,
               sun_color=(1.0, 0.94, 0.84), altitude=200.0, sun_intensity=0.03):
    """Bright physical multiple-scattering sky + crisp warm sunlight tuned for W1070 high-APL projection."""
    sky, bg = P.sky_model(sc, altitude=altitude, sun_elev=sun_elev, sun_heading=sun_heading,
                          strength=strength, sun_intensity=sun_intensity)
    sun, li = P.sun_lamp(sc, sun_elev, sun_heading, sun_energy, color=sun_color)
    return sky, bg, sun, li


def noise_mat(name, color_a, color_b, scale=0.12, roughness=0.45, metallic=0.0,
              bump_strength=0.18, emission=0.0, emission_color=None, detail=5.0):
    """Two-tone procedural surface material with Bump + Noise (zero Ambient Occlusion or Bevel nodes)."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    if emission:
        p.inputs["Emission Color"].default_value = (*(emission_color or color_a), 1.0)
        p.inputs["Emission Strength"].default_value = emission

    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = detail
    nz.inputs["Roughness"].default_value = 0.6
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])

    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.28
    ramp.color_ramp.elements[0].color = (*color_a, 1.0)
    ramp.color_ramp.elements[1].position = 0.72
    ramp.color_ramp.elements[1].color = (*color_b, 1.0)
    nt.links.new(nz.outputs["Fac"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], p.inputs["Base Color"])

    if bump_strength > 0:
        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_strength
        nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    return m
