"""Door (north wall): the way out. A four-panel walnut door in a heavy dark-walnut case, closed by a japanned iron
rim lock; it swings open into the room in the ending.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh door build check export render

Blender frame (kit docstring): metres, Z up, the room is -Y, +X the viewer's right. The origin is on the floor at
the wall plane (y = 0); room_shell cuts its doorway to the jamb's outer faces (|x| <= JAMB_OUT, z <= HEAD_OUT).

What the game drives (Assets/Game/Art/README.md, props.json):
    Door   the leaf. Pivot on the hinge axis (left, room face): RoomBuilder turns it +100 deg about Unity Y, so the
           latch side swings into the room. The leaf lies behind its pivot (y -0.04..0.005), hinge barrels on the
           axis, so it turns clear of the frame.

Construction: plinth blocks (72 mm, thicker than the 70 mm architrave) carry the moulded architrave (the skirting
dies into them); jamb linings line the wall opening, with stop beads behind the leaf and an oak-style threshold; a
dawn_doorway plane fills the opening behind the leaf (its own object: emissive and shadowless), so the open door
shows daylight, brightest at the threshold. The leaf is frame and panel: stiles, muntin, three rails, four fielded
panels (their own object, shaded at 5 degrees so the fielding reads) with planted ovolo mouldings on both faces,
three brass butt-hinge barrels, the japanned rim lock with its brass knob and keyhole cover. The lock's keep
(striking box) is let into the latch-side architrave's staff bead, flush with the lock box's face, its bolt mouth
facing the lock; the leaf's latch edge and the lock box swing clear of it. Bevels: 1.5 mm on boards, 2.5 mm on
plinths, 0.3-0.5 mm on hardware.
"""
import math

import bmesh
import bpy
from mathutils import Vector

import kit

ID = "door"

# ---------- dimensions (metres, Blender frame) ----------
PIVOT = Vector((-0.5, -0.04, 0.0))          # props.json Door pivot (Unity -0.5, 0, -0.04)
LEAF_X, LEAF_Y, LEAF_Z = 0.4975, (-0.04, 0.005), (0.018, 2.1)
STILE, MUNTIN = 0.115, 0.10
RAILS = {"bottom": (LEAF_Z[0], 0.24), "lock": (0.88, 1.08), "top": (1.985, LEAF_Z[1])}
JAMB_IN, JAMB_OUT, JAMB_Y = 0.5005, 0.545, (-0.033, 0.02)
HEAD_IN, HEAD_OUT = 2.1035, 2.145
STOP_W, STOP_Y = 0.012, (0.0055, 0.0195)
THRESHOLD_H = 0.015
PLINTH_H, PLINTH_T = 0.24, 0.072
ARCH_IN, ARCH_OUT = 0.507, 0.61              # architrave inner / outer edge (|x|)
ARCH_HALF = (ARCH_OUT - ARCH_IN) / 2
ARCH_C = (ARCH_IN + ARCH_OUT) / 2
ARCH_HEAD = HEAD_IN + (ARCH_IN - JAMB_IN) + ARCH_HALF       # head centreline: same 6.5 mm reveal as the sides
GLOW_Y = 0.0195
# Architrave section: (x toward the opening, y toward the room) from the wall: square back, staff bead on the inner
# edge, a sloping fascia, an ovolo back band on the outer edge (the thickest part).
ARCH_PROFILE = [(-ARCH_HALF, 0.0), (ARCH_HALF, 0.0), (ARCH_HALF, 0.040), (0.0495, 0.046), (0.0450, 0.049),
                (0.0405, 0.0465), (0.0380, 0.0440), (0.0100, 0.0520), (0.0070, 0.0560), (-0.0050, 0.0580),
                (-0.0200, 0.0660), (-0.0320, 0.0700), (-0.0420, 0.0690), (-0.0490, 0.0640), (-ARCH_HALF, 0.0560)]
# Panels: frame faces at LEAF_Y; panel margins 12 mm in, fields 4 mm in, field inset 40 mm from the opening.
MARGIN_IN, FIELD_IN, FIELD_INSET, PANEL_TONGUE = 0.012, 0.004, 0.040, 0.006
STICKING = [(0.0, 0.0), (0.014, 0.0), (0.014, 0.0015), (0.012, 0.004), (0.0085, 0.0068), (0.005, 0.0096),
            (0.0022, 0.0112), (0.0, 0.012)]       # (x into the opening, y off the panel margin)
