"""Room shell (room 1): floor, four walls, ceiling. Board floor, flush-panelled walnut wainscot with fielded panels
under a dado rail, sage striped paper above, a plaster cornice; the doorway for `door` and a window recess for
`window`. Scenery: nothing moves and nothing here is clickable.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh room_shell build check export render

Blender frame (kit docstring): metres, Z up, the room's centre on the floor at the origin; Blender (x, y, z) =
Unity (x, z, y). RoomBuilder places every prop on a wall frame 2.95 m from the centre (props.json room_shell
anchors), and a prop's origin is on the floor at its wall. So the wall plane is at 2.95: wallpaper and the
wainscot's stiles and rails lie on it, panels sit back in it, and only the skirting and the dado rail stand
proud. Openings and scribes are read from the props' own scripts (door.py, window.py, workbench.py, bookshelf.py,
safe.py), never from built files, so the shell comes out the same whatever has been built before it: the doorway
is door.py's jamb outline; the window recess is window.py's lining box (x +-LINING_OUT, from the stool top
OPEN_Z[0] to HEAD_TOP), 2 cm deep so the linings' back centimetre sits in it, the stool's back centimetre housed in
the plaster below. The skirting and the dado rail stop at the bookcase's carcass sides (its plinth is notched
round the skirting), at the door's plinth blocks and architrave (+-ARCH_OUT) and at the safe's plinth and body;
behind the workbench the skirting runs on (the back legs stand 22.5 mm off the wall) and only the deeper dado rail
stops at the legs. Other wall props stop them at their props.json box (none reaches the skirting or the dado). The
wainscot runs start at the door's architrave, and both sides of the door share one bay width. check() places
every built prop (tools/blender/out/<id>/<id>.blend) at its anchor and fails on any crossing of shell and prop
surfaces, except a wall prop housed in the plaster behind its wall plane; props not built yet are tested as their
props.json box. The room's age is one object of `aging` decals (see aging()): thin quads off the wallpaper,
skirting, floor and ceiling, each cut round every prop box and opening that reaches its plane.

Wall frames (RoomBuilder): north +Y yaw 0, east +X yaw 90, south -Y yaw 180, west -X yaw 270; in a frame, local x
runs along the wall (the viewer's right facing it), local y into the wall, z up.
"""
import functools
import importlib.util
import math
import os

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit

ID = "room_shell"

# ---------- dimensions (metres) ----------
IN, OUT = 2.95, 3.10                       # wall plane, outer face
FLOOR_BOTTOM, CEILING, TOP = -0.10, 3.00, 3.10
FRAMES = (("north", (0.0, IN), 0), ("east", (IN, 0.0), 90), ("south", (0.0, -IN), 180), ("west", (-IN, 0.0), 270))
RECESS = 0.012                             # wainscot panels' back plane behind the wall plane
WAIN_TOP = 0.76                            # top of the wainscot frame (the dado rail covers 0.74..0.80)
BOTTOM_RAIL, TOP_RAIL = 0.25, 0.66         # panel openings run between these heights
STILE_W, BAY_W = 0.08, 0.68
PANEL_SMOOTH = 5.0                         # degrees: the 5.7 degree field bevel keeps its crisp edge
PANEL_MARGIN, PANEL_FIELD, PANEL_INSET = 0.008, 0.004, 0.04
SKIRTING = [(0.0, 0.0), (0.022, 0.0), (0.022, 0.148), (0.0205, 0.152), (0.017, 0.155), (0.0165, 0.160),
            (0.0145, 0.168), (0.0105, 0.176), (0.007, 0.181), (0.006, 0.186), (0.004, 0.190), (0.0, 0.190)]
DADO_Z = 0.74
DADO = [(0.0, 0.0), (0.008, 0.0), (0.010, 0.003), (0.016, 0.006), (0.020, 0.010), (0.024, 0.016), (0.027, 0.024),
        (0.028, 0.032), (0.027, 0.040), (0.024, 0.047), (0.018, 0.052), (0.012, 0.055), (0.012, 0.058),
        (0.006, 0.060), (0.0, 0.060)]
CORNICE_H = 0.13
CORNICE = [(0.0, 0.0), (0.006, 0.0), (0.006, 0.012), (0.012, 0.016), (0.014, 0.022), (0.020, 0.030),
           (0.034, 0.046), (0.050, 0.066), (0.066, 0.088), (0.080, 0.104), (0.090, 0.112), (0.100, 0.116),
           (0.110, 0.118), (0.110, 0.124), (0.130, 0.124), (0.130, CORNICE_H), (0.0, CORNICE_H)]
WINDOW_DEPTH = 0.02                        # the window recess behind the wall plane (window.py BACK_Y is 0.01)
# Prop turns on their frame (RoomBuilder eulers), for the composite preview and the box check.
EXTRA_YAW = {"small_key": 30, "desk_lamp": -15, "music_box": -8, "pocket_watch": 20, "note3": -18, "note1": 28}




