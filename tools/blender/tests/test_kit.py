"""Kit tests. They run inside Blender (see run_tests.py), each on a freshly reset scene.

The synthetic prop `t_good` lives in a spec dict of its own, in props.json's (Unity) frame: a 0.4 x 0.3 x 0.2 m
box on the floor in front of the wall with a hinged `Lid` part. In Blender that is a body 0.4 wide (X),
0.2 deep (from y = -0.2 to 0) and 0.28 tall, with the lid on top and its pivot on the back top edge.
"""
import copy
import math
import os
import re
import tempfile
import unittest

import bmesh
import bpy
from bpy_extras.io_utils import axis_conversion
from mathutils import Matrix, Vector
from mathutils.bvhtree import BVHTree

import kit

SPEC = {
    "t_good": {
        "size": [0.4, 0.3, 0.2], "center": [0, 0.15, -0.1], "small": False,
        "parts": {"Lid": {"pivot": [0, 0.3, 0], "euler": [0, 0, 0], "size": [0.4, 0.02, 0.2],
                          "center": [0, 0.29, -0.1]}},
        "anchors": {}, "lights": [],
    },
}


def build_good(lift=0.0, part=True, lid_col=True, body_col=True, pivot=(0, 0, 0.3), body_col_size=None):
    kit.reset("t_good")
    kit.root("t_good")
    kit.box("body", (0.4, 0.2, 0.28), (0, -0.1, 0.14 + lift), mat="walnut")
    lid = kit.box("lid", (0.4, 0.2, 0.02), (0, -0.1, 0.29 + lift), mat="dark_walnut")
    lid_parent = kit.part("Lid", [lid], (pivot[0], pivot[1], pivot[2] + lift)) if part else None
    if body_col:
        size = body_col_size or (0.4, 0.2, 0.28)
        kit.col("body", size, (0, -0.1, size[2] / 2 + lift))
    if lid_col:
        kit.col("Lid", (0.4, 0.2, 0.02), (0, -0.1, 0.29 + lift), parent=lid_parent)


def build_nested():
    """t_good's box with a chain of nested, turned parts, each with its own mesh and COL_ box: Lid (tilted open
    20 degrees about its hinge) > Knob (turned 30 degrees) > Pin (tipped 10 degrees). The pin mesh sits four levels
    below the root, the Pin Empty three."""
    kit.reset("t_nest")
    kit.root("t_nest")
    kit.box("body", (0.4, 0.2, 0.28), (0, -0.1, 0.14), mat="walnut")
    kit.col("body", (0.4, 0.2, 0.28), (0, -0.1, 0.14))
    pin = kit.cyl("pin", 0.004, 0.01, (0.1, -0.12, 0.325), mat="brass")
    kit.part("Pin", [pin], (0.1, -0.12, 0.32))
    kit.col("Pin", (0.008, 0.008, 0.01), (0.1, -0.12, 0.325), parent="Pin")
    knob = kit.cyl("knob", 0.015, 0.02, (0.1, -0.1, 0.31), mat="brass")
    kit.part("Knob", [knob, "Pin"], (0.1, -0.1, 0.3))
    kit.col("Knob", (0.03, 0.03, 0.02), (0.1, -0.1, 0.31), parent="Knob")
    lid = kit.box("lid", (0.4, 0.2, 0.02), (0, -0.1, 0.29), mat="dark_walnut")
    kit.part("Lid", [lid, "Knob"], (0, 0, 0.3))
    kit.col("Lid", (0.4, 0.2, 0.02), (0, -0.1, 0.29), parent="Lid")
    bpy.data.objects["Lid"].rotation_euler = (math.radians(-20), 0, 0)
    bpy.data.objects["Knob"].rotation_euler = (0, 0, math.radians(30))
    bpy.data.objects["Pin"].rotation_euler = (math.radians(10), 0, 0)
    bpy.context.view_layer.update()


def mentions(problems, *words):
    return any(all(w.lower() in p.lower() for w in words) for p in problems)


def raw_object(name, mat_names, size=0.1):
    """A plain cube made without kit helpers (no UVs), with the given material slots."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=size)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(obj)
    for m in mat_names:
        me.materials.append(bpy.data.materials.get(m) or bpy.data.materials.new(m))
    return obj


def world_box(obj):
    """(lo, hi) of the object's vertices in world space."""
    pts = [obj.matrix_world @ v.co for v in obj.data.vertices]
    return (Vector([min(p[i] for p in pts) for i in range(3)]), Vector([max(p[i] for p in pts) for i in range(3)]))


