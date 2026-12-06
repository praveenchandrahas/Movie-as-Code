"""What all three scenes share: the sea, the camera, the sky, the rain and the veils that hide the joins.

Everything here is a function of film time, so two scenes cannot disagree at a join. The sea is a mesh recomputed
for each frame (numpy), fine near the camera and coarse far away; its light is a per-vertex "glow" value.

Coordinates: metres, x to the right, y ahead, z up. The mean sea level is z = 0."""
import math

import bpy
import numpy as np
from mathutils import Vector

from film import SUBTITLE, TITLE, TL
from movie_as_code.blender import common as C, parts as P

EV = TL.events
GLOW = (0.0, 0.55, 1.0)                 # the colour of the living water
SPEED = 2.2                             # camera, metres per second forward
NR, NA = 460, 520                       # sea mesh: rings and spokes
HALF = math.radians(105)                # the mesh covers this far each side of straight ahead


def curve(t, pairs):
    """Smooth interpolation through (time, value) pairs."""
    if t <= pairs[0][0]:
        return pairs[0][1]
    for (t0, v0), (t1, v1) in zip(pairs, pairs[1:]):
        if t < t1:
            return v0 + (v1 - v0) * P.smooth((t - t0) / (t1 - t0))
    return pairs[-1][1]


def swell(t):
    """How high the sea runs (1 = full storm)."""
    return curve(t, [(0, 0.06), (EV["rain_in"], 0.10), (EV["under"], 0.55), (19.0, 1.0), (EV["spray"], 1.0),
                     (EV["stars"], 0.16), (40, 0.08)])


def rain_amount(t):
    return curve(t, [(EV["rain_in"], 0.0), (11.0, 0.35), (17.0, 1.0), (EV["spray"], 1.0), (EV["rain_out"], 0.0)])


# ------------------------------------------------------------------ waves
_rng = np.random.default_rng(7)
_LEN = np.geomspace(0.9, 70.0, 30)
_DIR = _rng.normal(math.radians(-90), math.radians(38), len(_LEN))      # travelling towards the camera
_PH = _rng.uniform(0, 2 * math.pi, len(_LEN))
_K = 2 * math.pi / _LEN
_AMP = 0.0115 * _LEN ** 0.92
_W = np.sqrt(9.81 * _K)


def wave_field(x, y, t, spacing=0.0):
    """Surface offsets (dx, dy, z) at world points; waves shorter than the mesh can carry there are left out."""
    s = swell(t)
    dx, dy, z = np.zeros_like(x), np.zeros_like(x), np.zeros_like(x)
    for lam, d, ph, k, a, w in zip(_LEN, _DIR, _PH, _K, _AMP, _W):
        keep = np.clip(lam / (np.asarray(spacing) * 3.0 + 1e-6) - 1.0, 0.0, 1.0)
        if not np.any(keep):
            continue
        amp = a * keep * (s ** (0.4 if lam < 4 else 1.15))
        th = k * (math.cos(d) * x + math.sin(d) * y) - w * t + ph
        c, sn = np.cos(th), np.sin(th)
        z += amp * c
        dx -= 0.75 * amp * math.cos(d) * sn
        dy -= 0.75 * amp * math.sin(d) * sn
    return dx, dy, z


def great_wave(x, y, t):
    """The one big wave: a ridge that rears up ahead, closes on the camera and throws its lip forward.
    Returns (dy, dz, glow)."""
    zero = np.zeros_like(x)
    height = curve(t, [(EV["wave_rise"], 0.0), (EV["wave_break"], 11.0), (EV["spray"] + 0.5, 11.0), (29.5, 0.0)])
    if height <= 0.01:
        return zero, zero, zero
    cy = camera_y(t)
    ahead = curve(t, [(EV["wave_rise"], 55.0), (EV["wave_break"], 19.0), (EV["spray"], 9.0), (29.5, -20.0)])
    u = y - (cy + ahead) - 2.5 * np.sin(x / 17.0) - 0.004 * x * x      # >0 behind the crest
    face = np.where(u < 0, np.exp(-(u / 3.6) ** 2), np.exp(-(u / 13.0) ** 2))
    side = np.exp(-(x / 60.0) ** 4)
    dz = height * face * side
    top = (face * side) ** 3
    curl = curve(t, [(EV["wave_rise"] + 1.5, 0.0), (EV["wave_break"], 1.0)])
    dy = -0.75 * height * curl * top                                    # the lip leans over, towards the camera
    streak = 0.55 + 0.45 * np.sin(x * 2.3 + 3.0 * np.sin(x * 0.37) + t * 3.0)
    glow = (1.4 * top + 0.18 * face * side * streak * streak) * min(1.0, height / 4.0)
    return dy, dz, glow