@functools.lru_cache(maxsize=None)
def ref(pid):
    """Another prop's script, loaded for its dimensions only (nothing is built from it here)."""
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), pid + ".py")
    spec = importlib.util.spec_from_file_location("room_shell_ref_" + pid, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def scribes():
    """Prop-local blocks (x0, x1, z0, z1, gap) that stand `gap` off the wall, from the props' scripts: a moulding
    deeper than the gap stops at the block. Props not listed stop the mouldings at their props.json box."""
    bs, wb, door, safe = ref("bookshelf"), ref("workbench"), ref("door"), ref("safe")
    back_leg_gap = -(wb.LEG_Y[0] + wb.LEG / 2)          # 0.0225: the back legs' back faces off the wall
    legs = [(x - wb.LEG / 2, x + wb.LEG / 2, 0.0, wb.APRON_Z[1], back_leg_gap) for x in (-wb.LEG_X, wb.LEG_X)]
    return {"bookshelf": [(-bs.HALF, bs.HALF, 0.0, bs.TOP_Z + bs.CORNICE_H, 0.0)],
            "workbench": legs + [(-wb.BOARD[0], wb.BOARD[0], wb.APRON_Z[1], wb.BOARD[1], 0.0)],
            # Plinth blocks to the architrave's outer edge, the architrave up the sides and over the head.
            "door": [(-door.ARCH_OUT, door.ARCH_OUT, 0.0, door.ARCH_HEAD + door.ARCH_HALF, 0.0)],
            # The iron plinth (back flush with the wall) and the body above it.
            "safe": [(-safe.PLINTH[0] / 2, safe.PLINTH[0] / 2, 0.0, safe.PLINTH[2], 0.0),
                     (-safe.HALF_W, safe.HALF_W, safe.BODY_Z[0], safe.BODY_Z[1], 0.0)]}


# ---------- frames ----------

def frame(k):
    _, (x, y), yaw = FRAMES[k]
    return Matrix.Translation((x, y, 0.0)) @ Matrix.Rotation(-math.radians(yaw), 4, "Z")


def wall_of(at):
    """The wall frame index a room position (Blender) belongs to: the nearest wall."""
    x, y = at.x, at.y
    if abs(x) >= abs(y):
        return 1 if x > 0 else 3
    return 0 if y > 0 else 2


def anchors():
    return kit.spec(ID)["anchors"]


def prop_box(pid, at, lo=None, hi=None):
    """World AABB of `pid`'s props.json box (or the prop-frame box lo..hi) placed at `at`, turned with its frame
    (and RoomBuilder euler); for wall props the part behind the wall plane is dropped (the wall is flush behind
    them)."""
    s = kit.spec(pid)
    k = wall_of(at)
    if lo is None:
        lo, hi = s["center"] - s["size"] / 2, s["center"] + s["size"] / 2
    lo, hi = Vector(lo), Vector(hi)
    local_at = frame(k).inverted() @ at
    if abs(local_at.y) < 1e-4:          # a wall prop: clip at the wall plane
        hi.y = min(hi.y, 0.0)
    m = placement(pid, at)
    pts = [m @ Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
    return Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)])


def wall_cuts(z0, z1, depth):
    """Per wall, local x ranges where a moulding over heights z0..z1 standing `depth` off the wall meets a wall
    prop: a scribe block it reaches, else the prop's props.json box. Script constants and props.json only (both
    in git), so the cuts do not depend on what has been built."""
    cuts = {k: [] for k in range(4)}
    blocks = scribes()
    for pid, at in anchors().items():
        k = wall_of(at)
        local_at = frame(k).inverted() @ at
        if abs(local_at.y) > 1e-4:
            continue
        # Prop-local heights are measured from the anchor: a window or a sconce hangs at at.z, not on the floor.
        lz0, lz1 = z0 - at.z, z1 - at.z
        if pid in blocks:
            ranges = [(a, b) for a, b, za, zb, gap in blocks[pid] if za < lz1 and zb > lz0 and gap < depth]
        else:
            s = kit.spec(pid)
            lo, hi = s["center"] - s["size"] / 2, s["center"] + s["size"] / 2
            ranges = [(lo.x, hi.x)] if at.z + lo.z < z1 and at.z + hi.z > z0 else []
        cuts[k] += [(local_at.x + a, local_at.x + b) for a, b in ranges]
    return cuts


def wbox(name, k, lo, hi, mat, bevel=0.0, segments=2):
    """A box given in wall k's local frame (walls turn by right angles, so it stays axis-aligned)."""
    m = frame(k)
    pts = [m @ Vector((x, y, z)) for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])]
    a = Vector([min(p[i] for p in pts) for i in range(3)])
    b = Vector([max(p[i] for p in pts) for i in range(3)])
    return kit.box(name, b - a, (a + b) / 2, bevel=bevel, mat=mat, segments=segments)


# ---------- walls ----------

def holes():
    """Per wall: [(x0, x1, z0, z1, depth)] openings in the wall plane (depth None = through the wall): the doorway
    lined by door.py's jamb, the window recess round window.py's linings (stool top to lining head)."""
    at = anchors()
    out = {k: [] for k in range(4)}
    door = ref("door")
    d = frame(wall_of(at["door"])).inverted() @ at["door"]
    out[wall_of(at["door"])].append((d.x - door.JAMB_OUT, d.x + door.JAMB_OUT, 0.0, door.HEAD_OUT, None))
    win = ref("window")
    k = wall_of(at["window"])
    c = frame(k).inverted() @ at["window"]
    if WINDOW_DEPTH <= win.BACK_Y:
        raise ValueError(f"window recess {WINDOW_DEPTH} m is shallower than the linings' back (BACK_Y {win.BACK_Y})")
    out[k].append((c.x - win.LINING_OUT, c.x + win.LINING_OUT, c.z + win.OPEN_Z[0], c.z + win.HEAD_TOP,
                   WINDOW_DEPTH))
    return out