def uv_span(obj, axis):
    """UV extent (u, v) over the faces whose normal points along +axis (0 = X, 1 = Y, 2 = Z)."""
    me = obj.data
    uv = me.uv_layers.active.data
    us, vs = [], []
    for poly in me.polygons:
        if poly.normal[axis] > 0.99:
            for li in poly.loop_indices:
                us.append(uv[li].uv[0])
                vs.append(uv[li].uv[1])
    return max(us) - min(us), max(vs) - min(vs)


def plain_cube(mat_name, size=1.0):
    kit.reset("t_uv")
    obj = kit.box("cube", (size, size, size), (0, 0, size / 2), bevel=0, mat=mat_name)
    return obj


class CheckTests(unittest.TestCase):
    def test_check_passes_for_a_good_prop(self):
        build_good()
        self.assertEqual(kit.check("t_good", spec=SPEC), [])

    def test_check_reports_missing_part(self):
        build_good(part=False, lid_col=False)
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "Lid", "missing"), problems)

    def test_check_reports_size_out_of_tolerance(self):
        build_good()
        spec = copy.deepcopy(SPEC)
        spec["t_good"]["size"] = [v * 1.2 for v in spec["t_good"]["size"]]
        problems = kit.check("t_good", spec=spec)
        self.assertTrue(mentions(problems, "size"), problems)

    def test_check_reports_emissive_mixed_with_other_material(self):
        build_good()
        lamp = kit.box("lamp", (0.05, 0.05, 0.05), (0, -0.1, 0.1), mat="walnut")
        lamp.data.materials.append(kit.mat("bulb"))
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "lamp", "bulb"), problems)

    def test_check_accepts_emissive_on_its_own_object(self):
        build_good()
        kit.box("bulb_glass", (0.05, 0.05, 0.05), (0, -0.1, 0.1), mat="bulb")
        self.assertEqual(kit.check("t_good", spec=SPEC), [])

    def test_check_reports_part_without_col(self):
        build_good(lid_col=False)
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "Lid", "COL_"), problems)

    def test_check_reports_body_without_col(self):
        build_good(body_col=False)
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "body", "COL_"), problems)

    def test_check_reports_unknown_material(self):
        build_good()
        obj = raw_object("odd", ["not_a_kit_material"])
        kit.uv_box(obj, metres_per_uv=0.5)
        obj.parent = bpy.data.objects["t_good"]
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "not_a_kit_material"), problems)

    def test_check_reports_object_without_material(self):
        build_good()
        obj = raw_object("bare", [])
        obj.parent = bpy.data.objects["t_good"]
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "bare", "material"), problems)

    def test_check_reports_textured_object_without_uvs(self):
        build_good()
        obj = raw_object("no_uv", ["walnut"])
        obj.data.materials[0] = kit.mat("walnut")
        obj.parent = bpy.data.objects["t_good"]
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "no_uv", "UV"), problems)

    def test_check_reports_pivot_more_than_5mm_off(self):
        build_good(pivot=(0, 0, 0.306))
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "Lid", "pivot"), problems)

    def test_check_accepts_pivot_within_5mm(self):
        build_good(pivot=(0.003, 0, 0.303))
        self.assertEqual(kit.check("t_good", spec=SPEC), [])

    def test_check_reports_floating(self):
        build_good(lift=0.02)
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "floating"), problems)

    def test_check_reports_sinking(self):
        build_good(lift=-0.02)
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "sinking"), problems)

    def test_check_reports_body_col_covering_a_clickable_part(self):
        build_good(body_col_size=(0.4, 0.2, 0.3))   # the body box swallows the lid's centre
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "COL_body", "Lid"), problems)

    def test_check_reports_col_covering_an_anchored_item(self):
        spec = copy.deepcopy(SPEC)
        spec["t_good"]["anchors"] = {"t_item": [0.1, 0.1, -0.1]}
        spec["t_item"] = {"size": [0.04, 0.02, 0.04], "center": [0, 0.01, 0], "small": True,
                          "parts": {}, "anchors": {}, "lights": []}
        build_good()
        problems = kit.check("t_good", spec=spec)
        self.assertTrue(mentions(problems, "COL_body", "t_item"), problems)

    def test_check_reports_triangle_budget(self):
        spec = copy.deepcopy(SPEC)
        spec["t_good"]["small"] = True
        build_good()
        kit.cyl("dense", 0.05, 0.05, (0, -0.1, 0.1), segments=2000, bevel=0, mat="brass")
        problems = kit.check("t_good", spec=spec)
        self.assertTrue(mentions(problems, "triangles", "5000"), problems)

    def test_check_reports_object_outside_the_root(self):
        build_good()
        obj = raw_object("stray", ["walnut"])
        kit.uv_box(obj)
        problems = kit.check("t_good", spec=SPEC)
        self.assertTrue(mentions(problems, "stray", "root"), problems)

    def test_check_reports_unknown_id(self):
        build_good()
        self.assertTrue(mentions(kit.check("t_nothing", spec=SPEC), "t_nothing"))


