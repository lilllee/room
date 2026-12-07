"""Workbench (P2): the clockmaker's walnut bench on the south wall, with the locked drawer and a tool board above.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh workbench build check export render

Blender frame: origin on the floor at the wall, front faces -Y.

What the game drives (README, props.json):
    Drawer   opened with the small key; RoomBuilder slides it 0.32 m out (-Y). Open-top box: the magnifier and
             note2 lie on its floor (props.json anchors, z 0.745 with the drawer closed); its COL boxes wrap the
             front, sides, back and floor only. Nothing stands in front of it; at full travel its back is at
             y -0.57, so 0.145 m of it still rides on the runners (they end at the apron's inner face, -0.7155).
    Anchors  the desk lamp, music box, note3 and pocket watch stand on the top: flat at exactly 0.93 m, no raised
             edges anywhere on it.

Construction: thick walnut top, dark walnut legs, aprons and low stretchers, drawer runners, the drawer (walnut
front with two turned brass knobs and a brass escutcheon, walnut box), and a board of vertical planks on the wall
with a shelf of parts boxes, two tool racks (screwdrivers, files), and on brass pegs a cross-peen hammer, a pair of
pliers and a piercing saw. Bevels 1.5-3 mm on wood. The tools are bright forged `steel` (worn bright where held),
so they read on the dark board; the lock's keyhole stays blackened `iron`.
"""
import math

import bmesh

import kit

ID = "workbench"

TOP_Z, TOP_T = 0.93, 0.05
TOP_X, TOP_BACK, TOP_FRONT = 1.0, -0.022, -0.765
LEG, LEG_X, LEG_Y = 0.075, 0.9225, (-0.06, -0.70)
APRON_Z = (0.71, TOP_Z - TOP_T)
APRON_T = 0.022
FRONT = LEG_Y[1] - LEG / 2                  # -0.7375, front face of legs, aprons and the drawer
DRAWER_X, DRAWER_PIVOT = (0.12, 0.78), (0.45, -0.5, 0.8)
FLOOR_Z = 0.745                             # props.json anchors: magnifier, note2 rest here
DRAWER_BACK = -0.25
BOARD = (0.95, 1.9, 0.022)                  # half width, top, thickness of the wall board


def drawer():
    x0, x1 = DRAWER_X
    yf, yi = FRONT, FRONT + APRON_T          # front face, inner face of the drawer front
    side_t, z_top = 0.012, 0.86
    pieces = [kit.plank("drawer_front", x1 - x0 - 0.004, 0.145, APRON_T, ((x0 + x1) / 2, (yf + yi) / 2, 0.8045),
                        axis="X", normal="Y", bevel=0.002)]
    for sx, xs in ((-1, x0 + 0.01 + side_t / 2), (1, x1 - 0.01 - side_t / 2)):
        pieces.append(kit.plank("drawer_side", yi - DRAWER_BACK, z_top - 0.731, side_t,
                                (xs, (yi + DRAWER_BACK) / 2, (0.731 + z_top) / 2), axis="Y", normal="X"))
    ix0, ix1 = x0 + 0.01 + side_t, x1 - 0.01 - side_t
    pieces.append(kit.plank("drawer_back", ix1 - ix0, 0.095, side_t, ((ix0 + ix1) / 2, DRAWER_BACK - side_t / 2,
                                                                       FLOOR_Z + 0.0475), axis="X", normal="Y"))
    pieces.append(kit.plank("drawer_bottom", yi - DRAWER_BACK + side_t, ix1 - ix0, 0.008,
                            ((ix0 + ix1) / 2, (yi + DRAWER_BACK - side_t) / 2, FLOOR_Z - 0.004), axis="Y", normal="Z"))
    knob = [(0.0, 0.0), (0.011, 0.0), (0.011, -0.002), (0.006, -0.006), (0.0055, -0.012), (0.012, -0.019),
            (0.0135, -0.024), (0.011, -0.028), (0.0, -0.029)]
    for dx in (-0.18, 0.18):
        pieces.append(kit.lathe("drawer_knob", knob, (DRAWER_PIVOT[0] + dx, yf, 0.80), axis="Y", segments=24,
                                mat="brass"))
    esc = (DRAWER_PIVOT[0], yf, 0.836)
    pieces.append(kit.cyl("escutcheon", 0.014, 0.0015, (esc[0], yf - 0.00075, esc[2]), axis="Y", segments=32,
                          bevel=0.0004, mat="brass"))
    pieces.append(kit.cyl("keyhole", 0.0026, 0.0003, (esc[0], yf - 0.00165, esc[2] + 0.002), axis="Y", segments=16,
                          bevel=0, mat="iron"))
    pieces.append(kit.box("keyhole_slot", (0.0022, 0.0003, 0.007), (esc[0], yf - 0.00165, esc[2] - 0.0025), bevel=0,
                          mat="iron"))
    kit.part("Drawer", [kit.join("drawer_box", pieces)], DRAWER_PIVOT)

    kit.col("drawer_front", (x1 - x0, yi - (yf - 0.029), 0.146), ((x0 + x1) / 2, (yi + yf - 0.029) / 2, 0.8045),
            parent="Drawer")
    kit.col("drawer_floor", (ix1 - ix0, yi - DRAWER_BACK, 0.008), ((ix0 + ix1) / 2, (yi + DRAWER_BACK) / 2,
                                                                   FLOOR_Z - 0.004), parent="Drawer")
    for k, xs in enumerate((x0 + 0.01 + side_t / 2, x1 - 0.01 - side_t / 2)):
        kit.col(f"drawer_side{k}", (side_t, yi - DRAWER_BACK, z_top - 0.731), (xs, (yi + DRAWER_BACK) / 2,
                                                                              (0.731 + z_top) / 2), parent="Drawer")
    kit.col("drawer_back", (ix1 - ix0, side_t, 0.095), ((ix0 + ix1) / 2, DRAWER_BACK - side_t / 2, FLOOR_Z + 0.0475),
            parent="Drawer")


