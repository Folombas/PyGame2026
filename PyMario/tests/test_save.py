"""Tests for atomic JSON high-score persistence and Game integration."""

from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import pygame

from config import LEVEL_CLEAR_BONUS, WINDOW_HEIGHT, WINDOW_WIDTH
from main import Game
from src import save
from src.save import (
    default_save_path,
    load_high_score,
    save_high_score,
)
from src.ui.menus import GameState
from tests.helpers import init_pygame, key_event


class SaveFileTests(unittest.TestCase):
    """Load/save edge cases and atomic write guarantees."""

    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def test_missing_save_or_none_path_returns_zero(self) -> None:
        self.assertEqual(load_high_score(None), 0)
        self.assertEqual(load_high_score(self.root / "missing.json"), 0)
        self.assertFalse(save_high_score(None, 100))

    def test_save_and_load_round_trip_is_atomic_json(self) -> None:
        path = self.root / "nested" / "save.json"
        self.assertTrue(save_high_score(path, 12345))
        self.assertEqual(load_high_score(path), 12345)
        data = json.loads(path.read_text(encoding="utf-8"))
        self.assertEqual(data["high_score"], 12345)
        self.assertEqual(data["version"], save.SAVE_VERSION)
        # No temporary files are left behind after the rename.
        self.assertEqual([p.name for p in path.parent.iterdir()], ["save.json"])
        # Overwriting keeps valid JSON with the newer value.
        self.assertTrue(save_high_score(path, 22222))
        self.assertEqual(load_high_score(path), 22222)
        self.assertEqual([p.name for p in path.parent.iterdir()], ["save.json"])

    def test_corrupt_or_wrong_shape_save_returns_zero(self) -> None:
        cases = {
            "bad_json.json": "{not valid json",
            "list.json": "[1, 2, 3]",
            "negative.json": json.dumps({"high_score": -5}),
            "string.json": json.dumps({"high_score": "100"}),
            "bool.json": json.dumps({"high_score": True}),
            "float.json": json.dumps({"high_score": 12.5}),
            "missing_key.json": json.dumps({"other": 10}),
        }
        for name, content in cases.items():
            with self.subTest(name=name):
                path = self.root / name
                path.write_text(content, encoding="utf-8")
                self.assertEqual(load_high_score(path), 0)

    def test_unwritable_target_returns_false_without_raising(self) -> None:
        blocker = self.root / "not_a_directory"
        blocker.write_text("file", encoding="utf-8")
        self.assertFalse(save_high_score(blocker / "save.json", 10))
        # Target is an existing directory: os.replace fails cleanly.
        directory_target = self.root / "target_dir"
        directory_target.mkdir()
        self.assertFalse(save_high_score(directory_target, 10))
        self.assertEqual(list(self.root.glob(".*.tmp")), [])
        self.assertEqual(load_high_score(directory_target), 0)

    def test_failed_replace_cleans_up_temporary_file(self) -> None:
        path = self.root / "save.json"
        with mock.patch.object(
            save.os, "replace", side_effect=OSError("simulated failure")
        ):
            self.assertFalse(save_high_score(path, 42))
        self.assertFalse(path.exists())
        self.assertEqual(list(self.root.iterdir()), [])

    def test_default_save_path_honours_environment_override(self) -> None:
        with mock.patch.dict(
            os.environ, {"PYMARIO_SAVE_PATH": "/tmp/custom_pymario.json"}
        ):
            self.assertEqual(
                default_save_path(), Path("/tmp/custom_pymario.json")
            )
        with mock.patch.dict(os.environ, {}, clear=True):
            self.assertEqual(
                default_save_path(), Path.home() / ".pymario_save.json"
            )


