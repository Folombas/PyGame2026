"""Focused tests for GameSession/LevelSession and Game integration."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

import pygame

from config import (
    COINS_FOR_EXTRA_LIFE,
    COIN_SCORE,
    LEVEL_CLEAR_BONUS,
    MAX_LIVES,
    START_LIVES,
    TIME_BONUS_PER_SECOND,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from main import Game
from src.save import load_high_score
from src.session import GameSession, LevelSession
from src.ui.menus import GameState
from src.world.levels import LEVELS
from tests.helpers import init_pygame


class GameSessionTests(unittest.TestCase):
    """Run statistics, extra lives and high-score persistence rules."""

    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_initial_state_and_reset_run(self) -> None:
        session = GameSession()
        self.assertEqual(
            (session.score, session.coins, session.lives),
            (0, 0, START_LIVES),
        )
        self.assertEqual(session.high_score, 0)
        self.assertEqual(session.menu_level_index, 0)
        session.score = 4321
        session.coins = 12
        session.lives = 2
        session.save_path = None
        session.reset_run()
        self.assertEqual(
            (session.score, session.coins, session.lives),
            (0, 0, START_LIVES),
        )

    def test_add_coin_scores_and_grants_extra_life_at_threshold_with_cap(self) -> None:
        session = GameSession()
        session.coins = COINS_FOR_EXTRA_LIFE - 1
        session.lives = 2
        self.assertTrue(session.add_coin())
        self.assertEqual(session.coins, COINS_FOR_EXTRA_LIFE)
        self.assertEqual(session.score, COIN_SCORE)
        self.assertEqual(session.lives, 3)

        session.coins = COINS_FOR_EXTRA_LIFE * 2 - 1
        session.lives = MAX_LIVES
        self.assertFalse(session.add_coin(200))
        self.assertEqual(session.lives, MAX_LIVES)
        self.assertEqual(session.score, COIN_SCORE + 200)
        session.add_score(50)
        self.assertEqual(session.score, COIN_SCORE + 250)

    def test_lose_life_clamps_at_zero(self) -> None:
        session = GameSession()
        session.lives = 1
        self.assertEqual(session.lose_life(), 0)
        self.assertEqual(session.lose_life(), 0)
        self.assertGreaterEqual(session.lives, 0)

    def test_sync_high_score_tracks_and_persists_only_dirty_values(self) -> None:
        path = self.root / "save.json"
        session = GameSession(path)
        session.score = 120
        self.assertFalse(session.sync_high_score(persist=False))
        self.assertEqual(session.high_score, 120)
        self.assertEqual(load_high_score(path), 0)

        self.assertTrue(session.sync_high_score(persist=True))
        self.assertEqual(load_high_score(path), 120)
        # A lower score never overwrites the saved best or marks it dirty.
        session.score = 80
        self.assertFalse(session.sync_high_score(persist=True))
        self.assertEqual(session.high_score, 120)
        self.assertEqual(load_high_score(path), 120)
        # A higher score updates memory immediately but persists only when asked.
        session.score = 150
        self.assertFalse(session.sync_high_score(persist=False))
        self.assertEqual(session.high_score, 150)
        self.assertEqual(load_high_score(path), 120)
        self.assertTrue(session.sync_high_score(persist=True))
        self.assertEqual(load_high_score(path), 150)

        memory_only = GameSession(None)
        memory_only.score = 333
        self.assertFalse(memory_only.sync_high_score(persist=True))
        self.assertEqual(memory_only.high_score, 333)


class LevelSessionTests(unittest.TestCase):
    """Level index clamping, timer countdown and completion bonuses."""

    def test_load_clamps_index_and_resets_timer_and_bonus(self) -> None:
        session = LevelSession()
        self.assertEqual(session.index, 0)
        self.assertEqual(session.level, LEVELS[0])
        self.assertEqual(session.time_left, float(LEVELS[0].time_limit))
        self.assertFalse(session.is_last)

        session.bonus = 999
        session.time_left = 1.0
        last = session.load(10_000)
        self.assertEqual(session.index, len(LEVELS) - 1)
        self.assertEqual(last, LEVELS[-1])
        self.assertEqual(session.time_left, float(last.time_limit))
        self.assertEqual(session.bonus, 0)
        self.assertTrue(session.is_last)
        self.assertIsNone(session.next_index())

        first = session.load(-4)
        self.assertEqual(session.index, 0)
        self.assertEqual(first, LEVELS[0])
        self.assertEqual(session.next_index(), 1)

    def test_tick_clamps_timer_and_reports_timeout(self) -> None:
        session = LevelSession()
        session.time_left = 0.05
        self.assertFalse(session.tick(0.02))
        self.assertAlmostEqual(session.time_left, 0.03)
        self.assertFalse(session.tick(-1.0))
        self.assertAlmostEqual(session.time_left, 0.03)
        self.assertTrue(session.tick(1.0))
        self.assertEqual(session.time_left, 0.0)
        self.assertTrue(session.tick(0.0))

    def test_award_completion_bonus_uses_remaining_whole_seconds(self) -> None:
        session = LevelSession()
        session.time_left = 50.9
        expected_seconds_bonus = 50 * TIME_BONUS_PER_SECOND
        total = session.award_completion_bonus()
        self.assertEqual(session.bonus, expected_seconds_bonus)
        self.assertEqual(total, LEVEL_CLEAR_BONUS + expected_seconds_bonus)

        session.time_left = -5.0
        self.assertEqual(session.award_completion_bonus(), LEVEL_CLEAR_BONUS)
        self.assertEqual(session.bonus, 0)


class GameSessionIntegrationTests(unittest.TestCase):
    """Game keeps its public attributes and lifecycle via the sessions."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def setUp(self) -> None:
        self.surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.save_path = self.root / "save.json"
        self.game = Game(
            screen=self.surface,
            sound_enabled=False,
            save_path=self.save_path,
        )

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_public_properties_delegate_to_sessions(self) -> None:
        game = self.game
        game.score = 123
        game.coins = 7
        game.lives = 4
        game.level_bonus = 55
        game.time_left = 42.5
        game.menu_level_index = 3
        self.assertEqual(game.session.score, 123)
        self.assertEqual(game.session.coins, 7)
        self.assertEqual(game.session.lives, 4)
        self.assertEqual(game.session.menu_level_index, 3)
        self.assertEqual(game.level_session.bonus, 55)
        self.assertEqual(game.level_session.time_left, 42.5)

    def test_start_restart_and_complete_flow_uses_sessions(self) -> None:
        game = self.game
        game.start_new_game(start_index=3)
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.level_session.index, 3)
        self.assertEqual(game.level, LEVELS[3])
        self.assertEqual(game.time_left, float(LEVELS[3].time_limit))
        self.assertEqual((game.score, game.coins, game.lives), (0, 0, START_LIVES))

        game.score = 500
        game.time_left = 50.0
        game._complete_level()
        expected_bonus = 50 * TIME_BONUS_PER_SECOND
        self.assertEqual(game.level_bonus, expected_bonus)
        self.assertEqual(game.score, 500 + LEVEL_CLEAR_BONUS + expected_bonus)
        self.assertEqual(game.high_score, game.score)
        self.assertEqual(load_high_score(self.save_path), game.score)

        # Restarting the level resets the timer but keeps run statistics.
        game._load_level(3, invulnerable=0.0)
        game._change_state(GameState.PLAYING)
        self.assertEqual(game.time_left, float(LEVELS[3].time_limit))
        self.assertEqual(game.level_bonus, 0)
        self.assertEqual(game.score, 500 + LEVEL_CLEAR_BONUS + expected_bonus)


if __name__ == "__main__":
    unittest.main()