def rack(x0, x1, z, tools):
    """A slotted walnut batten with tools dropped through it: (x, handle profile, blade (w, d, length))."""
    out = [kit.box("rack", (x1 - x0, 0.058, 0.02), ((x0 + x1) / 2, TOP_BACK - 0.029, z - 0.01), bevel=0.0015)]
    for x in (x0 + 0.015, x1 - 0.015):
        out.append(kit.box("rack_bracket", (0.018, 0.045, 0.05), (x, TOP_BACK - 0.0225, z - 0.045), bevel=0.0015,
                           mat="dark_walnut"))
    for x, handle, (bw, bd, bl) in tools:
        out.append(kit.cyl("ferrule", 0.0065, 0.01, (x, TOP_BACK - 0.03, z + 0.005), segments=16, bevel=0.0004,
                           mat="brass"))
        out.append(kit.lathe("tool_handle", handle, (x, TOP_BACK - 0.03, z + 0.01), segments=16))
        out.append(kit.box("tool_blade", (bw, bd, bl), (x, TOP_BACK - 0.03, z + 0.005 - bl / 2), bevel=0.0004,
                           segments=1, mat="steel"))
    return out


def plate(name, outline, y0, y1, mat, bevel=0.0003):
    """A flat part: the closed (x, z) outline between y0 and y1."""
    bm = bmesh.new()
    front = [bm.verts.new((x, y0, z)) for x, z in outline]
    back = [bm.verts.new((x, y1, z)) for x, z in outline]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for k in range(len(outline)):
        n = (k + 1) % len(outline)
        bm.faces.new((front[k], back[k], back[n], front[n]))
    kit.bevel_hard_edges(bm, bevel, segments=1)
    cx = sum(x for x, _ in outline) / len(outline)
    cz = sum(z for _, z in outline) / len(outline)
    return kit.from_bmesh(name, bm, mat=mat, origin=(cx, (y0 + y1) / 2, cz))


def strip(points):
    """Outline of a bar along [(x, z, half width)]: left edge up, right edge back down."""
    left, right = [], []
    for i, (x, z, w) in enumerate(points):
        a, b = points[max(i - 1, 0)], points[min(i + 1, len(points) - 1)]
        tx, tz = b[0] - a[0], b[1] - a[1]
        ln = math.hypot(tx, tz)
        nx, nz = -tz / ln, tx / ln
        left.append((x + nx * w, z + nz * w))
        right.append((x - nx * w, z - nz * w))
    return left + right[::-1]


