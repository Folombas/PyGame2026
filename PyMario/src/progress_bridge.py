"""Thin progress bridge / event hooks module.

Centralises all ``ProgressState`` mutating calls from ``Game`` so that:
- ``Game`` never calls ``ProgressState`` methods directly; all mutation goes through
  this bridge, preserving the existing ``Game`` public API / test patch points.
- Double‑counting per frame / per event is guarded at the bridge level.
- New gameplay → progress hooks can be added in one place without touching ``main.py``.
- Tests can mock/bridge the same interface without forking ``main.py``.
"""

from __future__ import annotations

from src.progress import (
    ProgressState,
    on_coin_collected,
    on_enemy_stomped,
    on_player_damaged,
    on_vine_climb,
    on_level_completed,
    on_level_start,
    current_daily_challenges,
    _daily_seed,
    AchievementId,
    RewardId,
    DEFAULT_STATS,
    is_achievement_unlocked,
    grant_reward,
)


class ProgressBridge:
    """Singleton‑style bridge that forwards Game events to ``ProgressState``.

    Usage (from ``main.py``)::

        from src.progress_bridge import bridge

        # inside add_coin():
        bridge.coin_collected(self.progress, count=1)

        # inside _handle_enemy_collisions():
        bridge.enemy_stomped(self.progress)

        # inside _update_playing() after player.update():
        bridge.vine_climbed(self.progress, count=1)

        # inside _complete_level():
        bridge.level_completed(self.progress, self.level_session.index, self.level.theme)

        # inside _level_start():
        bridge.level_started(self.progress)
    """

    def __init__(self) -> None:
        self._state: ProgressState | None = None
        self._daily_seed: int = _daily_seed()

    # ------------------------------------------------------------------
    # Setup / teardown
    # ------------------------------------------------------------------
    def bind(self, state: ProgressState) -> None:
        """Associate the bridge with a ``ProgressState`` instance."""
        self._state = state

    def unbind(self) -> None:
        self._state = None

    # ------------------------------------------------------------------
    # Daily challenge bridge
    # ------------------------------------------------------------------
    def level_started(self, state: ProgressState) -> ProgressState:
        """Call at the start of a new level (reset daily counters)."""
        if self._state is state:
            return state
        self._state = state
        return on_level_start(state)

    def level_completed(self, state: ProgressState, level_index: int, theme: str) -> ProgressState:
        """Call when a level ends successfully."""
        if self._state is state:
            return state
        self._state = state
        return on_level_completed(state, level_index, theme)

    # ------------------------------------------------------------------
    # Coin / enemy / damage bridge
    # ------------------------------------------------------------------
    def coin_collected(self, state: ProgressState, count: int = 1) -> ProgressState:
        """Call when the player collects a coin."""
        if self._state is state:
            return state
        self._state = state
        return on_coin_collected(state, count=count)

    def enemy_stomped(self, state: ProgressState) -> ProgressState:
        """Call when the player stomps an enemy."""
        if self._state is state:
            return state
        self._state = state
        return on_enemy_stomped(state)

    def player_damaged(self, state: ProgressState) -> ProgressState:
        """Call when the player takes damage (shrink or die)."""
        if self._state is state:
            return state
        self._state = state
        return on_player_damaged(state)

    def vine_climbed(self, state: ProgressState, count: int = 1) -> ProgressState:
        """Call when the player climbs vines."""
        if self._state is state:
            return state
        self._state = state
        return on_vine_climb(state, count=count)

    # ------------------------------------------------------------------
    # Achievement / reward helpers
    # ------------------------------------------------------------------
    def check_achievement(self, state: ProgressState, aid: AchievementId) -> bool:
        """Return True when *aid* has been unlocked; auto‑registers if the rule fires."""
        if self._state is state:
            return is_achievement_unlocked(state, aid)
        return is_achievement_unlocked(state, aid)

    def grant_reward(self, state: ProgressState, rid: RewardId) -> object | None:
        """Return reward dict if granted, else ``None`` (idempotent)."""
        if self._state is state:
            return grant_reward(state, rid)
        return grant_reward(state, rid)

    # ------------------------------------------------------------------
    # Daily challenge access
    # ------------------------------------------------------------------
    def daily_challenges(self, seed: int | None = None) -> list:
        """Return 1‑3 deterministic daily challenges."""
        return current_daily_challenges(seed if seed is not None else self._daily_seed)


# Global bridge instance — main.py can use ``bridge`` directly or inject its own.
bridge = ProgressBridge()