LAMP = {
    # A 0.2 m lamp housing on the floor against the wall, its light at the centre (Blender (0, -0.1, 0.1)).
    "t_lamp": {"size": [0.2, 0.2, 0.2], "center": [0, 0.1, -0.1], "small": False, "parts": {}, "anchors": {},
               "lights": [[0, 0.1, -0.1]]},
}
WALL_T = 0.012


def build_housing(faces=("bottom", "top", "back", "front", "left", "right"), mat="iron", joined=True):
    """The lamp's housing: 12 mm plates, one per named face of the 0.2 m cube round the light, joined into one mesh
    (overlapping at the edges, as kit props are) or left as separate objects. All six shut the light in; leaving
    the front out makes an open shade."""
    kit.reset("t_lamp")
    kit.root("t_lamp")
    c, h, t = Vector((0, -0.1, 0.1)), 0.1, WALL_T
    plates = {"bottom": ((0.2, 0.2, t), (0, 0, -h + t / 2)), "top": ((0.2, 0.2, t), (0, 0, h - t / 2)),
              "back": ((0.2, t, 0.2), (0, h - t / 2, 0)), "front": ((0.2, t, 0.2), (0, -h + t / 2, 0)),
              "left": ((t, 0.2, 0.2), (-h + t / 2, 0, 0)), "right": ((t, 0.2, 0.2), (h - t / 2, 0, 0))}
    boxes = [kit.box(f"housing_{f}", plates[f][0], c + Vector(plates[f][1]), bevel=0, mat=mat) for f in faces]
    if joined:
        kit.join("housing", boxes)
    kit.col("housing", (0.2, 0.2, 0.2), c)


class LightEnclosureTests(unittest.TestCase):
    """check's guard for spec Review Focus #3: a lamp's light (props.json `lights`) must not be shut in by the
    prop's own shadow-casting meshes, or in Unity its shadows swallow the light."""

    def test_light_inside_a_solid_cube_is_reported(self):
        kit.reset("t_lamp")
        kit.root("t_lamp")
        kit.box("housing", (0.2, 0.2, 0.2), (0, -0.1, 0.1), bevel=0, mat="iron")
        kit.col("housing", (0.2, 0.2, 0.2), (0, -0.1, 0.1))
        problems = kit.check("t_lamp", spec=LAMP)
        self.assertTrue(mentions(problems, "light 0", "shut in", "housing"), problems)

    def test_light_inside_a_closed_hollow_housing_is_reported(self):
        build_housing()
        problems = kit.check("t_lamp", spec=LAMP)
        self.assertTrue(mentions(problems, "light 0", "shut in", "housing"), problems)

    def test_light_shut_in_by_separate_plates_is_reported(self):
        build_housing(joined=False)
        problems = kit.check("t_lamp", spec=LAMP)
        self.assertTrue(mentions(problems, "light 0", "shut in", "housing_top", "housing_front"), problems)

    def test_light_inside_an_open_shade_passes(self):
        build_housing(faces=("bottom", "top", "back", "left", "right"))     # open toward the room
        self.assertEqual(kit.check("t_lamp", spec=LAMP), [])

    def test_light_inside_glass_that_casts_no_shadow_passes(self):
        self.assertFalse(kit.table()["lantern_glass"]["shadows"])
        build_housing(mat="lantern_glass")
        self.assertEqual(kit.check("t_lamp", spec=LAMP), [])


