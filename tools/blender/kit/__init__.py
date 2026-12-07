"""Shared kit for the room's prop scripts (tools/blender/props/<id>.py), run in headless Blender by run.sh.

Frame: Blender world, Z up, metres. A prop's front faces -Y, +X is the viewer's right, and the origin is on the
floor in front of the wall. The FBX export maps Blender (x, y, z) to Unity (x, z, y), so props.json (Unity frame)
converts with to_blender(); spec(id) does that for a whole entry.

A prop script defines build() and uses:
    reset(scene_name)                       empty scene, metric units (run.sh calls it before build())
    root(id) -> Empty                       the prop's root; every kit object is parented under it
    mat(name) -> Material                   a materials.json entry; previews use the baked kit maps
    box(name, size, center, bevel=0.002, mat="walnut", segments=3)
    cyl(name, radius, depth, center, axis="Z", segments=32, bevel=0.001, mat="walnut")
    plank(name, length, width, thickness, center, axis="X", normal="Z", bevel=0.0015, mat="walnut")
    lathe(name, profile, center, axis="Z", segments=32, mat="walnut")       profile: [(radius, height), ...]
    moulding(profile, path, name="moulding", mat="walnut", closed=False, up=(0, 0, 1))
    decal(name, size, center, normal, mat, up=None)                       clue textures, UV 0..1 once
    from_bmesh(name, bm, mat="walnut", origin=None, smooth_angle=35)        your own geometry (world coords)
    rect(bm, w, h, y, z, x=0.0) -> [BMVert]  a front-facing w x h outline at depth y, for your own bmesh
    bevel_hard_edges(bm, width, segments=2, angle=30)   kit.box's bevel on your own bmesh, before from_bmesh
    join(name, objects) -> Object           merge objects into the first one
    shade(obj, angle=35)                    smooth with sharp edges above `angle`, flat faces stay flat
    uv_box(obj, metres_per_uv=None, grain=None)   box-projected UVs; 1 UV = the material's uv_metres (0.5 m)
    part(name, objects, pivot) -> Empty     a moving part (README name) with its pivot
    col(name, size, center, parent=None)    a COL_<name> box; Unity turns it into a BoxCollider
    spec(id), to_blender(v), to_unity(v)    props.json in the Blender frame
    check(id) -> list[str]                  every self-check; empty means pass
    export(id, out_dir=None)                Assets/Game/Art/Models/<id>.fbx
    render(id, shots=("front", "three_quarter", "close"))   tools/blender/out/<id>/<shot>.png

Sizes and centres are Blender world values (size = (x, y, z) extents). Shape helpers apply their bevel, shade and
box-project UVs, so an object is final when returned. Wood grain runs along U, so uv_box lays U along the
object's longest axis unless `grain` names one ("X", "Y" or "Z"); wallpaper always stays upright.
"""
import contextlib
import io
import json
import math
import os

import bmesh
import bpy
import numpy as np
from bpy_extras.io_utils import axis_conversion
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
BLENDER_DIR = os.path.dirname(HERE)
REPO = os.path.dirname(os.path.dirname(BLENDER_DIR))
MATERIALS_PATH = os.path.join(HERE, "materials.json")
SPEC_PATH = os.path.join(BLENDER_DIR, "spec", "props.json")
TEXTURES_DIR = os.path.join(REPO, "Assets", "Game", "Art", "Textures")
KIT_TEXTURES_DIR = os.path.join(TEXTURES_DIR, "kit")
MODELS_DIR = os.path.join(REPO, "Assets", "Game", "Art", "Models")
OUT_DIR = os.path.join(BLENDER_DIR, "out")

MODEL = "Model"          # collection holding the prop
STAGE = "Stage"          # preview rig; never exported, never checked
COL_PREFIX = "COL_"
DEFAULT_UV_METRES = 0.5
UPRIGHT = {"wallpaper"}  # textures with a fixed up: V follows world Z on vertical faces
SPEC_ALIASES = {"note": "note1"}   # one note model serves the prefabs note1..note4

SIZE_TOLERANCE = 0.10
THIN_AXIS = 0.03            # a props.json size below this is a placeholder thickness: the model may be thinner
THIN_OVER = 0.002           # ... and at most max(10 %, 2 mm) thicker
PIVOT_TOLERANCE = 0.005
BOTTOM_TOLERANCE = 0.005
COVER_MARGIN = 0.001     # a point closer than this to a box face does not count as covered
ESCAPE_RAYS = 128        # directions tried from a lamp's light position: shut in when none gets out
BUDGET_SMALL, BUDGET_LARGE, BUDGET_ROOM = 5000, 20000, 250000

# The aging decal atlas (materials.json `aging`, baked by bake.py): AGING_SIZE px square; each region is
# (x0, y0, x1, y1) in pixels (y up from V = 0) and the (width, height) in metres it is drawn at. Regions keep a gutter
# of bare pixels between them. Prop scripts map their decal quads into a region with aging_uv().
AGING_SIZE = 2048
AGING = {
    "top": (0, 0, 2048, 384, 12.0, 0.6),             # under the cornice; 12 m: two walls' worth
    "low": (0, 400, 2048, 656, 12.0, 0.4),           # above the dado rail
    "skirting": (0, 672, 2048, 800, 6.0, 0.15),      # the skirting's face
    "floor_edge": (0, 816, 2048, 912, 12.0, 0.12),   # the floor along the skirting
    "corner0": (8, 928, 248, 1952, 0.3, 2.1),        # a room corner, x = 0 at the corner
    "corner1": (264, 928, 504, 1952, 0.3, 2.1),
    "corner2": (520, 928, 760, 1952, 0.3, 2.1),
    "corner3": (776, 928, 1016, 1952, 0.3, 2.1),
    "plume": (1032, 928, 1528, 1952, 0.7, 0.85),     # above a lamp, y = 0 just above it
    "ceiling_soot": (1544, 928, 2040, 1424, 1.0, 1.0),
    "wear": (1544, 1440, 2040, 1936, 1.6, 1.6),      # a worn floor patch; streaks along x
    "oil0": (8, 1968, 80, 2040, 0.12, 0.12),         # oil stains on cloth
    "oil1": (96, 1968, 168, 2040, 0.12, 0.12),
    "oil2": (184, 1968, 256, 2040, 0.12, 0.12),
    "oil3": (272, 1968, 344, 2040, 0.12, 0.12),
}


def aging_uv(region, s, t):
    """Atlas UV of the point (s, t) in 0..1 across `region` of AGING (s along its width, t up its height), kept half
    a pixel inside the region so filtering never reads the gutter."""
    x0, y0, x1, y1, _, _ = AGING[region]
    m = 0.5
    return ((x0 + m + s * (x1 - x0 - 2 * m)) / AGING_SIZE, (y0 + m + t * (y1 - y0 - 2 * m)) / AGING_SIZE)


_cache = {}


# ---------- tables ----------

def table():
    """materials.json as {name: entry}."""
    if "table" not in _cache:
        with open(MATERIALS_PATH) as f:
            _cache["table"] = {e["name"]: e for e in json.load(f)["materials"]}
    return _cache["table"]


def props():
    """props.json as written by Unity (prop-local Unity frame)."""
    if "props" not in _cache:
        with open(SPEC_PATH) as f:
            _cache["props"] = json.load(f)
    return _cache["props"]


