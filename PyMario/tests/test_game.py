"""Headless integration tests for the main Game state machine."""

from __future__ import annotations

import unittest
from unittest import mock

import pygame

from config import (
    BLOCK_COIN_SCORE,
    BRICK_SCORE,
    COINS_FOR_EXTRA_LIFE,
    COIN_SCORE,
    JUMP_CUT_MULTIPLIER,
    LEVEL_CLEAR_BONUS,
    MAX_LIVES,
    MUSHROOM_SCORE,
    PLAYER_JUMP_SPEED,
    PLAYER_SMALL_SIZE,
    RESPAWN_INVULNERABILITY,
    SQUASH_TIME,
    START_LIVES,
    STOMP_SCORE,
    TIME_BONUS_PER_SECOND,
    TILE_SIZE,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from main import Game
from src.entities.enemies import Goomba
from src.entities.items import Coin, Debris, Mushroom, PoppingCoin
from src.ui.menus import GameState
from src.engine.physics import TileHit
from src.world.levels import LEVELS
from tests.helpers import init_pygame, key_event


class GameTests(unittest.TestCase):
    """Menu flow, gameplay rules, scoring and level progression."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def setUp(self) -> None:
        self.surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.game = Game(screen=self.surface, sound_enabled=False)

    def press(self, key: int) -> None:
        self.game.handle_event(key_event(pygame.KEYDOWN, key))

    def release(self, key: int) -> None:
        self.game.handle_event(key_event(pygame.KEYUP, key))

    def start(self) -> Game:
        self.press(pygame.K_RETURN)
        self.release(pygame.K_RETURN)
        self.assertIs(self.game.state, GameState.PLAYING)
        return self.game

    def _jump_under_block(self, tx: int, ty: int) -> bool:
        game = self.game
        tilemap = game.tilemap
        player = game.player
        camera = game.camera
        assert tilemap is not None and player is not None and camera is not None
        original = tilemap.get(tx, ty)
        floor_top = 13 * TILE_SIZE
        player.x = tx * TILE_SIZE + (TILE_SIZE - player.width) / 2.0
        player.y = float(floor_top - player.height)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = True
        player.coyote_timer = 0.0
        player.jump_buffer_timer = 0.0
        camera.snap_to(player.rect)
        self.press(pygame.K_SPACE)
        hit = False
        for _ in range(80):
            game.update(1 / 60)
            if tilemap.get(tx, ty) != original or (tx, ty) in tilemap.bumps:
                hit = True
                break
        self.release(pygame.K_SPACE)
        return hit

    def test_menu_and_start_new_game(self) -> None:
        game = self.game
        self.assertIs(game.state, GameState.MENU)
        self.assertTrue(game.running)
        self.assertEqual(
            (game.score, game.coins, game.lives, game.level_index),
            (0, 0, START_LIVES, 0),
        )
        game.update(1 / 60)
        self.assertGreater(game.menu_time, 0.0)
        game.draw()

        self.start()
        self.assertEqual(game.level_index, 0)
        self.assertEqual(game.time_left, float(LEVELS[0].time_limit))
        self.assertIsNotNone(game.tilemap)
        self.assertIsNotNone(game.player)
        self.assertIsNotNone(game.camera)
        assert game.tilemap is not None and game.player is not None
        self.assertEqual(len(game.coins_entities), len(game.tilemap.coin_positions))
        self.assertEqual(len(game.enemies), len(game.tilemap.enemy_spawns))
        self.assertEqual(game.player.power_state, "small")
        self.assertEqual(
            (game.score, game.coins, game.lives), (0, 0, START_LIVES)
        )
        tx, ty = game.tilemap.player_spawn
        self.assertAlmostEqual(
            game.player.x,
            tx * TILE_SIZE + (TILE_SIZE - game.player.width) / 2.0,
        )
        self.assertAlmostEqual(game.player.bottom, (ty + 1) * TILE_SIZE)
        game.update(1 / 60)
        self.assertAlmostEqual(
            game.time_left, LEVELS[0].time_limit - 1 / 60, places=5
        )
        game.draw()

    def test_movement_keys_move_left_and_right(self) -> None:
        self.start()
        game = self.game
        game.update(1 / 60)  # settle on the floor
        assert game.player is not None
        for key, facing in (
            (pygame.K_LEFT, -1),
            (pygame.K_a, -1),
            (pygame.K_RIGHT, 1),
            (pygame.K_d, 1),
        ):
            before = game.player.x
            self.press(key)
            for _ in range(8):
                game.update(1 / 60)
            self.assertEqual(game.player.facing, facing)
            if facing < 0:
                self.assertLess(game.player.x, before)
            else:
                self.assertGreater(game.player.x, before)
            self.release(key)
            for _ in range(25):
                game.update(1 / 60)

    def test_jump_keys_trigger_jump_and_release_cuts_height(self) -> None:
        self.start()
        game = self.game
        game.update(1 / 60)  # settle on the floor
        assert game.player is not None
        for key in (pygame.K_SPACE, pygame.K_UP, pygame.K_w):
            for _ in range(10):
                game.update(1 / 60)
            self.assertTrue(game.player.on_ground)
            ground_y = game.player.y
            self.press(key)
            game.update(1 / 60)
            self.assertEqual(game.player.vy, PLAYER_JUMP_SPEED)
            self.assertLess(game.player.y, ground_y)
            self.release(key)
            game.update(1 / 60)
            self.assertAlmostEqual(
                game.player.vy,
                PLAYER_JUMP_SPEED * JUMP_CUT_MULTIPLIER,
                places=6,
            )
            for _ in range(120):
                game.update(1 / 60)
                if game.player.on_ground:
                    break
            self.assertTrue(game.player.on_ground)
            self.assertAlmostEqual(game.player.y, ground_y)

    def test_jump_plays_sound_and_fast_tap_is_not_instantly_cut(self) -> None:
        game = self.start()
        assert game.player is not None
        game.update(1 / 60)  # settle on the floor
        self.assertTrue(game.player.on_ground)
        with mock.patch.object(
            game.sound, "play", wraps=game.sound.play
        ) as play:
            self.press(pygame.K_SPACE)
            self.release(pygame.K_SPACE)  # tapped and released within one frame
            game.update(1 / 60)
            self.assertEqual(game.player.vy, PLAYER_JUMP_SPEED)
            play.assert_any_call("jump")
            game.update(1 / 60)
            self.assertAlmostEqual(
                game.player.vy,
                PLAYER_JUMP_SPEED * JUMP_CUT_MULTIPLIER,
                places=6,
            )

    def test_quit_events_stop_the_game(self) -> None:
        game = self.game
        game.handle_event(pygame.event.Event(pygame.QUIT))
        self.assertFalse(game.running)

        other = Game(screen=self.surface, sound_enabled=False)
        self.assertIs(other.state, GameState.MENU)
        other.handle_event(key_event(pygame.KEYDOWN, pygame.K_ESCAPE))
        self.assertFalse(other.running)

    def test_pause_resume_and_restart(self) -> None:
        game = self.start()
        assert game.player is not None and game.tilemap is not None
        self.press(pygame.K_d)
        for _ in range(15):
            game.update(1 / 60)
        x_before_pause = game.player.x
        time_before_pause = game.time_left
        self.assertGreater(x_before_pause, 120.0)

        self.press(pygame.K_p)
        self.assertIs(game.state, GameState.PAUSED)
        game.update(1 / 30)
        self.assertEqual(game.time_left, time_before_pause)
        self.assertEqual(game.player.x, x_before_pause)
        self.assertGreater(game.state_timer, 0.0)
        game.draw()

        self.release(pygame.K_p)
        self.press(pygame.K_p)
        self.assertIs(game.state, GameState.PLAYING)
        for _ in range(10):
            game.update(1 / 60)
        # Held right key is preserved across the pause/resume transition.
        self.assertGreater(game.player.x, x_before_pause)

        self.release(pygame.K_p)
        self.press(pygame.K_ESCAPE)
        self.assertIs(game.state, GameState.PAUSED)
        self.release(pygame.K_ESCAPE)
        self.press(pygame.K_ESCAPE)
        self.assertIs(game.state, GameState.PLAYING)
        self.release(pygame.K_ESCAPE)

        game.score = 1234
        game.coins = 5
        game.lives = 2
        self.press(pygame.K_r)
        self.release(pygame.K_r)
        self.release(pygame.K_d)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(
            (game.score, game.coins, game.lives, game.level_index),
            (1234, 5, 2, 0),
        )
        self.assertEqual(game.time_left, float(LEVELS[0].time_limit))
        spawn_tx = game.tilemap.player_spawn[0]
        self.assertAlmostEqual(
            game.player.x,
            spawn_tx * TILE_SIZE + (TILE_SIZE - game.player.width) / 2.0,
        )

    def test_mute_toggle_and_pause_stop_effects(self) -> None:
        game = self.start()
        self.assertFalse(game.sound.muted)
        self.press(pygame.K_m)
        self.assertTrue(game.sound.muted)
        self.release(pygame.K_m)
        game.draw()
        self.press(pygame.K_m)
        self.assertFalse(game.sound.muted)
        self.release(pygame.K_m)

        with mock.patch.object(game.sound, "stop_all") as stop_all:
            self.press(pygame.K_p)
            self.assertIs(game.state, GameState.PAUSED)
            stop_all.assert_called_once_with()
            self.press(pygame.K_m)
            self.assertTrue(game.sound.muted)
            game.draw()
        self.release(pygame.K_m)
        self.press(pygame.K_p)
        self.release(pygame.K_p)
        self.assertIs(game.state, GameState.PLAYING)

        with mock.patch.object(game.sound, "stop_all") as stop_all:
            game.go_to_menu()
            stop_all.assert_called_once_with()
            self.assertIs(game.state, GameState.MENU)
            game.draw()

    def test_coin_pickup_and_extra_life(self) -> None:
        game = self.start()
        assert game.player is not None
        game.coins = COINS_FOR_EXTRA_LIFE - 1
        game.lives = 2
        game.score = 0
        game.coins_entities = [Coin(game.player.x, game.player.y)]
        game.enemies = []
        game.update(1 / 60)
        self.assertEqual(game.coins, COINS_FOR_EXTRA_LIFE)
        self.assertEqual(game.lives, 3)
        self.assertEqual(game.score, COIN_SCORE)
        self.assertEqual(game.coins_entities, [])

        game.lives = MAX_LIVES
        game.coins = COINS_FOR_EXTRA_LIFE - 1
        game.add_coin()
        self.assertEqual(game.coins, COINS_FOR_EXTRA_LIFE)
        self.assertEqual(game.lives, MAX_LIVES)
        self.assertEqual(game.score, COIN_SCORE * 2)
        game.add_coin(BLOCK_COIN_SCORE)
        self.assertEqual(game.coins, COINS_FOR_EXTRA_LIFE + 1)
        self.assertEqual(game.score, COIN_SCORE * 2 + BLOCK_COIN_SCORE)

    def test_blocks_powerup_and_brick_breaking(self) -> None:
        game = self.start()
        game.enemies = []
        game.coins_entities = []
        game.powerups = []
        game.effects = []
        assert game.tilemap is not None and game.player is not None
        tilemap = game.tilemap

        # Small player hitting a ? block gets a coin.
        self.assertEqual(tilemap.get(12, 9), "?")
        self.assertTrue(self._jump_under_block(12, 9))
        self.assertEqual(tilemap.get(12, 9), "U")
        self.assertEqual(game.coins, 1)
        self.assertEqual(game.score, BLOCK_COIN_SCORE)
        self.assertTrue(
            any(isinstance(effect, PoppingCoin) for effect in game.effects)
        )

        # Small player only bumps a brick.
        game.effects = []
        score_before = game.score
        self.assertEqual(tilemap.get(13, 9), "B")
        self.assertTrue(self._jump_under_block(13, 9))
        self.assertEqual(tilemap.get(13, 9), "B")
        self.assertEqual(game.score, score_before)
        self.assertFalse(game.player.is_big)
        # Let the bump animation finish before hitting the same brick again.
        for _ in range(30):
            game.update(1 / 60)
            if (13, 9) not in tilemap.bumps:
                break
        self.assertNotIn((13, 9), tilemap.bumps)

        # Big player breaks the brick into debris.
        self.assertTrue(game.player.grow())
        game.effects = []
        score_before = game.score
        self.assertTrue(self._jump_under_block(13, 9))
        self.assertEqual(tilemap.get(13, 9), " ")
        self.assertEqual(game.score, score_before + BRICK_SCORE)
        self.assertEqual(len(game.effects), 4)
        self.assertTrue(all(isinstance(effect, Debris) for effect in game.effects))

        # Mushroom block spawns a mushroom that emerges, walks and is collected.
        self.assertEqual(tilemap.get(14, 9), "M")
        self.assertTrue(self._jump_under_block(14, 9))
        self.assertEqual(tilemap.get(14, 9), "U")
        self.assertEqual(len(game.powerups), 1)
        self.assertIsInstance(game.powerups[0], Mushroom)
        self.assertTrue(game.powerups[0].emerging)
        score_before = game.score

        player = game.player
        player.x = 2 * TILE_SIZE
        player.y = float(13 * TILE_SIZE - player.height)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = True
        for _ in range(150):
            game.update(1 / 60)
            if (
                game.powerups
                and not game.powerups[0].emerging
                and game.powerups[0].on_ground
            ):
                break
        self.assertEqual(len(game.powerups), 1)
        mushroom = game.powerups[0]
        self.assertFalse(mushroom.emerging)
        self.assertTrue(mushroom.on_ground)

        player.x = mushroom.x + (mushroom.width - player.width) / 2.0
        player.y = float(mushroom.bottom - player.height)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = True
        game.update(1 / 60)
        self.assertEqual(game.powerups, [])
        self.assertEqual(game.score, score_before + MUSHROOM_SCORE)
        self.assertTrue(game.player.is_big)

    def test_block_bump_cooldown_ignores_rapid_rehit(self) -> None:
        game = self.start()
        game.enemies = []
        game.coins_entities = []
        game.powerups = []
        game.effects = []
        assert game.tilemap is not None and game.player is not None
        tilemap = game.tilemap
        tilemap.set_tile(12, 9, "U")
        player = game.player
        with mock.patch.object(game.sound, "play", wraps=game.sound.play) as play:
            player.head_bumps = [TileHit(12, 9, "U")]
            game._handle_head_bumps()
            self.assertTrue(tilemap.is_bumping(12, 9))
            remaining = tilemap.bumps[(12, 9)]
            player.head_bumps = [TileHit(12, 9, "U")]
            game._handle_head_bumps()
        self.assertEqual(tilemap.bumps[(12, 9)], remaining)
        bump_calls = [
            call for call in play.call_args_list if call.args == ("bump",)
        ]
        self.assertEqual(len(bump_calls), 1)

    def test_mushroom_under_low_ceiling_does_not_clip_player(self) -> None:
        game = self.start()
        game.enemies = []
        game.coins_entities = []
        game.powerups = []
        game.effects = []
        assert game.tilemap is not None and game.player is not None
        tilemap = game.tilemap
        player = game.player
        floor_top = 13 * TILE_SIZE
        tx = tilemap.player_spawn[0]
        tilemap.set_tile(tx, 11, "#")
        player.x = tx * TILE_SIZE + (TILE_SIZE - player.width) / 2.0
        player.y = float(floor_top - player.height)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = True
        score_before = game.score
        game.powerups = [Mushroom(player.x, player.y)]

        game.update(1 / 60)

        self.assertEqual(game.score, score_before + MUSHROOM_SCORE)
        self.assertEqual(game.powerups, [])
        self.assertFalse(player.is_big)
        self.assertEqual((player.width, player.height), PLAYER_SMALL_SIZE)
        self.assertAlmostEqual(player.bottom, floor_top)
        self.assertGreaterEqual(player.y, 12 * TILE_SIZE)

        # Once there is headroom again the same pickup grows normally.
        tilemap.set_tile(tx, 11, " ")
        game.powerups = [Mushroom(player.x, player.y)]
        game.update(1 / 60)
        self.assertTrue(player.is_big)
        self.assertAlmostEqual(player.bottom, floor_top)

    def test_level_completion_bonus_is_awarded_only_once(self) -> None:
        game = self.start()
        game.enemies = []
        game.coins_entities = []
        game.score = 0
        game.time_left = 50.0
        game._complete_level()
        expected = LEVEL_CLEAR_BONUS + 50 * TIME_BONUS_PER_SECOND
        self.assertEqual(game.score, expected)
        self.assertIs(game.state, GameState.LEVEL_COMPLETE)

        game._complete_level()
        self.assertEqual(game.score, expected)
        self.assertIs(game.state, GameState.LEVEL_COMPLETE)

    def test_stomp_damage_and_respawn(self) -> None:
        game = self.start()
        game.coins_entities = []
        game.powerups = []
        game.effects = []
        floor_top = 13 * TILE_SIZE
        assert game.player is not None and game.tilemap is not None

        goomba = Goomba(400.0, float(floor_top - Goomba.HEIGHT))
        game.enemies = [goomba]
        player = game.player
        player.x = 400.0 + (goomba.width - player.width) / 2.0
        player.y = goomba.y - player.height - 4.0
        player.vx = 0.0
        player.vy = 140.0
        player.on_ground = False
        player.invulnerable_timer = 0.0
        start_score = game.score
        stomped = False
        for _ in range(20):
            game.update(1 / 60)
            if not goomba.alive:
                stomped = True
                break
        self.assertTrue(stomped)
        self.assertTrue(goomba.squashed)
        self.assertEqual(game.score, start_score + STOMP_SCORE)
        self.assertLess(game.player.vy, 0.0)
        self.assertIs(game.state, GameState.PLAYING)
        for _ in range(int(SQUASH_TIME * 60) + 5):
            game.update(1 / 60)
        self.assertNotIn(goomba, game.enemies)

        # Big player shrinks on side contact and gains temporary invulnerability.
        player = game.player
        if not player.is_big:
            self.assertTrue(player.grow())
        player.invulnerable_timer = 0.0
        other = Goomba(200.0, float(floor_top - Goomba.HEIGHT))
        game.enemies = [other]
        player.x = 200.0
        player.y = float(floor_top - player.height)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = True
        lives_before = game.lives
        game.update(1 / 60)
        self.assertFalse(game.player.is_big)
        self.assertEqual(game.lives, lives_before)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertGreater(game.player.invulnerable_timer, 0.0)

        game.player.x = other.x
        game.player.y = float(floor_top - game.player.height)
        game.update(1 / 60)
        self.assertEqual(game.lives, lives_before)
        self.assertTrue(game.player.alive)

        # A vulnerable small player dies, loses a life and respawns with invulnerability.
        game.player.invulnerable_timer = 0.0
        score_before = game.score
        game.player.x = other.x
        game.player.y = float(floor_top - game.player.height)
        game.player.vx = 0.0
        game.player.vy = 0.0
        game.player.on_ground = True
        game.update(1 / 60)
        self.assertEqual(game.lives, lives_before - 1)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.score, score_before)
        self.assertEqual(game.level_index, 0)
        self.assertFalse(game.player.is_big)
        self.assertAlmostEqual(
            game.player.invulnerable_timer, RESPAWN_INVULNERABILITY
        )
        self.assertEqual(len(game.enemies), len(game.tilemap.enemy_spawns))

    def test_simultaneous_stomps_score_both_and_keep_player_safe(self) -> None:
        game = self.start()
        game.coins_entities = []
        game.powerups = []
        game.effects = []
        floor_top = 13 * TILE_SIZE
        assert game.player is not None
        first = Goomba(400.0, float(floor_top - Goomba.HEIGHT))
        second = Goomba(400.0, float(floor_top - Goomba.HEIGHT))
        game.enemies = [first, second]
        player = game.player
        player.x = 400.0 + (first.width - player.width) / 2.0
        player.y = first.y - player.height - 4.0
        player.vx = 0.0
        player.vy = 140.0
        player.on_ground = False
        player.invulnerable_timer = 0.0
        score_before = game.score
        lives_before = game.lives

        for _ in range(20):
            game.update(1 / 60)
            if not first.alive and not second.alive:
                break

        self.assertFalse(first.alive)
        self.assertFalse(second.alive)
        self.assertEqual(game.score, score_before + 2 * STOMP_SCORE)
        self.assertEqual(game.lives, lives_before)
        self.assertTrue(player.alive)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertLess(player.vy, 0.0)

    def test_multiple_side_contacts_respect_invulnerability(self) -> None:
        game = self.start()
        game.coins_entities = []
        game.powerups = []
        game.effects = []
        floor_top = 13 * TILE_SIZE
        player = game.player
        self.assertTrue(player.grow())
        player.invulnerable_timer = 0.0
        player.x = 200.0
        player.y = float(floor_top - player.height)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = True
        game.enemies = [
            Goomba(200.0, float(floor_top - Goomba.HEIGHT)),
            Goomba(200.0, float(floor_top - Goomba.HEIGHT)),
        ]
        lives_before = game.lives
        with mock.patch.object(
            player, "take_damage", wraps=player.take_damage
        ) as take_damage, mock.patch.object(
            game.sound, "play", wraps=game.sound.play
        ) as play:
            game.update(1 / 60)
        self.assertEqual(take_damage.call_count, 1)
        shrink_calls = [
            call for call in play.call_args_list if call.args == ("shrink",)
        ]
        self.assertEqual(len(shrink_calls), 1)
        self.assertFalse(player.is_big)
        self.assertTrue(player.alive)
        self.assertEqual(game.lives, lives_before)
        self.assertEqual(game.state, GameState.PLAYING)
        self.assertGreater(player.invulnerable_timer, 0.0)
        # Both overlapping enemies survive: a side hit never becomes a stomp.
        self.assertTrue(all(enemy.alive for enemy in game.enemies))

    def test_stomp_contact_never_also_applies_side_damage(self) -> None:
        game = self.start()
        game.coins_entities = []
        game.powerups = []
        game.effects = []
        floor_top = 13 * TILE_SIZE
        assert game.player is not None
        player = game.player
        self.assertTrue(player.grow())
        player.invulnerable_timer = 0.0
        goomba = Goomba(400.0, float(floor_top - Goomba.HEIGHT))
        game.enemies = [goomba]
        player.x = goomba.x
        player.y = goomba.y - player.height + 4.0
        player.vx = 0.0
        player.vy = 140.0
        player.on_ground = False
        player.prev_bottom = goomba.y - 4.0
        score_before = game.score
        with mock.patch.object(
            goomba, "stomp", wraps=goomba.stomp
        ) as stomp, mock.patch.object(
            player, "take_damage", wraps=player.take_damage
        ) as take_damage, mock.patch.object(
            game.sound, "play", wraps=game.sound.play
        ) as play:
            game._handle_enemy_collisions(False)
        self.assertEqual(stomp.call_count, 1)
        self.assertEqual(take_damage.call_count, 0)
        self.assertEqual(game.score, score_before + STOMP_SCORE)
        self.assertFalse(goomba.alive)
        self.assertTrue(goomba.squashed)
        self.assertTrue(player.is_big)
        self.assertTrue(player.alive)
        self.assertLess(player.vy, 0.0)
        stomp_calls = [
            call for call in play.call_args_list if call.args == ("stomp",)
        ]
        self.assertEqual(len(stomp_calls), 1)
        self.assertFalse(
            any(call.args == ("shrink",) for call in play.call_args_list)
        )

    def test_fall_timeout_game_over_and_restart(self) -> None:
        game = self.start()
        game.enemies = []
        assert game.player is not None and game.tilemap is not None
        game.player.invulnerable_timer = 0.0
        lives_before = game.lives
        game.player.y = float(game.tilemap.pixel_height + 200)
        game.update(1 / 60)
        self.assertEqual(game.lives, lives_before - 1)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertGreater(game.player.invulnerable_timer, 0.0)

        game.lives = 1
        game.time_left = 0.01
        game.update(1 / 60)
        self.assertEqual(game.lives, 0)
        self.assertEqual(game.time_left, 0.0)
        self.assertIs(game.state, GameState.GAME_OVER)
        game.draw()

        game.score = 500
        game.coins = 7
        self.press(pygame.K_r)
        self.release(pygame.K_r)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(
            (game.score, game.coins, game.lives, game.level_index),
            (0, 0, START_LIVES, 0),
        )
        self.assertEqual(game.time_left, float(LEVELS[0].time_limit))

        game.lives = 1
        game.time_left = 0.01
        game.update(1 / 60)
        self.assertIs(game.state, GameState.GAME_OVER)
        self.press(pygame.K_RETURN)
        self.release(pygame.K_RETURN)
        self.assertIs(game.state, GameState.MENU)
        game.update(1 / 60)
        game.draw()

    def test_cactus_hazard_damages_player_with_invulnerability(self) -> None:
        game = self.start()
        desert_index = next(
            index for index, level in enumerate(LEVELS) if level.theme == "desert"
        )
        game._load_level(desert_index)
        game._change_state(GameState.PLAYING)
        assert game.tilemap is not None and game.player is not None
        self.assertEqual(game.tilemap.theme, "desert")
        self.assertTrue(game.tilemap.hazard_rects)
        game.enemies = []
        game.coins_entities = []
        hazard = game.tilemap.hazard_rects[0]
        player = game.player
        self.assertTrue(player.grow(game.tilemap))
        player.invulnerable_timer = 0.0
        player.x = float(hazard.centerx - player.width / 2.0)
        player.y = float(hazard.bottom - player.height)
        player.vx = 0.0
        player.vy = 0.0
        game.update(1 / 60)
        # Big player shrinks on cactus contact and gains temporary invulnerability.
        self.assertFalse(player.is_big)
        self.assertTrue(player.alive)
        self.assertGreater(player.invulnerable_timer, 0.0)
        lives_before = game.lives
        # While invulnerable the cactus cannot hurt again.
        for _ in range(10):
            game.update(1 / 60)
        self.assertEqual(game.lives, lives_before)
        self.assertTrue(player.alive)
        # Once invulnerable expires a small player dies and respawns.
        player.invulnerable_timer = 0.0
        player.x = float(hazard.centerx - player.width / 2.0)
        player.y = float(hazard.bottom - player.height)
        player.vx = 0.0
        player.vy = 0.0
        game.update(1 / 60)
        self.assertEqual(game.lives, lives_before - 1)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.level_index, desert_index)

    def test_stacked_cactus_contacts_only_damage_once_per_frame(self) -> None:
        game = self.start()
        desert_index = next(
            index for index, level in enumerate(LEVELS) if level.theme == "desert"
        )
        game._load_level(desert_index)
        game._change_state(GameState.PLAYING)
        assert game.tilemap is not None and game.player is not None
        game.enemies = []
        game.coins_entities = []
        hazard = game.tilemap.hazard_rects[0]
        game.tilemap.hazard_rects = (hazard, hazard, hazard)
        player = game.player
        self.assertTrue(player.grow(game.tilemap))
        player.invulnerable_timer = 0.0
        player.x = float(hazard.centerx - player.width / 2.0)
        player.y = float(hazard.bottom - player.height)
        player.vx = 0.0
        player.vy = 0.0
        with mock.patch.object(
            player, "take_damage", wraps=player.take_damage
        ) as take_damage, mock.patch.object(
            game.sound, "play", wraps=game.sound.play
        ) as play:
            game._handle_hazard_collisions()
        self.assertEqual(take_damage.call_count, 1)
        self.assertFalse(player.is_big)
        self.assertGreater(player.invulnerable_timer, 0.0)
        shrink_calls = [
            call for call in play.call_args_list if call.args == ("shrink",)
        ]
        self.assertEqual(len(shrink_calls), 1)

        # A lethal contact respawns exactly once even with overlapping cells.
        game.enemies = []
        player = game.player
        assert player is not None
        player.invulnerable_timer = 0.0
        player.x = float(hazard.centerx - player.width / 2.0)
        player.y = float(hazard.bottom - player.height)
        player.vx = 0.0
        player.vy = 0.0
        lives_before = game.lives
        with mock.patch.object(
            player, "take_damage", wraps=player.take_damage
        ) as take_damage:
            game._handle_hazard_collisions()
        self.assertEqual(take_damage.call_count, 1)
        self.assertEqual(game.lives, lives_before - 1)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertGreater(game.player.invulnerable_timer, 0.0)

    def _load_desert_without_entities(self) -> Game:
        game = self.start()
        desert_index = next(
            index for index, level in enumerate(LEVELS) if level.theme == "desert"
        )
        game._load_level(desert_index)
        game._change_state(GameState.PLAYING)
        game.enemies = []
        game.coins_entities = []
        game.powerups = []
        game.effects = []
        return game

    def test_cactus_and_enemy_same_frame_shrinks_once_and_grants_invulnerability(
        self,
    ) -> None:
        game = self._load_desert_without_entities()
        assert game.tilemap is not None and game.player is not None
        hazard = game.tilemap.hazard_rects[0]
        player = game.player
        self.assertTrue(player.grow(game.tilemap))
        player.invulnerable_timer = 0.0
        player.x = float(hazard.centerx - player.width / 2.0)
        player.y = float(hazard.bottom - player.height)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = True
        goomba = Goomba(0.0, 0.0)
        goomba.x = float(hazard.centerx - goomba.width / 2.0)
        goomba.y = float(hazard.bottom - goomba.height)
        goomba.direction = 0
        game.enemies = [goomba]
        lives_before = game.lives
        score_before = game.score
        with mock.patch.object(
            player, "take_damage", wraps=player.take_damage
        ) as take_damage, mock.patch.object(
            game.sound, "play", wraps=game.sound.play
        ) as play:
            game.update(1 / 60)
            self.assertEqual(take_damage.call_count, 1)
            invulnerable_after_hit = player.invulnerable_timer
            # Overlapping both hazards and enemies stays safe while invulnerable.
            for _ in range(5):
                player.x = float(hazard.centerx - player.width / 2.0)
                player.y = float(hazard.bottom - player.height)
                player.vx = 0.0
                player.vy = 0.0
                game.update(1 / 60)
        self.assertFalse(player.is_big)
        self.assertTrue(player.alive)
        self.assertEqual(game.lives, lives_before)
        self.assertEqual(game.score, score_before)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertTrue(goomba.alive)
        self.assertGreater(invulnerable_after_hit, 0.0)
        self.assertLess(player.invulnerable_timer, invulnerable_after_hit)
        shrink_calls = [
            call for call in play.call_args_list if call.args == ("shrink",)
        ]
        self.assertEqual(len(shrink_calls), 1)
        self.assertFalse(
            any(call.args == ("death",) for call in play.call_args_list)
        )

    def test_lethal_cactus_before_enemy_costs_exactly_one_life(self) -> None:
        game = self._load_desert_without_entities()
        assert game.tilemap is not None and game.player is not None
        hazard = game.tilemap.hazard_rects[0]
        player = game.player
        self.assertFalse(player.is_big)
        player.invulnerable_timer = 0.0
        player.x = float(hazard.centerx - player.width / 2.0)
        player.y = float(hazard.bottom - player.height)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = True
        goomba = Goomba(0.0, 0.0)
        goomba.x = float(hazard.centerx - goomba.width / 2.0)
        goomba.y = float(hazard.bottom - goomba.height)
        goomba.direction = 0
        game.enemies = [goomba]
        lives_before = game.lives
        score_before = game.score
        with mock.patch.object(
            player, "take_damage", wraps=player.take_damage
        ) as take_damage, mock.patch.object(
            goomba, "stomp", wraps=goomba.stomp
        ) as stomp, mock.patch.object(
            game.sound, "play", wraps=game.sound.play
        ) as play:
            game.update(1 / 60)
        self.assertEqual(take_damage.call_count, 1)
        self.assertEqual(stomp.call_count, 0)
        self.assertEqual(game.lives, lives_before - 1)
        self.assertEqual(game.score, score_before)
        self.assertIs(game.state, GameState.PLAYING)
        # The level respawns a fresh player with invulnerability instead of
        # letting the same-frame enemy contact cost another life.
        self.assertIsNot(game.player, player)
        self.assertIsNotNone(game.player)
        assert game.player is not None
        self.assertAlmostEqual(
            game.player.invulnerable_timer, RESPAWN_INVULNERABILITY
        )
        self.assertNotIn(goomba, game.enemies)
        death_calls = [
            call for call in play.call_args_list if call.args == ("death",)
        ]
        self.assertEqual(len(death_calls), 1)
        self.assertFalse(
            any(call.args == ("shrink",) for call in play.call_args_list)
        )

    def test_menu_world_select_starts_desert_and_advances_to_jungle(self) -> None:
        game = self.game
        game.draw()
        for _ in range(3):
            self.press(pygame.K_RIGHT)
            self.release(pygame.K_RIGHT)
        self.assertEqual(game.menu_level_index, 3)
        game.draw()
        self.press(pygame.K_RETURN)
        self.release(pygame.K_RETURN)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.level_index, 3)
        self.assertEqual(game.level.theme, "desert")
        assert game.tilemap is not None and game.player is not None
        self.assertEqual(game.tilemap.theme, "desert")
        game.enemies = []
        finish = game.tilemap.finish_rect
        assert finish is not None
        game.player.x = finish.centerx - game.player.width / 2.0
        game.player.y = float(finish.bottom - game.player.height)
        game.player.vx = 0.0
        game.player.vy = 0.0
        game.player.on_ground = True
        game.update(1 / 60)
        self.assertIs(game.state, GameState.LEVEL_COMPLETE)
        game.draw()
        self.press(pygame.K_RETURN)
        self.release(pygame.K_RETURN)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.level_index, 4)
        self.assertEqual(game.level.theme, "jungle")
        # Selecting past either end wraps around in the menu.
        game.go_to_menu()
        for _ in range(3):
            self.press(pygame.K_LEFT)
            self.release(pygame.K_LEFT)
        self.assertEqual(game.menu_level_index, 0)
        self.press(pygame.K_LEFT)
        self.release(pygame.K_LEFT)
        self.assertEqual(game.menu_level_index, len(LEVELS) - 1)

    def test_vine_up_climbs_and_space_jumps_off_in_game(self) -> None:
        game = self.start()
        jungle_index = next(
            index for index, level in enumerate(LEVELS) if level.theme == "jungle"
        )
        game._load_level(jungle_index)
        game._change_state(GameState.PLAYING)
        assert game.tilemap is not None and game.player is not None
        game.enemies = []
        game.coins_entities = []
        tilemap = game.tilemap
        # Find the lowest cell in the leftmost climbable column.
        left_col = min(x for x, _ in tilemap.climbable_positions)
        bottom_row = max(y for x, y in tilemap.climbable_positions if x == left_col)
        tx, ty = left_col, bottom_row
        player = game.player
        ground_top = (ty + 1) * TILE_SIZE
        player.x = tx * TILE_SIZE + (TILE_SIZE - player.width) / 2.0
        player.y = float(ground_top - player.height)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = True
        player.climbing = False
        game.update(1 / 60)
        start_y = player.y
        # Holding UP on the vine climbs instead of jumping.
        self.press(pygame.K_UP)
        for _ in range(25):
            game.update(1 / 60)
        self.assertTrue(player.climbing)
        self.assertLess(player.y, start_y - 20.0)
        self.assertAlmostEqual(player.y - start_y, -25 * (1 / 60) * 170.0, delta=1.5)
        # Releasing UP hangs on the vine with gravity suspended.
        self.release(pygame.K_UP)
        hang_y = player.y
        for _ in range(20):
            game.update(1 / 60)
        self.assertTrue(player.climbing)
        self.assertAlmostEqual(player.y, hang_y, delta=0.5)
        # SPACE jumps off the vine even if UP is held again.
        self.press(pygame.K_UP)
        game.update(1 / 60)
        self.press(pygame.K_SPACE)
        game.update(1 / 60)
        self.assertFalse(player.climbing)
        self.assertLess(player.vy, 0.0)
        self.release(pygame.K_SPACE)
        self.release(pygame.K_UP)

    def test_vine_jump_off_uses_full_jump_speed_and_plays_jump_sound(self) -> None:
        game = self.start()
        jungle_index = next(
            index for index, level in enumerate(LEVELS) if level.theme == "jungle"
        )
        game._load_level(jungle_index)
        game._change_state(GameState.PLAYING)
        assert game.tilemap is not None and game.player is not None
        game.enemies = []
        game.coins_entities = []
        tilemap = game.tilemap
        left_col = min(x for x, _ in tilemap.climbable_positions)
        middle_row = 10
        player = game.player
        player.x = left_col * TILE_SIZE + (TILE_SIZE - player.width) / 2.0
        player.y = float(middle_row * TILE_SIZE)
        player.vx = 0.0
        player.vy = 0.0
        player.on_ground = False
        player.climbing = False
        self.press(pygame.K_UP)
        game.update(1 / 60)
        self.assertTrue(player.climbing)
        with mock.patch.object(
            game.sound, "play", wraps=game.sound.play
        ) as play:
            self.press(pygame.K_SPACE)
            game.update(1 / 60)
            self.assertFalse(player.climbing)
            self.assertTrue(player.jumped_this_frame)
            self.assertEqual(player.vy, PLAYER_JUMP_SPEED)
            self.assertGreater(player.climb_lock_timer, 0.0)
            for _ in range(3):
                game.update(1 / 60)
                self.assertFalse(player.climbing)
                self.assertFalse(player.jumped_this_frame)
        jump_calls = [
            call for call in play.call_args_list if call.args == ("jump",)
        ]
        self.assertEqual(len(jump_calls), 1)
        self.release(pygame.K_SPACE)
        self.release(pygame.K_UP)

    def test_level_progression_and_victory(self) -> None:
        game = self.start()
        game.score = 500
        game.coins_entities = []
        game.enemies = []
        game.time_left = 100.0

        def place_at_flag() -> None:
            assert game.tilemap is not None and game.player is not None
            finish = game.tilemap.finish_rect
            assert finish is not None
            player = game.player
            player.x = finish.centerx - player.width / 2.0
            player.y = float(finish.bottom - player.height)
            player.vx = 0.0
            player.vy = 0.0
            player.on_ground = True

        place_at_flag()
        game.update(1 / 60)
        expected_bonus = int(100.0 - 1 / 60) * TIME_BONUS_PER_SECOND
        self.assertIs(game.state, GameState.LEVEL_COMPLETE)
        self.assertEqual(game.level_bonus, expected_bonus)
        self.assertEqual(
            game.score, 500 + LEVEL_CLEAR_BONUS + expected_bonus
        )
        game.draw()
        self.press(pygame.K_RETURN)
        self.release(pygame.K_RETURN)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.level_index, 1)
        self.assertEqual(game.time_left, float(LEVELS[1].time_limit))

        for index in range(1, len(LEVELS)):
            game.coins_entities = []
            game.enemies = []
            place_at_flag()
            game.update(1 / 60)
            if index < len(LEVELS) - 1:
                self.assertIs(game.state, GameState.LEVEL_COMPLETE)
                game.draw()
                self.press(pygame.K_RETURN)
                self.release(pygame.K_RETURN)
                self.assertIs(game.state, GameState.PLAYING)
                self.assertEqual(game.level_index, index + 1)
                self.assertEqual(
                    game.time_left, float(LEVELS[index + 1].time_limit)
                )
            else:
                self.assertIs(game.state, GameState.VICTORY)
                game.draw()
        self.assertIs(game.state, GameState.VICTORY)

        self.press(pygame.K_RETURN)
        self.release(pygame.K_RETURN)
        self.assertIs(game.state, GameState.MENU)
        game.draw()
        self.press(pygame.K_RETURN)
        self.release(pygame.K_RETURN)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(
            (game.score, game.coins, game.lives, game.level_index),
            (0, 0, START_LIVES, 0),
        )


if __name__ == "__main__":
    unittest.main()
