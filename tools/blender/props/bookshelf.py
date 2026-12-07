"""Bookshelf (P1, east wall): a walnut library bookcase on a plinth, four clue books on the middle shelf and a sliding
panel in its base hiding the small key.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh bookshelf build check export render

Blender frame (kit docstring): metres, Z up, the front faces -Y, +X is the viewer's right; the origin is on the
floor at the wall plane, and the case's back stands on y = 0.

What the game drives (Assets/Game/Art/README.md, props.json):
    Book_sun, Book_wave, Book_tree, Book_moon   the clue books (red, blue, green, black spines with gilt
                  emblem_* decals). Pivot at the bottom centre of the spine's book; pressed, each slides 3 cm back.
                  Left to right on the shelf: tree, sun, moon, wave.
    Panel         the right-hand panel of the base. Solving P1 slides it 30 cm back into the compartment, where the
                  small key lies on the floor (anchor small_key); it runs clear of the floor and the shelf above.
    anchors       small_key on the compartment floor, gear_jar on the third shelf (kept free of books).

Construction: plinth with a base moulding, carcass sides, tongue-and-groove backboards, a face frame (outer stiles;
a muntin between the base openings and, above the base rail, a centre stile to the top in front of the upright
between the bays; bottom, base and top rails and the shelf lips, which abut the stiles), shelves per bay
(graduated: the top bay is the shortest), a moulded cornice. build() raises unless the face frame closes round its
openings: no two frame pieces share front area, rays from the front across the frame all meet it, none meets a
frame piece inside an opening. The plinth's back corners are notched 22 mm deep (SKIRTING_T) so the room's skirting
runs to the carcass sides. The base has two matching fielded panels in bolection-moulded openings: the left one is
fixed, the right one is the Panel; both are shaded at 5 degrees so the fielding reads.
Filler books stand in the face frame's openings, below the lip or rail above them (CLEARANCE), shorter than the
clue books; they never share a clue colour family next to one and leave the jar's place free. Some lean on a
neighbour, some carry a dark leather title label (no gilt: the four clue books are the only gilt ones). Only the
clue books are worn (strings.tsv obj.bookshelf: "only the four books of a different colour have worn spines"):
rubbed head and tail caps, hinges and band crests in the paler leather under the dye (WORN); the fillers are
unworn. build() raises if any filler or clue book touches the case or another book (BVH, with resting contact
eroded 0.3 mm). Spines are rounded (1.2 mm and up); boards have 1.5 mm bevels, the plinth 2.5 mm.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit

ID = "bookshelf"

# ---------- dimensions (metres, Blender frame) ----------
HALF_OUT, HALF = 1.04, 1.0                   # plinth / cornice, carcass
SIDE_T = 0.025
FRONT, FRONT_OUT, BACK = -0.37, -0.40, 0.0
FACE_T = 0.02                                # face frame depth (FRONT .. FRONT + FACE_T)
STILE_IN = 0.915                             # outer stiles run |x| STILE_IN .. HALF
MID = 0.025                                  # centre stile half-width
UPRIGHT = 0.0125                             # the upright between the bays, half thickness
BACKBOARD_T = 0.015
PLINTH_H = 0.085
FLOOR_TOP = 0.11                             # compartment floor = bottom rail top
SHELF_T, LIP_H = 0.025, 0.035
SHELVES = (0.565, 1.015, 1.465, 1.83)        # shelf tops; 1.015 carries the clue books, 1.465 the jar
TOP_Z = 2.13                                 # carcass top, cornice from here
TOP_RAIL_H = 0.06
CORNICE_H = 0.12
SKIRTING_T = 0.022                           # room_shell's skirting depth: the plinth is notched for it
CLEARANCE = 0.012                            # filler books stay this far below the lip or rail above
PANEL_SMOOTH = 5.0                           # degrees: the fielding's 10 degree slope keeps its edges
OPENING = (MID, STILE_IN, FLOOR_TOP, 0.53)   # right base opening: x0, x1, z0, z1 (mirrored for the left)
PANEL_GAP = 0.002
PANEL_Y = (-0.354, -0.330)                   # front (field), back
PANEL_MARGIN_Y, PANEL_INSET = -0.346, 0.045
PANEL_PIVOT = Vector((0.47, -0.34, 0.31))    # props.json Panel pivot

BOOK = (0.056, 0.262, 0.34)                  # clue book: spine width, depth, height (props.json part size)
BOOK_FRONT = -0.357
BOOKS = (("tree", -0.5867, "book_green"), ("sun", -0.1054, "book_red"), ("moon", 0.2879, "book_black"),
         ("wave", 0.7264, "book_blue"))      # README clue colours; x from props.json
BANDS = (0.045, 0.105, 0.235, 0.295)         # raised bands on a clue spine (from its bottom); emblem between 2 and 3
EMBLEM = 0.046
CLUE_ROUND = 0.004                           # spine rounding: leaves a flat 48 mm for the emblem
KEY = Vector((0.47, -0.2, FLOOR_TOP))
JAR = Vector((0.74, -0.2, 1.465))
JAR_CLEAR = (0.652, 0.828)                   # no books here on the jar's shelf

FILLERS = ("book_umber", "book_oxblood", "book_ochre", "book_plum", "book_slate", "book_moss", "book_sand")
FILLER_WEIGHTS = (3.0, 2.0, 0.7, 1.2, 1.4, 1.4, 0.5)
CLUE_SHELF_FILLERS = ("book_umber", "book_ochre", "book_plum", "book_slate", "book_sand")   # no red or green kin
AVOID_NEXT = {"book_red": {"book_oxblood", "book_umber", "book_plum"}, "book_green": {"book_moss", "book_slate"},
              "book_blue": {"book_slate", "book_plum"}, "book_black": {"book_plum", "book_umber"}}
LABEL = {"book_ochre": "book_oxblood", "book_sand": "book_oxblood", "book_moss": "book_black",
         "book_slate": "book_oxblood", "book_umber": "book_black", "book_oxblood": "book_black",
         "book_plum": "book_black"}                  # title label leather per spine: dark, never gilt
WORN = {"tree": "book_sand", "sun": "book_sand", "moon": "book_umber", "wave": "book_sand"}
# rubbed leather on the clue books: the paler leather under the dye (black leather rubs to brown). Only the four
# clue books are worn (strings.tsv obj.bookshelf); the fillers are not.
TRIM_MATS = ("book_black", "book_oxblood")

CORNICE = [(0.0, 0.0), (0.006, 0.0), (0.006, 0.010), (0.0095, 0.0125), (0.0105, 0.016), (0.0095, 0.0195),
           (0.0110, 0.0225), (0.0150, 0.034), (0.0210, 0.046), (0.0290, 0.0555), (0.0360, 0.060), (0.0360, 0.064),
           (0.0400, 0.064), (0.0400, 0.104), (0.0385, 0.108), (0.0400, 0.112), (0.0400, 0.116), (0.0370, 0.120),
           (0.0, 0.120)]             # (x outward from the carcass, y up from TOP_Z)
BASE_MOULD = [(0.0, 0.0), (0.030, 0.0), (0.030, 0.004), (0.026, 0.008), (0.020, 0.0105), (0.013, 0.0130),
              (0.007, 0.0160), (0.0035, 0.0200), (0.0, FLOOR_TOP - PLINTH_H)]
BOLECTION = [(-0.016, 0.0), (0.0, 0.0), (0.0, 0.0025), (-0.0025, 0.0055), (-0.0055, 0.0078), (-0.0095, 0.0088),
             (-0.0135, 0.0075), (-0.016, 0.004)]      # (x toward the opening, y toward the room) on the face frame


# ---------- helpers ----------

def box_lohi(name, lo, hi, bevel=0.0015, mat="walnut", segments=2):
    lo, hi = Vector(lo), Vector(hi)
    return kit.box(name, hi - lo, (lo + hi) / 2, bevel=bevel, mat=mat, segments=segments)


def cube_into(bm, lo, hi, mat_index, rot=None, pivot=None):
    """A box lo..hi into `bm` (optionally turned by `rot` about `pivot`); its faces take `mat_index`."""
    lo, hi = Vector(lo), Vector(hi)
    verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.scale(bm, vec=hi - lo, verts=verts)
    bmesh.ops.translate(bm, vec=(lo + hi) / 2, verts=verts)
    if rot is not None:
        bmesh.ops.rotate(bm, cent=pivot, matrix=rot, verts=verts)
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_index
    return verts


def book_block(bm, lo, hi, mat_index, r, segments=3, rot=None, pivot=None):
    """A box lo..hi whose two front vertical edges (the spine) are rounded by `r`; turned like cube_into."""
    lo, hi = Vector(lo), Vector(hi)
    verts = bmesh.ops.create_cube(bm, size=1.0)["verts"]
    bmesh.ops.scale(bm, vec=hi - lo, verts=verts)
    bmesh.ops.translate(bm, vec=(lo + hi) / 2, verts=verts)
    front = {e for v in verts for e in v.link_edges
             if all(abs(w.co.y - lo.y) < 1e-6 for w in e.verts) and abs(e.verts[0].co.x - e.verts[1].co.x) < 1e-6}
    geom = bmesh.ops.bevel(bm, geom=list(front) + list({v for e in front for v in e.verts}), offset=r,
                           offset_type="OFFSET", segments=segments, profile=0.5, affect="EDGES", clamp_overlap=True)
    verts = list({v for v in verts if v.is_valid} | set(geom["verts"]))
    if rot is not None:
        bmesh.ops.rotate(bm, cent=pivot, matrix=rot, verts=verts)
    for f in {f for v in verts for f in v.link_faces}:
        f.material_index = mat_index
    return verts


def fielded_panel(name, x0, x1, z0, z1, mat="walnut"):
    """A panel fielded on its front (flat back) filling x0..x1, z0..z1 at PANEL_Y."""
    w, h, xc, zc = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    bm = bmesh.new()
    fo = kit.rect(bm, w, h, PANEL_MARGIN_Y, zc, xc)
    fi = kit.rect(bm, w - 2 * PANEL_INSET, h - 2 * PANEL_INSET, PANEL_Y[0], zc, xc)
    edge = kit.rect(bm, w, h, PANEL_MARGIN_Y + 0.004, zc, xc)
    back = kit.rect(bm, w, h, PANEL_Y[1], zc, xc)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((fo[k], fo[n], fi[n], fi[k]))
        bm.faces.new((fo[k], edge[k], edge[n], fo[n]))
        bm.faces.new((edge[k], back[k], back[n], edge[n]))
    bm.faces.new(fi)
    bm.faces.new(list(reversed(back)))
    kit.bevel_hard_edges(bm, 0.001, segments=1)
    return kit.from_bmesh(name, bm, mat=mat, origin=(xc, sum(PANEL_Y) / 2, zc), smooth_angle=PANEL_SMOOTH)


def bolection(name, x0, x1, z0, z1):
    """Moulding planted on the face frame around an opening, standing proud of it; clear of the opening."""
    y = FRONT
    path = [(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)]
    return kit.moulding(BOLECTION, path, name=name, mat="dark_walnut", closed=True, up=(0, -1, 0))


# ---------- the case ----------

def carcass():
    """The case's pieces, and the fixed base panel (its own object: shaded sharper than the joined case)."""
    p = []
    # Plinth, notched at the back corners round the room's skirting: full width to SKIRTING_T off the wall,
    # carcass width behind that.
    p.append(box_lohi("plinth", (-HALF_OUT, FRONT_OUT, 0.0), (HALF_OUT, BACK - SKIRTING_T, PLINTH_H), bevel=0.0025,
                      mat="dark_walnut", segments=3))
    p.append(box_lohi("plinth_back", (-HALF, BACK - SKIRTING_T, 0.0), (HALF, BACK, PLINTH_H), bevel=0.0025,
                      mat="dark_walnut", segments=3))
    end = BACK - SKIRTING_T
    path = [(-HALF, end, PLINTH_H), (-HALF, FRONT, PLINTH_H), (HALF, FRONT, PLINTH_H), (HALF, end, PLINTH_H)]
    p.append(kit.moulding(BASE_MOULD, path, name="base_moulding", mat="dark_walnut"))
    for s in (-1, 1):
        x0, x1 = sorted((s * (HALF - SIDE_T), s * HALF))
        p.append(box_lohi("side", (x0, FRONT + FACE_T, PLINTH_H), (x1, BACK, TOP_Z)))
        x0, x1 = sorted((s * STILE_IN, s * HALF))
        p.append(box_lohi("stile", (x0, FRONT, PLINTH_H), (x1, FRONT + FACE_T, TOP_Z)))
    # The centre of the face frame: a muntin between the base openings (under the base rail), and the centre stile
    # from the base rail to the top, which the shelf lips and the top rails abut. No two frame pieces share front
    # area (face_frame_check).
    p.append(box_lohi("base_muntin", (-MID, FRONT, FLOOR_TOP), (MID, FRONT + FACE_T, OPENING[3])))
    p.append(box_lohi("centre_stile", (-MID, FRONT, SHELVES[0]), (MID, FRONT + FACE_T, TOP_Z)))
    inner = HALF - SIDE_T
    # Backboards: tongue-and-groove, their bevels read as the V joints.
    n = 13
    w = 2 * inner / n
    for i in range(n):
        x = -inner + (i + 0.5) * w
        b = kit.box("backboard", (w, BACKBOARD_T, TOP_Z - PLINTH_H), (x, BACK - BACKBOARD_T / 2, (TOP_Z + PLINTH_H) / 2),
                    bevel=0.0015, mat="dark_walnut", segments=1)
        kit.uv_box(b, grain="Z")
        p.append(b)
    inside = (FRONT + FACE_T, BACK - BACKBOARD_T)
    # Base: bottom rail and floor, the divider, the rail and board over both openings.
    p.append(box_lohi("bottom_rail", (-STILE_IN, FRONT, PLINTH_H), (STILE_IN, FRONT + FACE_T, FLOOR_TOP)))
    p.append(box_lohi("floor", (-inner, inside[0], PLINTH_H), (inner, inside[1], FLOOR_TOP)))
    p.append(box_lohi("divider", (-UPRIGHT, inside[0], FLOOR_TOP), (UPRIGHT, inside[1], SHELVES[0] - SHELF_T)))
    p.append(box_lohi("base_rail", (-STILE_IN, FRONT, OPENING[3]), (STILE_IN, FRONT + FACE_T, SHELVES[0])))
    p.append(box_lohi("base_top", (-inner, inside[0], SHELVES[0] - SHELF_T), (inner, inside[1], SHELVES[0])))
    # Upper bays: the upright, shelves per bay with their lips, a top rail and the top board.
    p.append(box_lohi("upright", (-UPRIGHT, inside[0], SHELVES[0]), (UPRIGHT, inside[1], TOP_Z - SHELF_T)))
    for top in SHELVES[1:]:
        for s in (-1, 1):
            x0, x1 = sorted((s * UPRIGHT, s * inner))
            p.append(box_lohi("shelf", (x0, inside[0], top - SHELF_T), (x1, inside[1], top)))
            x0, x1 = sorted((s * MID, s * STILE_IN))
            p.append(box_lohi("shelf_lip", (x0, FRONT, top - LIP_H), (x1, FRONT + FACE_T, top)))
    for s in (-1, 1):
        x0, x1 = sorted((s * MID, s * STILE_IN))
        p.append(box_lohi("top_rail", (x0, FRONT, TOP_Z - TOP_RAIL_H), (x1, FRONT + FACE_T, TOP_Z)))
    p.append(box_lohi("top_board", (-inner, inside[0], TOP_Z - SHELF_T), (inner, inside[1], TOP_Z)))
    path = [(-HALF, BACK, TOP_Z), (-HALF, FRONT, TOP_Z), (HALF, FRONT, TOP_Z), (HALF, BACK, TOP_Z)]
    p.append(kit.moulding(CORNICE, path, name="cornice", mat="dark_walnut"))
    p.append(box_lohi("cornice_lid", (-HALF, FRONT, TOP_Z + CORNICE_H - 0.015), (HALF, BACK, TOP_Z + CORNICE_H),
                      bevel=0.0, mat="dark_walnut"))
    # The mouldings round both openings, and the fixed left panel.
    x0, x1, z0, z1 = OPENING
    p.append(bolection("bolection_left", -x1, -x0, z0, z1))
    p.append(bolection("bolection_right", x0, x1, z0, z1))
    return p, fielded_panel("fixed_panel", -x1 + PANEL_GAP, -x0 - PANEL_GAP, z0 + PANEL_GAP, z1 - PANEL_GAP)