def slab(name, k, x0, x1, y0, z0, z1, cut, mat):
    """Wall k's slab from depth y0 to OUT over x0..x1, z0..z1, with the openings in `cut` left out."""
    pieces = []
    inside = [h for h in cut if h[0] < x1 and h[1] > x0 and h[2] < z1 and h[3] > z0]
    if not inside:
        return [wbox(name, k, (x0, y0, z0), (x1, OUT - IN, z1), mat)]
    hx0, hx1, hz0, hz1, depth = inside[0]
    pieces += slab(name, k, x0, hx0, y0, z0, z1, inside[1:], mat)
    pieces += slab(name, k, hx1, x1, y0, z0, z1, inside[1:], mat)
    if hz0 > z0:
        pieces.append(wbox(name, k, (hx0, y0, z0), (hx1, OUT - IN, hz0), mat))
    if hz1 < z1:
        pieces.append(wbox(name, k, (hx0, y0, hz1), (hx1, OUT - IN, z1), mat))
    if depth is not None:          # a recess: its back fills the rest of the wall
        pieces.append(wbox(name + "_recess", k, (hx0, depth, max(hz0, z0)), (hx1, OUT - IN, min(hz1, z1)),
                           "ceiling"))
    return pieces


def walls():
    pieces = []
    cut = holes()
    for k in range(4):
        reach = OUT if k in (0, 2) else IN          # north and south walls run through the corners
        pieces += slab("wall_paper", k, -reach, reach, 0.0, WAIN_TOP, TOP, cut[k], "wallpaper")
        pieces += slab("wall_lower", k, -reach, reach, RECESS, FLOOR_BOTTOM, WAIN_TOP, cut[k], "dark_walnut")
    return pieces


def fielded_panel(k, x0, x1, z0, z1):
    bm = bmesh.new()
    w, h, xc, zc = x1 - x0, z1 - z0, (x0 + x1) / 2, (z0 + z1) / 2
    fo = kit.rect(bm, w, h, PANEL_MARGIN, zc, xc)
    fi = kit.rect(bm, w - 2 * PANEL_INSET, h - 2 * PANEL_INSET, PANEL_FIELD, zc, xc)
    back = kit.rect(bm, w, h, RECESS, zc, xc)
    for i in range(4):
        n = (i + 1) % 4
        bm.faces.new((fo[i], fo[n], fi[n], fi[i]))
        bm.faces.new((fo[i], back[i], back[n], fo[n]))
    bm.faces.new(fi)
    bm.faces.new(list(reversed(back)))
    bmesh.ops.transform(bm, matrix=frame(k), verts=bm.verts)
    return kit.from_bmesh("wainscot_panel", bm, mat="dark_walnut", origin=frame(k) @ Vector((xc, RECESS, zc)),
                          smooth_angle=PANEL_SMOOTH)


def wainscot_runs(k):
    """Wall k's wainscot runs [(x0, x1, w0, w1, n, bay, s0, s1)]: corner to corner, or from the corners to the door's
    architrave. End stiles are STILE_W wide, except beside the architrave, where both are widened alike so that the
    bays on both sides of the door come out the same width (as near BAY_W as the two lengths allow); there the
    stile's wood runs on under the architrave to the jamb (s0 / s1: where the end stiles' wood stops)."""
    doors = sorted(h for h in holes()[k] if h[2] < WAIN_TOP)
    if not doors:
        n = max(1, round((2 * IN - STILE_W) / BAY_W))
        return [(-IN, IN, STILE_W, STILE_W, n, (2 * IN - (n + 1) * STILE_W) / n, -IN, IN)]
    if len(doors) > 1:
        raise ValueError(f"wall {k}: one doorway per wall is laid out, found {len(doors)}")
    hx0, hx1 = doors[0][:2]
    c, arch = (hx0 + hx1) / 2, ref("door").ARCH_OUT
    (a0, a1), (b0, b1) = (-IN, c - arch), (c + arch, IN)
    la, lb = a1 - a0, b1 - b0
    best = None
    for na in range(1, 9):
        for nb in range(1, 9):
            if na == nb:
                continue
            pitch = (la - lb) / (na - nb)          # bay + stile; each run is n pitches plus its wide stile
            bay, wide = pitch - STILE_W, la - na * pitch
            if STILE_W <= wide <= 3 * STILE_W and 0.45 <= bay <= 0.95:
                cost = abs(bay - BAY_W)
                if best is None or cost < best[0]:
                    best = (cost, na, nb, bay, wide)
    if best is None:
        raise ValueError(f"wall {k}: no common bay fits runs of {la:.3f} and {lb:.3f} m")
    _, na, nb, bay, wide = best
    return [(a0, a1, STILE_W, wide, na, bay, a0, hx0), (b0, b1, wide, STILE_W, nb, bay, hx1, b1)]


