"""Music box (P5): a small Swiss-style cylinder box on the workbench. The reference prop for the kit's style.

    tools/blender/run.sh music_box build check export render      (passes when it prints `check music_box: ok`)

Blender frame (kit docstring): metres, Z up, the front faces -Y, +X is the viewer's right, origin at the centre of
the underside (props.json puts the box centred on its workbench anchor).

What the game drives (Assets/Game/Art/README.md, props.json):
    Lamp0..Lamp3  the lid's clue symbols ★ ● ▲ ■ left to right: symbol_* decals MusicBoxDisplay lights one by one
    Crank         the winding crank once inserted (hidden until P5 is solved); pivot on the arbor axis, shaft along
                  +X into the case, arm up. It is the crank item itself: CRANK_* below, in this frame, are the
                  `crank` prop's geometry about its origin (props.json crank: 0.061 x 0.072 x 0.022 m)
    Cylinder      the pinned drum behind the front window; pivot on its axle (spins about X; nothing drives it yet)

Construction, bottom up: four turned brass bun feet, a walnut plinth, a walnut case with a felt-lined window in its
front showing the drum and steel comb, a dark walnut lid (band and stepped top, overhanging front and sides, flush
at the back for the hinges) carrying an ebony panel framed by brass stringing, the four symbols on the panel, two
brass hinges on the back seam, and a brass escutcheon with a square iron arbor on the right side for the crank.
Joinery, not ornament: every visible detail has a job (feet, hinges, window frame, stringing around the clue).
Bevels: 1.5-3 mm on wood, 0.3-0.5 mm on brass and iron hardware.

Names: README parts are PascalCase Empties (kit.part); every mesh is lower_snake_case and never repeats a part's
name, in any case (lamp0_symbol under Lamp0, crank_mesh under Crank). Static pieces are joined into one `case` mesh
(several kit materials in one object is fine); clear_glass sits alone because a renderer with any material whose
materials.json entry has "shadows": false casts no shadow at all.
"""
import math
import random

import bmesh
from mathutils import Matrix, Vector

import kit

ID = "music_box"

# ---------- dimensions (metres, Blender frame) ----------
FOOT_H = 0.008
FOOT_AT = (0.119, 0.0685)                  # |x|, |y| of the four feet
PLINTH = (0.282, 0.177, 0.012)             # w, d, h
BODY = (0.270, 0.165)                      # w, d
BODY_Z = (FOOT_H + PLINTH[2], 0.097)       # bottom, top (the lid seam)
BACK_Y = BODY[1] / 2
FRONT_Y = -BACK_Y
LID_BAND = (0.276, 0.168, 0.010)           # 3 mm over front and sides (the lid's shadow line), flush at the back
LID_BAND_Y = BACK_Y - LID_BAND[1] / 2
LID_TOP = (0.270, 0.165, 0.0145)
LID_TOP_Z = BODY_Z[1] + LID_BAND[2] + LID_TOP[2]          # 0.1215
PANEL = (0.236, 0.074)                     # ebony field for the symbols
PANEL_PROUD, STRING_W = 0.0004, 0.0015
SYMBOL = 0.045                             # decal side (props.json Lamp size)
SYMBOL_X = (-0.084, -0.028, 0.028, 0.084)  # props.json Lamp pivots
SYMBOLS = ("star", "circle", "triangle", "square")         # Symbols.All order
WINDOW = (0.124, 0.034)                    # opening in the front, w, h
WINDOW_Z = (BODY_Z[0] + BODY_Z[1]) / 2
RECESS_BACK = -0.0375                      # the felt-lined pocket behind the window
DRUM_AXIS = Vector((0.0, -0.054, 0.0615))
DRUM_R, DRUM_L = 0.0095, 0.094
TEETH_X = [-0.044 + i * 0.004 for i in range(23)]
HINGE_X, KNUCKLE_R, KNUCKLE_L, LEAF_T = (-0.075, 0.075), 0.0025, 0.0082, 0.0008
ARBOR = Vector((0.14, 0.0, 0.05))          # Crank pivot (props.json music_box Crank)
SIDE_X = BODY[0] / 2
ESCUTCHEON_T = 0.0012

# The crank, about its pivot (= the crank item's origin): x along the shaft, z up the arm.
CRANK_SHAFT = (0.0035, -0.022, 0.008)      # radius, x from, x to (the inner end goes into the case)
CRANK_COLLAR = (0.006, -0.0038, 0.003)     # radius, x start (against the escutcheon), length
CRANK_ARM = (0.004, 0.010, 0.0555)         # x thickness, y width, axis to handle axis (z)
CRANK_ARM_X = 0.010                        # arm centre
CRANK_BOSS_R = 0.005
CRANK_HANDLE = [(0.0, 0.0), (0.003, 0.0), (0.0042, 0.0015), (0.006, 0.005), (0.0092, 0.011), (0.0105, 0.017),
                (0.0098, 0.022), (0.0075, 0.026), (0.004, 0.028), (0.0, 0.028)]   # (radius, x from the arm face)