HINGE_Z, KNUCKLE_R, KNUCKLE_L = (0.28, 1.06, 1.88), 0.0065, 0.10
LOCK = ((0.33, 0.49), 0.024, (0.94, 1.05))  # x range, depth off the leaf face, z range
KEEP = ((0.4985, 0.536), (0.955, 1.035))    # keep: x range (1 mm off the leaf edge), z range; y as the lock box
PANEL_SMOOTH = 5.0                          # degrees: the fielding's slope keeps its edges
KNOB_AT = Vector((0.38, 0.0, 1.015))
KEY_AT = Vector((0.38, 0.0, 0.963))
ROSE_R, ROSE_T = 0.020, 0.004
KNOB = [(0.0, 0.0), (0.011, 0.0015), (0.0185, 0.006), (0.0235, 0.013), (0.026, 0.021), (0.0255, 0.028),
        (0.022, 0.035), (0.016, 0.0405), (0.0095, 0.0445), (0.0068, 0.048), (0.0062, 0.056), (0.0075, 0.0615),
        (0.010, 0.064), (0.0, 0.064)]       # (radius, distance from the tip toward the rose)


# ---------- helpers ----------

def box_lohi(name, lo, hi, bevel=0.0015, mat="walnut", segments=2):
    lo, hi = Vector(lo), Vector(hi)
    return kit.box(name, hi - lo, (lo + hi) / 2, bevel=bevel, mat=mat, segments=segments)


def fielded_panel(name, x0, x1, z0, z1, mat="walnut"):
    """A panel fielded on both faces, filling the opening x0..x1, z0..z1 plus its tongue into the frame."""
    t = PANEL_TONGUE
    w, h, xc, zc = x1 - x0 + 2 * t, z1 - z0 + 2 * t, (x0 + x1) / 2, (z0 + z1) / 2
    fw, fh = x1 - x0 - 2 * FIELD_INSET, z1 - z0 - 2 * FIELD_INSET
    bm = bmesh.new()
    f_margin, b_margin = LEAF_Y[0] + MARGIN_IN, LEAF_Y[1] - MARGIN_IN
    f_field, b_field = LEAF_Y[0] + FIELD_IN, LEAF_Y[1] - FIELD_IN
    fo, fi = kit.rect(bm, w, h, f_margin, zc, xc), kit.rect(bm, fw, fh, f_field, zc, xc)
    bo, bi = kit.rect(bm, w, h, b_margin, zc, xc), kit.rect(bm, fw, fh, b_field, zc, xc)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((fo[k], fo[n], fi[n], fi[k]))
        bm.faces.new((bo[k], bi[k], bi[n], bo[n]))
        bm.faces.new((fo[k], bo[k], bo[n], fo[n]))
    bm.faces.new(fi)
    bm.faces.new(list(reversed(bi)))
    kit.bevel_hard_edges(bm, 0.001, segments=1)
    return kit.from_bmesh(name, bm, mat=mat, origin=(xc, (f_margin + b_margin) / 2, zc), smooth_angle=PANEL_SMOOTH)


def sticking(name, x0, x1, z0, z1, front=True):
    """Planted ovolo around an opening, in the corner between the frame's edge and the panel margin."""
    if front:
        y, up = LEAF_Y[0] + MARGIN_IN, (0, -1, 0)
        path = [(x0, y, z0), (x0, y, z1), (x1, y, z1), (x1, y, z0)]
    else:
        y, up = LEAF_Y[1] - MARGIN_IN, (0, 1, 0)
        path = [(x0, y, z0), (x1, y, z0), (x1, y, z1), (x0, y, z1)]
    return kit.moulding(STICKING, path, name=name, mat="walnut", closed=True, up=up)


