"""Reusable pieces for scenes: sky and sun, cloud layers, rain, sea, a camera path, cards that fill the frame, titles.

Hidden joins happen inside things that fill the frame. If the scene that ends in cloud and the scene that starts in
it use the same cloud material and light, they render the same grey there, and the crossfade cannot be seen."""
import math
import random

import bpy
from mathutils import Vector

from . import common as C


def smooth(x):
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def key_node(node, prop, pairs):
    """Keyframe a node property through (frame, value) pairs."""
    for f, v in pairs:
        setattr(node, prop, v)
        node.keyframe_insert(prop, frame=f)


# ------------------------------------------------------------------ sky and sun
def sky_model(sc, altitude=0.0, sun_elev=10.0, sun_heading=0.0, strength=1.0, sun_intensity=1.0):
    """Blender's multiple-scattering sky: the colours of sky and sun come from the physics, at any altitude.
    sun_heading 0 = straight ahead (+y), 90 = +x. Returns (sky node, background node) to animate."""
    nt = sc.world.node_tree
    bg = nt.nodes["Background"]
    sky = nt.nodes.new("ShaderNodeTexSky")
    sky.sky_type = "MULTIPLE_SCATTERING"
    sky.altitude = altitude
    sky.sun_elevation = math.radians(sun_elev)
    sky.sun_rotation = math.radians(sun_heading)
    sky.sun_size = math.radians(0.545)
    sky.sun_intensity = sun_intensity
    sky.ground_albedo = 0.08
    nt.links.new(sky.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = strength
    return sky, bg


def sun_lamp(sc, elev, heading, energy, color=(1.0, 0.92, 0.8)):
    """A sun lamp from (elevation, heading) in degrees, heading 0 = from straight ahead (+y)."""
    li = bpy.data.lights.new("sun", "SUN")
    li.energy = energy
    li.color = color
    li.angle = math.radians(0.53)
    o = C.link(bpy.data.objects.new("sun", li), sc)
    o.rotation_euler = (-direction(elev, heading)).to_track_quat("-Z", "Y").to_euler()
    return o, li


def direction(elev, heading):
    e, h = math.radians(elev), math.radians(heading)
    return Vector((math.sin(h) * math.cos(e), math.cos(h) * math.cos(e), math.sin(e)))


# ------------------------------------------------------------------ cloud
def slab(sc, name, z0, z1, size, mat, center=(0.0, 0.0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=(center[0], center[1], (z0 + z1) / 2))
    o = bpy.context.object
    o.name = name
    o.scale = (size, size, z1 - z0)
    o.data.materials.append(mat)
    return o


def cumulus(sc, name, z0, z1, size, density=0.03, color=(0.92, 0.9, 0.9), coverage=0.45, scale=0.0022,
            glow=None, key=None, core=None, center=(0.0, 0.0)):
    """A field of broken cumulus between heights z0 and z1: flat bases, tops that narrow and bump upwards, sky between.
    coverage 0..1 is how much of the sky is cloud. 'scale' is the noise frequency per metre.
    core = (point, radius): a cloud guaranteed around that point, so a join planned there happens inside cloud.
    glow = (colour, strength): light the cloud carries from the sky around it. key = [(frame, density factor)]."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    nz.inputs["Detail"].default_value = 10
    nz.inputs["Roughness"].default_value = 0.62
    nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sx = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sx.inputs[0])
    z = sx.outputs["Z"]
    cut = C.math_node(nt, "MULTIPLY_ADD", z, 0.22, 1.0 - coverage)              # tops narrow as they rise
    if core:
        # around the core point the threshold drops, so the noise itself grows a cloud there (no hard-edged ball)
        p0, r = core
        vm = nt.nodes.new("ShaderNodeVectorMath")
        vm.operation = "DISTANCE"
        nt.links.new(geo.outputs["Position"], vm.inputs[0])
        vm.inputs[1].default_value = tuple(p0)
        c = C.math_node(nt, "DIVIDE", C.math_node(nt, "SUBTRACT", r * 1.6, vm.outputs["Value"]), r)
        c = C.math_node(nt, "MINIMUM", C.math_node(nt, "MAXIMUM", c, 0.0), 1.0)
        cut = C.math_node(nt, "SUBTRACT", cut, C.math_node(nt, "MULTIPLY", c, 0.4))
    v = C.math_node(nt, "SUBTRACT", nz.outputs["Fac"], cut)
    v = C.math_node(nt, "DIVIDE", v, 0.06)
    v = C.math_node(nt, "MINIMUM", C.math_node(nt, "MAXIMUM", v, 0.0), 1.0)
    base = C.math_node(nt, "MINIMUM", C.math_node(nt, "DIVIDE", z, 0.03), 1.0)  # flat bases
    d = C.math_node(nt, "MULTIPLY", C.math_node(nt, "MULTIPLY", v, base), density)
    if key:
        d = C.math_node(nt, "MULTIPLY", d, C.value_node(nt, key).outputs[0])
    vp = nt.nodes.new("ShaderNodeVolumePrincipled")
    vp.inputs["Color"].default_value = (*color, 1)
    vp.inputs["Anisotropy"].default_value = 0.6
    nt.links.new(d, vp.inputs["Density"])
    if glow:
        vp.inputs["Emission Color"].default_value = (*glow[0], 1)
        nt.links.new(C.math_node(nt, "MULTIPLY", d, glow[1] / max(density, 1e-6)), vp.inputs["Emission Strength"])
    nt.links.new(vp.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    return slab(sc, name, z0, z1, size, m, center=center)


# ------------------------------------------------------------------ water and weather
def sea(sc, size=240.0, waves=0.35, wind=9.0, color=(0.01, 0.025, 0.035), roughness=0.06, frames=None, location=(-960, -400, 0)):
    """An ocean surface (Blender's ocean modifier), tiled 8 x 8, animated over frames=(first, last, seconds)."""
    bpy.ops.mesh.primitive_plane_add(size=2, location=(0, 0, 0))
    o = bpy.context.object
    o.name = "sea"
    oc = o.modifiers.new("ocean", "OCEAN")
    oc.geometry_mode = "GENERATE"
    oc.spatial_size = int(size)
    oc.resolution = 14
    oc.repeat_x = 8
    oc.repeat_y = 8
    oc.wave_scale = waves
    oc.choppiness = 1.2
    oc.wind_velocity = wind
    oc.wave_alignment = 0.3
    o.location = location
    if frames:
        f0, f1, secs = frames
        for f, tm in [(f0, 0.0), (f1, secs)]:
            oc.time = tm
            oc.keyframe_insert("time", frame=f)
        C.linear_all(o)
    m = bpy.data.materials.new("seawater")
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["IOR"].default_value = 1.33
    o.data.materials.append(m)
    return o


def open_water(sc, size=160000.0, z=0.0, color=(0.008, 0.02, 0.03), roughness=0.05, ripple=0.012, ripple_scale=0.08,
               center=(0.0, 0.0)):
    """A flat sea to the horizon: one big plane with a fine ripple in its shading (cheap at any distance, unlike a
    displaced ocean mesh). ripple_scale is the noise frequency per metre; ripple the bump strength."""
    bpy.ops.mesh.primitive_plane_add(size=size, location=(center[0], center[1], z))
    o = bpy.context.object
    o.name = "open_water"
    m = bpy.data.materials.new("open_water")
    m.use_nodes = True
    nt = m.node_tree
    p = nt.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["IOR"].default_value = 1.33
    geo = nt.nodes.new("ShaderNodeNewGeometry")
    nz = nt.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = ripple_scale
    nz.inputs["Detail"].default_value = 6
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 3.0, 1.0)            # waves longer across than along
    nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], nz.inputs["Vector"])
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = ripple * 10
    nt.links.new(nz.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], p.inputs["Normal"])
    o.data.materials.append(m)
    return o


