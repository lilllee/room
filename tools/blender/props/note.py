"""Note: one sheet of the clockmaker's notes. One model serves the four prefabs note1..note4 (PropModels.Build;
kit.SPEC_ALIASES maps the id `note` to the props.json entry note1).

    KIT_EXPORT_DIR=tools/blender/out/models tools/blender/run.sh note build check export render

Blender frame: metres, Z up, origin on the surface the note lies on. props.json note1: 0.16 x 0.01 x 0.12 m (Unity);
the 1 cm is the placeholder's click thickness, so the sheet is real paper (0.3 mm, kit.THIN_AXIS allows it) and only
its COL_ box keeps the full 1 cm, which keeps it easy to click.

A sheet that was folded in half and opened again: the crease (across the middle, along Y) lies on the surface and
each half rises a few degrees toward its edge, with the front right corner curling up a little more where a thumb
turned it. The written side (top) carries `note`, the sheet's own map (paper with lines of writing, baked by
kit/bake.py) laid on once: U across the 160 mm width, V up the 120 mm depth to 0.75 (the map's tile is the
sheet's width square). Underside and edges stay box-projected `paper`.
"""
import math

import bmesh

import kit

ID = "note"

SHEET = (0.16, 0.12)                 # x, y
THICK = 0.0003
RISE = math.radians(1.8)             # each half's lift away from the crease
CURL = (0.0016, 0.55, 0.45)          # corner curl: height, start (fraction of the half-width, -y half-depth)
GRID = (24, 12)                      # quads along x, y


def height(x, y):
    """The sheet's underside: on the surface along the crease, the halves rising toward the edges, one corner
    curled."""
    w, d = SHEET[0] / 2, SHEET[1] / 2
    z = abs(x) * math.tan(RISE)
    h, sx, sy = CURL
    u, v = max(0.0, (x / w - sx) / (1 - sx)), max(0.0, (-y / d - sy) / (1 - sy))
    return z + h * (u * v) ** 1.5


def sheet():
    nx, ny = GRID
    w, d = SHEET
    bm = bmesh.new()
    uv = bm.loops.layers.uv.new("UVMap")
    coords = [[(-w / 2 + w * i / nx, -d / 2 + d * j / ny) for j in range(ny + 1)] for i in range(nx + 1)]
    bot = [[bm.verts.new((x, y, height(x, y))) for x, y in row] for row in coords]
    top = [[bm.verts.new((x, y, height(x, y) + THICK)) for x, y in row] for row in coords]
    for i in range(nx):
        for j in range(ny):
            face = bm.faces.new((top[i][j], top[i + 1][j], top[i + 1][j + 1], top[i][j + 1]))
            face.material_index = 1
            for loop in face.loops:
                x, y = loop.vert.co.x, loop.vert.co.y
                loop[uv].uv = ((x + w / 2) / w, (y + d / 2) / w)
            bm.faces.new((bot[i][j + 1], bot[i + 1][j + 1], bot[i + 1][j], bot[i][j]))
    # The edges: walk the boundary once and close it with thin side faces.
    ring = [(i, 0) for i in range(nx)] + [(nx, j) for j in range(ny)] + \
           [(i, ny) for i in range(nx, 0, -1)] + [(0, j) for j in range(ny, 0, -1)]
    for k, (i, j) in enumerate(ring):
        a, b = ring[(k + 1) % len(ring)], (i, j)
        bm.faces.new((bot[b[0]][b[1]], bot[a[0]][a[1]], top[a[0]][a[1]], top[b[0]][b[1]]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    obj = kit.from_bmesh("sheet", bm, mat=["paper", "note"], origin=(0, 0, 0), box_uv=False)
    kit.uv_box(obj, faces=[p.index for p in obj.data.polygons if p.material_index == 0])
    return obj


def build():
    kit.root(ID)
    sheet()
    kit.col("note", (SHEET[0], SHEET[1], 0.01), (0, 0, 0.005))


def render():
    """The kit's three shots plus a low view across the crease (the sheet resting on the surface) and the curled
    corner."""
    from mathutils import Vector
    mid, corner = Vector((0.0, 0.0, 0.001)), Vector((0.07, -0.05, 0.002))
    return kit.render(ID, shots=("front", "three_quarter", "close",
                                 ("low", mid + Vector((0.02, -0.32, 0.012)), mid, 50),
                                 ("corner", corner + Vector((0.10, -0.12, 0.06)), corner, 60)))
