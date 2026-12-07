"""Safe (P6): a blackened-iron floor safe against the west wall; four symbol drums on its door take the code.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh safe build check export render

Blender frame: metres, Z up, origin on the floor at the middle of the back, the front faces -Y.

What the game drives (Assets/Game/Art/README.md, props.json):
    Door          swings open 105 degrees (RoomBuilder) about its hinge at the front left corner; pivot on the hinge
                  axis. It carries the drum housing, the handle's rosette and the hinge straps.
    Dial0..Dial3  the symbol drums, left to right; CodeDial turns one a quarter turn about its local X per click
                  (Unity Euler(k * 90, 0, 0) shows symbol k), so face k carries the k-th symbol of star circle
                  triangle square (symbol_engraved_*): front, underside, back, top. In Blender the drum turns -90
                  degrees about X per step, so the face below the window rolls up into it.
    Handle        the brass two-armed handle (CodeHandle: try the code). Pivot on its spindle.

Construction: an iron plinth; the body, an iron box with a front opening onto a felt floor (z 0.042, where
RoomBuilder lays the door key and note4) and a walnut shelf on iron cleats; the door, a slab with a stepped plug
that fits the opening (bolt heads on its lock edge; on its inner face, seen with the door open, the boltwork: a
steel back plate in a brass bead, the brass lock case, the bolt bar and its link, hinge-side dogs), a brass bead
inset round its face, an iron drum housing with a bead-framed window per drum, the handle on a brass rosette, and
two brass barrel hinges (the upper knuckle of each on the door, the lower on the body, with a strap on the door
and a leaf on the side).
Bevels: 3 mm on the iron carcass and plinth, 2.5 mm on the door slab, 0.5 mm on brass and drum hardware.

Colliders: the body's boxes wrap the walls, floor and plinth around the opening (door_key and note4 stay
clickable with the door open); the Door's boxes wrap only the slab and its plug, never the drums or the handle.
"""
import math

import bmesh
from mathutils import Vector

import kit

ID = "safe"

# ---------- dimensions (metres, Blender frame) ----------
HALF_W = 0.31
BODY_Z = (0.03, 0.72)
FRONT_Y = -0.55                            # the body's front face (the door closes onto it)
WALL = 0.035
FLOOR_Z = 0.042                            # felt floor: note4 lies here; the door key's underside too
CAVITY = (2 * (HALF_W - WALL), BODY_Z[1] - WALL - FLOOR_Z)          # opening width, height
CAVITY_Z = (FLOOR_Z + BODY_Z[1] - WALL) / 2
PLINTH = (0.636, 0.60, 0.03)               # w, d, h (back flush with the wall)
SHELF_Z, SHELF_D = 0.395, 0.35             # underside height, depth from the back wall

HINGE = Vector((-HALF_W, -0.57, 0.0))      # Door pivot (props.json)
DOOR_Y = (-0.551, -0.587)                  # back, front
DOOR_Z = (0.032, 0.718)
PLUG = (0.538, 0.631, 0.044)               # w, h, depth into the opening (5 mm clear all round)
BEAD_INSET = 0.042
PANEL = (0.49, 0.006, 0.56)                # the door's raised (fielded) panel inside the bead: w, proud, h
PANEL_Y = DOOR_Y[1] - PANEL[1]             # its face: the housing, rosette and handle stand on it
INNER_PLATE = (PLUG[0] - 0.06, 0.003, PLUG[1] - 0.06)        # the steel back plate on the plug: w, thick, h
INNER_BEAD_INSET, INNER_BEAD_R = 0.014, 0.0022
LOCK_CASE = (0.10, 0.014, 0.12)            # w, proud, h; behind the handle
BOLT_BAR = (0.205, 0.024, 0.008)           # x, width, thickness: the lock side's vertical bar
BOLT_Z = (0.17, 0.36, 0.55)                # the three bolts: heads on the plug's lock edge, staples on the bar
DOG, DOG_Z = (0.022, 0.026, 0.05), (0.17, 0.55)               # hinge-side dogs: w, proud, h; heights
LIFT_Z, LIFT_R, LIFT_WIRE = 0.60, 0.045, 0.0055      # side lifting handles: height, bail radius, wire radius