class NoteTests(unittest.TestCase):
    def test_the_four_notes_share_one_spec(self):
        spec = kit.props()
        for n in ("note2", "note3", "note4"):
            for key in ("size", "center", "small", "parts"):
                self.assertEqual(spec[n][key], spec["note1"][key], (n, key))

    def test_note_checks_against_note1(self):
        self.assertEqual(kit.spec_key("note"), "note1")
        self.assertEqual(kit.spec_key("safe"), "safe")
        kit.reset("note")
        kit.root("note")
        kit.box("sheet", (0.16, 0.12, 0.0003), (0, 0, 0.00015), bevel=0, mat="paper")   # real paper, 0.3 mm
        kit.col("sheet", (0.16, 0.12, 0.01), (0, 0, 0.005))       # the click target keeps the placeholder's 1 cm
        self.assertEqual(kit.check("note"), [])


THIN = {
    # A card lying flat (1 cm placeholder height) and a plate standing against the wall (2.2 cm placeholder depth).
    "t_card": {"size": [0.16, 0.01, 0.12], "center": [0, 0.005, 0], "small": True, "parts": {}, "anchors": {},
               "lights": []},
    "t_plate": {"size": [0.1, 0.2, 0.022], "center": [0, 0.1, -0.011], "small": True, "parts": {}, "anchors": {},
                "lights": []},
}


def build_card(thickness, width=0.16):
    kit.reset("t_card")
    kit.root("t_card")
    kit.box("card", (width, 0.12, thickness), (0, 0, thickness / 2), bevel=0, mat="paper")
    kit.col("card", (0.16, 0.12, 0.01), (0, 0, 0.005))


def build_plate(thickness, back):
    """A 0.1 x 0.2 m plate `thickness` deep whose back face is at Blender y = `back` (the wall is y = 0)."""
    kit.reset("t_plate")
    kit.root("t_plate")
    kit.box("plate", (0.1, thickness, 0.2), (0, back - thickness / 2, 0.1), bevel=0, mat="iron")
    kit.col("plate", (0.1, 0.022, 0.2), (0, -0.011, 0.1))


class ThinAxisTests(unittest.TestCase):
    """R12: an axis under 3 cm in props.json is a placeholder thickness, not a target."""

    def test_thin_axis_accepts_a_much_thinner_model(self):
        build_card(0.0003)
        self.assertEqual(kit.check("t_card", spec=THIN), [])

    def test_thin_axis_allows_up_to_2mm_over(self):
        build_card(0.0119)
        self.assertEqual(kit.check("t_card", spec=THIN), [])

    def test_thin_axis_rejects_more_than_2mm_over(self):
        build_card(0.0125)
        self.assertTrue(mentions(kit.check("t_card", spec=THIN), "size", "Y"))

    def test_thick_axis_keeps_its_lower_bound(self):
        build_card(0.0003, width=0.136)
        self.assertTrue(mentions(kit.check("t_card", spec=THIN), "size", "X"))

    def test_thin_depth_may_sit_anywhere_inside_the_placeholder(self):
        build_plate(0.004, back=0.0)
        self.assertEqual(kit.check("t_plate", spec=THIN), [])

    def test_thin_depth_outside_the_placeholder_fails(self):
        build_plate(0.004, back=-0.030)
        self.assertTrue(mentions(kit.check("t_plate", spec=THIN), "centre", "Z"))


