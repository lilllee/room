"""Desk lamp: a brass bench lamp with an iron reflector shade, on the workbench's back left corner.

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh desk_lamp build check export render

Blender frame: origin on the bench top at the base's centre, front faces -Y. Nothing moves. The room's spot
(props.json `lights`) sits at the bulb's centre inside the open shade: the bulb (own object, `bulb`: emissive, no
shadows) is the only mesh round it; the shade is a thin open shell, so it never encloses it.

Construction: turned iron base, brass collar and post, a swept brass arm bending over to the socket (tangent to
the shade's axis, aimed 35 deg forward of straight down), a brass socket with its switch key, an iron reflector
shade with a brass rolled rim.
"""
import math

import bmesh
from mathutils import Matrix, Vector

import kit

ID = "desk_lamp"

LIGHT = kit.to_blender((0, 0.4, -0.26))                     # props.json desk_lamp light
AIM = Vector((0.0, -math.sin(math.radians(35)), -math.cos(math.radians(35))))
SOCKET = LIGHT - 0.075 * AIM                                # back of the socket, end of the arm
ARM_R, POST_R = 0.0055, 0.008
BEND_R = -SOCKET.y / (1 + math.cos(math.radians(35)))       # arc from over the post to tangent with AIM
BEND_C = Vector((0.0, -BEND_R, SOCKET.z - BEND_R * math.sin(math.radians(35))))
POST_TOP = BEND_C.z


def revolve(name, profile, base, axis, mat, segments=32):
    """kit.lathe about any axis: profile [(radius, height along axis)] from `base`."""
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0.0, h)) for r, h in profile]
    for v0, v1 in zip(verts, verts[1:]):
        bm.edges.new((v0, v1))
    bmesh.ops.spin(bm, geom=bm.verts[:] + bm.edges[:], cent=(0, 0, 0), axis=(0, 0, 1), angle=math.tau,
                   steps=segments, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    turn = Vector((0, 0, 1)).rotation_difference(axis).to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=Matrix.Translation(base) @ turn, verts=bm.verts)
    return kit.from_bmesh(name, bm, mat=mat, origin=base)


def build():
    kit.root(ID)
    base = [(0.0, 0.0), (0.08, 0.0), (0.08, 0.007), (0.077, 0.011), (0.068, 0.015), (0.05, 0.022), (0.032, 0.029),
            (0.02, 0.033), (0.017, 0.038), (0.0, 0.038)]
    collar = [(0.0, 0.0), (0.016, 0.0), (0.016, 0.004), (0.012, 0.007), (0.0105, 0.016), (0.0, 0.016)]
    lamp = [kit.lathe("base", base, (0, 0, 0), segments=48, mat="iron"),
            kit.lathe("collar", collar, (0, 0, 0.037), segments=32, mat="brass"),
            kit.cyl("post", POST_R, POST_TOP - 0.05, (0, 0, (POST_TOP + 0.05) / 2), segments=20, bevel=0.0005,
                    mat="brass")]
    # Arm: from the post top over the bend to the socket, arriving along AIM.
    end = 180 - math.degrees(math.atan2(-AIM.y, -AIM.z))      # 145 deg: the arc's tangent there is AIM
    path = [(0.0, BEND_C.y + BEND_R * math.cos(math.radians(p)), BEND_C.z + BEND_R * math.sin(math.radians(p)))
            for p in [0, 15, 30, 45, 60, 75, 90, 105, 120, 133, end]]
    path = [(0.0, 0.0, POST_TOP - 0.01)] + path
    circle = [(ARM_R * math.cos(math.tau * k / 12), ARM_R * math.sin(math.tau * k / 12)) for k in range(12)]
    lamp.append(kit.moulding(circle, path, name="arm", mat="brass", up=(1, 0, 0)))
    socket = [(0.0, 0.0), (0.011, 0.0), (0.014, 0.004), (0.014, 0.026), (0.0165, 0.029), (0.0165, 0.031),
              (0.0, 0.031)]
    lamp.append(revolve("socket", socket, SOCKET, AIM, "brass"))
    key_at = SOCKET + 0.012 * AIM + Vector((0.016, 0, 0))
    lamp.append(kit.cyl("switch_key", 0.0025, 0.008, key_at, axis="X", segments=10, bevel=0.0003, mat="brass"))
    lamp.append(kit.box("switch_wing", (0.003, 0.012, 0.006), key_at + Vector((0.005, 0, 0)), bevel=0.0005,
                        segments=1, mat="brass"))
    shade = [(0.016, 0.012), (0.026, 0.018), (0.034, 0.030), (0.046, 0.060), (0.058, 0.090), (0.067, 0.112),
             (0.0695, 0.118), (0.0675, 0.118), (0.065, 0.112), (0.056, 0.090), (0.044, 0.060), (0.032, 0.031),
             (0.024, 0.020), (0.014, 0.0145), (0.016, 0.012)]
    lamp.append(revolve("shade", shade, SOCKET, AIM, "iron", segments=40))
    rim = [(0.066, 0.115), (0.0715, 0.115), (0.0725, 0.118), (0.0715, 0.121), (0.0675, 0.121), (0.066, 0.118),
           (0.066, 0.115)]
    lamp.append(revolve("shade_rim", rim, SOCKET, AIM, "brass", segments=40))
    kit.join("lamp", lamp)

    bulb = [(0.0, 0.03), (0.007, 0.03), (0.009, 0.038), (0.019, 0.055), (0.021, 0.068), (0.018, 0.08),
            (0.01, 0.088), (0.0, 0.09)]
    revolve("bulb_glass", bulb, SOCKET, AIM, "bulb", segments=24)

    kit.col("base", (0.16, 0.16, 0.05), (0, 0, 0.025))
    kit.col("post", (0.03, 0.03, POST_TOP - 0.05), (0, 0, (POST_TOP + 0.05) / 2))
    top = BEND_C.z + BEND_R + ARM_R
    kit.col("arm", (0.02, -SOCKET.y, top - POST_TOP), (0, SOCKET.y / 2, (top + POST_TOP) / 2))
    mouth = SOCKET + 0.12 * AIM
    lo = Vector((-0.075, mouth.y - 0.06, mouth.z - 0.045))
    hi = Vector((0.075, SOCKET.y + 0.02, SOCKET.z + 0.02))
    kit.col("shade", hi - lo, (hi + lo) / 2)


def render():
    return kit.render(ID, shots=("front", "three_quarter",
                                 ("side", Vector((0.75, -0.15, 0.3)), Vector((0, -0.12, 0.27)), 45),
                                 ("under_shade", LIGHT + Vector((0.12, -0.3, -0.25)), LIGHT, 45)))
