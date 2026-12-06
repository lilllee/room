"""Painting (P3): a harbour landscape in a dark walnut frame with a brass slip, on the west wall.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh painting build check export render

Blender frame: origin on the wall at the picture's centre (props.json centres it there), front faces -Y.

What the game drives (README, props.json):
    Canvas   the painting.png canvas 47 mm off the wall; the magnifier is used on it. Its '10:15' sits 12 mm from the
             bottom and 33 mm from the right edge, so the frame's sight edge overlaps the canvas by only 5 mm.
    Lens     the brass-rimmed painting_lens disc RoomBuilder reveals in front of that corner (hidden until P3).
             Where it overlaps the frame (bottom and right rails, inner 28 mm) the frame stays under 53 mm deep.

Construction: canvas on a dark backing board; a mitred dark walnut frame (back flat on the wall, a cove falling
to the sight edge, a rounded crest) and a mitred brass slip at the sight edge. Bevels via the swept profiles.
"""
import kit

ID = "painting"

CANVAS = (0.96, 0.675)
CANVAS_Y = -0.047                     # props.json Canvas pivot
SIGHT = (0.475, 0.3325)               # half sizes of the frame's opening (5 mm over the canvas)
FRAME_W = 0.055                       # outer: 0.53 x 0.3875 half sizes (props.json 1.06 x 0.78)
LENS_PIVOT = (0.39, -0.06, -0.27)     # props.json Lens
LENS_R, LENS_Y = 0.09, -0.0535        # rim radius, rim back face

# Profiles (x outward from the sight edge, y out from the wall), closed.
SLIP = [(0.0, 0.0473), (0.012, 0.0473), (0.012, 0.0515), (0.009, 0.0525), (0.003, 0.0525), (0.0, 0.0505)]
FRAME = [(0.012, 0.0), (FRAME_W, 0.0), (FRAME_W, 0.034), (0.0535, 0.044), (0.050, 0.052), (0.045, 0.0575),
         (0.040, 0.059), (0.0355, 0.0575), (0.032, 0.053), (0.026, 0.0505), (0.018, 0.0505), (0.014, 0.0515),
         (0.012, 0.0515)]


def build():
    kit.root(ID)
    a, b = SIGHT
    path = [(-a, 0.0, -b), (a, 0.0, -b), (a, 0.0, b), (-a, 0.0, b)]
    frame = [kit.moulding(FRAME, path, name="frame_moulding", mat="dark_walnut", closed=True, up=(0, -1, 0)),
             kit.moulding(SLIP, path, name="frame_slip", mat="brass", closed=True, up=(0, -1, 0)),
             kit.box("backing", (CANVAS[0], 0.004, CANVAS[1]), (0, CANVAS_Y + 0.0003 + 0.002, 0), bevel=0.0005,
                     mat="dark_walnut")]
    kit.join("frame", frame)

    canvas = kit.decal("canvas_image", CANVAS, (0, CANVAS_Y, 0), (0, -1, 0), "painting")
    kit.part("Canvas", [canvas], (0, CANVAS_Y, 0))
    kit.col("Canvas", (2 * a, 0.0065, 2 * b), (0, CANVAS_Y - 0.0002, 0), parent="Canvas")

    lx, ly, lz = LENS_PIVOT
    rim = [(LENS_R - 0.006, 0.0), (LENS_R, 0.0), (LENS_R, -0.005), (LENS_R - 0.0015, -0.007), (LENS_R - 0.0045, -0.007),
           (LENS_R - 0.006, -0.0055), (LENS_R - 0.006, 0.0)]
    lens = [kit.lathe("lens_rim", rim, (lx, LENS_Y, lz), axis="Y", segments=64, mat="brass"),
            kit.decal("lens_view", (2 * LENS_R - 0.008, 2 * LENS_R - 0.008), (lx, LENS_Y - 0.003, lz), (0, -1, 0),
                      "painting_lens")]
    kit.part("Lens", lens, (lx, ly, lz))
    kit.col("Lens", (2 * LENS_R, 0.007, 2 * LENS_R), (lx, LENS_Y - 0.0035, lz), parent="Lens")

    # Body: the four rails, clear of the canvas and the lens centres.
    outer_a, outer_b, depth = a + FRAME_W, b + FRAME_W, 0.059
    for name, size, centre in (("rail_bottom", (2 * outer_a, depth, FRAME_W), (0, -depth / 2, -b - FRAME_W / 2)),
                               ("rail_top", (2 * outer_a, depth, FRAME_W), (0, -depth / 2, b + FRAME_W / 2)),
                               ("rail_left", (FRAME_W, depth, 2 * b), (-a - FRAME_W / 2, -depth / 2, 0)),
                               ("rail_right", (FRAME_W, depth, 2 * b), (a + FRAME_W / 2, -depth / 2, 0))):
        kit.col(name, size, centre)


def render():
    """The lens is hidden until P3: the bare corner shot checks the small '10:15' clears the frame."""
    import os
    lens = kit.Vector((0.40, -0.06, -0.30))
    paths = kit.render(ID, shots=("front", "three_quarter",
                                  ("corner", lens + kit.Vector((0.10, -0.38, 0.06)), lens, 50),
                                  ("edge", kit.Vector((0.75, -0.35, -0.15)), kit.Vector((0.3, -0.03, -0.25)), 50)))
    hidden = list(kit.bpy.data.objects["Lens"].children)
    for o in hidden:
        o.hide_render = True
    corner = kit.Vector((0.437, -0.047, -0.32))
    paths += kit.render(ID, shots=[("corner_bare", corner + kit.Vector((0.0, -0.32, 0.02)), corner, 50)],
                        out_dir=os.path.join(kit.OUT_DIR, ID, "bare"))
    for o in hidden:
        o.hide_render = o.name.startswith(kit.COL_PREFIX)
    return paths
