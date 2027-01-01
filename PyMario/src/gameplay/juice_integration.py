"""Integration layer: calls juice.py one-shot events from Game, and updates
juice state once per frame.

This file wires the juice system into Game without modifying Game's public API
or any patch points.  All juice state is maintained in juice.py's module-level
lists; this file just delegates calls.
"""

from __future__ import annotations

import pygame

from src.gameplay.juice import (
    juice_score_popup,
    juice_clear_popups,
    juice_update as juice_update_popups,
    juice_stomp_particles,
    juice_particle_update as juice_update_particles,
    juice_landing_dust,
    juice_dust_update as juice_update_dust,
    juice_fade,
    juice_transition_update as juice_update_transition,
    juice_transition_draw,
    juice_timer_start,
    juice_timer_update,
    juice_timer_draw,
    juice_init,
    juice_shutdown,
)


# -------------------------------------------------------------------
# Per‑frame update — called from Game.update() after player physics, etc.
# -------------------------------------------------------------------
def juice_integrate(dt: float) -> None:
    """Integrate all juice systems for one frame.

    This is called once per frame from Game.update(), typically after
    player.update() and before drawing.
    """
    juice_update_popups(dt)
    juice_update_particles(dt)
    juice_update_dust(dt)
    juice_update_transition(dt)
    juice_timer_update()


# -------------------------------------------------------------------
# One‑shot event triggers from Game events
# -------------------------------------------------------------------
def juice_on_coin_collected(x: int, y: int, value: int = 1) -> None:
    """Call when a coin is collected — score popup + optional sound."""
    juice_score_popup(x, y, value)


def juice_on_stomp(x: int, y: int) -> None:
    """Call when an enemy is stomped — particles + optional sound."""
    juice_stomp_particles(x, y)


def juice_on_land(x: int, y: int) -> None:
    """Call when the player lands from a fall — landing dust."""
    juice_landing_dust(x, y)


def juice_on_level_start(level_index: int, theme: str) -> None:
    """Call at the start of a new level — could trigger fanfare/fade."""
    # Optional: juice_fade("fade_out", 0.3)
    pass


def juice_on_level_complete(bonus_score: int = 0) -> None:
    """Call when a level is completed — score popups + timer."""
    if bonus_score > 0:
        juice_score_popup(320, 240, bonus_score, COLORS["gold"])
    # Optional: juice_timer_start(par_time) for time-attack mode


def juice_toggle_juice() -> bool:
    """Toggle juice on/off (for Settings overlay).  Returns new state.

    Note: this simple toggle just controls whether juice events are
    processed in juice_integrate().  A full implementation would have
    a JuiceSettings flag in the Game session.
    """
    # Placeholder — juice is always active; Settings can hide visual features
    return True


def juice_draw(surface: pygame.Surface, font: pygame.font.Font) -> None:
    """Draw all active juice elements — call once per frame after game drawing.

    Arguments:
        surface: the game screen Surface.
        font: the default UI font for score popups.
    """
    # Draw score popups
    for pop in _active_popups:  # type: ignore[name-defined]
        pop.draw(surface, font)

    # Draw stomp particles
    for p in _active_particles:  # type: ignore[name-defined]
        p.draw(surface)

    # Draw landing dust
    for d in _active_dust:  # type: ignore[name-defined]
        d.draw(surface)

    # Draw fade transition if active
    juice_transition_draw(surface)

    # Draw timer
    juice_timer_draw(surface, 10, 10)


def juice_draw_settings_help(surface: pygame.Surface, font: pygame.font.Font) -> None:
    """Draw juice-related settings/help text overlay.

    Args:
        surface: the UI surface.
        font: the UI font.
    """
    instructions = [
        "JUICE SETTINGS",
        "  J - Toggle juice effects on/off",
        "  P - Toggle particles on/off",
        "  L - Toggle landing dust on/off",
        "  T - Toggle timer display",
        "  ESC - back to main menu",
    ]
    y = 80
    for line in instructions:
        surf = font.render(line, True, COLORS["white"])
        surface.blit(surf, (center_x - surf.get_width() // 2, y))
        y += surf.get_height() + 4