def peg(x, z, r=0.006):
    return kit.cyl("peg", r, 0.05, (x, TOP_BACK - 0.025, z), axis="Y", segments=16, bevel=0.0005, mat="brass")


HAMMER_EYE = (0.0, TOP_BACK - 0.03, 1.468)
HAMMER_HEAD = [(0.011, -0.053), (0.014, -0.050), (0.014, -0.036), (0.011, -0.030), (0.011, -0.013), (0.013, -0.009),
               (0.013, 0.010), (0.011, 0.016), (0.009, 0.030), (0.0045, 0.045), (0.0015, 0.050)]   # face down, peen up
HAMMER_HANDLE = [(0.0, 0.0), (0.0085, 0.0), (0.0088, -0.03), (0.0072, -0.065), (0.0076, -0.13), (0.0098, -0.22),
                 (0.0112, -0.28), (0.0108, -0.30), (0.006, -0.312), (0.0, -0.313)]    # (r, x from the head's end)


def hammer():
    """Cross-peen hammer lying on two pegs: steel head (flat face below, peen above), tapered walnut handle through
    the eye, its end 0.5 mm proud with a steel wedge."""
    x, y, z = HAMMER_EYE
    head = HAMMER_HEAD + [(-hx, hz) for hx, hz in reversed(HAMMER_HEAD)]
    end = x + 0.0145
    out = [plate("hammer_head", [(x + hx, z + hz) for hx, hz in head], y + 0.012, y - 0.012, "steel", bevel=0.0006),
           kit.lathe("hammer_handle", HAMMER_HANDLE, (end, y, z), axis="X", segments=16),
           kit.box("hammer_wedge", (0.0003, 0.0022, 0.013), (end + 0.00015, y, z), bevel=0, mat="steel")]
    for px in (-0.20, -0.06):
        h = px - end
        r = next(r0 + (r1 - r0) * (h - h0) / (h1 - h0) for (r0, h0), (r1, h1) in zip(HAMMER_HANDLE, HAMMER_HANDLE[1:])
                 if h1 <= h <= h0)
        out.append(peg(px, z - r - 0.006))
    return out


PLIERS_PIVOT = (0.33, 1.42)
PLIERS_HALF = [(0.0015, -0.052, 0.0025), (0.001, -0.035, 0.004), (0.0, -0.012, 0.006), (0.0, 0.0, 0.0085),
               (-0.004, 0.012, 0.006), (-0.012, 0.04, 0.0048), (-0.021, 0.075, 0.0045), (-0.027, 0.105, 0.0042),
               (-0.028, 0.112, 0.003)]          # jaw tip to handle end about the pivot


def pliers():
    """Pliers hung jaws down, the peg in the crotch of the handles: two steel halves riveted at the pivot."""
    px, pz = PLIERS_PIVOT
    out = []
    for k, sx in enumerate((1, -1)):
        pts = [(px + sx * x, pz + z, w) for x, z, w in PLIERS_HALF]
        y0 = TOP_BACK - 0.018 - 0.0035 * k
        out.append(plate("pliers_half", strip(pts), y0, y0 - 0.0035, "steel"))
    out.append(kit.cyl("pliers_rivet", 0.0035, 0.008, (px, TOP_BACK - 0.0255, pz), axis="Y", segments=12,
                       bevel=0.0004, mat="brass"))
    out.append(peg(px, pz + 0.035, r=0.0055))
    return out


SAW_AT = (0.66, TOP_BACK - 0.03, 1.30)          # x of the blade, y, z of the handle's top
SAW_HANDLE = [(0.0, 0.0), (0.0065, 0.0), (0.0085, -0.012), (0.011, -0.045), (0.0115, -0.075), (0.0095, -0.095),
              (0.0, -0.10)]


