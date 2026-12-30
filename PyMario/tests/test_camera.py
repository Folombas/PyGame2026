"""Tests for the smooth-follow side-scrolling camera."""

from __future__ import annotations

import math
import unittest

import pygame

from config import CAMERA_ANCHOR_X, CAMERA_ANCHOR_Y, WINDOW_HEIGHT, WINDOW_WIDTH
from src.engine.camera import Camera


class CameraTests(unittest.TestCase):
    """Clamping, easing, conversions and validation."""

    def test_invalid_arguments_raise(self) -> None:
        with self.assertRaises(ValueError):
            Camera(0, WINDOW_HEIGHT, 1000, 1000)
        with self.assertRaises(ValueError):
            Camera(WINDOW_WIDTH, 0, 1000, 1000)
        with self.assertRaises(ValueError):
            Camera(WINDOW_WIDTH, WINDOW_HEIGHT, 1000, 1000, smoothness=0.0)

    def test_snap_clamps_to_world_bounds(self) -> None:
        camera = Camera(WINDOW_WIDTH, WINDOW_HEIGHT, 2000, 800)
        camera.snap_to(pygame.Rect(1900, 700, 20, 20))
        self.assertEqual(camera.x, 2000 - WINDOW_WIDTH)
        self.assertEqual(camera.y, 800 - WINDOW_HEIGHT)
        camera.snap_to(pygame.Rect(0, 0, 10, 10))
        self.assertEqual((camera.x, camera.y), (0.0, 0.0))

    def test_world_smaller_than_viewport_stays_at_origin(self) -> None:
        camera = Camera(WINDOW_WIDTH, WINDOW_HEIGHT, 400, 200)
        self.assertEqual(camera.world_width, WINDOW_WIDTH)
        self.assertEqual(camera.world_height, WINDOW_HEIGHT)
        camera.snap_to(pygame.Rect(100, 50, 20, 20))
        self.assertEqual((camera.x, camera.y), (0.0, 0.0))
        camera.follow(pygame.Rect(100, 50, 20, 20), 1 / 60)
        self.assertEqual((camera.x, camera.y), (0.0, 0.0))

    def test_snap_respects_anchors_and_look_ahead(self) -> None:
        camera = Camera(WINDOW_WIDTH, WINDOW_HEIGHT, 4000, 1600)
        target = pygame.Rect(1000, 700, 24, 32)
        camera.snap_to(target)
        expected_x = target.centerx - WINDOW_WIDTH * CAMERA_ANCHOR_X
        expected_y = target.centery - WINDOW_HEIGHT * CAMERA_ANCHOR_Y
        self.assertAlmostEqual(camera.x, expected_x)
        self.assertAlmostEqual(camera.y, expected_y)
        camera.snap_to(target, look_ahead=50.0)
        self.assertAlmostEqual(camera.x, expected_x + 50.0)
        self.assertAlmostEqual(camera.y, expected_y)

    def test_follow_eases_towards_target_without_overshoot(self) -> None:
        smoothness = 7.0
        camera = Camera(
            WINDOW_WIDTH, WINDOW_HEIGHT, 4000, 1600, smoothness=smoothness
        )
        first = pygame.Rect(500, 500, 24, 32)
        camera.snap_to(first)
        target = pygame.Rect(700, 540, 24, 32)
        desired_x = target.centerx - WINDOW_WIDTH * CAMERA_ANCHOR_X
        desired_y = target.centery - WINDOW_HEIGHT * CAMERA_ANCHOR_Y
        x0, y0 = camera.x, camera.y
        dt = 1 / 60
        alpha = 1.0 - math.exp(-smoothness * dt)
        camera.follow(target, dt)
        self.assertAlmostEqual(camera.x, x0 + (desired_x - x0) * alpha, places=6)
        self.assertAlmostEqual(camera.y, y0 + (desired_y - y0) * alpha, places=6)
        self.assertGreater(camera.x, x0)
        self.assertLess(camera.x, desired_x)
        # Non-positive dt is ignored.
        frozen = (camera.x, camera.y)
        camera.follow(target, 0.0)
        camera.follow(target, -1.0)
        self.assertEqual((camera.x, camera.y), frozen)
        # Repeated frames converge to the desired view.
        for _ in range(400):
            camera.follow(target, dt)
        self.assertAlmostEqual(camera.x, desired_x, places=2)
        self.assertAlmostEqual(camera.y, desired_y, places=2)

    def test_follow_never_escapes_world_bounds(self) -> None:
        camera = Camera(WINDOW_WIDTH, WINDOW_HEIGHT, 1920, 1080)
        camera.snap_to(pygame.Rect(1900, 1000, 24, 32))
        self.assertLessEqual(camera.x, 1920 - WINDOW_WIDTH)
        self.assertLessEqual(camera.y, 1080 - WINDOW_HEIGHT)
        for _ in range(60):
            camera.follow(pygame.Rect(-500, -500, 24, 32), 1 / 60)
            self.assertGreaterEqual(camera.x, 0.0)
            self.assertGreaterEqual(camera.y, 0.0)
            self.assertLessEqual(camera.x, 1920 - WINDOW_WIDTH)
            self.assertLessEqual(camera.y, 1080 - WINDOW_HEIGHT)

    def test_negative_deadzone_is_rejected(self) -> None:
        with self.assertRaises(ValueError):
            Camera(WINDOW_WIDTH, WINDOW_HEIGHT, 2000, 800, deadzone=-1.0)

    def test_deadzone_ignores_small_moves_and_then_follows(self) -> None:
        camera = Camera(
            WINDOW_WIDTH, WINDOW_HEIGHT, 4000, 1600, deadzone=50.0
        )
        anchor_x = WINDOW_WIDTH * CAMERA_ANCHOR_X
        target = pygame.Rect(1000, 700, 24, 32)
        camera.snap_to(target)
        # Snap still centres the target on the anchor regardless of deadzone.
        self.assertAlmostEqual(
            target.centerx - camera.x, anchor_x
        )
        x0 = camera.x
        # Small movement to the right stays inside the deadzone: no scrolling.
        inside = target.move(40, 0)
        for _ in range(30):
            camera.follow(inside, 1 / 60)
        self.assertEqual(camera.x, x0)
        # Moving two tiles past the deadzone edge starts scrolling right.
        outside = target.move(200, 0)
        camera.follow(outside, 1 / 60)
        self.assertGreater(camera.x, x0)
        self.assertLess(camera.x, x0 + 150.0)
        for _ in range(300):
            camera.follow(outside, 1 / 60)
        self.assertAlmostEqual(
            outside.centerx - camera.x, anchor_x + 50.0, places=2
        )
        # Moving back left past the deadzone scrolls the camera the other way.
        x_before = camera.x
        left_outside = target.move(-200, 0)
        for _ in range(400):
            camera.follow(left_outside, 1 / 60)
        self.assertLess(camera.x, x_before)
        self.assertAlmostEqual(
            left_outside.centerx - camera.x, anchor_x - 50.0, places=2
        )

    def test_offsets_and_coordinate_conversions(self) -> None:
        camera = Camera(WINDOW_WIDTH, WINDOW_HEIGHT, 4000, 1080)
        camera.x = 12.6
        camera.y = 5.4
        self.assertEqual(camera.offset, (-13, -5))
        self.assertEqual(camera.view_rect, pygame.Rect(13, 5, WINDOW_WIDTH, WINDOW_HEIGHT))
        self.assertEqual(camera.world_to_screen(100.4, 50.6), (87, 46))
        self.assertEqual(camera.screen_to_world(100, 50), (112.6, 55.4))


if __name__ == "__main__":
    unittest.main()
