"""Renders the 11 HUD fruit icons (resources/icons/fruit_NN_name.png, 128 px, transparent).

Blender 4.2+, from the repo root:
    blender -b --factory-startup -P tools/fruit_icons.py -- resources/icons [name ...]

Low poly, like the bowl's world (resources/shaders/world4d.glsl): every fruit is a few dozen
flat-shaded triangles with one colour per face (a small seeded jitter and a top-to-bottom
tint), warm matte (roughness 1, no specular, no coat, no rim light), lit by one warm sun
from the upper left front over a warm ambient. Each fruit is built from three parametric
pieces: a surface of revolution (lathe), a blade (leaf, calyx, crown) and a tube (stem), all
through `surf`, the single triangulated-mesh builder. Colours are the game's FruitUiColor
(src/4d_game/game.hpp); order and names follow the Fruit enum (src/4d_game/fruit.hpp).

Framing is by the fruit BODY, never the whole bounding box: the camera is centred on the body
(the pieces built with body=True) and the square is SPAN body radii wide, where the body
radius is sqrt(half width * half height). So a body is the same size in every icon, a tall
pear or a crowned pineapple does not shrink, and leaves or crowns may be cropped by the edge.
The game draws an icon SPAN * r wide for a body of radius r (kIconSpan in game.hpp).
"""
import math
import os
import random
import sys

import bmesh
import bpy
from mathutils import Euler, Vector

SIZE = 128
SAMPLES = 48
SPAN = 3.0   # the square is this many body radii wide (kIconSpan in src/4d_game/game.hpp)

COLORS = {  # the game's FruitUiColor (sRGB)
    "cherry": (0.82, 0.08, 0.12), "strawberry": (0.95, 0.15, 0.20), "grape": (0.38, 0.18, 0.78),
    "dekopon": (0.95, 0.48, 0.05), "persimmon": (0.90, 0.30, 0.08), "apple": (0.86, 0.18, 0.08),
    "pear": (0.70, 0.78, 0.20), "peach": (0.95, 0.42, 0.42), "pineapple": (0.95, 0.68, 0.12),
    "melon": (0.50, 0.70, 0.28), "watermelon": (0.16, 0.48, 0.16),
}
ORDER = list(COLORS)
LEAF = (0.22, 0.62, 0.16)
LEAF_TOP = (0.4, 0.78, 0.25)
STEM = (0.36, 0.22, 0.10)
TAU = 2 * math.pi
rng = random.Random(4)
MATTE = None


def lin(c):
    return tuple(v ** 2.2 for v in c)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def paint(base, top=None, z0=-1.0, z1=1.0, jit=0.07):
    """Face colour: base (or base -> top over z0..z1 of the face centre) times a seeded jitter."""
    def shade(c, band, k):
        col = mix(base, top, min(max((c.z - z0) / (z1 - z0), 0.0), 1.0)) if top else base
        s = 1 + rng.uniform(-jit, jit)
        return tuple(min(v * s, 1.0) for v in col)
    return shade