FRAME_PIECES = ("stile", "base_muntin", "centre_stile", "bottom_rail", "base_rail", "shelf_lip", "top_rail")


def openings():
    """The face frame's openings (x0, x1, z0, z1): the two base openings and, per bay side, the space from a shelf
    top (or the base rail) up to the lip or top rail above it."""
    tops = list(SHELVES) + [TOP_Z - TOP_RAIL_H + LIP_H]
    rects = [(MID, STILE_IN, FLOOR_TOP, OPENING[3])]
    rects += [(MID, STILE_IN, lo, hi - LIP_H) for lo, hi in zip(tops, tops[1:])]
    return [(x0, x1, z0, z1) for a, b, z0, z1 in rects for x0, x1 in ((a, b), (-b, -a))]


def face_frame_check(case):
    """Raise unless the face frame closes round its openings: no two frame pieces share front area (no coplanar
    overlap to z-fight), every ray from the front across the frame (outline -HALF..HALF, PLINTH_H..TOP_Z, openings
    left out, and the 2 mm arris band round each opening, where the pieces' 1.5 mm bevels round the opening's
    edges and corners) meets the case within 5 mm of the front plane (no hole or slot), and no frame piece reaches
    into an opening (rays in a 10 mm band inside each opening's edge meet no frame piece). The 2 mm ray grid is
    offset by 0.7 mm, so no ray runs exactly along a joint between two pieces."""
    frame = [o for o in case if o.name.split(".")[0] in FRAME_PIECES]
    rects = []
    for o in frame:
        pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
        lo, hi = [Vector([f(p[i] for p in pts) for i in range(3)]) for f in (min, max)]
        if lo.y < FRONT - 1e-6 or hi.y > FRONT + FACE_T + 1e-6:
            raise RuntimeError(f"face frame piece {o.name} leaves the frame's depth: y {lo.y:.4f}..{hi.y:.4f}")
        rects.append((o.name, lo.x, hi.x, lo.z, hi.z))
    for i, (na, ax0, ax1, az0, az1) in enumerate(rects):
        for nb, bx0, bx1, bz0, bz1 in rects[i + 1:]:
            w, h = min(ax1, bx1) - max(ax0, bx0), min(az1, bz1) - max(az0, bz0)
            if w > 1e-6 and h > 1e-6:
                raise RuntimeError(f"face frame pieces {na} and {nb} overlap on the front plane over {w * 1000:.1f} x "
                                   f"{h * 1000:.1f} mm at x {max(ax0, bx0):.4f}, z {max(az0, bz0):.4f}")
    case_tree = BVHTree.FromPolygons(*geometry(case))
    frame_tree = BVHTree.FromPolygons(*geometry(frame))
    holes = openings()
    ahead, d, step = FRONT - 0.1, Vector((0.0, 1.0, 0.0)), 0.002
    xs = [-HALF + 0.0007 + i * step for i in range(int(2 * HALF / step))]
    zs = [PLINTH_H + 0.0007 + i * step for i in range(int((TOP_Z - PLINTH_H) / step))]
    gaps, intrusions, rays = [], [], 0
    arris = 0.002
    for x in xs:
        cols = [(z0, z1) for x0, x1, z0, z1 in holes if x0 < x < x1]
        near = [(z0, z1) for x0, x1, z0, z1 in holes if x0 - arris < x < x1 + arris]
        for z in zs:
            hole = next(((z0, z1) for z0, z1 in cols if z0 < z < z1), None)
            if hole is None and any(z0 - arris < z < z1 + arris for z0, z1 in near):
                continue
            if hole is None:
                rays += 1
                hit = case_tree.ray_cast(Vector((x, ahead, z)), d, 0.2)
                if hit[0] is None or hit[0].y > FRONT + 0.005:
                    gaps.append((x, z, None if hit[0] is None else hit[0].y - FRONT))
            elif z - hole[0] < 0.01 or hole[1] - z < 0.01 or min(abs(abs(x) - a) for a in (MID, STILE_IN)) < 0.01:
                rays += 1
                if frame_tree.ray_cast(Vector((x, ahead, z)), d, 0.2)[0] is not None:
                    intrusions.append((x, z))
    if gaps:
        x, z, depth = gaps[0]
        raise RuntimeError(f"hole in the face frame: {len(gaps)} of {rays} rays pass the front plane, e.g. at x "
                           f"{x:.4f}, z {z:.4f} (" + ("nothing behind" if depth is None else
                                                      f"meets the case {depth * 1000:.1f} mm back") + ")")
    if intrusions:
        x, z = intrusions[0]
        raise RuntimeError(f"a face frame piece reaches into an opening: {len(intrusions)} rays, e.g. x {x:.4f}, "
                           f"z {z:.4f}")
    print(f"bookshelf face frame: {len(frame)} pieces, no overlap; {rays} rays, no hole, no piece in an opening")


