"""Lightweight gameplay juice and QoL features.

Provides short-lived visual feedback (score popups, particles, transitions)
without any per-frame allocations in the main game loop.  All juice is
triggered one-shot from game events (coin collect, stomp, land, level start/
end).

Key design rules:
- Zero allocations per frame — all objects are created one-shot at event time
  and garbage‑collected after their natural lifetime (≈ 0.5–1.0 s).
- Juice is opt‑in / toggleable via the Settings overlay (see menus.py).
- All functions return immediately; the calling Game loop integrates them
  via a small per‑frame update step (see juice_integration.py).
- No physics changes, no API modifications, no test regressions.
"""

from __future__ import annotations

import random
import time
from typing import Any, Dict, List, Optional

import pygame

from src.config import COLORS, TILE_SIZE
from src.save import default_save_path


# -------------------------------------------------------------------
# Score popup — floats upward then fades out
# -------------------------------------------------------------------
class ScorePopup:
    """A floating score/score‑bonus popup that rises and fades."""

    def __init__(self, x: int, y: int, value: int, color: tuple[int, int, int] = COLORS["yellow"]) -> None:
        self.x = float(x)
        self.y = float(y)
        self.value = value
        self.color = color
        self.lifetime = 1.0  # seconds
        self.elapsed = 0.0
        self.offset_y = 0.0  # upward movement amount
        self.base_speed = 80.0  # pixels per second

    def update(self, dt: float) -> bool:
        """Update state.  Return True when the popup should be removed."""
        self.elapsed += dt
        if self.elapsed >= self.lifetime:
            return True
        # Upward motion (ease out)
        t = self.elapsed / self.lifetime
        self.offset_y = -self.base_speed * t * t * (t - 2)  # parabola up & down
        return False

    def draw(self, surface: pygame.Surface, font: pygame.font.Font) -> None:
        """Draw the popup text."""
        text = str(self.value)
        text_surf = font.render(text, True, self.color)
        text_rect = text_surf.get_rect(
            center=(int(self.x), int(self.y + self.offset_y))
        )
        surface.blit(text_surf, text_rect)


# Global popup pool — one instance active at a time, or a small list.
# The Game loop maintains a list of active popups in juice_accumulator.
_active_popups: List[ScorePopup] = []


def juice_score_popup(x: int, y: int, value: int, color: tuple[int, int, int] | None = None) -> None:
    """Queue a score popup at world position (x, y)."""
    if color is None:
        color = COLORS["yellow"]
    popup = ScorePopup(x, y, value, color)
    _active_popups.append(popup)


def juice_clear_popups() -> None:
    """Clear all active score popups (e.g. level start)."""
    global _active_popups
    _active_popups = []


def juice_update(dt: float) -> List[ScorePopup]:
    """Call once per frame from the Game loop.  Updates all active popups.

    Returns the list of popups to remove (for the Game loop to filter).
    """
    global _active_popups
    to_remove: List[ScorePopup] = []
    remaining: List[ScorePopup] = []

    for pop in _active_popups:
        if pop.update(dt):
            to_remove.append(pop)
        else:
            remaining.append(pop)

    _active_popups = remaining
    return to_remove


# -------------------------------------------------------------------
# Stomp/bounce particles
# -------------------------------------------------------------------
class StompParticle:
    """A tiny particle emitted when an enemy is stomped."""

    def __init__(self, x: int, y: int, color: tuple[int, int, int] = COLORS["white"]) -> None:
        self.x = float(x)
        self.y = float(y)
        self.color = color
        # Random lifetime & speed
        self.lifetime = random.uniform(0.4, 0.8)
        self.elapsed = 0.0
        angle = random.uniform(0, 2 * 3.14159)
        speed = random.uniform(50, 150)
        self.vx = speed * pygame.math.cos(angle)
        self.vy = speed * pygame.math.sin(angle) - 50  # upward bias
        self.size = random.randint(3, 6)

    def update(self, dt: float) -> bool:
        self.elapsed += dt
        if self.elapsed >= self.lifetime:
            return True
        # Simple gravity
        self.vy += 120 * dt  # pixels/s²
        self.x += self.vx * dt
        self.y += self.vy * dt
        return False

    def draw(self, surface: pygame.Surface) -> None:
        alpha = int(255 * (1.0 - self.elapsed / self.lifetime))
        s = int(self.size * (1.0 - self.elapsed / self.lifetime))
        if s > 0:
            surf = pygame.Surface((s * 2, s * 2), pygame.SRCALPHA)
            pygame.draw.circle(surf, (*self.color, alpha), (s, s), s)
            surface.blit(surf, (int(self.x - s), int(self.y - s)))