def rain(sc, n, half, z0, z1, speed, frames, fps, center=(0.0, 0.0), length=0.6, strength=0.25, seed=1):
    """Rain: n thin streaks in a box, all falling together at `speed` m/s over frames=(first, last)."""
    rnd = random.Random(seed)
    verts, faces = [], []
    w = 0.004
    for _ in range(n):
        x = center[0] + rnd.uniform(-half, half)
        y = center[1] + rnd.uniform(-half, half)
        z = rnd.uniform(z0, z1)
        k = len(verts)
        verts += [(x - w, y, z), (x + w, y, z), (x + w, y, z + length), (x - w, y, z + length)]
        faces.append((k, k + 1, k + 2, k + 3))
    me = bpy.data.meshes.new("rain")
    me.from_pydata(verts, [], faces)
    me.update()
    o = C.link(bpy.data.objects.new("rain", me), sc)
    m, e = C.emissive("rainlight", (0.7, 0.8, 0.95), strength)
    o.data.materials.append(m)
    o.visible_shadow = False
    f0, f1 = frames
    C.key(o, f0, location=(0, 0, 0))
    C.key(o, f1, location=(0, 0, -speed * (f1 - f0) / fps))
    C.linear_all(o)
    return o, e


# ------------------------------------------------------------------ camera and frame
def look_along(cam, sc, pos_fn, look_fn, n, step=2):
    """Key a camera along pos_fn(frame) looking at look_fn(frame) (both return Vectors), every `step` frames."""
    tgt = C.link(bpy.data.objects.new("look_" + cam.name, None), sc)
    for f in list(range(1, n + 1, step)) + [n]:
        cam.location = pos_fn(f)
        cam.keyframe_insert("location", frame=f)
        tgt.location = look_fn(f)
        tgt.keyframe_insert("location", frame=f)
    tr = cam.constraints.new("TRACK_TO")
    tr.target = tgt
    tr.track_axis = "TRACK_NEGATIVE_Z"
    tr.up_axis = "UP_Y"
    C.linear_all(cam)
    C.linear_all(tgt)
    return tgt


