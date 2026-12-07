"""Door key (item): the large iron key locked in the safe; it opens the workshop door.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh door_key build check export render

Blender frame: metres, Z up, origin on the surface it lies on. The key lies flat: bow at -X, shank along +X, the
bit in the bow's plane pointing +Y (toward the wall). props.json door_key: 0.165 x 0.01 x 0.051 m (Unity).

A period door (rim lock) key in blackened iron: a trefoil bow, a turned bolster and ring at the neck, a heavy round
shank and a deep bit with stepped wards. Pieces are centred on the shank axis; the bolster and shank rest on the
surface. The key's underside sits 3 mm below its origin: RoomBuilder puts it at the safe's anchor height 0.045 while
the note beside it lies at 0.042, so both rest on the safe's one felt floor (0.042). Bevels 0.3-0.5 mm.
"""
import math

import bmesh

import kit

ID = "door_key"

AXIS_Z = 0.0025                     # shank axis: the bolster (r 5.5 mm) touches z = -0.003, the safe's floor
BOW_X, BOW_R, BOW_LOBE = -0.0575, 0.024, 0.15    # trefoil bow: centre x, mean outer radius, lobe depth
BOW_HOLE = 0.52                     # the hole is the outline scaled about the bow centre
BOW_T = 0.0075                      # bow plate thickness
SHANK = (0.0045, -0.039, 0.0795)    # radius, x from (inside the bow), x to (the tip)
COLLARS = [(0.0055, -0.039, 0.008), (0.005, -0.0285, 0.0025)]   # radius, x start, length: bolster, ring
TIP_RING = (0.005, 0.052, 0.0025)   # the ring in front of the bit
BIT = (0.0555, 0.077, 0.021)        # x from, x to, reach from the axis (+y)
BIT_T = 0.006
WARDS = [(0.0735, 0.070, 0.016), (0.0655, 0.0615, 0.012), (0.059, 0.0575, 0.017)]   # x from, x to, cut to y
SEGMENTS = 60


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


def trefoil(scale):
    """The bow outline: three lobes (one at the far end, two at +-60 degrees), the notch toward the shank (+X)."""
    pts = []
    for k in range(SEGMENTS):
        a = 2 * math.pi * k / SEGMENTS
        r = scale * BOW_R * (1 - BOW_LOBE * math.cos(3 * a))
        pts.append((BOW_X + r * math.cos(a), r * math.sin(a)))
    return pts


def bow():
    bm = bmesh.new()
    ring_plate(bm, trefoil(1.0), trefoil(BOW_HOLE), AXIS_Z - BOW_T / 2, AXIS_Z + BOW_T / 2)
    kit.bevel_hard_edges(bm, 0.0005, segments=1)
    return kit.from_bmesh("key_bow", bm, mat="iron", origin=(BOW_X, 0, AXIS_Z))


def bit():
    """The bit, rooted inside the shank, its wards stepped into the outer edge."""
    x0, x1, reach = BIT
    outline = [(x0, 0.0), (x1, 0.0), (x1, reach)]
    for a, b, depth in WARDS:                 # along the outer edge from the tip back toward the bow
        outline += [(a, reach), (a, depth), (b, depth), (b, reach)]
    outline.append((x0, reach))
    bm = bmesh.new()
    prism(bm, outline, AXIS_Z - BIT_T / 2, AXIS_Z + BIT_T / 2)
    kit.bevel_hard_edges(bm, 0.0004, segments=1)
    return kit.from_bmesh("key_bit", bm, mat="iron", origin=((x0 + x1) / 2, reach / 2, AXIS_Z))


def build():
    kit.root(ID)
    r, x0, x1 = SHANK
    pieces = [bow(),
              kit.cyl("key_shank", r, x1 - x0, ((x0 + x1) / 2, 0, AXIS_Z), axis="X", segments=24, bevel=0.0005,
                      mat="iron")]
    for radius, start, length in COLLARS + [TIP_RING]:
        pieces.append(kit.cyl("key_collar", radius, length, (start + length / 2, 0, AXIS_Z), axis="X", segments=24,
                              bevel=0.0005, mat="iron"))
    pieces.append(bit())
    kit.join("key", pieces)

    # One generous click box: the key's outline plus 5 mm, 14 mm tall from its underside.
    lo_x, hi_x = BOW_X - BOW_R * (1 + BOW_LOBE), SHANK[2]
    bottom = AXIS_Z - COLLARS[0][0]
    kit.col("door_key", (hi_x - lo_x + 0.01, 0.051 + 0.01, 0.014), ((lo_x + hi_x) / 2, 0, bottom + 0.007))


def render():
    """The kit's three shots plus the bit (wards) and a low view along the surface (what touches it)."""
    from mathutils import Vector
    bit_at = Vector((0.066, 0.01, AXIS_Z))
    side = Vector((-0.003, 0.0, AXIS_Z))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("bit", bit_at + Vector((0.09, -0.14, 0.12)), bit_at, 80),
                                 ("low", side + Vector((-0.06, -0.30, 0.012)), side, 60)))
