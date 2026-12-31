"""Tests for the player controller, enemies and collectible items."""

from __future__ import annotations

import unittest

import pygame

from config import (
    CLIMB_REGRAB_LOCK,
    CLIMB_SPEED,
    COYOTE_TIME,
    JUMP_CUT_MULTIPLIER,
    HOPPER_JUMP_INTERVAL,
    INVULNERABILITY_TIME,
    MUSHROOM_EMERGE_TIME,
    MUSHROOM_SPEED,
    PLAYER_BIG_SIZE,
    PLAYER_JUMP_SPEED,
    PLAYER_MAX_SPEED,
    PLAYER_SMALL_SIZE,
    SQUASH_TIME,
    STOMP_BOUNCE_HELD_SPEED,
    STOMP_BOUNCE_SPEED,
    TILE_SIZE,
)
from src.entities.enemies import Goomba, Hopper, make_enemy
from src.entities.items import (
    Coin,
    Debris,
    Mushroom,
    PoppingCoin,
    spawn_brick_debris,
)
from src.entities.player import Player, PlayerInput
from src.world.tilemap import TileMap
from tests.helpers import flat_rows, flat_tilemap


class PlayerTests(unittest.TestCase):
    """Movement, jump feel, power states and tile interactions."""

    def setUp(self) -> None:
        self.tilemap = flat_tilemap(width=20, height=7)
        self.floor_top = (7 - 2) * TILE_SIZE
        self.stand_y = float(self.floor_top - PLAYER_SMALL_SIZE[1])

    def _measure_jump(self, hold_jump: bool) -> float:
        player = Player(72.0, self.stand_y)
        player.on_ground = True
        start_y = player.y
        min_y = start_y
        dt = 1.0 / 120.0
        player.update(
            dt, PlayerInput(jump_pressed=True, jump_held=True), self.tilemap
        )
        min_y = min(min_y, player.y)
        landed = False
        for frame in range(1, 240):
            player.update(dt, PlayerInput(jump_held=hold_jump), self.tilemap)
            min_y = min(min_y, player.y)
            if player.on_ground and frame > 2:
                landed = True
                break
        self.assertTrue(landed)
        self.assertAlmostEqual(player.y, start_y)
        self.assertEqual(player.vy, 0.0)
        return start_y - min_y

    def test_player_starts_small(self) -> None:
        player = Player(10.0, 20.0)
        self.assertEqual((player.width, player.height), PLAYER_SMALL_SIZE)
        self.assertFalse(player.is_big)
        self.assertEqual(player.power_state, "small")
        self.assertEqual(player.facing, 1)
        self.assertTrue(player.alive)

    def test_walking_reaches_max_speed_and_friction_stops(self) -> None:
        player = Player(72.0, self.stand_y)
        player.on_ground = True
        dt = 1.0 / 120.0
        for _ in range(30):
            player.update(dt, PlayerInput(right=True), self.tilemap)
        self.assertAlmostEqual(player.vx, PLAYER_MAX_SPEED)
        self.assertEqual(player.facing, 1)
        self.assertTrue(player.on_ground)
        self.assertAlmostEqual(player.y, self.stand_y)
        self.assertGreater(player.x, 110.0)
        x_after_run = player.x
        for _ in range(30):
            player.update(dt, PlayerInput(), self.tilemap)
        self.assertEqual(player.vx, 0.0)
        self.assertTrue(player.on_ground)
        self.assertGreater(player.x, x_after_run)
        for _ in range(15):
            player.update(dt, PlayerInput(left=True), self.tilemap)
        self.assertLess(player.vx, 0.0)
        self.assertEqual(player.facing, -1)

    def test_full_jump_is_much_higher_than_released_jump(self) -> None:
        full_height = self._measure_jump(hold_jump=True)
        short_height = self._measure_jump(hold_jump=False)
        self.assertGreater(full_height, 120.0)
        self.assertLess(short_height, 60.0)
        self.assertGreater(full_height, short_height * 2.0)

    def test_jump_cut_clips_upward_velocity_on_release(self) -> None:
        player = Player(72.0, self.stand_y)
        player.on_ground = True
        dt = 1.0 / 120.0
        player.update(
            dt, PlayerInput(jump_pressed=True, jump_held=True), self.tilemap
        )
        self.assertEqual(player.vy, PLAYER_JUMP_SPEED)
        player.update(dt, PlayerInput(jump_held=False), self.tilemap)
        expected_cut = PLAYER_JUMP_SPEED * JUMP_CUT_MULTIPLIER
        self.assertAlmostEqual(player.vy, expected_cut, places=6)

    def test_fast_tap_jump_gets_minimum_height_before_cut(self) -> None:
        player = Player(72.0, self.stand_y)
        player.on_ground = True
        dt = 1.0 / 60.0
        # Press and release happen between two simulation steps.
        player.update(
            dt, PlayerInput(jump_pressed=True, jump_held=False), self.tilemap
        )
        self.assertTrue(player.jumped_this_frame)
        self.assertEqual(player.vy, PLAYER_JUMP_SPEED)
        start_y = self.stand_y
        min_y = player.y
        for _ in range(60):
            player.update(dt, PlayerInput(), self.tilemap)
            min_y = min(min_y, player.y)
            if player.on_ground:
                break
        self.assertTrue(player.on_ground)
        # At least a full tile of clearance, but much less than a held jump.
        self.assertGreaterEqual(start_y - min_y, 40.0)
        self.assertLess(start_y - min_y, 70.0)

    def test_coyote_time_allows_late_jump_but_expires(self) -> None:
        player = Player(72.0, self.stand_y)
        player.on_ground = True
        player.update(1 / 120, PlayerInput(), self.tilemap)
        self.assertAlmostEqual(player.coyote_timer, COYOTE_TIME)

        player.y = self.stand_y - 120.0
        player.on_ground = False
        player.coyote_timer = 0.08
        player.vy = 0.0
        player.update(
            1 / 120,
            PlayerInput(jump_pressed=True, jump_held=True),
            self.tilemap,
        )
        self.assertLess(player.vy, -700.0)
        self.assertLess(player.y, self.stand_y - 120.0)

        late = Player(72.0, self.stand_y - 120.0)
        late.on_ground = False
        late.coyote_timer = 0.02
        late.vy = 0.0
        for _ in range(6):
            late.update(1 / 60, PlayerInput(), self.tilemap)
        self.assertEqual(late.coyote_timer, 0.0)
        self.assertFalse(late.on_ground)
        late.update(
            1 / 60, PlayerInput(jump_pressed=True, jump_held=True), self.tilemap
        )
        self.assertGreater(late.jump_buffer_timer, 0.0)
        self.assertGreater(late.vy, 0.0)

    def test_jump_buffer_triggers_jump_on_landing(self) -> None:
        player = Player(72.0, self.stand_y - 8.0)
        player.on_ground = False
        player.coyote_timer = 0.0
        player.vy = 250.0
        dt = 1.0 / 60.0
        player.update(
            dt, PlayerInput(jump_pressed=True, jump_held=True), self.tilemap
        )
        jumped = player.vy < -700.0
        for _ in range(10):
            if jumped:
                break
            player.update(dt, PlayerInput(jump_held=True), self.tilemap)
            jumped = player.vy < -700.0
        self.assertTrue(jumped)
        self.assertEqual(player.jump_buffer_timer, 0.0)

    def test_expired_jump_buffer_does_not_jump_on_landing(self) -> None:
        player = Player(72.0, self.stand_y - 200.0)
        player.on_ground = False
        player.coyote_timer = 0.0
        player.vy = 0.0
        dt = 1.0 / 120.0
        player.update(
            dt, PlayerInput(jump_pressed=True, jump_held=True), self.tilemap
        )
        landed = False
        for _ in range(360):
            player.update(dt, PlayerInput(jump_held=True), self.tilemap)
            if player.on_ground:
                landed = True
                break
        self.assertTrue(landed)
        self.assertEqual(player.vy, 0.0)
        self.assertEqual(player.jump_buffer_timer, 0.0)
        self.assertAlmostEqual(player.y, self.stand_y)

    def test_grow_shrink_damage_and_invulnerability(self) -> None:
        player = Player(100.0, 100.0)
        self.assertTrue(player.grow())
        self.assertFalse(player.grow())
        self.assertTrue(player.is_big)
        self.assertEqual(player.power_state, "big")
        self.assertEqual((player.width, player.height), PLAYER_BIG_SIZE)
        self.assertAlmostEqual(player.bottom, 132.0)
        self.assertAlmostEqual(player.centerx, 112.0)

        player.invulnerable_timer = 0.0
        self.assertEqual(player.take_damage(), "shrink")
        self.assertFalse(player.is_big)
        self.assertEqual(player.power_state, "small")
        self.assertEqual((player.width, player.height), PLAYER_SMALL_SIZE)
        self.assertAlmostEqual(player.bottom, 132.0)
        self.assertAlmostEqual(player.centerx, 112.0)
        self.assertAlmostEqual(player.invulnerable_timer, INVULNERABILITY_TIME)
        self.assertTrue(player.alive)
        self.assertEqual(player.take_damage(), "ignored")
        self.assertTrue(player.alive)

        player.invulnerable_timer = 0.0
        self.assertEqual(player.take_damage(), "dead")
        self.assertFalse(player.alive)
        self.assertEqual(player.take_damage(), "ignored")

        small = Player(0.0, 0.0)
        self.assertFalse(small.shrink())
        self.assertFalse(small.is_big)

        invulnerable = Player(72.0, self.stand_y, invulnerable=0.5)
        invulnerable.on_ground = True
        invulnerable.update(0.2, PlayerInput(), self.tilemap)
        self.assertAlmostEqual(invulnerable.invulnerable_timer, 0.3)

    def test_grow_checks_headroom_under_low_ceiling(self) -> None:
        tilemap = flat_tilemap(width=20, height=7, blocks={(2, 3): "#"})
        player = Player(72.0, self.stand_y)
        self.assertGreaterEqual(player.y, 4 * TILE_SIZE)
        self.assertFalse(player.grow(tilemap))
        self.assertFalse(player.is_big)
        self.assertEqual((player.width, player.height), PLAYER_SMALL_SIZE)
        self.assertEqual((player.x, player.y), (72.0, self.stand_y))

        tilemap.set_tile(2, 3, " ")
        self.assertTrue(player.grow(tilemap))
        self.assertTrue(player.is_big)
        self.assertEqual((player.width, player.height), PLAYER_BIG_SIZE)
        self.assertAlmostEqual(player.bottom, self.floor_top)

    def test_grow_nudges_clear_of_wall_when_possible(self) -> None:
        tilemap = flat_tilemap(width=20, height=7, blocks={(1, 3): "#"})
        player = Player(72.0, self.stand_y)  # flush against the wall's right edge
        self.assertTrue(player.grow(tilemap))
        self.assertTrue(player.is_big)
        self.assertEqual(player.x, 72.0)
        self.assertAlmostEqual(player.bottom, self.floor_top)

    def test_jump_under_low_ceiling_never_clips_through(self) -> None:
        tilemap = flat_tilemap(width=20, height=7, blocks={(2, 3): "#"})
        player = Player(72.0, self.stand_y)
        player.on_ground = True
        player.update(
            1 / 60, PlayerInput(jump_pressed=True, jump_held=True), tilemap
        )
        ceiling_bottom = 4 * TILE_SIZE
        for _ in range(30):
            player.update(1 / 60, PlayerInput(jump_held=True), tilemap)
            self.assertGreaterEqual(player.y, ceiling_bottom - 1e-6)

    def test_air_jump_press_does_not_double_jump(self) -> None:
        player = Player(72.0, self.stand_y)
        player.on_ground = True
        dt = 1 / 60
        player.update(dt, PlayerInput(jump_pressed=True, jump_held=True), self.tilemap)
        self.assertTrue(player.jumped_this_frame)
        self.assertEqual(player.vy, PLAYER_JUMP_SPEED)
        for _ in range(10):
            player.update(dt, PlayerInput(jump_held=True), self.tilemap)
        vy_before = player.vy
        player.update(dt, PlayerInput(jump_pressed=True, jump_held=True), self.tilemap)
        self.assertFalse(player.jumped_this_frame)
        self.assertGreater(player.jump_buffer_timer, 0.0)
        self.assertGreater(player.vy, vy_before)

    def test_stomp_bounce_respects_held_jump(self) -> None:
        player = Player(72.0, self.stand_y)
        player.coyote_timer = 0.5
        player.bounce(held_jump=False)
        self.assertEqual(player.vy, STOMP_BOUNCE_SPEED)
        self.assertFalse(player.on_ground)
        self.assertEqual(player.coyote_timer, 0.0)
        player.bounce(held_jump=True)
        self.assertEqual(player.vy, STOMP_BOUNCE_HELD_SPEED)

    def test_head_bump_reports_hit_block_tile(self) -> None:
        tilemap = TileMap(flat_rows(blocks={(3, 3): "?"}))
        start_x = 3 * TILE_SIZE + (TILE_SIZE - PLAYER_SMALL_SIZE[0]) / 2.0
        player = Player(start_x, self.stand_y)
        player.on_ground = True
        for frame in range(30):
            player.update(
                1 / 120,
                PlayerInput(jump_pressed=(frame == 0), jump_held=True),
                tilemap,
            )
            if player.head_bumps:
                break
        self.assertTrue(player.head_bumps)
        hits = [(hit.tx, hit.ty, hit.char) for hit in player.head_bumps]
        self.assertIn((3, 3, "?"), hits)
        self.assertEqual(player.y, 3 * TILE_SIZE + TILE_SIZE)
        self.assertEqual(player.vy, 0.0)


    def test_vine_climb_suspends_gravity_and_jump_leaves_vine(self) -> None:
        rows = (
            "          ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "S   L     ",
            "##########",
        )
        tilemap = TileMap(rows)
        floor_bottom = 7 * TILE_SIZE
        player = Player(4 * TILE_SIZE + 6.0, float(floor_bottom - PLAYER_SMALL_SIZE[1]))
        player.on_ground = True
        start_y = player.y

        # Holding up grabs the vine, suspends gravity and climbs upward.
        for _ in range(20):
            player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
        self.assertTrue(player.climbing)
        self.assertFalse(player.on_ground)
        self.assertLess(player.y, start_y)
        self.assertEqual(player.vy, -CLIMB_SPEED)
        climbed_y = player.y

        # Releasing vertical input hangs in place without falling.
        for _ in range(30):
            player.update(1.0 / 60.0, PlayerInput(), tilemap)
        self.assertTrue(player.climbing)
        self.assertAlmostEqual(player.y, climbed_y, delta=0.5)
        self.assertEqual(player.vy, 0.0)

        # Down climbs back down the vine.
        for _ in range(10):
            player.update(1.0 / 60.0, PlayerInput(down=True), tilemap)
        self.assertTrue(player.climbing)
        self.assertGreater(player.y, climbed_y)

        # Jumping off the vine launches the player and prevents instant re-grab.
        player.update(
            1.0 / 60.0,
            PlayerInput(up=True, jump_pressed=True, jump_held=True),
            tilemap,
        )
        self.assertFalse(player.climbing)
        self.assertTrue(player.jumped_this_frame)
        self.assertEqual(player.vy, PLAYER_JUMP_SPEED)
        jump_y = player.y
        for _ in range(8):
            player.update(
                1.0 / 60.0, PlayerInput(up=True, jump_held=True), tilemap
            )
        self.assertFalse(player.climbing)
        self.assertLess(player.y, jump_y)

        # Away from any vine, gravity still pulls the player down normally.
        open_map = flat_tilemap(width=20, height=7)
        player = Player(72.0, 20.0)
        for _ in range(10):
            player.update(1.0 / 60.0, PlayerInput(up=True), open_map)
        self.assertFalse(player.climbing)
        self.assertGreater(player.vy, 0.0)

    def test_vine_climb_clamps_at_top_and_hangs_under_ceiling(self) -> None:
        rows = (
            "    #     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "S   L     ",
            "##########",
        )
        tilemap = TileMap(rows)
        vine_x = 4 * TILE_SIZE + (TILE_SIZE - PLAYER_SMALL_SIZE[0]) / 2.0
        player = Player(vine_x, 3 * TILE_SIZE)
        player.on_ground = False
        for _ in range(90):
            player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
        top_of_vine = 1 * TILE_SIZE
        self.assertTrue(player.climbing)
        self.assertAlmostEqual(player.y, top_of_vine)
        self.assertEqual(player.vy, 0.0)
        self.assertFalse(player.head_bumps)
        # Climbing back down still works after being stopped at the top.
        for _ in range(30):
            player.update(1.0 / 60.0, PlayerInput(down=True), tilemap)
        self.assertTrue(player.climbing)
        self.assertGreater(player.y, top_of_vine)

    def test_vine_climb_clamps_at_hanging_bottom_and_can_jump_off(self) -> None:
        rows = (
            "          ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "S         ",
            "          ",
            "##########",
        )
        tilemap = TileMap(rows)
        vine_x = 4 * TILE_SIZE + (TILE_SIZE - PLAYER_SMALL_SIZE[0]) / 2.0
        player = Player(vine_x, 2 * TILE_SIZE)
        player.on_ground = False
        for _ in range(90):
            player.update(1.0 / 60.0, PlayerInput(down=True), tilemap)
        bottom_of_vine = 5 * TILE_SIZE
        self.assertTrue(player.climbing)
        self.assertAlmostEqual(player.bottom, float(bottom_of_vine))
        self.assertEqual(player.vy, 0.0)
        player.update(
            1.0 / 60.0,
            PlayerInput(down=True, jump_pressed=True, jump_held=True),
            tilemap,
        )
        self.assertFalse(player.climbing)
        self.assertEqual(player.vy, PLAYER_JUMP_SPEED)
        self.assertTrue(player.jumped_this_frame)
        self.assertGreater(player.climb_lock_timer, 0.0)

    def test_vine_regrab_lock_and_horizontal_input_while_climbing(self) -> None:
        rows = (
            "S         ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "##########",
        )
        tilemap = TileMap(rows)
        vine_x = 4 * TILE_SIZE + (TILE_SIZE - PLAYER_SMALL_SIZE[0]) / 2.0
        player = Player(vine_x, 3 * TILE_SIZE)
        player.on_ground = False
        player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
        self.assertTrue(player.climbing)
        start_x = player.x
        # Horizontal input cannot drag the player sideways off the vine.
        for _ in range(20):
            player.update(1.0 / 60.0, PlayerInput(up=True, right=True), tilemap)
        self.assertTrue(player.climbing)
        self.assertEqual(player.vx, 0.0)
        self.assertAlmostEqual(player.x, start_x)

        # Jumping off starts a re-grab lock even while UP stays held.
        player.update(
            1.0 / 60.0,
            PlayerInput(up=True, jump_pressed=True, jump_held=True),
            tilemap,
        )
        self.assertFalse(player.climbing)
        lock_after_jump = player.climb_lock_timer
        self.assertAlmostEqual(lock_after_jump, 0.25)
        player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
        self.assertFalse(player.climbing)
        self.assertLess(player.climb_lock_timer, lock_after_jump)

        # Once the lock expires, holding UP grabs the vine again.
        player.y = 3 * TILE_SIZE
        player.vy = 0.0
        player.climb_lock_timer = 0.001
        player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
        self.assertTrue(player.climbing)
        self.assertEqual(player.climb_lock_timer, 0.0)

    def test_vine_open_top_stops_and_climbs_back_down(self) -> None:
        rows = (
            "          ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "S   L     ",
            "##########",
        )
        tilemap = TileMap(rows)
        vine_x = 4 * TILE_SIZE + (TILE_SIZE - PLAYER_SMALL_SIZE[0]) / 2.0
        player = Player(vine_x, 2 * TILE_SIZE)
        player.on_ground = False
        for _ in range(90):
            player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
        top_of_vine = float(TILE_SIZE)
        self.assertTrue(player.climbing)
        self.assertAlmostEqual(player.y, top_of_vine)
        self.assertEqual(player.vy, 0.0)
        for _ in range(30):
            player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
        # Holding UP at the open tip hangs at the top rather than leaving it.
        self.assertTrue(player.climbing)
        self.assertAlmostEqual(player.y, top_of_vine)
        for _ in range(20):
            player.update(1.0 / 60.0, PlayerInput(down=True), tilemap)
        self.assertTrue(player.climbing)
        self.assertGreater(player.y, top_of_vine)

    def test_vine_bottom_hang_suspends_gravity_after_release(self) -> None:
        rows = (
            "          ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "S         ",
            "          ",
            "##########",
        )
        tilemap = TileMap(rows)
        vine_x = 4 * TILE_SIZE + (TILE_SIZE - PLAYER_SMALL_SIZE[0]) / 2.0
        player = Player(vine_x, 2 * TILE_SIZE)
        player.on_ground = False
        for _ in range(90):
            player.update(1.0 / 60.0, PlayerInput(down=True), tilemap)
        bottom_of_vine = 5 * TILE_SIZE
        self.assertTrue(player.climbing)
        self.assertAlmostEqual(player.bottom, float(bottom_of_vine))
        self.assertEqual(player.vy, 0.0)
        # Releasing DOWN at the hanging tip stays attached instead of falling.
        hang_y = player.y
        for _ in range(30):
            player.update(1.0 / 60.0, PlayerInput(), tilemap)
        self.assertTrue(player.climbing)
        self.assertAlmostEqual(player.y, hang_y, delta=0.5)
        self.assertEqual(player.vy, 0.0)
        for _ in range(20):
            player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
        self.assertTrue(player.climbing)
        self.assertLess(player.y, hang_y - 20.0)

    def test_vine_climb_down_lands_on_floor_and_resumes_walking(self) -> None:
        rows = (
            "          ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "S   L     ",
            "##########",
        )
        tilemap = TileMap(rows)
        vine_x = 4 * TILE_SIZE + (TILE_SIZE - PLAYER_SMALL_SIZE[0]) / 2.0
        player = Player(vine_x, 2 * TILE_SIZE)
        player.on_ground = False
        for _ in range(90):
            player.update(1.0 / 60.0, PlayerInput(down=True), tilemap)
        floor_top = 7 * TILE_SIZE
        self.assertFalse(player.climbing)
        self.assertTrue(player.on_ground)
        self.assertAlmostEqual(player.bottom, float(floor_top))
        self.assertEqual(player.vy, 0.0)
        # Holding DOWN on the ground at the vine foot does not re-grab it, and
        # horizontal control works immediately after dismounting.
        start_x = player.x
        for _ in range(20):
            player.update(
                1.0 / 60.0,
                PlayerInput(down=True, right=True),
                tilemap,
            )
        self.assertFalse(player.climbing)
        self.assertTrue(player.on_ground)
        self.assertGreater(player.x, start_x + 10.0)
        # Freshly standing at the foot of the vine, DOWN alone is a no-op.
        grounded = Player(vine_x, float(floor_top - PLAYER_SMALL_SIZE[1]))
        grounded.on_ground = True
        grounded.update(1.0 / 60.0, PlayerInput(down=True), tilemap)
        self.assertFalse(grounded.climbing)
        self.assertTrue(grounded.on_ground)

    def test_vine_ceiling_never_clips_while_climbing_up(self) -> None:
        rows = (
            "    #     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "S   L     ",
            "##########",
        )
        tilemap = TileMap(rows)
        vine_x = 4 * TILE_SIZE + (TILE_SIZE - PLAYER_SMALL_SIZE[0]) / 2.0
        player = Player(vine_x, 3 * TILE_SIZE)
        player.on_ground = False
        top_of_vine = float(TILE_SIZE)
        for _ in range(90):
            player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
            self.assertGreaterEqual(player.y, top_of_vine - 1e-6)
            self.assertFalse(
                player.rect.colliderect(
                    pygame.Rect(4 * TILE_SIZE, 0, TILE_SIZE, TILE_SIZE)
                )
            )
        self.assertTrue(player.climbing)
        self.assertAlmostEqual(player.y, top_of_vine)
        self.assertEqual(player.vy, 0.0)

    def test_vine_horizontal_input_no_drift_and_regrab_lock_duration(self) -> None:
        rows = (
            "S         ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "    L     ",
            "##########",
        )
        tilemap = TileMap(rows)
        vine_x = 4 * TILE_SIZE + (TILE_SIZE - PLAYER_SMALL_SIZE[0]) / 2.0
        player = Player(vine_x, 3 * TILE_SIZE)
        player.on_ground = False
        player.update(1.0 / 60.0, PlayerInput(up=True), tilemap)
        self.assertTrue(player.climbing)
        start_x = player.x
        start_y = player.y
        for frame in range(12):
            player.update(
                1.0 / 60.0,
                PlayerInput(
                    left=(frame % 2 == 0),
                    right=(frame % 2 == 1),
                ),
                tilemap,
            )
            self.assertTrue(player.climbing)
            self.assertEqual(player.vx, 0.0)
            self.assertAlmostEqual(player.x, start_x)
            self.assertAlmostEqual(player.y, start_y, delta=0.5)
        # Simultaneous left+right is neutral as well.
        player.update(
            1.0 / 60.0, PlayerInput(left=True, right=True), tilemap
        )
        self.assertAlmostEqual(player.x, start_x)
        self.assertTrue(player.climbing)

        player.update(
            1.0 / 60.0,
            PlayerInput(up=True, jump_pressed=True, jump_held=True),
            tilemap,
        )
        self.assertFalse(player.climbing)
        self.assertTrue(player.jumped_this_frame)
        self.assertEqual(player.vy, PLAYER_JUMP_SPEED)
        self.assertAlmostEqual(player.climb_lock_timer, CLIMB_REGRAB_LOCK)
        lock_dt = CLIMB_REGRAB_LOCK / 4.0
        for _ in range(3):
            player.y = 3 * TILE_SIZE
            player.vy = 0.0
            player.on_ground = False
            player.update(lock_dt, PlayerInput(up=True), tilemap)
            self.assertFalse(player.climbing)
            self.assertGreater(player.climb_lock_timer, 0.0)
        player.y = 3 * TILE_SIZE
        player.vy = 0.0
        player.on_ground = False
        player.update(lock_dt, PlayerInput(up=True), tilemap)
        self.assertTrue(player.climbing)
        self.assertEqual(player.climb_lock_timer, 0.0)


