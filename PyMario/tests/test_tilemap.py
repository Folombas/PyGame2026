"""Tests for ASCII tile maps, block logic and bundled levels."""

from __future__ import annotations

import unittest

import pygame

from config import BLOCK_BUMP_TIME, TILE_SIZE, WINDOW_HEIGHT, WINDOW_WIDTH
from src.engine.camera import Camera
from src.world.background import draw_background
from src.world.levels import LEVELS
from src.world.tilemap import SOLID_CHARS, BlockHit, TileMap
from tests.helpers import init_pygame

_PARSE_ROWS = (
    "        ",
    "   o    ",
    "   g h  ",
    "  S   F ",
    "########",
)
_BLOCK_ROWS = (
    "        ",
    "        ",
    "  B?MB  ",
    "  S     ",
    "########",
)


class TileMapTests(unittest.TestCase):
    """Parsing, validation, block hits and rendering smoke checks."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def test_invalid_maps_raise_value_error(self) -> None:
        with self.assertRaises(ValueError):
            TileMap(())
        with self.assertRaises(ValueError):
            TileMap(("",))
        with self.assertRaises(ValueError):
            TileMap(("S", "##"), tile_size=0)
        with self.assertRaises(ValueError):
            TileMap(("S", "##"), tile_size=-4)
        with self.assertRaises(ValueError):
            TileMap(("S ", "###"))  # row length mismatch
        with self.assertRaises(ValueError):
            TileMap(("SX", "##"))  # unknown character
        with self.assertRaises(ValueError):
            TileMap(("  ", "##"))  # missing spawn
        with self.assertRaises(ValueError):
            TileMap(("SS", "##"))  # duplicate spawn

    def test_markers_and_special_cells_are_parsed(self) -> None:
        tilemap = TileMap(_PARSE_ROWS)
        self.assertEqual(tilemap.width, 8)
        self.assertEqual(tilemap.height, 5)
        self.assertEqual(tilemap.pixel_width, 8 * TILE_SIZE)
        self.assertEqual(tilemap.pixel_height, 5 * TILE_SIZE)
        self.assertEqual(tilemap.player_spawn, (2, 3))
        self.assertEqual(tilemap.coin_positions, ((3, 1),))
        self.assertEqual(
            tilemap.enemy_spawns, (("goomba", 3, 2), ("hopper", 5, 2))
        )
        # Spawn/coin/enemy markers are consumed and leave empty cells.
        for tx, ty in ((3, 1), (3, 2), (5, 2), (2, 3)):
            self.assertEqual(tilemap.get(tx, ty), " ")
            self.assertFalse(tilemap.is_solid(tx, ty))
        # The flag stays in the grid as a non-solid visual tile.
        self.assertEqual(tilemap.get(6, 3), "F")
        self.assertFalse(tilemap.is_solid(6, 3))
        self.assertIsNotNone(tilemap.finish_rect)
        # The goal band starts at the top of the map so it cannot be jumped over.
        self.assertEqual(
            tilemap.finish_rect, pygame.Rect(225, 0, 18, 4 * TILE_SIZE)
        )
        self.assertIsNone(TileMap(("S  ", "###")).finish_rect)

    def test_out_of_bounds_lookups_are_empty_and_non_solid(self) -> None:
        tilemap = TileMap(_PARSE_ROWS)
        for tx, ty in ((-1, 0), (0, -1), (8, 0), (0, 5), (99, 99)):
            self.assertEqual(tilemap.get(tx, ty), " ")
            self.assertFalse(tilemap.is_solid(tx, ty))

    def test_set_tile_and_solid_characters(self) -> None:
        tilemap = TileMap(_PARSE_ROWS)
        for char in SOLID_CHARS:
            tilemap.set_tile(0, 0, char)
            self.assertTrue(tilemap.is_solid(0, 0))
        for char in (" ", "F"):
            tilemap.set_tile(0, 0, char)
            self.assertFalse(tilemap.is_solid(0, 0))
        with self.assertRaises(ValueError):
            tilemap.set_tile(0, 0, "S")
        with self.assertRaises(IndexError):
            tilemap.set_tile(8, 0, "#")
        with self.assertRaises(IndexError):
            tilemap.set_tile(-1, 0, "#")

    def test_question_blocks_yield_coin_then_become_used(self) -> None:
        tilemap = TileMap(_BLOCK_ROWS)
        self.assertEqual(tilemap.hit_block(3, 2, False), BlockHit(3, 2, "coin"))
        self.assertEqual(tilemap.get(3, 2), "U")
        self.assertEqual(tilemap.bumps[(3, 2)], BLOCK_BUMP_TIME)
        tilemap.update(BLOCK_BUMP_TIME * 0.5)
        self.assertIn((3, 2), tilemap.bumps)
        tilemap.update(BLOCK_BUMP_TIME)
        self.assertNotIn((3, 2), tilemap.bumps)
        self.assertEqual(tilemap.hit_block(3, 2, False), BlockHit(3, 2, "used"))
        self.assertIn((3, 2), tilemap.bumps)
        # update ignores non-positive dt.
        tilemap.update(0.0)
        tilemap.update(-1.0)
        self.assertIn((3, 2), tilemap.bumps)

    def test_is_bumping_tracks_bump_animation_window(self) -> None:
        tilemap = TileMap(_BLOCK_ROWS)
        self.assertFalse(tilemap.is_bumping(3, 2))
        tilemap.hit_block(3, 2, False)
        self.assertTrue(tilemap.is_bumping(3, 2))
        tilemap.update(BLOCK_BUMP_TIME + 0.001)
        self.assertFalse(tilemap.is_bumping(3, 2))

    def test_mushroom_block_becomes_used(self) -> None:
        tilemap = TileMap(_BLOCK_ROWS)
        self.assertEqual(tilemap.hit_block(4, 2, False), BlockHit(4, 2, "mushroom"))
        self.assertEqual(tilemap.get(4, 2), "U")
        self.assertIn((4, 2), tilemap.bumps)
        self.assertEqual(tilemap.hit_block(4, 2, True), BlockHit(4, 2, "used"))

    def test_bricks_bump_for_small_and_break_for_big(self) -> None:
        tilemap = TileMap(_BLOCK_ROWS)
        self.assertEqual(
            tilemap.hit_block(2, 2, False), BlockHit(2, 2, "brick_bump")
        )
        self.assertEqual(tilemap.get(2, 2), "B")
        self.assertIn((2, 2), tilemap.bumps)
        self.assertEqual(
            tilemap.hit_block(2, 2, True), BlockHit(2, 2, "brick_break")
        )
        self.assertEqual(tilemap.get(2, 2), " ")
        self.assertNotIn((2, 2), tilemap.bumps)
        # A second brick breaks directly for a big player.
        self.assertEqual(
            tilemap.hit_block(5, 2, True), BlockHit(5, 2, "brick_break")
        )
        self.assertEqual(tilemap.get(5, 2), " ")

    def test_non_interactive_tiles_ignore_hits(self) -> None:
        tilemap = TileMap(_BLOCK_ROWS)
        self.assertIsNone(tilemap.hit_block(0, 4, True))  # ground
        self.assertIsNone(tilemap.hit_block(0, 0, True))  # empty
        tilemap.hit_block(2, 2, True)
        self.assertIsNone(tilemap.hit_block(2, 2, True))  # already broken

    def test_bundled_levels_are_valid_and_varied(self) -> None:
        self.assertGreaterEqual(len(LEVELS), 3)
        names = [level.name for level in LEVELS]
        self.assertEqual(len(names), len(set(names)))
        themes = [level.theme for level in LEVELS]
        self.assertEqual(themes, ["day", "sunset", "night", "desert", "jungle"])
        for level in LEVELS:
            with self.subTest(level=level.name):
                self.assertGreater(level.time_limit, 0)
                self.assertEqual(len(set(len(row) for row in level.rows)), 1)
                tilemap = TileMap(level.rows)
                self.assertEqual(tilemap.height, 15)
                self.assertGreater(tilemap.width, 60)
                spawn_x, spawn_y = tilemap.player_spawn
                self.assertTrue(tilemap.is_solid(spawn_x, spawn_y + 1))
                self.assertIsNotNone(tilemap.finish_rect)
                finish = tilemap.finish_rect
                assert finish is not None
                self.assertGreaterEqual(finish.left, 0)
                self.assertLessEqual(finish.right, tilemap.pixel_width)
                self.assertGreaterEqual(finish.top, 0)
                self.assertLessEqual(finish.bottom, tilemap.pixel_height)

                self.assertGreaterEqual(len(tilemap.coin_positions), 20)
                kinds = {kind for kind, _, _ in tilemap.enemy_spawns}
                self.assertEqual(kinds, {"goomba", "hopper"})
                for _, tx, ty in tilemap.enemy_spawns:
                    self.assertTrue(tilemap.is_solid(tx, ty + 1))

                row_text = "".join(level.rows)
                for marker in ("?", "M", "B", "[", "]", "{", "}", "F"):
                    self.assertIn(marker, row_text)

    def test_drawing_every_level_theme_works_headless(self) -> None:
        surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        for level in LEVELS:
            with self.subTest(level=level.name):
                tilemap = TileMap(level.rows)
                camera = Camera(
                    WINDOW_WIDTH,
                    WINDOW_HEIGHT,
                    tilemap.pixel_width,
                    tilemap.pixel_height,
                )
                spawn_tx, spawn_ty = tilemap.player_spawn
                camera.snap_to(
                    pygame.Rect(
                        spawn_tx * TILE_SIZE,
                        spawn_ty * TILE_SIZE,
                        TILE_SIZE,
                        TILE_SIZE,
                    )
                )
                surface.fill((1, 2, 3))
                draw_background(surface, camera.x, level.theme, 0.5)
                tilemap.draw(surface, camera)
                self.assertNotEqual(
                    surface.get_at((WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))[:3],
                    (1, 2, 3),
                )


if __name__ == "__main__":
    unittest.main()