DIAL_X = (-0.165, -0.055, 0.055, 0.165)    # props.json Dial pivots
DIAL_C = Vector((0.0, -0.64, 0.47))        # drum axis (y, z)
DRUM_W, DRUM_H, DRUM_CHAMFER = 0.080, 0.087, 0.013
SYMBOL = 0.058                             # decal quad (the symbol itself fills ~69 %: 40 mm)
SYMBOLS = ("star", "circle", "triangle", "square")                  # Symbols.All order
WINDOW = (0.058, 0.070)                    # w, h: the drum's face and a sliver of its chamfers
HOUSING_X = 0.220                          # half width
HOUSING_IN = 0.0545                        # inner half height (clears the drum's corners, r 0.0531)
HOUSING_T = 0.006
HOUSING_FRONT = (-0.6935, -0.6995)         # front plate back and front faces

HANDLE_C = Vector((0.0, -0.63, 0.24))      # Handle pivot (props.json)
HANDLE_HALF = 0.111
ROSETTE_R = 0.045

KNUCKLE_R, KNUCKLE_L = 0.019, 0.039
HINGE_Z = (0.17, 0.58)                     # the joint between each hinge's two knuckles


# ---------- own geometry ----------

def body_shell():
    """The carcass: a block with the cavity open at the front (slot 1 = felt on the floor)."""
    bm = bmesh.new()
    zc, h = (BODY_Z[0] + BODY_Z[1]) / 2, BODY_Z[1] - BODY_Z[0]
    front, back = kit.rect(bm, 2 * HALF_W, h, FRONT_Y, zc), kit.rect(bm, 2 * HALF_W, h, 0.0, zc)
    opening = kit.rect(bm, *CAVITY, FRONT_Y, CAVITY_Z)
    inner = kit.rect(bm, *CAVITY, -WALL, CAVITY_Z)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((front[k], front[n], opening[n], opening[k]))
        bm.faces.new((front[k], back[k], back[n], front[n]))
        wall = bm.faces.new((opening[k], opening[n], inner[n], inner[k]))
        wall.material_index = 1 if k == 0 else 0
    bm.faces.new(list(reversed(back)))
    bm.faces.new(inner)
    kit.bevel_hard_edges(bm, 0.003)
    return kit.from_bmesh("carcass", bm, mat=["iron", "felt"], origin=(0, FRONT_Y / 2, zc))


def plate_with_holes(bm, xs, zs, holes, y_front, y_back):
    """A flat plate in the XZ plane over the grid xs x zs, leaving out the cells (column, row) in `holes`."""
    f = {(i, j): bm.verts.new((x, y_front, z)) for i, x in enumerate(xs) for j, z in enumerate(zs)}
    b = {(i, j): bm.verts.new((x, y_back, z)) for i, x in enumerate(xs) for j, z in enumerate(zs)}

    def solid(i, j):
        return 0 <= i < len(xs) - 1 and 0 <= j < len(zs) - 1 and (i, j) not in holes

    for i in range(len(xs) - 1):
        for j in range(len(zs) - 1):
            if not solid(i, j):
                continue
            bm.faces.new((f[i, j], f[i + 1, j], f[i + 1, j + 1], f[i, j + 1]))
            bm.faces.new((b[i, j + 1], b[i + 1, j + 1], b[i + 1, j], b[i, j]))
            if not solid(i - 1, j):
                bm.faces.new((f[i, j], f[i, j + 1], b[i, j + 1], b[i, j]))
            if not solid(i + 1, j):
                bm.faces.new((f[i + 1, j], b[i + 1, j], b[i + 1, j + 1], f[i + 1, j + 1]))
            if not solid(i, j - 1):
                bm.faces.new((f[i, j], b[i, j], b[i + 1, j], f[i + 1, j]))
            if not solid(i, j + 1):
                bm.faces.new((f[i, j + 1], f[i + 1, j + 1], b[i + 1, j + 1], b[i, j + 1]))