def keyhole(name, center, normal_y, size=1.0):
    """The keyhole: a round head over a tapering slot, a flat ebony inlay facing -Y (or +Y)."""
    bm = bmesh.new()
    c = Vector(center)
    pts = []
    r, segs = 0.0036 * size, 16
    a0 = math.asin(0.0018 / 0.0036)
    for i in range(segs + 1):     # the round head, open at the bottom where the slot joins
        a = -math.pi / 2 + a0 + (2 * math.pi - 2 * a0) * i / segs
        pts.append((r * math.cos(a), r * math.sin(a)))
    pts += [(-0.0026 * size, -0.0105 * size), (0.0026 * size, -0.0105 * size)]
    verts = [bm.verts.new(c + Vector((x, 0, z))) for x, z in pts]
    face = bm.faces.new(verts if normal_y < 0 else list(reversed(verts)))
    bmesh.ops.triangulate(bm, faces=[face], ngon_method="EAR_CLIP")
    return kit.from_bmesh(name, bm, mat="ebony", origin=c)


# ---------- the leaf ----------

def leaf():
    """The leaf's pieces, and its four fielded panels (kept apart: they are shaded sharper than the joined leaf)."""
    pieces, panels = [], []
    y0, y1 = LEAF_Y
    inner = LEAF_X - STILE
    pieces.append(box_lohi("stile_hinge", (-LEAF_X, y0, LEAF_Z[0]), (-inner, y1, LEAF_Z[1])))
    pieces.append(box_lohi("stile_lock", (inner, y0, LEAF_Z[0]), (LEAF_X, y1, LEAF_Z[1])))
    for name, (z0, z1) in RAILS.items():
        pieces.append(box_lohi("rail_" + name, (-inner, y0, z0), (inner, y1, z1)))
    openings = []
    for (z0, z1) in ((RAILS["bottom"][1], RAILS["lock"][0]), (RAILS["lock"][1], RAILS["top"][0])):
        pieces.append(box_lohi("muntin", (-MUNTIN / 2, y0, z0), (MUNTIN / 2, y1, z1)))
        openings += [(-inner, -MUNTIN / 2, z0, z1), (MUNTIN / 2, inner, z0, z1)]
    for k, (x0, x1, z0, z1) in enumerate(openings):
        panels.append(fielded_panel(f"panel_{k}", x0, x1, z0, z1))
        pieces.append(sticking(f"sticking_front_{k}", x0, x1, z0, z1, front=True))
        pieces.append(sticking(f"sticking_back_{k}", x0, x1, z0, z1, front=False))

    # Hinge barrels on the axis: five knuckles and turned finials each, brass.
    for hz in HINGE_Z:
        k_len = (KNUCKLE_L - 4 * 0.0005) / 5
        for i in range(5):
            zc = hz - KNUCKLE_L / 2 + k_len / 2 + i * (k_len + 0.0005)
            pieces.append(kit.cyl("hinge_knuckle", KNUCKLE_R, k_len, (PIVOT.x, PIVOT.y, zc), segments=16,
                                  bevel=0.0004, mat="brass"))
        for s in (-1, 1):
            tip = [(0.0, 0.0), (0.0035, 0.0), (0.0048, 0.0015), (0.0045, 0.0035), (0.0025, 0.0055), (0.0, 0.006)]
            prof = tip if s > 0 else [(r, -h) for r, h in reversed(tip)]
            pieces.append(kit.lathe("hinge_finial", prof, (PIVOT.x, PIVOT.y, hz + s * KNUCKLE_L / 2), segments=16,
                                    mat="brass"))
        # The door's leaf of the hinge, let into the hinge stile's edge.
        pieces.append(box_lohi("hinge_leaf", (-LEAF_X - 0.0006, y0 + 0.004, hz - KNUCKLE_L / 2),
                               (-LEAF_X + 0.0002, y0 + 0.034, hz + KNUCKLE_L / 2), bevel=0.0003, mat="brass",
                               segments=1))

    # Rim lock on the room face, knob and keyhole cover on it; a keyhole plate on the back face.
    (lx0, lx1), ld, (lz0, lz1) = LOCK
    face_y = y0 - ld
    pieces.append(box_lohi("lock_box", (lx0, face_y, lz0), (lx1, y0, lz1), bevel=0.0005, mat="iron", segments=2))
    pieces.append(box_lohi("lock_edge", (lx1 - 0.004, face_y - 0.0006, lz0 + 0.004), (lx1, y0, lz1 - 0.004),
                           bevel=0.0003, mat="brass", segments=1))
    for sx in (lx0 + 0.009, lx1 - 0.013):
        for sz in (lz0 + 0.009, lz1 - 0.009):
            pieces.append(kit.cyl("lock_screw", 0.0028, 0.0012, (sx, face_y - 0.0006, sz), axis="Y", segments=12,
                                  bevel=0.0003, mat="brass"))
    pieces.append(kit.cyl("lock_rose", ROSE_R, ROSE_T, (KNOB_AT.x, face_y - ROSE_T / 2, KNOB_AT.z), axis="Y",
                          bevel=0.0005, mat="brass"))
    tip_y = face_y - ROSE_T - KNOB[-1][1]
    pieces.append(kit.lathe("lock_knob", KNOB, (KNOB_AT.x, tip_y, KNOB_AT.z), axis="Y", segments=32, mat="brass"))
    plate = [(0.0, 0.0), (0.011, 0.0), (0.0118, 0.0006), (0.0118, 0.0012), (0.0, 0.0018)]
    pieces.append(kit.lathe("key_cover", plate, (KEY_AT.x, face_y - 0.0018, KEY_AT.z), axis="Y", segments=24,
                            mat="brass"))
    pieces.append(keyhole("keyhole_front", (KEY_AT.x, face_y - 0.0018 - 0.0003, KEY_AT.z), -1))
    pieces.append(kit.lathe("key_plate_back", plate, (KEY_AT.x, y1, KEY_AT.z), axis="Y", segments=24, mat="brass"))
    pieces.append(keyhole("keyhole_back", (KEY_AT.x, y1 + 0.0018 + 0.0003, KEY_AT.z), 1))
    return pieces, panels


