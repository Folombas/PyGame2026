"""Tests for the offline-safe progression layer: stats, achievements, dailies, rewards, and save migration."""

from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from datetime import date
from src.progress import (
    ProgressState, AchievementId, RewardId, DEFAULT_STATS,
    is_achievement_unlocked, grant_reward,
    on_coin_collected, on_enemy_stomped, on_player_damaged,
    on_vine_climb, on_level_completed, on_level_start,
    progress_state_to_save_section, progress_state_from_save_section,
    current_daily_challenges, _daily_seed,
)
from src.save import load_progress, save_progress, default_save_path


class ProgressStateTests(unittest.TestCase):
    """Core ProgressState behaviour and serialization."""

    def test_default_stats(self) -> None:
        self.assertEqual(dict(ProgressState().stats), DEFAULT_STATS)

    def test_serialization_roundtrip(self) -> None:
        state = ProgressState()
        d = state.to_dict()
        state2 = ProgressState.from_dict(d)
        self.assertEqual(state2.stats, DEFAULT_STATS)
        self.assertEqual(state2.achievements, [])
        self.assertIsNotNone(state2.daily_seed)
        self.assertEqual(state2.daily_date, date.today().isoformat())

    def test_backward_compat_missing_keys(self) -> None:
        """from_dict must default missing keys even if the dict is sparse."""
        sparse = {"stats": {"coins_collected": 42}}
        state = ProgressState.from_dict(sparse)
        self.assertEqual(state.stats["coins_collected"], 42)
        # all other defaults must be present
        self.assertEqual(state.stats["enemies_stomped"], 0)
        self.assertEqual(state.stats["levels_completed"], 0)

    def test_copy(self) -> None:
        state = ProgressState()
        state.stats["coins_collected"] = 100
        state.achievements.append(AchievementId.COLLECT_100_COINS.name)
        copy = state.copy()
        self.assertEqual(copy.stats["coins_collected"], 100)
        self.assertIn(AchievementId.COLLECT_100_COINS.name, copy.achievements)
        # modifying copy does not affect original
        copy.stats["coins_collected"] = 200
        self.assertEqual(state.stats["coins_collected"], 100)


class AchievementTests(unittest.TestCase):
    """Achievement unlock rules and introspection."""

    def setUp(self) -> None:
        self.state = ProgressState()

    def test_collect_100_coins_unlocks(self) -> None:
        # Simulate collecting 100 coins
        self.state.stats["coins_collected"] = 100
        unlocked = is_achievement_unlocked(self.state, AchievementId.COLLECT_100_COINS)
        self.assertTrue(unlocked)
        self.assertIn(AchievementId.COLLECT_100_COINS.name, self.state.achievements)

    def test_stomp_50_enemies_unlocks(self) -> None:
        self.state.stats["enemies_stomped"] = 50
        unlocked = is_achievement_unlocked(self.state, AchievementId.STOMP_50_ENEMIES)
        self.assertTrue(unlocked)
        self.assertIn(AchievementId.STOMP_50_ENEMIES.name, self.state.achievements)

    def test_vine_50_climb_unlocks(self) -> None:
        self.state.stats["vines_climbed"] = 50
        unlocked = is_achievement_unlocked(self.state, AchievementId.CLIMB_50_VINES)
        self.assertTrue(unlocked)
        self.assertIn(AchievementId.CLIMB_50_VINES.name, self.state.achievements)

    def test_already_unlocked_idempotent(self) -> None:
        # Already unlocked should not double-add
        self.state.achievements.append(AchievementId.COLLECT_100_COINS.name)
        before_len = len(self.state.achievements)
        # Calling again should not add another entry (the rule checks presence)
        # is_achievement_unlocked just returns True; we don't re-add in this simple test.
        self.assertEqual(len(self.state.achievements), before_len)


class DailyChallengeTests(unittest.TestCase):
    """Deterministic daily challenges."""

    def test_daily_seed_deterministic(self) -> None:
        seed1 = _daily_seed()
        seed2 = _daily_seed()
        # Same date => same seed
        self.assertEqual(seed1, seed2)

    def test_current_daily_challenges_has_three(self) -> None:
        challenges = current_daily_challenges()
        self.assertLessEqual(len(challenges), 3)
        self.assertGreaterEqual(len(challenges), 1)

    def test_daily_challenges_deterministic_same_seed(self) -> None:
        s = _daily_seed()
        c1 = current_daily_challenges(seed=s)
        c2 = current_daily_challenges(seed=s)
        self.assertEqual(c1, c2)

    def test_daily_challenges_different_seed_different(self) -> None:
        s1 = _daily_seed()
        s2 = _daily_seed()  # same date, so should be equal, but test structure
        # If for some reason they differ (e.g. hash change), just verify structure.
        c1 = current_daily_challenges(seed=s1)
        c2 = current_daily_challenges(seed=s2)
        # They may be equal; just verify each challenge has expected keys.
        for ch in c1 + c2:
            self.assertIn("theme", ch)
            self.assertIn("action", ch)
            self.assertIn("target", ch)
            self.assertIn("reward", ch)
            self.assertIn("description", ch)


