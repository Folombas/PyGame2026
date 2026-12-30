"""Tests for the fixed-timestep accumulator and the main run loop."""

from __future__ import annotations

import unittest
from unittest import mock

import pygame

from config import FIXED_DT, FPS, MAX_FRAME_TIME, MAX_STEPS_PER_FRAME, WINDOW_HEIGHT, WINDOW_WIDTH
from main import Game
from src.ui.menus import GameState
from tests.helpers import init_pygame, key_event


class _FakeClock:
    """Deterministic replacement for pygame.time.Clock inside Game.run()."""

    def __init__(self, frame_ms: int) -> None:
        self.frame_ms = frame_ms
        self.ticks = 0

    def tick(self, fps: int = 0) -> int:
        self.ticks += 1
        return self.frame_ms


class FixedStepTests(unittest.TestCase):
    """Accumulator correctness, pause handling and run-loop integration."""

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

    def test_accumulates_fractional_frames_into_whole_steps(self) -> None:
        game = self.game
        with mock.patch.object(game, "update", wraps=game.update) as update:
            self.assertEqual(game.advance(FIXED_DT * 0.5), 0)
            self.assertEqual(update.call_count, 0)
            self.assertEqual(game.advance(FIXED_DT * 0.5), 1)
            self.assertEqual(update.call_count, 1)
            args, kwargs = update.call_args
            self.assertEqual(args, (FIXED_DT,))
            self.assertFalse(kwargs)
            self.assertEqual(game.advance(FIXED_DT * 3.25), 3)
            self.assertEqual(update.call_count, 4)
            self.assertAlmostEqual(game.accumulator, FIXED_DT * 0.25, places=9)
            # Non-positive frame times do nothing and never go backwards.
            self.assertEqual(game.advance(0.0), 0)
            self.assertEqual(game.advance(-5.0), 0)
            self.assertAlmostEqual(game.accumulator, FIXED_DT * 0.25, places=9)

    def test_long_hitch_is_clamped_and_backlog_is_dropped(self) -> None:
        game = self.game
        with mock.patch.object(game, "update", wraps=game.update) as update:
            steps = game.advance(10.0)
        self.assertEqual(steps, MAX_STEPS_PER_FRAME)
        self.assertEqual(update.call_count, MAX_STEPS_PER_FRAME)
        self.assertLess(game.accumulator, FIXED_DT)
        self.assertGreaterEqual(game.accumulator, 0.0)
        # After clamping, the simulation never advanced more than MAX_FRAME_TIME.
        expected_max = int(MAX_FRAME_TIME / FIXED_DT)
        self.assertLessEqual(update.call_count, expected_max)

    def test_pause_freezes_gameplay_but_animates_overlay(self) -> None:
        game = self._start()
        assert game.player is not None
        game.handle_event(key_event(pygame.KEYDOWN, pygame.K_p))
        self.assertIs(game.state, GameState.PAUSED)
        time_left = game.time_left
        player_x = game.player.x
        state_timer = game.state_timer
        steps = 0
        for _ in range(10):
            steps += game.advance(FIXED_DT)
        self.assertEqual(steps, 10)
        self.assertEqual(game.time_left, time_left)
        self.assertEqual(game.player.x, player_x)
        self.assertAlmostEqual(game.state_timer, state_timer + 10 * FIXED_DT)

    def test_fixed_step_movement_is_independent_of_render_rate(self) -> None:
        # Two simulations with the same total simulated time but different
        # render frame pacing must end in exactly the same player position.
        def run_with_frames(frame_sizes: list[float]) -> tuple[float, float]:
            game = Game(screen=self.surface, sound_enabled=False)
            game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RETURN))
            game.handle_event(key_event(pygame.KEYUP, pygame.K_RETURN))
            game.handle_event(key_event(pygame.KEYDOWN, pygame.K_RIGHT))
            for frame_dt in frame_sizes:
                game.advance(frame_dt)
            assert game.player is not None
            return game.player.x, game.player.y

        sixty_hz = [FIXED_DT] * 60
        thirty_hz = [FIXED_DT * 2] * 30
        a = run_with_frames(sixty_hz)
        b = run_with_frames(thirty_hz)
        self.assertAlmostEqual(a[0], b[0], places=6)
        self.assertAlmostEqual(a[1], b[1], places=6)
        self.assertGreater(a[0], 114.0)

    def test_run_loop_steps_fixed_and_exits_on_quit(self) -> None:
        game = self._start()
        frame_ms = 20  # 50 Hz render -> 1.2 fixed steps per rendered frame
        game.clock = _FakeClock(frame_ms)
        frames_before_quit = 30
        event_calls = {"count": 0}

        def fake_events() -> list[pygame.event.Event]:
            event_calls["count"] += 1
            if event_calls["count"] > frames_before_quit:
                return [pygame.event.Event(pygame.QUIT)]
            return []

        with mock.patch.object(game, "update", wraps=game.update) as update, \
                mock.patch.object(game, "draw", wraps=game.draw) as draw, \
                mock.patch.object(game.sound, "stop_all") as stop_all, \
                mock.patch("main.pygame.event.get", side_effect=fake_events), \
                mock.patch("main.pygame.display.flip") as flip, \
                mock.patch("main.pygame.quit") as quit_mock:
            game.run()

        self.assertFalse(game.running)
        expected_sim_time = frames_before_quit * frame_ms / 1000.0
        expected_steps = int(round(expected_sim_time * FPS))
        self.assertEqual(update.call_count, expected_steps)
        self.assertEqual(draw.call_count, frames_before_quit)
        self.assertEqual(flip.call_count, frames_before_quit)
        self.assertEqual(game.clock.ticks, frames_before_quit + 1)
        stop_all.assert_called_once_with()
        quit_mock.assert_called_once_with()


if __name__ == "__main__":
    unittest.main()