# ---------- books ----------

def spine_section(bm, z0, y_front, r):
    """The spine's cross-section as built (the verts on its bottom from side to side round the front): [(x, y)]
    left to right, with points added every ~3.5 mm along the flat, and each point's outward normal."""
    pts = sorted({(round(v.co.x, 7), round(v.co.y, 7)) for v in bm.verts
                  if abs(v.co.z - z0) < 1e-6 and v.co.y < y_front + r + 1e-6})
    flat = [i for i in range(len(pts) - 1) if abs(pts[i][1] - y_front) < 1e-7 and abs(pts[i + 1][1] - y_front) < 1e-7]
    if len(flat) != 1:
        raise RuntimeError(f"spine section: expected one flat front segment, found {len(flat)}")
    i = flat[0]
    (xa, _), (xb, _) = pts[i], pts[i + 1]
    n = max(1, round((xb - xa) / 0.0035))
    pts = pts[:i + 1] + [(xa + (xb - xa) * k / n, y_front) for k in range(1, n)] + pts[i + 1:]
    out = []
    for k, (px, py) in enumerate(pts):
        a, b = pts[max(k - 1, 0)], pts[min(k + 1, len(pts) - 1)]
        tx, ty = b[0] - a[0], b[1] - a[1]
        nx, ny = ty, -tx                            # left-to-right round the front: (ty, -tx) points out
        ln = math.hypot(nx, ny)
        out.append(((px, py), (nx / ln, ny / ln)))
    return out


