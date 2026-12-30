"""Tests for axis-separated AABB collision physics."""

from __future__ import annotations

import unittest

import pygame

from config import GRAVITY, MAX_FALL_SPEED
from src.engine.physics import (
    aabb_overlap,
    apply_gravity,
    is_near_ledge,
    is_standing,
    move_and_collide,
    settle_on_ground,
)
from src.entities.base import Entity
from src.world.tilemap import TileMap

_TILE = 20
_PHYSICS_ROWS = (
    "            ",
    "  S         ",
    "            ",
    "            ",
    "            ",
    "            ",
    "   ####     ",
    "   ####     ",
)
_WALL_RIGHT_ROWS = (
    "            ",
    "  S #       ",
    "    #       ",
    "    #       ",
    "    #       ",
    "    #       ",
    "    #       ",
    "    #       ",
)
_WALL_LEFT_ROWS = (
    "            ",
    " #S         ",
    " #          ",
    " #          ",
    " #          ",
    " #          ",
    " #          ",
    " #          ",
)
_CEILING_ROWS = (
    "            ",
    "S###        ",
    "            ",
    "            ",
    "            ",
    "            ",
    "   ####     ",
    "   ####     ",
)


def _body(
    x: float,
    y: float,
    vx: float = 0.0,
    vy: float = 0.0,
    width: int = 16,
    height: int = 16,
) -> Entity:
    body = Entity(x, y, width, height)
    body.vx = vx
    body.vy = vy
    return body


