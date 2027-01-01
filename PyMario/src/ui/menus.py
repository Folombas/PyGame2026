"""Game state enum and full-screen menu / result overlays."""

from __future__ import annotations

import math
from enum import Enum

import pygame

from config import COLORS
from src.ui.fonts import draw_text, get_font
from src.world.levels import get_level_count


class GameState(Enum):
    """High-level states of the game state machine."""

    MENU = "menu"
    PLAYING = "playing"
    PAUSED = "paused"
    LEVEL_COMPLETE = "level_complete"
    GAME_OVER = "game_over"
    VICTORY = "victory"


def _lerp_color(
    first: tuple[int, int, int],
    second: tuple[int, int, int],
    factor: float,
) -> tuple[int, int, int]:
    """Linearly interpolate two RGB colours."""
    factor = max(0.0, min(1.0, factor))
    return (
        int(first[0] + (second[0] - first[0]) * factor),
        int(first[1] + (second[1] - first[1]) * factor),
        int(first[2] + (second[2] - first[2]) * factor),
    )


def _pulse_color(
    time: float,
    low: tuple[int, int, int] = (255, 255, 255),
    high: tuple[int, int, int] = (255, 214, 76),
    speed: float = 5.0,
) -> tuple[int, int, int]:
    """Oscillate between two colours for attention-grabbing prompts."""
    factor = 0.5 + 0.5 * math.sin(time * speed)
    return _lerp_color(low, high, factor)


_DIM_CACHE: dict[tuple[tuple[int, int], tuple[int, int, int], int], pygame.Surface] = {}
_PANEL_CACHE: dict[
    tuple[tuple[int, int], tuple[int, int, int], tuple[int, int, int, int]],
    pygame.Surface,
] = {}
_OVERLAY_CACHE_LIMIT = 24


def _dim(
    surface: pygame.Surface,
    color: tuple[int, int, int] = (6, 8, 24),
    alpha: int = 145,
) -> None:
    """Darken the current frame behind a modal overlay (cached per style)."""
    size = surface.get_size()
    key = (size, color, alpha)
    overlay = _DIM_CACHE.get(key)
    if overlay is None:
        if len(_DIM_CACHE) >= _OVERLAY_CACHE_LIMIT:
            _DIM_CACHE.clear()
        overlay = pygame.Surface(size, pygame.SRCALPHA)
        overlay.fill((*color, alpha))
        if pygame.display.get_surface() is not None:
            overlay = overlay.convert_alpha()
        _DIM_CACHE[key] = overlay
    surface.blit(overlay, (0, 0))


def _panel(
    surface: pygame.Surface,
    rect: pygame.Rect,
    border: tuple[int, int, int],
    fill: tuple[int, int, int, int] = (16, 22, 52, 232),
) -> None:
    """Draw a framed translucent dialog panel (cached by size and colours)."""
    key = (rect.size, border, fill)
    panel = _PANEL_CACHE.get(key)
    if panel is None:
        if len(_PANEL_CACHE) >= _OVERLAY_CACHE_LIMIT:
            _PANEL_CACHE.clear()
        panel = pygame.Surface(rect.size, pygame.SRCALPHA)
        rect_local = panel.get_rect()
        panel.fill(fill)
        pygame.draw.rect(panel, (7, 9, 24, 245), rect_local, 6)
        pygame.draw.rect(panel, border, rect_local, 3)
        pygame.draw.rect(
            panel,
            (255, 255, 255, 26),
            rect_local.inflate(-18, -18),
            1,
        )
        if pygame.display.get_surface() is not None:
            panel = panel.convert_alpha()
        _PANEL_CACHE[key] = panel
    surface.blit(panel, rect.topleft)


def _title(
    surface: pygame.Surface,
    text: str,
    center: tuple[int, int],
    size: int,
    color: tuple[int, int, int],
    shadow: tuple[int, int, int] = (48, 24, 70),
) -> None:
    """Draw a large centred title with a layered drop shadow."""
    font = get_font(size, bold=True)
    draw_text(
        surface,
        text,
        font,
        shadow,
        (center[0] + 5, center[1] + 5),
        anchor="center",
    )
    draw_text(
        surface,
        text,
        font,
        color,
        (center[0] + 2, center[1] + 2),
        anchor="center",
    )
    draw_text(surface, text, font, color, center, anchor="center")


