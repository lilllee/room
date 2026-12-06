"""Small key (item): the brass cabinet key hidden in the bookshelf's secret compartment; it opens the workbench
drawer.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh small_key build check export render

Blender frame: metres, Z up, origin on the surface it lies on. The key lies flat: bow at -X, shank along +X, the
bit in the bow's plane pointing +Y (toward the wall). props.json small_key: 0.085 x 0.006 x 0.03 m (Unity).

A period cabinet key, read from bow to tip: an oval ring bow, a turned collar at the neck, a round shank with a
second ring before the bit, and a flat bit with two ward cuts. Every piece is centred on the shank axis, so the
collars and shank rest on the surface and the thinner bow and bit stand just clear of it, as on a real key.
Brass throughout; bevels 0.3-0.5 mm (hardware).
"""
import math

import bmesh

import kit

ID = "small_key"

AXIS_Z = 0.003                      # shank axis height: the collars (r 3 mm) touch the surface
BOW = (-0.033, 0.0115, 0.0145)      # centre x, outer half-length (x), outer half-width (y)
BOW_HOLE = (0.0062, 0.0085)         # inner half-length, half-width
BOW_T = 0.0044                      # bow plate thickness (0.6 mm clear of the surface)
SHANK = (0.0024, -0.0225, 0.0405)   # radius, x from (inside the bow), x to (the tip)
COLLAR = (0.003, -0.0225, 0.004)    # radius, x start, length (the neck, against the bow)
RING = (0.0029, 0.0235, 0.0022)     # radius, x start, length (before the bit)
BIT = (0.027, 0.039, 0.0105)        # x from, x to, reach from the axis (+y)
BIT_T = 0.0024
WARDS = [(0.0365, 0.034, 0.0072), (0.031, 0.0295, 0.0082)]   # cuts in the bit's edge: x from, x to, depth to y
SEGMENTS = 40


def ring_plate(bm, outer, inner, z0, z1):
    """A flat ring between two closed outlines of the same count (counter-clockwise from above)."""
    ob, ot = [bm.verts.new((x, y, z0)) for x, y in outer], [bm.verts.new((x, y, z1)) for x, y in outer]
    ib, it = [bm.verts.new((x, y, z0)) for x, y in inner], [bm.verts.new((x, y, z1)) for x, y in inner]
    n = len(outer)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((ot[i], ot[j], it[j], it[i]))
        bm.faces.new((ob[j], ob[i], ib[i], ib[j]))
        bm.faces.new((ob[i], ob[j], ot[j], ot[i]))
        bm.faces.new((ib[j], ib[i], it[i], it[j]))


def prism(bm, outline, z0, z1):
    """A flat plate from a closed outline [(x, y), ...] (counter-clockwise from above) between z0 and z1."""
    bot = [bm.verts.new((x, y, z0)) for x, y in outline]
    top = [bm.verts.new((x, y, z1)) for x, y in outline]
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((bot[i], bot[j], top[j], top[i]))


def ellipse(cx, rx, ry, n=SEGMENTS):
    return [(cx + rx * math.cos(2 * math.pi * k / n), ry * math.sin(2 * math.pi * k / n)) for k in range(n)]


def bow():
    bm = bmesh.new()
    cx, rx, ry = BOW
    ring_plate(bm, ellipse(cx, rx, ry), ellipse(cx, *BOW_HOLE), AXIS_Z - BOW_T / 2, AXIS_Z + BOW_T / 2)
    kit.bevel_hard_edges(bm, 0.0004, segments=1)
    return kit.from_bmesh("key_bow", bm, mat="brass", origin=(cx, 0, AXIS_Z))


def bit():
    """The bit, rooted inside the shank, with its ward cuts stepped into the outer edge."""
    x0, x1, reach = BIT
    outline = [(x0, 0.0), (x1, 0.0), (x1, reach)]
    for a, b, depth in WARDS:                 # walk the outer edge from the tip back toward the bow
        outline += [(a, reach), (a, depth), (b, depth), (b, reach)]
    outline.append((x0, reach))
    bm = bmesh.new()
    prism(bm, outline, AXIS_Z - BIT_T / 2, AXIS_Z + BIT_T / 2)
    kit.bevel_hard_edges(bm, 0.0003, segments=1)
    return kit.from_bmesh("key_bit", bm, mat="brass", origin=((x0 + x1) / 2, reach / 2, AXIS_Z))


def build():
    kit.root(ID)
    r, x0, x1 = SHANK
    pieces = [bow(),
              kit.cyl("key_shank", r, x1 - x0, ((x0 + x1) / 2, 0, AXIS_Z), axis="X", segments=20, bevel=0.0005,
                      mat="brass")]
    for radius, start, length in (COLLAR, RING):
        pieces.append(kit.cyl("key_collar", radius, length, (start + length / 2, 0, AXIS_Z), axis="X", segments=20,
                              bevel=0.0004, mat="brass"))
    pieces.append(bit())
    kit.join("key", pieces)

    # One generous click box: the key's outline plus 5 mm, and 12 mm tall from the surface.
    lo_x, hi_x = BOW[0] - BOW[1], SHANK[2]
    kit.col("small_key", (hi_x - lo_x + 0.01, 2 * BOW[2] + 0.01, 0.012), ((lo_x + hi_x) / 2, 0, 0.006))


def render():
    """The kit's three shots plus the bit (wards) and a low view along the surface (what touches it)."""
    from mathutils import Vector
    bit_at = Vector((0.033, 0.005, AXIS_Z))
    side = Vector((-0.002, 0.0, AXIS_Z))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("bit", bit_at + Vector((0.05, -0.08, 0.07)), bit_at, 80),
                                 ("low", side + Vector((-0.04, -0.16, 0.008)), side, 60)))
