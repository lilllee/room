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