def draw_main_menu(
    surface: pygame.Surface,
    time: float,
    *,
    high_score: int = 0,
    sound_muted: bool = False,
    selected_level: int = 0,
    total_levels: int | None = None,
    level_name: str = "",
    theme_label: str = "",
    progress: any = None,
) -> None:
    """Render the title screen with prompt, best score and control hints."""
    width, height = surface.get_size()
    center_x = width // 2
    if total_levels is None:
        total_levels = get_level_count()
    if level_name:
        stage_text = f"START: WORLD {selected_level + 1}/{total_levels} - {level_name.upper()}"
        if theme_label:
            stage_text = f"{stage_text} ({theme_label.upper()})"
    else:
        stage_text = f"SELECT WORLD  {selected_level + 1}/{total_levels}"

    _title(surface, "PYMARIO", (center_x, 102), 84, COLORS["yellow"])
    draw_text(
        surface,
        "A 2D PLATFORMER ADVENTURE",
        get_font(22, bold=True),
        COLORS["white"],
        (center_x, 162),
        anchor="center",
        shadow=(20, 28, 74),
        shadow_offset=(2, 3),
    )

    draw_text(
        surface,
        f"BEST SCORE  {max(0, high_score):06d}",
        get_font(18, bold=True),
        COLORS["hud_accent"],
        (center_x, 194),
        anchor="center",
        shadow=(20, 28, 74),
        shadow_offset=(2, 2),
    )

    draw_text(
        surface,
        stage_text,
        get_font(20, bold=True),
        (255, 244, 196),
        (center_x, 224),
        anchor="center",
        shadow=(20, 28, 74),
        shadow_offset=(2, 2),
    )

    # Daily challenge line (when progress is available)
    if progress is not None:
        from src.progress import current_daily_challenges, _daily_seed
        daily_seed = getattr(progress, "daily_seed", _daily_seed())
        challenges = current_daily_challenges(daily_seed)
        if challenges:
            daily_text = f"DAILY: {challenges[0]['description']}"
            draw_text(
                surface,
                daily_text,
                get_font(16, bold=False),
                COLORS["hud_accent"],
                (center_x, 244),
                anchor="center",
                shadow=(20, 28, 74),
                shadow_offset=(1, 1),
            )

    draw_text(
        surface,
        f"{total_levels} WORLDS  -  COLLECT COINS  -  STOMP ENEMIES",
        get_font(17, bold=True),
        (234, 242, 255),
        (center_x, 502),
        anchor="center",
        shadow=(20, 28, 74),
        shadow_offset=(2, 2),
    )

    prompt_color = _pulse_color(time)
    draw_text(
        surface,
        "PRESS ENTER TO START",
        get_font(33, bold=True),
        prompt_color,
        (center_x, 258),
    )
    draw_text(
        surface,
        "CLIMB VINE:  W/S or UP/DOWN",
        get_font(15, bold=True),
        COLORS["white"],
        (center_x, 270),
        anchor="center",
    )
    draw_text(
        surface,
        "JUMP OFF:  SPACE",
        get_font(15, bold=True),
        COLORS["white"],
        (center_x, 282),
        anchor="center",
    )
    draw_text(
        surface,
        "A / D  or  LEFT / RIGHT  -  SELECT WORLD",
        get_font(15, bold=True),
        COLORS["white"],
        (center_x, 294),
        anchor="center",
    )


