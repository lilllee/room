"""Lantern: a square iron candle lantern standing on the floor by the safe.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh lantern build check export render

Blender frame: origin on the floor at the lantern's centre. Nothing moves. The room's point light (props.json
`lights`, 0.14 m up the axis) sits in the candle flame (own object, `lantern_glass`: emissive, no shadows); the
candle stops below it, and the clear panes (own object, `clear_glass`, no shadows) are the only other thing round
it.

Construction: stepped iron base, four corner posts, clear glass panes between them behind a guard of vertical iron
bars, a brass candle socket with a cream candle, wick and flame inside, a top plate, a hipped iron roof, a brass
vent cap, and a brass bail ring threaded through an eye on the cap.
"""
import math

import bmesh

import kit

ID = "lantern"

W = 0.17
POST, POST_AT = 0.012, 0.0695
PANE_Z = (0.034, 0.244)
TOP_Z = 0.244
ROOF = (0.16, 0.07, 0.257, 0.30)        # bottom width, top width, z0, z1
CAP_TOP = 0.302
EYE = (0.0055, 0.0018)                  # eye ring: major, minor radius
BAIL = (0.017, 0.0025)
HEIGHT = 0.345
GUARD_AT = (-0.032, 0.0, 0.032)
SOCKET = [(0.0, 0.0), (0.032, 0.0), (0.032, 0.003), (0.028, 0.0055), (0.021, 0.0065), (0.020, 0.016),
          (0.0215, 0.018), (0.0175, 0.018), (0.0175, 0.008), (0.0, 0.008)]
CANDLE = [(0.0, PANE_Z[0] + 0.008), (0.017, PANE_Z[0] + 0.008), (0.017, 0.110), (0.0155, 0.1125), (0.006, 0.1115),
          (0.0, 0.1105)]
FLAME = [(0.0, 0.116), (0.004, 0.119), (0.0075, 0.128), (0.0085, 0.137), (0.007, 0.147), (0.0035, 0.156),
         (0.0, 0.164)]                  # props.json light (z 0.14) inside it


def ring(name, major, minor, centre, plane, mat):
    """A torus: a circle swept round a circle in the XZ ("XZ") or YZ ("YZ") plane."""
    c = kit.Vector(centre)
    if plane == "XZ":
        path = [c + kit.Vector((major * math.cos(a), 0, major * math.sin(a))) for a in
                (math.tau * k / 32 for k in range(32))]
        up = (0, 1, 0)
    else:
        path = [c + kit.Vector((0, major * math.cos(a), major * math.sin(a))) for a in
                (math.tau * k / 32 for k in range(32))]
        up = (1, 0, 0)
    circle = [(minor * math.cos(math.tau * k / 10), minor * math.sin(math.tau * k / 10)) for k in range(10)]
    return kit.moulding(circle, path, name=name, mat=mat, closed=True, up=up)


def roof():
    b0, b1, z0, z1 = ROOF
    bm = bmesh.new()
    lo = [bm.verts.new((sx * b0 / 2, sy * b0 / 2, z0)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    hi = [bm.verts.new((sx * b1 / 2, sy * b1 / 2, z1)) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    bm.faces.new(list(reversed(lo)))
    bm.faces.new(hi)
    for k in range(4):
        n = (k + 1) % 4
        bm.faces.new((lo[k], lo[n], hi[n], hi[k]))
    kit.bevel_hard_edges(bm, 0.001)
    return kit.from_bmesh("roof", bm, mat="iron", origin=(0, 0, z0))


def build():
    kit.root(ID)
    frame = [kit.box("base", (W, W, 0.012), (0, 0, 0.006), bevel=0.002, mat="iron"),
             kit.box("base_step", (0.155, 0.155, 0.022), (0, 0, 0.023), bevel=0.0015, mat="iron")]
    for sx in (-1, 1):
        for sy in (-1, 1):
            frame.append(kit.box("post", (POST, POST, TOP_Z - 0.034), (sx * POST_AT, sy * POST_AT, (TOP_Z + 0.034) / 2),
                                 bevel=0.0008, mat="iron"))
    # Guard: three vertical bars per side outside the glass, from the base step into the top plate.
    bar_z0, bar_z1 = PANE_Z[0], TOP_Z
    for s in (-1, 1):
        for t in GUARD_AT:
            for at in ((t, s * (POST_AT + 0.003)), (s * (POST_AT + 0.003), t)):
                frame.append(kit.cyl("guard", 0.0018, bar_z1 - bar_z0, (*at, (bar_z0 + bar_z1) / 2), segments=8,
                                     bevel=0, mat="iron"))
    # Candle: brass socket with a bore, cream candle seated in it, iron wick.
    frame.append(kit.lathe("candle_socket", SOCKET, (0, 0, PANE_Z[0]), segments=32, mat="brass"))
    frame.append(kit.lathe("candle", CANDLE, (0, 0, 0), segments=24, mat="cream"))
    frame.append(kit.cyl("wick", 0.0009, 0.013, (0, 0, CANDLE[-1][1] + 0.0045), segments=6, bevel=0, mat="iron"))
    frame.append(kit.box("top_plate", (W, W, 0.013), (0, 0, TOP_Z + 0.0065), bevel=0.002, mat="iron"))
    frame.append(roof())
    cap = [(0.0, 0.0), (0.026, 0.0), (0.026, 0.0015), (0.020, 0.0015), (0.020, 0.010), (0.031, 0.012),
           (0.033, 0.015), (0.026, 0.019), (0.012, 0.0215), (0.0, CAP_TOP - ROOF[3])]
    frame.append(kit.lathe("vent_cap", cap, (0, 0, ROOF[3] - 0.0005), segments=32, mat="brass"))
    eye_z = CAP_TOP - 0.0006 + EYE[0] + EYE[1]
    frame.append(ring("eye", EYE[0], EYE[1], (0, 0, eye_z), "YZ", "brass"))
    kit.join("lantern_frame", frame)
    ring("bail", BAIL[0], BAIL[1], (0, 0, HEIGHT - BAIL[0] - BAIL[1]), "XZ", "brass")   # bottom through the eye

    kit.lathe("flame", FLAME, (0, 0, 0), segments=16, mat="lantern_glass")

    # Panes: four clear glass boxes between the posts (one object; nothing else shares it).
    pane_w, z0, z1 = 2 * (POST_AT - POST / 2), *PANE_Z
    panes = []
    for s in (-1, 1):
        panes.append(kit.box("pane", (pane_w, 0.003, z1 - z0), (0, s * (POST_AT - 0.002), (z0 + z1) / 2), bevel=0,
                             mat="clear_glass"))
        panes.append(kit.box("pane", (0.003, pane_w, z1 - z0), (s * (POST_AT - 0.002), 0, (z0 + z1) / 2), bevel=0,
                             mat="clear_glass"))
    kit.join("panes", panes)

    kit.col("body", (W, W, CAP_TOP), (0, 0, CAP_TOP / 2))
    kit.col("bail", (2 * (BAIL[0] + BAIL[1]), 2 * BAIL[1] + 0.008, HEIGHT - CAP_TOP),
            (0, 0, (HEIGHT + CAP_TOP) / 2))


def render():
    top = kit.Vector((0, 0, 0.31))
    return kit.render(ID, shots=("front", "three_quarter",
                                 ("top", top + kit.Vector((0.12, -0.2, 0.14)), top, 60),
                                 ("low", kit.Vector((0.3, -0.45, 0.04)), kit.Vector((0, 0, 0.1)), 40)))
