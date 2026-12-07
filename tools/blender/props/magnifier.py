"""Magnifier (item): the clockmaker's hand lens, kept in the workbench drawer; it reads the '10:15' in the painting.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh magnifier build check export render

Blender frame: metres, Z up, origin on the surface it lies on, at the lens centre. It lies flat: lens at the origin,
handle along +X. props.json magnifier: 0.18 x 0.014 x 0.08 m (Unity), centre (0.05, 0.008, 0).

A turned brass rim with a raised band holds a biconvex lens; a brass neck and ferrule carry a turned ebony handle.
The rim and the handle's widest point both rest on the surface (same axis height). The lens is clear_glass on an
object of its own (no shadows, per renderer in Unity). Bevels: chamfers of 0.5-0.8 mm in the brass profiles; glass
none.
"""
from mathutils import Vector

import kit

ID = "magnifier"

AXIS_Z = 0.006                      # rim mid-height = handle axis: both touch the surface
RIM_IN, RIM_OUT, RIM_H = 0.0335, 0.040, 0.012
BAND = 0.0008                       # the raised band round the rim's outside
LENS_R, LENS_EDGE, LENS_MID = 0.034, 0.0016, 0.0056      # radius, edge and centre thickness
NECK_X = 0.0385                     # the neck starts inside the rim
NECK = [(0.0, 0.0), (0.0042, 0.0), (0.0042, 0.004), (0.0034, 0.006), (0.0034, 0.009), (0.0050, 0.0105),
        (0.0050, 0.0135), (0.0, 0.0135)]                                       # (radius, x from NECK_X)
HANDLE_X = NECK_X + 0.0135
HANDLE = [(0.0, 0.0), (0.0046, 0.0), (0.0048, 0.002), (0.0052, 0.012), (0.0059, 0.035), (0.0060, 0.050),
          (0.0057, 0.062), (0.0049, 0.072), (0.0045, 0.076), (0.0052, 0.079), (0.0055, 0.082), (0.0048, 0.0862),
          (0.003, 0.0882), (0.0, 0.0885)]                                     # (radius, x from HANDLE_X)
FERRULE = (0.0054, 0.006)           # radius, length, at the handle's start


def rim():
    """The rim as one closed profile spun about Z: chamfered corners and a band on the outside."""
    c = 0.0008
    a, b = AXIS_Z - 0.0015, AXIS_Z + 0.0015
    profile = [(RIM_IN, c), (RIM_IN + c, 0.0), (RIM_OUT - c, 0.0), (RIM_OUT, c), (RIM_OUT, a),
               (RIM_OUT + BAND, a + 0.0005), (RIM_OUT + BAND, b - 0.0005), (RIM_OUT, b), (RIM_OUT, RIM_H - c),
               (RIM_OUT - c, RIM_H), (RIM_IN + c, RIM_H), (RIM_IN, RIM_H - c), (RIM_IN, c)]
    return kit.lathe("rim", profile, (0, 0, 0), segments=48, mat="brass")


def lens():
    half = [(r, LENS_EDGE / 2 + (LENS_MID - LENS_EDGE) / 2 * (1 - (r / LENS_R) ** 2))
            for r in (0.0, 0.010, 0.018, 0.024, 0.029, 0.032, LENS_R)]
    profile = [(r, -h) for r, h in half] + [(r, h) for r, h in reversed(half)]
    return kit.lathe("lens", profile, (0, 0, AXIS_Z), segments=48, mat="clear_glass")


def build():
    kit.root(ID)
    brass = [rim(),
             kit.lathe("neck", NECK, (NECK_X, 0, AXIS_Z), axis="X", segments=20, mat="brass"),
             kit.cyl("ferrule", FERRULE[0], FERRULE[1], (HANDLE_X + FERRULE[1] / 2, 0, AXIS_Z), axis="X",
                     segments=24, bevel=0.0004, mat="brass"),
             kit.lathe("grip", HANDLE, (HANDLE_X, 0, AXIS_Z), axis="X", segments=24, mat="ebony")]
    kit.join("frame", brass)
    lens()      # alone: clear_glass casts no shadow, and Unity decides that per renderer

    lo_x, hi_x = -RIM_OUT - BAND, HANDLE_X + HANDLE[-1][1]
    kit.col("magnifier", (hi_x - lo_x + 0.01, 2 * (RIM_OUT + BAND) + 0.01, 0.016), ((lo_x + hi_x) / 2, 0, 0.008))


def render():
    """The kit's three shots plus the lens from above (glass clarity), the neck joint and a low view along the
    surface (what touches it)."""
    lens_at, neck = Vector((0.0, 0.0, AXIS_Z)), Vector((0.045, 0.0, AXIS_Z))
    mid = Vector((0.05, 0.0, AXIS_Z))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("lens", lens_at + Vector((0.02, -0.10, 0.17)), lens_at, 60),
                                 ("neck", neck + Vector((0.05, -0.08, 0.06)), neck, 70),
                                 ("low", mid + Vector((0.0, -0.40, 0.012)), mid, 50)))
