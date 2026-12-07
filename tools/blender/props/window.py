"""Window: a boarded-up sash window on the west wall ("boarded from outside; dawn light leaks through the gaps").

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh window build check export render

Blender frame: origin on the wall at the window's hanging height, front faces -Y. Nothing moves; the room's dawn
spot (props.json light, 15 cm out from the wall) sits in front of the stool, clear of every mesh.

Construction, back to front: the dawn_glow pane (its own object: emissive, no shadows) at the back of the
opening; weathered planks nailed across it outside, with gaps; two sashes (upper outer, lower inner, meeting
rails overlapping) with glazing bars, four panes each, the glass (dusty) on its own object; parting and staff
beads; a box of linings round the opening; a mitred architrave on the front; the stool and its apron below.
"""
import bmesh

import kit

ID = "window"

OPEN_X, OPEN_Z = 0.41, (-0.515, 0.47)      # half width and z range of the opening (inside the linings)
BACK_Y, LINING_Y = 0.01, -0.09             # box from the wall recess to the architrave
LINING_OUT = 0.47                          # outer x of the side linings
HEAD_TOP = 0.53
CASING_W = 0.08
STOOL = (1.0, 0.15, 0.035)                 # w, d, h; top at OPEN_Z[0]
APRON = (0.84, 0.02, 0.04)
SASH_T, MEET = 0.028, 0.04                 # sash thickness, meeting-rail overlap
UPPER_Y, LOWER_Y = -0.020, -0.052          # back faces of the sashes
STILE, TOP_RAIL, BOTTOM_RAIL, MEET_RAIL, BAR = 0.045, 0.045, 0.06, 0.03, 0.018
BOARDS = [(0.33, 0.15, 2.5), (0.12, 0.17, -1.5), (-0.13, 0.16, 2.0), (-0.36, 0.15, -2.5)]   # z, width, tilt deg
BOARD_Y = (0.004, -0.012)
GLOW_Y = 0.009


def sash(z0, z1, y_back, bottom, top):
    """Stiles, rails and a cross of glazing bars as boxes; returns (pieces, glass box size/centre)."""
    w, yc = 2 * OPEN_X, y_back - SASH_T / 2
    pieces = []
    for sx in (-1, 1):
        pieces.append(kit.plank("sash_stile", z1 - z0, STILE, SASH_T, (sx * (OPEN_X - STILE / 2), yc, (z0 + z1) / 2),
                                axis="Z", normal="Y", bevel=0.001, mat="dark_walnut"))
    for h, zc in ((bottom, z0 + bottom / 2), (top, z1 - top / 2)):
        pieces.append(kit.plank("sash_rail", w - 2 * STILE, h, SASH_T, (0, yc, zc), axis="X", normal="Y", bevel=0.001,
                                mat="dark_walnut"))
    gz0, gz1 = z0 + bottom, z1 - top
    pieces.append(kit.plank("glazing_bar", gz1 - gz0, BAR, SASH_T * 0.7, (0, yc, (gz0 + gz1) / 2), axis="Z",
                            normal="Y", bevel=0.001, mat="dark_walnut"))
    for sx in (-1, 1):
        half = OPEN_X - STILE - BAR / 2
        pieces.append(kit.plank("glazing_bar", half, BAR, SASH_T * 0.7, (sx * (BAR / 2 + half / 2), yc, (gz0 + gz1) / 2),
                                axis="X", normal="Y", bevel=0.001, mat="dark_walnut"))
    glass = ((w - 2 * STILE + 0.008, 0.003, gz1 - gz0 + 0.008), (0, yc, (gz0 + gz1) / 2))
    return pieces, glass


