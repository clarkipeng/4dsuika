"""Draws the 11 HUD fruit icons (resources/icons/fruit_NN_name.png, 128 px, transparent).

From the repo root (Pillow only, no Blender):
    UV_LINK_MODE=hardlink uv run --with pillow python tools/fruit_icons.py resources/icons [name ...]

Crisp 2D low-poly vector art in the style of the bowl's world: every fruit is a handful of
large flat polygons (8-16 facets on a body) in three or four colour planes cut from the
game's FruitUiColor (COLORS): a warm light plane toward the upper left, the fruit's own
mid-tone, a warm shadow plane and a deeper one toward the lower right. A facet's plane is
picked by its direction from the body centre (`tone`), so the light is the same on every
fruit. Polygons are rasterised at SS x supersampling and averaged down to 128 px. Order and
names follow the Fruit enum (src/4d_game/fruit.hpp).

Each fruit is drawn in body units (`Art`): the pieces added with body=True are the fruit's
body, scaled so the body radius sqrt(half width * half height) is one unit and centred. A
body unit is always 128 / SPAN pixels, so a body is the same size in every icon (the game
draws an icon SPAN * r wide for a body of radius r: kIconSpan in src/4d_game/game.hpp), and
the render fails if any piece comes within PAD px of the square's edge.
"""
import math
import os
import sys

from PIL import Image, ImageChops, ImageDraw

SIZE = 128
SS = 8
PAD = 7            # px kept clear on every side
SPAN = 3.75        # the square is this many body radii wide (kIconSpan in src/4d_game/game.hpp)
UNIT = SIZE / SPAN  # px per body radius

COLORS = {  # the game's FruitUiColor (sRGB)
    "cherry": (0.82, 0.08, 0.12), "strawberry": (0.95, 0.15, 0.20), "grape": (0.38, 0.18, 0.78),
    "dekopon": (0.95, 0.48, 0.05), "persimmon": (0.90, 0.30, 0.08), "apple": (0.86, 0.18, 0.08),
    "pear": (0.70, 0.78, 0.20), "peach": (0.95, 0.42, 0.42), "pineapple": (0.95, 0.68, 0.12),
    "melon": (0.50, 0.70, 0.28), "watermelon": (0.16, 0.48, 0.16),
}
ORDER = list(COLORS)
LEAF = (0.22, 0.62, 0.16)
STEM = (0.40, 0.24, 0.10)
LIGHT = (-0.55, 0.83)   # toward the upper left (y up)
WARM = (1.0, 0.92, 0.7)
SHADOW = (0.35, 0.08, 0.30)