def housing():
    """The drum housing: an iron box open to the door, its front plate cut with one window per drum, a brass bead
    round each window, and the drums' common axle with brass spacers between them."""
    yb, yf = HOUSING_FRONT
    z_in = (DIAL_C.z - HOUSING_IN, DIAL_C.z + HOUSING_IN)
    z_out = (z_in[0] - HOUSING_T, z_in[1] + HOUSING_T)
    xs = sorted({-HOUSING_X, HOUSING_X} | {x + s * WINDOW[0] / 2 for x in DIAL_X for s in (-1, 1)})
    zs = [z_out[0], DIAL_C.z - WINDOW[1] / 2, DIAL_C.z + WINDOW[1] / 2, z_out[1]]
    holes = {(xs.index(x - WINDOW[0] / 2), 1) for x in DIAL_X}
    bm = bmesh.new()
    plate_with_holes(bm, xs, zs, holes, yf, yb)
    kit.bevel_hard_edges(bm, 0.0015, segments=1)
    pieces = [kit.from_bmesh("housing_front", bm, mat="iron", origin=(0, yb, DIAL_C.z))]
    depth, yc = DOOR_Y[1] - yb, (DOOR_Y[1] + yb) / 2
    for z in (z_out[0] + HOUSING_T / 2, z_out[1] - HOUSING_T / 2):
        pieces.append(kit.box("housing_plate", (2 * HOUSING_X, depth, HOUSING_T), (0, yc, z), bevel=0.0015,
                              segments=1, mat="iron"))
    for s in (-1, 1):
        pieces.append(kit.box("housing_end", (HOUSING_T, depth, 2 * HOUSING_IN), (s * (HOUSING_X - HOUSING_T / 2),
                                                                                   yc, DIAL_C.z),
                              bevel=0.0015, segments=1, mat="iron"))
    bead = [(-0.001, 0.0), (0.001, 0.0), (0.001, 0.0006), (0.0005, 0.0011), (-0.0005, 0.0011), (-0.001, 0.0006)]
    for x in DIAL_X:
        a, c = WINDOW[0] / 2 + 0.002, WINDOW[1] / 2 + 0.002
        path = [(x - a, yf, DIAL_C.z - c), (x + a, yf, DIAL_C.z - c), (x + a, yf, DIAL_C.z + c), (x - a, yf, DIAL_C.z + c)]
        pieces.append(kit.moulding(bead, path, name="window_bead", mat="brass", closed=True, up=(0, -1, 0)))
    inner_x = HOUSING_X - HOUSING_T
    pieces.append(kit.cyl("drum_axle", 0.004, 2 * inner_x, DIAL_C, axis="X", segments=12, bevel=0, mat="iron"))
    gap_ends = [(-inner_x, DIAL_X[0] - DRUM_W / 2)] + \
               [(a + DRUM_W / 2, b - DRUM_W / 2) for a, b in zip(DIAL_X, DIAL_X[1:])] + [(DIAL_X[-1] + DRUM_W / 2,
                                                                                          inner_x)]
    for x0, x1 in gap_ends:
        pieces.append(kit.cyl("drum_spacer", 0.014, x1 - x0 - 0.001, ((x0 + x1) / 2, DIAL_C.y, DIAL_C.z), axis="X",
                              segments=24, bevel=0.0005, mat="brass"))
    return pieces


def drum(x):
    """A brass drum: a square prism with broad chamfers (octagonal section), turning on the axle (along X)."""
    h, c = DRUM_H / 2, DRUM_H / 2 - DRUM_CHAMFER
    section = [(-h, -c), (-c, -h), (c, -h), (h, -c), (h, c), (c, h), (-c, h), (-h, c)]   # (y, z) round the axis
    bm = bmesh.new()
    ends = [[bm.verts.new((x + s * DRUM_W / 2, DIAL_C.y + y, DIAL_C.z + z)) for y, z in section] for s in (-1, 1)]
    bm.faces.new(ends[0])
    bm.faces.new(list(reversed(ends[1])))
    for k in range(8):
        n = (k + 1) % 8
        bm.faces.new((ends[0][k], ends[1][k], ends[1][n], ends[0][n]))
    kit.bevel_hard_edges(bm, 0.0005, segments=2)
    return kit.from_bmesh("drum_" + "abcd"[DIAL_X.index(x)], bm, mat="brass", origin=(x, DIAL_C.y, DIAL_C.z))


