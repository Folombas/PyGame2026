"""Tests for ASCII tile maps, block logic and bundled levels."""

from __future__ import annotations

import unittest

import pygame

from config import BLOCK_BUMP_TIME, TILE_SIZE, WINDOW_HEIGHT, WINDOW_WIDTH
from src.engine.camera import Camera
from src.world import background as background_module
from src.world.background import THEME_LABELS, THEMES, draw_background
from src.world.levels import LEVELS
from src.entities.player import Player, PlayerInput
from src.world import tile_collision
from src.world import tile_renderer
from src.world.tilemap import SOLID_CHARS, BlockHit, TileMap
from src.world.tile_renderer import TileRenderer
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
        self.assertGreaterEqual(len(LEVELS), 5)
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

    def test_new_markers_parse_into_hazards_climbables_and_palms(self) -> None:
        rows = (
            "        ",
            "   L    ",
            "S  P C  ",
            "~~~~~~~~",
        )
        tilemap = TileMap(rows, theme="desert")
        self.assertEqual(tilemap.theme, "desert")
        self.assertEqual(tilemap.hazard_positions, ((5, 2),))
        self.assertEqual(tilemap.climbable_positions, ((3, 1),))
        self.assertEqual(tilemap.palm_positions, ((3, 2),))
        self.assertEqual(len(tilemap.hazard_rects), 1)
        hazard = tilemap.hazard_rects[0]
        self.assertEqual(
            hazard,
            pygame.Rect(
                5 * TILE_SIZE + TILE_SIZE // 5,
                2 * TILE_SIZE + TILE_SIZE // 5,
                TILE_SIZE - 2 * (TILE_SIZE // 5),
                TILE_SIZE - TILE_SIZE // 5,
            ),
        )
        self.assertTrue(tilemap.is_hazard(5, 2))
        self.assertFalse(tilemap.is_solid(5, 2))
        self.assertTrue(tilemap.is_climbable(3, 1))
        self.assertFalse(tilemap.is_solid(3, 1))
        self.assertTrue(tilemap.is_solid(3, 2))
        self.assertTrue(tilemap.is_solid(0, 3))
        self.assertFalse(tilemap.is_hazard(0, 0))
        vine_rect = pygame.Rect(
            3 * TILE_SIZE + 6, 1 * TILE_SIZE, 24, 32
        )
        self.assertTrue(tilemap.climbable_at_rect(vine_rect))
        self.assertEqual(
            tilemap.climbable_bounds_at_rect(vine_rect),
            (TILE_SIZE, 2 * TILE_SIZE),
        )
        self.assertFalse(
            tilemap.climbable_at_rect(
                pygame.Rect(0, 0, TILE_SIZE, TILE_SIZE)
            )
        )
        self.assertIsNone(
            tilemap.climbable_bounds_at_rect(
                pygame.Rect(0, 0, TILE_SIZE, TILE_SIZE)
            )
        )
        # An unknown marker is still rejected.
        with self.assertRaises(ValueError):
            TileMap(("Z", "S"))

    def test_solid_palm_trunk_blocks_and_supports_the_player(self) -> None:
        rows = (
            "      ",
            "      ",
            "      ",
            "   P  ",
            "S  P  ",
            "######",
        )
        tilemap = TileMap(rows, theme="jungle")
        floor_top = 5 * TILE_SIZE
        player = Player(TILE_SIZE + 6.0, float(floor_top - 32))
        player.on_ground = True
        for _ in range(90):
            player.update(1.0 / 60.0, PlayerInput(right=True), tilemap)
        palm_left = 3 * TILE_SIZE
        self.assertLess(player.x, palm_left)
        self.assertLessEqual(player.x + player.width, float(palm_left) + 0.5)
        # Dropping from above lands on the solid palm top.
        player = Player(3 * TILE_SIZE + 6.0, 20.0)
        for _ in range(90):
            player.update(1.0 / 60.0, PlayerInput(), tilemap)
        self.assertTrue(player.on_ground)
        self.assertAlmostEqual(player.bottom, 3 * TILE_SIZE, delta=0.5)

    def test_desert_and_jungle_backgrounds_are_cached_and_distinct(self) -> None:
        for theme_name in ("desert", "jungle"):
            self.assertIn(theme_name, THEMES)
            self.assertIn(theme_name, THEME_LABELS)
        surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        for theme_name in ("desert", "jungle"):
            surface.fill((1, 2, 3))
            draw_background(surface, 120.0, theme_name, 0.7)
            first = surface.get_at((WINDOW_WIDTH // 2, WINDOW_HEIGHT // 2))[:3]
            self.assertNotEqual(first, (1, 2, 3))
            keys_after_first = {
                key
                for key in background_module._LAYER_CACHE
                if key[0] == theme_name
            }
            self.assertTrue(keys_after_first)
            for step in range(3):
                draw_background(surface, 160.0 + step * 25.0, theme_name, 1.0)
            keys_after_more = {
                key
                for key in background_module._LAYER_CACHE
                if key[0] == theme_name
            }
            self.assertEqual(keys_after_first, keys_after_more)

    def test_background_caches_stay_bounded_and_reuse_layer_entries(self) -> None:
        saved_gradients = dict(background_module._GRADIENT_CACHE)
        saved_layers = dict(background_module._LAYER_CACHE)
        saved_clips = dict(background_module._LAYER_CLIPS)
        try:
            background_module._GRADIENT_CACHE.clear()
            background_module._LAYER_CACHE.clear()
            background_module._LAYER_CLIPS.clear()
            for index in range(20):
                surface = pygame.Surface((96, 80 + index))
                draw_background(surface, 30.0 + index, "desert", 0.25)
                draw_background(surface, 30.0 + index, "jungle", 0.25)
            self.assertLessEqual(
                len(background_module._GRADIENT_CACHE),
                background_module._GRADIENT_CACHE_LIMIT,
            )
            self.assertLessEqual(
                len(background_module._LAYER_CACHE),
                background_module._LAYER_CACHE_LIMIT,
            )
            self.assertEqual(
                set(background_module._LAYER_CACHE),
                set(background_module._LAYER_CLIPS),
            )
            first = background_module._layer("jungle", "far", 540)
            second = background_module._layer("jungle", "far", 540)
            self.assertIs(first, second)
            self.assertIn(
                ("jungle", "far", background_module._LAYER_PERIOD, 540),
                background_module._LAYER_CACHE,
            )
            clip = background_module._LAYER_CLIPS[
                ("jungle", "far", background_module._LAYER_PERIOD, 540)
            ]
            self.assertLess(clip.height, 540)
            self.assertGreater(clip.width, 0)
        finally:
            background_module._GRADIENT_CACHE.clear()
            background_module._GRADIENT_CACHE.update(saved_gradients)
            background_module._LAYER_CACHE.clear()
            background_module._LAYER_CACHE.update(saved_layers)
            background_module._LAYER_CLIPS.clear()
            background_module._LAYER_CLIPS.update(saved_clips)

    def test_desert_and_jungle_levels_use_theme_specific_markers(self) -> None:
        by_theme = {level.theme: level for level in LEVELS}
        self.assertIn("desert", by_theme)
        self.assertIn("jungle", by_theme)
        desert = TileMap(by_theme["desert"].rows, theme="desert")
        self.assertGreaterEqual(len(desert.hazard_positions), 3)
        self.assertGreaterEqual(len(desert.palm_positions), 4)
        self.assertFalse(desert.is_solid(*desert.hazard_positions[0]))
        self.assertTrue(desert.hazard_rects)
        self.assertFalse(desert.climbable_positions)
        jungle = TileMap(by_theme["jungle"].rows, theme="jungle")
        self.assertGreaterEqual(len(jungle.climbable_positions), 5)
        self.assertGreaterEqual(len(jungle.palm_positions), 4)
        self.assertEqual(jungle.hazard_positions, ())
        self.assertTrue(jungle.is_climbable(*jungle.climbable_positions[0]))
        self.assertTrue(jungle.is_solid(*jungle.palm_positions[0]))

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


class TileRendererAndCollisionSplitTests(unittest.TestCase):
    """Renderer cache keying/invalidation and pure collision helpers."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def setUp(self) -> None:
        self._saved_tiles = dict(tile_renderer._TILE_SURFACE_CACHE)
        tile_renderer.clear_tile_surface_cache()

    def tearDown(self) -> None:
        tile_renderer.clear_tile_surface_cache()
        tile_renderer._TILE_SURFACE_CACHE.update(self._saved_tiles)

    def test_tilemap_owns_renderer_and_delegates_surfaces(self) -> None:
        tilemap = TileMap(_BLOCK_ROWS)
        self.assertIsInstance(tilemap.renderer, TileRenderer)
        self.assertIs(tilemap.renderer.tilemap, tilemap)
        surface = tilemap._tile_surface("ground_top")
        self.assertIs(surface, tilemap.renderer.tile_surface("ground_top"))
        self.assertIs(surface, tilemap._tile_surface("ground_top"))

    def test_surface_cache_key_covers_size_theme_kind_and_variants(self) -> None:
        day = TileMap(_BLOCK_ROWS, theme="day")
        day_same = TileMap(_BLOCK_ROWS, theme="day")
        desert = TileMap(_BLOCK_ROWS, theme="desert")
        scaled = TileMap(_BLOCK_ROWS, tile_size=18, theme="day")

        day_top = day.renderer.tile_surface("ground_top")
        self.assertIs(day_top, day_same.renderer.tile_surface("ground_top"))
        self.assertIsNot(day_top, desert.renderer.tile_surface("ground_top"))
        self.assertIsNot(day_top, scaled.renderer.tile_surface("ground_top"))
        self.assertIsNot(
            day_top, day.renderer.tile_surface("ground_top", top=True)
        )
        cache = tile_renderer._TILE_SURFACE_CACHE
        self.assertIn((TILE_SIZE, "day", "ground_top", False, False), cache)
        self.assertIn((TILE_SIZE, "desert", "ground_top", False, False), cache)
        self.assertIn((18, "day", "ground_top", False, False), cache)
        self.assertIn((TILE_SIZE, "day", "ground_top", True, False), cache)

    def test_surface_cache_limit_evicts_oldest_entry(self) -> None:
        cache: dict[object, object] = {}
        for index in range(5):
            tile_renderer._cache_put(cache, index, f"value-{index}", 3)
        self.assertEqual(list(cache), [2, 3, 4])
        self.assertEqual(len(cache), 3)
        self.assertEqual(tile_renderer._TILE_SURFACE_CACHE_LIMIT, 96)

    def test_set_tile_invalidates_cached_draw_grid(self) -> None:
        tilemap = TileMap(_PARSE_ROWS)
        first_grid = tilemap._get_draw_grid()
        self.assertIs(first_grid, tilemap._get_draw_grid())
        self.assertIsNotNone(first_grid[4][1])
        tilemap.set_tile(1, 4, " ")
        second_grid = tilemap._get_draw_grid()
        self.assertIsNot(first_grid, second_grid)
        self.assertIsNot(first_grid[4][1], second_grid[4][1])
        # The changed tile is now represented by no cached surface.
        self.assertIsNone(second_grid[4][1])

    def test_renderer_draw_only_visits_visible_cells(self) -> None:
        tilemap = TileMap(_PARSE_ROWS)
        camera = Camera(
            WINDOW_WIDTH,
            WINDOW_HEIGHT,
            tilemap.pixel_width,
            tilemap.pixel_height,
        )
        surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        surface.fill((7, 8, 9))
        tilemap.draw(surface, camera)
        self.assertNotEqual(
            surface.get_at((TILE_SIZE // 2, 4 * TILE_SIZE + 10))[:3],
            (7, 8, 9),
        )
        # A camera offset shifts the rendered grid without changing cache keys.
        camera.x = 4
        camera.y = 3
        before = set(tile_renderer._TILE_SURFACE_CACHE)
        surface.fill((7, 8, 9))
        tilemap.draw(surface, camera)
        self.assertEqual(set(tile_renderer._TILE_SURFACE_CACHE), before)
        self.assertNotEqual(
            surface.get_at((TILE_SIZE // 2 - 4, 4 * TILE_SIZE + 10 - 3))[:3],
            (7, 8, 9),
        )

    def test_pure_collision_helpers_match_tilemap_queries(self) -> None:
        rows = (
            "        ",
            "   L    ",
            "S  L C  ",
            "   L    ",
            "~~~~~~~~",
        )
        tilemap = TileMap(rows, theme="desert")
        for tx, ty in ((0, 4), (3, 1), (5, 2), (0, 0)):
            self.assertEqual(
                tilemap.is_solid(tx, ty),
                tile_collision.is_solid(tilemap, tx, ty),
            )
            self.assertEqual(
                tilemap.is_hazard(tx, ty),
                tile_collision.is_hazard(tilemap, tx, ty),
            )
            self.assertEqual(
                tilemap.is_climbable(tx, ty),
                tile_collision.is_climbable(tilemap, tx, ty),
            )
        rect = pygame.Rect(3 * TILE_SIZE + 8, TILE_SIZE + 8, 20, 20)
        self.assertTrue(tile_collision.climbable_at_rect(tilemap, rect))
        self.assertEqual(
            tile_collision.climbable_bounds_at_rect(tilemap, rect),
            (TILE_SIZE, 4 * TILE_SIZE),
        )
        gap_rows = (
            "        ",
            "   L    ",
            "        ",
            "   LL   ",
            "S  LL   ",
            "########",
        )
        gapped = TileMap(gap_rows, theme="jungle")
        low_rect = pygame.Rect(3 * TILE_SIZE + 8, 3 * TILE_SIZE + 8, 20, 20)
        self.assertEqual(
            tile_collision.climbable_bounds_at_rect(gapped, low_rect),
            (3 * TILE_SIZE, 5 * TILE_SIZE),
        )
        high_rect = pygame.Rect(
            3 * TILE_SIZE + 8, TILE_SIZE + 8, 20, 20
        )
        self.assertEqual(
            tile_collision.climbable_bounds_at_rect(gapped, high_rect),
            (TILE_SIZE, 2 * TILE_SIZE),
        )
        self.assertEqual(
            tile_collision.hazard_rect(TILE_SIZE, 5, 2),
            tilemap.hazard_rects[0],
        )


if __name__ == "__main__":
    unittest.main()