def screen_fill(cam, name, color, keys, dist=0.2):
    """A card right in front of the lens that fills the frame (spray, haze, a flash of white, black).
    keys = [(frame, strength)]: at 0 the card is see-through; above 0 it is opaque and glows at that strength
    (1.0 = 100 nits). Useful to make sure a join's frames are filled."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(e.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    bpy.ops.mesh.primitive_plane_add(size=2.0)
    p = bpy.context.object
    p.name = name
    p.data.materials.append(m)
    p.parent = cam
    p.location = (0, 0, -dist)
    p.scale = (dist * 3, dist * 3, 1)
    p.visible_shadow = False
    for f, s in keys:
        e.inputs["Strength"].default_value = s
        e.inputs["Strength"].keyframe_insert("default_value", frame=f)
        mix.inputs[0].default_value = min(1.0, s / 0.05)
        mix.inputs[0].keyframe_insert("default_value", frame=f)
    return p, e


def title(cam, body, size=0.05, dist=1.0, y=0.0, color=(1.0, 1.0, 1.0), keys=((1, 0.0),), font=None, spacing=1.2,
          extrude=0.0):
    """Text that floats in front of the camera, centred, at `dist` metres; keys = [(frame, strength)] fade it
    (strength 1.0 = 100 nits). font: a path to a .ttf/.otf, or None for Blender's own font."""
    cu = bpy.data.curves.new("title_" + body[:12], "FONT")
    cu.body = body
    cu.align_x = "CENTER"
    cu.align_y = "CENTER"
    cu.size = size
    cu.space_character = spacing
    cu.extrude = extrude
    if font:
        cu.font = bpy.data.fonts.load(font)
    o = C.link(bpy.data.objects.new("title_" + body[:12], cu))
    o.parent = cam
    o.location = (0.0, y, -dist)
    # emission mixed with transparency: at strength 0 the letters are not there at all (an emission of 0 alone would
    # draw them black over the picture)
    m = bpy.data.materials.new("title_" + body[:12])
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(e.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    cu.materials.append(m)
    o.visible_shadow = False
    peak = max(s for _, s in keys) or 1.0
    for f, s in keys:
        e.inputs["Strength"].default_value = peak
        e.inputs["Strength"].keyframe_insert("default_value", frame=f)
        mix.inputs[0].default_value = s / peak          # fade by opacity, so the letters' light stays their own
        mix.inputs[0].keyframe_insert("default_value", frame=f)
    C.linear_all(nt)
    return o, mix
