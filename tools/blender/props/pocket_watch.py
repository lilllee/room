"""Pocket watch (desk dressing, "obj.desk": a half-repaired watch lying with its lid open; ruling R23b): a hunter
watch on its back on the workbench, cover standing open, dial off for the repair so its movement shows; the dial lies
beside it and a watchmaker's screwdriver on the other side. No hands anywhere, so no time that could read as a clue.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh pocket_watch build check export render

Blender frame: metres, Z up, origin on the bench top under the watch's centre; the front faces -Y. props.json
pocket_watch: 0.2576 x 0.0933 x 0.1427 m (Unity), centre (-0.0056, 0.0467, -0.0031): the open cover gives the height,
screwdriver (left) to dial (right) the width.

The case lies on its domed back, the pendant (crown and bow) toward the viewer, the cover hinged at the back and open
100 degrees. In the case, the pillar plate carries the train: the mainspring barrel, centre, third and escape wheels
(30/28/22/15 teeth, as many as the 5,000-triangle budget allows; each wheel a size down and a layer lower),
each on its steel arbor with a
jewel setting (brass chaton, steel pivot) on top; the balance under its cock, the cock on a foot; blued (iron)
screws. The removed dial (clock_face.png, no hands) lies face up on the right. Brass and iron kit materials; bevels
0.3-0.5 mm on hardware.
"""
import math

import bmesh
from mathutils import Matrix, Vector

import kit

ID = "pocket_watch"

SEG = 32                                 # turned case parts
CASE_R = 0.0415
BEZEL_TOP = 0.0125
FLOOR_Z, PLATE_R, PLATE_TOP = 0.0060, 0.0358, 0.0080     # case floor, pillar plate radius and top
HINGE = Vector((0.0, 0.043, 0.0125))     # the cover's hinge axis (along X), at the back
OPEN = math.radians(100)
LID_RISE, LID_T = 0.0040, 0.0013
PENDANT_Z = 0.0080
STEM = (0.0026, -0.0405, -0.0470)        # radius, y from, y to
CROWN = (0.0042, -0.0470, -0.0530)
BOW = (0.0100, 0.0014, math.radians(10))  # ring radius, wire radius, tilt up into the pendant
# The train: (name, centre x, y, root radius, tip radius, teeth, bottom z, thickness)
WHEELS = [("barrel", -0.013, 0.010, 0.0112, 0.0120, 30, PLATE_TOP, 0.0026),
          ("centre_wheel", 0.004, 0.002, 0.0090, 0.0097, 28, 0.0110, 0.0005),
          ("third_wheel", 0.013, -0.0075, 0.0066, 0.0072, 22, 0.0101, 0.0005),
          ("escape_wheel", 0.014, -0.0195, 0.0049, 0.0057, 15, 0.0092, 0.0005)]
BALANCE = Vector((-0.0125, -0.0165, 0.0))
BALANCE_R, BALANCE_Z = 0.0085, 0.0090    # rim radius and height (under the cock)
COCK = (0.0102, 0.0114)                  # cock plate bottom and top
DIAL = (Vector((0.090, 0.008, 0.0)), 0.033, 0.0006, math.radians(35))    # centre, radius, thickness, turn of 12
DRIVER = (Vector((-0.128, -0.006)), math.radians(20))                    # handle end on the bench, heading (across
#                                                                          the desk view, ~100 degrees off its axis)


# ---------- helpers ----------

def prism(bm, outline, z0, z1):
    """A flat plate from a closed outline [(x, y), ...] (counter-clockwise from above) between z0 and z1."""
    bot = [bm.verts.new((x, y, z0)) for x, y in outline]
    top = [bm.verts.new((x, y, z1)) for x, y in outline]
    bm.faces.new(list(reversed(bot)))
    bm.faces.new(top)
    for i in range(len(outline)):
        j = (i + 1) % len(outline)
        bm.faces.new((bot[i], bot[j], top[j], top[i]))


