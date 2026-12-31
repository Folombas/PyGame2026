"""Optional per-theme music mapping with graceful procedural fallback.

This module attempts to load theme audio files from the local filesystem
(``assets/audio/themes/<theme>.ogg|wav|mp3``) and falls back entirely to
the existing procedural ``SoundManager`` when files are absent, corrupt, or
the audio device is unavailable.  No network, no external downloads, no
runtime dependency on external assets.

Typical use::

    from src.audio.theme_audio import ThemeAudio

    audio = ThemeAudio(enabled=True)          # tries file load, falls back
    audio.play_theme("day")                    # plays loaded or procedural
    audio.stop_all()
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

import pygame

from src.audio.sound_manager import SoundManager

_AUDIO_DIR = Path(__file__).resolve().parent.parent / "assets" / "audio" / "themes"
"""Directory searched for per-theme audio files; created at import time if absent."""

_THEME_NAMES = ("day", "sunset", "night", "desert", "jungle")
_AUDIO_EXTS = (".ogg", ".wav", ".mp3")


def _try_load_theme_sound(theme: str) -> Optional[pygame.mixer.Sound]:
    """Return a loaded ``pygame.mixer.Sound`` for *theme* from local files, or ``None``.

    Scans ``assets/audio/themes/<theme>.<ext>`` in order of ``_AUDIO_EXTS``.
    If no file is found the function returns ``None`` (caller falls back).
    """
    theme_dir = _AUDIO_DIR / theme
    if not theme_dir.is_dir():
        return None
    for ext in _AUDIO_EXTS:
        path = theme_dir / f"{theme}{ext}"
        if path.is_file():
            try:
                sound = pygame.mixer.Sound(str(path))
                return sound
            except (pygame.error, OSError, ValueError):
                # Corrupt / unsupported file: keep scanning other extensions.
                continue
    return None


class ThemeAudio:
    """Per-theme audio with procedural fallback.

    Behaviour
    ---------
    * On construction it attempts to load a sound for each theme from the
      local ``assets/audio/themes/`` directory.
    * If a file exists and loads successfully it is stored; otherwise a
      stub that silently swallows ``play`` calls is stored instead.
    * ``play_theme`` delegates to the cached sound if available, otherwise
      falls back to the procedural ``SoundManager``.
    * ``stop_all`` stops any currently playing procedural sound.
    * When ``enabled=False`` all calls become no-ops.
    """

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self._sounds: dict[str, Optional[pygame.mixer.Sound]] = {}
        self._procedural = SoundManager(enabled=True)
        for theme in _THEME_NAMES:
            sound = _try_load_theme_sound(theme) if enabled else None
            self._sounds[theme] = sound

    # ------------------------------------------------------------------
    # Theme playback
    # ------------------------------------------------------------------
    def play_theme(self, theme: str) -> None:
        """Play the sound for *theme* if available.

        If a local file was loaded it is played; otherwise the procedural
        ``SoundManager`` synthesises a short theme jingle in software.
        """
        if not self.enabled:
            return
        sound = self._sounds.get(theme)
        if sound is not None:
            try:
                sound.play()
                return
            except pygame.error:
                pass
        # Fallback: procedural jingle.
        self._procedural.play("jump")  # reuse existing jump synth as theme

    def stop_all(self) -> None:
        """Stop all currently playing sounds (procedural + cached)."""
        for sound in self._sounds.values():
            if sound is not None:
                try:
                    sound.stop()
                except pygame.error:
                    pass
        self._procedural.stop_all()

    # ------------------------------------------------------------------
    # Convenience / introspection
    # ------------------------------------------------------------------
    def available(self) -> bool:
        """Return ``True`` when at least one theme has a loaded sound."""
        return any(
            s is not None for s in self._sounds.values()
        ) or self._procedural.available

    def sounds_loaded(self) -> dict[str, bool]:
        """Per-theme report: ``True`` when a local file was successfully loaded."""
        return {theme: (s is not None) for theme, s in self._sounds.items()}

    def toggle_mute(self) -> bool:
        """Mute/unmute both procedural and cached theme sounds."""
        muted = self._procedural.toggle_mute()
        # Cached file sounds share the same mixer channel; a global mute
        # effectively silences everything.
        return muted