# ---------- own geometry: bmesh with kit.rect, kit.bevel_hard_edges, then kit.from_bmesh ----------

def case_body():
    """The walnut case: a block with a felt-lined pocket behind the window opening (slot 1 = felt)."""
    bm = bmesh.new()
    zc, h = (BODY_Z[0] + BODY_Z[1]) / 2, BODY_Z[1] - BODY_Z[0]
    front, back = kit.rect(bm, BODY[0], h, FRONT_Y, zc), kit.rect(bm, BODY[0], h, BACK_Y, zc)
    opening, pocket = kit.rect(bm, *WINDOW, FRONT_Y, WINDOW_Z), kit.rect(bm, *WINDOW, RECESS_BACK, WINDOW_Z)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((front[k], front[n], opening[n], opening[k]))      # front, around the opening
        bm.faces.new((front[k], back[k], back[n], front[n]))            # bottom, right, top, left
        bm.faces.new((opening[k], opening[n], pocket[n], pocket[k])).material_index = 1
    bm.faces.new(list(reversed(back)))
    bm.faces.new(pocket).material_index = 1
    kit.bevel_hard_edges(bm, 0.0015)
    return kit.from_bmesh("case_body", bm, mat=["walnut", "felt"], origin=(0, 0, zc))


def window_frame():
    """Brass bezel around the opening, 2 mm proud of the front, mitred in one piece."""
    bm = bmesh.new()
    outer = (WINDOW[0] + 0.012, WINDOW[1] + 0.012)
    yf, yb = FRONT_Y - 0.002, FRONT_Y
    of, inf = kit.rect(bm, *outer, yf, WINDOW_Z), kit.rect(bm, *WINDOW, yf, WINDOW_Z)
    ob, inb = kit.rect(bm, *outer, yb, WINDOW_Z), kit.rect(bm, *WINDOW, yb, WINDOW_Z)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((of[k], of[n], inf[n], inf[k]))
        bm.faces.new((ob[k], inb[k], inb[n], ob[n]))
        bm.faces.new((of[k], ob[k], ob[n], of[n]))
        bm.faces.new((inf[k], inf[n], inb[n], inb[k]))
    kit.bevel_hard_edges(bm, 0.0005)
    return kit.from_bmesh("window_frame", bm, mat="brass", origin=(0, FRONT_Y, WINDOW_Z))


def comb_teeth():
    """The steel comb's 23 teeth, rising from the comb base to just touch the drum's lower front: one mesh."""
    bm = bmesh.new()
    tip = DRUM_AXIS + Vector((0, -math.sin(math.radians(45)), -math.cos(math.radians(45)))) * (DRUM_R + 0.0006)
    root = Vector((0, -0.0705, WINDOW_Z - WINDOW[1] / 2 + 0.0045))      # top of the comb base
    d = tip - root
    tilt = Matrix.Rotation(math.atan2(d.z, d.y), 4, "X")   # a tooth's length (+Y) onto root -> tip
    for x in TEETH_X:
        geom = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.scale(bm, vec=(0.0029, d.length, 0.0007), verts=geom)
        bmesh.ops.transform(bm, matrix=Matrix.Translation((x, *((root + tip) / 2).yz)) @ tilt, verts=geom)
    return kit.from_bmesh("comb_teeth", bm, mat="iron")


def drum_pins():
    """Pins on the drum, 3-5 per tooth at seeded angles (the tune's notes): one mesh."""
    bm = bmesh.new()
    rng = random.Random(1015)
    for x in TEETH_X:
        for _ in range(rng.randint(3, 5)):
            a = rng.uniform(0, math.tau)
            n = Vector((0, math.cos(a), math.sin(a)))
            geom = bmesh.ops.create_cone(bm, cap_ends=True, segments=6, radius1=0.00035, radius2=0.00035,
                                         depth=0.0016)["verts"]
            place = Matrix.Translation(DRUM_AXIS + Vector((x, 0, 0)) + n * DRUM_R) @ \
                Vector((0, 0, 1)).rotation_difference(n).to_matrix().to_4x4()
            bmesh.ops.transform(bm, matrix=place, verts=geom)
    return kit.from_bmesh("drum_pins", bm, mat="iron", origin=DRUM_AXIS)