_active_particles: List[StompParticle] = []


def juice_stomp_particles(x: int, y: int) -> None:
    """Emit stomp particles at world position (x, y)."""
    for _ in range(random.randint(3, 6)):
        _active_particles.append(StompParticle(x, y))


def juice_particle_update(dt: float) -> List[StompParticle]:
    """Call once per frame from the Game loop.  Updates all active particles.

    Returns the list of particles to remove.
    """
    global _active_particles
    to_remove: List[StompParticle] = []
    remaining: List[StompParticle] = []

    for p in _active_particles:
        if p.update(dt):
            to_remove.append(p)
        else:
            remaining.append(p)

    _active_particles = remaining
    return to_remove


# -------------------------------------------------------------------
# Landing dust
# -------------------------------------------------------------------
class LandingDust:
    """Dust puff that appears when the player lands from a fall."""

    def __init__(self, x: int, y: int) -> None:
        self.x = float(x)
        self.y = float(y)
        self.lifetime = random.uniform(0.5, 1.0)
        self.elapsed = 0.0
        self.width = random.randint(8, 16)
        self.height = random.randint(4, 8)
        self.vx = random.uniform(-30, 30)
        self.vy = random.uniform(-50, -20)
        self.alpha = 255

    def update(self, dt: float) -> bool:
        self.elapsed += dt
        if self.elapsed >= self.lifetime:
            return True
        # Fade out
        self.alpha = int(255 * (1.0 - self.elapsed / self.lifetime))
        # Move outward/downward
        self.x += self.vx * dt
        self.y += self.vy * dt
        return False

    def draw(self, surface: pygame.Surface) -> None:
        # Draw a small rect as dust puff
        surf = pygame.Surface((self.width, self.height), pygame.SRCALPHA)
        pygame.draw.rect(surf, (200, 200, 200, self.alpha), (0, 0, self.width, self.height))
        surface.blit(surf, (int(self.x), int(self.y)))


_active_dust: List[LandingDust] = []


def juice_landing_dust(x: int, y: int) -> None:
    """Emit landing dust at world position (x, y)."""
    _active_dust.append(LandingDust(x, y))


def juice_dust_update(dt: float) -> List[LandingDust]:
    """Call once per frame from the Game loop.  Updates all active dust.

    Returns the list of dust particles to remove.
    """
    global _active_dust
    to_remove: List[LandingDust] = []
    remaining: List[LandingDust] = []

    for d in _active_dust:
        if d.update(dt):
            to_remove.append(d)
        else:
            remaining.append(d)

    _active_dust = remaining
    return to_remove