def wainscot():
    """Stiles and rails (one object's pieces) and the fielded panels (another: their shading is sharper)."""
    frame_pieces, panels = [], []
    for k in range(4):
        for x0, x1, w0, w1, n, bay, s0, s1 in wainscot_runs(k):
            pitch = bay + STILE_W
            stiles = ([(s0, x0 + w0)] + [(x0 + w0 + i * pitch + bay, x0 + w0 + (i + 1) * pitch) for i in range(n - 1)]
                      + [(x1 - w1, s1)])
            for sa, sb in stiles:
                frame_pieces.append(wbox("wainscot_stile", k, (sa, 0.0, 0.0), (sb, RECESS, WAIN_TOP), "dark_walnut",
                                         bevel=0.0015))
            for i in range(n):
                a = x0 + w0 + i * pitch
                b = a + bay
                frame_pieces.append(wbox("wainscot_rail", k, (a, 0.0, 0.0), (b, RECESS, BOTTOM_RAIL), "dark_walnut",
                                         bevel=0.0015))
                frame_pieces.append(wbox("wainscot_rail", k, (a, 0.0, TOP_RAIL), (b, RECESS, WAIN_TOP),
                                         "dark_walnut", bevel=0.0015))
                panels.append(fielded_panel(k, a, b, BOTTOM_RAIL, TOP_RAIL))
    return frame_pieces, panels


# ---------- mouldings round the room ----------