def hinges():
    """Two brass hinges on the back seam: three knuckles centred on the seam, touching the back, with a leaf down
    the case and a leaf up the lid band, each running into the knuckles."""
    pieces = []
    axis_y = BACK_Y + KNUCKLE_R
    for hx in HINGE_X:
        for k in (-1, 0, 1):
            pieces.append(kit.cyl("hinge_knuckle", KNUCKLE_R, KNUCKLE_L, (hx + k * (KNUCKLE_L + 0.0004), axis_y,
                                  BODY_Z[1]), axis="X", segments=16, bevel=0.0004, mat="brass"))
        width = 3 * KNUCKLE_L + 0.0008
        pieces.append(kit.box("hinge_leaf_case", (width, LEAF_T, 0.010), (hx, BACK_Y + LEAF_T / 2, BODY_Z[1] - 0.005),
                              bevel=0.0003, segments=1, mat="brass"))
        pieces.append(kit.box("hinge_leaf_lid", (width, LEAF_T, 0.008), (hx, BACK_Y + LEAF_T / 2, BODY_Z[1] + 0.004),
                              bevel=0.0003, segments=1, mat="brass"))
    return pieces


def crank():
    """The crank's meshes in place on the arbor (CRANK_* about ARBOR): collar, shaft, arm, bosses, turned walnut
    handle. Its COL box wraps the part outside the case."""
    def at(x, z=0.0):
        return ARBOR + Vector((x, 0.0, z))

    r, x0, x1 = CRANK_SHAFT
    cr, cx, cl = CRANK_COLLAR
    t, w, arm = CRANK_ARM
    pieces = [kit.cyl("crank_shaft", r, x1 - x0, at((x0 + x1) / 2), axis="X", segments=20, bevel=0.0004, mat="brass"),
              kit.cyl("crank_collar", cr, cl, at(cx + cl / 2), axis="X", bevel=0.0005, mat="brass"),
              kit.box("crank_arm", (t, w, arm), at(CRANK_ARM_X, arm / 2), bevel=0.0005, segments=2, mat="brass")]
    for z in (0.0, arm):
        pieces.append(kit.cyl("crank_boss", CRANK_BOSS_R, t, at(CRANK_ARM_X, z), axis="X", bevel=0.0005, mat="brass"))
    pieces.append(kit.lathe("crank_handle", CRANK_HANDLE, at(CRANK_ARM_X + t / 2, arm), axis="X", mat="walnut"))
    return pieces


# ---------- the prop ----------