def torus(bm, major, minor, matrix, n_major=20, n_minor=5):
    rings = []
    for i in range(n_major):
        a = 2 * math.pi * i / n_major
        rings.append([bm.verts.new(matrix @ Vector(((major + minor * math.cos(b)) * math.cos(a),
                                                     (major + minor * math.cos(b)) * math.sin(a), minor * math.sin(b))))
                      for b in (2 * math.pi * k / n_minor for k in range(n_minor))])
    for i in range(n_major):
        r0, r1 = rings[i], rings[(i + 1) % n_major]
        for k in range(n_minor):
            bm.faces.new((r0[k], r1[k], r1[(k + 1) % n_minor], r0[(k + 1) % n_minor]))


def gear_outline(cx, cy, root, tip, teeth):
    step = 2 * math.pi / teeth
    pts = []
    for t in range(teeth):
        for frac, r in ((0.0, root), (0.15, tip), (0.45, tip), (0.6, root)):
            pts.append((cx + r * math.cos((t + frac) * step), cy + r * math.sin((t + frac) * step)))
    return pts


def disc_uv(obj, centre, radius, up, right):
    """UVs 0..1 across a disc of `radius` about `centre`, texture up along `up`: the dial texture once."""
    me = obj.data
    layer = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    for loop in me.loops:        # the disc is built unrotated under the root: world = location + local
        p = obj.location + me.vertices[loop.vertex_index].co - centre
        layer.data[loop.index].uv = (0.5 + p.dot(right) / (2 * radius), 0.5 + p.dot(up) / (2 * radius))


def jewel(x, y, z):
    """A jewel setting: brass chaton with the steel pivot showing in its middle."""
    return [kit.cyl("chaton", 0.0016, 0.0005, (x, y, z + 0.00025), segments=10, bevel=0, mat="brass"),
            kit.cyl("pivot", 0.0005, 0.0003, (x, y, z + 0.00065), segments=8, bevel=0, mat="iron")]


def screw(x, y, z):
    return kit.cyl("screw", 0.0010, 0.0006, (x, y, z + 0.0003), segments=10, bevel=0, mat="iron")


# ---------- the case ----------

def case():
    """Domed back on the bench, band, bezel lip; open at the top down to the floor the pillar plate sits on."""
    profile = [(0.0, 0.0), (0.028, 0.0019), (0.036, 0.0033), (0.0404, 0.0049), (CASE_R, 0.0055), (CASE_R, 0.0105),
               (CASE_R - 0.0007, BEZEL_TOP - 0.0005), (CASE_R - 0.0025, BEZEL_TOP), (0.0367, BEZEL_TOP - 0.0003),
               (0.0362, FLOOR_Z), (0.0, FLOOR_Z)]
    return kit.lathe("case", profile, (0, 0, 0), segments=SEG, mat="brass")


def cover():
    """The hunter cover: a domed shell built closed over the bezel, then swung open about the hinge."""
    z0 = BEZEL_TOP
    profile = [(0.0, z0 + LID_RISE - LID_T), (0.020, z0 + 0.0022), (0.0395, z0), (CASE_R, z0), (CASE_R, z0 + 0.0011),
               (0.030, z0 + 0.0030), (0.015, z0 + 0.0037), (0.0, z0 + LID_RISE)]
    lid = kit.lathe("cover", profile, (0, 0, 0), segments=SEG, mat="brass")
    lid.matrix_basis = Matrix.Translation(HINGE) @ Matrix.Rotation(-OPEN, 4, "X") @ Matrix.Translation(-HINGE) @ \
        lid.matrix_basis
    return lid