def symbol_faces(i, x):
    """Face k shows SYMBOLS[k]: front (up +Z), underside (up -Y), back (up -Z), top (up +Y); each is the front face
    turned +90 degrees about X k times, the inverse of the drum's step."""
    faces = []
    normal, up = Vector((0, -1, 0)), Vector((0, 0, 1))
    for k, kind in enumerate(SYMBOLS):
        centre = Vector((x, DIAL_C.y, DIAL_C.z)) + normal * (DRUM_H / 2 + 0.0003)
        faces.append(kit.decal(f"dial{i}_face{k}", (SYMBOL, SYMBOL), centre, normal, "symbol_engraved_" + kind, up=up))
        normal, up = Vector((0, -normal.z, normal.y)), Vector((0, -up.z, up.y))       # +90 degrees about X
    return faces


def dome(name, radius, at, mat):
    """A round-headed screw or rivet on the door's inner face, domed toward +Y (into the safe)."""
    profile = [(radius, 0.0), (0.94 * radius, 0.22 * radius), (0.75 * radius, 0.43 * radius),
               (0.45 * radius, 0.58 * radius), (0.0, 0.63 * radius)]
    return kit.lathe(name, profile, at, axis="Y", segments=16, mat=mat)


def boltwork():
    """The door's inner face, which shows when it stands open: a machined steel back plate inside a brass bead, held
    by domed brass screws; the brass lock case behind the handle's spindle and its steel link to the bolt bar on
    the lock side, guided by three brass staples (the bolts' heads show on the plug's edge); and two iron dogs on
    the hinge side, which keep the door shut if its hinges are cut. Domes, the bead and bevels catch the room's
    light, which falls on this face only at a slant."""
    back = DOOR_Y[0] + PLUG[2]                       # the plug's back face
    face = back + INNER_PLATE[1]                     # the plate's face
    pw, ph = INNER_PLATE[0], INNER_PLATE[2]
    pieces = [kit.box("inner_plate", INNER_PLATE, (0, back + INNER_PLATE[1] / 2, CAVITY_Z), bevel=0.0008,
                      segments=1, mat="steel")]
    a, z0, z1 = pw / 2 - INNER_BEAD_INSET, CAVITY_Z - ph / 2 + INNER_BEAD_INSET, CAVITY_Z + ph / 2 - INNER_BEAD_INSET
    r = INNER_BEAD_R
    bead = [(-r, 0.0), (r, 0.0)] + [(r * math.cos(t), r * math.sin(t)) for t in
                                     (math.radians(d) for d in (30, 60, 90, 120, 150))]
    pieces.append(kit.moulding(bead, [(-a, face, z0), (a, face, z0), (a, face, z1), (-a, face, z1)],
                               name="inner_bead", mat="brass", closed=True, up=(0, 1, 0)))
    sx, sz = pw / 2 - 0.027, ph / 2 - 0.027
    for x in (-sx, sx):
        for z in (CAVITY_Z - sz, CAVITY_Z + sz):
            pieces.append(dome("plate_screw", 0.0055, (x, face, z), "brass"))

    cw, cd, ch = LOCK_CASE
    case_z = HANDLE_C.z + 0.01
    pieces.append(kit.box("lock_case", LOCK_CASE, (0, face + cd / 2, case_z), bevel=0.0015, segments=2, mat="brass"))
    for x in (-cw / 2 + 0.011, cw / 2 - 0.011):
        for z in (case_z - ch / 2 + 0.011, case_z + ch / 2 - 0.011):
            pieces.append(dome("case_screw", 0.0035, (x, face + cd, z), "steel"))
    pieces.append(kit.box("spindle_boss", (0.02, 0.005, 0.02), (HANDLE_C.x, face + cd + 0.0025, HANDLE_C.z),
                          bevel=0.001, segments=1, mat="steel"))

    bar_x, bar_w, bar_t = BOLT_BAR
    pieces.append(kit.box("bolt_bar", (bar_w, bar_t, 0.50), (bar_x, face + bar_t / 2, CAVITY_Z), bevel=0.0012,
                          segments=2, mat="steel"))
    for z in BOLT_Z:
        pieces.append(kit.box("bolt_staple", (bar_w + 0.016, 0.004, 0.014), (bar_x, face + bar_t + 0.002, z),
                              bevel=0.0012, segments=2, mat="brass"))
    link_x0, link_x1, link_z = cw / 2 - 0.004, bar_x - bar_w / 2 + 0.004, case_z + ch / 2 - 0.03
    pieces.append(kit.box("bolt_link", (link_x1 - link_x0, 0.004, 0.016), ((link_x0 + link_x1) / 2, face + cd + 0.002,
                                                                           link_z), bevel=0.001, segments=2, mat="steel"))
    for x in (link_x0 + 0.006, link_x1 - 0.006):
        pieces.append(dome("link_pin", 0.0045, (x, face + cd + 0.004, link_z), "brass"))

    for z in DOG_Z:
        pieces.append(kit.box("hinge_dog", DOG, (-PLUG[0] / 2 + 0.006 + DOG[0] / 2, back + DOG[1] / 2, z), bevel=0.0015,
                              segments=2, mat="iron"))
    return pieces


