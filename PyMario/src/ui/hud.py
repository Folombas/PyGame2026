"""In-game heads-up display."""

from __future__ import annotations

import math

import pygame

from config import WINDOW_WIDTH
from src.ui.fonts import draw_text, get_font
from src.world.background import THEME_LABELS

_HUD_HEIGHT = 54
_LABEL_COLOR = (255, 214, 76)
_TEXT_COLOR = (255, 255, 255)
_SHADOW_COLOR = (12, 14, 30)
_PANEL_COLOR = (14, 18, 42, 178)


class HUD:
    """Draws score, coins, lives, world and remaining time along the top."""

    def __init__(self) -> None:
        self._label_font = get_font(13, bold=True)
        self._value_font = get_font(22, bold=True)
        self._name_font = get_font(18, bold=True)
        # The translucent top bar is static, so build it once and reuse it.
        bar = pygame.Surface((WINDOW_WIDTH, _HUD_HEIGHT), pygame.SRCALPHA)
        bar.fill(_PANEL_COLOR)
        pygame.draw.line(
            bar,
            (255, 214, 76, 120),
            (0, _HUD_HEIGHT - 2),
            (WINDOW_WIDTH, _HUD_HEIGHT - 2),
            2,
        )
        if pygame.display.get_surface() is not None:
            bar = bar.convert_alpha()
        self._bar = bar

    def _stat(
        self,
        surface: pygame.Surface,
        label: str,
        value: str,
        x: int,
        value_color: tuple[int, int, int] = _TEXT_COLOR,
    ) -> None:
        """Draw one label/value pair in the HUD bar."""
        draw_text(
            surface,
            label,
            self._label_font,
            _LABEL_COLOR,
            (x, 6),
            shadow=_SHADOW_COLOR,
            shadow_offset=(1, 1),
        )
        draw_text(
            surface,
            value,
            self._value_font,
            value_color,
            (x, 23),
            shadow=_SHADOW_COLOR,
        )

    def draw(
        self,
        surface: pygame.Surface,
        *,
        score: int,
        coins: int,
        lives: int,
        time_left: float,
        level_index: int,
        total_levels: int,
        level_name: str,
        power_state: str,
        theme_name: str = "",
    ) -> None:
        """Render the HUD overlay at the top of the screen."""
        surface.blit(self._bar, (0, 0))

        seconds = max(0, math.ceil(time_left))
        time_color = (255, 255, 255) if seconds > 30 else (255, 104, 92)
        self._stat(surface, "SCORE", f"{score:06d}", 20)
        self._stat(surface, "COINS", f"x{coins:02d}", 162)
        self._stat(surface, "LIVES", f"x{lives}", 292)
        world_label = f"WORLD {level_index + 1}/{total_levels}"
        if theme_name:
            theme_label = THEME_LABELS.get(theme_name, theme_name)
            world_label = f"{world_label} - {theme_label.upper()}"
        self._stat(
            surface,
            world_label,
            level_name.upper(),
            420,
        )
        self._stat(surface, "TIME", f"{seconds:03d}", 724, time_color)
        badge_color = (255, 208, 48) if power_state == "big" else (190, 205, 230)
        draw_text(
            surface,
            power_state.upper(),
            self._label_font,
            badge_color,
            (WINDOW_WIDTH - 22, 10),
            anchor="topright",
            shadow=_SHADOW_COLOR,
            shadow_offset=(1, 1),
        )