def spine_wear(kind, x, z0, section):
    """Rubbed leather on a clue book's spine (strings.tsv obj.bookshelf: only these four books have worn spines),
    0.4 mm proud of the spine: head and tail caps with ragged edges, deeper at the spine's corners; rubbed hinges
    along the rounded corners, on from the caps and in stretches between the bands; the crests of the raised bands
    rubbed in patches. The hinge wear keeps 0.7 mm clear of each band and its gilt rules (they wrap the corners);
    the emblem panel's flat stays clear."""
    w, d, h = BOOK
    rng = random.Random("wear-" + kind)
    n = len(section)
    xs = [p[0] for p, _ in section]
    edge = [(2 * abs(px - x) / w) ** 4 for px in xs]             # 0 at the middle, 1 at the spine's sides

    def ragged(base, corner, jitter):
        """A cap edge's depth per section column: deeper at the corners, a slow wave and a little grain, smoothed
        (a soft rubbed edge, not a torn one)."""
        phase, waves = rng.uniform(0.0, 2 * math.pi), rng.uniform(1.2, 2.2)
        raw = [base + corner * e + 0.6 * jitter * math.sin(phase + 2 * math.pi * waves * (px - x) / w)
               + rng.uniform(-0.4 * jitter, 0.4 * jitter) for e, px in zip(edge, xs)]
        for _ in range(2):
            raw = [0.25 * raw[max(k - 1, 0)] + 0.5 * raw[k] + 0.25 * raw[min(k + 1, n - 1)] for k in range(n)]
        return raw

    def at(k, z, off=0.0004):
        (px, py), (nx, ny) = section[k]
        return Vector((px + off * nx, py + off * ny, z))

    bm = bmesh.new()

    def quad(ps):                       # corners counter-clockwise seen from outside: the normal points out
        bm.faces.new([bm.verts.new(p) for p in ps])

    def strip(ka, kb, lo_a, hi_a, lo_b, hi_b):
        """A band of wear between section columns ka and kb (any order), from lo to hi on each."""
        if ka > kb:
            ka, kb, lo_a, hi_a, lo_b, hi_b = kb, ka, lo_b, hi_b, lo_a, hi_a
        quad([at(ka, lo_a), at(kb, lo_b), at(kb, hi_b), at(ka, hi_a)])

    head_top, tail_bottom = z0 + h - 0.0006, z0 + 0.0006
    head = [head_top - v for v in ragged(0.012, 0.007, 0.0035)]
    tail = [tail_bottom + v for v in ragged(0.008, 0.005, 0.0025)]
    for k in range(n - 1):
        strip(k, k + 1, head[k], head_top, head[k + 1], head_top)
        strip(k, k + 1, tail_bottom, tail[k], tail_bottom, tail[k + 1])
    # Hinges: each rounded corner (side to the flat's end), outermost column first; wear tapers inward.
    on_flat = [k for k, ((_, py), _) in enumerate(section) if abs(py - BOOK_FRONT) < 1e-7]
    sides = (list(range(0, on_flat[0] + 1)), list(range(n - 1, on_flat[-1] - 1, -1)))
    clear = [(z0 + b - 0.0075, z0 + b + 0.0075) for b in BANDS]
    panels = [(clear[i][1], clear[i + 1][0]) for i in range(len(clear) - 1)]
    for cols in sides:
        taper = [1.0 - 0.25 * j for j in range(len(cols))]
        bottom = max(min(head[k] for k in cols) - rng.uniform(0.015, 0.05), clear[-1][1])
        top = min(max(tail[k] for k in cols) + rng.uniform(0.01, 0.03), clear[0][0])
        for j in range(len(cols) - 1):
            ka, kb, fa, fb = cols[j], cols[j + 1], taper[j], taper[j + 1]
            strip(ka, kb, head[ka] - (head[ka] - bottom) * fa, head[ka], head[kb] - (head[kb] - bottom) * fb, head[kb])
            strip(ka, kb, tail[ka], tail[ka] + (top - tail[ka]) * fa, tail[kb], tail[kb] + (top - tail[kb]) * fb)
        for p0, p1 in panels:
            if rng.random() > 0.55:
                continue
            half = rng.uniform(0.2, 0.45) * (p1 - p0) / 2
            c = rng.uniform(p0 + half, p1 - half)
            for j in range(len(cols) - 1):
                ka, kb, fa, fb = cols[j], cols[j + 1], taper[j], taper[j + 1]
                strip(ka, kb, c - half * fa, c + half * fa, c - half * fb, c + half * fb)
    # Band crests: along the front of each raised band (3.2 mm proud, flat between its 7 mm rounded ends) one
    # rubbed streak over 55-100 % of it, 0.3 mm over the band, up to 3.6 mm wide and tapering to its ends.
    yb = BOOK_FRONT - 0.0032 - 0.0003
    bx0, bx1 = x - w / 2 + 0.0003 + CLUE_ROUND + 0.003, x + w / 2 - 0.0003 - CLUE_ROUND - 0.003
    for b in BANDS:
        cols, span = 8, rng.uniform(0.55, 1.0)
        start = rng.uniform(0.0, 1.0 - span)
        us = [bx0 + (bx1 - bx0) * (start + span * c / cols) for c in range(cols + 1)]
        hs = [0.0003] + [rng.uniform(0.0007, 0.0018) for _ in range(cols - 1)] + [0.0003]
        zc = z0 + b
        for c in range(cols):
            quad([Vector((us[c], yb, zc - hs[c])), Vector((us[c + 1], yb, zc - hs[c + 1])),
                  Vector((us[c + 1], yb, zc + hs[c + 1])), Vector((us[c], yb, zc + hs[c]))])
    return kit.from_bmesh(f"{kind}_wear", bm, mat=WORN[kind])