def door():
    """Slab, plug, bolt heads, the boltwork on its inner face, the face bead, rosette, hinge straps and
    knuckles."""
    yb, yf = DOOR_Y
    zc = (DOOR_Z[0] + DOOR_Z[1]) / 2
    pieces = [kit.box("door_slab", (2 * HALF_W, yb - yf, DOOR_Z[1] - DOOR_Z[0]), (0, (yb + yf) / 2, zc),
                      bevel=0.0025, mat="iron"),
              kit.box("door_plug", (PLUG[0], PLUG[2], PLUG[1]), (0, yb + PLUG[2] / 2, CAVITY_Z), bevel=0.0025,
                      mat="iron")]
    plug_x = PLUG[0] / 2
    for z in BOLT_Z:
        pieces.append(kit.cyl("bolt_head", 0.009, 0.004, (plug_x + 0.0005, yb + PLUG[2] / 2, z), axis="X",
                              segments=20, bevel=0.0005, mat="brass"))
    pieces += boltwork()
    a, z0, z1 = HALF_W - BEAD_INSET, DOOR_Z[0] + BEAD_INSET, DOOR_Z[1] - BEAD_INSET
    bead = [(-0.0016, 0.0), (0.0016, 0.0), (0.0016, 0.0008), (0.0008, 0.0015), (-0.0008, 0.0015), (-0.0016, 0.0008)]
    pieces.append(kit.moulding(bead, [(-a, yf, z0), (a, yf, z0), (a, yf, z1), (-a, yf, z1)], name="door_bead",
                               mat="brass", closed=True, up=(0, -1, 0)))
    pieces.append(kit.box("door_panel", (PANEL[0], PANEL[1] + 0.001, PANEL[2]), (0, yf - PANEL[1] / 2 + 0.0005, zc),
                          bevel=0.004, segments=1, mat="iron"))
    pieces.append(kit.cyl("rosette", ROSETTE_R, 0.003, (HANDLE_C.x, PANEL_Y - 0.0015, HANDLE_C.z), axis="Y", segments=40,
                          bevel=0.0006, mat="brass"))
    for zh in HINGE_Z:
        z = zh + 0.001 + KNUCKLE_L / 2
        pieces.append(kit.cyl("hinge_knuckle", KNUCKLE_R, KNUCKLE_L, (HINGE.x, HINGE.y, z), segments=32,
                              bevel=0.0005, mat="brass"))
        pieces.append(kit.lathe("hinge_finial", [(KNUCKLE_R - 0.001, 0.0), (0.016, 0.003), (0.009, 0.0065),
                                                  (0.0, 0.008)], (HINGE.x, HINGE.y, z + KNUCKLE_L / 2), segments=32,
                                mat="brass"))
        strap_x = (HINGE.x, -0.278)
        pieces.append(kit.box("hinge_strap", (strap_x[1] - strap_x[0], 0.003, KNUCKLE_L),
                              ((strap_x[0] + strap_x[1]) / 2, yf - 0.0015, z), bevel=0.0005, segments=1, mat="brass"))
    return pieces