def build():
    kit.root(ID)
    z0, z1 = OPEN_Z
    depth = BACK_Y - LINING_Y
    yc = (BACK_Y + LINING_Y) / 2
    body = []
    # Linings (the box round the opening) and the stool with its apron.
    for sx in (-1, 1):
        body.append(kit.plank("lining_side", HEAD_TOP - z0, LINING_OUT - OPEN_X, depth,
                              (sx * (OPEN_X + LINING_OUT) / 2, yc, (z0 + HEAD_TOP) / 2), axis="Z", normal="Y",
                              mat="dark_walnut"))
    body.append(kit.plank("lining_head", 2 * OPEN_X, HEAD_TOP - z1, depth, (0, yc, (z1 + HEAD_TOP) / 2), axis="X",
                          normal="Y", mat="dark_walnut"))
    sw, sd, sh = STOOL
    body.append(kit.box("stool", (sw, sd, sh), (0, BACK_Y - sd / 2, z0 - sh / 2), bevel=0.003))
    aw, ad, ah = APRON
    body.append(kit.box("apron", (aw, ad, ah), (0, -ad / 2, z0 - sh - ah / 2), bevel=0.002, mat="dark_walnut"))

    # Architrave: mitred at the head, standing on the stool.
    c = CASING_W / 2
    profile = [(-c, 0.0), (c, 0.0), (c, 0.008), (c - 0.004, 0.012), (c - 0.014, 0.014), (0.0, 0.016),
               (-c + 0.02, 0.018), (-c + 0.01, 0.022), (-c + 0.004, 0.022), (-c, 0.018)]
    cx, cz = OPEN_X + c, z1 + c
    body.append(kit.moulding(profile, [(-cx, LINING_Y, z0), (-cx, LINING_Y, cz), (cx, LINING_Y, cz), (cx, LINING_Y, z0)],
                             name="architrave", mat="dark_walnut", up=(0, -1, 0)))

    # Beads: parting bead between the sash tracks, staff bead in front of the lower sash.
    for name, y0, y1 in (("parting_bead", UPPER_Y - SASH_T, LOWER_Y), ("staff_bead", LOWER_Y - SASH_T, LINING_Y)):
        t = y0 - y1
        for sx in (-1, 1):
            body.append(kit.box(name, (0.008, t, z1 - z0), (sx * (OPEN_X - 0.004), (y0 + y1) / 2, (z0 + z1) / 2),
                                bevel=0.001, mat="dark_walnut"))
        body.append(kit.box(name, (2 * OPEN_X - 0.016, t, 0.008), (0, (y0 + y1) / 2, z1 - 0.004), bevel=0.001,
                            mat="dark_walnut"))

    # Sashes: the upper in the outer track, the lower in front; meeting rails overlap by MEET.
    h = (z1 - z0 + MEET) / 2
    upper, g_up = sash(z1 - h, z1, UPPER_Y, MEET_RAIL, TOP_RAIL)
    lower, g_lo = sash(z0, z0 + h, LOWER_Y, BOTTOM_RAIL, MEET_RAIL)
    body += upper + lower
    kit.join("window_frame", body)

    # Planks nailed across outside: ends run into the side linings.
    bm = bmesh.new()
    for z, w, tilt in BOARDS:
        geom = bmesh.ops.create_cube(bm, size=1.0)["verts"]
        bmesh.ops.scale(bm, vec=(2 * OPEN_X + 0.03, BOARD_Y[0] - BOARD_Y[1], w), verts=geom)
        bmesh.ops.transform(bm, matrix=kit.Matrix.Translation((0, sum(BOARD_Y) / 2, z)) @
                            kit.Matrix.Rotation(kit.math.radians(tilt), 4, "Y"), verts=geom)
    kit.bevel_hard_edges(bm, 0.002)
    planks = kit.from_bmesh("boards", bm, mat="walnut")
    kit.uv_box(planks, grain="X")

    # Dusty old glass, not clear_glass: the panes face the room's sconce, whose highlight on smooth glass bloomed.
    kit.join("window_glass", [kit.box("glass", size, centre, bevel=0, mat="dusty_glass") for size, centre in (g_up, g_lo)])
    kit.decal("dawn_glow_pane", (2 * OPEN_X + 0.02, z1 - z0 + 0.02), (0, GLOW_Y, (z0 + z1) / 2), (0, -1, 0),
              "dawn_glow")

    # One body box: the window is examined as a whole.
    top = cz + c
    bottom = z0 - sh - ah
    kit.col("body", (sw, sd, top - bottom), (0, BACK_Y - sd / 2, (top + bottom) / 2))


def render():
    mid = kit.Vector((0.0, -0.05, 0.0))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("oblique", mid + kit.Vector((-0.9, -0.6, 0.2)), mid, 40),
                                 ("stool", kit.Vector((0.5, -0.7, -0.3)), kit.Vector((0.25, -0.06, -0.45)), 45)))
