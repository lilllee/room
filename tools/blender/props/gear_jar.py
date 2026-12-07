"""Gear jar (bookshelf, third shelf): a clockmaker's glass storage jar with a brass screw lid, holding spare wheels.
Examinable scenery; nothing moves.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh gear_jar build check export render

Blender frame (kit docstring): metres, Z up, the front faces -Y; the origin is the centre of the jar's foot (the
bookshelf's gear_jar anchor stands it on the shelf).

Construction: a turned glass jar (thick foot, straight wall, rounded shoulder, short neck) on its own object
because glass casts no shadow in Unity; the glass is old, under a film of soot and dust that thickens toward its
outline, where it is seen edge-on (sooty_glass, a dust_film: in clear glass, then in an even haze, the jar vanished
at zoom_shelf, leaving its lid over a streak of light); a turned brass lid, its skirt a plain band under a bead, and a
finial; on the band, a paper label reading '수리 대기' (obj.gear_jar; `jar_label`, its map baked by kit/bake.py)
pasted round the side that faces the room, turned toward the zoom_shelf camera; inside,
five clock wheels with real crossings (spokes) and a collet on one face (four brass, the ratchet iron) and a
pinion on its arbor. The wheels are sorted by size (obj.gear_jar): they stand on their rims in a row turned to the
zoom_shelf camera, the largest at the back leaning on the glass and each smaller one in front leaning on the one
behind it, stepping to the right, so each shows above and beside the next. (That camera looks up at the jar from
below the shelf: wheels lying flat on the foot never showed.) The pinion lies on the foot in front, to the left.
All placed by measurement inside the glass (CLEAR off it), and build() raises if any two of them touch. No bevels:
the glass and the lid are turned profiles, smooth-shaded; the wheels are flat-cut plates with square edges, as clock
wheels are.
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
LID = [(0.0, 0.1910), (0.0612, 0.1910), (0.0612, 0.1735), (0.0654, 0.1735), (0.0662, 0.1743), (0.0662, 0.1882),
       (0.0670, 0.1894), (0.0670, 0.1915), (0.0645, 0.1940), (0.0350, 0.1975),
       (0.0110, 0.1990), (0.0068, 0.2005), (0.0076, 0.2050), (0.0099, 0.2085), (0.0080, 0.2125), (0.0040, 0.2146),
       (0.0, 0.2150)]
LID_SEGMENTS, GLASS_SEGMENTS = 26, 32
BAND_R, BAND_Z = 0.0662, (0.1743, 0.1882)          # the lid's plain band (LID)
LABEL = (0.052, 0.013, 0.0003)    # length round the band, height, standing off the band (kit/bake.py LABEL_SIZE)
LABEL_FACING = math.radians(-108)  # the label's middle: the front (-90) turned toward the zoom_shelf camera ("game")
CLEAR = 0.0008                    # gap kept between a wheel and the glass
# Wheels: (name, material, tip radius, teeth, thickness, spokes)
WHEELS = {"great": ("brass", 0.031, 24, 0.0022, 4), "ratchet": ("iron", 0.021, 20, 0.0026, 4),
          "centre": ("brass", 0.033, 26, 0.0020, 5), "third": ("brass", 0.019, 18, 0.0018, 4),
          "spare": ("brass", 0.0125, 15, 0.0016, 4)}
# The row, back to front: (wheel, metres to the camera's right of the jar's axis, lean back from upright in degrees).
ROW = [("centre", -0.021, 12), ("great", -0.005, 14), ("ratchet", 0.014, 15), ("third", 0.026, 17),
       ("spare", 0.037, 19)]
ROW_HEADING = LABEL_FACING + math.pi    # the row leans away from the zoom_shelf camera
PINION_AT = (-0.026, -0.040)            # in the row's frame: (to the camera's right, back); arbor across the row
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


def inside_glass(v):
    """Whether point `v` is CLEAR inside the glass's inner surface (with its rounded inner foot)."""
    limit = WALL_R if v.z >= 0.016 else 0.066 + (v.z - FLOOR_Z) / (0.016 - FLOOR_Z) * (WALL_R - 0.066)
    return math.hypot(v.x, v.y) <= limit - CLEAR


def row_frame():
    """The row's frame: local +X to the zoom_shelf camera's right, +Y away from it (toward ROW_HEADING)."""
    return Matrix.Rotation(ROW_HEADING - math.pi / 2, 4, "Z")


def leaning(name, heading, tilt, across=0.0, behind=()):
    """Standing on its rim and leaning back toward `heading` (radians; pi/2 = the back), its collet facing into the
    jar, `across` metres to the right of the jar's axis as seen from the front of the lean. Set as far back as it
    goes: every point CLEAR inside the glass and clear of the wheels `behind` (bmeshes), so it leans on the glass or
    on the wheel behind it."""
    a = math.radians(tilt)
    # Upright plate facing -Y, tilted back by `a`, rim on the floor.
    lean = Matrix.Rotation(math.pi / 2 - a, 4, "X")           # plate normal +Z -> -Y and up: top leans to +Y
    turn = Matrix.Rotation(heading - math.pi / 2, 4, "Z")
    trees = [BVHTree.FromBMesh(b) for b in behind]
    for y in [i * 0.0005 for i in range(140, -141, -1)]:
        m = turn @ Matrix.Translation((across, y, 0.05)) @ lean
        bm = place_wheel(name, m)
        drop = FLOOR_Z - min(v.co.z for v in bm.verts)          # rest the lowest tooth on the floor
        bmesh.ops.translate(bm, vec=(0, 0, drop), verts=bm.verts)
        if all(inside_glass(v.co) for v in bm.verts) and not any(BVHTree.FromBMesh(bm).overlap(t) for t in trees):
            return bm
        bm.free()
    raise RuntimeError(f"gear_jar: the {name} wheel does not fit leaning at {heading:.2f}")