def handle():
    """Spindle boss on the rosette and a turned bar with ball grips (the bar at the props.json Handle depth)."""
    yf = PANEL_Y - 0.003                    # rosette face
    tip = HANDLE_C.y - 0.034
    boss = [(0.0, 0.0), (0.011, 0.0), (0.015, 0.002), (0.017, 0.006), (0.017, 0.011), (0.021, 0.015),
            (0.021, 0.030), (0.025, 0.040), (0.032, yf - tip - 0.006), (0.034, yf - tip - 0.002),
            (0.034, yf - tip), (0.0, yf - tip)]
    pieces = [kit.lathe("handle_boss", boss, (HANDLE_C.x, tip, HANDLE_C.z), axis="Y", segments=32, mat="brass")]
    half = [(0.0, 0.0), (0.006, 0.0006), (0.0105, 0.004), (0.0125, 0.011), (0.0105, 0.018), (0.0062, 0.022),
            (0.0070, 0.026), (0.0085, 0.085)]
    bar = half + [(r, 2 * HANDLE_HALF - h) for r, h in reversed(half[:-1])]
    bar_y = HANDLE_C.y - 0.015
    pieces.append(kit.lathe("handle_bar", bar, (HANDLE_C.x - HANDLE_HALF, bar_y, HANDLE_C.z), axis="X", segments=20,
                            mat="brass"))
    return pieces, (yf, tip)