def matte():
    """One warm matte material: the face colours, roughness 1, no specular, no coat."""
    m = bpy.data.materials.new("matte")
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    col = nt.nodes.new("ShaderNodeVertexColor")
    col.layer_name = "col"
    bsdf.inputs["Roughness"].default_value = 1.0
    bsdf.inputs["Specular IOR Level"].default_value = 0.0
    nt.links.new(col.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return m


# ----------------------------------------------------------------- geometry
def smoothstep(a, b, x):
    k = min(max((x - a) / (b - a), 0.0), 1.0)
    return k * k * (3 - 2 * k)


def surf(name, f, shade, nu=10, nv=6, body=False):
    """Closed, flat-shaded triangle mesh from f(t, phi) -> Vector, t in [0, pi] pole to pole,
    phi in [0, 2pi). nv-1 rings of nu vertices, every other ring turned half a step, so the
    bands are triangles. shade(face centre, band, k) -> sRGB colour of each face."""
    ring = lambda j, i: f(math.pi * j / nv, TAU * (i + 0.5 * (j % 2)) / nu)
    verts = [f(0.0, 0.0), f(math.pi, 0.0)]
    for j in range(1, nv):
        verts += [ring(j, i) for i in range(nu)]
    idx = lambda j, i: 2 + (j - 1) * nu + i % nu
    faces, tags = [], []
    for i in range(nu):
        faces.append((0, idx(1, i), idx(1, i + 1)))
        tags.append((0, i))
        faces.append((idx(nv - 1, i), idx(nv - 1, i + 1), 1))
        tags.append((nv - 1, i))
    for j in range(1, nv - 1):
        for i in range(nu):
            if j % 2:
                faces += [(idx(j, i), idx(j + 1, i + 1), idx(j + 1, i)), (idx(j, i), idx(j, i + 1), idx(j + 1, i + 1))]
            else:
                faces += [(idx(j, i), idx(j + 1, i), idx(j, i + 1)), (idx(j, i + 1), idx(j + 1, i), idx(j + 1, i + 1))]
            tags += [(j, 2 * i), (j, 2 * i + 1)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    layer = me.color_attributes.new("col", "FLOAT_COLOR", "CORNER")
    for p, (band, k) in zip(me.polygons, tags):
        p.use_smooth = False
        c = (*lin(shade(p.center, band, k)), 1)
        for li in p.loop_indices:
            layer.data[li].color = c
    ob = bpy.data.objects.new(name, me)
    bpy.context.collection.objects.link(ob)
    me.materials.append(MATTE)
    ob["body"] = body
    return ob


def lathe(name, shade, g, sz=1.0, sx=1.0, dent=0.0, dent_w=0.3, bottom=0.0, extra=None, **kw):
    """Body of revolution: radius profile g(z) for z in [-1, 1], scaled sx/sz, dented at the top (and bottom)."""
    def f(t, phi):
        z = -math.cos(t)
        r = math.sin(t) * g(z) * sx
        h = z * sz + (-dent if z > 0 else bottom) * math.exp(-(r / dent_w) ** 2)
        p = Vector((r * math.cos(phi), r * math.sin(phi), h))
        return extra(p, t, phi) if extra else p
    return surf(name, f, shade, **kw)


def ball(name, shade, c, r, squash=1.0, nu=8, nv=5, body=False):
    ob = lathe(name, shade, lambda z: 1.0, sx=r, sz=r * squash, nu=nu, nv=nv, body=body)
    ob.location = c
    return ob


def blade(name, shade, length, width, bend=0.0, thick=0.28, radial=False):
    """A leaf pointing +z from the origin: six sides, four rings. Flat leaf: wide in x, curling toward -y
    (faces the camera). radial: wide in y, curling toward +x, so after tilting about y it droops outward."""
    def f(t, phi):
        s = (1 - math.cos(t)) / 2
        w = width * math.sin(t) ** 0.8 * (0.55 + 1.8 * s * (1 - s)) * 0.9
        a, b = w * math.cos(phi), thick * w * math.sin(phi)
        if radial:
            return Vector((b + bend * s * s * length, a, length * s))
        return Vector((a, b - bend * s * s * length, length * s))
    return surf(name, f, shade, nu=6, nv=4)


def leafy(name, length, width, **kw):
    return blade(name, paint(LEAF, LEAF_TOP, 0, length, 0.12), length, width, **kw)


def radial(ob, a, tilt_deg, loc):
    """Point a radial blade out at azimuth a, tilted tilt_deg from straight up, rooted at loc."""
    ob.location = loc
    ob.rotation_euler = Euler((0, math.radians(tilt_deg), a), "XYZ")
    return ob


def flat(ob, loc, tilt_deg):
    ob.location = loc
    ob.rotation_euler = Euler((0, math.radians(tilt_deg), 0), "XYZ")
    return ob


def tube(name, pts, r0):
    """A thin five-sided stem along the quadratic Bezier through three points."""
    p0, p1, p2 = (Vector(p) for p in pts)
    at = lambda s: (1 - s) ** 2 * p0 + 2 * s * (1 - s) * p1 + s * s * p2

    def f(t, phi):
        s = (1 - math.cos(t)) / 2
        tan = (at(min(s + 0.01, 1)) - at(max(s - 0.01, 0))).normalized()
        n1 = tan.cross(Vector((0, 1, 0))).normalized()
        n2 = tan.cross(n1)
        rad = r0 * 1.3 * (1 - 0.35 * s) * math.sin(t) ** 0.35
        return at(s) + rad * (math.cos(phi) * n1 + math.sin(phi) * n2)
    return surf(name, f, paint(STEM, jit=0.1), nu=5, nv=4)


# ----------------------------------------------------------------- the fruits
def cherry():
    shade = paint((0.7, 0.05, 0.09), (0.95, 0.2, 0.22), -0.5, 0.5)
    joint = (0.0, 0.0, 1.0)
    for x, lift in ((-0.37, 0.0), (0.39, 0.05)):
        ob = lathe("cherry", shade, lambda z: 1.0 - 0.06 * z, sx=0.44, sz=0.42, dent=0.14, dent_w=0.16,
                   nu=9, nv=6, body=True)
        ob.location = (x, 0, -0.38 + lift)
        tube("stem", [(x * 0.9, 0, 0.0 + lift), (x * 0.5, 0, 0.5), joint], 0.03)
    flat(leafy("leaf", 0.6, 0.24, bend=0.25), (0.02, 0, 0.95), 62)


def strawberry():
    shade = paint((0.8, 0.07, 0.12), COLORS["strawberry"], -1, 0.8)
    g = lambda z: 0.3 + 0.7 * smoothstep(-1.0, 0.4, z) ** 0.8 - 0.1 * smoothstep(0.7, 1.0, z)
    lathe("strawberry", shade, g, sx=0.9, dent=0.14, dent_w=0.35, nu=9, nv=8, body=True)
    seed = paint((0.98, 0.84, 0.35), jit=0.04)
    golden = math.pi * (3 - math.sqrt(5))
    n = 34
    for k in range(n):   # flat pale diamonds lying in the skin
        t = math.acos(1 - 2 * (k + 0.5) / n)
        phi = k * golden
        z = -math.cos(t)
        if z > 0.72 or z < -0.8:
            continue
        r = math.sin(t) * g(z) * 0.9
        nrm = Vector((math.cos(phi), math.sin(phi), -0.25)).normalized()
        if nrm.y > 0.3:
            continue
        sd = ball("seed", seed, Vector((r * math.cos(phi), r * math.sin(phi), z)) + nrm * 0.005, 0.07, 1.5, nu=4, nv=2)
        sd.scale = (1, 1, 0.45)
        sd.rotation_euler = nrm.to_track_quat("Z", "Y").to_euler()
    for k in range(6):   # low-poly calyx
        a = k * TAU / 6 + 0.3
        radial(leafy("calyx", 0.5, 0.2, bend=0.25, radial=True), a, 82 + 10 * (k % 2),
               (0.16 * math.cos(a), 0.16 * math.sin(a), 0.9))
    tube("stem", [(0, 0, 0.92), (0.03, 0, 1.1), (0.1, 0, 1.25)], 0.05)


def grape():
    shade = paint((0.3, 0.12, 0.62), (0.52, 0.3, 0.9), -1.2, 1.2, jit=0.08)
    R = 0.3
    # a bunch with depth: front layer, a middle layer behind it, a layer toward the eye
    for x, y, z in [(-.3, 0, .55), (.3, 0, .55), (-.6, 0, .05), (0, 0, .05), (.6, 0, .05), (-.3, 0, -.45), (.3, 0, -.45),
                    (0, 0, -.95),
                    (-.15, .5, .35), (.4, .5, .3), (-.4, .5, -.2), (.15, .5, -.2), (0, .5, -.7),
                    (-.4, -.5, .3), (.35, -.5, .3), (0, -.5, -.25), (-.3, -.5, -.7), (.3, -.5, -.7)]:
        ball("grape", shade, (x * 1.15, y, z * 1.1), R, nu=7, nv=5, body=True)
    tube("stem", [(0, 0, 0.7), (0.02, 0, 0.95), (0.12, 0, 1.1)], 0.05)
    flat(leafy("leaf", 0.7, 0.32, bend=0.2), (0.0, -0.1, 0.8), -70)


def dekopon():
    shade = paint((0.88, 0.38, 0.03), COLORS["dekopon"], -0.8, 0.8)
    lathe("dekopon", shade, lambda z: 1.0, sz=0.82, nu=10, nv=7, body=True)
    ball("neck", shade, (0, 0, 0.74), 0.36, 0.95, nu=8, nv=4)   # the dekopon bump
    tube("stem", [(0, 0, 0.98), (0.01, 0, 1.06), (0.04, 0, 1.13)], 0.045)
    flat(leafy("leaf", 0.6, 0.24, bend=0.3), (0.0, 0, 1.0), 80)


def persimmon():
    shade = paint((0.8, 0.2, 0.05), COLORS["persimmon"], -0.7, 0.7)

    def square(p, t, phi):
        k = 1 + 0.06 * math.cos(4 * phi)
        return Vector((p.x * k, p.y * k, p.z))
    lathe("persimmon", shade, lambda z: 1.0, sz=0.74, dent=0.1, dent_w=0.4, extra=square, nu=8, nv=6, body=True)
    for k in range(4):
        a = k * math.pi / 2 + math.pi / 4
        radial(leafy("calyx", 0.5, 0.34, bend=0.4, thick=0.18, radial=True), a, 78,
               (0.05 * math.cos(a), 0.05 * math.sin(a), 0.7))
    tube("stem", [(0, 0, 0.68), (0, 0, 0.8), (0.03, 0, 0.9)], 0.05)


def apple():
    shade = paint((0.7, 0.07, 0.05), (0.97, 0.38, 0.1), -0.9, 0.9)
    lathe("apple", shade, lambda z: 1.0 + 0.1 * z - 0.12 * z * z, sz=0.88, dent=0.28, dent_w=0.3, bottom=0.1,
          nu=10, nv=7, body=True)
    tube("stem", [(0, 0, 0.4), (0.02, 0, 0.7), (0.09, 0, 0.9)], 0.045)
    flat(leafy("leaf", 0.65, 0.28, bend=0.2), (0.07, 0, 0.74), 62)


def pear():
    shade = paint((0.55, 0.68, 0.14), (0.86, 0.85, 0.28), -1.0, 1.0)
    lean = lambda p, t, phi: Vector((p.x + 0.08 * max(p.z, 0) ** 2, p.y, p.z))
    lathe("pear", shade, lambda z: 0.46 + 0.54 * (1 - smoothstep(-0.55, 0.7, z)) ** 0.9, sz=1.1, sx=1.0,
          dent=0.08, dent_w=0.15, extra=lean, nu=9, nv=8, body=True)
    tube("stem", [(0.08, 0, 1.05), (0.14, 0, 1.2), (0.26, 0, 1.3)], 0.04)
    flat(leafy("leaf", 0.55, 0.24, bend=0.2), (0.12, 0, 1.1), 62)


def peach():
    shade = paint((0.92, 0.3, 0.32), (1.0, 0.72, 0.4), -0.9, 0.9)

    def seam(p, t, phi):   # the peach's cleft down one side
        k = 1 - 0.1 * math.exp(-((phi - math.pi) / 0.3) ** 2) * math.sin(t)
        return Vector((p.x * k, p.y * k, p.z))
    lathe("peach", shade, lambda z: 1.0 + 0.03 * z, sz=0.94, dent=0.16, dent_w=0.25, extra=seam, nu=10, nv=7, body=True)
    tube("stem", [(0, 0, 0.68), (0.02, 0, 0.8), (0.06, 0, 0.9)], 0.045)
    flat(leafy("leaf", 0.65, 0.26, bend=0.15), (0.04, 0, 0.78), 70)


def pineapple():
    pale, dark = (1.0, 0.8, 0.28), (0.8, 0.45, 0.05)
    lathe("pineapple", lambda c, band, k: pale if (band + k // 2) % 2 else dark if k % 2 else COLORS["pineapple"],
          lambda z: 1.0 - 0.1 * z * z, sz=1.12, sx=0.8, nu=8, nv=8, body=True)
    for ring, (n, ln, tilt, z0) in enumerate([(7, 0.4, 62, 1.05), (5, 0.5, 28, 1.08), (3, 0.34, 10, 1.1)]):
        for k in range(n):
            a = (k + 0.5 * ring) * TAU / n
            radial(leafy("crown", ln, 0.16, bend=0.1 * (1 + ring), thick=0.22, radial=True), a, tilt,
                   (0.08 * math.cos(a), 0.08 * math.sin(a), z0))


def melon():
    shade = paint((0.8, 0.86, 0.55), COLORS["melon"], -0.9, 0.9, jit=0.08)
    lathe("melon", shade, lambda z: 1.0, sz=0.92, dent=0.06, dent_w=0.3, nu=11, nv=7, body=True)
    tube("stem", [(0, 0, 0.86), (0.0, 0, 0.95), (0.06, 0, 1.03)], 0.07)


def watermelon():
    dark, light = (0.09, 0.3, 0.1), (0.2, 0.55, 0.2)
    nu = 12
    lathe("watermelon", lambda c, band, k: dark if int(((math.atan2(c.y, c.x) / TAU) % 1) * nu) % 2 else light,
          lambda z: 1.0, sz=0.9, dent=0.08, dent_w=0.3, bottom=0.04, nu=nu, nv=7, body=True)
    tube("stem", [(0, 0, 0.8), (0.0, 0, 0.92), (0.08, 0, 1.0)], 0.07)


FRUITS = {n: globals()[n] for n in ORDER}


# ----------------------------------------------------------------- scene
def setup_scene():
    global MATTE
    sc = bpy.context.scene
    for ob in list(sc.objects):   # the factory startup cube
        bpy.data.objects.remove(ob)
    MATTE = matte()
    sc.render.engine = "CYCLES"
    sc.cycles.device = "CPU"
    sc.cycles.samples = SAMPLES
    sc.cycles.use_denoising = False
    sc.cycles.filter_width = 1.2
    sc.render.resolution_x = sc.render.resolution_y = SIZE
    sc.render.resolution_percentage = 100
    sc.render.film_transparent = True
    sc.render.image_settings.file_format = "PNG"
    sc.render.image_settings.color_mode = "RGBA"
    sc.view_settings.view_transform = "Standard"
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    bg = w.node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (1.0, 0.82, 0.66, 1)   # warm sunset ambient
    bg.inputs["Strength"].default_value = 0.8
    sc.world = w
    key = bpy.data.objects.new("key", bpy.data.lights.new("key", "SUN"))   # upper left front
    key.data.energy, key.data.angle, key.data.color = 3.0, math.radians(8), (1.0, 0.92, 0.8)
    key.rotation_euler = Vector((0.55, 0.45, -0.7)).to_track_quat("-Z", "Y").to_euler()
    cam = bpy.data.objects.new("cam", bpy.data.cameras.new("cam"))
    cam.data.type = "ORTHO"
    cam.rotation_euler = (math.radians(90 - 20), 0, 0)   # looks along +y, 20 degrees down
    for o in (key, cam):
        sc.collection.objects.link(o)
    sc.camera = cam
    return cam


def frame(cam):
    """Centre the camera on the fruit's body and make the square SPAN body radii wide."""
    rot = cam.matrix_world.to_3x3()
    right, up, fwd = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0)), rot @ Vector((0, 0, -1))
    xs, ys = [], []
    for ob in bpy.context.scene.objects:
        if ob.type == "MESH" and ob["body"]:
            for v in ob.data.vertices:
                w = ob.matrix_world @ v.co
                xs.append(w.dot(right))
                ys.append(w.dot(up))
    cam.location = right * (min(xs) + max(xs)) / 2 + up * (min(ys) + max(ys)) / 2 - fwd * 20
    cam.data.ortho_scale = SPAN * math.sqrt((max(xs) - min(xs)) / 2 * (max(ys) - min(ys)) / 2)


def main():
    args = sys.argv[sys.argv.index("--") + 1:]
    out = os.path.abspath(args[0])
    os.makedirs(out, exist_ok=True)
    cam = setup_scene()
    for name in args[1:] or ORDER:
        rng.seed(ORDER.index(name))
        FRUITS[name]()
        bpy.context.view_layer.update()
        frame(cam)
        bpy.context.scene.render.filepath = os.path.join(out, "fruit_%02d_%s.png" % (ORDER.index(name), name))
        bpy.ops.render.render(write_still=True)
        for ob in list(bpy.context.scene.objects):
            if ob.name not in ("key", "cam"):
                bpy.data.objects.remove(ob)
        for me in [m for m in bpy.data.meshes if m.users == 0]:
            bpy.data.meshes.remove(me)


main()