class UvTests(unittest.TestCase):
    def test_uv_box_density(self):
        cube = plain_cube("walnut")
        for axis in range(3):
            u, v = uv_span(cube, axis)
            self.assertAlmostEqual(u, 2.0, places=4)
            self.assertAlmostEqual(v, 2.0, places=4)

    def test_uv_box_uses_the_material_density(self):
        floor = plain_cube("floor")
        self.assertAlmostEqual(uv_span(floor, 2)[0], 0.5, places=4)
        wallpaper = plain_cube("wallpaper")
        self.assertAlmostEqual(uv_span(wallpaper, 1)[1], 1.0, places=4)

    def test_uv_box_explicit_density_wins(self):
        cube = plain_cube("floor")
        kit.uv_box(cube, metres_per_uv=0.25)
        self.assertAlmostEqual(uv_span(cube, 0)[0], 4.0, places=4)

    def test_grain_follows_the_longest_axis(self):
        kit.reset("t_uv")
        leg = kit.box("leg", (0.05, 0.05, 0.7), (0, 0, 0.35), bevel=0, mat="walnut")
        u, v = uv_span(leg, 1)   # front face: U (the grain) runs up the leg
        self.assertAlmostEqual(u, 1.4, places=4)
        self.assertAlmostEqual(v, 0.1, places=4)

    def test_wallpaper_stays_upright_on_a_narrow_wall(self):
        kit.reset("t_uv")
        pier = kit.box("pier", (0.4, 0.1, 2.0), (0, 0, 1.0), bevel=0, mat="wallpaper")
        u, v = uv_span(pier, 1)
        self.assertAlmostEqual(u, 0.4, places=4)
        self.assertAlmostEqual(v, 2.0, places=4)

    def test_decal_maps_the_whole_texture_once(self):
        kit.reset("t_uv")
        d = kit.decal("sym", (0.04, 0.03), (0, -0.1, 0.2), (0, -1, 0), "symbol_star")
        uvs = [tuple(round(c, 5) for c in l.uv) for l in d.data.uv_layers.active.data]
        self.assertEqual(sorted(set(uvs)), [(0.0, 0.0), (0.0, 1.0), (1.0, 0.0), (1.0, 1.0)])
        self.assertLess(d.data.polygons[0].normal.y, -0.99)
        xs = [(d.matrix_world @ v.co).x for v in d.data.vertices]
        self.assertAlmostEqual(max(xs) - min(xs), 0.04, places=5)


class TableTests(unittest.TestCase):
    def test_transparent_entries_carry_an_alpha(self):
        for e in kit.table().values():
            if e["transparent"]:
                self.assertTrue(0 < e.get("alpha", 0) <= 1, e["name"])

    def test_clear_glass_is_physical(self):
        """Glass as glass is: not metallic (F0 0.04; the metallic share stood in for the reflections the room lacked,
        tinting and strengthening every light's highlight), near-neutral, very smooth, and clear: a faint glaze (alpha
        about 0.1). The room's reflection probe (RoomBuilder) shows the glass through its reflections and Fresnel rim."""
        g = kit.table()["clear_glass"]
        self.assertEqual(g["metallic"], 0)
        self.assertGreaterEqual(g["smoothness"], 0.93)
        self.assertLessEqual(g["alpha"], 0.12)
        self.assertLess(max(g["color"]) - min(g["color"]), 0.06, "near-neutral")
        self.assertLess(g["alpha"] * max(g["color"]), 0.06, "no white fill (the milky glass added 0.17)")

    def test_old_glass_is_dusty(self):
        """The boarded window's old panes: dusted over. Rougher than clear glass, so the sconce (an unseen point light
        3 m off) leaves a soft sheen on the window, not a blown-out glint (URP's highlight peak grows as
        1 / (1 - smoothness)^4: at 0.95 it bloomed into a warm orb). Still glass: not metallic, transparent,
        near-neutral. (The gear jar's old glass is sooty_glass, below: an even haze left it a lid over a streak of
        light.)"""
        g = kit.table()["dusty_glass"]
        self.assertEqual(g["metallic"], 0)
        self.assertTrue(g["transparent"] and not g["shadows"] and not g.get("decal"))
        self.assertLessEqual(g["smoothness"], 0.75)
        self.assertLessEqual(g["alpha"], 0.25)
        self.assertLess(max(g["color"]) - min(g["color"]), 0.06, "near-neutral")

    def test_jar_glass_is_old_glass_under_a_film(self):
        """The gear jar's old glass (sooty_glass) lies under a film of soot and dust ("dust_film"). The film thickens
        toward the jar's edges, where it is seen edge-on (Workshop/DustyGlass in Unity), so the jar shows its walls and
        outline at zoom_shelf. The film is darkish, so over the dark shelf the body stays glass, not a milky solid (a
        light film at the same strength read as one). Slightly green, as old glass is. Still glass: not metallic,
        transparent, casting no shadow."""
        g = kit.table()["sooty_glass"]
        self.assertIs(g.get("dust_film"), True)
        self.assertEqual(g["metallic"], 0)
        self.assertTrue(g["transparent"] and not g["shadows"] and not g.get("decal"))
        self.assertTrue(0.15 <= g["alpha"] <= 0.3, g["alpha"])
        self.assertLessEqual(max(g["color"]), 0.3, "a dark film")
        self.assertLess(max(g["color"]) - min(g["color"]), 0.06, "near-neutral")

    def test_a_dust_film_lies_on_glass(self):
        for e in kit.table().values():
            if e.get("dust_film"):
                self.assertTrue(e["transparent"] and not kit.is_decal(e), e["name"])

    def test_dust_film_preview_thickens_toward_grazing(self):
        """The preview of a dust_film entry follows Workshop/DustyGlass. The film's share is not the table's alpha but
        1 - (1 - alpha)^(1 / cos theta): the Mix over the diffuse film is driven by a POWER of (1 - alpha). A Fresnel
        node (glass, IOR 1.5) dims what lies behind."""
        kit.reset("t_mat")
        g = kit.table()["sooty_glass"]
        nt = kit.mat("sooty_glass").node_tree
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        self.assertEqual(out.inputs["Surface"].links[0].from_node.type, "ADD_SHADER")
        film = next(n for n in nt.nodes if n.type == "MIX_SHADER" and n.inputs[2].is_linked
                    and n.inputs[2].links[0].from_node.type == "BSDF_DIFFUSE")
        self.assertTrue(film.inputs["Fac"].is_linked, "the film's share depends on the angle")
        power = [n for n in nt.nodes if n.type == "MATH" and n.operation == "POWER"]
        self.assertEqual(len(power), 1)
        self.assertAlmostEqual(power[0].inputs[0].default_value, 1 - g["alpha"], places=5)
        fresnel = next(n for n in nt.nodes if n.type == "FRESNEL")
        self.assertAlmostEqual(fresnel.inputs["IOR"].default_value, 1.5, places=3)

    def test_a_decal_is_declared(self):
        """Only an entry marked "decal" is laid over a surface; a transparent textured entry without the mark (a future
        frosted or painted glass) stays glass. A decal is transparent and baked."""
        self.assertTrue(kit.is_decal(kit.table()["aging"]))
        self.assertFalse(kit.is_decal({"name": "frosted", "transparent": True, "maps": True}))
        for e in kit.table().values():
            if e.get("decal"):
                self.assertTrue(e["transparent"] and e["maps"], e["name"])

    def test_decals_cast_no_shadow(self):
        for e in kit.table().values():
            if kit.is_decal(e):
                self.assertFalse(e["shadows"], e["name"])

    def test_glass_preview_adds_the_highlight_at_full_strength(self):
        kit.reset("t_mat")
        nt = kit.mat("clear_glass").node_tree
        out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
        self.assertEqual(out.inputs["Surface"].links[0].from_node.type, "ADD_SHADER")
        mix = next(n for n in nt.nodes if n.type == "MIX_SHADER")
        self.assertAlmostEqual(mix.inputs["Fac"].default_value, kit.table()["clear_glass"]["alpha"], places=5)

    def test_aging_uv_stays_inside_its_region(self):
        x0, y0, x1, y1, _, _ = kit.AGING["wear"]
        for s, t in ((0, 0), (1, 1), (0.5, 0.25)):
            u, v = kit.aging_uv("wear", s, t)
            self.assertTrue(x0 < u * kit.AGING_SIZE < x1 and y0 < v * kit.AGING_SIZE < y1, (s, t, u, v))


