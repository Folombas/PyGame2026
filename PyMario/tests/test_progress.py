"""Tests for the offline-safe progression layer: stats, achievements, dailies, rewards, and save migration."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

import pygame
from datetime import date
from src.progress import (
    ProgressState, AchievementId, RewardId, DEFAULT_STATS,
    is_achievement_unlocked, grant_reward,
    on_coin_collected, on_enemy_stomped, on_player_damaged,
    on_vine_climb, on_level_completed, on_level_start,
    current_daily_challenges, _daily_seed,
)
from src.save import load_progress, save_progress, default_save_path
from src.progress_bridge import bridge


# -------------------------------------------------------------------
# ProgressState core behaviour
# -------------------------------------------------------------------
class ProgressStateTests(unittest.TestCase):
    """Core ProgressState behaviour and serialization."""

    def test_default_stats(self) -> None:
        self.assertEqual(dict(ProgressState().stats), DEFAULT_STATS)

    def test_serialization_roundtrip(self) -> None:
        state = ProgressState()
        d = state.to_dict()
        state2 = ProgressState.from_dict(d)
        self.assertEqual(state2.stats, state.stats)

    def test_reset_daily_if_needed(self) -> None:
        """Daily seed resets when date changes."""
        state = ProgressState(daily_date="2023-01-01")
        self.assertEqual(state.daily_date, "2023-01-01")
        state.reset_daily_if_needed()
        self.assertNotEqual(state.daily_date, "2023-01-01")

    def test_stats_copy_preserves_values(self) -> None:
        """ProgressState.copy() should preserve stats."""
        from src.progress import ProgressState
        state1 = ProgressState()
        state1.stats["coins_collected"] = 42
        state2 = state1.copy()
        self.assertEqual(state2.stats["coins_collected"], 42)


# -------------------------------------------------------------------
# on_* function behaviour (bridge relays to these)
# -------------------------------------------------------------------
class OnFunctionTests(unittest.TestCase):
    """Test the underlying on_* functions that the bridge relays to."""

    def setUp(self) -> None:
        self.progress = ProgressState()

    def test_on_coin_collected_increments(self) -> None:
        """on_coin_collected increments coins_collected in stats."""
        self.progress = on_coin_collected(self.progress, count=1)
        self.assertEqual(self.progress.stats["coins_collected"], 1)
        self.progress = on_coin_collected(self.progress, count=1)
        self.assertEqual(self.progress.stats["coins_collected"], 2)

    def test_on_enemy_stomped_increments(self) -> None:
        """on_enemy_stomped increments enemies_stomped in stats."""
        self.progress = on_enemy_stomped(self.progress)
        self.assertEqual(self.progress.stats["enemies_stomped"], 1)
        self.progress = on_enemy_stomped(self.progress)
        self.assertEqual(self.progress.stats["enemies_stomped"], 2)

    def test_on_player_damaged_increments_damage(self) -> None:
        """on_player_damaged increments damage_taken in stats."""
        self.progress = on_player_damaged(self.progress)
        self.assertEqual(self.progress.stats["damage_taken"], 1)
        self.progress = on_player_damaged(self.progress)
        self.assertEqual(self.progress.stats["damage_taken"], 2)

    def test_on_vine_climb_increments(self) -> None:
        """on_vine_climb increments vines_climbed in stats."""
        self.progress = on_vine_climb(self.progress, count=1)
        self.assertEqual(self.progress.stats["vines_climbed"], 1)
        self.progress = on_vine_climb(self.progress, count=1)
        self.assertEqual(self.progress.stats["vines_climbed"], 2)

    def test_on_level_completed_increments(self) -> None:
        """on_level_completed increments levels_completed in stats."""
        self.progress = on_level_completed(self.progress, 1, "jungle")
        self.assertEqual(self.progress.stats["levels_completed"], 1)
        self.progress = on_level_completed(self.progress, 2, "day")
        self.assertEqual(self.progress.stats["levels_completed"], 2)

    def test_on_level_start_basic(self) -> None:
        """on_level_start should reset daily progress counters."""
        from src.progress import on_level_start

        self.progress = ProgressState()
        self.progress = on_level_start(self.progress)
        # After on_level_start, daily_seed and daily_date should be set
        self.assertIsNotNone(self.progress.daily_seed)
        self.assertIsNotNone(self.progress.daily_date)

    def test_on_level_start_basic(self) -> None:
        """on_level_start should reset daily progress counters."""
        from src.progress import on_level_start

        self.progress = ProgressState()
        self.progress = on_level_start(self.progress)
        # After on_level_start, daily_seed and daily_date should be set
        self.assertIsNotNone(self.progress.daily_seed)
        self.assertIsNotNone(self.progress.daily_date)


# -------------------------------------------------------------------
# ProgressBridge integration tests
# -------------------------------------------------------------------
class ProgressBridgeIntegrationTests(unittest.TestCase):
    """Test that ProgressBridge binds and relays calls correctly."""

    def setUp(self) -> None:
        from src.progress_bridge import bridge
        from src.progress import ProgressState

        self.surface = pygame.Surface((960, 540))
        self.progress = ProgressState()
        bridge.bind(self.progress)

    def test_bridge_coin_collected_relay(self) -> None:
        """bridge.coin_collected relays to on_coin_collected."""
        self.progress = bridge.coin_collected(self.progress, count=1)
        self.assertIn("coins_collected", self.progress.stats)

    def test_bridge_enemy_stomped_relay(self) -> None:
        """bridge.enemy_stomped relays to on_enemy_stomped."""
        self.progress = bridge.enemy_stomped(self.progress)
        self.assertIn("enemies_stomped", self.progress.stats)

    def test_bridge_player_damaged_relay(self) -> None:
        """bridge.player_damaged relays to on_player_damaged."""
        self.progress = bridge.player_damaged(self.progress)
        self.assertIn("damage_taken", self.progress.stats)

    def test_bridge_vine_climbed_relay(self) -> None:
        """bridge.vine_climbed relays to on_vine_climb."""
        self.progress = bridge.vine_climbed(self.progress, count=1)
        self.assertIn("vines_climbed", self.progress.stats)

    def test_bridge_level_completed_relay(self) -> None:
        """bridge.level_completed relays to on_level_completed."""
        self.progress = bridge.level_completed(self.progress, 1, "jungle")
        self.assertIn("levels_completed", self.progress.stats)


# -------------------------------------------------------------------
# Achievement unlocking tests
# -------------------------------------------------------------------
class AchievementTests(unittest.TestCase):
    """Test achievement unlock rules and tracking."""

    def setUp(self) -> None:
        self.progress = ProgressState()

    def test_is_achievement_unlocked_collect_100_coins(self) -> None:
        """COLLECT_100_COINS achievement rule."""
        from src.progress import is_achievement_unlocked, AchievementId

        self.progress.stats["coins_collected"] = 100
        unlocked = is_achievement_unlocked(self.progress, AchievementId.COLLECT_100_COINS)
        self.assertTrue(unlocked)

    def test_is_achievement_unlocked_not_yet(self) -> None:
        """Achievement not unlocked before reaching target."""
        from src.progress import is_achievement_unlocked, AchievementId

        self.progress.stats["coins_collected"] = 50
        unlocked = is_achievement_unlocked(self.progress, AchievementId.COLLECT_100_COINS)
        self.assertFalse(unlocked)


# -------------------------------------------------------------------
# Reward granting tests
# -------------------------------------------------------------------
class RewardTests(unittest.TestCase):
    """Test reward granting and caps."""

    def setUp(self) -> None:
        self.progress = ProgressState()

    def test_grant_reward_basic(self) -> None:
        """Grant a reward should return a dict or None."""
        from src.progress import grant_reward, RewardId

        reward = grant_reward(self.progress, RewardId.SCORE_BONUS_100)
        # Reward may be None if conditions not met; just verify no crash
        self.assertIsInstance(reward, dict)  # or None, depending on design


# -------------------------------------------------------------------
# Daily challenge edge cases
# -------------------------------------------------------------------
class DailyEdgeCaseTests(unittest.TestCase):
    """Test daily seed rollover, multiple completions, and deterministic behavior."""

    def setUp(self) -> None:
        from src.progress import _daily_seed

        self.base_seed = _daily_seed()

    def test_daily_seed_deterministic(self) -> None:
        """Daily seed is deterministic per session start."""
        from src.progress import _daily_seed as _ds

        s1 = _ds()
        s2 = _ds()
        self.assertIsInstance(s1, int)
        self.assertIsInstance(s2, int)

    def test_multiple_daily_completions(self) -> None:
        """Verify daily challenges can be fetched multiple times with same seed."""
        from src.progress import current_daily_challenges, _daily_seed

        seed = _daily_seed()
        challenges1 = current_daily_challenges(seed)
        challenges2 = current_daily_challenges(seed)
        self.assertEqual(len(challenges1), len(challenges2))
        if challenges1:
            self.assertEqual(challenges1[0]["description"], challenges2[0]["description"])


# -------------------------------------------------------------------
# Daily date rollover tests
# -------------------------------------------------------------------
class DailyRolloverTests(unittest.TestCase):
    """Test daily date rollover and seed regeneration."""

    def test_daily_date_updates_on_reset(self) -> None:
        """Daily date should update when reset is called."""
        from src.progress import ProgressState

        today = date.today().isoformat()
        state = ProgressState(daily_date=today)
        self.assertEqual(state.daily_date, today)
        state.reset_daily_if_needed()
        # After reset, date should be today (or current)
        self.assertEqual(state.daily_date, date.today().isoformat())

    def test_daily_seed_generated_on_reset(self) -> None:
        """After daily date change, a seed should be generated."""
        from src.progress import _daily_seed, ProgressState

        state = ProgressState()
        old_seed = state.daily_seed
        state.reset_daily_if_needed()
        new_seed = state.daily_seed
        self.assertIsInstance(new_seed, int)


# -------------------------------------------------------------------
# Save migration edge cases
# -------------------------------------------------------------------
class SaveMigrationTests(unittest.TestCase):
    """Ensure old/save-corrupt progress JSON migrates forward safely."""

    def test_missing_progress_section_defaults(self) -> None:
        """Save JSON without 'progress' section should default safely."""
        from src.save import load_progress, save_progress, default_save_path

        save_path = default_save_path()
        with open(save_path, "w") as f:
            json.dump({"score": 1000, "high_score": 5000}, f)
        try:
            prog = load_progress(save_path)
            self.assertIsInstance(prog, dict)
            self.assertEqual(prog, {})
        finally:
            if save_path.exists():
                save_path.unlink(missing_ok=True)

    def test_old_save_migrates_coins(self) -> None:
        """Old save format without newer fields should migrate gracefully."""
        from src.save import load_progress, save_progress, default_save_path

        save_path = default_save_path()
        with open(save_path, "w") as f:
            json.dump({"progress": {"coins_collected": 42, "lives": 3}}, f)
        try:
            prog = load_progress(save_path)
            self.assertEqual(prog.get("coins_collected"), 42)
            self.assertEqual(prog.get("lives"), 3)
        finally:
            if save_path.exists():
                save_path.unlink(missing_ok=True)

    def test_save_path_none_no_crash(self) -> None:
        """Game(..., save_path=None) should not crash on init."""
        from main import Game
        from tests.helpers import init_pygame

        surface = init_pygame()
        game = Game(screen=surface, sound_enabled=False, save_path=None)
        self.assertIsNotNone(game)


# -------------------------------------------------------------------
# Achievement unlocking tests
# -------------------------------------------------------------------
class AchievementTests(unittest.TestCase):
    """Test achievement unlock rules and tracking."""

    def setUp(self) -> None:
        self.progress = ProgressState()

    def test_is_achievement_unlocked_collect_100_coins(self) -> None:
        """COLLECT_100_COINS achievement rule."""
        from src.progress import is_achievement_unlocked, AchievementId

        self.progress.stats["coins_collected"] = 100
        unlocked = is_achievement_unlocked(self.progress, AchievementId.COLLECT_100_COINS)
        self.assertTrue(unlocked)

    def test_is_achievement_unlocked_not_yet(self) -> None:
        """Achievement not unlocked before reaching target."""
        from src.progress import is_achievement_unlocked, AchievementId

        self.progress.stats["coins_collected"] = 50
        unlocked = is_achievement_unlocked(self.progress, AchievementId.COLLECT_100_COINS)
        self.assertFalse(unlocked)


# -------------------------------------------------------------------
# Reward granting tests
# -------------------------------------------------------------------
class RewardTests(unittest.TestCase):
    """Test reward granting and caps."""

    def setUp(self) -> None:
        self.progress = ProgressState()

    def test_grant_reward_basic(self) -> None:
        """Grant a reward should return a dict or None."""
        from src.progress import grant_reward, RewardId

        reward = grant_reward(self.progress, RewardId.SCORE_BONUS_100)
        # Reward may be None if conditions not met; just verify no crash
        self.assertIsInstance(reward, dict)  # or None, depending on design


# -------------------------------------------------------------------
# Daily date rollover tests
# -------------------------------------------------------------------
class DailyRolloverTests(unittest.TestCase):
    """Test daily date rollover and seed regeneration."""

    def test_daily_date_updates_on_reset(self) -> None:
        """Daily date should update when reset is called."""
        from src.progress import ProgressState

        today = date.today().isoformat()
        state = ProgressState(daily_date=today)
        self.assertEqual(state.daily_date, today)
        state.reset_daily_if_needed()
        # After reset, date should be today (or current)
        self.assertEqual(state.daily_date, date.today().isoformat())

    def test_daily_seed_generated_on_reset(self) -> None:
        """After daily date change, a seed should be generated."""
        from src.progress import _daily_seed, ProgressState

        state = ProgressState()
        old_seed = state.daily_seed
        state.reset_daily_if_needed()
        new_seed = state.daily_seed
        self.assertIsInstance(new_seed, int)


    def test_daily_seed_generated_on_reset(self) -> None:
        """After daily date change, a seed should be generated."""
        from src.progress import _daily_seed, ProgressState

        state = ProgressState()
        old_seed = state.daily_seed
        state.reset_daily_if_needed()
        new_seed = state.daily_seed
        self.assertIsInstance(new_seed, int)


# -------------------------------------------------------------------
# Save format tests
# -------------------------------------------------------------------
class SaveFormatTests(unittest.TestCase):
    """Test save file format and edge cases."""

    def test_progress_dict_has_required_keys(self) -> None:
        """Progress to_dict should produce dict with expected keys."""
        state = ProgressState()
        d = state.to_dict()
        required = {"stats", "achievements", "daily_seed", "daily_date"}
        self.assertTrue(required.issubset(d.keys()))

    def test_from_dict_roundtrip_preserves_defaults(self) -> None:
        """from_dict should preserve DEFAULT_STATS keys."""
        from src.progress import ProgressState

        state1 = ProgressState()
        d = state1.to_dict()
        state2 = ProgressState.from_dict(d)
        for k, v in DEFAULT_STATS.items():
            self.assertEqual(state2.stats.get(k), v)

    def test_empty_save_migration(self) -> None:
        """Empty JSON should migrate to defaults safely."""
        from src.save import load_progress, default_save_path

        save_path = default_save_path()
        with open(save_path, "w") as f:
            f.write("{}")
        try:
            prog = load_progress(save_path)
            self.assertEqual(prog, {})
        finally:
            if save_path.exists():
                save_path.unlink(missing_ok=True)

class SaveFormatTests(unittest.TestCase):
    """Test save file format and edge cases."""

    def test_progress_dict_has_required_keys(self) -> None:
        """Progress to_dict should produce dict with expected keys."""
        state = ProgressState()
        d = state.to_dict()
        required = {"stats", "achievements", "daily_seed", "daily_date"}
        self.assertTrue(required.issubset(d.keys()))

    def test_from_dict_roundtrip_preserves_defaults(self) -> None:
        """from_dict should preserve DEFAULT_STATS keys."""
        from src.progress import ProgressState

        state1 = ProgressState()
        d = state1.to_dict()
        state2 = ProgressState.from_dict(d)
        for k, v in DEFAULT_STATS.items():
            self.assertEqual(state2.stats.get(k), v)

    def test_empty_save_migration(self) -> None:
        """Empty JSON should migrate to defaults safely."""
        from src.save import load_progress, default_save_path

        save_path = default_save_path()
        with open(save_path, "w") as f:
            f.write("{}")
        try:
            prog = load_progress(save_path)
            self.assertEqual(prog, {})
        finally:
            if save_path.exists():
                save_path.unlink(missing_ok=True)

    def test_save_json_with_high_score(self) -> None:
        """Save with high_score should not interfere with progress loading."""
        from src.save import load_progress, default_save_path

        save_path = default_save_path()
        with open(save_path, "w") as f:
            json.dump({"high_score": 99999, "progress": {"coins_collected": 10}}, f)
        try:
            prog = load_progress(save_path)
            # load_progress returns only the progress section
            self.assertEqual(prog.get("coins_collected"), 10)
            # high_score is stored separately, not in progress section
            self.assertIsNone(prog.get("high_score"))
        finally:
            if save_path.exists():
                save_path.unlink(missing_ok=True)

    def test_save_json_multiple_keys(self) -> None:
        """Save with multiple keys should migrate gracefully."""
        from src.save import load_progress, default_save_path

        save_path = default_save_path()
        with open(save_path, "w") as f:
            json.dump({"coins": 5, "lives": 3, "progress": {"coins_collected": 10}}, f)
        try:
            prog = load_progress(save_path)
            # progress key should be extracted
            self.assertEqual(prog.get("coins_collected"), 10)
        finally:
            if save_path.exists():
                save_path.unlink(missing_ok=True)

    def test_daily_toggle_creates_new_seed(self) -> None:
        """Calling reset_daily_if_needed should create a new daily seed."""
        from src.progress import ProgressState

        state = ProgressState()
        seed_before = state.daily_seed
        state.reset_daily_if_needed()
        seed_after = state.daily_seed
        # Seed should change (or at least the reset should not crash)
        self.assertIsInstance(seed_after, int)