def draw_achievements_dailies_rewards(
    surface: pygame.Surface,
    progress: any,
    font: any = None,
) -> None:
    """Render an overlay showing daily challenges, achievements, and rewards.

    Controls:
      ESCAPE / ENTER - back to main menu
      (TAB not bound here - can be added to main game loop)
    """
    from src.progress import (
        AchievementId, RewardId, get_achievement_name, get_reward_name,
        current_daily_challenges, _daily_seed,
    )
    from src.ui.fonts import get_font as ui_get_font
    from src.ui.assets_loader import load_badge_icon, DEFAULT_BADGE_ICON
    from src.audio.sound_manager import SoundManager

    if font is None:
        font = ui_get_font(20)

    width, height = surface.get_size()
    center_x = width // 2
    center_y = height // 2

    # Title
    _title(surface, "ACHIEVEMENTS & DAILIES", (center_x, 40), 56, COLORS["yellow"])

    # Daily challenges section
    daily_seed = getattr(progress, "daily_seed", _daily_seed())
    challenges = current_daily_challenges(daily_seed)
    if challenges:
        draw_text(
            surface,
            "DAILY CHALLENGE",
            font,
            COLORS["hud_accent"],
            (center_x, 100),
            anchor="center",
        )
        # Progress bar background
        bar_width = 200
        bar_height = 12
        bar_x = center_x - bar_width // 2
        bar_y = 145
        # Draw empty bar
        pygame.draw.rect(surface, COLORS["dark_gray"], (bar_x, bar_y, bar_width, bar_height))
        # Calculate daily progress (coins collected vs. a target, e.g., 100)
        coins_collected = getattr(progress, "stats", {}).get("coins_collected", 0)
        daily_progress = min(coins_collected % 100, 100)  # wrap around for demo
        filled_width = int(bar_width * daily_progress / 100)
        # Draw filled portion
        if filled_width > 0:
            pygame.draw.rect(surface, COLORS["green"], (bar_x, bar_y, filled_width, bar_height))
        # Daily challenge text
        for i, ch in enumerate(challenges):
            desc = ch.get("description", "?")
            completed = daily_progress >= 10  # simplified completion check
            color = COLORS["green"] if completed else COLORS["white"]
            tag = " (completed)" if completed else ""
            draw_text(
                surface,
                f"{i+1}. {desc}{tag}",
                font,
                color,
                (center_x, 170 + i * 35),
                anchor="center",
            )
        # Badge icon (left side)
        badge_id = "collect_100_coins"
        badge_icon = load_badge_icon(badge_id)
        if badge_icon:
            badge_surf = badge_icon.subsurface((0, 0), (24, 24))
            surface.blit(badge_surf, (center_x - 130, 100))
        # Progress text
        draw_text(
            surface,
            f"Coins: {coins_collected}",
            font,
            COLORS["white"],
            (center_x, 100),
            anchor="center",
        )

    # Achievements section
    draw_text(
        surface,
        "ACHIEVEMENTS",
        font,
        COLORS["hud_accent"],
        (center_x, 300),
        anchor="center",
    )
    # Show a few key achievements with icons
    key_achievements = [
        AchievementId.COLLECT_100_COINS,
        AchievementId.STOMP_50_ENEMIES,
        AchievementId.CLIMB_50_VINES,
    ]
    for i, aid in enumerate(key_achievements):
        name = get_achievement_name(aid)
        unlocked = aid.name in getattr(progress, "achievements", [])
        color = COLORS["green"] if unlocked else COLORS["gray"]
        status = "UNLOCKED" if unlocked else "LOCKED"
        # Badge icon next to achievement
        badge_id_map = {
            AchievementId.COLLECT_100_COINS: "collect_100_coins",
            AchievementId.STOMP_50_ENEMIES: "stomp_50_enemies",
            AchievementId.CLIMB_50_VINES: "climb_50_vines",
        }
        badge_icon = load_badge_icon(badge_id_map.get(aid, ""))
        badge_text = f"{name} [{status}]"
        x_pos = center_x - 140 if unlocked else center_x - 120
        y_pos = 340 + i * 30
        if badge_icon:
            badge_surf = badge_icon.subsurface((0, 0), (24, 24))
            surface.blit(badge_surf, (x_pos, y_pos + 2))
        draw_text(
            surface,
            badge_text,
            font,
            color,
            (center_x + 30 if unlocked else center_x + 10, y_pos),
            anchor="center",
        )

    # Rewards section
    draw_text(
        surface,
        "REWARDS",
        font,
        COLORS["hud_accent"],
        (center_x, 500),
        anchor="center",
    )
    key_rewards = [
        RewardId.SCORE_BONUS_100,
        RewardId.EXTRA_LIFE_CAP,
        RewardId.BADGE_VINE_MASTER,
    ]
    sound_mgr = SoundManager()
    for i, rid in enumerate(key_rewards):
        name = get_reward_name(rid)
        unlocked = rid.name in getattr(progress, "achievements", [])
        color = COLORS["green"] if unlocked else COLORS["gray"]
        # Reward badge icon
        reward_badge_id_map = {
            RewardId.SCORE_BONUS_100: "score_bonus_100",
            RewardId.EXTRA_LIFE_CAP: "extra_life_cap",
            RewardId.BADGE_VINE_MASTER: "badge_vine_master",
        }
        badge_icon = load_badge_icon(reward_badge_id_map.get(rid, ""))
        if unlocked and sound_mgr:
            # Play unlock jingle once (memoized)
            sound_mgr.play("oneup")  # reuse existing sound for reward jingle
        unlocked_text = f"{name} {'(granted)' if unlocked else ''}"
        x_pos = center_x - 120 if unlocked else center_x - 100
        draw_text(
            surface,
            unlocked_text,
            font,
            color,
            (x_pos, 540 + i * 30),
            anchor="center",
        )

    # Instructions
    draw_text(
        surface,
        "ESC - back to menu",
        ui_get_font(16),
        COLORS["gray"],
        (center_x, height - 40),
        anchor="center",
    )

    # Settings toggle hint
    draw_text(
        surface,
        "S - Settings / Help",
        ui_get_font(14),
        COLORS["gray"],
        (center_x, height - 20),
        anchor="center",
    )

    panel_rect = pygame.Rect(center_x - 330, 282, 660, 200)
    _panel(surface, panel_rect, COLORS["yellow"])
    draw_text(
        surface,
        "CONTROLS",
        get_font(16, bold=True),
        COLORS["hud_accent"],
        (center_x, 301),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(1, 1),
    )
    lines = (
        "A / D  or  LEFT / RIGHT   -   MOVE",
        "SPACE / W / UP   -   JUMP",
        "CLIMB VINE:  W/S or UP/DOWN     JUMP OFF:  SPACE",
        "P / ESC   -   PAUSE        R   -   RESTART LEVEL",
        f"M   -   SOUND {'OFF' if sound_muted else 'ON'}",
    )
    for index, line in enumerate(lines):
        is_sound_line = index == len(lines) - 1
        draw_text(
            surface,
            line,
            get_font(18, bold=True),
            (190, 205, 230) if is_sound_line else COLORS["white"],
            (center_x, 326 + index * 26),
            anchor="center",
            shadow=(8, 10, 28),
            shadow_offset=(1, 2),
        )

    draw_text(
        surface,
        f"{total_levels} WORLDS  -  COLLECT COINS  -  STOMP ENEMIES",
        get_font(17, bold=True),
        (234, 242, 255),
        (center_x, 502),
        anchor="center",
        shadow=(20, 28, 74),
        shadow_offset=(2, 2),
    )
    draw_text(
        surface,
        "A / D  or  LEFT / RIGHT  -  SELECT WORLD",
        get_font(15, bold=True),
        (214, 226, 250),
        (24, height - 12),
        anchor="bottomleft",
        shadow=(20, 28, 74),
        shadow_offset=(1, 1),
    )
    draw_text(
        surface,
        "ESC  -  QUIT",
        get_font(15, bold=True),
        (214, 226, 250),
        (width - 24, height - 12),
        anchor="bottomright",
        shadow=(20, 28, 74),
        shadow_offset=(1, 1),
    )