# ------------------------------------------------------------------ camera
def camera_y(t):
    return SPEED * t


def camera_state(t):
    """(position, target) at film time t."""
    y = camera_y(t)
    zero = np.zeros(1)
    # ride the long swell under the camera (short waves left out, so the ride is smooth)
    ride = float(wave_field(zero, np.array([y]), t, spacing=2.5)[2][0])
    above = curve(t, [(0, 1.7), (11.0, 1.5), (EV["dip"], 1.4), (EV["under"], -1.4), (EV["surface"], 2.6),
                      (22.0, 3.0), (EV["wave_break"], 2.4), (EV["stars"], 2.8), (40, 3.6)])
    z = ride * 0.8 + above
    pitch = curve(t, [(0, -20.0), (EV["rain_in"], -14.0), (11.0, -7.0), (EV["under"], -22.0), (EV["surface"], -4.0),
                      (EV["wave_rise"], -3.0), (EV["wave_break"], 9.0), (EV["stars"], -1.0), (40, 2.0)])
    p = math.radians(pitch)
    return Vector((0.0, y, z)), Vector((0.0, y + 20 * math.cos(p), z + 20 * math.sin(p)))


# ------------------------------------------------------------------ drops and splashes
def splashes(t):
    """Rings of light where drops land: arrays (x, y, radius, brightness). The same drops in every scene."""
    out = []
    age = t - EV["first_drop"]
    if 0 <= age < 5.0:                                                   # the first drop: three wide rings
        y0 = camera_y(EV["first_drop"]) + 5.5
        for lag, gain in ((0.0, 1.0), (0.35, 0.6), (0.75, 0.35)):
            a = age - lag
            if a > 0:
                out.append((0.0, y0, 0.05 + 0.75 * a, 2.2 * gain * math.exp(-a / 1.5)))
    life, slot = 0.7, 1.0 / 24
    for k in range(int((t - life) / slot), int(t / slot) + 1):
        born = k * slot
        amt = rain_amount(born)
        if amt <= 0:
            continue
        r = np.random.default_rng(100000 + k)
        for _ in range(int(round(26 * amt))):
            x, d, jit, size = r.uniform(-1, 1), r.uniform(0, 1), r.uniform(0, slot), r.uniform(0.5, 1.4)
            a = t - born - jit
            if 0 <= a < life:
                dist = 1.5 + 28.0 * d ** 1.5
                out.append((x * (2.0 + 0.8 * dist), camera_y(born) + dist, 0.02 + 0.22 * size * a,
                            1.1 * size * (1 - a / life) ** 2))
    return out


# ------------------------------------------------------------------ mesh helpers
def _mesh(sc, name, nverts, faces, mat):
    me = bpy.data.meshes.new(name)
    me.from_pydata([(0.0, 0.0, -100.0)] * nverts, [], faces)
    me.attributes.new("glow", "FLOAT", "POINT")
    me.materials.append(mat)
    return C.link(bpy.data.objects.new(name, me), sc)


def _put(obj, co, glow):
    me = obj.data
    me.attributes["position"].data.foreach_set("vector", np.asarray(co, np.float32).ravel())
    me.attributes["glow"].data.foreach_set("value", np.asarray(glow, np.float32).ravel())
    me.update()