def clue_book(kind, x, mat):
    w, d, h = BOOK
    y0, y1, z0 = BOOK_FRONT, BOOK_FRONT + d, SHELVES[1]
    bm = bmesh.new()
    book_block(bm, (x - w / 2, y0, z0), (x + w / 2, y1, z0 + h), 0, CLUE_ROUND)
    section = spine_section(bm, z0, y0, CLUE_ROUND)
    pieces = [kit.from_bmesh(f"{kind}_spine", bm, mat=mat), spine_wear(kind, x, z0, section)]
    bm = bmesh.new()
    for b in BANDS:
        book_block(bm, (x - w / 2 + 0.0003, y0 - 0.0032, z0 + b - 0.0035), (x + w / 2 - 0.0003, y0 + 0.006,
                                                                          z0 + b + 0.0035), 0, CLUE_ROUND + 0.003)
    pieces.append(kit.from_bmesh(f"{kind}_bands", bm, mat=mat))
    # Gilt rules either side of each band: what marks the four clue books apart from the plain fillers.
    bm = bmesh.new()
    for b in BANDS:
        for dz in (-0.0062, 0.0062):
            book_block(bm, (x - w / 2 + 0.0002, y0 - 0.0006, z0 + b + dz - 0.0006),
                       (x + w / 2 - 0.0002, y0 + 0.004, z0 + b + dz + 0.0006), 0, CLUE_ROUND + 0.0006, segments=2)
    pieces.append(kit.from_bmesh(f"{kind}_gilt", bm, mat="brass"))
    pieces.append(page_edges(f"{kind}_pages", [top_quad(x - w / 2, y0, x + w / 2, y1, z0 + h)]))
    emblem = kit.decal(f"{kind}_emblem", (EMBLEM, EMBLEM), (x, y0 - 0.0003, z0 + (BANDS[1] + BANDS[2]) / 2),
                       (0, -1, 0), "emblem_" + kind)
    return [kit.join(f"{kind}_book_mesh", pieces), emblem]


def top_quad(x0, y0, x1, y1, top, rot=None, pivot=None):
    """Paper between the covers on a standing book's top, 0.3 mm over it (turned like the book)."""
    z = top + 0.0003
    q = [Vector((u, v, z)) for u, v in ((x0 + 0.0025, y0 + 0.004), (x1 - 0.0025, y0 + 0.004),
                                        (x1 - 0.0025, y1 - 0.0025), (x0 + 0.0025, y1 - 0.0025))]
    return [pivot + rot @ (p - pivot) for p in q] if rot is not None else q