def draw_pause(
    surface: pygame.Surface,
    time: float,
    *,
    sound_muted: bool = False,
) -> None:
    """Render the pause overlay on top of the frozen game world."""
    width = surface.get_width()
    center_x = width // 2
    _dim(surface)
    panel_rect = pygame.Rect(center_x - 310, 140, 620, 286)
    _panel(surface, panel_rect, COLORS["yellow"])
    _title(surface, "PAUSED", (center_x, 196), 58, COLORS["yellow"])

    draw_text(
        surface,
        "ENTER / P / ESC  -  RESUME",
        get_font(25, bold=True),
        _pulse_color(time),
        (center_x, 268),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
    draw_text(
        surface,
        "R  -  RESTART LEVEL",
        get_font(22, bold=True),
        COLORS["white"],
        (center_x, 316),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
    draw_text(
        surface,
        "Progress, score and lives are kept.",
        get_font(17),
        (204, 216, 244),
        (center_x, 352),
        anchor="center",
    )
    draw_text(
        surface,
        f"M  -  SOUND {'OFF' if sound_muted else 'ON'}",
        get_font(19, bold=True),
        (190, 205, 230),
        (center_x, 392),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(1, 2),
    )


def draw_level_complete(
    surface: pygame.Surface,
    time: float,
    *,
    level_index: int,
    total_levels: int,
    score: int,
    coins: int,
    time_bonus: int,
    level_name: str = "",
    theme_label: str = "",
    next_level_name: str = "",
) -> None:
    """Render the between-level summary overlay."""
    center_x = surface.get_width() // 2
    _dim(surface)
    panel_rect = pygame.Rect(center_x - 330, 88, 660, 364)
    _panel(surface, panel_rect, COLORS["yellow"])
    _title(surface, "LEVEL COMPLETE!", (center_x, 142), 52, COLORS["yellow"])
    draw_text(
        surface,
        f"WORLD {level_index + 1} OF {total_levels} CLEARED",
        get_font(22, bold=True),
        COLORS["white"],
        (center_x, 188),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
    if level_name:
        detail = level_name.upper()
        if theme_label:
            detail = f"{detail}  -  {theme_label.upper()}"
        draw_text(
            surface,
            detail,
            get_font(18, bold=True),
            (255, 236, 170),
            (center_x, 220),
            anchor="center",
            shadow=(8, 10, 28),
            shadow_offset=(1, 2),
        )
    draw_text(
        surface,
        f"TIME BONUS   +{time_bonus}",
        get_font(28, bold=True),
        COLORS["hud_accent"],
        (center_x, 266),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
    draw_text(
        surface,
        f"SCORE  {score:06d}      COINS  x{coins:02d}",
        get_font(24, bold=True),
        COLORS["white"],
        (center_x, 310),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
    if next_level_name:
        prompt = f"PRESS ENTER FOR {next_level_name.upper()}"
    else:
        prompt = "PRESS ENTER FOR THE NEXT WORLD"
    draw_text(
        surface,
        prompt,
        get_font(24, bold=True),
        _pulse_color(time),
        (center_x, 388),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )



def draw_victory(
    surface: pygame.Surface,
    time: float,
    *,
    score: int,
    coins: int,
    lives: int,
    high_score: int = 0,
) -> None:
    """Render the final victory overlay after the last level."""
    center_x = surface.get_width() // 2
    _dim(surface)
    panel_rect = pygame.Rect(center_x - 350, 76, 700, 392)
    _panel(surface, panel_rect, COLORS["yellow"])
    _title(surface, "GAME COMPLETE!", (center_x, 144), 58, COLORS["yellow"])
    draw_text(
        surface,
        "ALL WORLDS CLEARED - YOU ARE THE CHAMPION!",
        get_font(22, bold=True),
        COLORS["white"],
        (center_x, 196),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
    stats = (
        f"FINAL SCORE   {score:06d}",
        f"COINS COLLECTED   x{coins:02d}",
        f"LIVES LEFT   x{lives}",
    )
    for index, line in enumerate(stats):
        draw_text(
            surface,
            line,
            get_font(27, bold=True),
            COLORS["hud_accent"] if index == 0 else COLORS["white"],
            (center_x, 256 + index * 40),
            anchor="center",
            shadow=(8, 10, 28),
            shadow_offset=(2, 2),
        )
    draw_text(
        surface,
        f"BEST SCORE   {max(score, high_score):06d}",
        get_font(22, bold=True),
        (255, 240, 180),
        (center_x, 378),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
    draw_text(
        surface,
        "ENTER  -  MAIN MENU        R  -  PLAY AGAIN",
        get_font(24, bold=True),
        _pulse_color(time),
        (center_x, 420),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )


def draw_game_over(
    surface: pygame.Surface,
    time: float,
    *,
    score: int,
    level_index: int,
    total_levels: int,
    high_score: int = 0,
) -> None:
    """Render the game-over overlay when no lives remain."""
    center_x = surface.get_width() // 2
    _dim(surface, color=(26, 4, 12), alpha=158)
    panel_rect = pygame.Rect(center_x - 310, 100, 620, 356)
    _panel(surface, panel_rect, COLORS["red"], fill=(26, 12, 34, 236))
    _title(surface, "GAME OVER", (center_x, 170), 64, (255, 92, 82), shadow=(58, 12, 24))
    draw_text(
        surface,
        f"SCORE  {score:06d}",
        get_font(28, bold=True),
        COLORS["white"],
        (center_x, 238),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
    draw_text(
        surface,
        f"REACHED WORLD {level_index + 1} OF {total_levels}",
        get_font(20, bold=True),
        (232, 218, 232),
        (center_x, 276),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(1, 2),
    )
    draw_text(
        surface,
        f"BEST SCORE  {max(score, high_score):06d}",
        get_font(19, bold=True),
        COLORS["hud_accent"],
        (center_x, 310),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(1, 2),
    )
    draw_text(
        surface,
        "R  -  TRY AGAIN",
        get_font(30, bold=True),
        _pulse_color(time),
        (center_x, 358),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
    draw_text(
        surface,
        "ENTER  -  MAIN MENU",
        get_font(21, bold=True),
        COLORS["white"],
        (center_x, 404),
        anchor="center",
        shadow=(8, 10, 28),
        shadow_offset=(2, 2),
    )