def mix(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def tone(c, t):
    """The colour plane for a facet facing t (1 = into the light, -1 = away): light, mid, shadow, deep."""
    if t > 0.45:
        return mix(c, WARM, 0.28)
    if t > -0.15:
        return c
    dim = lambda k: mix(tuple(v * k for v in c), SHADOW, 0.1)
    return dim(0.8) if t > -0.65 else dim(0.62)


def facing(p, ctr=(0.0, 0.0)):
    x, y = p[0] - ctr[0], p[1] - ctr[1]
    n = math.hypot(x, y) or 1.0
    return (x * LIGHT[0] + y * LIGHT[1]) / n


class Art:
    """A stack of flat polygons in body units, y up; drawn in the order added."""

    def __init__(self):
        self.ops = []   # (points, colour, body, clip)

    def poly(self, pts, c, body=False, clip=None):
        self.ops.append(([tuple(p) for p in pts], c, body, clip))

    def fan(self, outline, hub, c, ctr=(0.0, 0.0), body=True, clip=None):
        """Triangles from hub to each outline edge, each in the plane its direction from ctr picks."""
        for a, b in zip(outline, outline[1:] + outline[:1]):
            self.poly([hub, a, b], tone(c, facing(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ctr)), body, clip)

    def gem(self, outline, hub, c, ctr=(0.0, 0.0), inner=0.5):
        """A cut-gem body: a ring of quad facets, each in the plane its direction picks, round a
        smaller centre polygon cut once into a lit half (upper left) and the mid-tone."""
        core = [(hub[0] + (x - hub[0]) * inner, hub[1] + (y - hub[1]) * inner) for x, y in outline]
        n = len(outline)
        for k in range(n):
            a, b = outline[k], outline[(k + 1) % n]
            self.poly([a, b, core[(k + 1) % n], core[k]], tone(c, facing(((a[0] + b[0]) / 2, (a[1] + b[1]) / 2), ctr)), True)
        self.poly(core, c, True)
        self.poly(halfplane(core, hub, LIGHT, -0.05), tone(c, 0.8), True)

    def stroke(self, pts, w, c):
        for a, b in zip(pts, pts[1:]):
            dx, dy = b[0] - a[0], b[1] - a[1]
            n = math.hypot(dx, dy)
            ox, oy = -dy / n * w / 2, dx / n * w / 2
            self.poly([(a[0] + ox, a[1] + oy), (b[0] + ox, b[1] + oy), (b[0] - ox, b[1] - oy), (a[0] - ox, a[1] - oy)], c)

    def leaf(self, base, deg, length, width, c=LEAF):
        """Two facets split by the midrib: light side and shadow side."""
        a = math.radians(deg)
        d, nrm = (math.cos(a), math.sin(a)), (-math.sin(a), math.cos(a))
        at = lambda s, o: (base[0] + d[0] * length * s + nrm[0] * width * o, base[1] + d[1] * length * s + nrm[1] * width * o)
        tip, up, dn = at(1, 0), at(0.45, 0.5), at(0.45, -0.5)
        lit = lambda p: facing(p, base) > 0
        for side in (up, dn):
            self.poly([base, side, tip], tone(c, 0.7 if lit(side) else -0.3))

    def star(self, ctr, n, ro, ri, rot_deg, c, yscale=1.0):
        """An n-point star of two facets per point, light and shadow."""
        pt = lambda r, k: (ctr[0] + r * math.cos(math.radians(rot_deg + k * 180 / n)),
                           ctr[1] + yscale * r * math.sin(math.radians(rot_deg + k * 180 / n)))
        for k in range(n):
            o, a, b = pt(ro, 2 * k), pt(ri, 2 * k - 1), pt(ri, 2 * k + 1)
            self.poly([ctr, a, o], tone(c, 0.7 if o[0] < ctr[0] or o[1] > ctr[1] else -0.3))
            self.poly([ctr, o, b], tone(c, -0.3))

    # ---- rasterising
    def render(self):
        pts = [p for ops in self.ops if ops[2] for p in ops[0]]
        x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
        y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
        k = 1.0 / math.sqrt((x1 - x0) / 2 * (y1 - y0) / 2)
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        big = SIZE * SS
        to_px = lambda p: ((p[0] - cx) * k * UNIT * SS + big / 2, big / 2 - (p[1] - cy) * k * UNIT * SS)
        img = Image.new("RGBA", (big, big), (0, 0, 0, 0))
        masks = {}
        for poly, c, _, clip in self.ops:
            col = tuple(round(255 * min(max(v, 0.0), 1.0)) for v in c) + (255,)
            if clip is None:
                ImageDraw.Draw(img).polygon([to_px(p) for p in poly], fill=col)
                continue
            if id(clip) not in masks:
                m = Image.new("L", (big, big), 0)
                ImageDraw.Draw(m).polygon([to_px(p) for p in clip], fill=255)
                masks[id(clip)] = m
            layer = Image.new("RGBA", (big, big), (0, 0, 0, 0))
            ImageDraw.Draw(layer).polygon([to_px(p) for p in poly], fill=col)
            layer.putalpha(ImageChops.multiply(layer.getchannel("A"), masks[id(clip)]))
            img.alpha_composite(layer)
        out = img.convert("RGBa").resize((SIZE, SIZE), Image.LANCZOS).convert("RGBA")
        l, t, r, b = out.getchannel("A").point(lambda v: 255 if v > 40 else 0).getbbox()
        if min(l, t, SIZE - r, SIZE - b) < PAD:
            raise SystemExit("silhouette within %d px of the edge: %s" % (PAD, (l, t, SIZE - r, SIZE - b)))
        return out


# ----------------------------------------------------------------- shapes
def blob(cx, cy, rx, ry, n, rot=90.0, f=None):
    """n vertices round an ellipse, the first at angle rot (degrees); f(angle) scales the radius."""
    out = []
    for k in range(n):
        a = math.radians(rot) + TAU * k / n
        s = f(a) if f else 1.0
        out.append((cx + rx * s * math.cos(a), cy + ry * s * math.sin(a)))
    return out


TAU = 2 * math.pi


def rotated(pts, deg, about=(0.0, 0.0)):
    a = math.radians(deg)
    c, s = math.cos(a), math.sin(a)
    return [(about[0] + (x - about[0]) * c - (y - about[1]) * s, about[1] + (x - about[0]) * s + (y - about[1]) * c) for x, y in pts]


def inside(pt, poly):
    x, y, hit = pt[0], pt[1], False
    for (ax, ay), (bx, by) in zip(poly, poly[1:] + poly[:1]):
        if (ay > y) != (by > y) and x < ax + (y - ay) / (by - ay) * (bx - ax):
            hit = not hit
    return hit


def halfplane(poly, p, nrm, off=0.0):
    """The part of a convex polygon with dot(q - p, nrm) >= off (Sutherland-Hodgman)."""
    d = lambda q: (q[0] - p[0]) * nrm[0] + (q[1] - p[1]) * nrm[1] - off
    out = []
    for a, b in zip(poly, poly[1:] + poly[:1]):
        da, db = d(a), d(b)
        if da >= 0:
            out.append(a)
        if (da >= 0) != (db >= 0):
            t = da / (da - db)
            out.append((a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t))
    return out


def berry(art, cx, cy, r, c):
    """A round berry of three facets, an octagon cut into light, mid and shadow, on a darker rim."""
    o = blob(cx, cy, r, r, 8, rot=22.5)
    art.poly(blob(cx, cy, r * 1.12, r * 1.12, 8, rot=22.5), mix(tuple(v * 0.55 for v in c), SHADOW, 0.1), True)
    art.poly(o, c, True)
    art.poly(halfplane(o, (cx, cy), LIGHT, 0.2 * r), tone(c, 0.8), True)
    art.poly(halfplane(o, (cx, cy), (-LIGHT[0], -LIGHT[1]), 0.3 * r), tone(c, -0.4), True)


# ----------------------------------------------------------------- the fruits
def cherry():
    a, c = Art(), COLORS["cherry"]
    joint = (0.05, 0.72)
    berries = ((-0.62, -0.35), (0.66, -0.5))
    for x, y in berries:
        a.stroke([(x * 0.9, y + 0.6), (x * 0.45, 0.45), joint], 0.1, STEM)
    for x, y in berries:
        a.gem(blob(x, y, 0.66, 0.62, 6, rot=90), (x - 0.1, y + 0.1), c, (x, y), 0.5)
    a.leaf(joint, 20, 0.75, 0.38)
    return a


def strawberry():
    a, c = Art(), COLORS["strawberry"]
    heart = lambda t: (16 * math.sin(t) ** 3 / 16.5, (13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t) + 3) / 16.5)
    o = [heart(TAU * k / 12) for k in range(12)]
    a.gem(o, (-0.05, 0.1), c, (0.0, 0.0), 0.5)
    for x, y in ((-0.55, 0.4), (0.0, 0.42), (0.55, 0.4), (-0.3, 0.05), (0.3, 0.05), (-0.62, -0.1), (0.62, -0.1), (0.0, -0.3), (-0.22, -0.62), (0.22, -0.62)):
        d = [(x - 0.06, y), (x, y + 0.09), (x + 0.06, y), (x, y - 0.09)]
        if all(inside(p, o) for p in d):
            a.poly(d, (1.0, 0.82, 0.3))
    a.star((0.0, 0.66), 5, 0.62, 0.2, 90, LEAF, yscale=0.62)
    a.poly([(-0.05, 0.66), (-0.04, 0.98), (0.08, 1.04), (0.06, 0.66)], STEM)
    return a