def page_edges(name, quads):
    """One paper quad per entry (four corners)."""
    bm = bmesh.new()
    for q in quads:
        bm.faces.new([bm.verts.new(p) for p in q])
    return kit.from_bmesh(name, bm, mat="paper")


def geometry(objs, erode=0.0):
    """World (verts, polys) of `objs`, each vertex moved `erode` in along its normal (so resting contact is no
    crossing)."""
    bpy.context.view_layer.update()
    verts, polys = [], []
    for o in objs:
        m = o.matrix_world
        n3 = m.to_3x3().inverted().transposed()
        base = len(verts)
        verts += [m @ v.co - erode * (n3 @ v.normal).normalized() for v in o.data.vertices]
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    return verts, polys


def keep_clear(fixed, moving, what):
    """Raise if a surface of any `moving` object (eroded 0.3 mm) crosses a surface of the `fixed` objects."""
    tree = BVHTree.FromPolygons(*geometry(fixed))
    for o in moving:
        verts, polys = geometry([o], erode=0.0003)
        hits = tree.overlap(BVHTree.FromPolygons(verts, polys))
        if hits:
            at = sum((verts[i] for i in polys[hits[0][1]]), Vector()) / len(polys[hits[0][1]])
            raise RuntimeError(f"{o.name} runs into {what} at {len(hits)} face pairs, e.g. near {kit._fmt(at)}")


def books_apart(bm, groups):
    """Raise if any two filler books (vertex groups of `bm`, eroded 0.3 mm) cross each other."""
    bm.normal_update()
    verts, polys, owner = [], [], []
    for b, vs in enumerate(groups):
        index = {}
        for v in vs:
            index[v] = len(verts)
            verts.append(v.co - 0.0003 * v.normal)
        for f in {f for v in vs for f in v.link_faces}:
            polys.append([index[v] for v in f.verts])
            owner.append(b)
    tree = BVHTree.FromPolygons(verts, polys)
    clash = sorted({tuple(sorted((owner[i], owner[j]))) for i, j in tree.overlap(tree) if owner[i] != owner[j]})
    if clash:
        a, b = clash[0]
        ca = sum((groups[a][i].co for i in range(len(groups[a]))), Vector()) / len(groups[a])
        raise RuntimeError(f"{len(clash)} pairs of filler books cross, e.g. books {a} and {b} near {kit._fmt(ca)}")


def ceiling(z):
    """The underside of what is over the shelf top `z` at the books' fronts: the next lip, or the top rail."""
    above = [t for t in SHELVES if t > z + 1e-6]
    return (above[0] - LIP_H) if above else TOP_Z - TOP_RAIL_H


