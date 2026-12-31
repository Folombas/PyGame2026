"""Cross-cutting regression tests for themes, contracts and shipped levels."""

from __future__ import annotations

import json
import os
import unittest
from pathlib import Path

from config import WINDOW_HEIGHT, WINDOW_WIDTH, TILE_SIZE
from main import Game, GameState
from src.world.background import THEME_LABELS, THEMES, draw_background
from src.world.levels import LEVELS, get_level_count
from src.world.tilemap import TileMap
from tests.helpers import init_pygame

import pygame

ROOT = Path(__file__).resolve().parent.parent


class _KeyEventGame(Game):
    """Game helper that can inject key presses without pygame.event state."""

    def press_key(self, key: int) -> None:
        self.handle_event(pygame.event.Event(pygame.KEYDOWN, key=key))
        self.handle_event(pygame.event.Event(pygame.KEYUP, key=key))


class ThemeAndLevelRegressionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def test_all_five_themes_have_levels_labels_and_markers(self) -> None:
        self.assertEqual(get_level_count(), 5)
        self.assertEqual(len(LEVELS), 5)
        themes = [level.theme for level in LEVELS]
        self.assertEqual(themes, ["day", "sunset", "night", "desert", "jungle"])
        for theme in themes:
            self.assertIn(theme, THEMES)
            self.assertIn(theme, THEME_LABELS)
            self.assertTrue(THEME_LABELS[theme])

        by_theme = {level.theme: level for level in LEVELS}
        desert = TileMap(by_theme["desert"].rows, theme="desert")
        self.assertGreaterEqual(len(desert.hazard_positions), 3)
        self.assertGreaterEqual(len(desert.palm_positions), 4)
        self.assertTrue(desert.is_solid(0, 13))
        self.assertFalse(desert.is_solid(*desert.hazard_positions[0]))
        self.assertTrue(desert.hazard_rects)

        jungle = TileMap(by_theme["jungle"].rows, theme="jungle")
        self.assertGreaterEqual(len(jungle.climbable_positions), 5)
        self.assertEqual(jungle.hazard_positions, ())
        for tx, ty in jungle.climbable_positions:
            self.assertFalse(jungle.is_solid(tx, ty))
            self.assertTrue(jungle.is_climbable(tx, ty))
        self.assertTrue(jungle.is_solid(*jungle.palm_positions[0]))

    def test_menu_can_select_and_start_every_shipped_level(self) -> None:
        surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        game = _KeyEventGame(screen=surface, sound_enabled=False)
        self.assertIs(game.state, GameState.MENU)
        # One left press from world 1 wraps to the last world.
        game.press_key(pygame.K_LEFT)
        self.assertEqual(game.menu_level_index, len(LEVELS) - 1)
        for expected in range(len(LEVELS)):
            with self.subTest(level_index=expected):
                game.menu_level_index = expected
                game.draw()
                game.press_key(pygame.K_RETURN)
                self.assertIs(game.state, GameState.PLAYING)
                self.assertEqual(game.level_index, expected)
                self.assertIsNotNone(game.tilemap)
                self.assertIsNotNone(game.player)
                game.advance(1 / 60)
                game.draw()
                # Return to the menu without touching the save path.
                game.go_to_menu()
                self.assertIs(game.state, GameState.MENU)
                self.assertEqual(game.menu_level_index, expected)

    def test_every_theme_background_draws_headless(self) -> None:
        surface = pygame.Surface((WINDOW_WIDTH, WINDOW_HEIGHT))
        for theme in ("day", "sunset", "night", "desert", "jungle"):
            with self.subTest(theme=theme):
                surface.fill((7, 8, 9))
                draw_background(surface, 240.0, theme, 1.25)
                self.assertNotEqual(surface.get_at((10, 10))[:3], (7, 8, 9))


class DevContractFilesTests(unittest.TestCase):
    """Blood/handoff files stay valid optional dev tooling."""

    def test_blood_contract_files_are_consistent_with_project(self) -> None:
        blood_dir = ROOT / "tools" / "blood"
        package = (blood_dir / "package.blood").read_text(encoding="utf-8")
        contract = (blood_dir / "handoff.blood").read_text(encoding="utf-8")
        self.assertIn('name: "pymario_blood"', package)
        self.assertIn('entry: "pymario_blood.main"', package)
        self.assertIn("pub struct Handoff", contract)
        self.assertIn("blood_required: bool", contract)
        self.assertIn("test ", contract)

        state = json.loads(
            (blood_dir / "state.example.json").read_text(encoding="utf-8")
        )
        self.assertEqual(state["level_count"], get_level_count())
        self.assertEqual(state["themes"], [level.theme for level in LEVELS])
        self.assertGreaterEqual(len(state["markers"]), 12)
        self.assertGreater(state["tests"], 0)
        self.assertFalse(state["blood_required"])
        for marker in ("#", "~", "C", "L", "P", "?", "M", "B", "F"):
            self.assertIn(marker, state["markers"])

        docs = (ROOT / "docs" / "TOOLING.md").read_text(encoding="utf-8")
        self.assertIn("dev-only", docs.lower())
        self.assertIn("blood run -- state.example.json", docs)

        wrapper = ROOT / "scripts" / "check.sh"
        self.assertTrue(wrapper.is_file())
        self.assertTrue(os.access(wrapper, os.X_OK))
        script = wrapper.read_text(encoding="utf-8")
        self.assertIn("python3 -m unittest discover -s tests", script)
        self.assertIn("skipping optional Blood contract checks", script)
        self.assertIn("blood run -- state.example.json", script)

    def test_runtime_does_not_reference_blood_tooling(self) -> None:
        runtime_files = [ROOT / "main.py", ROOT / "config.py"]
        runtime_files.extend((ROOT / "src").rglob("*.py"))
        for path in runtime_files:
            with self.subTest(path=path.name):
                source = path.read_text(encoding="utf-8")
                self.assertNotIn("tools/blood", source)
                self.assertNotIn("tools.blood", source)
                self.assertNotIn("import blood", source)


if __name__ == "__main__":
    unittest.main()
