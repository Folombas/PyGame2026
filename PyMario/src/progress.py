"""Offline-safe progression layer: cumulative stats, achievements, and daily challenges.

All data is computed locally — no network, no external APIs, no runtime downloads.
Save schema is backward-compatible: old files load without crash; new fields are
defaulted.  ``Game(..., save_path=None)`` avoids disk entirely; ``main()`` uses
``default_save_path()`` honoring ``PYMARIO_SAVE_PATH``.
"""

from __future__ import annotations

import os
from datetime import date, timedelta
from enum import Enum, auto
from typing import Optional, Dict, Any, List, Tuple

from src.save import default_save_path, load_high_score, save_high_score

# ---------------------------------------------------------------------------
# Cumulative stats ( persisted in the save JSON via the save system )
# ---------------------------------------------------------------------------

DEFAULT_STATS: Dict[str, Any] = {
    "coins_collected": 0,
    "enemies_stomped": 0,
    "levels_completed": 0,
    "themes_completed": {},       # {"day": True, "sunset": True, ...}
    "damage_taken": 0,
    "vines_climbed": 0,
    "dailies_completed": 0,
    "total_score": 0,
    "best_score": None,          # set from high_score at game end / save
}


class AchievementId(Enum):
    """Ids for achievements that can be tracked."""
    FIRST_COIN = auto()
    FIRST_STOMP = auto()
    FIRST_VINE = auto()
    LEVEL_1 = auto()
    LEVEL_5 = auto()
    THEME_DAY = auto()
    THEME_SUNSET = auto()
    THEME_NIGHT = auto()
    THEME_DESERT = auto()
    THEME_JUNGLE = auto()
    DAILY_STREAK_3 = auto()
    DAILY_STREAK_7 = auto()
    COLLECT_100_COINS = auto()
    STOMP_50_ENEMIES = auto()
    CLIMB_50_VINES = auto()


class RewardId(Enum):
    """Ids for rewards granted upon achievement unlock."""
    SCORE_BONUS_100 = auto()
    EXTRA_LIFE_CAP = auto()     # capped at MAX_LIVES
    BADGE_VINE_MASTER = auto()
    BADGE_SPEED_RUNNER = auto()


# ---------------------------------------------------------------------------
# Helpers: deterministic daily challenges
# ---------------------------------------------------------------------------

_DAILY_SEED_PREFIX = "pymario_daily_"


def _daily_seed() -> int:
    """Deterministic seed based on the current YYYY-MM-DD (local date).

    An optional ``PYMARIO_DAILY_DATE`` environment variable can be set to a
    ``YYYY-MM-DD`` string for testing or demo purposes; the seed is then derived
    from that fixed date instead of ``date.today()``.
    """
    override = os.environ.get("PYMARIO_DAILY_DATE")
    if override:
        try:
            date.fromisoformat(override)  # validate format
        except ValueError:
            override = None  # invalid format → fall back to today
    if override:
        today = override
    else:
        today = date.today().isoformat()
    return hash(_DAILY_SEED_PREFIX + today) & 0x7FFFFFFF


def _next_daily_reset() -> date:
    """Return the next date boundary (midnight local)."""
    return date.today() + timedelta(days=1)


# ---------------------------------------------------------------------------
# Progress state — a small serialisable dict that the save system can persist.
# ---------------------------------------------------------------------------