class Shelf:
    """Fills one bay of one shelf with filler books between x0 and x1, around `keep` (x ranges to leave free)."""

    def __init__(self, rng, mats):
        self.rng, self.mats = rng, mats
        self.bm = bmesh.new()                # the books
        self.bands = bmesh.new()             # raised bands stay unbevelled: they are 6 mm strips
        self.trim = bmesh.new()              # title labels: quads 0.3 mm proud of a spine
        self.trim_mats = list(TRIM_MATS)
        self.tops, self.groups = [], []      # page-edge quads; each book's verts (for books_apart)

    def pick(self, palette, prev, neighbours=()):
        avoid = {prev} | set().union(*(AVOID_NEXT.get(n, set()) for n in neighbours))
        options = [(m, wt) for m, wt in zip(FILLERS, FILLER_WEIGHTS) if m in palette and m not in avoid]
        r = self.rng.uniform(0, sum(wt for _, wt in options))
        for m, wt in options:
            r -= wt
            if r <= 0:
                return m
        return options[-1][0]

    def spine_quad(self, x0, x1, y, z0, z1, mat, rot, pivot):
        q = [Vector(p) for p in ((x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1))]
        if rot is not None:
            q = [pivot + rot @ (p - pivot) for p in q]
        f = self.trim.faces.new([self.trim.verts.new(p) for p in q])
        f.material_index = self.trim_mats.index(mat)

    def book(self, x0, t, h, d, z, mat, setback=0.0, tilt=0.0, bands=True):
        """A standing book (bands=None: lying flat, spine to the front). `tilt` (degrees) leans its top toward -X
        about its bottom-left spine edge."""
        y0 = BOOK_FRONT + setback
        mi = self.mats.index(mat)
        rot = pivot = None
        if tilt:
            rot, pivot = Matrix.Rotation(math.radians(tilt), 3, "Y").inverted(), Vector((x0, 0.0, z))
        r = min(0.3 * t, 0.009) if bands is not None else 0.0
        if r > 0:
            self.groups.append(book_block(self.bm, (x0, y0, z), (x0 + t, y0 + d, z + h), mi, r, rot=rot, pivot=pivot))
        else:
            self.groups.append(cube_into(self.bm, (x0, y0, z), (x0 + t, y0 + d, z + h), mi, rot, pivot))
        if bands is None:
            # Lying flat: the page block shows at both ends, between the covers.
            for x, sign in ((x0 - 0.0003, -1), (x0 + t + 0.0003, 1)):
                q = [Vector((x, y0 + 0.004, z + 0.0025)), Vector((x, y0 + d - 0.0025, z + 0.0025)),
                     Vector((x, y0 + d - 0.0025, z + h - 0.0025)), Vector((x, y0 + 0.004, z + h - 0.0025))]
                self.tops.append(q if sign > 0 else list(reversed(q)))
            return
        self.tops.append(top_quad(x0, y0, x0 + t, y0 + d, z + h, rot, pivot))
        marks = []
        if bands and t > 0.024:
            k = self.rng.choice((0, 0, 2, 3, 4))
            for i in range(k):
                bz = z + h * (0.12 + 0.76 * i / max(k - 1, 1))
                marks.append(bz)
                book_block(self.bands, (x0 + 0.0003, y0 - 0.0025, bz - 0.003),
                           (x0 + t - 0.0003, y0 + r + 0.004, bz + 0.003), mi, r + 0.0022, segments=2, rot=rot,
                           pivot=pivot)
        fx0, fx1, fy = x0 + r + 0.0008, x0 + t - r - 0.0008, y0 - 0.0003     # the spine's flat, 0.3 mm proud
        if fx1 - fx0 < 0.008:
            return
        if self.rng.random() < 0.32:
            # A dark leather title label in the upper part of the spine, between bands.
            high = [m for m in marks if m > z + 0.45 * h]
            upper = max(high) - 0.006 if high else z + h - 0.012
            lower = max([m + 0.006 for m in marks if m < upper - 0.01] + [z + 0.45 * h])
            lh = min(self.rng.uniform(0.016, 0.032), 0.75 * (upper - lower))
            if lh > 0.012:
                zc = (upper + lower) / 2
                self.spine_quad(fx0, fx1, fy, zc - lh / 2, zc + lh / 2, LABEL[mat], rot, pivot)

    def height(self, z, hmax):
        h = hmax * (self.rng.uniform(1.0, 1.1) if self.rng.random() < 0.1 else self.rng.uniform(0.58, 1.0))
        return min(h, ceiling(z) - CLEARANCE - z)

    def row(self, x0, x1, z, palette, hmax, keep=(), clue_at=(), lean_end=True, dmin=0.17, dmax=0.245):
        """Books from x0 to x1, some leaning a little on their left neighbour; `keep` ranges stay free;
        `clue_at` [(x0, x1, mat)] sets neighbour rules."""
        x, prev, last = x0 + 0.002, None, None          # last: (right face x, height, standing upright)
        top = ceiling(z) - CLEARANCE
        while True:
            t = self.rng.uniform(0.022, 0.05)
            h = self.height(z, hmax)
            tilt, xb = 0.0, x
            if last is not None and last[2] and self.rng.random() < 0.14:
                tilt = self.rng.uniform(2.0, 5.0)
                a = math.radians(tilt)
                xb = last[0] + min(h * math.cos(a), last[1]) * math.tan(a) + 0.0005
                if z + h * math.cos(a) + t * math.sin(a) > top:
                    tilt, xb = 0.0, x
            right = xb + (t * math.cos(math.radians(tilt)) if tilt else t)
            blocked = next(((a, b) for a, b in keep if x < b and right > a), None)
            if blocked:
                x, prev, last = blocked[1] + self.rng.uniform(0.0015, 0.003), None, None
                continue
            if right > x1 - 0.001:
                break
            near = [m for a, b, m in clue_at if abs(a - right) < 0.004 or abs(b - x) < 0.004]
            mat = self.pick(palette, prev, near)
            d = self.rng.uniform(dmin, dmax)
            self.book(xb, t, h, d, z, mat, setback=self.rng.uniform(-0.004, 0.010), tilt=tilt)
            last, prev = (right, h, not tilt), mat
            x = right + self.rng.uniform(0.0004, 0.0018)
        if lean_end and last is not None and last[2] and x1 - last[0] > 0.06:
            self.lean(last[0], last[1], x1, z, palette, prev)

    def lean(self, x_n, h_n, x1, z, palette, prev):
        """A book leaning left on the last upright one: its bottom-left edge on the shelf, its left face 0.5 mm
        over the neighbour's top corner (x_n, z + h_n)."""
        t, h = self.rng.uniform(0.026, 0.04), self.rng.uniform(0.95, 1.1) * h_n
        a = math.radians(self.rng.uniform(14, 22))
        b = x_n + h_n * math.tan(a) + 0.0005
        if b + t * math.cos(a) > x1 - 0.004 or h_n / math.cos(a) > h or \
                z + h * math.cos(a) + t * math.sin(a) > ceiling(z) - CLEARANCE:
            return
        self.book(b, t, h, self.rng.uniform(0.18, 0.23), z, self.pick(palette, prev), tilt=math.degrees(a))

    def stack(self, x0, x1, z, n, palette):
        """Books lying flat between x0 and x1, spines to the front, each a little askew of the one under it."""
        prev = None
        for i in range(n):
            t = self.rng.uniform(0.024, 0.042)
            xs = x0 + self.rng.uniform(0.0, 0.008)
            w = min(self.rng.uniform(0.20, 0.27) - i * 0.012, x1 - xs)
            mat = self.pick(palette, prev)
            self.book(xs, w, t, self.rng.uniform(0.16, 0.21), z, mat, setback=self.rng.uniform(0.0, 0.008),
                      bands=None)
            prev = mat
            z += t
        return z


def filler_books():
    """The filler books, their bands and labels, and their page edges: four objects. Rows stand in the face
    frame's openings (books never pass behind a stile)."""
    rng = random.Random(1871)
    mats = list(FILLERS)
    s = Shelf(rng, mats)
    gap = 0.0022
    left, right = (-STILE_IN + 0.002, -MID - 0.002), (MID + 0.002, STILE_IN - 0.002)
    all_mats = set(FILLERS)
    clue_mats = set(CLUE_SHELF_FILLERS)
    # Bottom shelf: tall folios, a flat stack on the left, a gap on the right.
    z = SHELVES[0]
    s.stack(left[0] + 0.004, left[0] + 0.27, z, 4, all_mats)
    s.row(left[0] + 0.285, left[1], z, all_mats, 0.33, dmin=0.22, dmax=0.27)
    s.row(right[0], right[1] - 0.17, z, all_mats, 0.31, dmin=0.22, dmax=0.27)
    # Clue shelf: shorter books around the four clue books, no red/green kin beside them.
    z = SHELVES[1]
    keep = [(x - BOOK[0] / 2 - gap, x + BOOK[0] / 2 + gap) for _, x, _ in BOOKS]
    clue_at = [(x - BOOK[0] / 2 - gap, x + BOOK[0] / 2 + gap, m) for _, x, m in BOOKS]
    s.row(left[0], left[1], z, clue_mats, 0.285, keep=keep, clue_at=clue_at, lean_end=False)
    s.row(right[0], right[1], z, clue_mats, 0.285, keep=keep, clue_at=clue_at, lean_end=False)
    # Jar shelf: the jar's place stays free.
    z = SHELVES[2]
    s.row(left[0], left[1] - 0.12, z, all_mats, 0.30)
    s.row(right[0], JAR_CLEAR[0] - 0.09, z, all_mats, 0.29)
    # Top shelf (the shortest bay): a short row, a stack, a short row.
    z = SHELVES[3]
    s.row(left[0], -0.30, z, all_mats, 0.215)
    s.stack(-0.29, left[1], z, 3, all_mats)
    s.row(right[0] + 0.03, right[1] - 0.25, z, all_mats, 0.21)
    books_apart(s.bm, s.groups)
    return [kit.from_bmesh("filler_books", s.bm, mat=mats), kit.from_bmesh("filler_bands", s.bands, mat=mats),
            kit.from_bmesh("filler_trim", s.trim, mat=s.trim_mats), page_edges("filler_pages", s.tops)]