def grape():
    a, c = Art(), COLORS["grape"]
    spots = [(-0.5, 0.8, 0.52), (0.5, 0.82, 0.5), (-1.0, 0.1, 0.5), (0.0, 0.15, 0.55), (1.0, 0.12, 0.5),
             (-0.5, -0.6, 0.5), (0.5, -0.58, 0.52), (0.0, -1.22, 0.46)]
    for x, y, r in sorted(spots, key=lambda s: -s[1]):   # upper berries first so the lower ones overlap them
        berry(a, x, y, r, c)
    a.stroke([(0.0, 1.2), (0.02, 1.4)], 0.1, STEM)
    a.leaf((0.04, 1.3), 25, 0.8, 0.4)
    return a


def dekopon():
    a, c = Art(), COLORS["dekopon"]
    a.gem(blob(0, -0.05, 1.05, 0.88, 8, rot=90 + 22.5), (-0.1, 0.1), c, (0, -0.05), 0.52)
    a.poly([(-0.42, 0.78), (-0.3, 1.05), (0.3, 1.05), (0.42, 0.78)], tone(c, -0.2))
    a.poly([(-0.42, 0.78), (-0.3, 1.05), (0.0, 0.78)], tone(c, 0.8))
    a.poly([(0.3, 1.05), (0.42, 0.78), (0.0, 0.78)], tone(c, -0.5))
    a.stroke([(0.0, 1.02), (0.04, 1.18)], 0.12, STEM)
    a.leaf((0.04, 1.12), 20, 0.7, 0.36)
    return a


