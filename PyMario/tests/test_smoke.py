"""Headless smoke tests: long sessions, every overlay, bounded entities."""

from __future__ import annotations

import math
import unittest

import pygame

from config import FIXED_DT, WINDOW_HEIGHT, WINDOW_WIDTH
from main import Game
from src.ui.menus import GameState
from src.world.levels import LEVELS
from tests.helpers import init_pygame, key_event


class HeadlessSmokeTests(unittest.TestCase):
    """Drive the real Game object with dummy video/audio drivers."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def setUp(self) -> None:
        self.surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.game = Game(screen=self.surface, sound_enabled=False)

    def _start(self) -> Game:
        self.game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
        self.game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
        self.assertIs(self.game.state, GameState.PLAYING)
        return self.game

    def _draw_every_overlay(self) -> None:
        game = self.game
        for state in GameState:
            game._change_state(state)
            game.state_timer = 0.5
            game.draw()

    def test_headless_session_draws_every_state(self) -> None:
        game = self.game
        game.draw()  # MENU
        game.update(FIXED_DT)
        game.draw()

        self._start()
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RIGHT))
        for frame in range(300):
            # Hold jump for a while every second to exercise movement/physics.
            if frame % 60 == 10:
                game.handle_event(key_event(pygame.KEYDOWN, pygame.K_SPACE))
            elif frame % 60 == 28:
                game.handle_event(key_event(pygame.KEYUP, pygame.K_SPACE))
            game.advance(FIXED_DT)
            if frame % 30 == 0:
                game.draw()
            assert game.player is not None
            self.assertTrue(math.isfinite(game.player.x))
            self.assertTrue(math.isfinite(game.player.y))
            self.assertGreaterEqual(game.time_left, 0.0)
        game.handle_event(key_event(pygame.KEYUP, pygame.K_RIGHT))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_SPACE))

        self._draw_every_overlay()
        self.assertIs(game.state, GameState.VICTORY)
        game.go_to_menu()
        game.draw()
        self.assertIs(game.state, GameState.MENU)

    def test_all_levels_load_and_draw_in_every_state(self) -> None:
        game = self._start()
        for index in range(len(LEVELS)):
            game._load_level(index)
            game._change_state(GameState.PLAYING)
            for _ in range(5):
                game.advance(FIXED_DT)
            game.draw()
            self.assertEqual(game.level_index, index)
            self.assertEqual(game.level.name, LEVELS[index].name)
        for state in (
            GameState.PAUSED,
            GameState.LEVEL_COMPLETE,
            GameState.GAME_OVER,
            GameState.VICTORY,
        ):
            game._change_state(state)
            game.draw()

    def test_bounded_entities_over_long_scripted_session(self) -> None:
        game = self._start()
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RIGHT))
        visited: set[GameState] = set()
        max_coins = max_enemies = max_effects = max_powerups = 0
        self.assertIsNotNone(game.tilemap)
        for frame in range(2400):  # 40 simulated seconds
            visited.add(game.state)
            if game.state is GameState.MENU:
                game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
                game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
            elif game.state is GameState.LEVEL_COMPLETE:
                game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
                game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
            elif game.state in (GameState.GAME_OVER, GameState.VICTORY):
                game.handle_event(key_event(pygame.KEYDOWN, pygame.K_r))
                game.handle_event(key_event(pygame.KEYUP, pygame.K_r))
                game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RIGHT))
            elif game.state is GameState.PLAYING:
                if frame % 42 == 0:
                    game.handle_event(key_event(pygame.KEYDOWN, pygame.K_SPACE))
                elif frame % 42 == 10:
                    game.handle_event(key_event(pygame.KEYUP, pygame.K_SPACE))

            steps = game.advance(FIXED_DT)
            self.assertEqual(steps, 1)
            tilemap = game.tilemap
            player = game.player
            assert tilemap is not None and player is not None
            self.assertTrue(math.isfinite(player.x))
            self.assertTrue(math.isfinite(player.y))
            self.assertGreaterEqual(game.accumulator, 0.0)
            self.assertLess(game.accumulator, FIXED_DT + 1e-9)

            max_coins = max(max_coins, len(game.coins_entities))
            max_enemies = max(max_enemies, len(game.enemies))
            max_effects = max(max_effects, len(game.effects))
            max_powerups = max(max_powerups, len(game.powerups))
            self.assertLessEqual(
                len(game.coins_entities), len(tilemap.coin_positions)
            )
            self.assertLessEqual(
                len(game.enemies), len(tilemap.enemy_spawns)
            )
            self.assertLessEqual(len(game.powerups), 16)
            self.assertLessEqual(len(game.effects), 64)
            if frame % 80 == 0:
                game.draw()
        self.assertIn(GameState.PLAYING, visited)
        self.assertGreater(max_coins, 0)
        self.assertGreater(max_enemies, 0)
        # The lists never grow without bound during a 40-second session.
        self.assertLessEqual(max_effects, 64)
        self.assertLessEqual(max_powerups, 16)


if __name__ == "__main__":
    unittest.main()