def hinge_and_pendant():
    pieces = [kit.cyl("hinge_knuckle", 0.0019, 0.0058, (x, HINGE.y, HINGE.z), axis="X", segments=12, bevel=0,
                      mat="brass") for x in (-0.0062, 0.0, 0.0062)]
    pieces.append(kit.box("hinge_block", (0.018, 0.0025, 0.004), (0, CASE_R + 0.0006, HINGE.z - 0.0022), bevel=0.0003,
                          segments=1, mat="brass"))
    r, y0, y1 = STEM
    cr, c0, c1 = CROWN
    pieces += [kit.cyl("stem", r, y0 - y1, (0, (y0 + y1) / 2, PENDANT_Z), axis="Y", segments=12, bevel=0, mat="brass"),
               kit.cyl("crown", cr, c0 - c1, (0, (c0 + c1) / 2, PENDANT_Z), axis="Y", segments=16, bevel=0.0006,
                       mat="brass"),
               kit.cyl("crown_cap", 0.0022, 0.0014, (0, c1 - 0.0007, PENDANT_Z), axis="Y", segments=10, bevel=0,
                       mat="brass")]
    major, minor, tilt = BOW
    front = Vector((0, c1 - 2 * major - 0.0015, 0))
    centre = front + Vector((0, major + minor, minor))
    bm = bmesh.new()
    torus(bm, major, minor, Matrix.Translation(front) @ Matrix.Rotation(tilt, 4, "X") @
          Matrix.Translation(centre - front), n_major=16)
    pieces.append(kit.from_bmesh("bow", bm, mat="brass", origin=centre))
    return pieces


# ---------- the movement ----------

def movement():
    pieces = [kit.cyl("pillar_plate", PLATE_R, PLATE_TOP - FLOOR_Z, (0, 0, (FLOOR_Z + PLATE_TOP) / 2), segments=SEG,
                      bevel=0, mat="brass")]
    bm = bmesh.new()
    for name, x, y, root, tip, teeth, z, t in WHEELS:
        prism(bm, gear_outline(x, y, root, tip, teeth), z, z + t)
        if z > PLATE_TOP:          # a wheel above the plate stands on its arbor
            pieces.append(kit.cyl("arbor", 0.0007, z - PLATE_TOP, (x, y, (z + PLATE_TOP) / 2), segments=8, bevel=0,
                                  mat="iron"))
        pieces += jewel(x, y, z + t)
    pieces.append(kit.from_bmesh("train", bm, mat="brass", origin=(0, 0, PLATE_TOP)))

    # Balance under its cock: rim with three arms on the staff, the cock's round head over it, its tail on a foot.
    b = BALANCE
    bm = bmesh.new()
    torus(bm, BALANCE_R, 0.0006, Matrix.Translation((b.x, b.y, BALANCE_Z)), n_major=24, n_minor=4)
    for k in range(3):
        a = 2 * math.pi * k / 3 + 0.5
        geom = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.scale(bm, vec=(BALANCE_R, 0.0007, 0.0005), verts=geom)
        bmesh.ops.transform(bm, matrix=Matrix.Translation((b.x + BALANCE_R / 2 * math.cos(a),
                                                           b.y + BALANCE_R / 2 * math.sin(a), BALANCE_Z)) @
                            Matrix.Rotation(a, 4, "Z"), verts=geom)
    pieces.append(kit.from_bmesh("balance_wheel", bm, mat="brass", origin=(b.x, b.y, BALANCE_Z)))
    pieces.append(kit.cyl("balance_staff", 0.0006, COCK[0] - PLATE_TOP, (b.x, b.y, (COCK[0] + PLATE_TOP) / 2),
                          segments=8, bevel=0, mat="iron"))
    tail = Vector((b.x - 0.010, b.y - 0.017, 0))           # toward the plate's edge
    bm = bmesh.new()
    d = (tail - b).normalized()
    n = Vector((-d.y, d.x, 0))
    head = [b + Vector((0.0048 * math.cos(a), 0.0048 * math.sin(a), 0))
            for a in (math.atan2(n.y, n.x) + math.pi * k / 8 for k in range(9))]
    outline = [(p.x, p.y) for p in head] + [((tail - n * 0.0030).x, (tail - n * 0.0030).y),
                                             ((tail + n * 0.0030).x, (tail + n * 0.0030).y)]
    prism(bm, outline, *COCK)
    kit.bevel_hard_edges(bm, 0.0003, segments=1)
    pieces.append(kit.from_bmesh("balance_cock", bm, mat="brass", origin=(b.x, b.y, COCK[1])))
    foot = tail - d * 0.002
    pieces.append(kit.cyl("cock_foot", 0.0026, COCK[0] - PLATE_TOP, (foot.x, foot.y, (COCK[0] + PLATE_TOP) / 2),
                          segments=12, bevel=0, mat="brass"))
    pieces += jewel(b.x, b.y, COCK[1])
    pieces.append(screw(foot.x, foot.y, COCK[1]))
    for x, y in ((-0.028, 0.016), (0.027, 0.014), (0.024, -0.020), (-0.030, -0.006), (0.000, 0.030)):
        pieces.append(screw(x, y, PLATE_TOP))
    return pieces


