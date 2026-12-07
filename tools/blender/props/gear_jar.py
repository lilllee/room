"""Gear jar (bookshelf, third shelf): a clockmaker's glass storage jar with a brass screw lid, holding spare wheels.
Examinable scenery; nothing moves.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh gear_jar build check export render

Blender frame (kit docstring): metres, Z up, the front faces -Y; the origin is the centre of the jar's foot (the
bookshelf's gear_jar anchor stands it on the shelf).

Construction: a turned glass jar (thick foot, straight wall, rounded shoulder, short neck) on its own object
because clear_glass casts no shadow in Unity; a turned brass lid with beads on its skirt and a finial; inside,
five clock wheels with real crossings (spokes) and a collet on one face (four brass, the ratchet iron) and a
pinion on its arbor: the great wheel and the ratchet lie flat on the foot, the small spare wheel lies on the great
wheel, the centre and third wheels lean against the wall, the pinion lies on the foot; all placed by measurement
inside the glass (CLEAR off it), and build() raises if any two of them touch. No bevels: the glass and the lid are
turned profiles, smooth-shaded; the wheels are flat-cut plates with square edges, as clock wheels are.
"""
import math

import bmesh
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit

ID = "gear_jar"

# ---------- dimensions (metres, Blender frame) ----------
# (radius, height) from the foot's centre, up the outside, over the rim, down the inside to the inner floor.
GLASS = [(0.0, 0.0), (0.066, 0.0), (0.0710, 0.004), (0.0725, 0.014), (0.0725, 0.148), (0.0690, 0.161),
         (0.0625, 0.1685), (0.0605, 0.1725), (0.0605, 0.1895), (0.0598, 0.1905), (0.0579, 0.1905),
         (0.0572, 0.1895), (0.0572, 0.1725), (0.0595, 0.1675), (0.0660, 0.160), (0.0693, 0.148),
         (0.0693, 0.016), (0.0660, 0.0105), (0.0, 0.0105)]
FLOOR_Z, WALL_R = 0.0105, 0.0693
LID = [(0.0, 0.1910), (0.0612, 0.1910), (0.0612, 0.1735), (0.0655, 0.1735), (0.0670, 0.1750), (0.0670, 0.1772),
       (0.0656, 0.1786), (0.0656, 0.1880), (0.0670, 0.1894), (0.0670, 0.1915), (0.0645, 0.1940), (0.0350, 0.1975),
       (0.0110, 0.1990), (0.0068, 0.2005), (0.0076, 0.2050), (0.0099, 0.2085), (0.0080, 0.2125), (0.0040, 0.2146),
       (0.0, 0.2150)]
CLEAR = 0.0008                    # gap kept between a wheel and the glass
# Wheels: (name, material, tip radius, teeth, thickness, spokes)
WHEELS = {"great": ("brass", 0.031, 24, 0.0022, 4), "ratchet": ("iron", 0.021, 20, 0.0026, 4),
          "centre": ("brass", 0.033, 26, 0.0020, 5), "third": ("brass", 0.019, 18, 0.0018, 4),
          "spare": ("brass", 0.0125, 15, 0.0016, 4)}
PINION = (0.0042, 8, 0.011, 0.0010, 0.030)        # leaf tip radius, leaves, length, arbor radius, arbor length


# ---------- a clock wheel ----------

def wheel_bmesh(r_tip, teeth, t, spokes):
    """A wheel in its own frame (plate in XY, z from -t/2; collet on +Z): toothed rim, crossings, collet."""
    bm = bmesh.new()
    depth = min(0.0028, r_tip * 0.11)
    r_root, r_in = r_tip - depth, r_tip - depth - max(0.0028, r_tip * 0.10)
    p = 2 * math.pi / teeth
    outer, inner = [], []
    for i in range(teeth):
        a = i * p
        for f, r in ((0.0, r_root), (0.18, r_tip), (0.42, r_tip), (0.60, r_root)):
            outer.append((r * math.cos(a + f * p), r * math.sin(a + f * p)))
        inner.append((r_in * math.cos(a), r_in * math.sin(a)))
    z0, z1 = -t / 2, t / 2
    ot = [bm.verts.new((x, y, z1)) for x, y in outer]
    ob = [bm.verts.new((x, y, z0)) for x, y in outer]
    it = [bm.verts.new((x, y, z1)) for x, y in inner]
    ib = [bm.verts.new((x, y, z0)) for x, y in inner]
    n = len(outer)
    for i in range(teeth):
        j = (i + 1) % teeth
        ring = [it[i]] + ot[4 * i:4 * i + 4] + [ot[(4 * i + 4) % n], it[j]]
        bm.faces.new(ring)
        bm.faces.new([ib[j], ob[(4 * i + 4) % n]] + list(reversed(ob[4 * i:4 * i + 4])) + [ib[i]])
        bm.faces.new((it[i], it[j], ib[j], ib[i]))
    for k in range(n):
        m = (k + 1) % n
        bm.faces.new((ob[k], ob[m], ot[m], ot[k]))
    # Crossings: flat spokes from the collet to the rim; collet proud of the top face only.
    hub_r = max(0.0042, r_tip * 0.15)
    for s in range(spokes):
        a = 2 * math.pi * s / spokes + math.pi / spokes
        geom = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.scale(bm, vec=(r_in - hub_r * 0.5 + 0.001, max(0.0028, r_tip * 0.1), t * 0.9), verts=geom)
        bmesh.ops.translate(bm, vec=((hub_r * 0.5 + r_in + 0.001) / 2, 0, 0), verts=geom)
        bmesh.ops.rotate(bm, cent=(0, 0, 0), matrix=Matrix.Rotation(a, 3, "Z"), verts=geom)
    collet = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=hub_r, radius2=hub_r * 0.8,
                                   depth=t + 0.0025)["verts"]
    bmesh.ops.translate(bm, vec=(0, 0, 0.00125), verts=collet)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return bm


