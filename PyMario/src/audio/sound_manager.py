"""Procedural retro sound effects with graceful no-audio fallback."""

from __future__ import annotations

import math
from array import array

import pygame

from config import AUDIO_BUFFER, AUDIO_CHANNELS, AUDIO_SAMPLE_RATE

# A tone is (start_frequency_hz, end_frequency_hz, duration_seconds).
Tone = tuple[float, float, float]

# Synthesised PCM buffers keyed by (sample_rate, channels, effect_name) so a
# new Game / SoundManager does not re-run the pure-Python synth loops.
_BUFFER_CACHE: dict[tuple[int, int, str], bytes] = {}


class SoundManager:
    """Synthesises short chiptune effects in memory and plays them safely.

    If the mixer or an audio device is unavailable, the manager silently
    disables itself and :meth:`play` becomes a no-op. No external audio files
    are required.
    """

    def __init__(self, enabled: bool = True, volume: float = 0.55) -> None:
        self.enabled = enabled
        self.muted = False
        self.volume = max(0.0, min(1.0, volume))
        self._sounds: dict[str, pygame.mixer.Sound] = {}
        self._sample_rate = AUDIO_SAMPLE_RATE
        self._channels = AUDIO_CHANNELS

        if enabled and self._init_audio():
            self._build_sounds()

    @property
    def available(self) -> bool:
        """Whether at least one sound was created successfully."""
        return bool(self._sounds)

    def _init_audio(self) -> bool:
        """Ensure a signed 16-bit mixer exists, returning success status."""
        try:
            info = pygame.mixer.get_init()
            if info is None:
                pygame.mixer.init(
                    frequency=AUDIO_SAMPLE_RATE,
                    size=-16,
                    channels=AUDIO_CHANNELS,
                    buffer=AUDIO_BUFFER,
                )
                info = pygame.mixer.get_init()
            if info is None:
                return False
            if info[1] != -16:
                # Re-open the mixer with the sample format our buffers use.
                pygame.mixer.quit()
                pygame.mixer.init(
                    frequency=AUDIO_SAMPLE_RATE,
                    size=-16,
                    channels=AUDIO_CHANNELS,
                    buffer=AUDIO_BUFFER,
                )
                info = pygame.mixer.get_init()
            if info is None or info[1] != -16:
                return False
            self._sample_rate = int(info[0])
            self._channels = int(info[2])
            return True
        except (pygame.error, OSError):
            return False

    def _render_samples(
        self, tones: list[Tone], wave: str, volume: float
    ) -> bytes:
        """Render a list of frequency sweeps into raw mixer buffer bytes."""
        rate = self._sample_rate
        channels = self._channels
        attack = max(1, int(rate * 0.004))
        release = max(1, int(rate * 0.025))
        mono = array("h")
        phase = 0.0

        for start_freq, end_freq, duration in tones:
            count = max(1, int(round(duration * rate)))
            for index in range(count):
                ratio = index / count
                frequency = start_freq + (end_freq - start_freq) * ratio
                phase += 2.0 * math.pi * frequency / rate
                if wave == "square":
                    value = 1.0 if math.sin(phase) >= 0.0 else -1.0
                elif wave == "triangle":
                    value = (2.0 / math.pi) * math.asin(math.sin(phase))
                elif wave == "saw":
                    value = 2.0 * ((phase / (2.0 * math.pi)) % 1.0) - 1.0
                else:
                    value = math.sin(phase)

                if index < attack:
                    envelope = index / attack
                elif index > count - release:
                    envelope = max(0, count - index) / release
                else:
                    envelope = 1.0
                envelope *= 1.0 - 0.18 * ratio
                sample = int(max(-1.0, min(1.0, value * envelope * volume)) * 32767)
                mono.append(sample)

        if channels <= 1:
            return mono.tobytes()

        interleaved = array("h")
        for sample in mono:
            for _ in range(channels):
                interleaved.append(sample)
        return interleaved.tobytes()

    def _build_sounds(self) -> None:
        """Synthesise every effect into memory."""
        specs: dict[str, tuple[list[Tone], str, float]] = {
            "jump": ([(300.0, 780.0, 0.17)], "square", 0.24),
            "coin": (
                [(988.0, 988.0, 0.055), (1319.0, 1319.0, 0.19)],
                "square",
                0.22,
            ),
            "stomp": ([(260.0, 88.0, 0.12)], "square", 0.28),
            "death": (
                [
                    (523.0, 523.0, 0.11),
                    (392.0, 392.0, 0.11),
                    (330.0, 330.0, 0.12),
                    (262.0, 262.0, 0.16),
                    (196.0, 196.0, 0.28),
                ],
                "square",
                0.24,
            ),
            "victory": (
                [
                    (523.0, 523.0, 0.12),
                    (659.0, 659.0, 0.12),
                    (784.0, 784.0, 0.12),
                    (1047.0, 1047.0, 0.16),
                    (1319.0, 1319.0, 0.42),
                ],
                "square",
                0.24,
            ),
            "powerup": (
                [
                    (392.0, 392.0, 0.06),
                    (523.0, 523.0, 0.06),
                    (659.0, 659.0, 0.06),
                    (784.0, 784.0, 0.06),
                    (1047.0, 1047.0, 0.18),
                ],
                "triangle",
                0.46,
            ),
            "shrink": (
                [
                    (784.0, 784.0, 0.07),
                    (587.0, 587.0, 0.07),
                    (440.0, 320.0, 0.18),
                ],
                "square",
                0.24,
            ),
            "bump": ([(170.0, 105.0, 0.07)], "triangle", 0.5),
            "break": ([(240.0, 70.0, 0.14)], "saw", 0.22),
            "oneup": (
                [
                    (659.0, 659.0, 0.08),
                    (784.0, 784.0, 0.08),
                    (1047.0, 1047.0, 0.08),
                    (1319.0, 1319.0, 0.2),
                ],
                "triangle",
                0.46,
            ),
        }
        for name, (tones, wave, volume) in specs.items():
            cache_key = (self._sample_rate, self._channels, name)
            try:
                buffer = _BUFFER_CACHE.get(cache_key)
                if buffer is None:
                    buffer = self._render_samples(tones, wave, volume)
                    _BUFFER_CACHE[cache_key] = buffer
                sound = pygame.mixer.Sound(buffer=buffer)
                sound.set_volume(self.volume)
                self._sounds[name] = sound
            except (pygame.error, OSError, ValueError):
                continue

    def set_muted(self, muted: bool) -> None:
        """Mute or unmute effects, stopping any sound currently playing."""
        self.muted = bool(muted)
        if self.muted:
            self.stop_all()

    def toggle_mute(self) -> bool:
        """Flip the master mute flag and return the new muted state."""
        self.set_muted(not self.muted)
        return self.muted

    def play(self, name: str) -> None:
        """Play a named effect if audio is available; ignore unknown names."""
        if not self.enabled or self.muted or not self._sounds:
            return
        sound = self._sounds.get(name)
        if sound is not None:
            try:
                sound.play()
            except pygame.error:
                return

    def stop_all(self) -> None:
        """Stop all currently playing effects."""
        for sound in self._sounds.values():
            try:
                sound.stop()
            except pygame.error:
                continue