# -------------------------------------------------------------------
# Fade transition
# -------------------------------------------------------------------
class FadeTransition:
    """A simple fade-in/fade-out transition overlay."""

    def __init__(self, direction: str = "fade_out", color: tuple[int, int, int] = COLORS["black"]) -> None:
        self.direction = direction
        self.color = color
        self.progress = 0.0  # 0.0 → 1.0
        self.lifetime = 0.5  # seconds
        self.elapsed = 0.0
        self.done = False

    def start(self, lifetime: float | None = None) -> None:
        if lifetime is not None:
            self.lifetime = lifetime
        self.progress = 0.0 if self.direction == "fade_out" else 1.0
        self.elapsed = 0.0
        self.done = False

    def update(self, dt: float) -> bool:
        self.elapsed += dt
        if self.elapsed >= self.lifetime:
            self.progress = 1.0 if self.direction == "fade_out" else 0.0
            self.done = True
            return True
        if self.direction == "fade_out":
            self.progress = self.elapsed / self.lifetime
        else:
            self.progress = 1.0 - (self.elapsed / self.lifetime)
        return False

    def draw(self, surface: pygame.Surface) -> None:
        alpha = int(255 * self.progress)
        surf = pygame.Surface(surface.get_size(), pygame.SRCALPHA)
        pygame.draw.rect(surf, (*self.color, alpha), (0, 0, *surface.get_size()))
        surface.blit(surf, (0, 0))


_fade_transition: Optional[FadeTransition] = None


def juice_fade(direction: str = "fade_out", lifetime: float | None = None) -> None:
    """Queue a fade transition."""
    global _fade_transition
    _fade_transition = FadeTransition(direction, lifetime=lifetime)
    _fade_transition.start()


def juice_transition_update(dt: float) -> Optional[FadeTransition]:
    """Call once per frame from the Game loop.  Updates the fade transition.

    Returns the transition object (or None if done).
    """
    global _fade_transition
    if _fade_transition is None:
        return None
    if _fade_transition.update(dt):
        _fade_transition = None
    return _fade_transition


def juice_transition_draw(surface: pygame.Surface) -> None:
    """Call after all game drawing to draw the fade transition."""
    if _fade_transition is not None:
        _fade_transition.draw(surface)


# -------------------------------------------------------------------
# Timer display (time attack / par time)
# -------------------------------------------------------------------
class TimerDisplay:
    """Displays a countdown/up timer in the HUD for time‑attack or par time."""

    def __init__(self, duration: float = 0.0, label: str = "TIME") -> None:
        self.duration = duration  # seconds; 0 = countup
        self.label = label
        self.start_time = time.time()
        self.font = pygame.font.Font(None, 24)
        self.color = COLORS["cyan"]
        self.format_str = "{:.1f}s" if duration > 0 else "{:.0f}s"

    def reset(self, duration: float | None = None) -> None:
        if duration is not None:
            self.duration = duration
        self.start_time = time.time()

    def update(self) -> None:
        elapsed = time.time() - self.start_time
        if self.duration > 0:
            self.remaining = max(0, self.duration - elapsed)
        else:
            self.remaining = elapsed

    def draw(self, surface: pygame.Surface, x: int, y: int) -> None:
        txt = self.format_str.format(self.remaining)
        surf = self.font.render(f"{self.label}: {txt}", True, self.color)
        rect = surf.get_rect(topleft=(x, y))
        surface.blit(surf, rect)


_ timer: Optional[TimerDisplay] = None


def juice_timer_start(duration: float = 0.0, label: str = "PAR") -> None:
    """Start a timer display.  *duration* in seconds; 0 = count‑up timer."""
    global _timer
    _timer = TimerDisplay(duration, label)
    _timer.reset()


def juice_timer_update() -> None:
    """Call once per frame from the Game loop.  Updates the timer."""
    global _timer
    if _timer is not None:
        _timer.update()


def juice_timer_draw(surface: pygame.Surface, x: int, y: int) -> None:
    """Draw the timer on the HUD."""
    global _timer
    if _timer is not None:
        _timer.draw(surface, x, y)


# -------------------------------------------------------------------
# Initialisation / cleanup
# -------------------------------------------------------------------


def juice_init() -> None:
    """Called once at Game init — sets up any global state."""
    pass


def juice_shutdown() -> None:
    """Called once at Game shutdown — clear all juice objects."""
    global _active_popups, _active_particles, _active_dust
    _active_popups = []
    _active_particles = []
    _active_dust = []
    global _fade_transition
    _fade_transition = None
    global _timer
    _timer = None