def _glow_material(name, strength, water=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    att = nt.nodes.new("ShaderNodeAttribute")
    att.attribute_name = "glow"
    level = att.outputs["Fac"]
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*GLOW, 1)
    out = nt.nodes["Material Output"].inputs["Surface"]
    if water:
        # the light sits in specks, as plankton does
        geo = nt.nodes.new("ShaderNodeNewGeometry")
        nz = nt.nodes.new("ShaderNodeTexNoise")
        nz.inputs["Scale"].default_value = 5.0
        nz.inputs["Detail"].default_value = 3.0
        nt.links.new(geo.outputs["Position"], nz.inputs["Vector"])
        speck = C.math_node(nt, "POWER", C.math_node(nt, "MULTIPLY", nz.outputs["Fac"], 1.75), 6.0)
        level = C.math_node(nt, "MULTIPLY", level, C.math_node(nt, "ADD", speck, 0.12))
    nt.links.new(C.math_node(nt, "MULTIPLY", level, strength), em.inputs["Strength"])
    if not water:
        nt.links.new(em.outputs[0], out)
        return m
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.inputs["Base Color"].default_value = (0.001, 0.004, 0.008, 1)
    bsdf.inputs["Roughness"].default_value = 0.08
    bsdf.inputs["IOR"].default_value = 1.33
    add = nt.nodes.new("ShaderNodeAddShader")
    nt.links.new(bsdf.outputs[0], add.inputs[0])
    nt.links.new(em.outputs[0], add.inputs[1])
    nt.links.new(add.outputs[0], out)
    return m


# ------------------------------------------------------------------ sky
def _sky(sc):
    """A night sky: a faint horizon, broken overcast, stars behind it, and lightning from one part of the sky.
    Returns the sockets to set each frame: overcast, flash, stars, flash direction."""
    nt = sc.world.node_tree
    bg = nt.nodes["Background"]
    tc = nt.nodes.new("ShaderNodeTexCoord")
    ray = tc.outputs["Generated"]
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(ray, sep.inputs[0])
    up = C.math_node(nt, "MAXIMUM", sep.outputs["Z"], 0.0)
    horizon = C.math_node(nt, "POWER", C.math_node(nt, "SUBTRACT", 1.0, up), 8.0)

    def val(x):
        v = nt.nodes.new("ShaderNodeValue")
        v.outputs[0].default_value = x
        return v

    def noise(scale, detail, stretch):
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (1.0, 1.0, stretch)
        nt.links.new(ray, mp.inputs["Vector"])
        n = nt.nodes.new("ShaderNodeTexNoise")
        n.inputs["Scale"].default_value = scale
        n.inputs["Detail"].default_value = detail
        nt.links.new(mp.outputs[0], n.inputs["Vector"])
        return n.outputs["Fac"]

    def clamp01(x):
        return C.math_node(nt, "MINIMUM", C.math_node(nt, "MAXIMUM", x, 0.0), 1.0)

    cover, flash, stars = val(1.0), val(0.0), val(0.0)
    where = nt.nodes.new("ShaderNodeCombineXYZ")
    cloud = clamp01(C.math_node(nt, "MULTIPLY", C.math_node(nt, "SUBTRACT", noise(2.4, 8.0, 3.5), 0.42), 5.0))
    cloud = C.math_node(nt, "MULTIPLY", cloud, cover.outputs[0])
    base = C.math_node(nt, "MULTIPLY_ADD", horizon, 0.012, 0.0012)
    base = C.math_node(nt, "MULTIPLY", base, C.math_node(nt, "SUBTRACT", 1.0, C.math_node(nt, "MULTIPLY", cloud, 0.7)))
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 260.0
    nt.links.new(ray, vor.inputs["Vector"])
    star = clamp01(C.math_node(nt, "MULTIPLY", C.math_node(nt, "SUBTRACT", 0.11, vor.outputs["Distance"]), 14.0))
    star = C.math_node(nt, "MULTIPLY", C.math_node(nt, "MULTIPLY", star, stars.outputs[0]),
                       C.math_node(nt, "SUBTRACT", 1.0, cloud))
    star = C.math_node(nt, "MULTIPLY", star, clamp01(C.math_node(nt, "MULTIPLY", up, 8.0)))
    dot = nt.nodes.new("ShaderNodeVectorMath")
    dot.operation = "DOT_PRODUCT"
    nt.links.new(ray, dot.inputs[0])
    nt.links.new(where.outputs[0], dot.inputs[1])
    near = C.math_node(nt, "POWER", clamp01(dot.outputs["Value"]), 18.0)
    lit = C.math_node(nt, "MULTIPLY", C.math_node(nt, "MULTIPLY", near, flash.outputs[0]),
                      C.math_node(nt, "ADD", C.math_node(nt, "POWER", noise(5.0, 7.0, 2.0), 3.0), 0.04))
    total = C.math_node(nt, "ADD", C.math_node(nt, "ADD", base, C.math_node(nt, "MULTIPLY", star, 1.2)), lit)
    col = nt.nodes.new("ShaderNodeVectorMath")
    col.operation = "SCALE"
    col.inputs[0].default_value = (0.32, 0.5, 1.0)
    nt.links.new(total, col.inputs["Scale"])
    nt.links.new(col.outputs[0], bg.inputs[0])
    bg.inputs[1].default_value = 1.0
    return cover.outputs[0], flash.outputs[0], stars.outputs[0], where