def lifting_handle(side):
    """A brass bail hanging on two lugs from a backplate on one side wall, for carrying the safe."""
    x = side * HALF_W
    yc = FRONT_Y / 2
    out = side * (0.004 + 0.007)                 # the bail's plane, clear of the backplate
    pieces = [kit.box("lift_plate", (0.004, 2 * LIFT_R + 0.04, 0.026), (x + side * 0.002, yc, LIFT_Z), bevel=0.0005,
                      segments=1, mat="brass")]
    for s in (-1, 1):
        pieces.append(kit.cyl("lift_lug", 0.008, 0.014, (x + side * 0.011, yc + s * LIFT_R, LIFT_Z), axis="X",
                              segments=16, bevel=0.0005, mat="brass"))
    bm = bmesh.new()
    n, m = 18, 8
    rings = []
    for i in range(n + 1):
        a = math.pi + math.pi * i / n                  # the lower half circle, hanging down
        axis = Vector((0, math.cos(a), math.sin(a)))
        centre = Vector((x + out, yc, LIFT_Z)) + axis * LIFT_R
        rings.append([bm.verts.new(centre + (axis * math.cos(b) + Vector((1, 0, 0)) * math.sin(b)) * LIFT_WIRE)
                      for b in (2 * math.pi * k / m for k in range(m))])
    for r0, r1 in zip(rings, rings[1:]):
        for k in range(m):
            bm.faces.new((r0[k], r1[k], r1[(k + 1) % m], r0[(k + 1) % m]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    pieces.append(kit.from_bmesh("lift_bail", bm, mat="brass", origin=(x + out, yc, LIFT_Z - LIFT_R)))
    return pieces


# ---------- the prop ----------

def build():
    kit.root(ID)
    body = [body_shell(),
            kit.box("plinth", PLINTH, (0, -PLINTH[1] / 2, PLINTH[2] / 2), bevel=0.003, mat="iron"),
            kit.box("shelf", (CAVITY[0] - 0.001, SHELF_D, 0.015), (0, -WALL - SHELF_D / 2, SHELF_Z + 0.0075),
                    bevel=0.0015, mat="dark_walnut")]
    for s in (-1, 1):
        body.append(kit.box("shelf_cleat", (0.010, SHELF_D - 0.01, 0.010),
                            (s * (CAVITY[0] / 2 - 0.005), -WALL - SHELF_D / 2, SHELF_Z - 0.005), bevel=0.001,
                            segments=1, mat="iron"))
    for zh in HINGE_Z:                      # the body's half of each hinge: lower knuckle, finial, side leaf
        z = zh - 0.001 - KNUCKLE_L / 2
        body.append(kit.cyl("hinge_knuckle", KNUCKLE_R, KNUCKLE_L, (HINGE.x, HINGE.y, z), segments=32, bevel=0.0005,
                            mat="brass"))
        body.append(kit.lathe("hinge_finial", [(0.0, -0.008), (0.009, -0.0065), (0.016, -0.003),
                                                (KNUCKLE_R - 0.001, 0.0)], (HINGE.x, HINGE.y, z - KNUCKLE_L / 2),
                              segments=32, mat="brass"))
        body.append(kit.box("hinge_leaf", (0.006, 0.075, KNUCKLE_L), (-HALF_W - 0.003, HINGE.y + 0.005 + 0.0375, z),
                            bevel=0.0005, segments=1, mat="brass"))
    for side in (-1, 1):
        body += lifting_handle(side)
    kit.join("body", body)

    # The drums and the handle ride on the door: their parts are children of Door.
    dials = []
    for i, x in enumerate(DIAL_X):
        pivot = (x, DIAL_C.y, DIAL_C.z)
        dials.append(kit.part(f"Dial{i}", [drum(x)] + symbol_faces(i, x), pivot))
        kit.col(f"Dial{i}", (DRUM_W + 0.004, DRUM_H, DRUM_H), pivot, parent=f"Dial{i}")
    pieces, (y_back, tip) = handle()
    grip = kit.part("Handle", [kit.join("handle_mesh", pieces)], HANDLE_C)
    kit.part("Door", [kit.join("door_mesh", door() + housing())] + dials + [grip], HINGE)
    kit.col("Handle", (2 * HANDLE_HALF + 0.002, y_back - tip, 0.072), (HANDLE_C.x, (y_back + tip) / 2, HANDLE_C.z),
            parent="Handle")

    # Door: the slab and its plug only (not the housing, drums or handle in front of it).
    yb, yf = DOOR_Y
    kit.col("door_slab", (2 * HALF_W, yb - yf, DOOR_Z[1] - DOOR_Z[0]), (0, (yb + yf) / 2, (DOOR_Z[0] + DOOR_Z[1]) / 2),
            parent="Door")
    kit.col("door_plug", (PLUG[0], PLUG[2], PLUG[1]), (0, yb + PLUG[2] / 2, CAVITY_Z), parent="Door")

    # Body: walls, top, back, and floor with plinth, round the open front of the cavity.
    zw = (FLOOR_Z, BODY_Z[1])
    kit.col("floor", (PLINTH[0], PLINTH[1], FLOOR_Z), (0, -PLINTH[1] / 2, FLOOR_Z / 2))
    kit.col("back", (2 * HALF_W, WALL, zw[1] - zw[0]), (0, -WALL / 2, sum(zw) / 2))
    for s, name in ((-1, "side_left"), (1, "side_right")):
        kit.col(name, (WALL, -FRONT_Y - WALL, zw[1] - zw[0]), (s * (HALF_W - WALL / 2), (FRONT_Y - WALL) / 2,
                                                                sum(zw) / 2))
    kit.col("top", (CAVITY[0], -FRONT_Y - WALL, WALL), (0, (FRONT_Y - WALL) / 2, BODY_Z[1] - WALL / 2))


def render():
    """The kit's three shots, the room's zoom_safe view, the drums close, a hinge, the back and a low view along
    the floor; then the same zoom view and a three-quarter with the door swung open 105 degrees (the interior and
    its felt floor where the door key and note4 lie)."""
    import bpy
    zoom_eye = Vector((0.0, -1.55, 0.72))
    zoom_at = zoom_eye + Vector((0, 1.0, -math.tan(math.radians(13))))
    zoom_lens = 22.5 / 2 / math.tan(math.radians(21))           # the view's 42 degree vertical field
    dials = Vector((0.0, -0.70, 0.47))
    hinge = Vector((HINGE.x, HINGE.y, 0.40))
    shots = ["front", "three_quarter", "close", ("zoom", zoom_eye, zoom_at, zoom_lens),
             ("dials", dials + Vector((0.08, -0.36, 0.10)), dials, 50),
             ("hinge", hinge + Vector((-0.55, -0.45, 0.25)), hinge, 50),
             ("back", Vector((0.85, 0.62, 1.15)), Vector((0.0, -0.1, 0.35)), 35),
             ("low", Vector((0.35, -1.6, 0.03)), Vector((0.0, -0.4, 0.06)), 40)]
    paths = kit.render(ID, shots=shots)
    door_part = bpy.data.objects["Door"]
    saved = door_part.rotation_euler.copy()
    door_part.rotation_euler.z = math.radians(-105)            # Unity +105 about Y is -105 about Blender Z
    try:
        paths += kit.render(ID, shots=[("open_zoom", zoom_eye, zoom_at, zoom_lens),
                                       ("open", Vector((0.75, -1.45, 0.95)), Vector((0.0, -0.3, 0.25)), 35)])
    finally:
        door_part.rotation_euler = saved
    return paths