class HelperTests(unittest.TestCase):
    def test_mat_unknown_name_raises(self):
        kit.reset("t_mat")
        with self.assertRaises(KeyError):
            kit.mat("not_a_kit_material")

    def test_mat_is_created_once_with_the_table_name(self):
        kit.reset("t_mat")
        a = kit.mat("brass")
        self.assertIs(kit.mat("brass"), a)
        self.assertEqual(a.name, "brass")

    def test_part_parents_objects_under_an_empty_at_the_pivot(self):
        kit.reset("t_part")
        root = kit.root("t_part")
        lid = kit.box("lid", (0.4, 0.2, 0.02), (0, -0.1, 0.29), mat="walnut")
        p = kit.part("Lid", [lid], (0, 0, 0.3))
        bpy.context.view_layer.update()
        self.assertEqual(p.type, "EMPTY")
        self.assertEqual(p.name, "Lid")
        self.assertIs(p.parent, root)
        self.assertIs(lid.parent, p)
        self.assertLess((p.matrix_world.translation - Vector((0, 0, 0.3))).length, 1e-6)
        self.assertLess((lid.matrix_world.translation - Vector((0, -0.1, 0.29))).length, 1e-6)

    def test_col_is_a_named_box_hidden_in_renders(self):
        kit.reset("t_col")
        kit.root("t_col")
        c = kit.col("body", (0.4, 0.2, 0.3), (0, -0.1, 0.15))
        self.assertEqual(c.name, "COL_body")
        self.assertTrue(c.hide_render)
        self.assertEqual(len(c.data.vertices), 8)
        self.assertIs(c.parent, bpy.data.objects["t_col"])

    def test_spec_converts_to_the_blender_frame(self):
        s = kit.spec("door")
        self.assertAlmostEqual(s["size"].z, 2.26, places=4)   # Unity Y (height) is Blender Z
        self.assertAlmostEqual(s["parts"]["Door"]["pivot"].y, -0.04, places=4)

    def test_export_writes_the_fbx(self):
        build_good()
        with tempfile.TemporaryDirectory() as out:
            path = kit.export("t_good", out_dir=out)
            self.assertEqual(path, os.path.join(out, "t_good.fbx"))
            self.assertGreater(os.path.getsize(path), 1000)

    def test_export_embeds_no_absolute_path(self):
        # The FBX exporter writes every texture as <output folder>/<file>, whatever its path mode, so exporting
        # into the repo embeds the home directory. Unity swaps every material for the kit .mat by slot name, so
        # the links are dead weight. The folder is under the repo on purpose: a temp folder would hide the bug.
        build_good()
        mat = bpy.data.objects["body"].data.materials[0]
        tex_nodes = [n for n in mat.node_tree.nodes if n.type == "TEX_IMAGE"]
        self.assertTrue(tex_nodes, "the prop must use a textured kit material or this test proves nothing")
        scratch = os.path.join(kit.REPO, "tools", "blender", "out")   # git-ignored: absent on a clean checkout
        os.makedirs(scratch, exist_ok=True)
        with tempfile.TemporaryDirectory(dir=scratch) as out:
            path = kit.export("t_good", out_dir=out)
            with open(path, "rb") as f:
                data = f.read()
        for needle in (os.path.expanduser("~"), kit.REPO, "/Users/", "/home/"):
            self.assertFalse(needle.encode() in data, "FBX embeds " + needle)
        self.assertIsNone(re.search(rb"(?<![A-Za-z0-9])[A-Za-z]:[\\/][A-Za-z0-9_ .-]{2,}[\\/][A-Za-z0-9_ .-]+", data), "a drive-letter path")
        self.assertTrue(all(n.image for n in tex_nodes), "export must put the images back")
        self.assertIn(b"walnut", data, "material slots keep their names")

    def test_export_leaves_the_scene_as_it_was(self):
        build_good()
        bpy.context.view_layer.update()
        before = {o.name: o.matrix_world.copy() for o in bpy.data.objects}
        with tempfile.TemporaryDirectory() as out:
            kit.export("t_good", out_dir=out)
        for o in bpy.data.objects:
            self.assertTrue(all(abs(a - b) < 1e-6 for ra, rb in zip(o.matrix_world, before[o.name])
                                for a, b in zip(ra, rb)), o.name)

    def test_export_round_trip_keeps_every_part_and_its_children_in_place(self):
        # The FBX holds the prop turned 180 degrees about Z (Unity reads Blender's -Y as its +Z front; the prop
        # faces -Z), so x and y change sign; nothing else may move: no part Empty (nested and turned ones
        # included) and no mesh under one, at any depth.
        build_nested()
        objs = bpy.data.objects
        self.assertIs(objs["pin"].parent.parent.parent.parent, objs["t_nest"])
        self.assertTrue(all(abs(a) > 0.1 for a in (objs["Lid"].rotation_euler.x, objs["Knob"].rotation_euler.z,
                                                   objs["Pin"].rotation_euler.x)))
        boxes = {o.name: world_box(o) for o in objs if o.type == "MESH"}
        empties = {o.name: o.matrix_world.copy() for o in objs if o.type == "EMPTY"}
        with tempfile.TemporaryDirectory() as out:
            path = kit.export("t_nest", out_dir=out)
            kit.reset("t_import")
            bpy.ops.import_scene.fbx(filepath=path)
        bpy.context.view_layer.update()

        got = {o.name: world_box(o) for o in bpy.data.objects if o.type == "MESH"}
        self.assertEqual(sorted(boxes), sorted(got))
        for name, (lo, hi) in boxes.items():
            turned = (Vector((-hi.x, -hi.y, lo.z)), Vector((-lo.x, -lo.y, hi.z)))
            for a, b in zip(turned, got[name]):
                self.assertLess((a - b).length, 1e-4, f"{name}: expected {turned}, got {got[name]}")

        # Empties are written in the file's Y-up axes and the importer only converts the root back, so each one
        # comes in with the inverse axis conversion on its right; its location and pointing are the turned ones.
        turn = Matrix.Rotation(math.pi, 4, "Z")
        y_up = axis_conversion(to_forward="Z", to_up="Y").to_4x4().inverted()
        got = {o.name: o.matrix_world.copy() for o in bpy.data.objects if o.type == "EMPTY"}
        self.assertEqual(sorted(empties), sorted(got))
        for name, m in empties.items():
            want = turn @ m @ y_up
            self.assertLess((want.translation - got[name].translation).length, 1e-4,
                            f"{name}: expected location {want.translation}, got {got[name].translation}")
            angle = math.degrees(want.to_quaternion().rotation_difference(got[name].to_quaternion()).angle)
            self.assertLess(angle, 0.01, f"{name}: rotation off by {angle:.3f} degrees")

