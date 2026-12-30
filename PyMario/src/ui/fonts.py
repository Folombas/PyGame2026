"""Cached font helpers and shadowed text rendering."""

from __future__ import annotations

from functools import lru_cache

import pygame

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

    if not pygame.font.get_init():
        pygame.font.init()
    path = pygame.font.match_font(_FONT_PATHS, bold=bold)
    if path:
        font = pygame.font.Font(path, size)
    else:
        font = pygame.font.Font(None, size)
    font.set_bold(bold)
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