class PhysicsTests(unittest.TestCase):
    """Collision, gravity and body-query checks on small synthetic maps."""

    def setUp(self) -> None:
        self.tilemap = TileMap(_PHYSICS_ROWS, _TILE)

    def test_aabb_overlap_requires_true_overlap(self) -> None:
        base = pygame.Rect(10, 10, 20, 20)
        self.assertTrue(aabb_overlap(base, pygame.Rect(15, 15, 20, 20)))
        self.assertTrue(aabb_overlap(base, pygame.Rect(12, 12, 4, 4)))
        # Touching edges are not an overlap.
        self.assertFalse(aabb_overlap(base, pygame.Rect(30, 10, 20, 20)))
        self.assertFalse(aabb_overlap(base, pygame.Rect(10, 30, 20, 20)))
        self.assertFalse(aabb_overlap(base, pygame.Rect(-10, 10, 20, 20)))
        self.assertFalse(aabb_overlap(base, pygame.Rect(100, 100, 5, 5)))

    def test_apply_gravity_accelerates_and_clamps(self) -> None:
        body = _body(0, 0)
        apply_gravity(body, 0.1, gravity=GRAVITY, max_fall_speed=MAX_FALL_SPEED)
        self.assertAlmostEqual(body.vy, GRAVITY * 0.1)
        body.vy = MAX_FALL_SPEED - 5.0
        apply_gravity(body, 1.0, gravity=GRAVITY, max_fall_speed=MAX_FALL_SPEED)
        self.assertEqual(body.vy, MAX_FALL_SPEED)
        # Zero or negative dt is ignored.
        body.vy = 42.0
        apply_gravity(body, 0.0)
        apply_gravity(body, -0.5)
        self.assertEqual(body.vy, 42.0)

    def test_horizontal_move_without_obstacles(self) -> None:
        body = _body(5.0, 5.0, vx=100.0)
        info = move_and_collide(body, self.tilemap, 0.1)
        self.assertAlmostEqual(body.x, 15.0)
        self.assertEqual(body.y, 5.0)
        self.assertFalse(info.hit_wall)
        self.assertFalse(info.hit_bottom)

    def test_zero_dt_and_zero_velocity_are_noops(self) -> None:
        body = _body(70.0, 50.0, vx=100.0, vy=100.0)
        info = move_and_collide(body, self.tilemap, 0.0)
        self.assertEqual((body.x, body.y), (70.0, 50.0))
        self.assertFalse(info.hit_left or info.hit_right or info.hit_top or info.hit_bottom)
        body.vx = 0.0
        body.vy = 0.0
        info = move_and_collide(body, self.tilemap, 0.25)
        self.assertEqual((body.x, body.y), (70.0, 50.0))
        self.assertFalse(info.hit_bottom)

    def test_falling_body_lands_on_floor(self) -> None:
        body = _body(70.0, 90.0, vy=300.0)
        info = move_and_collide(body, self.tilemap, 0.1)
        self.assertTrue(info.hit_bottom)
        self.assertFalse(info.hit_top)
        self.assertEqual(body.y, 104.0)  # floor top (6 * 20) - height (16)
        self.assertEqual(body.vy, 0.0)
        hits = {(hit.tx, hit.ty) for hit in info.bottom_tiles}
        self.assertTrue(hits)
        self.assertIn((3, 6), hits)
        self.assertTrue(all(ty == 6 for _, ty in hits))
        body.on_ground = info.hit_bottom
        self.assertTrue(is_standing(body, self.tilemap))

    def test_no_tunneling_through_floor_at_high_speed(self) -> None:
        # A single 225px movement would skip the 40px floor without sub-steps.
        body = _body(70.0, 50.0, vy=900.0)
        info = move_and_collide(body, self.tilemap, 0.25)
        self.assertTrue(info.hit_bottom)
        self.assertEqual(body.y, 104.0)
        self.assertEqual(body.vy, 0.0)

    def test_sliding_along_floor_keeps_horizontal_motion(self) -> None:
        body = _body(70.0, 104.0, vx=100.0, vy=200.0)
        info = move_and_collide(body, self.tilemap, 0.1)
        self.assertTrue(info.hit_bottom)
        self.assertFalse(info.hit_wall)
        self.assertEqual(body.y, 104.0)
        self.assertEqual(body.vy, 0.0)
        self.assertAlmostEqual(body.x, 80.0)

    def test_wall_collision_from_the_right(self) -> None:
        tilemap = TileMap(_WALL_RIGHT_ROWS, _TILE)
        body = _body(50.0, 30.0, vx=200.0)
        info = move_and_collide(body, tilemap, 0.2)
        self.assertTrue(info.hit_right)
        self.assertFalse(info.hit_left)
        self.assertEqual(body.x, 64.0)  # wall at x=80, body width 16
        self.assertEqual(body.vx, 0.0)
        hits = {(hit.tx, hit.ty) for hit in info.right_tiles}
        self.assertTrue(hits)
        self.assertIn((4, 1), hits)
        self.assertTrue(all(tx == 4 for tx, _ in hits))

    def test_wall_collision_from_the_left(self) -> None:
        tilemap = TileMap(_WALL_LEFT_ROWS, _TILE)
        body = _body(70.0, 30.0, vx=-200.0)
        info = move_and_collide(body, tilemap, 0.2)
        self.assertTrue(info.hit_left)
        self.assertFalse(info.hit_right)
        self.assertEqual(body.x, 40.0)  # wall at x=20..40
        self.assertEqual(body.vx, 0.0)
        hits = {(hit.tx, hit.ty) for hit in info.left_tiles}
        self.assertTrue(hits)
        self.assertIn((1, 1), hits)
        self.assertTrue(all(tx == 1 for tx, _ in hits))

    def test_ceiling_collision_from_below(self) -> None:
        tilemap = TileMap(_CEILING_ROWS, _TILE)
        body = _body(40.0, 60.0, vy=-200.0)
        info = move_and_collide(body, tilemap, 0.2)
        self.assertTrue(info.hit_top)
        self.assertFalse(info.hit_bottom)
        self.assertEqual(body.y, 40.0)  # ceiling bottom at y=40
        self.assertEqual(body.vy, 0.0)
        hits = {(hit.tx, hit.ty) for hit in info.top_tiles}
        self.assertIn((2, 1), hits)

    def test_is_standing_detects_support_beneath_body(self) -> None:
        on_floor = _body(70.0, 104.0)
        self.assertTrue(is_standing(on_floor, self.tilemap))
        slightly_above = _body(70.0, 100.0)
        self.assertFalse(is_standing(slightly_above, self.tilemap))
        over_pit = _body(10.0, 104.0)
        self.assertFalse(is_standing(over_pit, self.tilemap))
        # A body overhanging the edge is still supported by its overlapping part.
        overhanging = _body(56.0, 104.0)
        self.assertTrue(is_standing(overhanging, self.tilemap))

    def test_settle_on_ground_snaps_body_flush_to_surface(self) -> None:
        # A body resting 1.1 px above the floor tile is within tolerance.
        hovering = _body(70.0, 102.9, vy=120.0)
        self.assertTrue(is_standing(hovering, self.tilemap))
        self.assertTrue(settle_on_ground(hovering, self.tilemap))
        self.assertEqual(hovering.y, 104.0)
        self.assertEqual(hovering.vy, 0.0)
        # Airborne bodies are reported as unsupported and left untouched.
        airborne = _body(70.0, 80.0, vy=50.0)
        self.assertFalse(settle_on_ground(airborne, self.tilemap))
        self.assertEqual((airborne.y, airborne.vy), (80.0, 50.0))

    def test_settle_on_ground_does_not_pull_rising_body_down(self) -> None:
        # A body moving upward while still inside the support tolerance must
        # keep rising instead of being snapped back onto the floor.
        rising = _body(70.0, 103.0, vy=-120.0)
        self.assertTrue(is_standing(rising, self.tilemap))
        self.assertFalse(settle_on_ground(rising, self.tilemap))
        self.assertEqual((rising.y, rising.vy), (103.0, -120.0))

    def test_is_near_ledge_detects_platform_edges(self) -> None:
        safe = _body(110.0, 104.0)
        self.assertFalse(is_near_ledge(safe, self.tilemap, 1))
        at_edge = _body(122.0, 104.0)
        self.assertTrue(is_near_ledge(at_edge, self.tilemap, 1))
        self.assertFalse(is_near_ledge(at_edge, self.tilemap, -1))
        self.assertFalse(is_near_ledge(at_edge, self.tilemap, 0))
        # Out-of-bounds space also counts as a ledge.
        self.assertTrue(is_near_ledge(_body(224.0, 104.0), self.tilemap, 1))


if __name__ == "__main__":
    unittest.main()