if __name__ == "__main__":
    unittest.main()


class StageTests(unittest.TestCase):
    """The preview stage never buries the prop: the floor is flat under its whole footprint and the cove and wall
    start behind its back."""

    def test_floor_is_flat_under_the_prop_and_the_cove_starts_behind_it(self):
        kit.reset("t_stage")
        lo, hi = Vector((-0.141, -0.0885, 0.0)), Vector((0.188, 0.0885, 0.1222))   # the music box's bounds
        kit._build_stage(lo, hi)
        me = bpy.data.objects["stage_cyclorama"].data
        tree = BVHTree.FromPolygons([v.co for v in me.vertices], [tuple(p.vertices) for p in me.polygons])
        for x in (lo.x, hi.x):
            for y in (lo.y, hi.y):
                hit = tree.ray_cast(Vector((x, y, lo.z + 0.001)), Vector((0, 0, -1)))[0]
                self.assertIsNotNone(hit, f"the stage rises over the prop's bottom corner ({x}, {y})")
                self.assertAlmostEqual(hit.z, lo.z, places=5)
        hit = tree.ray_cast(Vector(((lo.x + hi.x) / 2, hi.y, (lo.z + hi.z) / 2)), Vector((0, 1, 0)))[0]
        self.assertIsNotNone(hit, "the prop's back is inside the stage")
        self.assertGreater(hit.y, hi.y)