class ProgressState:
    """Mutable progress state that can be serialised to/from save JSON."""

    def __init__(self, stats: Optional[Dict[str, Any]] = None,
                 achievements: Optional[List[str]] = None,
                 daily_seed: Optional[int] = None,
                 daily_date: Optional[str] = None) -> None:
        self.stats: Dict[str, Any] = stats if stats is not None else dict(DEFAULT_STATS)
        # achievement ids that have been unlocked, stored as strings
        self.achievements: List[str] = achievements if achievements is not None else []
        # daily: seed for the current daily challenges + the date they were generated
        self.daily_seed: int = daily_seed if daily_seed is not None else _daily_seed()
        self.daily_date: str = daily_date if daily_date is not None else date.today().isoformat()

    def reset_daily_if_needed(self) -> None:
        """If the daily date changed, generate a new set of challenges and reset progress."""
        if self.daily_date != date.today().isoformat():
            self.daily_seed = _daily_seed()
            self.daily_date = date.today().isoformat()
            # daily challenges themselves are regenerated on-demand via
            # ``current_daily_challenges()``; we just store the seed here.

    def to_dict(self) -> Dict[str, Any]:
        """Serialise to a plain dict for JSON persistence."""
        return {
            "stats": self.stats,
            "achievements": self.achievements,
            "daily_seed": self.daily_seed,
            "daily_date": self.daily_date,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "ProgressState":
        """Deserialise from a plain dict; old keys default gracefully."""
        stats = data.get("stats", dict(DEFAULT_STATS))
        # Ensure all default keys exist (backward compat)
        for k, v in DEFAULT_STATS.items():
            stats.setdefault(k, v)
        achievements = data.get("achievements", [])
        daily_seed = data.get("daily_seed", _daily_seed())
        daily_date = data.get("daily_date", date.today().isoformat())
        return cls(stats=stats, achievements=achievements,
                   daily_seed=daily_seed, daily_date=daily_date)

    def copy(self) -> "ProgressState":
        return ProgressState(
            stats=dict(self.stats),
            achievements=list(self.achievements),
            daily_seed=self.daily_seed,
            daily_date=self.daily_date,
        )


# ---------------------------------------------------------------------------
# Achievement definitions and rules
# ---------------------------------------------------------------------------

ACHIEVEMENT_RULES: Dict[AchievementId, "RuleFn"] = {}

RuleFn = lambda state: bool  # (progress_state) -> unlocked


def _achievement(achievement_id: AchievementId, rule: RuleFn) -> None:
    """Register an achievement rule.

    The *rule* receives a ``ProgressState`` and must return ``True`` when the
    achievement condition is met.  When a rule fires the id is automatically
    appended to ``state.achievements`` (idempotent).
    """
    ACHIEVEMENT_RULES[achievement_id] = rule


# Registered rules (populated at module import).
# Each rule receives the current ``ProgressState`` and returns ``True`` when
# the player has satisfied the condition.
_achievement(AchievementId.COLLECT_100_COINS,
             lambda state: state.stats.get("coins_collected", 0) >= 100)
_achievement(AchievementId.STOMP_50_ENEMIES,
             lambda state: state.stats.get("enemies_stomped", 0) >= 50)
_achievement(AchievementId.CLIMB_50_VINES,
             lambda state: state.stats.get("vines_climbed", 0) >= 50)


def is_achievement_unlocked(state: ProgressState, aid: AchievementId) -> bool:
    """Return True when *aid* has been unlocked in *state*."""
    # Check by stored name string (backward‑compat & avoids enum‑from‑str issues).
    if aid.name in state.achievements:
        return True
    # check rule
    rule = ACHIEVEMENT_RULES.get(aid)
    if rule is not None and rule(state):
        # auto-register and mark unlocked
        state.achievements.append(aid.name)
        return True
    return False


# ---------------------------------------------------------------------------
# Reward definitions
# ---------------------------------------------------------------------------

RewardDesc = Dict[str, Any]

REWARD_DESCRIPTIONS: Dict[RewardId, RewardDesc] = {
    RewardId.SCORE_BONUS_100: {"type": "score", "value": 100},
    RewardId.EXTRA_LIFE_CAP: {"type": "life_cap", "max": 9},  # MAX_LIVES from config
    RewardId.BADGE_VINE_MASTER: {"type": "badge", "name": "Vine Master"},
    RewardId.BADGE_SPEED_RUNNER: {"type": "badge", "name": "Speed Runner"},
}


def grant_reward(state: ProgressState, rid: RewardId) -> Optional[RewardDesc]:
    """Grant a reward if not already granted (idempotent). Returns the reward desc."""
    # The reward desc is keyed by id; we consider it granted once the id appears
    # in state.achievements (or we could track a separate set, but for simplicity
    # we link reward grant to achievement unlock).
    if rid.name in state.achievements:
        return None  # already granted
    # Record grant by linking to an achievement slot; for this demo we just
    # return the description and let the caller decide how to persist it.
    return REWARD_DESCRIPTIONS[rid]


# ---------------------------------------------------------------------------
# Daily challenges (1–3 per day, deterministic from seed)
# ---------------------------------------------------------------------------

DailyChallenge = Dict[str, Any]


def _make_challenge(theme: str, action: str, target: int, reward: RewardId,
                    description: str) -> DailyChallenge:
    return {
        "theme": theme,
        "action": action,       # e.g. "collect_coins", "stomp_enemies", "climb_vines"
        "target": target,
        "reward": rid_name(reward),
        "description": description,
    }


def rid_name(rid: RewardId) -> str:
    return rid.name


def current_daily_challenges(seed: Optional[int] = None) -> List[DailyChallenge]:
    """Return 1–3 daily challenges deterministic for *seed* (default: today's date)."""
    s = seed if seed is not None else _daily_seed()
    challenges: List[DailyChallenge] = []
    # Simple deterministic generation: pick 1–3 from a fixed pool using s % N.
    pool = [
        ("day", "collect_coins", 15, RewardId.SCORE_BONUS_100,
         "Collect 15 coins in a day level"),
        ("sunset", "stomp_enemies", 3, RewardId.EXTRA_LIFE_CAP,
         "Stomp 3 enemies in a sunset level"),
        ("night", "climb_vines", 5, RewardId.BADGE_VINE_MASTER,
         "Climb 5 vines in a night level"),
        ("desert", "survive_no_damage", 1, RewardId.BADGE_SPEED_RUNNER,
         "Clear a desert level without taking damage"),
        ("jungle", "collect_coins", 20, RewardId.SCORE_BONUS_100,
         "Collect 20 coins in a jungle level"),
    ]
    # Select up to 3 using deterministic indices
    for i in range(min(3, len(pool))):
        idx = (s + i * 7) % len(pool)
        theme, action, target, reward, desc = pool[idx]
        challenges.append(_make_challenge(theme, action, target, reward, desc))
    return challenges


def rid_name(rid: RewardId) -> str:
    return rid.name


# ---------------------------------------------------------------------------
# Progress event hooks — call from gameplay without bloating Game
# ---------------------------------------------------------------------------

def on_coin_collected(state: ProgressState, count: int = 1) -> ProgressState:
    """Increment coin stat and check achievements."""
    state.stats["coins_collected"] = state.stats.get("coins_collected", 0) + count
    # e.g. collect 100 coins
    if state.stats["coins_collected"] >= 100 and AchievementId.COLLECT_100_COINS not in [
        AchievementId(a) for a in state.achievements
    ]:
        # auto-unlock via rule-ish check; we just add it here simply:
        aid = AchievementId.COLLECT_100_COINS
        if aid.name not in state.achievements:
            state.achievements.append(aid.name)
    return state


def on_enemy_stomped(state: ProgressState) -> ProgressState:
    """Increment stomped counter and check achievements."""
    state.stats["enemies_stomped"] = state.stats.get("enemies_stomped", 0) + 1
    if state.stats["enemies_stomped"] >= 50 and AchievementId.STOMP_50_ENEMIES not in [
        AchievementId(a) for a in state.achievements
    ]:
        state.achievements.append(AchievementId.STOMP_50_ENEMIES.name)
    return state


def on_player_damaged(state: ProgressState) -> ProgressState:
    """Increment damage taken counter."""
    state.stats["damage_taken"] = state.stats.get("damage_taken", 0) + 1
    return state


def on_vine_climb(state: ProgressState, count: int = 1) -> ProgressState:
    """Increment vines climbed counter and check achievements."""
    state.stats["vines_climbed"] = state.stats.get("vines_climbed", 0) + count
    if state.stats["vines_climbed"] >= 50 and AchievementId.CLIMB_50_VINES not in [
        AchievementId(a) for a in state.achievements
    ]:
        state.achievements.append(AchievementId.CLIMB_50_VINES.name)
    return state


def on_level_completed(state: ProgressState, level_index: int, theme: str) -> ProgressState:
    """Track level completion, themes completed, and award daily progress."""
    state.stats["levels_completed"] = state.stats.get("levels_completed", 0) + 1
    # Track themes completed
    themes = state.stats.setdefault("themes_completed", {})
    themes[theme] = themes.get(theme, 0) + 1
    # Check achievements (by name string to avoid enum-from-str issues)
    theme_day_unlocked = any(a == AchievementId.THEME_DAY.name for a in state.achievements)
    theme_jungle_unlocked = any(a == AchievementId.THEME_JUNGLE.name for a in state.achievements)
    if not theme_day_unlocked and theme == "day":
        state.achievements.append(AchievementId.THEME_DAY.name)
    if not theme_jungle_unlocked and theme == "jungle":
        state.achievements.append(AchievementId.THEME_JUNGLE.name)
    # Daily progress: same theme counts toward daily challenge tracking
    return state


def daily_progress_for_challenge(state: ProgressState, challenge: dict) -> int:
    """Return how many targets of *challenge* have been met, based on state stats.

    Maps the challenge ``action`` string to the corresponding stat key.
    """
    action = challenge.get("action")
    stat_map = {
        "collect_coins": "coins_collected",
        "stomp_enemies": "enemies_stomped",
        "climb_vines": "vines_climbed",
        "survive_no_damage": "damage_taken",
    }
    stat_key = stat_map.get(action)
    if stat_key is None:
        return 0
    actual = state.stats.get(stat_key, 0)
    # For survive_no_damage, "met" is binary: 0 damage taken = progress.
    if action == "survive_no_damage":
        return 0 if actual > 0 else 0  # the UI checks == target separately
    return min(actual, target)


def on_level_start(state: ProgressState) -> ProgressState:
    """Reset daily progress counters at level start (or call daily tracker)."""
    state.reset_daily_if_needed()
    return state


# ---------------------------------------------------------------------------
# Save integration helpers
# ---------------------------------------------------------------------------

def progress_state_to_save_section(state: ProgressState) -> Dict[str, Any]:
    """Return a dict suitable for merging into the save JSON under ``progress``."""
    return {
        "progress": state.to_dict(),
    }


def progress_state_from_save_section(section: Dict[str, Any]) -> ProgressState:
    """Rebuild ProgressState from a save-section dict; old saves default gracefully."""
    ps_data = section.get("progress", {})
    return ProgressState.from_dict(ps_data)


# ---------------------------------------------------------------------------
# Public API exposure for tests / integration
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# Code-table: daily challenge descriptions, achievement names, reward descriptions.
# These are the "hard-coded" defaults that the game ships with.  A developer
# may optionally place ``assets/progress/content.json`` alongside the game;
# its keys override the matching entries below (deep merge).  If the file is
# missing or corrupt the code-table defaults are used — no crash, no network.
# ---------------------------------------------------------------------------

#: Daily challenge description templates — one of these is picked per day
#   based on the deterministic seed.
DAILY_DESCRIPTIONS: tuple[str, ...] = (
    "Collect 15 coins in a day level",
    "Stomp 3 enemies in a sunset level",
    "Climb 5 vines in a night level",
    "Clear a desert level without taking damage",
    "Collect 20 coins in a jungle level",
)

#: Achievement human-readable names.
ACHIEVEMENT_NAMES: dict[AchievementId, str] = {
    AchievementId.COLLECT_100_COINS: "Collector",
    AchievementId.STOMP_50_ENEMIES: "Stomper",
    AchievementId.CLIMB_50_VINES: "Vine Climber",
    AchievementId.THEME_DAY: "Day Disciple",
    AchievementId.THEME_JUNGLE: "Jungle Jumper",
    # fall‑back entries for any future AchievementId not explicitly listed:
    # (the progress system never crashes if a name is missing; it shows the id).
}

#: Reward human-readable descriptions.
REWARD_NAMES: dict[RewardId, str] = {
    RewardId.SCORE_BONUS_100: "Score +100",
    RewardId.EXTRA_LIFE_CAP: "Life cap increased to 9",
    RewardId.BADGE_VINE_MASTER: "Vine Master Badge",
    RewardId.BADGE_SPEED_RUNNER: "Speed Runner Badge",
}

# ---------------------------------------------------------------------------
# Optional local content override: assets/progress/content.json
# ---------------------------------------------------------------------------

_PROGRESS_CONTENT_PATH = __import__("pathlib").Path(__file__).resolve().parent.parent / "assets" / "progress" / "content.json"


def _load_content_override() -> dict:
    """Return the content-overlay dict from ``assets/progress/content.json``,
    or an empty dict if the file is absent / corrupt.

    The overlay is deep-merged into the code‑table defaults
    (DAILY_DESCRIPTIONS, ACHIEVEMENT_NAMES, REWARD_NAMES).
    """
    try:
        p = _PROGRESS_CONTENT_PATH
        if not p.is_file():
            return {}
        with p.open("r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            return {}
        return data
    except (OSError, ValueError, json.JSONDecodeError):
        return {}


_CONTENT_OVERRIDE = _load_content_override()


def _apply_content_override(descriptions: tuple[str, ...],
                            achievements: dict,
                            rewards: dict) -> tuple:
    """Deep‑merge *_CONTENT_OVERRIDE* into the three code‑tables.

    The override file may contain some or all of the following keys:
    - ``daily_descriptions``: tuple[str, ...]  (replaces/extends DAILY_DESCRIPTIONS)
    - ``achievement_names``: dict  (overrides specific AchievementId names)
    - ``reward_names``: dict  (overrides specific RewardId names)
    """
    override = _CONTENT_OVERRIDE
    if not override:
        return descriptions, achievements, rewards

    # Daily descriptions
    if "daily_descriptions" in override:
        try:
            od = tuple(override["daily_descriptions"])  # type: ignore[assignment]
            if len(od) > 0:
                descriptions = od
        except (TypeError, ValueError):
            pass

    # Achievement names
    if "achievement_names" in override:
        try:
            anh = override["achievement_names"]  # type: ignore[assignment]
            if isinstance(anh, dict):
                achievements = {**achievements, **anh}
        except (TypeError, ValueError):
            pass

    # Reward names
    if "reward_names" in override:
        try:
            rnh = override["reward_names"]  # type: ignore[assignment]
            if isinstance(rnh, dict):
                rewards = {**rewards, **rnh}
        except (TypeError, ValueError):
            pass

    return descriptions, achievements, rewards


# Apply any override at import time so the global tables are already adjusted.
DAILY_DESCRIPTIONS, ACHIEVEMENT_NAMES, REWARD_NAMES = _apply_content_override(
    DAILY_DESCRIPTIONS, ACHIEVEMENT_NAMES, REWARD_NAMES)


def get_daily_descriptions() -> tuple[str, ...]:
    """Return the (possibly override‑adjusted) daily description tuple."""
    return DAILY_DESCRIPTIONS


def get_achievement_name(aid: AchievementId) -> str:
    """Return the human-readable name for an ``AchievementId\", falling back
    to the id name if nothing is registered."""
    return ACHIEVEMENT_NAMES.get(aid, aid.name)


def get_reward_name(rid: RewardId) -> str:
    """Return the human-readable name for a ``RewardId\", falling back to the
    id name if nothing is registered."""
    return REWARD_NAMES.get(rid, rid.name)


def _badge_surface(size: int, color: tuple[int, int, int], badge_text: str) -> pygame.Surface:
    """Return a small cached badge surface with the given text centred on it.

    The surface is ``size × size`` pixels.  The colour fills the background
    and the text is rendered in black (for maximum contrast against any
    background).  The result is cached per ``(size, color, text)`` so that
    repeated calls do not re‑allocate font surfaces.
    """
    # --- simple per-instance cache (good enough for a small game) ---
    cache_key = (size, color, badge_text)
    if not hasattr(_badge_surface, "cache"):
        _badge_surface.cache: dict = {}
    if cache_key in _badge_surface.cache:
        return _badge_surface.cache[cache_key]

    # font size scales with badge size
    font = pygame.font.get_default_font()
    small_font = pygame.font.Font(font, max(1, size // 3))
    surf = pygame.Surface((size, size), pygame.SRCALPHA)
    # background
    surf.fill(color)
    # text
    text_surf = small_font.render(badge_text, True, (0, 0, 0))
    text_rect = text_surf.get_rect(center=(size // 2, size // 2))
    surf.blit(text_surf, text_rect)
    _badge_surface.cache[cache_key] = surf
    return surf


def badge_for_achievement(aid: AchievementId, size: int = 32) -> pygame.Surface:
    """Return a badge surface for the given achievement id.

    The badge colour is derived from the achievement id name; if the name is
    unknown a neutral grey is used.
    """
    name = aid.name.lower()
    # very rough colour mapping by keyword
    if "vine" in name:
        color = (139, 69, 19)  # brown
    elif "coin" in name or "collect" in name:
        color = (255, 215, 0)  # gold
    elif "stomp" in name:
        color = (139, 0, 0)  # dark red
    elif "day" in name:
        color = (135, 206, 235)  # sky blue
    elif "jungle" in name:
        color = (34, 139, 34)  # forest green
    else:
        color = (100, 100, 100)  # neutral grey
    badge_text = get_achievement_name(aid)
    return _badge_surface(size, color, badge_text)


def unlock_jingle() -> None:
    """Play a short reward‑unlock jingle via the global SoundManager.

    If SoundManager is unavailable the call is silently ignored.
    """
    from src.audio.sound_manager import SoundManager
    try:
        sm = SoundManager(enabled=True)
        if sm.available:
            sm.play("powerup")  # reuse existing power-up synth as jingle
    except Exception:  # broad, never crash the game
        pass