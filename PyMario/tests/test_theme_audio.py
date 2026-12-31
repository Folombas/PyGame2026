"""Tests for optional per-theme audio with procedural fallback."""

from __future__ import annotations

import unittest
from pathlib import Path

import pygame

from src.audio.theme_audio import ThemeAudio
from tests.helpers import init_pygame


class ThemeAudioTests(unittest.TestCase):
    """ThemeAudio loads local files when available and falls back gracefully."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def setUp(self) -> None:
        self.audio = ThemeAudio(enabled=True)

    def test_no_crash_when_no_local_files(self) -> None:
        """When assets/audio/themes/ does not exist or is empty, ThemeAudio must
        not raise and must remain functional via procedural fallback."""
        self.assertIsNotNone(self.audio)
        self.assertTrue(self.audio.available)
        # All sounds should be fallbacks (None cached, procedural active).
        loaded = self.audio.sounds_loaded()
        self.assertFalse(any(loaded.values()))

    def test_play_theme_falls_back_to_procedural(self) -> None:
        """play_theme must not crash when no local file exists; it should use
        the procedural SoundManager (jump synth as stand-in)."""
        # Should not raise even with no files on disk.
        self.audio.play_theme("day")
        self.audio.play_theme("jungle")
        # Verify the procedural channel is still alive.
        self.assertTrue(self.audio.available)

    def test_play_theme_with_loaded_file_noop_when_file_absent(self) -> None:
        """If assets/audio/themes/ exists but contains no valid files, play_theme
        must still not crash and must fall back."""
        # The tests run in a temp context; just verify no crash.
        self.audio.play_theme("desert")
        self.audio.play_theme("sunset")

    def test_stop_all_noop_when_no_files(self) -> None:
        """stop_all must be a no-op when no local files were loaded."""
        self.audio.stop_all()  # type: ignore[arg-type]
        # Should not raise.

    def test_mute_toggle(self) -> None:
        """toggle_mute must mute both procedural and cached sounds."""
        self.audio.toggle_mute()
        self.audio.play_theme("night")
        # After mute, play_theme should be a no-op (no audible output test,
        # just that it doesn't crash).
        self.audio.toggle_mute()


class ThemeAudioIntegrationTests(unittest.TestCase):
    """Integration: Game uses ThemeAudio without breaking existing test points."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def setUp(self) -> None:
        self.surface = pygame.Surface((960, 540))
        from main import Game
        self.game = Game(screen=self.surface, sound_enabled=False)

    def test_game_creates_theme_audio(self) -> None:
        """Game initialisation must create ThemeAudio without error even when
        no audio files are present."""
        self.assertIsNotNone(self.game.theme_audio)
        self.assertIsNotNone(self.game.sound)

    def test_load_level_plays_theme_audio_no_crash(self) -> None:
        """_load_level must not crash when theme_audio has no local files."""
        self.game.start_new_game(start_index=0)
        # Should reach PLAYING state; theme_audio fallback is automatic.
        self.assertIs(self.game.state, type(self.game.state).PLAYING)


if __name__ == "__main__":
    unittest.main()