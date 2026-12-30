"""Cached font helpers and shadowed text rendering."""

from __future__ import annotations

from functools import lru_cache

import pygame

from src.assets import load_font

_FONT_PATHS = "dejavusans,liberationsans,notosans,arial"
_FONT_CACHE: dict[tuple[int, bool], pygame.font.Font] = {}


@lru_cache(maxsize=1024)
def _render_text(
    font: pygame.font.Font, text: str, color: tuple[int, int, int]
) -> pygame.Surface:
    """Render *text* once and reuse the surface for identical requests."""
    return font.render(text, True, color)


def get_font(size: int, bold: bool = False) -> pygame.font.Font:
    """Return a cached system font with a safe built-in fallback."""
    key = (size, bold)
    cached = _FONT_CACHE.get(key)
    if cached is not None:
        return cached

    try:
        path = pygame.font.match_font(_FONT_PATHS, bold=bold)
    except (pygame.error, OSError):
        path = None
    font = load_font(path, size, bold=bold, fallback_names=_FONT_PATHS)
    _FONT_CACHE[key] = font
    return font


def draw_text(
    surface: pygame.Surface,
    text: str,
    font: pygame.font.Font,
    color: tuple[int, int, int],
    position: tuple[int, int],
    *,
    anchor: str = "topleft",
    shadow: tuple[int, int, int] | None = None,
    shadow_offset: tuple[int, int] = (2, 2),
) -> pygame.Rect:
    """Render *text* with an optional drop shadow and return its rect."""
    image = _render_text(font, text, tuple(color))
    rect = image.get_rect()
    setattr(rect, anchor, position)
    if shadow is not None:
        shadow_image = _render_text(font, text, tuple(shadow))
        surface.blit(shadow_image, rect.move(*shadow_offset))
    surface.blit(image, rect)
    return rect
