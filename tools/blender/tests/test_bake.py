"""Bake tests: the structural rules the texture review found broken, checked on the generators' own fields.

They run inside Blender (see run_tests.py) at 512 px, so each generator draws its tile at a quarter of its
baked resolution: the same physical scales, fewer pixels.
"""
import os
import re
import unittest

import numpy as np

import kit
from kit import bake

LUMA = np.array([0.2126, 0.7152, 0.0722])
STRINGS = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "..",
                       "Assets", "Game", "Localization", "Source", "strings.tsv")


def generate(name, n=512):
    entry = kit.table()[name]
    T = bake.Tile(n, entry.get("uv_metres", kit.DEFAULT_UV_METRES), bake.SEEDS[name])
    lin, gloss, height = bake.GENERATORS[name](T, entry)
    return T, bake.grade(lin, entry["color"]), gloss, height


def broad(T, field):
    """Variation of `field` at features larger than ~1/8 tile: what repeats visibly when the tile does."""
    return T.blur(field, T.n / 16).std()


class NormalEncodingTests(unittest.TestCase):
    def test_flat_height_encodes_to_a_single_colour(self):
        T = bake.Tile(64, 0.5, 1)
        rgb = bake.encode_normal(np.zeros((64, 64)), T.px)
        self.assertEqual(np.unique(rgb.reshape(-1, 3), axis=0).tolist(), [[128, 128, 255]])

    def test_encoding_is_deterministic(self):
        T = bake.Tile(64, 0.5, 1)
        height = 0.00002 * T.noise(2, 20)
        self.assertTrue(np.array_equal(bake.encode_normal(height, T.px), bake.encode_normal(height, T.px)))


class FloorLayoutTests(unittest.TestCase):
    def test_every_row_has_two_or_three_boards_staggered_against_its_neighbours(self):
        for seed in range(40):
            rows = bake.floor_layout(np.random.default_rng(seed), rows=15, joists=6)
            self.assertEqual(len(rows), 15)
            for r, joints in enumerate(rows):
                self.assertIn(len(joints), (2, 3), (seed, r, joints))
                self.assertFalse(set(joints) & set(rows[r - 1]), (seed, r, joints, rows[r - 1]))
                spans = np.diff(sorted(joints) + [sorted(joints)[0] + 6])
                self.assertGreaterEqual(spans.min(), 2, (seed, r, joints))     # boards at least 2 joist bays


class BroadVariationTests(unittest.TestCase):
    """Nothing broad enough to repeat visibly when the tile repeats, in colour or in gloss."""

    def assertNoClouds(self, name):
        T, lin, gloss, _ = generate(name)
        luma = lin @ LUMA
        self.assertLess(broad(T, luma) / luma.mean(), 0.008, f"{name}: broad colour variation")
        self.assertLess(broad(T, gloss), 0.003, f"{name}: broad gloss variation")

    def test_brass(self):
        self.assertNoClouds("brass")

    def test_iron(self):
        self.assertNoClouds("iron")

    def test_ceiling(self):
        self.assertNoClouds("ceiling")

    def test_ceiling_tile_spans_two_metres(self):
        self.assertEqual(kit.table()["ceiling"]["uv_metres"], 2.0)


class MetalTests(unittest.TestCase):
    def test_brass_polish_lines_register_in_the_gloss(self):
        _, _, gloss, _ = generate("brass")
        self.assertGreater(gloss.std(), 0.02)

    def test_iron_rusts_in_its_low_spots(self):
        _, lin, _, height = generate("iron")
        redness = lin[..., 0] / (lin[..., 2] + 1e-6)
        low = height < np.percentile(height, 5)
        high = height > np.percentile(height, 50)
        self.assertGreater(redness[low].mean(), 1.15 * redness[high].mean())


class AgedBrassTests(unittest.TestCase):
    def test_brass_shows_bright_and_tarnished_metal_on_a_small_part(self):
        """Value variation at 5-20 mm (a watch cover, a hinge): blurred to 2 mm, luma still varies by > 5 %."""
        T, lin, _, _ = generate("brass")
        luma = T.blur(lin @ LUMA, T.mm(2.0))
        self.assertGreater(luma.std() / luma.mean(), 0.05)

    def test_tarnished_brass_is_greyer_than_bright_brass(self):
        T, lin, _, _ = generate("brass")
        luma = lin @ LUMA
        sat = (lin.max(axis=-1) - lin.min(axis=-1)) / (lin.max(axis=-1) + 1e-9)
        dark, bright = luma < np.percentile(luma, 20), luma > np.percentile(luma, 80)
        self.assertLess(sat[dark].mean(), sat[bright].mean())