def persimmon():
    a, c = Art(), COLORS["persimmon"]
    a.gem(blob(0, -0.05, 1.22, 0.86, 8, rot=90 + 22.5), (-0.1, 0.1), c, (0, -0.05), 0.5)
    a.star((0.0, 0.5), 4, 0.78, 0.17, 45, LEAF, yscale=0.55)
    a.poly([(-0.07, 0.5), (-0.05, 0.78), (0.07, 0.8), (0.06, 0.5)], STEM)
    return a


def apple():
    a, c = Art(), COLORS["apple"]
    dent = lambda t: 1.0 - 0.3 * math.exp(-((math.degrees(t) - 90) / 20) ** 2) + 0.05 * math.sin(t)
    a.gem(blob(0, 0, 1.08, 0.98, 10, rot=90, f=dent), (-0.1, 0.05), c, (0, 0), 0.5)
    a.stroke([(0.0, 0.62), (0.05, 0.98), (0.2, 1.18)], 0.11, STEM)
    a.leaf((0.1, 1.05), 25, 0.85, 0.42)
    return a


def pear():
    a, c = Art(), COLORS["pear"]
    half = [(0.2, 1.3), (0.4, 0.8), (0.6, 0.3), (0.88, -0.18), (0.98, -0.65), (0.7, -1.05)]
    o = half + [(0.0, -1.2)] + [(-x, y) for x, y in reversed(half)]
    o = rotated(o[::-1], 6)
    a.gem(o, (-0.05, -0.1), c, (0, -0.1), 0.5)
    a.stroke([(0.1, 1.25), (0.14, 1.5), (0.28, 1.68)], 0.1, STEM)
    a.leaf((0.2, 1.1), 18, 0.8, 0.4)
    return a


def peach():
    a, c = Art(), COLORS["peach"]
    notch = lambda t: 1.0 - 0.14 * math.exp(-((math.degrees(t) - 90) / 22) ** 2) - 0.07 * math.exp(-((math.degrees(t) + 90) / 40) ** 2)
    a.gem(blob(0, -0.02, 1.08, 1.0, 10, rot=90, f=notch), (-0.1, 0.05), c, (0, 0), 0.5)
    a.poly([(0.0, 0.84), (-0.08, 0.2), (0.0, -0.55), (0.12, 0.25)], tone(c, -0.5))   # the cleft
    a.stroke([(0.0, 0.84), (0.03, 1.02)], 0.1, STEM)
    a.leaf((0.04, 0.98), 20, 0.9, 0.42)
    return a