def piercing_saw():
    """A clockmaker's piercing saw hung by its frame: square steel frame, blade between two clamps, walnut handle."""
    x, y, z = SAW_AT
    sq = [(-0.003, -0.003), (0.003, -0.003), (0.003, 0.003), (-0.003, 0.003)]
    out = [kit.moulding(sq, [(x, y, z + 0.20), (x + 0.085, y, z + 0.20), (x + 0.085, y, z + 0.035), (x, y, z + 0.035)],
                        name="saw_frame", mat="steel", up=(0, -1, 0)),
           kit.box("saw_blade", (0.0012, 0.0005, 0.15), (x, y, z + 0.1175), bevel=0, mat="steel"),
           kit.cyl("saw_ferrule", 0.006, 0.012, (x, y, z + 0.026), segments=16, bevel=0.0004, mat="brass"),
           kit.lathe("saw_handle", SAW_HANDLE, (x, y, z + 0.020), segments=16)]
    for cz in (z + 0.039, z + 0.196):
        out.append(kit.box("saw_clamp", (0.012, 0.01, 0.014), (x, y, cz), bevel=0.0005, segments=1, mat="steel"))
        out.append(kit.cyl("saw_screw", 0.004, 0.005, (x, y - 0.0075, cz), axis="Y", segments=12, bevel=0.0004,
                           mat="brass"))
    out.append(peg(x + 0.045, z + 0.197 - 0.006))
    return out