# ---------- the case ----------

def case():
    pieces = []
    jy0, jy1 = JAMB_Y
    for s in (-1, 1):
        x0, x1 = sorted((s * JAMB_IN, s * JAMB_OUT))
        pieces.append(box_lohi("jamb", (x0, jy0, THRESHOLD_H), (x1, jy1, HEAD_OUT), mat="dark_walnut"))
        sx0, sx1 = sorted((s * JAMB_IN, s * (JAMB_IN - STOP_W)))
        pieces.append(box_lohi("stop", (sx0, STOP_Y[0], THRESHOLD_H), (sx1, STOP_Y[1], HEAD_IN), mat="dark_walnut"))
        px0, px1 = sorted((s * ARCH_IN, s * ARCH_OUT))
        pieces.append(box_lohi("plinth_block", (px0, -PLINTH_T, 0.0), (px1, 0.0, PLINTH_H), bevel=0.0025,
                               mat="dark_walnut", segments=3))
    pieces.append(box_lohi("head_jamb", (-JAMB_OUT, jy0, HEAD_IN), (JAMB_OUT, jy1, HEAD_OUT), mat="dark_walnut"))
    pieces.append(box_lohi("head_stop", (-JAMB_IN, STOP_Y[0], HEAD_IN - STOP_W), (JAMB_IN, STOP_Y[1], HEAD_IN),
                           mat="dark_walnut"))
    pieces.append(box_lohi("threshold", (-JAMB_OUT, jy0 - 0.004, 0.0), (JAMB_OUT, jy1, THRESHOLD_H), bevel=0.002,
                           mat="dark_walnut", segments=3))
    path = [(-ARCH_C, 0.0, PLINTH_H), (-ARCH_C, 0.0, ARCH_HEAD), (ARCH_C, 0.0, ARCH_HEAD), (ARCH_C, 0.0, PLINTH_H)]
    pieces.append(kit.moulding(ARCH_PROFILE, path, name="architrave", mat="dark_walnut", up=(0, -1, 0)))
    pieces += keep()
    return pieces