def spec_key(prop_id):
    return SPEC_ALIASES.get(prop_id, prop_id)


def to_blender(v):
    """Unity prop frame (x right, y up, z toward the wall) to Blender (x right, y toward the wall, z up)."""
    return Vector((v[0], v[2], v[1]))


def to_unity(v):
    return Vector((v[0], v[2], v[1]))


def spec(prop_id, source=None):
    """The props.json entry for `prop_id` in the Blender frame (sizes stay positive)."""
    e = (source or props())[spec_key(prop_id)]
    return {
        "size": to_blender(e["size"]),
        "center": to_blender(e["center"]),
        "small": e.get("small", False),
        "parts": {n: {"pivot": to_blender(p["pivot"]), "center": to_blender(p["center"]),
                      "size": to_blender(p["size"])} for n, p in e.get("parts", {}).items()},
        "anchors": {n: to_blender(a) for n, a in e.get("anchors", {}).items()},
        "lights": [to_blender(p) for p in e.get("lights", [])],
    }


def _entry(name):
    return table()[name]


def _uv_metres(name):
    return _entry(name).get("uv_metres", DEFAULT_UV_METRES) if name in table() else DEFAULT_UV_METRES


def _emissive(entry):
    return any(c != 0 for c in entry["emission"])


def _srgb_to_linear(c):
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


# ---------- scene ----------

def reset(scene_name):
    """Empty the file and leave one scene named `scene_name` with metric units and an empty Model collection."""
    scene = bpy.context.window.scene if bpy.context.window else bpy.context.scene
    for other in [s for s in bpy.data.scenes if s != scene]:
        bpy.data.scenes.remove(other)
    for collection in (bpy.data.objects, bpy.data.meshes, bpy.data.materials, bpy.data.images, bpy.data.lights,
                       bpy.data.cameras, bpy.data.curves, bpy.data.collections):
        for block in list(collection):
            collection.remove(block)
    scene.name = scene_name
    scene.unit_settings.system = "METRIC"
    scene.unit_settings.scale_length = 1.0
    scene.unit_settings.length_unit = "METERS"
    _collection()
    return scene


def _scene():
    return bpy.context.scene


def _collection(name=MODEL):
    col = bpy.data.collections.get(name)
    if col is None:
        col = bpy.data.collections.new(name)
    if col.name not in _scene().collection.children:
        _scene().collection.children.link(col)
    return col


def _root():
    return next((o for o in bpy.data.objects if o.get("kit_root")), None)


def _world(obj):
    """World matrix from the parent chain, without waiting for a depsgraph update."""
    if obj.parent is None:
        return obj.matrix_basis.copy()
    return _world(obj.parent) @ obj.matrix_parent_inverse @ obj.matrix_basis


def _set_parent(obj, parent):
    """Parent keeping the world transform, with an identity parent-inverse (clean local values in the FBX)."""
    world = _world(obj)
    obj.parent = parent
    obj.matrix_parent_inverse = Matrix.Identity(4)
    obj.matrix_basis = (_world(parent).inverted() @ world) if parent else world


def _descendants(obj):
    out = []
    for child in obj.children:
        out.append(child)
        out.extend(_descendants(child))
    return out


def root(prop_id):
    """The prop's root Empty at the origin. Objects made before it are adopted."""
    existing = bpy.data.objects.get(prop_id)
    if existing is not None and existing.get("kit_root"):
        return existing
    obj = bpy.data.objects.new(prop_id, None)
    obj.empty_display_type = "PLAIN_AXES"
    obj.empty_display_size = 0.1
    obj["kit_root"] = True
    _collection().objects.link(obj)
    for orphan in list(_collection().objects):
        if orphan is not obj and orphan.parent is None:
            _set_parent(orphan, obj)
    return obj


# ---------- materials ----------

def _image(path, non_color):
    img = bpy.data.images.load(path, check_existing=True)
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    img.alpha_mode = "CHANNEL_PACKED"
    return img