class EnemyTests(unittest.TestCase):
    """Enemy factories, patrols, hopping and stomp removal."""

    def setUp(self) -> None:
        self.tilemap = flat_tilemap(width=20, height=7)
        self.floor_top = (7 - 2) * TILE_SIZE

    def test_make_enemy_positions_enemies_on_tile_bottom(self) -> None:
        goomba = make_enemy("goomba", 4, 5, TILE_SIZE)
        self.assertIsInstance(goomba, Goomba)
        self.assertAlmostEqual(goomba.x, 4 * TILE_SIZE + (TILE_SIZE - Goomba.WIDTH) / 2.0)
        self.assertAlmostEqual(goomba.bottom, 6 * TILE_SIZE)
        hopper = make_enemy("hopper", 2, 3, 20)
        self.assertIsInstance(hopper, Hopper)
        self.assertAlmostEqual(hopper.x, 2 * 20 + (20 - Hopper.WIDTH) / 2.0)
        self.assertAlmostEqual(hopper.bottom, 4 * 20)
        with self.assertRaises(ValueError):
            make_enemy("koopa", 0, 0)

    def test_stomp_marks_enemy_squashed_and_removable(self) -> None:
        goomba = Goomba(100.0, float(self.floor_top - Goomba.HEIGHT))
        self.assertTrue(goomba.alive)
        self.assertFalse(goomba.squashed)
        self.assertTrue(goomba.stomp())
        self.assertFalse(goomba.alive)
        self.assertTrue(goomba.squashed)
        self.assertEqual((goomba.vx, goomba.vy), (0.0, 0.0))
        self.assertEqual(goomba.death_timer, SQUASH_TIME)
        self.assertFalse(goomba.removable)
        self.assertFalse(goomba.stomp())
        goomba.update(SQUASH_TIME * 0.5, self.tilemap)
        self.assertGreater(goomba.death_timer, 0.0)
        self.assertFalse(goomba.removable)
        frozen = (goomba.x, goomba.y)
        goomba.update(SQUASH_TIME, self.tilemap)
        self.assertEqual(goomba.death_timer, 0.0)
        self.assertTrue(goomba.removable)
        self.assertEqual((goomba.x, goomba.y), frozen)

        hopper = Hopper(100.0, float(self.floor_top - Hopper.HEIGHT))
        self.assertTrue(hopper.stomp())
        self.assertTrue(hopper.squashed)
        hopper.update(SQUASH_TIME + 0.01, self.tilemap)
        self.assertTrue(hopper.removable)

    def test_goomba_turns_around_at_platform_ledge(self) -> None:
        ledge_rows = (
            "          ",
            "          ",
            "          ",
            " S        ",
            "  ####    ",
            "  ####    ",
        )
        tilemap = TileMap(ledge_rows)
        ledge_top = 4 * TILE_SIZE
        goomba = Goomba(75.0, float(ledge_top - Goomba.HEIGHT))
        self.assertEqual(goomba.direction, -1)
        goomba.update(0.1, tilemap)
        self.assertTrue(goomba.on_ground)
        self.assertAlmostEqual(goomba.y, ledge_top - Goomba.HEIGHT)
        self.assertAlmostEqual(goomba.x, 68.5)
        self.assertEqual(goomba.direction, 1)

    def test_goomba_turns_around_at_wall(self) -> None:
        wall_rows = (
            "          ",
            "          ",
            "      #   ",
            " S    #   ",
            "##########",
            "##########",
        )
        tilemap = TileMap(wall_rows)
        floor_top = 4 * TILE_SIZE
        stand_y = float(floor_top - Goomba.HEIGHT)
        goomba = Goomba(170.0, stand_y)
        goomba.direction = 1
        turned = False
        for _ in range(45):
            goomba.update(1 / 60, tilemap)
            if goomba.direction == -1:
                turned = True
                break
        self.assertTrue(turned)
        self.assertLessEqual(goomba.x, 6 * TILE_SIZE - Goomba.WIDTH + 1e-6)
        self.assertAlmostEqual(goomba.y, stand_y)

    def test_enemies_turn_at_palms_and_cross_non_solid_hazard_and_vine(self) -> None:
        rows = (
            "            ",
            "            ",
            "            ",
            "            ",
            " S  P C L   ",
            "############",
        )
        tilemap = TileMap(rows, theme="jungle")
        floor_top = 5 * TILE_SIZE
        stand_y = float(floor_top - Goomba.HEIGHT)
        # A Goomba walking right into the solid palm trunk turns around.
        blocker = Goomba(2 * TILE_SIZE, stand_y)
        blocker.direction = 1
        for _ in range(120):
            blocker.update(1 / 60, tilemap)
        self.assertEqual(blocker.direction, -1)
        self.assertLessEqual(
            blocker.x + blocker.width, 4 * TILE_SIZE + 1e-6
        )
        self.assertAlmostEqual(blocker.y, stand_y)

        # Cactus and vine cells are non-solid: enemies patrol straight over
        # them without falling or getting stuck.
        walker = Goomba(5 * TILE_SIZE + 3, stand_y)
        walker.direction = 1
        saw_cactus_cell = saw_vine_cell = False
        for _ in range(140):
            walker.update(1 / 60, tilemap)
            saw_cactus_cell = saw_cactus_cell or (
                6 * TILE_SIZE < walker.x < 7 * TILE_SIZE
            )
            saw_vine_cell = saw_vine_cell or (
                8 * TILE_SIZE < walker.x < 9 * TILE_SIZE
            )
            self.assertAlmostEqual(walker.y, stand_y)
        self.assertTrue(saw_cactus_cell)
        self.assertTrue(saw_vine_cell)
        self.assertTrue(walker.on_ground)
        self.assertTrue(walker.alive)

        # A Hopper can stand and patrol on top of a solid palm column.
        hopper = Hopper(4 * TILE_SIZE + 3, float(4 * TILE_SIZE - Hopper.HEIGHT))
        hopper.on_ground = True
        hopper.direction = 1
        seen_directions: set[int] = set()
        for _ in range(40):
            hopper.update(1 / 60, tilemap)
            seen_directions.add(hopper.direction)
            self.assertTrue(hopper.alive)
            self.assertTrue(hopper.on_ground)
            self.assertAlmostEqual(
                hopper.y + hopper.height, float(4 * TILE_SIZE), delta=0.5
            )
        self.assertEqual(seen_directions, {-1, 1})
        self.assertLessEqual(
            hopper.x + hopper.width, 5 * TILE_SIZE + 1e-6
        )

    def test_patrol_turns_on_both_palm_sides_and_crosses_cactus_and_vine(
        self,
    ) -> None:
        rows = (
            "                  ",
            "                  ",
            "      P           ",
            "      P           ",
            " S    P C L       ",
            "##################",
        )
        tilemap = TileMap(rows, theme="jungle")
        floor_top = 5 * TILE_SIZE
        stand_y = float(floor_top - Goomba.HEIGHT)
        palm_left = 6 * TILE_SIZE
        palm_right = 7 * TILE_SIZE
        cases = (
            (3 * TILE_SIZE, 1, -1, palm_left),
            (10 * TILE_SIZE, -1, 1, palm_right),
        )
        for start_x, start_dir, expected_dir, boundary in cases:
            with self.subTest(start_dir=start_dir):
                goomba = Goomba(float(start_x), stand_y)
                goomba.direction = start_dir
                for _ in range(220):
                    goomba.update(1.0 / 60.0, tilemap)
                    self.assertAlmostEqual(goomba.y, stand_y)
                    self.assertTrue(goomba.alive)
                    if goomba.direction != start_dir:
                        break
                self.assertEqual(goomba.direction, expected_dir)
                self.assertTrue(goomba.on_ground)
                if start_dir > 0:
                    self.assertLessEqual(
                        goomba.x + goomba.width, float(boundary) + 1e-6
                    )
                else:
                    self.assertGreaterEqual(
                        goomba.x, float(boundary) - 1e-6
                    )

        hopper = Hopper(7 * TILE_SIZE, float(floor_top - Hopper.HEIGHT))
        hopper.direction = 1
        hopper.on_ground = True
        saw_on_cactus = saw_on_vine = False
        for _ in range(200):
            hopper.jump_timer = 999.0
            hopper.update(1.0 / 60.0, tilemap)
            self.assertTrue(hopper.alive)
            self.assertTrue(hopper.on_ground)
            self.assertEqual(hopper.direction, 1)
            self.assertAlmostEqual(hopper.y, float(floor_top - Hopper.HEIGHT))
            saw_on_cactus = saw_on_cactus or (
                8 * TILE_SIZE < hopper.x < 9 * TILE_SIZE
            )
            saw_on_vine = saw_on_vine or (
                10 * TILE_SIZE < hopper.x < 11 * TILE_SIZE
            )
        self.assertTrue(saw_on_cactus)
        self.assertTrue(saw_on_vine)

    def test_hopper_jumps_periodically_and_moves(self) -> None:
        stand_y = float(self.floor_top - Hopper.HEIGHT)
        hopper = Hopper(300.0, stand_y)
        hopper.on_ground = True
        self.assertAlmostEqual(hopper.jump_timer, HOPPER_JUMP_INTERVAL * 0.65)
        min_y = hopper.y
        saw_jump = False
        for _ in range(140):
            hopper.update(1 / 60, self.tilemap)
            min_y = min(min_y, hopper.y)
            if hopper.vy < 0.0:
                saw_jump = True
        self.assertTrue(saw_jump)
        self.assertLess(min_y, stand_y - 20.0)
        self.assertTrue(hopper.alive)
        self.assertTrue(hopper.on_ground)
        self.assertAlmostEqual(hopper.y, stand_y)
        self.assertLess(hopper.x, 300.0)


