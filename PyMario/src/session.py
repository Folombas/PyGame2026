"""Run statistics, high-score persistence and per-level timer state."""

from __future__ import annotations

from pathlib import Path

from config import (
    COINS_FOR_EXTRA_LIFE,
    COIN_SCORE,
    LEVEL_CLEAR_BONUS,
    MAX_LIVES,
    START_LIVES,
    TIME_BONUS_PER_SECOND,
)
from src.save import load_high_score, save_high_score
from src.world.levels import LEVELS, LevelDefinition


class GameSession:
    """Score, coins, lives, selected world and high-score persistence.

    ``Game`` exposes the individual fields as properties so existing callers
    and tests can keep reading and assigning ``game.score``/``game.lives``
    directly while the rules live in one small, independently testable object.
    """

    def __init__(self, save_path: str | Path | None = None) -> None:
        self.save_path: Path | None = (
            Path(save_path).expanduser() if save_path is not None else None
        )
        self.score: int = 0
        self.coins: int = 0
        self.lives: int = START_LIVES
        self.high_score: int = load_high_score(self.save_path)
        self._high_score_dirty: bool = False
        self.menu_level_index: int = 0

    def reset_run(self) -> None:
        """Reset score, coins and lives for a fresh run."""
        self.score = 0
        self.coins = 0
        self.lives = START_LIVES

    def add_coin(self, score_value: int = COIN_SCORE) -> bool:
        """Collect one coin and return ``True`` when it grants an extra life."""
        self.coins += 1
        self.score += score_value
        if (
            self.coins % COINS_FOR_EXTRA_LIFE == 0
            and self.lives < MAX_LIVES
        ):
            self.lives += 1
            return True
        return False

    def add_score(self, value: int) -> None:
        """Add *value* points to the current run score."""
        self.score += value

    def lose_life(self) -> int:
        """Spend one life (never below zero) and return the remaining count."""
        self.lives = max(0, self.lives - 1)
        return self.lives

    def sync_high_score(self, persist: bool = False) -> bool:
        """Track a new best score and optionally flush it to disk.

        Returns ``True`` when a pending best score was written successfully.
        """
        if self.score > self.high_score:
            self.high_score = self.score
            self._high_score_dirty = True
        if persist and self._high_score_dirty and self.save_path is not None:
            if save_high_score(self.save_path, self.high_score):
                self._high_score_dirty = False
                return True
        return False


class LevelSession:
    """Current level index, definition, countdown timer and clear bonus."""

    def __init__(self, index: int = 0) -> None:
        if not LEVELS:
            raise RuntimeError("No levels are defined")
        self.index: int = 0
        self.level: LevelDefinition = LEVELS[0]
        self.bonus: int = 0
        self.time_left: float = float(self.level.time_limit)
        self.load(index)

    def load(self, index: int) -> LevelDefinition:
        """Select and clamp *index*, resetting timer and bonus for the level."""
        if not LEVELS:
            raise RuntimeError("No levels are defined")
        self.index = max(0, min(int(index), len(LEVELS) - 1))
        self.level = LEVELS[self.index]
        self.time_left = float(self.level.time_limit)
        self.bonus = 0
        return self.level

    def tick(self, dt: float) -> bool:
        """Decrease the timer and report whether the level has timed out."""
        self.time_left = max(0.0, self.time_left - max(0.0, dt))
        return self.time_left <= 0.0

    def award_completion_bonus(self) -> int:
        """Compute and store the clear bonus plus remaining-time bonus."""
        seconds = int(max(0.0, self.time_left))
        self.bonus = seconds * TIME_BONUS_PER_SECOND
        return LEVEL_CLEAR_BONUS + self.bonus

    @property
    def is_last(self) -> bool:
        """Whether the active level is the final bundled level."""
        return self.index + 1 >= len(LEVELS)

    def next_index(self) -> int | None:
        """Return the next level index, or ``None`` after the last level."""
        next_index = self.index + 1
        if next_index >= len(LEVELS):
            return None
        return next_index