class SteelTests(unittest.TestCase):
    """Hand-tool steel reads as ground steel: the grinding lines dominate and oxide is rare and soft. An even cover of
    dark blotches (35 % of the tile) made the hammer head read as granite or camouflage."""

    def test_oxide_is_rare(self):
        _, lin, _, _ = generate("steel")
        luma = lin @ LUMA
        self.assertLess((luma < 0.85 * np.median(luma)).mean(), 0.04, "share of the tile darkened by oxide")

    def test_grinding_lines_dominate(self):
        """The lines run along U: luma changes far more across them (along V) than along them."""
        _, lin, _, _ = generate("steel")
        luma = lin @ LUMA
        across, along = np.abs(np.diff(luma, axis=0)).mean(), np.abs(np.diff(luma, axis=1)).mean()
        self.assertGreater(across / along, 2.0)


class SheetTests(unittest.TestCase):
    """The note and the jar label: one sheet each, mapped once (the tile spans the sheet's width)."""

    def sheet(self, name, n):
        entry = kit.table()[name]
        T = bake.Tile(n, entry["uv_metres"], bake.SEEDS[name])
        lin, _, _ = bake.GENERATORS[name](T, entry)
        luma = lin @ LUMA
        ink = luma < 0.6 * np.median(luma)
        mm_v, mm_u = T.v * T.px * 1000, T.u * T.px * 1000
        return ink, mm_u, mm_v

    def test_note_carries_lines_of_writing_inside_its_margins(self):
        ink, u, v = self.sheet("note", 1024)
        self.assertGreater(ink.mean(), 0.01, "the note shows writing")
        margin = (u < 10) | (u > 150) | (v < 10) | (v > 110)
        self.assertFalse(ink[margin].any(), "ink stays inside the margins of the 160 x 120 mm sheet")
        rows = ink.any(axis=1)
        lines = np.count_nonzero(np.diff(rows.astype(int)) == 1)
        self.assertGreaterEqual(lines, 5, "several lines of writing")

    def test_label_writing_stays_on_the_label(self):
        ink, u, v = self.sheet("jar_label", 512)
        w, h = bake.LABEL_SIZE
        self.assertAlmostEqual(kit.table()["jar_label"]["uv_metres"] * 1000, w)
        on = (v > 1.5) & (v < h - 1.5) & (u > 1.5) & (u < w - 1.5)
        self.assertGreater(ink[on].mean(), 0.03, "'수리 대기' is written on the label")
        # Beyond the label (unmapped) only the paper's own specks: no stroke (one would be ~0.2 % of it).
        self.assertLess(ink[v > h].mean(), 0.0005, "nothing written beyond the label")

    def test_label_text_is_the_examine_text(self):
        """obj.gear_jar (strings.tsv, the text the game shows) quotes what the lid's label reads."""
        with open(STRINGS, encoding="utf-8") as f:
            header, *lines = [line.rstrip("\n").split("\t") for line in f]
        text = next(cols for cols in lines if cols[0] == "obj.gear_jar")[header.index("ko")]
        self.assertEqual(re.findall(r"'([^']+)'", text), [bake.LABEL_TEXT], text)
        self.assertTrue(all(ch in bake.LABEL_GLYPHS for ch in bake.LABEL_TEXT if ch != " "))


class AgingAtlasTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        entry = kit.table()["aging"]
        T = bake.Tile(kit.AGING_SIZE, 1.0, bake.SEEDS["aging"])
        cls.rgb, cls.alpha, _ = bake.aging(T, entry)

    def test_every_region_has_coverage_and_the_gutters_none(self):
        used = np.zeros_like(self.alpha, dtype=bool)
        for name, (x0, y0, x1, y1, _, _) in kit.AGING.items():
            self.assertGreater(self.alpha[y0:y1, x0:x1].max(), 0.1, name)
            used[y0:y1, x0:x1] = True
        self.assertEqual(self.alpha[~used].max(), 0.0)

    def region(self, name):
        x0, y0, x1, y1, _, _ = kit.AGING[name]
        return self.alpha[y0:y1, x0:x1]

    def band(self, name, lo, hi, axis):
        """Mean coverage of the slice lo..hi (fractions) of a region, across rows (axis 0, up) or columns (axis 1)."""
        r = self.region(name)
        n = r.shape[axis]
        return r.take(range(int(lo * n), int(hi * n)), axis=axis).mean()

    def test_aging_is_restrained(self):
        """Lived-in, not ruined: no room decal covers its surface by more than 65 % (the coat's oil soaks in deeper,
        up to 80 %), and each wall band fades out, so the wall between the cornice and the dado rail stays clean."""
        for name in kit.AGING:
            self.assertLessEqual(self.region(name).max(), 0.8 if name.startswith("oil") else 0.65, name)
        self.assertLess(self.band("top", 0.0, 0.25, 0), 0.15, "the browning's lowest quarter")
        self.assertLess(self.band("low", 0.5, 1.0, 0), 0.12, "the rub band's upper half")

    def test_aging_reads_from_the_wall_views(self):
        """Strong enough to change the read of the room at game distance (at the first pass the walls still read clean
        and new): the browning under the cornice, the rub band over the dado rail, the dirt in the corners, the dust
        along the skirting and the worn floor paths each cover their surface well where they gather."""
        self.assertGreater(self.region("top").mean(), 0.27, "under the cornice")
        self.assertGreater(self.band("top", 0.75, 1.0, 0), 0.5, "the top quarter, at the cornice")
        self.assertGreater(self.band("low", 0.0, 0.25, 0), 0.3, "just above the dado rail")
        for k in range(4):
            self.assertGreater(self.band(f"corner{k}", 0.0, 1 / 3, 1), 0.3, f"corner{k}'s first 10 cm")
        wear = self.region("wear")
        h, w = wear.shape
        self.assertGreater(wear[h // 4:3 * h // 4, w // 4:3 * w // 4].mean(), 0.3, "a worn patch's middle")
        self.assertGreater(self.region("floor_edge").mean(), 0.13, "dirt along the skirting")
        self.assertGreater(self.region("skirting").mean(), 0.15, "grime and scuffs on the skirting")
        self.assertGreater(self.band("skirting", 0.0, 1 / 3, 0), 1.5 * self.band("skirting", 2 / 3, 1.0, 0),
                           "the skirting's grime gathers toward the floor")

    def colour_luma(self, name):
        """Linear luma of a region's colour, weighted by its coverage."""
        x0, y0, x1, y1, _, _ = kit.AGING[name]
        a = self.alpha[y0:y1, x0:x1]
        return float(((self.rgb[y0:y1, x0:x1] @ LUMA) * a).sum() / a.sum())

    def test_grime_is_darker_than_what_it_lies_on(self):
        """Where the room gathers dirt (the corners, the rub band, the skirting, the floor along it) the decal darkens
        the surface under it. The skirting is dark walnut: its pale scrapes lightened it, and grey dust lightened the
        floor along it, so both read brighter aged than clean."""
        def surface(name):
            return float(bake.to_lin(kit.table()[name]["color"]) @ LUMA)
        for name in ("corner0", "corner1", "corner2", "corner3", "low"):
            self.assertLess(self.colour_luma(name), 0.35 * surface("wallpaper"), name)
        self.assertLess(self.colour_luma("skirting"), 0.5 * surface("dark_walnut"), "skirting")
        self.assertLess(self.colour_luma("floor_edge"), 0.8 * surface("floor"), "floor_edge")

    def test_regions_fit_the_atlas_without_overlap(self):
        boxes = list(kit.AGING.values())
        for i, a in enumerate(boxes):
            self.assertTrue(0 <= a[0] < a[2] <= kit.AGING_SIZE and 0 <= a[1] < a[3] <= kit.AGING_SIZE, a)
            for b in boxes[i + 1:]:
                self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (a, b))


class DawnDoorwayTests(unittest.TestCase):
    """The open doorway's daylight (materials.json dawn_doorway, door.py's doorway_glow): a light, not a flat card."""

    def rows(self):
        img = bake.dawn_doorway(np.random.default_rng(1)) / 255.0      # rows bottom (the threshold, V = 0) up
        return img, bake.to_lin(img) @ LUMA

    def test_it_is_an_emission_map_on_a_black_surface_that_casts_no_shadow(self):
        e = kit.table()["dawn_doorway"]
        self.assertEqual(e["color"], [0, 0, 0])
        self.assertTrue(e["emission_map"])
        self.assertEqual(e["texture"], "kit/dawn_doorway")
        self.assertFalse(e["shadows"])
        self.assertFalse(e["maps"])
        self.assertTrue(all(0 < c < 1 for c in e["emission"]), e["emission"])

    def test_brightest_at_the_threshold_falling_off_upward(self):
        img, luma = self.rows()
        tenth = len(luma) // 10
        bands = [luma[k * tenth:(k + 1) * tenth].mean() for k in range(10)]
        self.assertTrue(all(a > b for a, b in zip(bands, bands[1:])), np.round(bands, 3))
        self.assertGreater(bands[0], 2.0 * bands[-1], np.round(bands, 3))

    def test_warm_low_and_cool_high(self):
        img, _ = self.rows()
        bottom, top = img[:10].reshape(-1, 3).mean(axis=0), img[-10:].reshape(-1, 3).mean(axis=0)
        self.assertGreater(bottom[0] / bottom[2], 1.0)
        self.assertLess(top[0] / top[2], 0.8)

    def test_a_little_darker_along_the_jambs(self):
        _, luma = self.rows()
        edge, middle = luma[:, :4].mean(), luma[:, luma.shape[1] // 2 - 8:luma.shape[1] // 2 + 8].mean()
        self.assertLess(edge, 0.95 * middle)
        self.assertGreater(edge, 0.7 * middle)

    def test_below_clipping(self):
        img, _ = self.rows()
        self.assertLess(img.max(), 250 / 255)