def overlapping(bms):
    """Pairs of wheel bmeshes whose surfaces cross or one of which lies inside another."""
    trees = [BVHTree.FromBMesh(b) for b in bms]
    return [(i, j) for i in range(len(bms)) for j in range(i + 1, len(bms)) if trees[i].overlap(trees[j])]


def label():
    """The paper label on the lid's band: a strip LABEL long, LABEL[2] off each of the lid's facets (the label's
    vertices sit at the lathe's vertex angles, so it follows the faceted band at an even gap), its map laid on once:
    U along it from its left end as seen from the front, V up it (to LABEL[1] / LABEL[0])."""
    length, h, gap = LABEL
    r = BAND_R + gap
    half = length / 2 / r
    a0, a1 = LABEL_FACING - half, LABEL_FACING + half
    step = 2 * math.pi / LID_SEGMENTS
    angles = [a0] + [k * step for k in range(math.ceil(a0 / step), math.floor(a1 / step) + 1)
                     if a0 < k * step < a1] + [a1]

    def on_band(a):
        """The point at angle `a` on the faceted band (r at the lathe's vertices, straight between them)."""
        k = math.floor(a / step)
        f = (a - k * step) / step
        p0 = Vector((math.cos(k * step), math.sin(k * step)))
        p1 = Vector((math.cos((k + 1) * step), math.sin((k + 1) * step)))
        return (p0 + (p1 - p0) * f) * r

    z0 = (BAND_Z[0] + BAND_Z[1] - h) / 2
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    lo = [bm.verts.new((*on_band(a), z0)) for a in angles]
    hi = [bm.verts.new((*on_band(a), z0 + h)) for a in angles]
    along = [0.0]
    for p, q in zip(lo, lo[1:]):
        along.append(along[-1] + (q.co - p.co).length)
    for i in range(len(angles) - 1):
        face = bm.faces.new((lo[i], lo[i + 1], hi[i + 1], hi[i]))
        for loop, (s, t) in zip(face.loops, ((along[i], 0), (along[i + 1], 0), (along[i + 1], h), (along[i], h))):
            loop[uv].uv = (s / along[-1], t / along[-1])
    return kit.from_bmesh("jar_label", bm, mat="jar_label", smooth_angle=60, box_uv=False)


# ---------- the prop ----------

def build():
    kit.root(ID)
    kit.lathe("jar_glass", GLASS, (0, 0, 0), segments=GLASS_SEGMENTS, mat="sooty_glass")
    lid = kit.lathe("jar_lid", LID, (0, 0, 0), segments=LID_SEGMENTS, mat="brass")

    radii = [WHEELS[name][1] for name, _, _ in ROW]
    if radii != sorted(radii, reverse=True):
        raise RuntimeError("gear_jar: the row of wheels is not sorted by size, largest at the back")
    bms = {}
    for name, across, tilt in ROW:
        bms[name] = leaning(name, ROW_HEADING, tilt, across, list(bms.values()))
    at = row_frame() @ Vector((*PINION_AT, 0))
    bms["pinion"] = pinion(at.x, at.y, ROW_HEADING - math.pi / 2)
    if not all(inside_glass(v.co) for v in bms["pinion"].verts):
        raise RuntimeError("gear_jar: the pinion is not inside the glass")
    clash = overlapping(list(bms.values()))
    if clash:
        names = list(bms)
        raise RuntimeError("gear_jar: wheels touch: " + ", ".join(f"{names[i]}/{names[j]}" for i, j in clash))
    wheels = []
    for name, bm in bms.items():
        wheels.append(kit.from_bmesh(f"{name}_wheel", bm, mat=WHEELS[name][0] if name in WHEELS else "iron"))
    kit.join("jar", [lid, label()] + wheels)
    # Glass alone: glass casts no shadow, and that is per renderer in Unity.
    kit.col("jar", (0.145, 0.145, 0.215), (0, 0, 0.1075))


def render():
    mid = Vector((0, 0, 0.09))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("inside", mid + Vector((0.10, -0.22, 0.30)), mid + Vector((0, 0, -0.04)), 60),
                                 # On the zoom_shelf camera's sightline (it is 2.1 m out, 0.74 m left and 0.315 m
                                 # below the foot, looking up into the jar), a fifth of the way: above the stage floor.
                                 ("game", mid + 0.2 * (Vector((-0.74, -2.1, -0.315)) - mid), mid, 22),
                                 ("back", mid + Vector((0.12, 0.17, 0.10)), mid, 50),
                                 ("foot", Vector((0.22, -0.26, 0.012)), Vector((0, 0, 0.02)), 60),
                                 ("label", Vector((-0.12, -0.30, 0.20)), Vector((-0.017, -0.064, 0.181)), 70)))