def place_wheel(name, matrix):
    mat, r_tip, teeth, t, spokes = WHEELS[name]
    bm = wheel_bmesh(r_tip, teeth, t, spokes)
    bmesh.ops.transform(bm, matrix=matrix, verts=bm.verts)
    return bm


def lying(name, x, y, base=FLOOR_Z):
    """Flat on the jar's floor (or on the wheel under it, `base` its top face), collet up."""
    t = WHEELS[name][3]
    return place_wheel(name, Matrix.Translation((x, y, base + t / 2)))


def pinion(x, y, heading):
    """A loose steel pinion on its arbor, lying on its leaves on the floor, arbor along `heading`."""
    r, leaves, length, ar, al = PINION
    bm = bmesh.new()
    pts = []
    for i in range(leaves):
        a = 2 * math.pi * i / leaves
        for f, rad in ((0.0, r * 0.72), (0.12, r), (0.38, r), (0.5, r * 0.72)):
            pts.append((rad * math.cos(a + f * 2 * math.pi / leaves), rad * math.sin(a + f * 2 * math.pi / leaves)))
    lo = [bm.verts.new((px, py, -length / 2)) for px, py in pts]
    hi = [bm.verts.new((px, py, length / 2)) for px, py in pts]
    n = len(pts)
    for k in range(n):
        bm.faces.new((lo[k], lo[(k + 1) % n], hi[(k + 1) % n], hi[k]))
    bm.faces.new(hi)
    bm.faces.new(list(reversed(lo)))
    bmesh.ops.create_cone(bm, cap_ends=True, segments=8, radius1=ar, radius2=ar, depth=al)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    m = Matrix.Translation((x, y, FLOOR_Z + r)) @ Matrix.Rotation(heading, 4, "Z") @ Matrix.Rotation(math.pi / 2, 4,
                                                                                                     "Y")
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)
    return bm


def leaning(name, heading, tilt):
    """Standing on its rim and leaning back against the wall at `heading` (radians; pi/2 = the back), its collet
    facing into the jar. Pushed out until its farthest point is CLEAR inside the glass."""
    _, r_tip, _, t, _ = WHEELS[name]
    a = math.radians(tilt)
    # Upright plate facing -Y, tilted back by `a`, rim on the floor.
    lean = Matrix.Rotation(math.pi / 2 - a, 4, "X")           # plate normal +Z -> -Y and up: top leans to +Y
    turn = Matrix.Rotation(heading - math.pi / 2, 4, "Z")

    def inside(v):          # the glass's inner surface, with its rounded inner foot
        limit = WALL_R if v.z >= 0.016 else 0.066 + (v.z - FLOOR_Z) / (0.016 - FLOOR_Z) * (WALL_R - 0.066)
        return math.hypot(v.x, v.y) <= limit - CLEAR

    for y in [i * 0.0005 for i in range(140, -1, -1)]:
        m = turn @ Matrix.Translation((0, y, 0.05)) @ lean
        bm = place_wheel(name, m)
        drop = FLOOR_Z - min(v.co.z for v in bm.verts)          # rest the lowest tooth on the floor
        ok = all(inside(v.co + Vector((0, 0, drop))) for v in bm.verts)
        bm.free()
        if ok:
            return place_wheel(name, Matrix.Translation((0, 0, drop)) @ m)
    raise RuntimeError(f"gear_jar: the {name} wheel does not fit leaning at {heading:.2f}")


def overlapping(bms):
    """Pairs of wheel bmeshes whose surfaces cross or one of which lies inside another."""
    trees = [BVHTree.FromBMesh(b) for b in bms]
    return [(i, j) for i in range(len(bms)) for j in range(i + 1, len(bms)) if trees[i].overlap(trees[j])]


# ---------- the prop ----------

def build():
    kit.root(ID)
    kit.lathe("jar_glass", GLASS, (0, 0, 0), segments=26, mat="clear_glass")
    lid = kit.lathe("jar_lid", LID, (0, 0, 0), segments=26, mat="brass")

    bms = {"great": lying("great", -0.022, -0.021), "ratchet": lying("ratchet", 0.034, -0.016),
           "spare": lying("spare", -0.022 + 0.0115, -0.021 + 0.013, FLOOR_Z + WHEELS["great"][3] + 0.00005),
           "pinion": pinion(0.0, -0.054, math.radians(8)),
           "centre": leaning("centre", math.pi / 2, 13), "third": leaning("third", math.radians(152), 16)}
    clash = overlapping(list(bms.values()))
    if clash:
        names = list(bms)
        raise RuntimeError("gear_jar: wheels touch: " + ", ".join(f"{names[i]}/{names[j]}" for i, j in clash))
    wheels = []
    for name, bm in bms.items():
        wheels.append(kit.from_bmesh(f"{name}_wheel", bm, mat=WHEELS[name][0] if name in WHEELS else "iron"))
    kit.join("jar", [lid] + wheels)
    # Glass alone: clear_glass casts no shadow, and that is per renderer in Unity.
    kit.col("jar", (0.145, 0.145, 0.215), (0, 0, 0.1075))


def render():
    mid = Vector((0, 0, 0.09))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("inside", mid + Vector((0.10, -0.22, 0.30)), mid + Vector((0, 0, -0.04)), 60),
                                 ("game", Vector((-0.74, -2.1, 0.08)), mid, 110),
                                 ("back", mid + Vector((0.12, 0.17, 0.10)), mid, 50),
                                 ("foot", Vector((0.22, -0.26, 0.012)), Vector((0, 0, 0.02)), 60)))
