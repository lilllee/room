"""Crank (item): the winding crank found in the wall clock's case and fitted to the music box (Ruling R18).

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh crank build check export render

It is the same object as the music box's inserted `Crank` part: the CRANK_* constants and crank() below are copied
from tools/blender/props/music_box.py, with the item's origin where the music box has the Crank pivot (the arbor
axis). Keep the two in step.

Blender frame: metres, Z up, the shaft runs along +X (its inner end, which fits the music box arbor, at -X), the arm
rises along +Z and the turned walnut handle points +X from the arm's top. props.json crank: 0.061 x 0.072 x 0.022 m
(Unity), centre (0.0055, 0.03, 0); this measures about 0.062 x 0.072 x 0.021, centre (0.009, 0.03, 0).
Bevels 0.4-0.5 mm (hardware); brass with a walnut handle, as on the music box.
"""
from mathutils import Vector

import kit

ID = "crank"

# The crank, about its pivot (= this item's origin): x along the shaft, z up the arm. Copied from music_box.py.
CRANK_SHAFT = (0.0035, -0.022, 0.008)      # radius, x from, x to (the inner end goes into the case)
CRANK_COLLAR = (0.006, -0.0038, 0.003)     # radius, x start (against the escutcheon), length
CRANK_ARM = (0.004, 0.010, 0.0555)         # x thickness, y width, axis to handle axis (z)
CRANK_ARM_X = 0.010                        # arm centre
CRANK_BOSS_R = 0.005
CRANK_HANDLE = [(0.0, 0.0), (0.003, 0.0), (0.0042, 0.0015), (0.006, 0.005), (0.0092, 0.011), (0.0105, 0.017),
                (0.0098, 0.022), (0.0075, 0.026), (0.004, 0.028), (0.0, 0.028)]   # (radius, x from the arm face)
ARBOR = Vector((0.0, 0.0, 0.0))            # the music box's Crank pivot, here the item's origin

COL_PAD = 0.004                            # the click box is a little larger than the crank all round


def crank():
    """The crank's meshes about ARBOR (copied from music_box.py): collar, shaft, arm, bosses, turned walnut
    handle."""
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


def build():
    kit.root(ID)
    kit.join("crank_mesh", crank())
    # One generous box over the whole item (shaft end to handle tip, collar bottom to handle top).
    handle_r = max(r for r, _ in CRANK_HANDLE)
    x_lo, x_hi = CRANK_SHAFT[1], CRANK_ARM_X + CRANK_ARM[0] / 2 + CRANK_HANDLE[-1][1]
    z_lo, z_hi = -CRANK_COLLAR[0], CRANK_ARM[2] + handle_r
    kit.col("crank", (x_hi - x_lo + 2 * COL_PAD, 2 * handle_r + 2 * COL_PAD, z_hi - z_lo + 2 * COL_PAD),
            ((x_lo + x_hi) / 2, 0.0, (z_lo + z_hi) / 2))


def render():
    """The kit's three shots plus the handle end on and the shaft end (what fits the arbor)."""
    mid = Vector((0.008, 0.0, 0.03))
    shaft = Vector((-0.02, 0.0, 0.0))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("handle", mid + Vector((0.16, -0.12, 0.08)), mid, 70),
                                 ("shaft", shaft + Vector((-0.12, -0.10, 0.05)), shaft, 70)))