def pineapple():
    a, c = Art(), COLORS["pineapple"]
    body = blob(0, 0, 0.82, 1.14, 24, rot=90)
    gold, amber = (1.0, 0.86, 0.36), (0.8, 0.44, 0.05)
    a.poly(body, c, True)
    dx, dy = 0.36, 0.5
    for i in range(-5, 6):
        for j in range(-5, 6):
            if (i + j) % 2:
                continue
            x, y = i * dx, j * dy
            a.poly([(x - dx, y), (x, y + dy), (x, y - dy)], gold, False, body)
            a.poly([(x + dx, y), (x, y + dy), (x, y - dy)], amber, False, body)
    for deg, ln in ((90, 0.48), (62, 0.4), (118, 0.4), (36, 0.3), (144, 0.3)):   # five blades, tallest in the middle
        a.leaf((0.0, 1.08), deg, ln, 0.4)
    return a


def melon():
    a, c = Art(), COLORS["melon"]
    sage = mix(c, (0.85, 0.9, 0.7), 0.35)
    o = blob(0, 0, 1.04, 1.0, 10, rot=90)
    a.gem(o, (-0.1, 0.05), sage, (0, 0), 0.52)
    net = (0.9, 0.95, 0.78)
    for k in range(-3, 4):   # the net: crossing pale lines clipped to the body
        for sgn in (1, -1):
            s = [(t, sgn * t * 0.62 + k * 0.62) for t in (-1.6, 1.6)]
            n = math.hypot(s[1][0] - s[0][0], s[1][1] - s[0][1])
            ox, oy = -(s[1][1] - s[0][1]) / n * 0.025, (s[1][0] - s[0][0]) / n * 0.025
            a.poly([(s[0][0] + ox, s[0][1] + oy), (s[1][0] + ox, s[1][1] + oy), (s[1][0] - ox, s[1][1] - oy), (s[0][0] - ox, s[0][1] - oy)], net, False, o)
    a.stroke([(0.0, 0.95), (0.0, 1.3)], 0.14, STEM)
    a.stroke([(-0.28, 1.3), (0.28, 1.3)], 0.12, STEM)
    return a


def watermelon():
    a = Art()
    dark, bright = (0.07, 0.3, 0.14), (0.32, 0.68, 0.25)
    body = blob(0, 0, 1.05, 1.0, 12, rot=90)
    a.gem(body, (-0.1, 0.05), bright, (0, 0), 0.55)
    steps = 12   # five meridian stripes, each a band of jagged quads that follows the body's curve
    for x0 in (-0.82, -0.41, 0.0, 0.41, 0.82):
        ys = [-1.2 + 2.4 * i / steps for i in range(steps + 1)]
        mid = lambda y: x0 * math.sqrt(max(1 - min(y * y, 0.96), 0.04))
        wid = lambda i: 0.075 + 0.04 * (-1) ** i
        for i in range(steps):
            q = [(mid(ys[i]) - wid(i), ys[i]), (mid(ys[i + 1]) - wid(i + 1), ys[i + 1]),
                 (mid(ys[i + 1]) + wid(i + 1), ys[i + 1]), (mid(ys[i]) + wid(i), ys[i])]
            ct = (mid(ys[i]), (ys[i] + ys[i + 1]) / 2)
            a.poly(q, tone(dark, facing(ct)), False, body)
    a.stroke([(0.0, 0.98), (0.04, 1.22)], 0.14, STEM)
    return a


FRUITS = {n: globals()[n] for n in ORDER}


def main():
    args = sys.argv[1:]
    out = os.path.abspath(args[0])
    os.makedirs(out, exist_ok=True)
    for name in args[1:] or ORDER:
        FRUITS[name]().render().save(os.path.join(out, "fruit_%02d_%s.png" % (ORDER.index(name), name)))


if __name__ == "__main__":
    main()
