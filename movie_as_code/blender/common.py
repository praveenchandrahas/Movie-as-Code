"""Shared Blender helpers: scene setup, render engines, materials, camera, keyframes.

Units: scene-linear light, 1.0 = 100 nits (SDR reference white), 10.0 = 1000 nits. The EXR frames keep these values;
the assembly turns them into HDR10 and SDR. Lengths in metres."""
import math

import bpy
from mathutils import Vector


def reset(fps=24):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = fps
    w = bpy.data.worlds.new("world")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (0, 0, 0, 1)
    sc.world = w
    return sc


def _exr(sc, res, motion_blur):
    sc.render.resolution_x, sc.render.resolution_y = res
    sc.render.resolution_percentage = 100
    sc.render.use_motion_blur = motion_blur
    sc.render.motion_blur_shutter = 0.5           # a 180 degree shutter
    s = sc.render.image_settings
    s.file_format = "OPEN_EXR"
    s.color_depth = "16"
    s.exr_codec = "ZIP"
    s.color_mode = "RGB"
    sc.view_settings.view_transform = "Standard"  # EXR keeps scene-linear values either way


def cycles(sc, res=(1920, 1080), samples=128, motion_blur=True, volume_bounces=1, transmission=8, volume_step=1.0):
    """Cycles, tuned for this kind of film: adaptive sampling and denoising, few diffuse/glossy bounces, no caustics.
    A scene can pass its own values through a module-level CYCLES dict (volume_step=8 is much faster in big clouds)."""
    sc.render.engine = "CYCLES"
    c = sc.cycles
    c.device = "CPU"
    c.samples = samples
    c.use_adaptive_sampling = True
    c.adaptive_threshold = 0.02
    c.use_denoising = True
    c.max_bounces = 8
    c.diffuse_bounces = 2
    c.glossy_bounces = 3
    c.transmission_bounces = transmission
    c.volume_bounces = volume_bounces
    c.transparent_max_bounces = 8
    c.caustics_reflective = False
    c.caustics_refractive = False
    c.blur_glossy = 1.0
    c.volume_step_rate = volume_step
    sc.render.use_persistent_data = True          # keep the scene and BVH between frames (docs/gpu-utilization-note.md)
    _exr(sc, res, motion_blur)


def eevee(sc, res=(1920, 1080), samples=64, motion_blur=True, final=True):
    """Eevee. Fine volume cells only for finals: on a CI runner's CPU (software OpenGL) they cost 4-5x the time."""
    sc.render.engine = "BLENDER_EEVEE"
    e = sc.eevee
    e.taa_render_samples = samples
    e.use_raytracing = True
    e.volumetric_tile_size = "2" if final else "4"
    e.volumetric_samples = 128 if final else 96
    e.use_volumetric_shadows = True
    _exr(sc, res, motion_blur)


def material(name, color=(1, 1, 1), emission=0.0, emission_color=None, roughness=0.5, metallic=0.0,
             transmission=0.0, ior=1.45, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*color, 1)
    p.inputs["Roughness"].default_value = roughness
    p.inputs["Metallic"].default_value = metallic
    p.inputs["Transmission Weight"].default_value = transmission
    p.inputs["IOR"].default_value = ior
    p.inputs["Alpha"].default_value = alpha
    if emission:
        p.inputs["Emission Color"].default_value = (*(emission_color or color), 1)
        p.inputs["Emission Strength"].default_value = emission
    return m


def emissive(name, color, strength):
    """A pure light-giving material; strength 1.0 = 100 nits seen straight on."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], nt.nodes["Material Output"].inputs["Surface"])
    return m, e


def volume(name, density=0.02, color=(1, 1, 1), anisotropy=0.3):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    v = nt.nodes.new("ShaderNodeVolumePrincipled")
    v.inputs["Density"].default_value = density
    v.inputs["Color"].default_value = (*color, 1)
    v.inputs["Anisotropy"].default_value = anisotropy
    nt.links.new(v.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    return m, v


def link(obj, sc=None):
    (sc or bpy.context.scene).collection.objects.link(obj)
    return obj


def camera(sc, loc, target, lens=28.0, clip_end=10000.0, fstop=None, focus=None):
    """The scene's camera. clip_end is set on purpose: Blender's default (100 m) and any guess (5 km hid the Earth in
    one film) silently cut off big scenes. Set it to the farthest thing the shot must see."""
    cam = link(bpy.data.objects.new("cam", bpy.data.cameras.new("cam")), sc)
    cam.data.lens = lens
    cam.data.sensor_width = 36
    cam.data.clip_start = 0.05
    cam.data.clip_end = clip_end
    aim(cam, loc, target)
    if fstop:
        cam.data.dof.use_dof = True
        cam.data.dof.aperture_fstop = fstop
        cam.data.dof.focus_distance = focus or (Vector(target) - Vector(loc)).length
    sc.camera = cam
    return cam


def aim(obj, loc, target):
    obj.location = loc
    d = Vector(target) - Vector(loc)
    obj.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()


def key(obj, frame, **props):
    for k, v in props.items():
        setattr(obj, k, v)
        obj.keyframe_insert(data_path=k, frame=frame)


def fcurves(idb):
    """All f-curves of a datablock's action (Blender 4.4+ layered actions, or older flat ones)."""
    ad = idb.animation_data
    if not (ad and ad.action):
        return []
    out = []
    for layer in getattr(ad.action, "layers", []):
        for strip in layer.strips:
            for bag in strip.channelbags:
                out += list(bag.fcurves)
    return out or list(getattr(ad.action, "fcurves", []) or [])


def linear_all(idb):
    for fc in fcurves(idb):
        for kp in fc.keyframe_points:
            kp.interpolation = "LINEAR"


def value_node(nt, pairs, linear=True):
    """A Value node animated through (frame, value) pairs."""
    v = nt.nodes.new("ShaderNodeValue")
    for f, x in pairs:
        v.outputs[0].default_value = x
        v.outputs[0].keyframe_insert("default_value", frame=f)
    if linear:
        linear_all(nt)
    return v


def math_node(nt, op, a, b=None, c=None):
    m = nt.nodes.new("ShaderNodeMath")
    m.operation = op
    for i, x in enumerate((a, b, c)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            m.inputs[i].default_value = x
        else:
            nt.links.new(x, m.inputs[i])
    return m.outputs[0]


def deg(x):
    return math.radians(x)
