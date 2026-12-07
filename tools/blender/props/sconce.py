"""Sconce: a brass wall light with an amber tulip shade, on the north wall above the clock's level.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh sconce build check export render

Blender frame: origin on the wall at the mounting height, front faces -Y. Nothing moves. The room's light for it
(props.json `lights`) hangs 0.7 m out in the room, well clear of the fixture.

Construction: oval brass back plate with a stepped face and two screws, a rosette, a swept brass arm curving up to
a gallery, the bulb (own object, `bulb`) and a thin-walled tulip shade (own object, `lantern_glass`): both are
emissive and cast no shadows, so neither shares a renderer.
"""
import math

import bmesh

import kit

ID = "sconce"

PLATE = (0.037, 0.08, 0.006)          # half width, half height, thickness
PLATE_Z = -0.01
ARM_Z, ARM_R, BEND_R = -0.03, 0.0055, 0.05
SHADE_AXIS = (0.0, -0.152)            # x, y of the gallery, bulb and shade
GALLERY_Z = 0.05
SHADE_Z = 0.076


def oval(name, a, b, y0, y1, zc, mat, n=48):
    bm = bmesh.new()
    rings = [[bm.verts.new((a * math.cos(math.tau * k / n), y, zc + b * math.sin(math.tau * k / n))) for k in range(n)]
             for y in (y0, y1)]
    bm.faces.new(rings[0])
    bm.faces.new(list(reversed(rings[1])))
    for k in range(n):
        m = (k + 1) % n
        bm.faces.new((rings[0][k], rings[1][k], rings[1][m], rings[0][m]))
    kit.bevel_hard_edges(bm, 0.0005)
    return kit.from_bmesh(name, bm, mat=mat, origin=(0, (y0 + y1) / 2, zc))


def build():
    kit.root(ID)
    a, b, t = PLATE
    sx, sy = SHADE_AXIS
    body = [oval("back_plate", a, b, 0.0, -t, PLATE_Z, "brass"),
            oval("plate_face", a - 0.006, b - 0.008, -t, -t - 0.002, PLATE_Z, "brass")]
    rosette = [(0.0, 0.0), (0.016, 0.0), (0.016, -0.003), (0.012, -0.007), (0.008, -0.009), (0.008, -0.012),
               (0.0, -0.012)]
    body.append(kit.lathe("rosette", rosette, (0, -t - 0.002, ARM_Z), axis="Y", segments=32, mat="brass"))
    screw = [(0.0, 0.0), (0.0032, 0.0), (0.0028, -0.0012), (0.0015, -0.002), (0.0, -0.0022)]
    for z in (PLATE_Z + b - 0.018, PLATE_Z - b + 0.018):
        body.append(kit.lathe("screw", screw, (0, -t - 0.002, z), axis="Y", segments=12, mat="brass"))

    # Arm: out from the rosette, a quarter bend up, straight to the gallery.
    y_bend = sy + BEND_R
    path = [(0.0, -t - 0.01, ARM_Z), (0.0, y_bend, ARM_Z)]
    path += [(0.0, y_bend - BEND_R * math.sin(math.radians(p)), ARM_Z + BEND_R - BEND_R * math.cos(math.radians(p)))
             for p in range(10, 91, 10)]
    path.append((0.0, sy, GALLERY_Z + 0.004))
    circle = [(ARM_R * math.cos(math.tau * k / 12), ARM_R * math.sin(math.tau * k / 12)) for k in range(12)]
    body.append(kit.moulding(circle, path, name="arm", mat="brass", up=(1, 0, 0)))
    gallery = [(0.0, 0.0), (0.009, 0.0), (0.012, 0.006), (0.012, 0.014), (0.016, 0.02), (0.019, 0.026), (0.019, 0.03),
               (0.0, 0.03)]
    body.append(kit.lathe("gallery", gallery, (sx, sy, GALLERY_Z), segments=32, mat="brass"))
    kit.join("fixture", body)

    bulb = [(0.0, 0.0), (0.006, 0.0), (0.008, 0.008), (0.016, 0.022), (0.019, 0.032), (0.017, 0.042), (0.01, 0.05),
            (0.0, 0.052)]
    kit.lathe("bulb_glass", bulb, (sx, sy, GALLERY_Z + 0.03), segments=24, mat="bulb")
    shade = [(0.016, 0.0), (0.02, 0.008), (0.03, 0.022), (0.041, 0.038), (0.049, 0.056), (0.053, 0.072),
             (0.0535, 0.079), (0.0515, 0.079), (0.051, 0.072), (0.047, 0.056), (0.039, 0.038), (0.028, 0.023),
             (0.018, 0.009), (0.0145, 0.002), (0.016, 0.0)]
    kit.lathe("tulip_shade", shade, (sx, sy, SHADE_Z), segments=40, mat="lantern_glass")

    kit.col("plate", (2 * a, 0.02, 2 * b), (0, -0.01, PLATE_Z))
    kit.col("arm", (0.012, -sy - 0.02, GALLERY_Z - ARM_Z + 0.03), (0, (sy - 0.02) / 2, (ARM_Z + GALLERY_Z + 0.03) / 2 - 0.006))
    kit.col("shade", (0.107, 0.107, 0.08), (sx, sy, SHADE_Z + 0.04))


def render():
    c = kit.Vector((0.0, -0.1, 0.03))
    return kit.render(ID, shots=("front", "three_quarter",
                                 ("side", c + kit.Vector((0.55, -0.05, 0.05)), c, 50),
                                 ("above", c + kit.Vector((0.15, -0.35, 0.45)), c, 50)))
