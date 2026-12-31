"""Geometry regression tests for the three playable ASCII levels."""

from __future__ import annotations

import unittest

from config import PLAYER_SMALL_SIZE, TILE_SIZE
from src.entities.player import Player, PlayerInput
from src.world.levels import LEVELS
from src.world.tilemap import TileMap
from tests.helpers import init_pygame

GROUND_ROW = 13
# A full-speed held jump from an elevated platform covers roughly 6 tiles.
# Requiring at least seven safe floor tiles after a platform edge guarantees
# that jumping off it cannot carry the player into the next pit.
MIN_SAFE_FLOOR_TILES_AFTER_PLATFORM = 7


def _floor_gaps(tilemap: TileMap) -> list[tuple[int, int]]:
    """Return inclusive tile-column ranges of pits in the floor row."""
    gaps: list[tuple[int, int]] = []
    start: int | None = None
    for column in range(tilemap.width + 1):
        air = column < tilemap.width and not tilemap.is_solid(
            column, GROUND_ROW
        )
        if air and start is None:
            start = column
        elif not air and start is not None:
            gaps.append((start, column - 1))
            start = None
    return gaps


def _elevated_platforms(tilemap: TileMap) -> list[tuple[int, int, int]]:
    """Return ``(left, right, row)`` runs of solid top surfaces above ground."""
    platforms: list[tuple[int, int, int]] = []
    for row in range(GROUND_ROW):
        column = 0
        while column < tilemap.width:
            if not tilemap.is_solid(column, row) or (
                row > 0 and tilemap.is_solid(column, row - 1)
            ):
                column += 1
                continue
            end = column
            while (
                end + 1 < tilemap.width
                and tilemap.is_solid(end + 1, row)
                and (row == 0 or not tilemap.is_solid(end + 1, row - 1))
            ):
                end += 1
            platforms.append((column, end, row))
            column = end + 1
    return platforms


class LevelGeometryTests(unittest.TestCase):
    """Levels stay valid, fair and traversable across edits."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def test_required_markers_spawns_and_sizes(self) -> None:
        for level in LEVELS:
            with self.subTest(level=level.name):
                tilemap = TileMap(level.rows)
                self.assertEqual(tilemap.height, 15)
                self.assertGreater(tilemap.width, 60)
                self.assertIsNotNone(tilemap.finish_rect)
                finish = tilemap.finish_rect
                assert finish is not None
                self.assertEqual(finish.top, 0)
                self.assertGreaterEqual(len(tilemap.coin_positions), 20)
                kinds = {kind for kind, _, _ in tilemap.enemy_spawns}
                self.assertEqual(kinds, {"goomba", "hopper"})
                spawn_x, spawn_y = tilemap.player_spawn
                self.assertTrue(tilemap.is_solid(spawn_x, spawn_y + 1))
                for kind, tx, ty in tilemap.enemy_spawns:
                    self.assertTrue(
                        tilemap.is_solid(tx, ty + 1),
                        f"{kind} at ({tx},{ty}) is not standing on solid ground",
                    )
                text = "".join(level.rows)
                for marker in ("?", "M", "B", "[", "]", "{", "}", "F"):
                    self.assertIn(marker, text)

    def test_floor_gaps_are_jumpable_and_platforms_have_safe_landing(self) -> None:
        for level in LEVELS:
            with self.subTest(level=level.name):
                tilemap = TileMap(level.rows)
                gaps = _floor_gaps(tilemap)
                self.assertGreater(len(gaps), 0)
                for start, end in gaps:
                    self.assertLessEqual(end - start + 1, 3)
                for left, right, row in _elevated_platforms(tilemap):
                    next_gap = next(
                        (gap for gap in gaps if gap[0] > right), None
                    )
                    if next_gap is None:
                        continue
                    safe_tiles = next_gap[0] - right - 1
                    self.assertGreaterEqual(
                        safe_tiles,
                        MIN_SAFE_FLOOR_TILES_AFTER_PLATFORM,
                        (
                            f"{level.name}: platform ({left},{row})-({right},{row})"
                            f" is only {safe_tiles} tiles before pit {next_gap}"
                        ),
                    )

    def test_pit_landing_zones_stay_clear_of_solid_props_and_hazards(self) -> None:
        for level in LEVELS:
            with self.subTest(level=level.name):
                tilemap = TileMap(level.rows, theme=level.theme)
                for gap_start, gap_end in _floor_gaps(tilemap):
                    # The two ground tiles immediately after a pit are the
                    # landing zone; they must be walkable and hazard-free.
                    for column in (gap_end + 1, gap_end + 2):
                        for row in (11, 12):
                            if level.theme in ("desert", "jungle"):
                                self.assertFalse(
                                    tilemap.is_solid(column, row),
                                    f"{level.name}: solid tile at ({column},{row}) "
                                    f"blocks landing after pit {gap_start}-{gap_end}",
                                )
                            self.assertFalse(
                                tilemap.is_hazard(column, row),
                                f"{level.name}: hazard at ({column},{row}) "
                                f"guards landing after pit {gap_start}-{gap_end}",
                            )
                    # Do not place a hazard right on the take-off edge either.
                    for column in (gap_start - 2, gap_start - 1):
                        self.assertFalse(
                            tilemap.is_hazard(column, 12),
                            f"{level.name}: hazard at take-off tile {column}",
                        )

    def test_every_floor_gap_can_be_cleared_with_a_running_jump(self) -> None:
        for level in LEVELS:
            tilemap = TileMap(level.rows)
            tile_size = tilemap.tile_size
            for gap_start, gap_end in _floor_gaps(tilemap):
                with self.subTest(level=level.name, gap=(gap_start, gap_end)):
                    start_x = (
                        (gap_start - 2) * tile_size
                        + (tile_size - PLAYER_SMALL_SIZE[0]) / 2.0
                    )
                    start_y = (
                        GROUND_ROW * tile_size - PLAYER_SMALL_SIZE[1]
                    )
                    player = Player(start_x, start_y)
                    player.on_ground = True
                    edge_x = gap_start * tile_size
                    jumped = False
                    hold_frames = 0
                    landed = False
                    for frame in range(180):
                        jump_pressed = (
                            not jumped
                            and player.on_ground
                            and player.x + player.width >= edge_x - 6.0
                        )
                        if jump_pressed:
                            jumped = True
                            hold_frames = 26
                        jump_held = hold_frames > 0
                        if hold_frames > 0:
                            hold_frames -= 1
                        player.update(
                            1.0 / 60.0,
                            PlayerInput(
                                right=True,
                                jump_pressed=jump_pressed,
                                jump_held=jump_held,
                            ),
                            tilemap,
                        )
                        if jumped and player.on_ground and frame > 5:
                            landed = True
                            break
                        if player.y > tilemap.pixel_height + 96:
                            break
                    self.assertTrue(landed, f"did not land after {frame} frames")
                    self.assertGreater(
                        player.x,
                        (gap_end + 1) * tile_size,
                        "did not clear the pit",
                    )


if __name__ == "__main__":
    unittest.main()
