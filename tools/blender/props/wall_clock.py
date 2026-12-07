"""Wall clock (P4): a walnut wall regulator on the north wall. The pendulum trunk hides the crank.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh wall_clock build check export render

Blender frame (kit docstring): metres, Z up, the front faces -Y, origin on the floor at the wall; the case hangs
with its back on the wall (y = 0) and its bottom at 0.95 m.

What the game drives (Assets/Game/Art/README.md, props.json):
    HourHand, MinuteHand  pivots on the dial centre, resting at 12 (+Z); DialPuzzle turns them about the dial axis
                          and starts them at 7:40. As on a real clock the minute blade rides in front of the hour
                          blade (each part's pivot stays on props.json; only the blade depths sit inside the parts).
                          The hour's collider still sits in front of the minute's, so the short hand stays clickable.
    PendulumDoor          the glazed trunk door, hinged on the left (pivot on the hinge knuckles); swings 105 deg
                          out when the clock is set, showing the crank (props.json anchor) standing in its post.

Construction, bottom up: moulded base, trunk (sides, dark back board, pendulum, brass crank post on the floor)
closed by the glazed door, waist moulding, hood with a front board pierced for the dial (clock_face decal on the
hood's face behind it), a brass bezel, iron spade hands, a cove cornice. Bevels 1.5-3 mm on wood, 0.3-0.5 mm
on brass and iron.
"""
import math

import bmesh
from mathutils import Vector

import kit

ID = "wall_clock"

# ---------- dimensions (metres, Blender frame) ----------
BOTTOM, TOP = 0.95, 2.31
BASE = (0.60, 0.25, 0.05, 0.56, 0.236, 0.04)    # plinth w, d, h; step w, d, h
FLOOR_Z = BOTTOM + BASE[2] + BASE[5]             # 1.04, the trunk floor
TRUNK_W, SIDE_T, BACK_T = 0.54, 0.018, 0.012
TRUNK_FRONT = -0.225
WAIST_Z = (1.63, 1.655, 1.67)
HOOD = (0.62, 1.67, 2.26)                       # width, bottom, top
HOOD_FACE = -0.2275                             # the hood block's front (the dial's ground)
BOARD_FRONT = -0.2395                           # front of the pierced board
DIAL = Vector((0.0, HOOD_FACE, 1.97))           # dial centre on the hood face (pivot axis)
DIAL_SIZE, HOLE_R = 0.49, 0.244
BEZEL = (HOLE_R, 0.262)
CORNICE_REACH, CORNICE_H, CORNICE_TOP_T = 0.035, 0.038, 0.012
HOUR_PIVOT = Vector((0.0, -0.248, 1.97))        # props.json HourHand / MinuteHand pivots
MINUTE_PIVOT = Vector((0.0, -0.242, 1.97))
HOUR_Y, MINUTE_Y, HAND_T = -0.2425, -0.2455, 0.0012   # back face of each blade: hour behind, minute in front
COLLET_T = MINUTE_Y - (HOUR_Y - HAND_T)               # the hour collet fills the gap up to the minute blade
HOUR_COL_BACK, MINUTE_COL_FRONT = HOUR_Y, -0.2472     # the boxes stop short of the other hand's props.json centre
DOOR = (TRUNK_W, 1.045, 1.625, -0.225, -0.247)  # width, z0, z1, back y, front y
DOOR_PIVOT = Vector((-0.27, -0.235, 0.0))       # props.json PendulumDoor
DOOR_STILE, DOOR_RAIL, DOOR_CHAMFER = 0.05, 0.06, 0.006
KNOB_AT = Vector((0.245, DOOR[4], 1.335))
CRANK_AT = Vector((0.06, -0.14, 1.08))          # props.json anchor; the crank stands shaft-down in its post
CRANK_COLLAR_Z = CRANK_AT.z - 0.0038            # underside of the crank's collar (crank item: collar at x -3.8 mm)
PENDULUM = Vector((0.0, -0.10, 1.25))           # bob centre
BOB_R = 0.062

# Hand outlines (x, r) from the pivot, right half bottom to top; mirrored for the left. Spade hour, slim minute.
HOUR_OUTLINE = [(0.0045, -0.033), (0.0028, -0.012), "boss", (0.0022, 0.030), (0.0018, 0.072), (0.0062, 0.081),
                (0.0105, 0.092), (0.0110, 0.100), (0.0078, 0.110), (0.0030, 0.121), (0.0, 0.135)]
