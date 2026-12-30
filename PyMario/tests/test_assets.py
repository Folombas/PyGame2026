"""Tests for safe optional asset loading and procedural fallbacks."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pygame

from src import assets
from src.ui import fonts
from tests.helpers import init_pygame


class AssetFallbackTests(unittest.TestCase):
    """Missing or corrupt files must never crash asset loading."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_missing_image_returns_procedural_placeholder(self) -> None:
        missing = self.root / "does_not_exist.png"
        image = assets.load_image(missing)
        self.assertIsInstance(image, pygame.Surface)
        self.assertEqual(image.get_size(), (32, 32))
        # Placeholder is visibly non-transparent checkerboard artwork.
        self.assertNotEqual(image.get_at((0, 0))[:3], (0, 0, 0))
        self.assertNotEqual(image.get_at((0, 0))[:3], image.get_at((8, 0))[:3])

    def test_scaled_fallback_and_cache_reuse(self) -> None:
        missing = self.root / "missing.png"
        first = assets.load_image(missing, size=(18, 12))
        second = assets.load_image(missing, size=(18, 12))
        self.assertIs(first, second)
        self.assertEqual(first.get_size(), (18, 12))

    def test_corrupt_image_falls_back(self) -> None:
        corrupt = self.root / "broken.png"
        corrupt.write_bytes(b"not a real png")
        image = assets.load_image(
            corrupt,
            size=(20, 16),
            fallback_color=(10, 20, 30),
            fallback_accent=(40, 50, 60),
        )
        self.assertEqual(image.get_size(), (20, 16))

    def test_valid_image_loads_with_requested_size(self) -> None:
        source = self.root / "tile.png"
        original = pygame.Surface((10, 10))
        original.fill((12, 200, 90))
        pygame.image.save(original, str(source))

        loaded = assets.load_image(source)
        self.assertEqual(loaded.get_size(), (10, 10))
        self.assertEqual(loaded.get_at((5, 5))[:3], (12, 200, 90))

        scaled = assets.load_image(source, size=(20, 30))
        self.assertEqual(scaled.get_size(), (20, 30))
        self.assertEqual(scaled.get_at((10, 15))[:3], (12, 200, 90))

    def test_invalid_image_arguments_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            assets.load_image(None, size=(0, 10))
        with self.assertRaises(ValueError):
            assets.procedural_placeholder((10, -1))

    def test_missing_and_corrupt_fonts_fall_back(self) -> None:
        missing = assets.load_font(self.root / "missing.ttf", 24)
        self.assertIsInstance(missing, pygame.font.Font)
        self.assertGreater(missing.get_height(), 0)

        corrupt = self.root / "broken.ttf"
        corrupt.write_bytes(b"\x00\x01definitely not a font")
        fallback = assets.load_font(corrupt, 24, bold=True)
        self.assertIsInstance(fallback, pygame.font.Font)
        self.assertGreater(fallback.get_height(), 0)
        rendered = fallback.render("Test", True, (255, 255, 255))
        self.assertGreater(rendered.get_width(), 0)

        # The public UI font helper stays usable as well.
        cached = fonts.get_font(18, bold=True)
        self.assertIs(cached, fonts.get_font(18, bold=True))

    def test_missing_and_corrupt_sounds_return_none(self) -> None:
        self.assertIsNone(assets.load_sound(self.root / "missing.wav"))
        self.assertIsNone(assets.load_sound(None))
        corrupt = self.root / "broken.wav"
        corrupt.write_bytes(b"RIFF-garbage")
        # Either the mixer is unavailable or it rejects the file; both mean
        # the caller receives None instead of an exception.
        self.assertIsNone(assets.load_sound(corrupt))


if __name__ == "__main__":
    unittest.main()