def build():
    kit.root(ID)
    case = [case_body()]                   # joined into this first object: the case's origin is its centre

    foot = [(0.0, 0.0), (0.006, 0.0), (0.0088, 0.0016), (0.0098, 0.004), (0.0088, 0.0064), (0.007, 0.0076),
            (0.007, FOOT_H), (0.0, FOOT_H)]
    for sx in (-1, 1):
        for sy in (-1, 1):
            case.append(kit.lathe("foot", foot, (sx * FOOT_AT[0], sy * FOOT_AT[1], 0), segments=24, mat="brass"))
    case.append(kit.box("plinth", PLINTH, (0, 0, FOOT_H + PLINTH[2] / 2), bevel=0.0025))

    # Lid: band, stepped top, ebony panel framed by brass stringing (the clue's field).
    case.append(kit.box("lid_band", LID_BAND, (0, LID_BAND_Y, BODY_Z[1] + LID_BAND[2] / 2), bevel=0.0015,
                        mat="dark_walnut"))
    case.append(kit.box("lid_top", LID_TOP, (0, 0, LID_TOP_Z - LID_TOP[2] / 2), bevel=0.003, mat="dark_walnut"))
    panel_top = LID_TOP_Z + PANEL_PROUD
    case.append(kit.box("lid_panel", (*PANEL, 0.0008), (0, 0, panel_top - 0.0004), bevel=0.0003, segments=1,
                        mat="ebony"))
    a, b, z = PANEL[0] / 2 + STRING_W / 2, PANEL[1] / 2 + STRING_W / 2, panel_top - 0.0008
    string = [(-STRING_W / 2, 0.0), (STRING_W / 2, 0.0), (STRING_W / 2, 0.0009), (-STRING_W / 2, 0.0009)]
    case.append(kit.moulding(string, [(-a, -b, z), (a, -b, z), (a, b, z), (-a, b, z)], name="lid_string",
                             mat="brass", closed=True))
    case.extend(hinges())

    # Front window: brass bezel; behind it the comb on the pocket floor and the drum's bearings.
    case.append(window_frame())
    floor_z = WINDOW_Z - WINDOW[1] / 2
    case.append(kit.box("comb_base", (0.100, 0.009, 0.0045), (0, -0.0705, floor_z + 0.00225), bevel=0.0005,
                        segments=1, mat="iron"))
    case.append(comb_teeth())
    for sx in (-1, 1):
        top = DRUM_AXIS.z + 0.004
        case.append(kit.box("bearing", (0.002, 0.008, top - floor_z), (sx * 0.054, DRUM_AXIS.y, (top + floor_z) / 2),
                            bevel=0.0003, segments=1, mat="brass"))

    # Winding arbor on the right side: brass escutcheon, square iron arbor end (what the crank fits on).
    case.append(kit.cyl("escutcheon", 0.009, ESCUTCHEON_T, (SIDE_X + ESCUTCHEON_T / 2, 0, ARBOR.z), axis="X",
                        bevel=0.0004, mat="brass"))
    case.append(kit.box("arbor", (0.003, 0.004, 0.004), (SIDE_X + ESCUTCHEON_T + 0.0015, 0, ARBOR.z), bevel=0.0004,
                        segments=1, mat="iron"))
    kit.join("case", case)

    # Glass on its own object: clear_glass casts no shadow, and that is per renderer in Unity.
    kit.box("window_glass", (WINDOW[0] - 0.0002, 0.0006, WINDOW[1] - 0.0002), (0, FRONT_Y - 0.0007, WINDOW_Z),
            bevel=0, mat="clear_glass")

    # Cylinder: drum, end flanges, axle and pins, one mesh on the axle.
    drum = [kit.cyl("drum", DRUM_R, DRUM_L, DRUM_AXIS, axis="X", segments=40, bevel=0.0003, mat="brass"),
            kit.cyl("axle", 0.0012, 0.112, DRUM_AXIS, axis="X", segments=12, bevel=0, mat="iron")]
    for sx in (-1, 1):
        drum.append(kit.cyl("drum_flange", DRUM_R + 0.0012, 0.0016, DRUM_AXIS + Vector((sx * (DRUM_L / 2 + 0.0008),
                                                                                         0, 0)),
                            axis="X", segments=40, bevel=0.0003, mat="brass"))
    drum.append(drum_pins())
    kit.part("Cylinder", [kit.join("drum", drum)], DRUM_AXIS)

    # Lid symbols: one decal per lamp, 0.3 mm over the panel, texture up toward the back so they read from the front.
    decal_z = panel_top + 0.0003
    for i, (x, kind) in enumerate(zip(SYMBOL_X, SYMBOLS)):
        symbol = kit.decal(f"lamp{i}_symbol", (SYMBOL, SYMBOL), (x, 0, decal_z), (0, 0, 1), "symbol_" + kind)
        kit.part(f"Lamp{i}", [symbol], (x, 0, decal_z))
        kit.col(f"Lamp{i}", (SYMBOL, SYMBOL, 0.004), (x, 0, decal_z), parent=f"Lamp{i}")

    kit.part("Crank", [kit.join("crank_mesh", crank())], ARBOR)
    x_in = SIDE_X + ESCUTCHEON_T
    x_out = ARBOR.x + CRANK_ARM_X + CRANK_ARM[0] / 2 + CRANK_HANDLE[-1][1]
    z_lo, z_hi = ARBOR.z - CRANK_COLLAR[0], ARBOR.z + CRANK_ARM[2] + max(r for r, _ in CRANK_HANDLE)
    kit.col("Crank", (x_out - x_in, 2 * max(r for r, _ in CRANK_HANDLE), z_hi - z_lo),
            ((x_in + x_out) / 2, 0, (z_lo + z_hi) / 2), parent="Crank")

    # Body: one box over plinth, case and lid, stopping under the symbols so it never covers a lamp.
    kit.col("body", (PLINTH[0], PLINTH[1], LID_TOP_Z), (0, 0, LID_TOP_Z / 2))


def render():
    """The kit's three shots plus the crank side, the window, and the back (hinges) and the underside (feet)."""
    crank_at, window = Vector((0.16, 0.0, 0.07)), Vector((0.0, FRONT_Y, WINDOW_Z))
    back, feet = Vector((0.0, BACK_Y, BODY_Z[1])), Vector((-FOOT_AT[0], FRONT_Y, 0.01))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("crank", crank_at + Vector((0.24, -0.26, 0.14)), crank_at, 70),
                                 ("window", window + Vector((0.07, -0.26, 0.06)), window, 70),
                                 ("back", back + Vector((0.22, 0.19, 0.28)), back, 50),
                                 ("feet", feet + Vector((-0.20, -0.24, 0.02)), feet, 70)))