MINUTE_OUTLINE = [(0.0035, -0.046), (0.0022, -0.012), "boss", (0.0018, 0.020), (0.0012, 0.168), (0.0046, 0.177),
                  (0.0050, 0.184), (0.0026, 0.193), (0.0, 0.208)]
HOUR_BOSS, MINUTE_BOSS = 0.0085, 0.0068


# ---------- own geometry ----------

def holed_board(name, x0, x1, z0, z1, centre, r, y_front, y_back, mat, segments=96):
    """A board x0..x1 by z0..z1 between y_front and y_back pierced by a round hole of radius r at centre (x, z)."""
    bm = bmesh.new()
    cx, cz = centre
    corners = [(x1, z1), (x0, z1), (x0, z0), (x1, z0)]
    corner_angles = [math.atan2(z - cz, x - cx) % math.tau for x, z in corners]

    def square_point(a):
        dx, dz = math.cos(a), math.sin(a)
        t = min((x1 - cx) / dx if dx > 1e-9 else (x0 - cx) / dx if dx < -1e-9 else 1e9,
                (z1 - cz) / dz if dz > 1e-9 else (z0 - cz) / dz if dz < -1e-9 else 1e9)
        return cx + dx * t, cz + dz * t

    def layer(y):
        ring = [bm.verts.new((cx + r * math.cos(math.tau * k / segments), y, cz + r * math.sin(math.tau * k / segments)))
                for k in range(segments)]
        outer, corner_at = [], {}
        for k in range(segments):
            a0, a1 = math.tau * k / segments, math.tau * (k + 1) / segments
            sx, sz = square_point(a0)
            outer.append(bm.verts.new((sx, y, sz)))
            corner_at[k] = [bm.verts.new((corners[i][0], y, corners[i][1])) for i, ca in enumerate(corner_angles)
                            if a0 < ca < a1]
        return ring, outer, corner_at

    front, back = layer(y_front), layer(y_back)
    for (ring, outer, corner_at), flip in ((front, False), (back, True)):
        for k in range(segments):
            n = (k + 1) % segments
            face = [ring[k], ring[n], outer[n]] + list(reversed(corner_at[k])) + [outer[k]]
            bm.faces.new(list(reversed(face)) if flip else face)
    for k in range(segments):
        n = (k + 1) % segments
        bm.faces.new((front[0][k], back[0][k], back[0][n], front[0][n]))           # the hole's wall
        f_chain = [front[1][k]] + front[2][k] + [front[1][n]]
        b_chain = [back[1][k]] + back[2][k] + [back[1][n]]
        for i in range(len(f_chain) - 1):                                           # the board's edges
            bm.faces.new((f_chain[i], f_chain[i + 1], b_chain[i + 1], b_chain[i]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-6)
    kit.bevel_hard_edges(bm, 0.0015)
    return kit.from_bmesh(name, bm, mat=mat, origin=(cx, (y_front + y_back) / 2, cz))


def hand(name, outline, boss_r, y_back, pivot_x, pivot_z):
    """A flat hand: the outline (with the round boss spliced in at "boss") mirrored, as a 1.2 mm iron plate."""
    right = []
    for p in outline:
        if p == "boss":
            lo = -math.acos(min(1.0, right[-1][0] / boss_r))
            hi = math.acos(min(1.0, outline[outline.index("boss") + 1][0] / boss_r))
            right += [(boss_r * math.cos(a), boss_r * math.sin(a)) for a in
                      (lo + (hi - lo) * i / 10 for i in range(11))]
        else:
            right.append(p)
    pts = right + [(-x, r) for x, r in reversed(right) if x > 0]
    bm = bmesh.new()
    front = [bm.verts.new((pivot_x + x, y_back - HAND_T, pivot_z + r)) for x, r in pts]
    back = [bm.verts.new((pivot_x + x, y_back, pivot_z + r)) for x, r in pts]
    bm.faces.new(front)
    bm.faces.new(list(reversed(back)))
    for k in range(len(pts)):
        n = (k + 1) % len(pts)
        bm.faces.new((front[k], back[k], back[n], front[n]))
    kit.bevel_hard_edges(bm, 0.0002, segments=1)
    return kit.from_bmesh(name, bm, mat="iron", origin=(pivot_x, y_back, pivot_z))


def door_frame():
    """The door's walnut frame: a mitred ring with a 6 mm chamfer round the glass opening."""
    w, z0, z1, yb, yf = DOOR
    cx, cz, h = 0.0, (z0 + z1) / 2, z1 - z0
    iw, ih = w - 2 * DOOR_STILE, h - 2 * DOOR_RAIL
    bm = bmesh.new()
    of, cf = kit.rect(bm, w, h, yf, cz, cx), kit.rect(bm, iw + 2 * DOOR_CHAMFER, ih + 2 * DOOR_CHAMFER, yf, cz, cx)
    ic, ib = kit.rect(bm, iw, ih, yf + DOOR_CHAMFER, cz, cx), kit.rect(bm, iw, ih, yb, cz, cx)
    ob = kit.rect(bm, w, h, yb, cz, cx)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((of[k], of[n], cf[n], cf[k]))
        bm.faces.new((cf[k], cf[n], ic[n], ic[k]))
        bm.faces.new((ic[k], ic[n], ib[n], ib[k]))
        bm.faces.new((ob[k], ib[k], ib[n], ob[n]))
        bm.faces.new((of[k], ob[k], ob[n], of[n]))
    kit.bevel_hard_edges(bm, 0.0015)
    return kit.from_bmesh("door_frame", bm, mat="walnut", origin=(cx, (yf + yb) / 2, cz))


def cornice():
    """Cove moulding round the hood's sides and front, capped by a dark walnut board."""
    c = 0.031
    cove = [(0.0, 0.0), (0.004, 0.0)] + [(0.035 - c * math.cos(a), c * math.sin(a)) for a in
                                         (math.radians(15 * i) for i in range(1, 7))] + \
        [(CORNICE_REACH, CORNICE_H), (0.0, CORNICE_H)]
    hx, z = HOOD[0] / 2, HOOD[2]
    pieces = [kit.moulding(cove, [(-hx, 0.0, z), (-hx, BOARD_FRONT, z), (hx, BOARD_FRONT, z), (hx, 0.0, z)],
                           name="cornice_cove", mat="dark_walnut")]
    top = (HOOD[0] + 2 * CORNICE_REACH + 0.01, -BOARD_FRONT + CORNICE_REACH + 0.0055, CORNICE_TOP_T)
    pieces.append(kit.box("cornice_top", top, (0, -top[1] / 2, z + CORNICE_H + top[2] / 2), bevel=0.003,
                          mat="dark_walnut"))
    return pieces


# ---------- the prop ----------

def build():
    kit.root(ID)
    pw, pd, ph, sw, sd, sh = BASE
    body = [kit.box("plinth", (pw, pd, ph), (0, -pd / 2, BOTTOM + ph / 2), bevel=0.003, mat="dark_walnut"),
            kit.box("plinth_step", (sw, sd, sh), (0, -sd / 2, BOTTOM + ph + sh / 2), bevel=0.002)]

    # Trunk: sides, dark back board (the pendulum's ground), waist moulding.
    trunk_h = WAIST_Z[0] - FLOOR_Z
    side_d = -TRUNK_FRONT - BACK_T
    for sx in (-1, 1):
        body.append(kit.plank("trunk_side", trunk_h, side_d, SIDE_T,
                              (sx * (TRUNK_W / 2 - SIDE_T / 2), -BACK_T - side_d / 2, FLOOR_Z + trunk_h / 2),
                              axis="Z", normal="X"))
    body.append(kit.plank("trunk_back", trunk_h, TRUNK_W, BACK_T, (0, -BACK_T / 2, FLOOR_Z + trunk_h / 2),
                          axis="Z", normal="Y", mat="dark_walnut"))
    body.append(kit.box("waist", (0.58, 0.245, WAIST_Z[1] - WAIST_Z[0]),
                        (0, -0.1225, (WAIST_Z[0] + WAIST_Z[1]) / 2), bevel=0.002, mat="dark_walnut"))
    body.append(kit.box("waist_cap", (0.63, 0.25, WAIST_Z[2] - WAIST_Z[1]),
                        (0, -0.125, (WAIST_Z[1] + WAIST_Z[2]) / 2), bevel=0.002, mat="dark_walnut"))

    # Hood: block (its face is the dial's ground), pierced front board, brass bezel, cornice.
    hw, hz0, hz1 = HOOD
    body.append(kit.box("hood", (hw, -HOOD_FACE, hz1 - hz0), (0, HOOD_FACE / 2, (hz0 + hz1) / 2), bevel=0.002))
    body.append(holed_board("hood_board", -hw / 2, hw / 2, hz0, hz1, (DIAL.x, DIAL.z), HOLE_R, BOARD_FRONT,
                            HOOD_FACE, "walnut"))
    r0, r1 = BEZEL
    bezel = [(r0, 0.0), (r1, 0.0), (r1, -0.0025), (r1 - 0.003, -0.0045), (r0 + 0.008, -0.0056), (r0 + 0.002, -0.005),
             (r0, -0.0035), (r0, 0.0)]
    body.append(kit.lathe("bezel", bezel, (DIAL.x, BOARD_FRONT, DIAL.z), axis="Y", segments=96, mat="brass"))
    body.append(kit.cyl("hand_arbor", 0.003, HOOD_FACE - HOUR_Y, (DIAL.x, (HOUR_Y + HOOD_FACE) / 2, DIAL.z),
                        axis="Y", segments=16, bevel=0.0003, mat="brass"))
    body.extend(cornice())

    # Inside the trunk: the pendulum (rod through the lenticular bob, rating nut) and the crank's post.
    rod_bottom = PENDULUM.z - 0.08
    body.append(kit.cyl("pendulum_rod", 0.0035, WAIST_Z[0] - rod_bottom,
                        (PENDULUM.x, PENDULUM.y, (WAIST_Z[0] + rod_bottom) / 2), segments=12, bevel=0.0003,
                        mat="brass"))
    bob = [(0.0, -0.009), (0.035, -0.0066), (0.055, -0.003), (BOB_R, 0.0), (0.055, 0.003), (0.035, 0.0066),
           (0.0, 0.009)]
    body.append(kit.lathe("pendulum_bob", bob, PENDULUM, axis="Y", segments=48, mat="brass"))
    body.append(kit.cyl("rating_nut", 0.006, 0.008, (PENDULUM.x, PENDULUM.y, rod_bottom + 0.006), segments=6,
                        bevel=0.0004, mat="brass"))
    post_h = CRANK_COLLAR_Z - FLOOR_Z
    post = [(0.0, 0.0), (0.012, 0.0), (0.012, 0.003), (0.0085, 0.006), (0.0068, 0.012), (0.0068, post_h - 0.006),
            (0.0085, post_h - 0.003), (0.0085, post_h), (0.0043, post_h), (0.0043, post_h - 0.02), (0.0, post_h - 0.02)]
    body.append(kit.lathe("crank_post", post, (CRANK_AT.x, CRANK_AT.y, FLOOR_Z), segments=24, mat="brass"))

    # Door hinges: knuckles on the hinge axis (the PendulumDoor pivot line).
    for z in (DOOR[1] + 0.09, DOOR[2] - 0.09):
        body.append(kit.cyl("door_hinge", 0.004, 0.05, (DOOR_PIVOT.x, DOOR_PIVOT.y, z), segments=16, bevel=0.0004,
                            mat="brass"))
    kit.join("case", body)

    kit.decal("dial", (DIAL_SIZE, DIAL_SIZE), DIAL + Vector((0, -0.0003, 0)), (0, -1, 0), "clock_face")

    # Hands: the hour blade with its collet behind, the minute blade in front with the brass nut.
    hour = [hand("hour_blade", HOUR_OUTLINE, HOUR_BOSS, HOUR_Y, DIAL.x, DIAL.z),
            kit.cyl("hour_collet", 0.0052, COLLET_T, (DIAL.x, HOUR_Y - HAND_T - COLLET_T / 2, DIAL.z), axis="Y",
                    segments=16, bevel=0.0003, mat="brass")]
    kit.part("HourHand", [kit.join("hour_mesh", hour)], HOUR_PIVOT)
    nut = [(0.0, 0.0), (0.0045, 0.0), (0.0045, -0.001), (0.0035, -0.002), (0.0018, -0.0026), (0.0, -0.0028)]
    minute = [hand("minute_blade", MINUTE_OUTLINE, MINUTE_BOSS, MINUTE_Y, DIAL.x, DIAL.z),
              kit.lathe("minute_nut", nut, (DIAL.x, MINUTE_Y - HAND_T, DIAL.z), axis="Y", segments=16, mat="brass")]
    kit.part("MinuteHand", [kit.join("minute_mesh", minute)], MINUTE_PIVOT)

    # Pendulum door: frame, brass knob, glass on its own object.
    w, z0, z1, yb, yf = DOOR
    knob = [(0.0, 0.0), (0.007, 0.0), (0.007, -0.003), (0.004, -0.006), (0.0038, -0.010), (0.008, -0.014),
            (0.0095, -0.018), (0.008, -0.022), (0.0, -0.0235)]
    frame = kit.join("door_mesh", [door_frame(), kit.lathe("door_knob", knob, KNOB_AT, axis="Y", segments=20,
                                                           mat="brass")])
    iw, ih = w - 2 * DOOR_STILE, (z1 - z0) - 2 * DOOR_RAIL
    glass = kit.box("door_glass", (iw + 0.004, 0.003, ih + 0.004), (0, (yf + yb) / 2, (z0 + z1) / 2), bevel=0,
                    mat="clear_glass")
    kit.part("PendulumDoor", [frame, glass], DOOR_PIVOT)

    # Colliders. Hands: generous boxes; the hour's reaches furthest out so a click on the short hand finds it
    # first, the minute's runs from the dial through its blade. Each holds its own centre and not the other's.
    hour_front, minute_back = -0.256, -0.229
    kit.col("HourHand", (0.044, HOUR_COL_BACK - hour_front, 0.185),
            (0, (HOUR_COL_BACK + hour_front) / 2, DIAL.z + 0.0525), parent="HourHand")
    kit.col("MinuteHand", (0.032, minute_back - MINUTE_COL_FRONT, 0.26),
            (0, (MINUTE_COL_FRONT + minute_back) / 2, DIAL.z + 0.08), parent="MinuteHand")
    knob_front = KNOB_AT.y + knob[-1][1]          # the knob tip
    kit.col("PendulumDoor", (w, yb - knob_front, z1 - z0), (0, (yb + knob_front) / 2, (z0 + z1) / 2),
            parent="PendulumDoor")
    # Body: around the trunk's opening (back, sides, floor), never over the crank or the hands.
    kit.col("base", (pw, pd, FLOOR_Z - BOTTOM), (0, -pd / 2, (BOTTOM + FLOOR_Z) / 2))
    kit.col("trunk_back", (TRUNK_W, BACK_T, trunk_h), (0, -BACK_T / 2, FLOOR_Z + trunk_h / 2))
    for sx in (-1, 1):
        kit.col(f"trunk_side_{'lr'[sx > 0]}", (SIDE_T, side_d, trunk_h),
                (sx * (TRUNK_W / 2 - SIDE_T / 2), -BACK_T - side_d / 2, FLOOR_Z + trunk_h / 2))
    kit.col("hood", (0.63, -BOARD_FRONT, hz1 - WAIST_Z[0]), (0, BOARD_FRONT / 2, (WAIST_Z[0] + hz1) / 2))
    top_d = -BOARD_FRONT + CORNICE_REACH + 0.0055
    kit.col("cornice", (hw + 2 * CORNICE_REACH + 0.01, top_d, TOP - hz1), (0, -top_d / 2, (hz1 + TOP) / 2))


def _pose(hour=7, minute=40, door=0.0):
    """Hands at hour:minute (clockwise from the front = +Y rotation) and the door open by `door` degrees."""
    import bpy
    o = bpy.data.objects
    o["HourHand"].rotation_euler = (0, math.radians((hour + minute / 60) * 30), 0)
    o["MinuteHand"].rotation_euler = (0, math.radians(minute * 6), 0)
    o["PendulumDoor"].rotation_euler = (0, 0, -math.radians(door))
    bpy.context.view_layer.update()


def render():
    """Runs after export: poses the start time 7:40 (DialPuzzle) for every shot, then opens the door."""
    import os
    _pose()
    dial = DIAL + Vector((0, -0.01, 0))
    shots = ["front", "three_quarter",
             ("dial", dial + Vector((0.12, -0.75, 0.05)), dial, 50),
             ("hands", DIAL + Vector((0.16, -0.36, 0.07)), DIAL + Vector((-0.04, -0.015, -0.03)), 60),
             ("trunk", Vector((0.0, -0.9, 1.3)), Vector((0.0, -0.12, 1.3)), 50),
             ("side", Vector((1.1, -0.75, 1.75)), Vector((0, -0.12, 1.62)), 35),
             ("low", Vector((0.45, -0.85, 0.97)), Vector((0, -0.12, 1.15)), 35)]
    paths = kit.render(ID, shots=shots)
    _pose(door=105)
    out = os.path.join(kit.OUT_DIR, ID, "open")
    paths += kit.render(ID, shots=[("door_open", Vector((0.55, -1.0, 1.45)), Vector((0.0, -0.15, 1.2)), 40)],
                        out_dir=out)
    _pose(0, 0, 0)
    return paths