def keep():
    """The rim lock's keep on the latch-side architrave: an iron box flush with the lock box's face, let into the
    architrave back to its inner edge's face (y -ARCH depth 40 mm); two screws; the bolt's mouth facing the lock."""
    (kx0, kx1), (kz0, kz1) = KEEP
    face_y = LEAF_Y[0] - LOCK[1]
    back_y = -ARCH_PROFILE[2][1]                      # the architrave's inner edge face
    pieces = [box_lohi("keep", (kx0, face_y, kz0), (kx1, back_y, kz1), bevel=0.0005, mat="iron", segments=2)]
    for sz in (kz0 + 0.012, kz1 - 0.012):
        pieces.append(kit.cyl("keep_screw", 0.0026, 0.0012, ((kx0 + kx1) / 2 + 0.004, face_y - 0.0006, sz), axis="Y",
                              segments=12, bevel=0.0003, mat="brass"))
    mouth = kit.decal("keep_mouth", (0.012, 0.026), (kx0 - 0.0003, face_y + 0.009, (kz0 + kz1) / 2), (-1, 0, 0),
                      "ebony")
    return pieces + [mouth]


def build():
    kit.root(ID)
    kit.join("case", case())
    # Daylight behind the leaf: emissive, so its own object (and shadowless in Unity). Its emission map
    # (dawn_doorway, bake.py) is brightest at the threshold and fades upward, so it reads as light, not a card.
    kit.decal("doorway_glow", (2 * (JAMB_IN - STOP_W), HEAD_IN - STOP_W - THRESHOLD_H),
              (0.0, GLOW_Y, (HEAD_IN - STOP_W + THRESHOLD_H) / 2), (0, -1, 0), "dawn_doorway")
    pieces, panels = leaf()
    leaf_panels = kit.join("leaf_panels", panels)
    kit.shade(leaf_panels, PANEL_SMOOTH)                # join reshades at the kit's 35 degrees
    kit.part("Door", [kit.join("leaf", pieces), leaf_panels], PIVOT)

    y0, y1 = LEAF_Y
    (lx0, lx1), ld, (lz0, lz1) = LOCK
    kit.col("door_leaf", (2 * LEAF_X, y1 - y0, LEAF_Z[1] - LEAF_Z[0]), (0, (y0 + y1) / 2, sum(LEAF_Z) / 2),
            parent="Door")
    knob_tip = y0 - ld - ROSE_T - KNOB[-1][1]
    kit.col("door_lock", (lx1 - lx0, y0 - knob_tip, lz1 - lz0), ((lx0 + lx1) / 2, (y0 + knob_tip) / 2,
                                                                  (lz0 + lz1) / 2), parent="Door")
    top = ARCH_HEAD + ARCH_HALF
    for s in (-1, 1):
        kit.col(f"frame_{'left' if s < 0 else 'right'}", (ARCH_OUT - JAMB_IN, PLINTH_T + JAMB_Y[1], top),
                (s * (ARCH_OUT + JAMB_IN) / 2, (JAMB_Y[1] - PLINTH_T) / 2, top / 2))
    kit.col("frame_head", (2 * ARCH_OUT, 0.07 + JAMB_Y[1], top - HEAD_IN),
            (0, (JAMB_Y[1] - 0.07) / 2, (top + HEAD_IN) / 2))


def render():
    lock = Vector((KNOB_AT.x, LEAF_Y[0], 1.0))
    hinge = Vector((PIVOT.x, PIVOT.y, HINGE_Z[1]))
    corner = Vector((-ARCH_C, -0.03, ARCH_HEAD))
    base = Vector((-ARCH_C, -0.04, 0.12))
    back = Vector((0.0, 0.0, 1.1))
    paths = kit.render(ID, shots=("front", "three_quarter", "close",
                                  ("lock", lock + Vector((0.18, -0.42, 0.12)), lock, 60),
                                  ("keep", lock + Vector((0.32, -0.30, 0.10)), lock + Vector((0.13, 0.0, 0.0)), 60),
                                  ("hinge", hinge + Vector((-0.25, -0.35, 0.10)), hinge, 60),
                                  ("corner", corner + Vector((0.35, -0.55, -0.25)), corner, 50),
                                  ("base", base + Vector((-0.45, -0.75, 0.35)), base, 50),
                                  ("back", back + Vector((0.6, 1.2, 0.4)), back, 35)))
    door = bpy.data.objects["Door"]
    door.rotation_euler = (0.0, 0.0, math.radians(-100))       # Unity +100 deg about Y, as in the ending
    paths += kit.render(ID, shots=(("open", Vector((0.9, -3.0, 1.6)), Vector((0.0, -0.3, 1.05)), 35),))
    door.rotation_euler = (0.0, 0.0, 0.0)
    return paths
