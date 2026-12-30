"""Tests for procedural audio synthesis and graceful fallback."""

from __future__ import annotations

import unittest
from unittest import mock

import pygame

from src.audio import sound_manager as sound_module
from src.audio.sound_manager import SoundManager
from tests.helpers import init_pygame

_SOUND_NAMES = (
    "jump",
    "coin",
    "stomp",
    "death",
    "victory",
    "powerup",
    "shrink",
    "bump",
    "break",
    "oneup",
)


class SoundManagerTests(unittest.TestCase):
    """The manager must never crash when audio is disabled or unavailable."""

    @classmethod
    def setUpClass(cls) -> None:
        init_pygame()

    def test_disabled_manager_is_a_safe_noop(self) -> None:
        manager = SoundManager(enabled=False)
        self.assertFalse(manager.available)
        manager.play("coin")
        manager.play("unknown-effect")
        manager.stop_all()

    def test_mixer_init_failure_falls_back_gracefully(self) -> None:
        with mock.patch(
            "src.audio.sound_manager.pygame.mixer.get_init", return_value=None
        ), mock.patch(
            "src.audio.sound_manager.pygame.mixer.init",
            side_effect=pygame.error("audio device unavailable"),
        ):
            manager = SoundManager(enabled=True)
        self.assertFalse(manager.available)
        manager.play("jump")
        manager.stop_all()

        with mock.patch(
            "src.audio.sound_manager.pygame.mixer.get_init", return_value=None
        ), mock.patch(
            "src.audio.sound_manager.pygame.mixer.init",
            side_effect=OSError("no driver"),
        ):
            manager = SoundManager(enabled=True)
        self.assertFalse(manager.available)
        manager.play("coin")
        manager.stop_all()

    def test_mute_toggle_blocks_playback_and_stops_sounds(self) -> None:
        manager = SoundManager(enabled=False)
        sound = mock.Mock()
        manager.enabled = True
        manager._sounds["coin"] = sound
        manager.play("coin")
        sound.play.assert_called_once_with()

        self.assertTrue(manager.toggle_mute())
        sound.stop.assert_called()
        sound.play.reset_mock()
        manager.play("coin")
        sound.play.assert_not_called()

        self.assertFalse(manager.toggle_mute())
        manager.play("coin")
        sound.play.assert_called_once_with()

    def test_mute_toggle_is_safe_when_audio_unavailable(self) -> None:
        manager = SoundManager(enabled=False)
        self.assertFalse(manager.available)
        self.assertTrue(manager.toggle_mute())
        self.assertTrue(manager.muted)
        manager.play("coin")
        manager.stop_all()
        self.assertFalse(manager.toggle_mute())

    def test_synthesised_buffers_are_cached_between_managers(self) -> None:
        with mock.patch.object(sound_module, "_BUFFER_CACHE", {}):
            first = SoundManager(enabled=True)
            if not first.available:
                self.skipTest("mixer unavailable in this environment")
            cache_keys = set(sound_module._BUFFER_CACHE)
            self.assertEqual(len(cache_keys), len(_SOUND_NAMES))
            with mock.patch.object(
                SoundManager,
                "_render_samples",
                side_effect=AssertionError("effects must come from cache"),
            ):
                second = SoundManager(enabled=True)
            self.assertEqual(set(sound_module._BUFFER_CACHE), cache_keys)
            self.assertTrue(second.available)
            for name in _SOUND_NAMES:
                self.assertIn(name, second._sounds)

    def test_procedural_effects_play_without_errors(self) -> None:
        manager = SoundManager(enabled=True)
        self.assertIsInstance(manager.available, bool)
        for name in _SOUND_NAMES:
            manager.play(name)
        manager.play("does-not-exist")
        manager.stop_all()
        if manager.available:
            for name in _SOUND_NAMES:
                self.assertIn(name, manager._sounds)


if __name__ == "__main__":
    unittest.main()
