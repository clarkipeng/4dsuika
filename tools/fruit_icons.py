"""Renders the 11 HUD fruit icons (resources/icons/fruit_NN_name.png, 128 px, transparent).

Blender 4.2+, from the repo root:
    blender -b --factory-startup -P tools/fruit_icons.py -- resources/icons [name ...]

Each fruit is built from three parametric pieces: a surface of revolution (lathe),
a blade (leaf, calyx, crown) and a tube (stem), lit by one soft sun from the upper
left front plus a faint cool rim, framed by its bounding box so every icon fills its
square. Colours are the game's FruitUiColor (src/4d_game/game.hpp); order and names
follow the Fruit enum (src/4d_game/fruit.hpp).
"""
import math
import os
import sys

import bmesh
import bpy
from mathutils import Euler, Vector

SIZE = 128
SAMPLES = 160

COLORS = {  # the game's FruitUiColor (sRGB)
    "cherry": (0.82, 0.08, 0.12), "strawberry": (0.95, 0.15, 0.20), "grape": (0.38, 0.18, 0.78),
    "dekopon": (0.95, 0.48, 0.05), "persimmon": (0.90, 0.30, 0.08), "apple": (0.86, 0.18, 0.08),
    "pear": (0.70, 0.78, 0.20), "peach": (0.95, 0.42, 0.42), "pineapple": (0.95, 0.68, 0.12),
    "melon": (0.50, 0.70, 0.28), "watermelon": (0.16, 0.48, 0.16),
}
ORDER = list(COLORS)
LEAF = (0.22, 0.62, 0.16)
STEM = (0.36, 0.22, 0.10)
TAU = 2 * math.pi


def lin(c):
    return tuple(v ** 2.2 for v in c)


# ----------------------------------------------------------------- shader nodes
def node(nt, kind):
    return nt.nodes.new(kind)


def math_node(nt, op, a, b=None):
    n = nt.nodes.new("ShaderNodeMath")
    n.operation = op
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            n.inputs[i].default_value = x
        else:
            nt.links.new(x, n.inputs[i])
    return n.outputs[0]


def uv_xy(nt):
    sep = node(nt, "ShaderNodeSeparateXYZ")
    nt.links.new(node(nt, "ShaderNodeUVMap").outputs["UV"], sep.inputs["Vector"])
    return sep.outputs["X"], sep.outputs["Y"]


def object_coords(nt):
    return node(nt, "ShaderNodeTexCoord").outputs["Object"]