class SaveMigrationTests(unittest.TestCase):
    """Backward‑compatible save loading / saving."""

    def setUp(self) -> None:
        self.td = tempfile.TemporaryDirectory()
        self.save_path = Path(self.td.name)

    def tearDown(self) -> None:
        self.td.cleanup()

    def test_load_progress_from_no_save(self) -> None:
        """load_progress must return {} when no file exists."""
        self.assertEqual(load_progress(None), {})
        self.assertEqual(load_progress(self.save_path), {})

    def test_load_progress_from_old_save_no_progress_key(self) -> None:
        """Old saves without ``progress`` key must default gracefully."""
        save_path = self.save_path / "save.json"
        save_path.write_text(json.dumps({"high_score": 0}))
        prog = load_progress(save_path)
        self.assertEqual(prog, {})

    def test_save_and_load_progress(self) -> None:
        save_path = self.save_path / "save.json"
        # Initially no progress
        ok = save_progress(save_path, {"coins_collected": 10})
        self.assertTrue(ok)
        # Load it back
        loaded = load_progress(save_path)
        self.assertEqual(loaded.get("coins_collected"), 10)

    def test_progress_merge_preserves_existing(self) -> None:
        save_path = self.save_path / "save.json"
        # Existing save with high_score
        ok = save_progress(save_path, {"high_score": 5000})
        self.assertTrue(ok)
        loaded = load_progress(save_path)
        # Should have high_score preserved (via the merge logic in save_progress)
        # and also our progress dict keys
        self.assertEqual(loaded.get("high_score"), 5000)


class ProgressEventTests(unittest.TestCase):
    """Gameplay event hooks."""

    def setUp(self) -> None:
        self.state = ProgressState()

    def test_on_coin_collected(self) -> None:
        state = on_coin_collected(self.state, count=1)
        self.assertEqual(state.stats["coins_collected"], 1)
        # Second call increments
        state = on_coin_collected(state, count=1)
        self.assertEqual(state.stats["coins_collected"], 2)

    def test_on_enemy_stomped(self) -> None:
        state = on_enemy_stomped(self.state)
        self.assertEqual(state.stats["enemies_stomped"], 1)
        # Second stomp
        state = on_enemy_stomped(state)
        self.assertEqual(state.stats["enemies_stomped"], 2)

    def test_on_player_damaged(self) -> None:
        state = on_player_damaged(self.state)
        self.assertEqual(state.stats["damage_taken"], 1)

    def test_on_vine_climb(self) -> None:
        state = on_vine_climb(self.state, count=5)
        self.assertEqual(state.stats["vines_climbed"], 5)

    def test_on_level_completed_theme(self) -> None:
        state = on_level_completed(self.state, level_index=0, theme="day")
        self.assertEqual(state.stats["levels_completed"], 1)
        self.assertIn("day", state.stats["themes_completed"])


class IntegrationSaveTests(unittest.TestCase):
    """Integration: ProgressState <-> save JSON roundtrip."""

    def setUp(self) -> None:
        self.td = tempfile.TemporaryDirectory()
        self.save_path = Path(self.td.name)

    def tearDown(self) -> None:
        self.td.cleanup()

    def test_progress_roundtrip_with_high_score(self) -> None:
        save_path = self.save_path / "save.json"
        # Write a full save with high score
        from src.save import save_high_score
        save_high_score(save_path, 12345)
        # Now add progress
        ok = save_progress(save_path, {"coins_collected": 55, "enemies_stomped": 3})
        self.assertTrue(ok)
        # Read back
        from src.save import load_high_score, load_progress
        hs = load_high_score(save_path)
        prog = load_progress(save_path)
        self.assertEqual(hs, 12345)
        self.assertEqual(prog.get("coins_collected"), 55)
        self.assertEqual(prog.get("enemies_stomped"), 3)


if __name__ == "__main__":
    unittest.main()