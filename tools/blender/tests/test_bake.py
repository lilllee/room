"""Bake tests: the structural rules the texture review found broken, checked on the generators' own fields.

They run inside Blender (see run_tests.py) at 512 px, so each generator draws its tile at a quarter of its
baked resolution: the same physical scales, fewer pixels.
"""
import unittest

import numpy as np

import kit
from kit import bake

LUMA = np.array([0.2126, 0.7152, 0.0722])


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
        self.assertEqual(bake.LABEL_TEXT, "수리 대기")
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

    def test_aging_is_restrained(self):
        """Lived-in, not ruined: no room decal covers its surface by more than 65 % (the coat's oil soaks in deeper,
        up to 80 %), and most of each wall band is light."""
        for name, (x0, y0, x1, y1, _, _) in kit.AGING.items():
            self.assertLessEqual(self.alpha[y0:y1, x0:x1].max(), 0.8 if name.startswith("oil") else 0.65, name)
        for band in ("top", "low"):
            x0, y0, x1, y1, _, _ = kit.AGING[band]
            self.assertLess(np.median(self.alpha[y0:y1, x0:x1]), 0.2, band)

    def test_regions_fit_the_atlas_without_overlap(self):
        boxes = list(kit.AGING.values())
        for i, a in enumerate(boxes):
            self.assertTrue(0 <= a[0] < a[2] <= kit.AGING_SIZE and 0 <= a[1] < a[3] <= kit.AGING_SIZE, a)
            for b in boxes[i + 1:]:
                self.assertFalse(a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3], (a, b))
