"""Runtime asset loader for progress badge icons.

Provides ``load_badge_icon()`` which returns a ``pygame.Surface`` for a given
achievement/daily/reward ID.  Behaviour:

1. Tries to load a local PNG from ``tools/assets/generated/<id>.png`` (or
   ``assets/progress/icons/<id>.png`` if the former is absent).
2. If no local file is present, falls back to a procedural generation function
   that draws a simple colored square with simple shape — no network, no
   crash, no runtime dependencies beyond ``pygame``.
3. The result is cached so the image is only loaded/generated once.

This means the dev-time ``tools/assets/generate_progress_icons.py`` script can
generate PNGs, but the game never requires them and never makes network calls.
"""
from __future__ import annotations

import os
from pathlib import Path

import pygame

from src.config import ASSETS_DIR

# -------------------------------------------------------------------
# Paths
# -------------------------------------------------------------------
# Dev-time generated icons (placed by generate_progress_icons.py)
_GENERATED_ICONS_DIR = Path(__file__).resolve().parent.parent / "tools" / "assets" / "generated"

# User-/project-override icons directory (e.g. for custom replacements)
_PROJECT_ICONS_DIR = Path(ASSETS_DIR) / "progress" / "icons" if ASSETS_DIR else Path()

# In-memory cache: id -> pygame.Surface
_ICON_CACHE: dict[str, pygame.Surface] = {}


# -------------------------------------------------------------------
# Colours / procedural fallback
# -------------------------------------------------------------------
# Simple colour mapping for procedural icon generation
_BADGE_COLOURS: dict[str, tuple[int, int, int]] = {
    "collect_100_coins": (255, 215, 0),   # gold
    "stomp_50_enemies": (180, 100, 50),   # brown-maroon
    "climb_50_vines": (50, 150, 50),      # green
    "score_bonus_100": (255, 215, 0),     # gold star
    "extra_life_cap": (255, 100, 50),     # red mushroom
    "badge_vine_master": (255, 215, 0),   # gold vine wreath
    "daily_challenge": (255, 255, 100),   # sun-moon yellow


def _procedural_icon(id_string: str, size: int = 32) -> pygame.Surface:
    """Generate a simple placeholder badge icon procedurally.

    This is the guaranteed-offline fallback when no PNG file is found.
    The icon is a coloured square with a simple letter/initial in the
    centre, suitable for small 32x32 or 64x64 display.
    """
    colour = _BADGE_COLOURS.get(id_string, (180, 180, 180))

    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    # Draw a filled rectangle with the badge colour
    pygame.draw.rect(surface, colour, (0, 0, size, size), border_radius=8)
    # Draw an initial letter
    font_size = max(1, size // 2)
    try:
        font = pygame.font.get_default_font()
        font = pygame.font.Font(font, font_size)
        # Use a simple initial based on the ID string
        initial = id_string[0].upper()
        text_surface = font.render(initial, True, (255, 255, 255))
        text_rect = text_surface.get_rect(
            center=(size // 2, size // 2)
        )
        surface.blit(text_surface, text_rect)
    except Exception:
        # Last-resort: just a coloured square
        pass

    return surface


# -------------------------------------------------------------------
# Public API
# -------------------------------------------------------------------


def load_badge_icon(id_string: str, size: int = 32) -> pygame.Surface | None:
    """Load a badge icon for *id_string*, size *size* pixels.

    Search order:

    1. Return cached surface if already loaded (same *id_string* and *size*).
    2. Load from ``tools/assets/generated/<id>.png`` if it exists.
    3. Load from ``assets/progress/icons/<id>.png`` if it exists (user override).
    4. Fall back to procedural generation (always succeeds, offline).

    Returns ``None`` only if *id_string* is empty/None.

    The cache is populated on first load; subsequent calls are O(1) dict look-ups
    with no filesystem or computation overhead.
    """
    if not id_string:
        return None

    cache_key = (id_string, size)
    if cache_key in _ICON_CACHE:
        return _ICON_CACHE[cache_key]

    # Try loaded generated PNG first
    generated_path = Path(_GENERATED_ICONS_DIR) / f"{id_string}.png"
    if generated_path.is_file():
        try:
            surf = pygame.image.load(str(generated_path)).convert_alpha()
            # Scale if requested size differs from loaded size
            if surf.get_width() != size or surf.get_height() != size:
                surf = pygame.transform.scale(surf, (size, size))
            _ICON_CACHE[cache_key] = surf
            return surf
        except Exception:
            # Fall through to next source if load fails
            pass

    # Try user/project override PNG
    project_path = Path(_PROJECT_ICONS_DIR) / f"{id_string}.png"
    if project_path.is_file():
        try:
            surf = pygame.image.load(str(project_path)).convert_alpha()
            if surf.get_width() != size or surf.get_height() != size:
                surf = pygame.transform.scale(surf, (size, size))
            _ICON_CACHE[cache_key] = surf
            return surf
        except Exception:
            pass

    # Procedural fallback — always succeeds, no network
    surf = _procedural_icon(id_string, size)
    _ICON_CACHE[cache_key] = surf
    return surf


# -------------------------------------------------------------------
# Cache invalidation / clearing (for dev-time use after regeneration)
# -------------------------------------------------------------------


def clear_icon_cache() -> None:
    """Clear the in-memory icon cache.

    Call this after regenerating icons dev-time so the game picks up the
    new PNGs on the next render cycle.
    """
    _ICON_CACHE.clear()