class ItemTests(unittest.TestCase):
    """Coins, block coins, mushrooms and brick debris."""

    def setUp(self) -> None:
        self.tilemap = flat_tilemap(width=20, height=7)
        self.floor_top = (7 - 2) * TILE_SIZE

    def test_coin_is_centered_collected_once_and_animates(self) -> None:
        coin = Coin.from_tile(2, 3)
        self.assertEqual((coin.x, coin.y), (80.0, 113.0))
        self.assertEqual((coin.width, coin.height), (20, 26))
        self.assertTrue(coin.alive)
        self.assertTrue(coin.collectible)
        coin.update(0.25)
        self.assertAlmostEqual(coin.anim_time, 0.25)
        coin.update(0.0)
        coin.update(-1.0)
        self.assertAlmostEqual(coin.anim_time, 0.25)
        self.assertFalse(coin.try_collect(pygame.Rect(0, 0, 10, 10)))
        self.assertTrue(coin.alive)
        self.assertTrue(coin.try_collect(pygame.Rect(80, 113, 20, 26)))
        self.assertFalse(coin.alive)
        self.assertFalse(coin.collectible)
        self.assertFalse(coin.try_collect(pygame.Rect(80, 113, 20, 26)))

    def test_popping_coin_rises_and_expires(self) -> None:
        coin = PoppingCoin(2, 3)
        self.assertEqual((coin.x, coin.y), (80.0, 82.0))
        self.assertTrue(coin.alive)
        start_y = coin.y
        coin.update(0.1)
        self.assertTrue(coin.alive)
        self.assertLess(coin.y, start_y)
        coin.update(0.5)
        self.assertFalse(coin.alive)

    def test_mushroom_emerges_walks_falls_and_collects(self) -> None:
        mushroom = Mushroom.from_block(4, 3)
        self.assertTrue(mushroom.emerging)
        self.assertFalse(mushroom.collectible)
        self.assertEqual(mushroom.start_y, 3 * TILE_SIZE)
        self.assertEqual(mushroom.target_y, 3 * TILE_SIZE - Mushroom.HEIGHT)
        self.assertEqual(mushroom.y, mushroom.start_y)
        self.assertEqual(mushroom.vx, 0.0)
        self.assertFalse(mushroom.try_collect(mushroom.rect))
        self.assertTrue(mushroom.alive)

        mushroom.update(MUSHROOM_EMERGE_TIME * 0.5, self.tilemap)
        self.assertTrue(mushroom.emerging)
        self.assertGreater(mushroom.y, mushroom.target_y)
        self.assertLess(mushroom.y, mushroom.start_y)
        mushroom.update(MUSHROOM_EMERGE_TIME, self.tilemap)
        self.assertFalse(mushroom.emerging)
        self.assertEqual(mushroom.y, mushroom.target_y)
        self.assertEqual(mushroom.vx, MUSHROOM_SPEED)
        self.assertTrue(mushroom.collectible)

        for _ in range(120):
            mushroom.update(1 / 60, self.tilemap)
        self.assertTrue(mushroom.on_ground)
        self.assertAlmostEqual(
            mushroom.y, float(self.floor_top - Mushroom.HEIGHT)
        )
        self.assertTrue(mushroom.alive)
        self.assertTrue(mushroom.try_collect(mushroom.rect))
        self.assertFalse(mushroom.alive)
        self.assertFalse(mushroom.collectible)
        self.assertFalse(mushroom.try_collect(mushroom.rect))

    def test_mushroom_bounces_off_walls(self) -> None:
        tilemap = flat_tilemap(blocks={(6, 4): "#"})
        stand_y = float(self.floor_top - Mushroom.HEIGHT)
        mushroom = Mushroom(110.0, stand_y)
        self.assertEqual(mushroom.vx, MUSHROOM_SPEED)
        for _ in range(120):
            mushroom.update(1 / 60, tilemap)
        self.assertEqual(mushroom.vx, -MUSHROOM_SPEED)
        self.assertLessEqual(mushroom.x, 6 * TILE_SIZE - Mushroom.WIDTH + 1e-6)
        self.assertTrue(mushroom.alive)
        self.assertTrue(mushroom.on_ground)

    def test_mushroom_falls_out_of_world_and_disappears(self) -> None:
        mushroom = Mushroom(10.0, float(self.tilemap.pixel_height + 100))
        mushroom.update(1 / 60, self.tilemap)
        self.assertFalse(mushroom.alive)

    def test_brick_debris_spawns_and_expires(self) -> None:
        particles = spawn_brick_debris(2, 3)
        self.assertEqual(len(particles), 4)
        self.assertTrue(all(isinstance(particle, Debris) for particle in particles))
        self.assertEqual({particle.width for particle in particles}, {7, 8})
        for particle in particles:
            self.assertTrue(particle.alive)
            self.assertAlmostEqual(particle.centerx, 2 * TILE_SIZE + TILE_SIZE / 2.0)
            self.assertAlmostEqual(particle.centery, 3 * TILE_SIZE + TILE_SIZE / 2.0)
            particle.update(0.5)
            self.assertTrue(particle.alive)
            particle.update(0.5)
            self.assertFalse(particle.alive)
            frozen = (particle.x, particle.y)
            particle.update(1.0)
            self.assertEqual((particle.x, particle.y), frozen)


if __name__ == "__main__":
    unittest.main()
