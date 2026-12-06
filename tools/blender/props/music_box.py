"""Music box (P5): a small Swiss-style cylinder box on the workbench. The reference prop for the kit's style.

    tools/blender/run.sh music_box build check export render

Blender frame (kit docstring): metres, Z up, the front faces -Y, +X is the viewer's right, origin at the centre of
the underside (props.json puts the box centred on its workbench anchor).

What the game drives (Assets/Game/Art/README.md, props.json):
    Lamp0..Lamp3  the lid's clue symbols ★ ● ▲ ■ left to right: symbol_* decals MusicBoxDisplay lights one by one
    Crank         the winding crank once inserted (hidden until P5 is solved); pivot on the arbor axis
    Cylinder      the pinned drum behind the front window; pivot on its axle (spins about X; nothing drives it yet)

Construction, bottom up: four turned brass bun feet, a walnut plinth, a walnut case with a felt-lined window in its
front showing the drum and steel comb, a dark walnut lid (band and stepped top) carrying an ebony panel framed by
brass stringing, the four symbols on the panel, brass knuckle hinges at the back, and a brass escutcheon with a
square iron arbor on the right side where the crank fits. The arm is short enough to turn above the bench top.
Joinery, not ornament: every visible detail has a job (feet, hinges, window frame, stringing around the clue).

Names: README parts are PascalCase Empties (kit.part); meshes are lower_snake_case and never reuse a part's name in
another case. Static pieces are joined into one `case` mesh (several kit materials in one object is fine);
clear_glass sits alone because a renderer with any "shadows": false material casts no shadow at all.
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
BODY_Z = (FOOT_H + PLINTH[2], 0.097)       # bottom, top
LID_BAND = (0.276, 0.171, 0.010)           # overhangs the case 3 mm all round: the lid's shadow line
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
FRONT_Y = -BODY[1] / 2
DRUM_AXIS = Vector((0.0, -0.054, 0.0615))
DRUM_R, DRUM_L = 0.0095, 0.094
TEETH_X = [-0.044 + i * 0.004 for i in range(23)]
ARBOR = Vector((0.14, 0.0, 0.05))          # crank pivot (props.json Crank)
SIDE_X = BODY[0] / 2
ESCUTCHEON_T = 0.0012
ARM = 0.036                                # crank arm, axis to knob; arm + knob radius stays under ARBOR.z


# ---------- own geometry: bmesh, bevel the hard edges like kit.box does, then kit.from_bmesh ----------

def bevel_hard_edges(bm, width, segments=2, angle=30.0):
    """Bevel every edge sharper than `angle` degrees (kit.box's rule) on a closed bmesh; new faces keep the
    material of the faces they join."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0.0) > math.radians(angle)]
    verts = list({v for e in edges for v in e.verts})
    bmesh.ops.bevel(bm, geom=edges + verts, offset=width, offset_type="OFFSET", segments=segments, profile=0.5,
                    affect="EDGES", clamp_overlap=True, material=-1)


def _rect(bm, w, h, y, zc, x0=0.0):
    """Four verts of a w x h rectangle in the XZ plane at depth y: bottom-left, bottom-right, top-right, top-left."""
    return [bm.verts.new((x0 + sx * w / 2, y, zc + sz * h / 2)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def case_body():
    """The walnut case: a block with a felt-lined pocket behind the window opening (slot 1 = felt)."""
    bm = bmesh.new()
    zc, h = (BODY_Z[0] + BODY_Z[1]) / 2, BODY_Z[1] - BODY_Z[0]
    front = _rect(bm, BODY[0], h, FRONT_Y, zc)
    back = _rect(bm, BODY[0], h, -FRONT_Y, zc)
    opening = _rect(bm, *WINDOW, FRONT_Y, WINDOW_Z)
    pocket = _rect(bm, *WINDOW, RECESS_BACK, WINDOW_Z)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((front[k], front[n], opening[n], opening[k]))      # front, around the opening
        bm.faces.new((front[k], back[k], back[n], front[n]))            # bottom, right, top, left
        bm.faces.new((opening[k], opening[n], pocket[n], pocket[k])).material_index = 1
    bm.faces.new(list(reversed(back)))
    bm.faces.new(pocket).material_index = 1
    bevel_hard_edges(bm, 0.0015)
    return kit.from_bmesh("case_body", bm, mat=["walnut", "felt"], origin=(0, 0, zc))


def window_frame():
    """Brass bezel around the opening, 2 mm proud of the front, mitred in one piece."""
    bm = bmesh.new()
    outer, inner = (WINDOW[0] + 0.012, WINDOW[1] + 0.012), WINDOW
    yf, yb = FRONT_Y - 0.002, FRONT_Y
    of, inf = _rect(bm, *outer, yf, WINDOW_Z), _rect(bm, *inner, yf, WINDOW_Z)
    ob, inb = _rect(bm, *outer, yb, WINDOW_Z), _rect(bm, *inner, yb, WINDOW_Z)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((of[k], of[n], inf[n], inf[k]))
        bm.faces.new((ob[k], inb[k], inb[n], ob[n]))
        bm.faces.new((of[k], ob[k], ob[n], of[n]))
        bm.faces.new((inf[k], inf[n], inb[n], inb[k]))
    bevel_hard_edges(bm, 0.0005)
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
    case.append(kit.box("lid_band", LID_BAND, (0, 0, BODY_Z[1] + LID_BAND[2] / 2), bevel=0.0015, mat="dark_walnut"))
    case.append(kit.box("lid_top", LID_TOP, (0, 0, LID_TOP_Z - LID_TOP[2] / 2), bevel=0.003, mat="dark_walnut"))
    panel_top = LID_TOP_Z + PANEL_PROUD
    case.append(kit.box("lid_panel", (*PANEL, 0.0008), (0, 0, panel_top - 0.0004), bevel=0.0003, segments=1,
                        mat="ebony"))
    a, b = PANEL[0] / 2 + STRING_W / 2, PANEL[1] / 2 + STRING_W / 2
    string = [(-STRING_W / 2, 0.0), (STRING_W / 2, 0.0), (STRING_W / 2, 0.0009), (-STRING_W / 2, 0.0009)]
    case.append(kit.moulding(string, [(-a, -b, panel_top - 0.0008), (a, -b, panel_top - 0.0008),
                                      (a, b, panel_top - 0.0008), (-a, b, panel_top - 0.0008)],
                             name="lid_string", mat="brass", closed=True))

    # Hinges: two brass three-knuckle hinges on the back seam, a leaf on the case under each.
    for hx in (-0.075, 0.075):
        for k in (-1, 0, 1):
            case.append(kit.cyl("hinge_knuckle", 0.0028, 0.0082, (hx + k * 0.0087, -FRONT_Y + 0.004, BODY_Z[1]),
                                axis="X", segments=16, bevel=0.0004, mat="brass"))
        case.append(kit.box("hinge_leaf", (0.026, 0.0012, 0.009), (hx, -FRONT_Y + 0.0006, BODY_Z[1] - 0.0045),
                            bevel=0.0003, segments=1, mat="brass"))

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
        lamp = kit.decal(f"Lamp{i}_{kind}", (SYMBOL, SYMBOL), (x, 0, decal_z), (0, 0, 1), "symbol_" + kind)
        kit.part(f"Lamp{i}", [lamp], (x, 0, decal_z))
        kit.col(f"Lamp{i}", (SYMBOL, SYMBOL, 0.004), (x, 0, decal_z), parent=f"Lamp{i}")

    # Crank: collar and shaft off the arbor, a flat arm up, a turned walnut handle pointing out.
    x0 = SIDE_X + ESCUTCHEON_T
    arm_x = x0 + 0.024 + 0.0015
    crank = [kit.cyl("crank_collar", 0.0056, 0.003, (x0 + 0.0015, 0, ARBOR.z), axis="X", bevel=0.0005, mat="brass"),
             kit.cyl("crank_shaft", 0.0034, 0.024, (x0 + 0.012, 0, ARBOR.z), axis="X", segments=20, bevel=0.0004,
                     mat="brass"),
             kit.box("crank_arm", (0.003, 0.009, ARM), (arm_x, 0, ARBOR.z + ARM / 2), bevel=0.0008, segments=2,
                     mat="brass")]
    for z in (ARBOR.z, ARBOR.z + ARM):
        crank.append(kit.cyl("crank_boss", 0.0045, 0.003, (arm_x, 0, z), axis="X", bevel=0.0005, mat="brass"))
    handle = [(0.0, 0.0), (0.0022, 0.0), (0.003, 0.0012), (0.0042, 0.004), (0.0058, 0.009), (0.0062, 0.0145),
              (0.0056, 0.02), (0.0042, 0.0235), (0.0025, 0.025), (0.0, 0.025)]
    crank.append(kit.lathe("crank_handle", handle, (arm_x + 0.0015, 0, ARBOR.z + ARM), axis="X", mat="walnut"))
    kit.part("Crank", [kit.join("crank_mesh", crank)], ARBOR)
    reach = arm_x + 0.0015 + 0.025
    kit.col("Crank", (reach - x0, 0.0124, ARM + 0.0062 + 0.0056),
            ((x0 + reach) / 2, 0, ARBOR.z - 0.0056 + (ARM + 0.0062 + 0.0056) / 2), parent="Crank")

    # Body: one box over plinth, case and lid, stopping under the symbols so it never covers a lamp.
    kit.col("body", (PLINTH[0], PLINTH[1], LID_TOP_Z), (0, 0, LID_TOP_Z / 2))


def render():
    """The kit's three shots plus the crank side and the window, the details the room camera barely shows."""
    crank, window = Vector((0.16, 0.0, 0.07)), Vector((0.0, FRONT_Y, WINDOW_Z))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("crank", crank + Vector((0.24, -0.26, 0.14)), crank, 70),
                                 ("window", window + Vector((0.07, -0.26, 0.06)), window, 70)))