class BmeshHelperTests(unittest.TestCase):
    def test_rect_is_a_front_facing_outline_from_bottom_left_counter_clockwise(self):
        bm = bmesh.new()
        corners = kit.rect(bm, 0.2, 0.1, -0.05, 0.3, x=0.01)
        got = [tuple(round(c, 6) for c in v.co) for v in corners]
        bm.free()
        self.assertEqual(got, [(-0.09, -0.05, 0.25), (0.11, -0.05, 0.25), (0.11, -0.05, 0.35), (-0.09, -0.05, 0.35)])

    def test_bevel_hard_edges_rounds_a_cube_and_keeps_its_size(self):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=0.1)
        kit.bevel_hard_edges(bm, 0.005, segments=1)
        xs = [v.co.x for v in bm.verts]
        faces = len(bm.faces)
        bm.free()
        self.assertEqual(faces, 6 + 12 + 8)
        self.assertAlmostEqual(max(xs) - min(xs), 0.1, places=6)

    def test_bevel_hard_edges_leaves_edges_under_the_angle_alone(self):
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, cap_tris=False, segments=32, radius1=0.05, radius2=0.05, depth=0.1)
        kit.bevel_hard_edges(bm, 0.003, segments=1)     # sides meet at 11.25 degrees, caps at 90
        bm.normal_update()
        sides = sum(1 for f in bm.faces if abs(f.normal.z) < 0.01)
        bm.free()
        self.assertEqual(sides, 32, "the side facets stay single faces")

    def test_bevel_hard_edges_gives_new_faces_their_neighbours_material(self):
        bm = bmesh.new()
        bmesh.ops.create_cube(bm, size=0.1)
        for f in bm.faces:
            f.material_index = 1
        kit.bevel_hard_edges(bm, 0.005)
        slots = {f.material_index for f in bm.faces}
        bm.free()
        self.assertEqual(slots, {1}, "bmesh.ops.bevel's default puts bevel faces on slot 0")