def perimeter_point(s):
    L = 2 * IN
    k = min(int(s // L), 3)
    return frame(k) @ Vector((s - k * L - IN, 0.0, 0.0))


def runs(z0, z1, depth):
    """Perimeter intervals (clockwise from the north-west corner, seen from above) free of props over z0..z1 for
    a moulding standing `depth` off the wall."""
    L = 2 * IN
    blocked = sorted((k * L + a + IN, k * L + b + IN) for k, cuts in wall_cuts(z0, z1, depth).items()
                     for a, b in cuts)
    if not blocked:
        return None
    free, s = [], max(b for _, b in blocked) - 4 * L          # the run that wraps round starts after the last block
    for a, b in blocked:
        if a > s:
            free.append((s, a))
        s = max(s, b)
    return free


def sweep(name, profile, z, z_span, mat):
    """`profile` (x into the room, y up) round the room at height z, broken where props stand."""
    L = 2 * IN
    corners = [perimeter_point(k * L) for k in range(4)]
    free = runs(z, z + z_span, max(p[0] for p in profile))
    if free is None:
        return [kit.moulding(profile, [c + Vector((0, 0, z)) for c in corners], name=name, mat=mat, closed=True)]
    out = []
    for a, b in free:
        pts = [perimeter_point(a % (4 * L))]
        for k in range(-4, 8):
            if a < k * L < b:
                pts.append(corners[k % 4])
        pts.append(perimeter_point(b % (4 * L)))
        out.append(kit.moulding(profile, [p + Vector((0, 0, z)) for p in pts], name=name, mat=mat))
    return out


# ---------- age ----------
# Thin `aging` decal quads (kit/materials.json; atlas regions kit.AGING, baked by kit/bake.py) laid a millimetre or
# two off the surfaces they age, each mapped into its region by position (so a quad cut round a prop keeps the
# pattern running). They stop at every prop whose props.json box reaches their plane and at the wall openings:
# a decal never shows on or through a prop, and check() tests them like any shell surface.
AGE_WALL, AGE_CORNER, AGE_PLUME = 0.0015, 0.002, 0.0025      # off the wallpaper (layers apart, so none coincide)
AGE_FLOOR, AGE_CEILING = 0.0012, 0.0015
SKIRT_FACE, SKIRT_TOP = SKIRTING[1][0], SKIRTING[2][1]       # the skirting's flat face: 22 mm off, to 0.148 m
AGE_SKIRT = SKIRT_FACE + 0.0012
PAPER_Z = (DADO_Z + DADO[-1][1] + 0.001, CEILING - CORNICE_H)  # the wallpaper between dado rail and cornice
TOP_BAND, LOW_BAND = 0.6, 0.4                                # heights of the browning under the cornice / the rub
PLUMES = {"sconce": 0.0, "desk_lamp": 0.45}                  # lamps that smoke the wall above them: where in the
# plume region their wall starts (0 = just above the lamp; the desk lamp's is behind the workbench's tool board)
WEAR = [(-2.05, -0.55, 1.30, 2.70), (-0.85, 0.55, -2.12, -1.35),     # floor worn in world (Blender) x0, x1, y0, y1:
        (-2.25, -1.35, -0.25, 0.85), (1.65, 2.50, -0.85, 0.85)]      # the doorway, bench, safe and bookcase
SOOT_DEPTH = 1.0                                                     # ceiling soot reaching out from the cornice


def subtract(rect, blocks):
    """Rectangle (a0, a1, b0, b1) minus the rectangles `blocks`: disjoint pieces covering the rest."""
    a0, a1, b0, b1 = rect
    for i, (c0, c1, d0, d1) in enumerate(blocks):
        if c0 < a1 and c1 > a0 and d0 < b1 and d1 > b0:
            rest, out = blocks[i + 1:], []
            if c0 > a0:
                out += subtract((a0, c0, b0, b1), rest)
            if c1 < a1:
                out += subtract((c1, a1, b0, b1), rest)
            m0, m1 = max(a0, c0), min(a1, c1)
            if d0 > b0:
                out += subtract((m0, m1, b0, d0), rest)
            if d1 < b1:
                out += subtract((m0, m1, d1, b1), rest)
            return out
    return [rect]


def age_blocks(k, off, margin=0.003):
    """Rectangles a decal plane must leave free: on wall k (k None: the floor) at `off` from the surface, every
    prop's props.json box and scribe blocks (the safe's plinth is wider than its box) that reach the plane (local
    (x0, x1, z0, z1) on a wall, world (x0, x1, y0, y1) on the floor), and on a wall its openings, all grown by
    `margin`."""
    out, blocks = [], scribes()
    boxes = []
    for pid, at in anchors().items():
        boxes.append(prop_box(pid, at))
        front = (kit.spec(pid)["center"] - kit.spec(pid)["size"] / 2).y
        boxes += [prop_box(pid, at, (x0, front, z0), (x1, -gap, z1)) for x0, x1, z0, z1, gap in blocks.get(pid, [])]
    for lo, hi in boxes:
        if k is None:
            if lo.z < off + margin:
                out.append((lo.x - margin, hi.x + margin, lo.y - margin, hi.y + margin))
            continue
        inv = frame(k).inverted()
        pts = [inv @ Vector((x, y, z)) for x in (lo.x, hi.x) for y in (lo.y, hi.y) for z in (lo.z, hi.z)]
        llo = Vector([min(p[i] for p in pts) for i in range(3)])
        lhi = Vector([max(p[i] for p in pts) for i in range(3)])
        if lhi.y > -off - margin and llo.y < -off + margin:
            out.append((llo.x - margin, lhi.x + margin, llo.z - margin, lhi.z + margin))
    if k is not None:
        out += [(x0 - margin, x1 + margin, z0 - margin, z1 + margin) for x0, x1, z0, z1, _ in holes()[k]]
    return out


class Decals:
    """The aging quads, gathered into one bmesh."""

    def __init__(self):
        self.bm = bmesh.new()
        self.uv = self.bm.loops.layers.uv.new("UVMap")

    def quad(self, corners, region, st):
        """A quad through `corners` (world, counter-clockwise seen from its front) at region coordinates `st`."""
        face = self.bm.faces.new([self.bm.verts.new(c) for c in corners])
        for loop, (s, t) in zip(face.loops, st):
            loop[self.uv].uv = kit.aging_uv(region, s, t)

    def lay(self, m, region, rect, base, blocks, down=False):
        """Region `region` laid over `base` (a0, a1, b0, b1: where its s, t run 0..1; a base given high to low
        mirrors it) on the plane of `m`'s local axes 1 and 2 (`m` maps (a, b) to world), over `rect` (sorted)
        less `blocks` (in the same a, b); facing `m`'s side of the plane, or the other with `down`."""
        a0b, a1b, b0b, b1b = base
        for a0, a1, b0, b1 in subtract(rect, blocks):
            if a1 - a0 < 0.002 or b1 - b0 < 0.002:
                continue
            pts = [(a0, b0), (a1, b0), (a1, b1), (a0, b1)]
            if down:
                pts.reverse()
            self.quad([m(a, b) for a, b in pts], region,
                      [((a - a0b) / (a1b - a0b), (b - b0b) / (b1b - b0b)) for a, b in pts])

    def on_wall(self, k, off, region, rect, base, blocks):
        """On wall k, `off` in front of it: (a, b) = (local x, z); faces the room."""
        m = frame(k)
        self.lay(lambda x, z: m @ Vector((x, -off, z)), region, rect, base, blocks)

    def on_floor(self, k, z, region, rect, base, blocks, down=False):
        """On the horizontal plane at z, (a, b) = wall k's local (x, y) (k None: world x, y); faces up (the
        floor) or, with `down`, down (the ceiling). `blocks` are world rectangles (age_blocks(None, ..))."""
        m = frame(k) if k is not None else Matrix()
        inv = m.inverted()
        local = []
        for x0, x1, y0, y1 in blocks:
            c = [inv @ Vector((x, y, 0.0)) for x in (x0, x1) for y in (y0, y1)]
            local.append((min(p.x for p in c), max(p.x for p in c), min(p.y for p in c), max(p.y for p in c)))
        self.lay(lambda x, y: m @ Vector((x, y, z)), region, rect, base, local, down)


def aging():
    """The room's age: browning under the cornice and a rubbed band above the dado rail on every wall, dirt in the
    four corners, soot above the lamps (and on the ceiling over the sconce), scuffed skirting, dust along it on the
    floor, and the floor worn where people walk and stand. One object of `aging` decals."""
    d = Decals()
    span, end = 2 * IN, IN - AGE_WALL
    band_w = kit.AGING["top"][4]
    floor = age_blocks(None, AGE_FLOOR)
    at = anchors()
    for k in range(4):
        # Walls 0/1 and 2/3 share the 12 m bands side by side; opposite walls repeat them (never seen together).
        u0 = -IN - (k % 2) * span
        wall = age_blocks(k, AGE_WALL)
        top = (-end, end, PAPER_Z[1] - TOP_BAND, PAPER_Z[1])
        d.on_wall(k, AGE_WALL, "top", top, (u0, u0 + band_w, top[2], top[3]), wall)
        low = (-end, end, PAPER_Z[0], PAPER_Z[0] + LOW_BAND)
        d.on_wall(k, AGE_WALL, "low", low, (u0, u0 + band_w, PAPER_Z[0] - 0.001, low[3]), wall)
        # Corner k: wall k's right end meets wall k+1's left end; the region's x = 0 is the corner on both.
        w_c, h_c = kit.AGING[f"corner{k}"][4:]
        z_c = (PAPER_Z[0] - 0.001, PAPER_Z[0] - 0.001 + h_c)
        right, n = IN - AGE_CORNER, (k + 1) % 4
        d.on_wall(k, AGE_CORNER, f"corner{k}", (right - w_c, right, PAPER_Z[0], PAPER_Z[1]), (IN, IN - w_c, *z_c),
                  age_blocks(k, AGE_CORNER))
        d.on_wall(n, AGE_CORNER, f"corner{k}", (-right, -right + w_c, PAPER_Z[0], PAPER_Z[1]),
                  (-IN, -IN + w_c, *z_c), age_blocks(n, AGE_CORNER))
        # The skirting's flat face (odd walls mirror the 6 m region), and the floor's dust along it (y = 0 at the
        # skirting).
        sk_w, sk_h = kit.AGING["skirting"][4:]
        d.on_wall(k, AGE_SKIRT, "skirting", (-IN + AGE_SKIRT, IN - AGE_SKIRT, 0.001, SKIRT_TOP - 0.001),
                  (IN, IN - sk_w, 0.0, sk_h) if k % 2 else (-IN, -IN + sk_w, 0.0, sk_h), age_blocks(k, AGE_SKIRT))
        edge_h = kit.AGING["floor_edge"][5]
        d.on_floor(k, AGE_FLOOR, "floor_edge",
                   (-IN + SKIRT_FACE, IN - SKIRT_FACE, -SKIRT_FACE - edge_h, -SKIRT_FACE - 0.0005),
                   (u0, u0 + band_w, -SKIRT_FACE, -SKIRT_FACE - edge_h), floor)
    for pid, start in PLUMES.items():
        k = wall_of(at[pid])
        c = frame(k).inverted() @ at[pid]
        blocks = age_blocks(k, AGE_PLUME)
        top = max(z1 for x0, x1, z0, z1 in blocks if x0 < c.x < x1)          # the top of what stands below it
        w_p = kit.AGING["plume"][4]
        z_base = (top - start * PAPER_Z[1]) / (1 - start)        # region y = 0, so the wall from `top` shows
        d.on_wall(k, AGE_PLUME, "plume", (c.x - w_p / 2, c.x + w_p / 2, top, PAPER_Z[1]),
                  (c.x - w_p / 2, c.x + w_p / 2, z_base, PAPER_Z[1]), blocks)
    # Ceiling soot over the sconce, reaching out from the cornice (region y = 1 at the cornice).
    sc = at["sconce"]
    k = wall_of(sc)
    c = frame(k).inverted() @ sc
    w_s = kit.AGING["ceiling_soot"][4]
    edge = -CORNICE[-2][0]
    d.on_floor(k, CEILING - AGE_CEILING, "ceiling_soot", (c.x - w_s / 2, c.x + w_s / 2, edge - SOOT_DEPTH, edge),
               (c.x - w_s / 2, c.x + w_s / 2, edge - SOOT_DEPTH, edge), [], down=True)
    for rect in WEAR:
        d.on_floor(None, AGE_FLOOR, "wear", rect, rect, floor)
    return kit.from_bmesh("aging", d.bm, mat="aging", smooth_angle=0.0, box_uv=False)


# ---------- the prop ----------

def build():
    kit.root(ID)
    kit.box("floor", (2 * IN, 2 * IN, -FLOOR_BOTTOM), (0, 0, FLOOR_BOTTOM / 2), bevel=0.0, mat="floor")
    kit.join("ceiling", [kit.box("ceiling", (2 * IN, 2 * IN, TOP - CEILING), (0, 0, (TOP + CEILING) / 2), bevel=0.0,
                                 mat="ceiling")] + sweep("cornice", CORNICE, CEILING - CORNICE_H, CORNICE_H, "ceiling"))
    kit.join("walls", walls())
    frame_pieces, panels = wainscot()
    kit.join("woodwork", frame_pieces + sweep("skirting", SKIRTING, 0.0, SKIRTING[-1][1], "dark_walnut")
             + sweep("dado_rail", DADO, DADO_Z, DADO[-1][1], "dark_walnut"))
    kit.shade(kit.join("wainscot_panels", panels), PANEL_SMOOTH)      # join reshades at the kit's 35 degrees
    aging()

    # Colliders: floor, ceiling, and each wall's slab (the north one round the doorway); props stand in front.
    kit.col("floor", (2 * IN, 2 * IN, -FLOOR_BOTTOM), (0, 0, FLOOR_BOTTOM / 2))
    kit.col("ceiling", (2 * IN, 2 * IN, TOP - CEILING), (0, 0, (TOP + CEILING) / 2))
    cut = holes()
    for k, (name, _, _) in enumerate(FRAMES):
        reach = OUT if k in (0, 2) else IN
        door = [h for h in cut[k] if h[4] is None]
        spans = [(-reach, door[0][0], 0.0, TOP), (door[0][1], reach, 0.0, TOP),
                 (door[0][0], door[0][1], door[0][3], TOP)] if door else [(-reach, reach, 0.0, TOP)]
        for i, (x0, x1, z0, z1) in enumerate(spans):
            m = frame(k)
            a, b = m @ Vector((x0, 0.0, z0)), m @ Vector((x1, OUT - IN, z1))
            lo = Vector([min(a[j], b[j]) for j in range(3)])
            hi = Vector([max(a[j], b[j]) for j in range(3)])
            kit.col(f"wall_{name}_{i}", hi - lo, (lo + hi) / 2)


def placement(pid, at):
    return Matrix.Translation(at) @ Matrix.Rotation(-math.radians(FRAMES[wall_of(at)][2] + EXTRA_YAW.get(pid, 0)),
                                                    4, "Z")


@functools.lru_cache(maxsize=None)
def built_mesh(pid):
    """`pid` as built (tools/blender/out/<id>/<id>.blend; colliders left out) in its own frame: (verts, vertex
    normals, polys), or None when it is not built yet. Nothing loaded stays in this file."""
    key = kit.spec_key(pid)
    path = os.path.join(kit.OUT_DIR, key, key + ".blend")
    if not os.path.exists(path):
        return None
    kinds = ("objects", "meshes", "materials", "images", "node_groups", "lights", "cameras", "collections")
    before = {p for kind in kinds for p in (i.as_pointer() for i in getattr(bpy.data, kind))}
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = list(src.objects)

    def world(o):
        parent = world(o.parent) @ o.matrix_parent_inverse if o.parent else Matrix()
        return parent @ o.matrix_basis

    verts, normals, polys = [], [], []
    for o in dst.objects:
        if o is None or o.type != "MESH" or o.name.startswith(kit.COL_PREFIX):
            continue
        m = world(o)
        n3 = m.to_3x3().inverted().transposed()
        base = len(verts)
        for v in o.data.vertices:
            verts.append(m @ v.co)
            normals.append((n3 @ v.normal).normalized())
        polys += [[base + i for i in p.vertices] for p in o.data.polygons]
    new = [i for kind in kinds for i in getattr(bpy.data, kind) if i.as_pointer() not in before]
    bpy.data.batch_remove(new)
    return verts, normals, polys


def built_prop(pid, at, erode=0.0005):
    """`pid` as built, placed at `at`: (world verts, polys), each vertex moved `erode` in along its normal so that
    resting contact (feet on the floor, backs on the wall) is no crossing. None when it is not built yet."""
    mesh = built_mesh(pid)
    if mesh is None:
        return None
    verts, normals, polys = mesh
    m = placement(pid, at)
    r = m.to_3x3()
    return [m @ v - erode * (r @ n) for v, n in zip(verts, normals)], polys


def check():
    """kit.check, plus: no shell surface crosses a prop at its anchor. Each built prop is placed (built_prop) and
    its surfaces are tested against the shell's; a crossing is allowed only where a wall prop is housed in the
    wall itself (the shell face lies at or behind that prop's wall plane, e.g. the window stool's back
    centimetre). Props not built yet: no shell surface inside their scribe blocks (bookshelf, workbench, door,
    safe: the blocks the mouldings stop at, as deep as the props.json box) or else their props.json box (wall props
    clipped at their wall plane, boxes shrunk by 1 mm). The build itself reads no built file."""
    problems = kit.check(ID)
    root = bpy.data.objects[ID]
    meshes = [o for o in root.children_recursive if o.type == "MESH" and not o.name.startswith(kit.COL_PREFIX)]
    shell = [(o, world, polys, BVHTree.FromPolygons([Vector(v) for v in world], polys))
             for o, world, _, polys in kit._evaluated(meshes, with_polys=True)]
    tested, blocks = [], scribes()
    for pid, at in anchors().items():
        k = wall_of(at)
        to_wall = frame(k).inverted()
        wall_prop = abs((to_wall @ at).y) < 1e-4
        prop = built_prop(pid, at)
        if prop is None:
            # Not built: the scribe blocks the mouldings were cut to (from the prop's script; their room side is
            # the props.json box's), else the props.json box.
            if pid in blocks:
                front = (kit.spec(pid)["center"] - kit.spec(pid)["size"] / 2).y
                boxes = [(f"{pid}'s scribe block", prop_box(pid, at, (x0, front, z0), (x1, -gap, z1)))
                         for x0, x1, z0, z1, gap in blocks[pid]]
            else:
                boxes = [(f"{pid}'s props.json box", prop_box(pid, at))]
            for what, (lo, hi) in boxes:
                lo, hi = lo + Vector((0.001,) * 3), hi - Vector((0.001,) * 3)
                bm = bmesh.new()
                bmesh.ops.create_cube(bm, size=1.0)
                bmesh.ops.scale(bm, vec=hi - lo, verts=bm.verts)
                bmesh.ops.translate(bm, vec=(lo + hi) / 2, verts=bm.verts)
                box = BVHTree.FromBMesh(bm)
                bm.free()
                for o, world, _, tree in shell:
                    inside = np.all((world > np.array(lo)) & (world < np.array(hi)), axis=1)
                    if inside.any() or tree.overlap(box):
                        problems.append(f"{o.name} enters {what} {kit._fmt(lo)}..{kit._fmt(hi)} (Blender)")
            continue
        tested.append(pid)
        prop_tree = BVHTree.FromPolygons(*prop)
        for o, world, polys, tree in shell:
            bad = []
            for i, j in tree.overlap(prop_tree):
                housed = wall_prop and all((to_wall @ Vector(world[v])).y > -0.0005 for v in polys[i])
                if not housed:
                    bad.append(Vector(np.mean([world[v] for v in polys[i]], axis=0)))
            if bad:
                problems.append(f"{o.name} crosses built {pid} at {len(bad)} faces, e.g. {kit._fmt(bad[0])} (Blender)")
    print("room_shell check: built props tested against the shell:", ", ".join(sorted(tested)))
    return problems


# ---------- preview ----------

def _composite():
    """The lanes' built props (tools/blender/out/<id>/<id>.blend, when present) at their anchors, for judging fit."""
    placed = []
    for pid, at in anchors().items():
        path = os.path.join(kit.OUT_DIR, pid, pid + ".blend")
        if not os.path.exists(path):
            continue
        with bpy.data.libraries.load(path, link=False) as (src, dst):
            dst.objects = [n for n in src.objects]
        col = bpy.data.collections.get("Preview") or bpy.data.collections.new("Preview")
        if col.name not in bpy.context.scene.collection.children:
            bpy.context.scene.collection.children.link(col)
        root = None
        for o in dst.objects:
            if o is None:
                continue
            col.objects.link(o)
            if o.get("kit_root") and o.parent is None:
                root = o
            if o.name.startswith(kit.COL_PREFIX):
                o.hide_render = True
        if root is not None:
            root["kit_root"] = False
            root.matrix_basis = placement(pid, at)
            placed.append(pid)
    return placed


def _lights():
    col = bpy.data.collections.new("RoomLights")
    bpy.context.scene.collection.children.link(col)

    def light(name, kind, at, energy, color, size=0.2, aim=None, spot=None):
        data = bpy.data.lights.new(name, kind)
        data.energy, data.color = energy, color
        if kind in ("POINT", "SPOT"):
            data.shadow_soft_size = size
        if kind == "AREA":
            data.size = size
        if spot:
            data.spot_size = math.radians(spot)
        obj = bpy.data.objects.new(name, data)
        obj.location = at
        if aim is not None:
            obj.rotation_euler = (Vector(aim) - Vector(at)).to_track_quat("-Z", "Y").to_euler()
        col.objects.link(obj)

    # RoomBuilder.Lighting, converted: fill, sconce, shelf spot, the desk lamp, and the dawn window.
    light("fill", "POINT", (0, 0, 2.6), 260, (1.0, 0.82, 0.64), size=0.6)
    light("sconce", "POINT", (0, IN - 0.7, 1.9), 110, (1.0, 0.72, 0.45), size=0.1)
    light("shelf", "SPOT", (IN - 1.3, 0, 2.75), 500, (1.0, 0.82, 0.62), aim=(IN - 0.2, 0, 1.05), spot=60)
    light("desk", "POINT", (0.74, -IN + 0.46, 1.33), 60, (1.0, 0.7, 0.42), size=0.05)
    light("window", "AREA", (-IN + 0.2, 1.45, 1.73), 60, (0.75, 0.82, 1.0), size=0.9, aim=(0, 1.45, 1.4))
    return col


def render():
    placed = _composite()
    print("room_shell preview props:", ", ".join(sorted(placed)) or "none")
    _lights()
    shots = []
    for k, (name, _, _) in enumerate(FRAMES):
        m = frame(k)
        eye = m @ Vector((0, -3.9, 1.55))
        look = m.to_3x3() @ Vector((0, math.cos(math.radians(6)), -math.sin(math.radians(6))))
        shots.append((f"wall_{name}", eye, eye + look, 24))
    door = anchors()["door"]
    shots.append(("doorway", door + Vector((0.9, -1.6, 1.0)), door + Vector((0, 0, 0.5)), 30))
    win = anchors()["window"]
    shots.append(("window_recess", win + Vector((1.4, -0.9, -0.4)), win, 30))
    # Grazing the wall at the window's near lining (local x -0.47 is world -y here), and at its head and stool.
    shots.append(("window_side", win + Vector((0.5, -0.85, 0.1)), win + Vector((0.04, -0.47, 0.0)), 35))
    shots.append(("window_head", win + Vector((0.45, -0.75, -0.55)), win + Vector((0.03, -0.3, 0.5)), 35))
    shots.append(("window_stool", win + Vector((0.5, 0.75, -0.25)), win + Vector((0.03, 0.4, -0.53)), 35))
    bench = anchors()["workbench"]
    shots.append(("bench_skirting", bench + Vector((1.55, 0.75, 0.55)), bench + Vector((0.92, 0.02, 0.35)), 35))
    shelf = anchors()["bookshelf"]
    shots.append(("shelf_skirting", shelf + Vector((-1.4, -1.6, 0.6)), shelf + Vector((0, -1.04, 0.3)), 30))
    shots.append(("corner_ne", Vector((1.2, 1.2, 1.6)), Vector((IN, IN, 1.2)), 24))
    shots.append(("ceiling", Vector((0, -1.5, 1.6)), Vector((1.5, 2.0, 3.0)), 20))
    return kit.render(ID, shots=shots)