def noise(nt, scale, detail=3.0):
    n = node(nt, "ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    nt.links.new(object_coords(nt), n.inputs["Vector"])
    return n.outputs["Fac"]


def ramp(nt, fac, stops):
    r = node(nt, "ShaderNodeValToRGB")
    els = r.color_ramp.elements
    els.remove(els[1])
    for i, (pos, col) in enumerate(stops):
        e = els[0] if i == 0 else els.new(pos)
        e.position = pos
        e.color = (*lin(col), 1)
    nt.links.new(fac, r.inputs["Fac"])
    return r.outputs["Color"]


def material(name, color, rough=0.4, coat=0.0, sss=0.0, bump=None, color_node=None):
    """Principled material; bump(nt) -> (height socket, strength), color_node(nt) -> colour socket."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = node(nt, "ShaderNodeOutputMaterial")
    bsdf = node(nt, "ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    bsdf.inputs["Base Color"].default_value = (*lin(color), 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Coat Weight"].default_value = coat
    bsdf.inputs["Coat Roughness"].default_value = 0.12
    bsdf.inputs["Subsurface Weight"].default_value = sss
    bsdf.inputs["Subsurface Radius"].default_value = (0.6, 0.25, 0.15)
    bsdf.inputs["Subsurface Scale"].default_value = 0.12
    if color_node:
        nt.links.new(color_node(nt), bsdf.inputs["Base Color"])
    if bump:
        height, strength = bump(nt)
        b = node(nt, "ShaderNodeBump")
        b.inputs["Strength"].default_value = strength
        b.inputs["Distance"].default_value = 0.05
        nt.links.new(height, b.inputs["Height"])
        nt.links.new(b.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def pebble(scale, strength):
    return lambda nt: (noise(nt, scale, 2), strength)


def leaf_mat():
    return material("leaf", LEAF, rough=0.45, sss=0.25, coat=0.15, bump=pebble(40, 0.15),
                    color_node=lambda nt: ramp(nt, noise(nt, 6, 2), [(0.0, (0.16, 0.5, 0.12)), (1.0, (0.36, 0.72, 0.2))]))


def stem_mat():
    return material("stem", STEM, rough=0.7, bump=pebble(80, 0.3))


# ----------------------------------------------------------------- geometry
def smoothstep(a, b, x):
    k = min(max((x - a) / (b - a), 0.0), 1.0)
    return k * k * (3 - 2 * k)


def surf(name, f, mat, nu=64, nv=48):
    """Closed surface from f(t, phi) -> Vector, t in [0, pi] pole to pole, phi in [0, 2pi); UV = (phi, t)."""
    verts, uvs, faces = [], [], []
    for j in range(nv + 1):
        for i in range(nu):
            verts.append(f(math.pi * j / nv, TAU * i / nu))
            uvs.append((i / nu, 1 - j / nv))
    for j in range(nv):
        for i in range(nu):
            a, b = j * nu + i, j * nu + (i + 1) % nu
            faces.append((a, b, b + nu, a + nu))
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    layer = me.uv_layers.new(name="UV")
    for li, loop in enumerate(me.loops):
        layer.data[li].uv = uvs[loop.vertex_index]
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(mat)
    return ob


def lathe(name, mat, g, sz=1.0, sx=1.0, dent=0.0, dent_w=0.3, bottom=0.0, extra=None, **kw):
    """Body of revolution: radius profile g(z) for z in [-1, 1], scaled sx/sz, dented at the top (and bottom)."""
    def f(t, phi):
        z = -math.cos(t)
        r = math.sin(t) * g(z) * sx
        h = z * sz + (-dent if z > 0 else bottom) * math.exp(-(r / dent_w) ** 2)
        p = Vector((r * math.cos(phi), r * math.sin(phi), h))
        return extra(p, t, phi) if extra else p
    return surf(name, f, mat, **kw)


def ball(name, mat, c, r, squash=1.0):
    ob = lathe(name, mat, lambda z: 1.0, sx=r, sz=r * squash, nu=32, nv=24)
    ob.location = c
    return ob


def blade(name, mat, length, width, bend=0.0, thick=0.28, radial=False):
    """A leaf pointing +z from the origin. Flat leaf: wide in x, curling toward -y (faces the camera).
    radial: wide in y, curling toward +x, so after tilting about y it droops outward."""
    def f(t, phi):
        s = (1 - math.cos(t)) / 2
        w = width * math.sin(t) ** 0.8 * (0.55 + 1.8 * s * (1 - s)) * 0.9
        a, b = w * math.cos(phi), thick * w * math.sin(phi)
        if radial:
            return Vector((b + bend * s * s * length, a, length * s))
        return Vector((a, b - bend * s * s * length, length * s))
    return surf(name, f, mat, nu=24, nv=24)


def radial(ob, a, tilt_deg, loc):
    """Point a radial blade out at azimuth a, tilted tilt_deg from straight up, rooted at loc."""
    ob.location = loc
    ob.rotation_euler = Euler((0, math.radians(tilt_deg), a), "XYZ")
    return ob


def flat(ob, loc, tilt_deg):
    ob.location = loc
    ob.rotation_euler = Euler((0, math.radians(tilt_deg), 0), "XYZ")
    return ob


def tube(name, mat, pts, r0):
    """A thin round tube along the quadratic Bezier through three points."""
    p0, p1, p2 = (Vector(p) for p in pts)
    at = lambda s: (1 - s) ** 2 * p0 + 2 * s * (1 - s) * p1 + s * s * p2

    def f(t, phi):
        s = (1 - math.cos(t)) / 2
        tan = (at(min(s + 0.01, 1)) - at(max(s - 0.01, 0))).normalized()
        n1 = tan.cross(Vector((0, 1, 0))).normalized()
        n2 = tan.cross(n1)
        rad = r0 * (1 - 0.35 * s) * math.sin(t) ** 0.35
        return at(s) + rad * (math.cos(phi) * n1 + math.sin(phi) * n2)
    return surf(name, f, mat, nu=14, nv=24)


# ----------------------------------------------------------------- the fruits
def cherry():
    c = COLORS["cherry"]
    m = material("cherry", c, rough=0.18, coat=0.9, sss=0.25,
                 color_node=lambda nt: ramp(nt, noise(nt, 2.5, 1), [(0.0, (0.62, 0.04, 0.08)), (1.0, c)]))
    joint = (0.0, 0.0, 1.05)
    for x, lift in ((-0.52, 0.0), (0.55, 0.06)):
        ob = lathe("cherry", m, lambda z: 1.0 - 0.06 * z, sx=0.52, sz=0.48, dent=0.2, dent_w=0.18, nu=48, nv=32)
        ob.location = (x, 0, -0.38 + lift)
        tube("stem", stem_mat(), [(x * 0.9, 0, 0.0 + lift), (x * 0.5, 0, 0.55), joint], 0.032)
    flat(blade("leaf", leaf_mat(), 0.95, 0.3, bend=0.25), (0.02, 0, 1.0), 62)


def strawberry():
    c = COLORS["strawberry"]
    m = material("strawberry", c, rough=0.3, coat=0.5, sss=0.3,
                 color_node=lambda nt: ramp(nt, noise(nt, 3, 1), [(0.0, (0.78, 0.07, 0.12)), (1.0, (1.0, 0.25, 0.28))]))
    g = lambda z: 0.32 + 0.68 * smoothstep(-1.0, 0.35, z) ** 0.8 - 0.07 * smoothstep(0.7, 1.0, z)
    lathe("strawberry", m, g, sx=0.9, dent=0.12, dent_w=0.35)
    seed = material("seed", (0.98, 0.84, 0.35), rough=0.35)
    golden = math.pi * (3 - math.sqrt(5))
    n = 40
    for k in range(n):
        t = math.acos(1 - 2 * (k + 0.5) / n)
        phi = k * golden
        z = -math.cos(t)
        if z > 0.8 or z < -0.85:
            continue
        r = math.sin(t) * g(z) * 0.9
        nrm = Vector((math.cos(phi), math.sin(phi), -0.2)).normalized()
        if nrm.y > 0.3:
            continue
        sd = ball("seed", seed, Vector((r * math.cos(phi), r * math.sin(phi), z)) + nrm * 0.012, 0.05, 1.55)
        sd.rotation_euler = nrm.to_track_quat("Z", "Y").to_euler()
    lm = leaf_mat()
    for k in range(7):
        a = k * TAU / 7 + 0.3
        radial(blade("calyx", lm, 0.6, 0.2, bend=0.25, radial=True), a, 80 + 12 * (k % 2),
               (0.18 * math.cos(a), 0.18 * math.sin(a), 0.9))
    tube("stem", lm, [(0, 0, 0.92), (0.03, 0, 1.15), (0.12, 0, 1.35)], 0.05)


def grape():
    c = COLORS["grape"]
    m = material("grape", c, rough=0.22, coat=0.8, sss=0.3,
                 color_node=lambda nt: ramp(nt, noise(nt, 2, 1), [(0.0, (0.25, 0.1, 0.55)), (1.0, (0.5, 0.28, 0.9))]))
    back = material("grape_back", (0.28, 0.12, 0.6), rough=0.3, coat=0.5)
    R = 0.3
    rows = [[-1.5, -0.5, 0.5, 1.5], [-1.0, 0.0, 1.0], [-0.5, 0.5], [0.0]]
    for j, row in enumerate(rows):
        for i, x in enumerate(row):
            ball("grape", m, (x * R * 1.78, -0.05 * (i % 2), 0.55 - j * R * 1.6), R)
    for j, row in enumerate(rows[:3]):
        for x in row[::2]:
            ball("grape", back, (x * R * 1.6 + 0.12, 0.42, 0.45 - j * R * 1.5), R * 0.95)
    tube("stem", stem_mat(), [(0, 0, 0.75), (0.02, 0, 1.0), (0.14, 0, 1.2)], 0.05)
    flat(blade("leaf", leaf_mat(), 0.95, 0.4, bend=0.2), (0.0, -0.1, 0.95), -70)


def dekopon():
    c = COLORS["dekopon"]
    m = material("dekopon", c, rough=0.42, coat=0.35, sss=0.3, bump=pebble(70, 0.5),
                 color_node=lambda nt: ramp(nt, noise(nt, 3, 1), [(0.0, (0.88, 0.38, 0.03)), (1.0, (1.0, 0.58, 0.1))]))
    lathe("dekopon", m, lambda z: 1.0, sz=0.82)
    ball("neck", m, (0, 0, 0.74), 0.36, 0.95)   # the dekopon bump
    tube("stem", stem_mat(), [(0, 0, 1.0), (0.01, 0, 1.08), (0.04, 0, 1.15)], 0.045)
    flat(blade("leaf", leaf_mat(), 0.8, 0.28, bend=0.3), (0.0, 0, 1.0), 80)


def persimmon():
    c = COLORS["persimmon"]
    m = material("persimmon", c, rough=0.22, coat=0.7, sss=0.35, bump=pebble(30, 0.06),
                 color_node=lambda nt: ramp(nt, noise(nt, 2.2, 1), [(0.0, (0.82, 0.2, 0.05)), (1.0, (0.98, 0.42, 0.1))]))

    def square(p, t, phi):
        k = 1 + 0.045 * math.cos(4 * phi)
        return Vector((p.x * k, p.y * k, p.z))
    lathe("persimmon", m, lambda z: 1.0, sz=0.74, dent=0.1, dent_w=0.4, extra=square)
    cm = material("calyx", (0.3, 0.6, 0.15), rough=0.5, sss=0.2)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        radial(blade("calyx", cm, 0.55, 0.36, bend=0.4, thick=0.18, radial=True), a, 78,
               (0.05 * math.cos(a), 0.05 * math.sin(a), 0.7))
    tube("stem", stem_mat(), [(0, 0, 0.68), (0, 0, 0.82), (0.03, 0, 0.95)], 0.05)


def apple():
    c = COLORS["apple"]

    def color(nt):
        u, _ = uv_xy(nt)
        streak = math_node(nt, "SINE", math_node(nt, "MULTIPLY", u, TAU * 24))
        k = math_node(nt, "ADD", math_node(nt, "MULTIPLY", streak, 0.07), math_node(nt, "MULTIPLY", noise(nt, 4, 2), 0.7))
        return ramp(nt, k, [(0.0, (0.62, 0.07, 0.05)), (0.5, c), (1.0, (0.98, 0.42, 0.08))])
    m = material("apple", c, rough=0.2, coat=0.8, sss=0.2, color_node=color, bump=pebble(60, 0.04))
    lathe("apple", m, lambda z: 1.0 + 0.1 * z - 0.12 * z * z, sz=0.88, dent=0.28, dent_w=0.3, bottom=0.1)
    tube("stem", stem_mat(), [(0, 0, 0.4), (0.02, 0, 0.72), (0.09, 0, 0.98)], 0.045)
    flat(blade("leaf", leaf_mat(), 0.85, 0.32, bend=0.2), (0.07, 0, 0.78), 62)


def pear():
    c = COLORS["pear"]
    m = material("pear", c, rough=0.4, coat=0.35, sss=0.3, bump=pebble(90, 0.12),
                 color_node=lambda nt: ramp(nt, noise(nt, 3, 2), [(0.0, (0.55, 0.68, 0.14)), (1.0, (0.86, 0.85, 0.28))]))
    lean = lambda p, t, phi: Vector((p.x + 0.08 * max(p.z, 0) ** 2, p.y, p.z))
    lathe("pear", m, lambda z: 0.44 + 0.56 * (1 - smoothstep(-0.55, 0.7, z)) ** 0.9, sz=1.15, sx=0.9,
          dent=0.08, dent_w=0.15, extra=lean)
    tube("stem", stem_mat(), [(0.08, 0, 1.1), (0.14, 0, 1.3), (0.28, 0, 1.45)], 0.04)
    flat(blade("leaf", leaf_mat(), 0.75, 0.28, bend=0.2), (0.12, 0, 1.2), 62)


def peach():
    c = COLORS["peach"]

    def color(nt):
        sep = node(nt, "ShaderNodeSeparateXYZ")
        nt.links.new(object_coords(nt), sep.inputs["Vector"])
        k = math_node(nt, "ADD", math_node(nt, "MULTIPLY", sep.outputs["Z"], 0.6), math_node(nt, "MULTIPLY", noise(nt, 2.5, 2), 0.5))
        return ramp(nt, k, [(0.0, (0.92, 0.3, 0.32)), (0.5, c), (1.0, (1.0, 0.72, 0.4))])
    m = material("peach", c, rough=0.55, coat=0.15, sss=0.4, color_node=color, bump=pebble(160, 0.25))

    def seam(p, t, phi):   # the peach's cleft down one side
        k = 1 - 0.1 * math.exp(-((phi - math.pi) / 0.22) ** 2) * math.sin(t)
        return Vector((p.x * k, p.y * k, p.z))
    lathe("peach", m, lambda z: 1.0 + 0.03 * z, sz=0.94, dent=0.16, dent_w=0.25, extra=seam)
    tube("stem", stem_mat(), [(0, 0, 0.7), (0.02, 0, 0.85), (0.06, 0, 0.95)], 0.045)
    flat(blade("leaf", leaf_mat(), 0.9, 0.3, bend=0.15), (0.04, 0, 0.82), 70)


def pineapple():
    c = COLORS["pineapple"]

    def lattice(nt):   # diamonds: two diagonal sine waves in UV space
        u, v = uv_xy(nt)
        wave = lambda sign: math_node(nt, "SINE", math_node(nt, "MULTIPLY", math_node(
            nt, "ADD" if sign > 0 else "SUBTRACT", math_node(nt, "MULTIPLY", u, 9), math_node(nt, "MULTIPLY", v, 4.5)), TAU))
        return math_node(nt, "MULTIPLY", wave(1), wave(-1))
    m = material("pineapple", c, rough=0.5, coat=0.2, sss=0.25, bump=lambda nt: (lattice(nt), 1.2),
                 color_node=lambda nt: ramp(nt, lattice(nt), [(0.0, (0.72, 0.4, 0.04)), (0.55, c), (1.0, (1.0, 0.82, 0.3))]))
    lathe("pineapple", m, lambda z: 1.0 - 0.1 * z * z, sz=1.12, sx=0.8)
    lm = leaf_mat()
    for ring, (n, ln, tilt, z0) in enumerate([(9, 0.95, 62, 1.0), (7, 1.2, 30, 1.02), (5, 0.95, 12, 1.05)]):
        for k in range(n):
            a = (k + 0.5 * ring) * TAU / n
            radial(blade("crown", lm, ln, 0.17, bend=0.1 * (1 + ring), thick=0.22, radial=True), a, tilt,
                   (0.08 * math.cos(a), 0.08 * math.sin(a), z0))


def melon():
    c = COLORS["melon"]

    def edge(nt):   # distance to the nearest cell edge: the net
        v = node(nt, "ShaderNodeTexVoronoi")
        v.feature = "DISTANCE_TO_EDGE"
        v.inputs["Scale"].default_value = 9
        nt.links.new(object_coords(nt), v.inputs["Vector"])
        return v.outputs["Distance"]
    m = material("melon", c, rough=0.45, coat=0.25, sss=0.2,
                 bump=lambda nt: (math_node(nt, "SUBTRACT", 0.0, math_node(nt, "MINIMUM", edge(nt), 0.14)), 0.8),
                 color_node=lambda nt: ramp(nt, edge(nt), [(0.0, (0.88, 0.9, 0.62)), (0.09, (0.8, 0.86, 0.55)), (0.16, c)]))
    lathe("melon", m, lambda z: 1.0, sz=0.92, dent=0.06, dent_w=0.3)
    tube("stem", stem_mat(), [(0, 0, 0.88), (0.0, 0, 1.0), (0.06, 0, 1.1)], 0.07)


def watermelon():
    def color(nt):
        u, _ = uv_xy(nt)
        wob = math_node(nt, "MULTIPLY", noise(nt, 2.5, 2), 0.35)
        s = math_node(nt, "SINE", math_node(nt, "MULTIPLY", math_node(nt, "ADD", math_node(nt, "MULTIPLY", u, 8), wob), TAU))
        return ramp(nt, s, [(0.0, (0.09, 0.3, 0.1)), (0.55, (0.16, 0.48, 0.16)), (0.85, (0.45, 0.72, 0.3))])
    m = material("watermelon", COLORS["watermelon"], rough=0.3, coat=0.35, sss=0.1, color_node=color, bump=pebble(50, 0.03))
    lathe("watermelon", m, lambda z: 1.0, sz=0.9, dent=0.08, dent_w=0.3, bottom=0.04)
    tube("stem", stem_mat(), [(0, 0, 0.82), (0.0, 0, 0.95), (0.08, 0, 1.05)], 0.07)


FRUITS = {n: globals()[n] for n in ORDER}


# ----------------------------------------------------------------- scene
def setup_scene():
    sc = bpy.context.scene
    for ob in list(sc.objects):   # the factory startup cube
        bpy.data.objects.remove(ob)
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = False
    sc.cycles.filter_width = 1.6
    sc.render.resolution_x = sc.render.resolution_y = SIZE
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (0.72, 0.66, 0.78, 1)
    bg.inputs["Strength"].default_value = 0.75
    sc.world = w
    key = bpy.data.objects.new("key", bpy.data.lights.new("key", "SUN"))   # upper left front
    key.data.energy, key.data.angle, key.data.color = 3.4, math.radians(24), (1.0, 0.95, 0.88)
    key.rotation_euler = Vector((0.55, 0.45, -0.7)).to_track_quat("-Z", "Y").to_euler()
    rim = bpy.data.objects.new("rim", bpy.data.lights.new("rim", "SUN"))   # faint cool back light
    rim.data.energy, rim.data.angle, rim.data.color = 1.4, math.radians(30), (0.8, 0.85, 1.0)
    rim.rotation_euler = Vector((-0.55, -0.6, -0.35)).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.rotation_euler = (math.radians(90 - 20), 0, 0)   # looks along +y, 20 degrees down
    for o in (key, rim, cam):
        sc.collection.objects.link(o)
    sc.camera = cam
    return cam


def frame(cam):
    """Centre the camera on the fruit's bounding box and fit it to the square."""
    rot = cam.matrix_world.to_3x3()
    right, up, fwd = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0)), rot @ Vector((0, 0, -1))
    xs, ys = [], []
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH":
            for v in ob.data.vertices:
                w = ob.matrix_world @ v.co
                xs.append(w.dot(right))
                ys.append(w.dot(up))
    cam.location = right * (min(xs) + max(xs)) / 2 + up * (min(ys) + max(ys)) / 2 - fwd * 20
    cam.data.ortho_scale = max(max(xs) - min(xs), max(ys) - min(ys)) * 1.07


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(args[0])
    os.makedirs(out, exist_ok=True)
    cam = setup_scene()
    for name in args[1:] or ORDER:
        FRUITS[name]()
        bpy.context.view_layer.update()
        frame(cam)
        bpy.context.scene.render.filepath = os.path.join(out, "fruit_%02d_%s.png" % (ORDER.index(name), name))
        bpy.ops.render.render(write_still=True)
        for ob in list(bpy.context.scene.objects):
            if ob.name not in ("key", "rim", "cam"):
                bpy.data.objects.remove(ob)
        for me in [m for m in bpy.data.meshes if m.users == 0]:
            bpy.data.meshes.remove(me)


main()