# ---------- the prop ----------

def build():
    kit.root(ID)
    case, fixed = carcass()
    face_frame_check(case)
    fillers = filler_books()

    clue = {}
    for kind, x, mat in BOOKS:
        clue[kind] = clue_book(kind, x, mat)
        part = kit.part(f"Book_{kind}", clue[kind], (x, -0.225, SHELVES[1]))
        w, d, h = BOOK
        kit.col(f"{kind}_book", (w + 0.002, d, h + 0.004), (x, BOOK_FRONT + d / 2, SHELVES[1] + h / 2), parent=part)

    x0, x1, z0, z1 = OPENING
    panel = fielded_panel("secret_panel", x0 + PANEL_GAP, x1 - PANEL_GAP, z0 + PANEL_GAP, z1 - PANEL_GAP)
    kit.part("Panel", [panel], PANEL_PIVOT)
    kit.col("panel", (x1 - x0 - 2 * PANEL_GAP, PANEL_Y[1] - PANEL_Y[0], z1 - z0 - 2 * PANEL_GAP),
            ((x0 + x1) / 2, sum(PANEL_Y) / 2, (z0 + z1) / 2), parent="Panel")

    # No book touches the case, and the fillers keep clear of the clue books.
    keep_clear(case + [fixed], fillers + [o for objs in clue.values() for o in objs], "the case")
    keep_clear(fillers, [o for objs in clue.values() for o in objs], "a filler book")
    kit.join("case", case + fillers)

    # Body boxes: around the openings and the books, never over a part, the key or the jar.
    def col(name, lo, hi):
        lo, hi = Vector(lo), Vector(hi)
        kit.col(name, hi - lo, (lo + hi) / 2)

    col("plinth", (-HALF_OUT, FRONT_OUT, 0.0), (HALF_OUT, BACK, FLOOR_TOP))
    col("side_left", (-HALF, FRONT, FLOOR_TOP), (-STILE_IN, BACK, TOP_Z))
    col("side_right", (STILE_IN, FRONT, FLOOR_TOP), (HALF, BACK, TOP_Z))
    col("base_left", (-STILE_IN, FRONT - 0.008, FLOOR_TOP), (MID, BACK, OPENING[3]))
    col("base_top", (-STILE_IN, FRONT, OPENING[3]), (STILE_IN, BACK, SHELVES[0]))
    for i, top in enumerate(SHELVES[1:]):
        col(f"shelf_{i + 1}", (-STILE_IN, FRONT, top - LIP_H), (STILE_IN, BACK - BACKBOARD_T, top))
    col("upright", (-MID, FRONT, SHELVES[0]), (MID, BACK, TOP_Z))
    col("back", (-STILE_IN, BACK - BACKBOARD_T, SHELVES[0]), (STILE_IN, BACK, TOP_Z))
    col("top", (-HALF_OUT, FRONT - 0.04, TOP_Z - TOP_RAIL_H), (HALF_OUT, BACK, TOP_Z + CORNICE_H))


def render():
    books = Vector((0.1, BOOK_FRONT, SHELVES[1] + 0.18))
    base = Vector((0.47, FRONT, 0.32))
    corner = Vector((HALF, FRONT, TOP_Z + 0.05))
    shots = ("front", "three_quarter", "close",
             # RoomBuilder's zoom_shelf: east frame (0, 1.15, -2.3), pitched down 6 degrees, 46 degree fov.
             ("zoom_shelf", Vector((0.0, -2.3, 1.15)), Vector((0.0, 0.0, 1.15 - 2.3 * math.tan(math.radians(6)))),
              26.5),
             # The worn clue books close (tree; wave; sun and moon are in "books"), and the face frame's top centre.
             ("clue_wear", Vector((-0.45, -1.2, 1.25)), Vector((-0.5867, BOOK_FRONT, SHELVES[1] + 0.17)), 50),
             ("clue_wear_wave", Vector((0.6, -1.2, 1.25)), Vector((0.7264, BOOK_FRONT, SHELVES[1] + 0.17)), 50),
             ("frame_top", Vector((0.12, -0.95, 1.85)), Vector((0.0, FRONT, TOP_Z - 0.03)), 50),
             ("books", books + Vector((0.15, -0.75, 0.12)), books, 50),
             ("base", base + Vector((-0.25, -0.9, 0.35)), base, 50),
             ("cornice", corner + Vector((0.45, -0.7, -0.35)), corner, 50),
             ("plinth", Vector((-HALF_OUT, FRONT_OUT, 0.05)) + Vector((-0.45, -0.6, 0.25)),
              Vector((-HALF_OUT, FRONT_OUT, 0.05)), 50),
             ("back", Vector((1.3, 1.5, 1.7)), Vector((0.0, 0.0, 1.1)), 35),
             # The top bay against its rail (books stand clear of it), and the plinth's notch for the skirting.
             ("top_bay", Vector((0.35, -1.1, 1.55)), Vector((0.0, -0.3, 1.97)), 40),
             ("notch", Vector((HALF_OUT + 0.45, -0.32, 0.30)), Vector((HALF_OUT - 0.02, -0.01, 0.07)), 50))
    paths = kit.render(ID, shots=shots)
    panel = bpy.data.objects["Panel"]
    panel.location.y += 0.30                       # solved: the panel slides 30 cm back
    paths += kit.render(ID, shots=(("open", base + Vector((-0.1, -0.85, 0.45)), base + Vector((0, 0.15, -0.15)),
                                    40),))
    panel.location.y -= 0.30
    return paths