# ---------- beside it ----------

def removed_dial():
    """The dial, face up on the bench: a thin enamel disc carrying clock_face.png once (no hands)."""
    c, r, t, turn = DIAL
    bm = bmesh.new()
    rim = [(c.x + r * math.cos(2 * math.pi * k / 40), c.y + r * math.sin(2 * math.pi * k / 40)) for k in range(40)]
    prism(bm, rim, 0.0, t)
    obj = kit.from_bmesh("loose_dial", bm, mat="clock_face", origin=(c.x, c.y, t))
    up = Vector((math.cos(turn), math.sin(turn), 0))
    disc_uv(obj, Vector((c.x, c.y, t)), r, up=up, right=up.cross(Vector((0, 0, 1))))
    return obj


def screwdriver():
    """A watchmaker's screwdriver: a plain steel handle with a brass swivel head and a thinner steel blade. It
    lies flat on its handle, as a real one rests: the blade and its flat bit stay 2 mm clear of the bench."""
    end, heading = DRIVER
    hr, hl, br, bl = 0.0032, 0.050, 0.0011, 0.032       # handle radius, length; blade radius, length
    place = Matrix.Translation((end.x, end.y, hr)) @ Matrix.Rotation(heading, 4, "Z")    # axis at handle height
    bm = bmesh.new()

    def rod(x0, x1, radius, segs):
        geom = bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=radius, radius2=radius,
                                     depth=x1 - x0)["verts"]
        bmesh.ops.transform(bm, matrix=place @ Matrix.Translation(((x0 + x1) / 2, 0, 0)) @
                            Matrix.Rotation(math.pi / 2, 4, "Y"), verts=geom)

    rod(0.0, hl, hr, 12)
    rod(hl, hl + bl, br, 8)
    geom = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.scale(bm, vec=(0.004, 0.0018, 0.0005), verts=geom)
    bmesh.ops.transform(bm, matrix=place @ Matrix.Translation((hl + bl + 0.0015, 0, 0)), verts=geom)
    steel = kit.from_bmesh("screwdriver", bm, mat="iron", origin=place.translation)
    bm = bmesh.new()
    geom = bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.0026, radius2=0.0026, depth=0.004)["verts"]
    bmesh.ops.transform(bm, matrix=place @ Matrix.Translation((-0.002, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Y"),
                        verts=geom)
    head = kit.from_bmesh("swivel_head", bm, mat="brass", origin=place.translation)
    return [steel, head]


def build():
    kit.root(ID)
    kit.join("watch", [case(), cover()] + hinge_and_pendant() + movement() + [removed_dial()] + screwdriver())
    kit.col("pocket_watch", (0.262, 0.146, 0.098), (-0.0056, -0.0031, 0.049))


def render():
    """The kit's three shots plus the movement from the desk view's angle, the train close, the cover's hinge, and
    a low view along the bench (what rests on it), and the room's zoom_desk direction (prop yawed 20 degrees)."""
    move = Vector((0.0, 0.0, PLATE_TOP))
    train = Vector((0.006, -0.004, 0.010))
    hinge = HINGE + Vector((0, 0, 0.005))
    low = Vector((-0.005, 0.0, 0.006))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("movement", move + Vector((0.03, -0.15, 0.17)), move, 55),
                                 ("train", train + Vector((0.03, -0.07, 0.07)), train, 70),
                                 ("hinge", hinge + Vector((-0.10, 0.08, 0.10)), hinge, 60),
                                 ("low", low + Vector((0.0, -0.55, 0.015)), low, 50),
                                 ("desk_view", Vector((0.718, -1.154, 0.85)).normalized() * 0.5,
                                  Vector((-0.02, 0, 0.01)), 50)))