def lightning(t):
    """(brightness, direction). A soft rise and a slow fall: at most one flash every 3 s."""
    for t0, heading in zip(EV["lightning"], (-28.0, 24.0, -6.0)):
        a = t - t0
        if 0 <= a < 1.4:
            h = math.radians(heading)
            return 5.0 * min(1.0, a / 0.08) * math.exp(-a / 0.32), (math.sin(h), math.cos(h), 0.12)
    return 0.0, (0.0, 1.0, 0.1)


# ------------------------------------------------------------------ the scene
def build(sc, ctx):
    sc.render.use_motion_blur = False       # the sea is rebuilt per frame; rain streaks are drawn long instead
    r = np.concatenate([[0.0], np.geomspace(0.35, 2500.0, NR - 1)])
    a = np.linspace(-HALF, HALF, NA)
    rr, aa = np.meshgrid(r, a, indexing="ij")
    spacing = np.maximum(np.gradient(r)[:, None], rr * (2 * HALF / NA))
    ox, oy = rr * np.sin(aa), rr * np.cos(aa) - 6.0
    i = np.arange((NR - 1) * (NA - 1))
    i = i + i // (NA - 1)
    faces = np.stack([i, i + NA, i + NA + 1, i + 1], 1).tolist()
    sea = _mesh(sc, "sea", NR * NA, faces, _glow_material("sea", 0.9, water=True))
    sea.data.polygons.foreach_set("use_smooth", np.ones(len(faces), bool))

    NS, SEG = 760, 20                       # splash rings
    rf = []
    for k in range(NS):
        b = k * SEG * 2
        rf += [(b + j, b + (j + 1) % SEG, b + SEG + (j + 1) % SEG, b + SEG + j) for j in range(SEG)]
    rings = _mesh(sc, "splashes", NS * SEG * 2, rf, _glow_material("splash", 1.0))
    ang = np.linspace(0, 2 * math.pi, SEG, endpoint=False)

    ND = 2600                               # rain streaks, in a box that travels with the camera
    drops = np.random.default_rng(3).uniform(0, 1, (ND, 3))
    df = [(4 * k, 4 * k + 1, 4 * k + 2, 4 * k + 3) for k in range(ND)]
    rain = _mesh(sc, "rain", ND * 4, df, _glow_material("raindrop", 1.0))

    cover, flash, stars, where = _sky(sc)
    cam = C.camera(sc, (0, 0, 2), (0, 20, 0), lens=22, clip_end=6000)
    # the veils: dark water at the first join, glowing spray at the second
    f = ctx.f
    t0, t1 = ctx.scene.start, ctx.scene.end
    for name, colour, peak, mid, lead, tail in (("deep", (0.02, 0.12, 0.3), 0.06, EV["under"], 0.75, 0.75),
                                                ("spray", (0.12, 0.6, 1.0), 0.45, EV["spray"], 0.7, 1.1)):
        if t0 - 1.5 < mid < t1 + 1.5:
            keys = []
            for k in range(1, ctx.n + 1):
                d = ctx.t(k) - mid
                x = 1.0 - (abs(d) - 0.3) / ((lead if d < 0 else tail) - 0.3)
                keys.append((k, peak * P.smooth(x)))
            P.screen_fill(cam, name, colour, keys, dist=0.2)

    if ctx.scene.name == "calm":
        for body, size, y, ev, strength, spacing_ in ((TITLE, 0.085, 0.07, "title_in", 2.0, 1.4),
                                                      (SUBTITLE, 0.028, -0.005, "sub_in", 1.0, 1.15)):
            P.title(cam, body, size=size, dist=1.0, y=y, color=(0.8, 0.93, 1.0), spacing=spacing_,
                    keys=[(1, 0.0), (f(EV[ev]), 0.0), (f(EV[ev] + 1.2), strength)])

    def update(scene, *_):
        t = ctx.t(scene.frame_current)
        pos, target = camera_state(t)
        C.aim(cam, pos, target)

        x, y = ox + 0.0, oy + pos.y
        dx, dy, z = wave_field(x, y, t, spacing)
        gy, gz, gg = great_wave(x, y, t)
        s = swell(t)
        crest = np.clip((z / (0.85 * s ** 1.15 + 0.03) - 0.55) / 0.9, 0.0, 1.0) ** 2
        patch = np.clip(0.5 + 0.8 * np.sin(x / 7.3 + t * 0.4) * np.sin(y / 11.0 - t * 0.7), 0.0, 1.0)
        life = curve(t, [(0, 0.02), (EV["rain_in"], 0.05), (EV["under"], 0.35), (19.0, 1.0), (EV["spray"], 1.0),
                         (EV["stars"], 0.3), (40, 0.22)])
        glow = life * (0.9 * crest * patch + 0.004) + gg
        _put(sea, np.stack([x + dx, y + dy + gy, z + gz], -1), glow)

        co = np.full((NS, 2, SEG, 3), -100.0)
        lev = np.zeros((NS, 2, SEG))
        sp = splashes(t)[:NS]
        if sp:
            q = np.array(sp)
            n = len(q)
            for j, rad in enumerate((q[:, 2], q[:, 2] + 0.012 + 0.03 * q[:, 2])):
                px = q[:, 0, None] + rad[:, None] * np.cos(ang)
                py = q[:, 1, None] + rad[:, None] * np.sin(ang)
                wx, wy, wz = wave_field(px, py, t, spacing=0.12)
                co[:n, j] = np.stack([px, py, wz + 0.02], -1)
                lev[:n, j] = q[:, 3, None]
        _put(rings, co.reshape(-1, 3), lev.reshape(-1))

        amt = rain_amount(t)
        live = int(ND * amt)
        v = np.full((ND, 4, 3), -100.0)
        if live:
            d = drops[:live]
            px = (d[:, 0] - 0.5) * 24.0
            py = pos.y + 1.2 + np.mod(d[:, 1] * 26.0 - pos.y, 26.0)
            pz = pos.z - 5.0 + np.mod(d[:, 2] * 12.0 - 9.0 * t, 12.0)
            for k, (ex, ez) in enumerate(((-0.0016, 0.0), (0.0016, 0.0), (0.0016, 0.35), (-0.0016, 0.35))):
                v[:live, k] = np.stack([px + ex + ez * 0.08, py, pz + ez], -1)
        bright, direction = lightning(t)
        _put(rain, v.reshape(-1, 3), np.full(ND * 4, 0.03 + 0.12 * bright))

        cover.default_value = curve(t, [(0, 0.8), (EV["rain_out"], 1.0), (EV["stars"] + 1.5, 0.12)])
        stars.default_value = curve(t, [(0, 0.12), (EV["rain_in"] + 4, 0.0), (EV["rain_out"], 0.0), (EV["stars"] + 2, 1.0)])
        flash.default_value = bright
        for axis, value in enumerate(direction):
            where.inputs[axis].default_value = value

    bpy.app.handlers.frame_change_pre.clear()
    bpy.app.handlers.frame_change_pre.append(update)
    update(sc)