class GameHighScoreTests(unittest.TestCase):
    """Game loads, updates, persists and displays the best score."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def setUp(self) -> None:
        self.tempdir = tempfile.TemporaryDirectory()
        self.root = Path(self.tempdir.name)
        self.save_path = self.root / "save.json"
        self.surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))

    def tearDown(self) -> None:
        self.tempdir.cleanup()

    def _game(self) -> Game:
        return Game(
            screen=self.surface,
            sound_enabled=False,
            save_path=self.save_path,
        )

    def test_loads_existing_high_score_and_ignores_missing_file(self) -> None:
        self.assertEqual(self._game().high_score, 0)
        save_high_score(self.save_path, 4321)
        game = self._game()
        self.assertEqual(game.high_score, 4321)
        game.update(1 / 60)
        game.draw()

    def test_new_high_score_persists_on_level_complete(self) -> None:
        game = self._game()
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
        self.assertIs(game.state, GameState.PLAYING)
        game.score = 777
        game.time_left = 50.0
        game._complete_level()
        expected = 777 + LEVEL_CLEAR_BONUS + 50 * 10
        self.assertEqual(game.high_score, expected)
        self.assertEqual(load_high_score(self.save_path), expected)
        self.assertIs(game.state, GameState.LEVEL_COMPLETE)
        game.draw()

    def test_new_high_score_persists_on_game_over_and_quit_loop(self) -> None:
        game = self._game()
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
        game.lives = 1
        game.score = 999
        game.time_left = 0.001
        game.update(1 / 60)
        self.assertIs(game.state, GameState.GAME_OVER)
        self.assertEqual(game.high_score, 999)
        self.assertEqual(load_high_score(self.save_path), 999)
        game.draw()

        # Lower subsequent runs must not overwrite the saved best.
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_r))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_r))
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.high_score, 999)
        game.score = 100
        game.add_coin()
        game.update(1 / 60)
        self.assertEqual(game.high_score, 999)
        self.assertEqual(load_high_score(self.save_path), 999)

    def test_best_score_is_flushed_when_run_loop_exits(self) -> None:
        game = self._game()
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
        game.score = 555
        game.running = False
        with mock.patch("main.pygame.quit"):
            game.run()
        self.assertEqual(load_high_score(self.save_path), 555)

    def test_selected_world_is_kept_for_game_over_victory_and_restart(self) -> None:
        from src.world.levels import LEVELS

        game = self._game()
        last_index = len(LEVELS) - 1
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_LEFT))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_LEFT))
        self.assertEqual(game.menu_level_index, last_index)
        game.draw()

        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.level_index, last_index)

        # Reaching the flag on the last world wins and persists the best score.
        assert game.tilemap is not None and game.player is not None
        finish = game.tilemap.finish_rect
        assert finish is not None
        game.score = 888
        game.enemies = []
        game.time_left = 40.0
        game.player.x = finish.centerx - game.player.width / 2.0
        game.player.y = float(finish.bottom - game.player.height)
        game.player.vx = 0.0
        game.player.vy = 0.0
        game.player.on_ground = True
        game.update(1 / 60)
        self.assertIs(game.state, GameState.VICTORY)
        self.assertGreaterEqual(game.high_score, 888)
        self.assertGreaterEqual(load_high_score(self.save_path), 888)
        game.draw()

        # R on victory restarts from the menu-selected world, not world 1.
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_r))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_r))
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.level_index, last_index)
        self.assertEqual(game.score, 0)
        self.assertEqual(game.menu_level_index, last_index)

        # Game over also keeps the selected world and saved high score.
        game.lives = 1
        game.score = 250
        game.time_left = 0.001
        game.update(1 / 60)
        self.assertIs(game.state, GameState.GAME_OVER)
        self.assertGreaterEqual(game.high_score, 888)
        self.assertGreaterEqual(load_high_score(self.save_path), 888)
        game.draw()
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
        self.assertIs(game.state, GameState.MENU)
        self.assertEqual(game.menu_level_index, last_index)
        game.draw()
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.level_index, last_index)
        game.lives = 1
        game.time_left = 0.001
        game.update(1 / 60)
        self.assertIs(game.state, GameState.GAME_OVER)
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_r))
        game.handle_event(key_event(pygame.KEYUP, pygame.K_r))
        self.assertIs(game.state, GameState.PLAYING)
        self.assertEqual(game.level_index, last_index)

    def test_default_game_does_not_touch_disk(self) -> None:
        with mock.patch("main.save_high_score") as save_mock:
            game = Game(screen=self.surface, sound_enabled=False)
            game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
            game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
            game.score = 123
            game._complete_level()
            game.draw()
            save_mock.assert_not_called()


if __name__ == "__main__":
    unittest.main()