def mat(name):
    """The material `name` from materials.json (KeyError when the table has no such entry). Preview shading follows
    Unity's: baked kit albedo (smoothness in alpha) and normal when they exist, else the table values."""
    entry = _entry(name)
    m = bpy.data.materials.get(name)
    if m is not None and m.get("kit"):
        return m
    if m is None:
        m = bpy.data.materials.new(name)
    m["kit"] = True
    nt = m.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    out = N("ShaderNodeOutputMaterial")
    bsdf = N("ShaderNodeBsdfPrincipled")
    L(bsdf.outputs["BSDF"], out.inputs["Surface"])
    color = [_srgb_to_linear(c) for c in entry["color"]]
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Metallic"].default_value = entry["metallic"]
    bsdf.inputs["Roughness"].default_value = 1 - entry["smoothness"]

    albedo = os.path.join(KIT_TEXTURES_DIR, name + "_albedo.png")
    coverage = clue = None
    if entry["maps"] and os.path.exists(albedo):
        tex = N("ShaderNodeTexImage")
        tex.image = _image(albedo, non_color=False)
        L(tex.outputs["Color"], bsdf.inputs["Base Color"])
        if is_decal(entry):
            coverage = tex.outputs["Alpha"]
        else:
            rough = N("ShaderNodeMath")
            rough.operation = "SUBTRACT"
            rough.inputs[0].default_value = 1.0
            L(tex.outputs["Alpha"], rough.inputs[1])
            L(rough.outputs[0], bsdf.inputs["Roughness"])
    elif not entry["maps"] and entry.get("texture"):
        tex = clue = N("ShaderNodeTexImage")
        tex.image = _image(os.path.join(TEXTURES_DIR, entry["texture"] + ".png"), non_color=False)
        tint = N("ShaderNodeMix")
        tint.data_type = "RGBA"
        tint.blend_type = "MULTIPLY"
        tint.inputs["Factor"].default_value = 1.0
        L(tex.outputs["Color"], tint.inputs["A"])
        tint.inputs["B"].default_value = (*color, 1)
        L(tint.outputs["Result"], bsdf.inputs["Base Color"])
        if entry.get("cutout"):
            clip = N("ShaderNodeMath")
            clip.operation = "GREATER_THAN"
            clip.inputs[1].default_value = 0.5
            L(tex.outputs["Alpha"], clip.inputs[0])
            L(clip.outputs[0], bsdf.inputs["Alpha"])
            m.surface_render_method = "DITHERED"

    normal_name = name if entry["maps"] else entry.get("normal", "")
    normal = os.path.join(KIT_TEXTURES_DIR, normal_name + "_normal.png") if normal_name else ""
    if normal and os.path.exists(normal):
        tex = N("ShaderNodeTexImage")
        tex.image = _image(normal, non_color=True)
        nmap = N("ShaderNodeNormalMap")
        L(tex.outputs["Color"], nmap.inputs["Color"])
        L(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    if entry.get("transparent"):
        m.surface_render_method = "BLENDED"
        m.use_backface_culling = True       # Unity's Lit culls back faces: one layer of glass, not two
        if is_decal(entry):
            # A decal: the baked alpha (times the table alpha) is coverage of all its shading (MaterialKit turns
            # URP's "preserve specular" off for it).
            if coverage is not None:
                scale = N("ShaderNodeMath")
                scale.operation = "MULTIPLY"
                scale.inputs[1].default_value = entry["alpha"]
                L(coverage, scale.inputs[0])
                L(scale.outputs[0], bsdf.inputs["Alpha"])
            else:
                bsdf.inputs["Alpha"].default_value = entry["alpha"]
        else:
            # Glass, as URP draws it with "preserve specular": alpha weighs the diffuse part over what lies behind,
            # the highlight is added at full strength. (Principled's own alpha would scale the highlight too.)
            diffuse = N("ShaderNodeBsdfDiffuse")
            diffuse.inputs["Color"].default_value = (*color, 1)
            glass = N("ShaderNodeMixShader")
            glass.inputs["Fac"].default_value = entry["alpha"]
            behind = N("ShaderNodeBsdfTransparent").outputs["BSDF"]
            if entry.get("dust_film"):
                behind = _dust_film(N, L, entry["alpha"], glass.inputs["Fac"], behind)
            L(behind, glass.inputs[1])
            L(diffuse.outputs["BSDF"], glass.inputs[2])
            bsdf.inputs["Base Color"].default_value = (0, 0, 0, 1)    # the Principled carries the highlight only
            add = N("ShaderNodeAddShader")
            L(glass.outputs["Shader"], add.inputs[0])
            L(bsdf.outputs["BSDF"], add.inputs[1])
            L(add.outputs["Shader"], out.inputs["Surface"])
    if _emissive(entry):
        glow = [c ** 2.2 for c in entry["emission"]]
        bsdf.inputs["Emission Color"].default_value = (*glow, 1)
        bsdf.inputs["Emission Strength"].default_value = 1.0
        if entry.get("emission_map") and clue is not None:      # as Unity: _EmissionMap times _EmissionColor
            lit = N("ShaderNodeMix")
            lit.data_type = "RGBA"
            lit.blend_type = "MULTIPLY"
            lit.inputs["Factor"].default_value = 1.0
            L(clue.outputs["Color"], lit.inputs["A"])
            lit.inputs["B"].default_value = (*glow, 1)
            L(lit.outputs["Result"], bsdf.inputs["Emission Color"])
    return m


def _dust_film(N, L, alpha, share, behind):
    """Workshop/DustyGlass's two terms in a preview (materials.json "dust_film"): seen at an angle theta the film's
    share is 1 - (1 - alpha)^(1 / cos theta), fed to `share`; and the glass passes only what it does not reflect
    (Fresnel, IOR 1.5; the reflection itself is the Principled's). Returns `behind` dimmed by that."""
    geo = N("ShaderNodeNewGeometry")
    cos = N("ShaderNodeVectorMath")
    cos.operation = "DOT_PRODUCT"
    L(geo.outputs["Normal"], cos.inputs[0])
    L(geo.outputs["Incoming"], cos.inputs[1])
    nv = N("ShaderNodeMath")
    nv.operation = "MAXIMUM"           # never quite edge-on, as in the shader
    nv.inputs[1].default_value = 0.05
    L(cos.outputs["Value"], nv.inputs[0])
    crossings = N("ShaderNodeMath")
    crossings.operation = "DIVIDE"
    crossings.inputs[0].default_value = 1.0
    L(nv.outputs[0], crossings.inputs[1])
    kept = N("ShaderNodeMath")
    kept.operation = "POWER"
    kept.inputs[0].default_value = 1 - alpha
    L(crossings.outputs[0], kept.inputs[1])
    film = N("ShaderNodeMath")
    film.operation = "SUBTRACT"
    film.inputs[0].default_value = 1.0
    L(kept.outputs[0], film.inputs[1])
    L(film.outputs[0], share)
    fresnel = N("ShaderNodeFresnel")
    fresnel.inputs["IOR"].default_value = 1.5
    black = N("ShaderNodeEmission")
    black.inputs["Strength"].default_value = 0.0
    dim = N("ShaderNodeMixShader")
    L(fresnel.outputs["Fac"], dim.inputs["Fac"])
    L(behind, dim.inputs[1])
    L(black.outputs["Emission"], dim.inputs[2])
    return dim.outputs["Shader"]


def is_decal(entry):
    """An entry marked "decal" (transparent, with baked maps): laid over another surface; its albedo's alpha is
    coverage. A transparent textured entry without the mark is glass."""
    return bool(entry.get("decal"))


def _as_mat(m):
    return m if isinstance(m, bpy.types.Material) else mat(m)


# ---------- objects ----------

def _object(name, bm, mats, origin=Vector()):
    """An object from a bmesh built in world space, with its origin at `origin`, under the root."""
    bmesh.ops.translate(bm, vec=-Vector(origin), verts=bm.verts)
    mesh = bpy.data.meshes.new(name)
    bm.to_mesh(mesh)
    bm.free()
    obj = bpy.data.objects.new(name, mesh)
    obj.location = origin
    _collection().objects.link(obj)
    for m in mats:
        mesh.materials.append(_as_mat(m))
    r = _root()
    if r is not None:
        _set_parent(obj, r)
    return obj


def _apply_modifiers(obj):
    if not obj.modifiers:
        return
    vl = bpy.context.view_layer
    vl.update()
    dg = vl.depsgraph
    mesh = bpy.data.meshes.new_from_object(obj.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    old = obj.data
    name = old.name
    obj.modifiers.clear()
    obj.data = mesh
    bpy.data.meshes.remove(old)
    mesh.name = name


def _bevel(obj, width, segments):
    if width <= 0:
        return
    mod = obj.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    mod.angle_limit = math.radians(30)
    mod.use_clamp_overlap = True
    _apply_modifiers(obj)


def shade(obj, angle=35.0):
    """Smooth shading with edges sharper than `angle` kept hard; face-area weighted normals keep flat faces flat
    next to bevels."""
    me = obj.data
    me.shade_smooth()
    me.set_sharp_from_angle(angle=math.radians(angle))
    mod = obj.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    mod.mode = "FACE_AREA"
    mod.weight = 50
    mod.keep_sharp = True
    _apply_modifiers(obj)


def _finish(obj, bevel, segments, grain=None, angle=35.0):
    _bevel(obj, bevel, segments)
    shade(obj, angle)
    uv_box(obj, grain=grain)
    return obj


def box(name, size, center, bevel=0.002, mat="walnut", segments=3):
    """A box of `size` (x, y, z) centred on `center`, its origin at the centre, edges bevelled by `bevel`."""
    size = Vector(size)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    obj = _object(name, bm, [mat], origin=Vector(center))
    return _finish(obj, min(bevel, 0.45 * min(size)), segments)


def _axis_matrix(axis):
    return {"X": Matrix.Rotation(math.pi / 2, 4, "Y"), "Y": Matrix.Rotation(-math.pi / 2, 4, "X"),
            "Z": Matrix.Identity(4)}[axis]


def cyl(name, radius, depth, center, axis="Z", segments=32, bevel=0.001, mat="walnut"):
    """A cylinder along `axis` centred on `center`, its cap edges bevelled."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=segments, radius1=radius, radius2=radius,
                          depth=depth)
    bmesh.ops.transform(bm, matrix=_axis_matrix(axis), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    obj = _object(name, bm, [mat], origin=Vector(center))
    return _finish(obj, min(bevel, 0.45 * min(radius, depth / 2)), 2, grain=axis)


def plank(name, length, width, thickness, center, axis="X", normal="Z", bevel=0.0015, mat="walnut"):
    """A board: `length` along `axis` (the grain), `thickness` along `normal`, `width` along the third axis."""
    axes = "XYZ"
    if axis == normal:
        raise ValueError("plank axis and normal must differ")
    size = [0.0, 0.0, 0.0]
    size[axes.index(axis)] = length
    size[axes.index(normal)] = thickness
    size[3 - axes.index(axis) - axes.index(normal)] = width
    obj = box(name, size, center, bevel=bevel, mat=mat)
    uv_box(obj, grain=axis)
    return obj


def lathe(name, profile, center, axis="Z", segments=32, mat="walnut"):
    """A turned part: `profile` [(radius, height), ...] from bottom to top spun around `axis` through `center`.
    Points with radius 0 close the ends."""
    bm = bmesh.new()
    verts = [bm.verts.new((r, 0.0, h)) for r, h in profile]
    for a, b in zip(verts, verts[1:]):
        bm.edges.new((a, b))
    bmesh.ops.spin(bm, geom=bm.verts[:] + bm.edges[:], cent=(0, 0, 0), axis=(0, 0, 1), angle=2 * math.pi,
                   steps=segments, use_merge=True)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=1e-7)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bmesh.ops.transform(bm, matrix=_axis_matrix(axis), verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    obj = _object(name, bm, [mat], origin=Vector(center))
    return _finish(obj, 0, 0, grain=axis)


def moulding(profile, path, name="moulding", mat="walnut", closed=False, up=(0, 0, 1)):
    """Sweep a closed `profile` [(x, y), ...] along `path` [(x, y, z), ...] with mitred corners.

    Profile x points to the right of the direction of travel (seen from the tip of `up`, i.e. from above for the
    default up) and profile y along `up`. `up` must be perpendicular to every path segment: the default
    suits skirting and cornices; a picture frame in the XZ plane uses up=(0, -1, 0). UVs run along the path so
    the grain follows the moulding; the density is the material's uv_metres."""
    up = Vector(up).normalized()
    pts = [Vector(p) for p in path]
    n = len(pts)
    segs = [(pts[(i + 1) % n] - pts[i]).normalized() for i in range(n if closed else n - 1)]

    def side(t):
        return t.cross(up).normalized()

    rings = []
    bm = bmesh.new()
    for i, p in enumerate(pts):
        t_in = segs[i - 1] if (i > 0 or closed) else None
        t_out = segs[i] if (i < len(segs)) else None
        if t_in is None:
            m = side(t_out)
        elif t_out is None:
            m = side(t_in)
        else:
            s0, s1 = side(t_in), side(t_out)
            m = (s0 + s1) / (1 + s0.dot(s1))
        rings.append([bm.verts.new(p + m * x + up * y) for x, y in profile])
    # Distance along the path (centreline) and around the profile, for UVs.
    along = [0.0]
    for i in range(1, n + (1 if closed else 0)):
        along.append(along[-1] + (pts[i % n] - pts[i - 1]).length)
    around = [0.0]
    k = len(profile)
    for j in range(1, k + 1):
        a, b = profile[j - 1], profile[j % k]
        around.append(around[-1] + math.hypot(b[0] - a[0], b[1] - a[1]))
    metres = _uv_metres(_as_mat(mat).name)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    count = n if closed else n - 1
    for i in range(count):
        r0, r1 = rings[i], rings[(i + 1) % n]
        for j in range(k):
            jn = (j + 1) % k
            face = bm.faces.new((r0[j], r0[jn], r1[jn], r1[j]))
            for loop, (s, q) in zip(face.loops, ((i, j), (i, j + 1), (i + 1, j + 1), (i + 1, j))):
                loop[uv_layer].uv = (along[s] / metres, around[q] / metres)
    caps = []
    if not closed:
        caps = [bm.faces.new(list(reversed(rings[0]))), bm.faces.new(rings[-1])]
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    if caps:
        bmesh.ops.triangulate(bm, faces=caps, quad_method="BEAUTY", ngon_method="EAR_CLIP")
    obj = _object(name, bm, [mat])
    shade(obj)
    _uv_box_faces(obj, [p.index for p in obj.data.polygons if len(p.vertices) == 3], None, None)
    return obj


def decal(name, size, center, normal, mat, up=None):
    """A flat (w, h) quad facing `normal` with UVs 0..1 once, for clue textures. Texture up follows `up`
    (default world +Z, or +Y on a horizontal decal so it reads from the front). Offset it ~0.3 mm off its
    surface yourself."""
    n = Vector(normal).normalized()
    upv = Vector(up) if up is not None else (Vector((0, 1, 0)) if abs(n.z) > 0.9 else Vector((0, 0, 1)))
    right = upv.cross(n).normalized()
    upv = n.cross(right).normalized()
    w, h = size
    c = Vector(center)
    bm = bmesh.new()
    corners = [c - right * w / 2 - upv * h / 2, c + right * w / 2 - upv * h / 2,
               c + right * w / 2 + upv * h / 2, c - right * w / 2 + upv * h / 2]
    face = bm.faces.new([bm.verts.new(p) for p in corners])
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(face.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop[uv_layer].uv = uv
    obj = _object(name, bm, [mat], origin=c)
    obj.data.shade_flat()
    return obj


def rect(bm, w, h, y, z, x=0.0):
    """Four new verts of a w x h rectangle in the XZ plane at depth `y`, centred on (x, z): bottom-left,
    bottom-right, top-right, top-left as seen from the front. Rings of two rects make frames and openings."""
    return [bm.verts.new((x + sx * w / 2, y, z + sz * h / 2)) for sx, sz in ((-1, -1), (1, -1), (1, 1), (-1, 1))]


def bevel_hard_edges(bm, width, segments=2, angle=30.0):
    """Bevel every edge of `bm` sharper than `angle` degrees by `width` (kit.box's rule) and leave flatter edges
    alone; normals are recalculated first, so build a closed mesh. New faces take the material of the faces they
    join (bmesh.ops.bevel's own default puts them on slot 0)."""
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    edges = [e for e in bm.edges if e.is_manifold and e.calc_face_angle(0.0) > math.radians(angle)]
    verts = list({v for e in edges for v in e.verts})
    bmesh.ops.bevel(bm, geom=edges + verts, offset=width, offset_type="OFFSET", segments=segments, profile=0.5,
                    affect="EDGES", clamp_overlap=True, material=-1)


def from_bmesh(name, bm, mat="walnut", origin=None, smooth_angle=35.0, box_uv=True):
    """Wrap your own bmesh (world coordinates) as a kit object: under the root, shaded and box-UV'd. Assign
    per-face material indices in the bmesh and pass a list of materials to use several. box_uv=False keeps the
    bmesh's own UV layer (sheets and decals that map one texture once)."""
    mats = mat if isinstance(mat, (list, tuple)) else [mat]
    obj = _object(name, bm, mats, origin=Vector(origin) if origin is not None else Vector())
    shade(obj, smooth_angle)
    if box_uv:
        uv_box(obj)
    return obj


def join(name, objects):
    """Merge `objects` into the first one (kept origin, parent and UVs), renamed `name`; reshaded."""
    target = objects[0]
    for o in objects:
        _apply_modifiers(o)
        for m in o.data.materials:
            if m.name not in target.data.materials:
                target.data.materials.append(m)
    inv = _world(target).inverted()
    bm = bmesh.new()
    for o in objects:
        me = o.data.copy()
        remap = [target.data.materials.find(m.name) for m in o.data.materials]
        for poly in me.polygons:
            poly.material_index = remap[poly.material_index] if remap else 0
        me.transform(inv @ _world(o))
        bm.from_mesh(me)
        bpy.data.meshes.remove(me)
    bm.to_mesh(target.data)
    bm.free()
    for o in objects[1:]:
        me = o.data
        bpy.data.objects.remove(o)
        if me.users == 0:
            bpy.data.meshes.remove(me)
    target.name = target.data.name = name
    shade(target)
    return target


# ---------- UVs ----------

_PLANES = {0: (1, 2), 1: (0, 2), 2: (0, 1)}


def uv_box(obj, metres_per_uv=None, grain=None, faces=None):
    """Box-project UVs in world space: each face onto the plane of its dominant normal axis, 1 UV unit =
    `metres_per_uv` (default: each face material's uv_metres, else 0.5 m). U (the wood grain) follows `grain`
    ("X", "Y", "Z"; default the object's longest axis) where the face plane contains it. Textures are never
    mirrored: U runs to the right as seen from outside the face. Wallpaper keeps V on world up. `faces` (polygon
    indices) limits it to those faces, keeping the others' own UVs."""
    _uv_box_faces(obj, range(len(obj.data.polygons)) if faces is None else faces, metres_per_uv, grain)


def _uv_box_faces(obj, faces, metres_per_uv, grain):
    me = obj.data
    layer = me.uv_layers.get("UVMap") or me.uv_layers.new(name="UVMap")
    me.uv_layers.active = layer
    mw = _world(obj)
    nm = mw.to_3x3().inverted().transposed()
    co = [mw @ v.co for v in me.vertices]
    if grain is None:
        lo = [min(c[i] for c in co) for i in range(3)] if co else [0, 0, 0]
        hi = [max(c[i] for c in co) for i in range(3)] if co else [0, 0, 0]
        g = max(range(3), key=lambda i: hi[i] - lo[i])
    else:
        g = "XYZ".index(grain.upper())
    names = [m.name if m else "" for m in me.materials]
    for fi in faces:
        poly = me.polygons[fi]
        n = (nm @ poly.normal).normalized()
        d = max(range(3), key=lambda i: abs(n[i]))
        a, b = _PLANES[d]
        name = names[poly.material_index] if names else ""
        if name in UPRIGHT and d != 2:
            u_ax, v_ax = a, b
        elif g in (a, b):
            u_ax, v_ax = g, (b if g == a else a)
        else:
            u_ax, v_ax = a, b
        eu, ev = Vector((0, 0, 0)), Vector((0, 0, 0))
        eu[u_ax], ev[v_ax] = 1, 1
        su, sv = 1.0, 1.0
        if eu.cross(ev).dot(n) < 0:
            if d != 2:
                su = -1.0      # vertical face: keep V up, run U the other way
            else:
                sv = -1.0
        metres = metres_per_uv or _uv_metres(name)
        for li in poly.loop_indices:
            c = co[me.loops[li].vertex_index]
            layer.data[li].uv = (su * c[u_ax] / metres, sv * c[v_ax] / metres)


# ---------- parts and colliders ----------

def _resolve(obj):
    return bpy.data.objects[obj] if isinstance(obj, str) else obj


def part(name, objects, pivot):
    """Parent `objects` (meshes or other parts) under a new Empty `name` placed at `pivot` (world), itself under
    the root. Objects keep their world placement. The name must be free."""
    if bpy.data.objects.get(name) is not None:
        raise ValueError(f"part name '{name}' is already used by another object; rename that object")
    empty = bpy.data.objects.new(name, None)
    empty.empty_display_type = "ARROWS"
    empty.empty_display_size = 0.05
    empty.location = Vector(pivot)
    empty["kit_part"] = True
    _collection().objects.link(empty)
    r = _root()
    if r is not None:
        _set_parent(empty, r)
    for o in objects:
        _set_parent(_resolve(o), empty)
    return empty


def col(name, size, center, parent=None):
    """A collision box `COL_<name>` of `size` centred on `center` (world), under `parent` (a part, or the root
    when None). Hidden in renders; Unity turns it into a BoxCollider and drops the mesh. Keep it axis-aligned in
    its parent's frame, wrap only its owner's mesh, and leave container openings free."""
    size = Vector(size)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    bmesh.ops.scale(bm, vec=size, verts=bm.verts)
    bmesh.ops.translate(bm, vec=Vector(center), verts=bm.verts)
    obj = _object(COL_PREFIX + name, bm, [], origin=Vector(center))
    if parent is not None:
        _set_parent(obj, _resolve(parent))
    obj.hide_render = True
    obj.display_type = "WIRE"
    obj["kit_col"] = True
    return obj


def _is_col(obj):
    return obj.name.startswith(COL_PREFIX)


# ---------- measuring ----------

def _evaluated(objs, with_polys=False):
    """[(obj, world vertices as (n, 3) array, triangle count, polygons or None)] from the evaluated meshes."""
    vl = bpy.context.view_layer
    vl.update()
    dg = vl.depsgraph
    out = []
    for o in objs:
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        n = len(me.vertices)
        co = np.empty(n * 3, dtype=np.float64)
        me.vertices.foreach_get("co", co)
        co = co.reshape(n, 3)
        mw = np.array(o.matrix_world)
        world = co @ mw[:3, :3].T + mw[:3, 3] if n else co
        me.calc_loop_triangles()
        polys = [tuple(p.vertices) for p in me.polygons] if with_polys else None
        out.append((o, world, len(me.loop_triangles), polys))
        ev.to_mesh_clear()
    return out


def _owner(obj, part_names):
    p = obj.parent
    while p is not None:
        if p.name in part_names:
            return p.name
        p = p.parent
    return None


def _inside(point, lo, hi, margin=COVER_MARGIN):
    return all(lo[i] + margin < point[i] < hi[i] - margin for i in range(3))


def _sphere(n):
    """`n` unit vectors spread evenly over the sphere (a Fibonacci lattice)."""
    turn = math.pi * (3 - math.sqrt(5))
    out = []
    for i in range(n):
        z = 1 - (2 * i + 1) / n
        r = math.sqrt(1 - z * z)
        out.append(Vector((r * math.cos(turn * i), r * math.sin(turn * i), z)))
    return out


def _shut_in(point, tree, owners):
    """Names of the objects that shut `point` in: every ray from it hits the meshes in `tree`, so no light gets
    out (empty when one escapes). `owners` maps a polygon index in the tree to its object's name. A ray test, not
    a ray-crossing count: kit props join overlapping solids, whose internal faces make crossing parity wrong."""
    names = set()
    for d in _sphere(ESCAPE_RAYS):
        loc, _n, index, _dist = tree.ray_cast(Vector(point), d)
        if loc is None:
            return []
        names.add(owners[index])
    return sorted(names)


def _fmt(v):
    return "(" + ", ".join(f"{c:.3f}" for c in v) + ")"


def check(prop_id, spec=None):
    """Every self-check from the plan's Global Constraints; returns problems (empty = pass).

    Against props.json (or `spec`, a dict shaped like it): outer size within 10 % and centred within 10 %
    (front/back and sideways); on a thin axis (spec under 3 cm, a placeholder thickness) any thinner size up to
    max(10 %, 2 mm) over, centred anywhere inside the placeholder's slab; bottom within 5 mm of the spec bottom (floating / sinking), each spec part present
    with its pivot within 5 mm, triangle budget (5000 small, 250000 room_shell, else 20000), material slots
    named in materials.json, emissive materials alone on their object, UVs on textured objects, every part and
    the body owning COL_ boxes, COL_ boxes covering no other clickable part's centre nor an anchored item, light
    positions not shut in by shadow-casting meshes (some ray from each gets out), and nothing outside the root."""
    source = spec if spec is not None else props()
    key = spec_key(prop_id)
    if key not in source:
        return [f"{prop_id}: no entry '{key}' in props.json"]
    s = source[key]
    r = bpy.data.objects.get(prop_id)
    if r is None or not r.get("kit_root"):
        return [f"{prop_id}: no root object named '{prop_id}' (call kit.root('{prop_id}') first)"]
    problems = []
    tbl = table()
    tree = _descendants(r)
    in_tree = set(tree)
    meshes = [o for o in tree if o.type == "MESH" and not _is_col(o)]
    cols = [o for o in tree if o.type == "MESH" and _is_col(o)]
    stage = bpy.data.collections.get(STAGE)
    stage_objs = set(stage.all_objects) if stage else set()
    for o in _scene().objects:
        if o.type == "MESH" and o not in in_tree and o not in stage_objs:
            problems.append(f"{o.name}: mesh not under the root '{prop_id}'; it would be left out of the export")

    for o in meshes:
        slots = [sl.material for sl in o.material_slots]
        if not slots:
            problems.append(f"{o.name}: has no material")
            continue
        names = []
        for m in slots:
            if m is None:
                problems.append(f"{o.name}: empty material slot")
            elif m.name not in tbl:
                problems.append(f"{o.name}: material '{m.name}' is not in materials.json")
            else:
                names.append(m.name)
        unique = sorted(set(names))
        glowing = [n for n in unique if _emissive(tbl[n])]
        if glowing and len(unique) > 1:
            others = [n for n in unique if n not in glowing]
            problems.append(f"{o.name}: emissive material {', '.join(glowing)} shares the object with "
                            f"{', '.join(others) or 'another emissive'}; put it on an object of its own")
        textured = [n for n in unique if tbl[n]["maps"] or tbl[n].get("texture") or tbl[n].get("normal")]
        if textured and not o.data.uv_layers:
            problems.append(f"{o.name}: uses {', '.join(textured)} but has no UV map (call kit.uv_box)")

    evaluated = _evaluated(meshes)
    if not evaluated:
        problems.append(f"{prop_id}: no visible meshes under the root")
        return problems
    allv = np.vstack([w for _, w, _, _ in evaluated if len(w)])
    lo, hi = Vector(allv.min(axis=0)), Vector(allv.max(axis=0))
    got_size, got_center = to_unity(hi - lo), to_unity((hi + lo) / 2)
    want_size, want_center = Vector(s["size"]), Vector(s["center"])
    for i, axis in enumerate("XYZ"):
        if want_size[i] < THIN_AXIS:
            over = max(SIZE_TOLERANCE * want_size[i], THIN_OVER)
            if got_size[i] - want_size[i] > over + 1e-6:
                problems.append(f"size: Unity {axis} {got_size[i]:.4f} m vs spec {want_size[i]:.4f} m (thin axis: "
                                f"any thinner, at most {over * 1000:.1f} mm thicker)")
        elif abs(got_size[i] - want_size[i]) > SIZE_TOLERANCE * want_size[i] + 1e-6:
            problems.append(f"size: Unity {axis} {got_size[i]:.4f} m vs spec {want_size[i]:.4f} m "
                            f"(limit ±{SIZE_TOLERANCE:.0%})")
    for i, axis in ((0, "X"), (2, "Z")):
        limit = SIZE_TOLERANCE * want_size[i]
        if want_size[i] < THIN_AXIS:
            limit += max(0.0, want_size[i] - got_size[i]) / 2       # a thinner model may sit anywhere in the slab
        if abs(got_center[i] - want_center[i]) > limit + 1e-6:
            problems.append(f"centre: Unity {axis} {got_center[i]:.4f} m vs spec {want_center[i]:.4f} m "
                            f"(limit {limit:.4f} m)")
    want_bottom = want_center[1] - want_size[1] / 2
    gap = lo.z - want_bottom
    if gap > BOTTOM_TOLERANCE:
        problems.append(f"floating: bottom at {lo.z:.4f} m, spec bottom {want_bottom:.4f} m "
                        f"({gap * 1000:.1f} mm above; limit {BOTTOM_TOLERANCE * 1000:.0f} mm)")
    elif gap < -BOTTOM_TOLERANCE:
        problems.append(f"sinking: bottom at {lo.z:.4f} m, spec bottom {want_bottom:.4f} m "
                        f"({-gap * 1000:.1f} mm below; limit {BOTTOM_TOLERANCE * 1000:.0f} mm)")

    tris = sum(t for _, _, t, _ in evaluated)
    budget = BUDGET_ROOM if key == "room_shell" else BUDGET_SMALL if s.get("small") else BUDGET_LARGE
    if tris > budget:
        problems.append(f"triangles: {tris} > {budget} budget")

    parts = s.get("parts", {})
    names_in_tree = {o.name: o for o in tree}
    for pname, p in parts.items():
        obj = names_in_tree.get(pname)
        if obj is None:
            problems.append(f"part '{pname}' is missing (props.json parts: {', '.join(sorted(parts))})")
            continue
        pivot = to_unity(_world(obj).translation)
        off = (pivot - Vector(p["pivot"])).length
        if off > PIVOT_TOLERANCE:
            problems.append(f"part '{pname}' pivot {_fmt(pivot)} is {off * 1000:.1f} mm from spec "
                            f"{_fmt(p['pivot'])} (limit {PIVOT_TOLERANCE * 1000:.0f} mm, Unity frame)")

    owners = {c: _owner(c, parts) for c in cols}
    for pname in parts:
        if pname in names_in_tree and not any(owner == pname for owner in owners.values()):
            problems.append(f"part '{pname}' has no COL_ box of its own (kit.col(..., parent='{pname}'))")
    if not any(owner is None for owner in owners.values()):
        problems.append("body has no COL_ box of its own under the root")

    col_eval = _evaluated(cols)
    targets = [(f"part '{n}'", n, Vector(p["center"])) for n, p in parts.items()]
    for child, at in s.get("anchors", {}).items():
        lift = source[child]["center"][1] if child in source else 0.0
        targets.append((f"anchored item '{child}'", None, Vector(at) + Vector((0, lift, 0))))
    for c, world, _, _ in col_eval:
        if len(c.data.vertices) != 8:
            problems.append(f"{c.name}: a COL_ box must be a plain 8-vertex box (kit.col)")
        clo, chi = world.min(axis=0), world.max(axis=0)
        for label, pname, point in targets:
            if pname is not None and pname == owners[c]:
                continue
            if _inside(to_blender(point), clo, chi):
                problems.append(f"{c.name} covers the centre of {label} at {_fmt(point)} (Unity frame); a "
                                f"clickable part's boxes wrap only its own mesh and openings stay free")

    lights = s.get("lights", [])
    if lights:
        casting = [o for o in meshes
                   if all(m is None or m.name not in tbl or tbl[m.name]["shadows"] for m in o.data.materials)]
        verts, polys, owners = [], [], []
        for o, w, _, ps in _evaluated(casting, with_polys=True):
            base = len(verts)
            verts += [Vector(v) for v in w]
            polys += [tuple(base + i for i in p) for p in ps]
            owners += [o.name] * len(ps)
        tree = BVHTree.FromPolygons(verts, polys) if polys else None
        for k, light in enumerate(lights):
            names = _shut_in(to_blender(light), tree, owners) if tree else []
            if names:
                problems.append(f"light {k} at {_fmt(light)} (Unity frame) is shut in by shadow-casting "
                                f"{', '.join(repr(n) for n in names)}: no ray from it gets out; keep the lamp's light "
                                f"position open")
    return problems


# ---------- export ----------

def _triangulate_ngons(obj):
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    ngons = [f for f in bm.faces if len(f.verts) > 4]
    if ngons:
        bmesh.ops.triangulate(bm, faces=ngons, quad_method="BEAUTY", ngon_method="BEAUTY")
        bm.to_mesh(obj.data)
    bm.free()


EXPORT_AXES = {"axis_forward": "Z", "axis_up": "Y"}
TURN = Matrix.Rotation(math.pi, 4, "Z")


def _export_matrices(r, objs):
    """Set the local matrices the FBX exporter must see (export() restores the scene's afterwards).

    Axes: forward +Z writes the nodes and meshes in the prop frame (Unity x, y, z = Blender x, z, y once Unity flips
    X), but the header it implies (front axis sign -1) makes Unity turn the root 180 degrees about Y. The root is
    exported turned 180 degrees about Z, which cancels that: the prefab root comes in unrotated.

    Nesting: with bake_space_transform, io_scene_fbx writes an object D whose parent C is not the root as
    G.C^-1.G^-1.C'.D.G^-1 instead of G.D.G^-1 (G the axis matrix, C the parent's true local, C' the parent's local
    as exported), so every part's meshes and COL_ boxes would land off their part in Unity. Exporting
    C'^-1.G.C.D in its place cancels the extra terms, at any depth (parents are set before their children)."""
    axes = axis_conversion(to_forward=EXPORT_AXES["axis_forward"], to_up=EXPORT_AXES["axis_up"]).to_4x4()
    local = {o: o.matrix_parent_inverse @ o.matrix_basis for o in objs}
    r.matrix_basis = TURN @ r.matrix_basis
    for o in objs:                      # _descendants lists a parent before its children
        p = o.parent
        if p is None or p is r:
            continue
        exported_parent = p.matrix_parent_inverse @ p.matrix_basis
        o.matrix_basis = o.matrix_parent_inverse.inverted() @ exported_parent.inverted() @ axes @ local[p] @ local[o]
    bpy.context.view_layer.update()


def export(prop_id, out_dir=None):
    """Write the root and everything under it to <out_dir>/<prop_id>.fbx (default Assets/Game/Art/Models) with
    the binding FBX settings (EXPORT_AXES, bake_space_transform, FBX_SCALE_ALL); props export only through here.
    The FBX carries no texture links: the exporter writes each texture's path joined onto the output folder
    whatever path_mode says, which embeds the home directory; Unity ignores the links (ModelImport assigns the
    kit .mat by slot name), so the image nodes are emptied for the export. Ngons are triangulated first (tangent
    space). Unity imports the result in the prop frame with every part at its pivot (see _export_matrices); the
    scene is left as it was."""
    out_dir = out_dir or MODELS_DIR
    os.makedirs(out_dir, exist_ok=True)
    path = os.path.join(out_dir, prop_id + ".fbx")
    r = bpy.data.objects[prop_id]
    objs = [r] + _descendants(r)
    for o in objs:
        if o.type == "MESH":
            _apply_modifiers(o)
            _triangulate_ngons(o)
    saved = {o: o.matrix_basis.copy() for o in objs}
    images = [(n, n.image) for o in objs if o.type == "MESH" for m in o.data.materials if m and m.node_tree
              for n in m.node_tree.nodes if n.type == "TEX_IMAGE" and n.image]
    try:
        for n, _ in images:
            n.image = None
        _export_matrices(r, objs)
        with bpy.context.temp_override(selected_objects=objs, active_object=r), \
                contextlib.redirect_stdout(io.StringIO()):
            bpy.ops.export_scene.fbx(filepath=path, use_selection=True, object_types={"MESH", "EMPTY"},
                                     apply_scale_options="FBX_SCALE_ALL", bake_space_transform=True,
                                     use_mesh_modifiers=True, mesh_smooth_type="FACE", use_tspace=True,
                                     add_leaf_bones=False, bake_anim=False, **EXPORT_AXES)
    finally:
        for n, img in images:
            n.image = img
        for o, m in saved.items():
            o.matrix_basis = m
        bpy.context.view_layer.update()
    return path


# ---------- preview ----------

# Named shots: (direction from target to eye, lens mm). The close shot frames the parts (or the upper front).
SHOTS = {
    "front": ((0.0, -1.0, 0.16), 60),
    "three_quarter": ((0.5, -0.8, 0.65), 60),
    "close": ((0.32, -0.92, 0.34), 85),
}
RESOLUTION = (1280, 800)


def _set_engine(scene):
    """EEVEE under whatever identifier this Blender uses."""
    items = [i.identifier for i in bpy.types.RenderSettings.bl_rna.properties["engine"].enum_items]
    for name in [i for i in items if "EEVEE" in i] + ["BLENDER_EEVEE", "BLENDER_EEVEE_NEXT"]:
        try:
            scene.render.engine = name
            return name
        except TypeError:
            continue
    raise RuntimeError("no EEVEE render engine in this Blender")


def _flat_material(name, color, rough):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    return m


def _stage_mesh(name, bm, material):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    me.materials.append(material)
    _collection(STAGE).objects.link(obj)
    return obj


def _build_stage(lo, hi):
    """Neutral cyclorama, 10 cm scale bar and a warm three-point rig sized to the model's bounds."""
    c = (lo + hi) / 2
    radius = max((hi - lo).length / 2, 0.05)
    grey = _flat_material("stage_grey", (0.16, 0.16, 0.16), 0.75)
    bend = 1.2 * radius
    wall_y = max(hi.y, 0.0) + 0.002 + bend    # the cove starts behind the prop: flat floor under all of it
    floor_z = lo.z
    w = 12 * radius
    bm = bmesh.new()
    # Profile in (y, z): floor toward the camera, a quarter-round cove, then the wall up.
    prof = [(c.y - 10 * radius, floor_z), (wall_y - bend, floor_z)]
    for k in range(1, 9):
        a = k / 8 * math.pi / 2
        prof.append((wall_y - bend + bend * math.sin(a), floor_z + bend - bend * math.cos(a)))
    prof.append((wall_y, hi.z + 8 * radius))
    left = [bm.verts.new((c.x - w, y, z)) for y, z in prof]
    right = [bm.verts.new((c.x + w, y, z)) for y, z in prof]
    for i in range(len(prof) - 1):
        bm.faces.new((left[i], right[i], right[i + 1], left[i + 1]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    cyc = _stage_mesh("stage_cyclorama", bm, grey)
    cyc.data.shade_smooth()

    # Scale bar: ten 1 cm blocks, alternating dark and light, in front of the model's front-left corner.
    dark = _flat_material("stage_bar_dark", (0.02, 0.02, 0.02), 0.6)
    light = _flat_material("stage_bar_light", (0.8, 0.8, 0.78), 0.6)
    x0, y0 = lo.x, lo.y - 0.03
    for i in range(10):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=1.0)
        bmesh.ops.scale(bm, vec=(0.01, 0.006, 0.003), verts=bm.verts)
        bmesh.ops.translate(bm, vec=(x0 + 0.005 + 0.01 * i, y0, floor_z + 0.0015), verts=bm.verts)
        _stage_mesh(f"stage_bar_{i}", bm, dark if i % 2 == 0 else light)

    def lamp(name, offset, power, color):
        pos = c + offset * radius
        pos.y = min(pos.y, wall_y - 0.05 * radius)
        dist = (pos - c).length
        data = bpy.data.lights.new(name, "AREA")
        data.energy = power * dist * dist
        data.color = color
        data.size = 0.45 * dist
        obj = bpy.data.objects.new(name, data)
        obj.location = pos
        obj.rotation_euler = (c - pos).to_track_quat("-Z", "Y").to_euler()
        _collection(STAGE).objects.link(obj)

    lamp("stage_key", Vector((-2.2, -2.6, 2.4)), 36.0, (1.0, 0.80, 0.60))
    lamp("stage_fill", Vector((2.8, -2.2, 0.5)), 8.0, (0.80, 0.87, 1.0))
    lamp("stage_rim", Vector((2.0, 0.2, 2.8)), 22.0, (1.0, 0.74, 0.50))
    cam = bpy.data.objects.new("stage_camera", bpy.data.cameras.new("stage_camera"))
    _collection(STAGE).objects.link(cam)
    return cam


# A dim warm room for metal and glass to reflect, by height: dark floor, warm walls, brighter ceiling (linear RGB).
WORLD_RAMP = ((0.0, (0.012, 0.010, 0.008)), (0.5, (0.10, 0.075, 0.05)), (0.75, (0.16, 0.12, 0.08)),
              (1.0, (0.24, 0.19, 0.13)))


def _warm_world(scene):
    """The preview world: a vertical gradient (WORLD_RAMP) instead of a flat colour, so brass and glass show
    reflections the way they do in the room rather than reading as flat paint."""
    world = scene.world or bpy.data.worlds.new("World")
    scene.world = world
    nt = world.node_tree
    nt.nodes.clear()
    coord, sep = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeSeparateXYZ")
    to01 = nt.nodes.new("ShaderNodeMapRange")
    to01.inputs["From Min"].default_value = -1.0
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    bg, out = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeOutputWorld")
    els = ramp.color_ramp.elements
    while len(els) < len(WORLD_RAMP):
        els.new(0.5)
    for el, (pos, rgb) in zip(els, WORLD_RAMP):
        el.position, el.color = pos, (*rgb, 1.0)
    nt.links.new(coord.outputs["Generated"], sep.inputs[0])
    nt.links.new(sep.outputs["Z"], to01.inputs["Value"])
    nt.links.new(to01.outputs["Result"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def _fit(cam, target, direction, lens, lo, hi):
    """Place `cam` looking at `target` from `direction` at the distance that frames the box lo..hi."""
    d = Vector(direction).normalized()
    cam.data.lens = lens
    cam.data.sensor_fit = "HORIZONTAL"
    cam.data.sensor_width = 36.0
    rot = (-d).to_track_quat("-Z", "Y")
    right, up, back = rot @ Vector((1, 0, 0)), rot @ Vector((0, 1, 0)), d
    tan_h = 18.0 / lens
    tan_v = tan_h * RESOLUTION[1] / RESOLUTION[0]
    need = 0.0
    for x in (lo.x, hi.x):
        for y in (lo.y, hi.y):
            for z in (lo.z, hi.z):
                p = Vector((x, y, z)) - target
                need = max(need, abs(p.dot(right)) / tan_h + p.dot(back), abs(p.dot(up)) / tan_v + p.dot(back))
    dist = need * 1.08
    cam.location = target + d * dist
    cam.rotation_euler = rot.to_euler()
    cam.data.clip_start = max(dist / 1000, 0.001)
    cam.data.clip_end = dist * 50


def render(prop_id, shots=("front", "three_quarter", "close"), out_dir=None):
    """Preview stills of the prop with a fixed warm rig, a neutral backdrop and a 10 cm scale bar.

    A shot is a SHOTS name or (name, eye, target, lens) in world coordinates (e.g. inside room_shell).
    Writes <out_dir or tools/blender/out/<id>>/<name>.png (~1280 px wide); returns the paths."""
    scene = _scene()
    out_dir = out_dir or os.path.join(OUT_DIR, prop_id)
    os.makedirs(out_dir, exist_ok=True)
    r = bpy.data.objects[prop_id]
    tree = _descendants(r)
    meshes = [o for o in tree if o.type == "MESH" and not _is_col(o)]
    allv = np.vstack([w for _, w, _, _ in _evaluated(meshes) if len(w)])
    lo, hi = Vector(allv.min(axis=0)), Vector(allv.max(axis=0))
    cam = _build_stage(lo, hi)
    scene.camera = cam
    tbl = table()
    shadowless = [o for o in meshes if any(m and m.name in tbl and not tbl[m.name]["shadows"]
                                           for m in o.data.materials)]
    for o in shadowless:
        o.visible_shadow = False

    _warm_world(scene)
    _set_engine(scene)
    scene.render.resolution_x, scene.render.resolution_y = RESOLUTION
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    if hasattr(scene, "eevee"):
        scene.eevee.taa_render_samples = 48
        if hasattr(scene.eevee, "use_raytracing"):
            scene.eevee.use_raytracing = True
    scene.view_settings.view_transform = "ACES 1.3"    # the room's URP tonemapper is ACES (RenderSetup)
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0

    spec_parts = spec(prop_id)["parts"] if spec_key(prop_id) in props() else {}
    paths = []
    for shot in shots:
        if isinstance(shot, str):
            direction, lens = SHOTS[shot]
            if shot == "close":
                pts = [p["center"] for p in spec_parts.values()]
                focus = sum(pts, Vector()) / len(pts) if pts else Vector(((lo.x + hi.x) / 2, lo.y,
                                                                         lo.z + 0.7 * (hi.z - lo.z)))
                half = 0.22 * (hi - lo)
                _fit(cam, focus, direction, lens, focus - half, focus + half)
            else:
                bar_lo = Vector((lo.x, lo.y - 0.04, lo.z))
                _fit(cam, (lo + hi) / 2, direction, lens, bar_lo, hi)
            name = shot
        else:
            name, eye, target, lens = shot
            cam.location = Vector(eye)
            cam.rotation_euler = (Vector(target) - Vector(eye)).to_track_quat("-Z", "Y").to_euler()
            cam.data.lens = lens
            cam.data.clip_start, cam.data.clip_end = 0.01, 200.0
        scene.render.filepath = os.path.join(out_dir, name + ".png")
        bpy.ops.render.render(write_still=True)
        paths.append(scene.render.filepath)

    for o in shadowless:
        o.visible_shadow = True
    stage = bpy.data.collections[STAGE]
    blocks = {"MESH": bpy.data.meshes, "LIGHT": bpy.data.lights, "CAMERA": bpy.data.cameras}
    for o in list(stage.objects):
        data, kind = o.data, o.type
        bpy.data.objects.remove(o)
        if data is not None and data.users == 0:
            blocks[kind].remove(data)
    bpy.data.collections.remove(stage)
    return paths
