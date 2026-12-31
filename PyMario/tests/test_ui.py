"""Tests for cached UI rendering helpers (fonts, HUD, overlays)."""

from __future__ import annotations

import unittest

import pygame

from config import WINDOW_HEIGHT, WINDOW_WIDTH
from src.ui import fonts, menus
from src.ui.hud import HUD
from tests.helpers import init_pygame


class CachedRenderingTests(unittest.TestCase):
    """Repeated frames must reuse cached text, panels and HUD bars."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def setUp(self) -> None:
        self.surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))

    def test_rendered_text_is_cached_across_draw_calls(self) -> None:
        font = fonts.get_font(20, bold=True)
        fonts._render_text.cache_clear()
        surface = self.surface
        fonts.draw_text(surface, "CACHED", font, (255, 255, 255), (10, 10))
        misses = fonts._render_text.cache_info().misses
        hits = fonts._render_text.cache_info().hits
        self.assertEqual(misses, 1)
        fonts.draw_text(
            surface,
            "CACHED",
            font,
            (255, 255, 255),
            (40, 40),
            shadow=(0, 0, 0),
        )
        info = fonts._render_text.cache_info()
        self.assertEqual(info.misses, misses + 1)  # only the shadow colour is new
        self.assertEqual(info.hits, hits + 1)
        fonts.draw_text(
            surface,
            "CACHED",
            font,
            (255, 255, 255),
            (70, 70),
            shadow=(0, 0, 0),
        )
        info = fonts._render_text.cache_info()
        self.assertEqual(info.misses, misses + 1)
        self.assertEqual(info.hits, hits + 3)

    def test_get_font_returns_cached_instance(self) -> None:
        first = fonts.get_font(18, bold=True)
        second = fonts.get_font(18, bold=True)
        self.assertIs(first, second)

    def test_hud_builds_panel_once_and_draws_each_frame(self) -> None:
        hud = HUD()
        bar = hud._bar
        self.assertIsInstance(bar, pygame.Surface)
        for _ in range(3):
            self.surface.fill((0, 0, 0))
            hud.draw(
                self.surface,
                score=123,
                coins=4,
                lives=3,
                time_left=99.0,
                level_index=0,
                total_levels=3,
                level_name="Green Hills",
                power_state="small",
            )
        self.assertIs(hud._bar, bar)
        self.assertNotEqual(self.surface.get_at((2, 2))[:3], (0, 0, 0))
        hud.draw(
            self.surface,
            score=999999,
            coins=99,
            lives=9,
            time_left=5.0,
            level_index=2,
            total_levels=3,
            level_name="Midnight Citadel",
            power_state="big",
            theme_name="night",
        )

    def test_overlay_and_panel_surfaces_are_reused(self) -> None:
        menus._DIM_CACHE.clear()
        menus._PANEL_CACHE.clear()
        rect = pygame.Rect(100, 100, 400, 200)
        menus._dim(self.surface)
        menus._panel(self.surface, rect, (255, 214, 76))
        first_dim = dict(menus._DIM_CACHE)
        first_panel = dict(menus._PANEL_CACHE)
        self.assertEqual(len(first_dim), 1)
        self.assertEqual(len(first_panel), 1)
        menus._dim(self.surface)
        menus._panel(self.surface, pygame.Rect(250, 80, 400, 200), (255, 214, 76))
        self.assertEqual(len(menus._DIM_CACHE), 1)
        self.assertEqual(len(menus._PANEL_CACHE), 1)
        self.assertIs(next(iter(menus._DIM_CACHE.values())), next(iter(first_dim.values())))
        self.assertIs(
            next(iter(menus._PANEL_CACHE.values())), next(iter(first_panel.values()))
        )
        # A different panel size/colour produces its own cached entry.
        menus._panel(self.surface, rect, (226, 48, 42))
        self.assertEqual(len(menus._PANEL_CACHE), 2)

    def test_menu_and_overlay_text_uses_dynamic_level_count(self) -> None:
        from unittest import mock

        from src.world.levels import LEVELS

        total = len(LEVELS)
        selected = total - 1
        with mock.patch.object(menus, "draw_text") as draw:
            menus.draw_main_menu(
                self.surface,
                0.5,
                high_score=12345,
                selected_level=selected,
                total_levels=total,
                level_name=LEVELS[selected].name,
                theme_label="Jungle",
            )
        texts = [call.args[1] for call in draw.call_args_list]
        self.assertIn(
            f"{total} WORLDS  -  COLLECT COINS  -  STOMP ENEMIES",
            texts,
        )
        self.assertIn(
            f"START: WORLD {total}/{total} - "
            f"{LEVELS[selected].name.upper()} (JUNGLE)",
            texts,
        )
        self.assertNotIn(
            "3 WORLDS  -  COLLECT COINS  -  STOMP ENEMIES", texts
        )
        joined = "\n".join(texts)
        self.assertIn("CLIMB VINE:  W/S or UP/DOWN", joined)
        self.assertIn("JUMP OFF:  SPACE", joined)
        self.assertIn("A / D  or  LEFT / RIGHT  -  SELECT WORLD", texts)

        with mock.patch.object(menus, "draw_text") as draw:
            menus.draw_main_menu(self.surface, 0.5)
        default_texts = [call.args[1] for call in draw.call_args_list]
        self.assertIn(
            f"{total} WORLDS  -  COLLECT COINS  -  STOMP ENEMIES",
            default_texts,
        )

        with mock.patch.object(menus, "draw_text") as draw:
            menus.draw_level_complete(
                self.surface,
                0.5,
                level_index=1,
                total_levels=total,
                score=1234,
                coins=5,
                time_bonus=500,
                level_name=LEVELS[1].name,
                theme_label="Sunset",
                next_level_name=LEVELS[2].name if total > 2 else "",
            )
            menus.draw_game_over(
                self.surface,
                0.5,
                score=1234,
                level_index=2,
                total_levels=total,
                high_score=12345,
            )
        overlay_texts = [call.args[1] for call in draw.call_args_list]
        self.assertIn(f"WORLD 2 OF {total} CLEARED", overlay_texts)
        self.assertIn(f"REACHED WORLD 3 OF {total}", overlay_texts)

    def test_all_menu_overlays_draw_headless(self) -> None:
        for _ in range(2):
            menus.draw_main_menu(self.surface, 0.5, high_score=12345)
            menus.draw_pause(self.surface, 0.5)
            menus.draw_level_complete(
                self.surface,
                0.5,
                level_index=0,
                total_levels=3,
                score=1234,
                coins=5,
                time_bonus=500,
            )
            menus.draw_game_over(
                self.surface,
                0.5,
                score=1234,
                level_index=1,
                total_levels=3,
                high_score=12345,
            )
            menus.draw_victory(
                self.surface,
                0.5,
                score=9999,
                coins=12,
                lives=2,
                high_score=12345,
            )
            menus.draw_main_menu(
                self.surface, 0.5, high_score=12345, sound_muted=True
            )
            menus.draw_pause(self.surface, 0.5, sound_muted=True)


if __name__ == "__main__":
    unittest.main()