def build():
    kit.root(ID)
    body = [kit.box("top", (2 * TOP_X, TOP_BACK - TOP_FRONT, TOP_T), (0, (TOP_BACK + TOP_FRONT) / 2, TOP_Z - TOP_T / 2),
                    bevel=0.003)]
    for x in (-LEG_X, LEG_X):
        for y in LEG_Y:
            body.append(kit.plank("leg", APRON_Z[1], LEG, LEG, (x, y, APRON_Z[1] / 2), axis="Z", normal="Y",
                                  bevel=0.003, mat="dark_walnut"))
    inner = LEG_X - LEG / 2
    za, zb = APRON_Z
    yc = FRONT + APRON_T / 2
    x0, x1 = DRAWER_X
    for name, a, b, z0 in (("apron_left", -inner, x0, za), ("apron_right", x1, inner, za)):
        body.append(kit.plank(name, b - a, zb - z0, APRON_T, ((a + b) / 2, yc, (z0 + zb) / 2), axis="X", normal="Y",
                              mat="dark_walnut"))
    body.append(kit.plank("drawer_rail", x1 - x0, 0.02, APRON_T, ((x0 + x1) / 2, yc, za + 0.01), axis="X", normal="Y",
                          mat="dark_walnut"))
    body.append(kit.plank("apron_back", 2 * inner, zb - 0.73, APRON_T, (0, LEG_Y[0], (0.73 + zb) / 2), axis="X",
                          normal="Y", mat="dark_walnut"))
    side_len = (LEG_Y[0] - LEG / 2) - (LEG_Y[1] + LEG / 2)
    for x in (-LEG_X, LEG_X):
        body.append(kit.plank("apron_side", side_len, zb - 0.73, APRON_T, (x, sum(LEG_Y) / 2, (0.73 + zb) / 2),
                              axis="Y", normal="X", mat="dark_walnut"))
        body.append(kit.plank("stretcher_side", side_len, 0.05, 0.03, (x, sum(LEG_Y) / 2, 0.125), axis="Y",
                              normal="X", mat="dark_walnut"))
    body.append(kit.plank("stretcher_back", 2 * inner, 0.05, 0.03, (0, LEG_Y[0], 0.125), axis="X", normal="Y",
                          mat="dark_walnut"))
    run_back = LEG_Y[0] + APRON_T / 2
    for xr in (x0 + 0.016, x1 - 0.016):
        body.append(kit.plank("runner", (FRONT + APRON_T) - run_back, 0.032, 0.02,
                              (xr, (FRONT + APRON_T + run_back) / 2, za + 0.01), axis="Y", normal="Z", bevel=0.001,
                              mat="dark_walnut"))

    # Wall board: vertical planks behind the top, a shelf of parts boxes, racks, a hammer on pegs.
    hw, top, bt = BOARD
    n = 8
    for i in range(n):
        w = 2 * hw / n
        body.append(kit.plank("board_plank", top - APRON_Z[1], w, bt, (-hw + w * (i + 0.5), -bt / 2,
                                                                        (top + APRON_Z[1]) / 2),
                              axis="Z", normal="Y", bevel=0.003, mat="dark_walnut"))   # V-grooved seams
    shelf_z = 1.74
    body.append(kit.plank("shelf", 1.5, 0.14, 0.022, (0, TOP_BACK - 0.07, shelf_z + 0.011), axis="X", normal="Z"))
    for x in (-0.68, 0.0, 0.68):
        body.append(kit.box("shelf_bracket", (0.022, 0.11, 0.09), (x, TOP_BACK - 0.055, shelf_z - 0.045),
                            bevel=0.0015, mat="dark_walnut"))
    for x, (w, d, h) in ((-0.52, (0.20, 0.12, 0.085)), (-0.29, (0.16, 0.11, 0.07)), (0.36, (0.24, 0.12, 0.10))):
        z = shelf_z + 0.022
        body.append(kit.box("parts_box", (w, d, h), (x, TOP_BACK - 0.065, z + h / 2), bevel=0.0015))
        body.append(kit.box("box_label", (0.05, 0.0008, 0.022), (x, TOP_BACK - 0.065 - d / 2 - 0.0004, z + h / 2),
                            bevel=0.0003, segments=1, mat="brass"))
    driver = [(0.0, 0.0), (0.006, 0.0), (0.009, 0.006), (0.011, 0.02), (0.011, 0.07), (0.009, 0.082), (0.0, 0.088)]
    file_handle = [(0.0, 0.0), (0.007, 0.0), (0.01, 0.01), (0.012, 0.05), (0.0115, 0.09), (0.008, 0.104),
                   (0.0, 0.108)]
    body += rack(-0.82, -0.38, 1.22, [(-0.79 + 0.07 * i, driver, (0.005 - 0.0005 * (i % 2), 0.005, 0.10 + 0.02 * (i % 3)))
                                      for i in range(6)])
    body += rack(0.12, 0.52, 1.22, [(0.16 + 0.1 * i, file_handle, (0.016 - 0.002 * i, 0.004, 0.17 - 0.015 * i))
                                    for i in range(4)])
    body += hammer() + pliers() + piercing_saw()
    kit.join("bench", body)

    drawer()

    # Body boxes: clear of the drawer's opening and of every anchored item.
    kit.col("top", (2 * TOP_X, TOP_BACK - TOP_FRONT, TOP_T), (0, (TOP_BACK + TOP_FRONT) / 2, TOP_Z - TOP_T / 2))
    kit.col("board", (2 * hw, bt, top - APRON_Z[1]), (0, -bt / 2, (top + APRON_Z[1]) / 2))
    kit.col("tools", (2 * hw, 0.13, top - 1.05), (0, -bt - 0.065, (top + 1.05) / 2))
    for i, x in enumerate((-LEG_X, LEG_X)):
        for j, y in enumerate(LEG_Y):
            kit.col(f"leg{i}{j}", (LEG, LEG, APRON_Z[1]), (x, y, APRON_Z[1] / 2))
    for name, a, b, z0 in (("apron_left", -inner, x0, za), ("apron_right", x1, inner, za),
                           ("drawer_rail", x0, x1, za)):
        z1 = za + 0.02 if name == "drawer_rail" else zb
        kit.col(name, (b - a, APRON_T, z1 - z0), ((a + b) / 2, yc, (z0 + z1) / 2))


def render():
    import bpy
    import os
    desk = kit.Vector((0.2, -0.45, 0.93))
    paths = kit.render(ID, shots=("front", "three_quarter",
                                  ("top", desk + kit.Vector((0.0, -1.1, 0.9)), desk, 35),
                                  ("tools", kit.Vector((0.2, -2.0, 1.55)), kit.Vector((-0.1, 0.0, 1.45)), 35),
                                  ("hanging", kit.Vector((0.25, -0.85, 1.6)), kit.Vector((0.2, -0.03, 1.42)), 40),
                                  ("under", kit.Vector((0.9, -1.6, 0.3)), kit.Vector((0.3, -0.4, 0.45)), 35)))
    bpy.data.objects["Drawer"].location.y -= 0.32
    bpy.context.view_layer.update()
    paths += kit.render(ID, shots=[("drawer_open", kit.Vector((0.9, -1.5, 1.4)), kit.Vector((0.45, -0.75, 0.78)), 40)],
                        out_dir=os.path.join(kit.OUT_DIR, ID, "open"))
    return paths
