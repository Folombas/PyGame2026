"""Procedural parallax backgrounds for the different level themes."""

from __future__ import annotations

import math

import pygame

Theme = dict[str, tuple[int, int, int] | int]

THEMES: dict[str, Theme] = {
    "day": {
        "sky_top": (66, 132, 255),
        "sky_bottom": (176, 226, 255),
        "hill_far": (112, 184, 132),
        "hill_near": (58, 148, 86),
        "hill_stripe": (84, 174, 104),
        "cloud": (255, 255, 255),
        "cloud_shade": (214, 236, 255),
        "orb": (255, 240, 168),
        "orb_glow": (255, 250, 212),
        "star": (255, 255, 255),
    },
    "sunset": {
        "sky_top": (236, 104, 92),
        "sky_bottom": (255, 216, 146),
        "hill_far": (182, 96, 112),
        "hill_near": (112, 54, 96),
        "hill_stripe": (212, 122, 118),
        "cloud": (255, 208, 172),
        "cloud_shade": (226, 152, 142),
        "orb": (255, 236, 166),
        "orb_glow": (255, 214, 142),
        "star": (255, 240, 220),
    },
    "night": {
        "sky_top": (12, 20, 56),
        "sky_bottom": (48, 72, 138),
        "hill_far": (34, 46, 98),
        "hill_near": (20, 28, 68),
        "hill_stripe": (54, 68, 126),
        "cloud": (92, 110, 168),
        "cloud_shade": (64, 80, 136),
        "orb": (236, 240, 255),
        "orb_glow": (164, 182, 230),
        "star": (236, 240, 255),
    },
}

_GRADIENT_CACHE: dict[tuple[str, int, int], pygame.Surface] = {}


def _gradient(theme_name: str, width: int, height: int) -> pygame.Surface:
    """Create (and cache) a vertical sky gradient for *theme_name*."""
    key = (theme_name, width, height)
    cached = _GRADIENT_CACHE.get(key)
    if cached is not None:
        return cached
    theme = THEMES[theme_name]
    top = theme["sky_top"]
    bottom = theme["sky_bottom"]
    assert isinstance(top, tuple) and isinstance(bottom, tuple)
    surface = pygame.Surface((width, height))
    for y in range(height):
        ratio = y / max(1, height - 1)
        color = (
            int(top[0] + (bottom[0] - top[0]) * ratio),
            int(top[1] + (bottom[1] - top[1]) * ratio),
            int(top[2] + (bottom[2] - top[2]) * ratio),
        )
        pygame.draw.line(surface, color, (0, y), (width, y))
    _GRADIENT_CACHE[key] = surface
    return surface


def _wrap(value: float, period: float) -> float:
    """Wrap *value* into the half-open interval ``[0, period)``."""
    return value % period


def _draw_cloud(
    surface: pygame.Surface,
    x: float,
    y: float,
    scale: float,
    color: tuple[int, int, int],
    shade: tuple[int, int, int],
) -> None:
    """Draw a chunky pixel-cloud built from rectangles."""
    blocks = (
        (0, 18, 96, 22, color),
        (16, 4, 42, 36, color),
        (48, 10, 32, 30, color),
        (10, 30, 76, 10, shade),
    )
    for bx, by, bw, bh, block_color in blocks:
        pygame.draw.rect(
            surface,
            block_color,
            (
                int(round(x + bx * scale)),
                int(round(y + by * scale)),
                max(1, int(round(bw * scale))),
                max(1, int(round(bh * scale))),
            ),
        )


def _draw_orb(
    surface: pygame.Surface,
    theme_name: str,
    theme: Theme,
    width: int,
) -> None:
    """Draw a sun or moon with a soft glow."""
    orb = theme["orb"]
    glow = theme["orb_glow"]
    assert isinstance(orb, tuple) and isinstance(glow, tuple)
    center = (int(width * 0.82), 92)
    pygame.draw.circle(surface, glow, center, 54)
    pygame.draw.circle(surface, orb, center, 38)
    if theme_name == "night":
        backdrop = theme["sky_top"]
        assert isinstance(backdrop, tuple)
        pygame.draw.circle(surface, backdrop, (center[0] + 16, center[1] - 8), 32)


def _draw_stars(
    surface: pygame.Surface, theme: Theme, width: int, time: float
) -> None:
    """Draw deterministic twinkling stars for the night theme."""
    star = theme["star"]
    assert isinstance(star, tuple)
    for index in range(48):
        x = (index * 137 + 47) % width
        y = (index * 83 + 23) % 280
        blink = 0.45 + 0.55 * (0.5 + 0.5 * math.sin(time * 2.2 + index * 1.7))
        color = (
            int(star[0] * blink),
            int(star[1] * blink),
            int(star[2] * blink),
        )
        radius = 2 if index % 5 == 0 else 1
        pygame.draw.circle(surface, color, (x, y), radius)


def _draw_hill_layer(
    surface: pygame.Surface,
    camera_x: float,
    parallax: float,
    spacing: float,
    peak_height: float,
    color: tuple[int, int, int],
    stripe: tuple[int, int, int],
    width: int,
    height: int,
    phase: float = 0.0,
) -> None:
    """Draw a repeating row of stylised hills at a parallax factor."""
    shift = _wrap(camera_x * parallax + phase, spacing)
    count = int(width / spacing) + 3
    for index in range(-1, count):
        center_x = index * spacing - shift + spacing * 0.5
        half_width = spacing * 0.68
        peak_y = height - peak_height
        points = [
            (int(center_x - half_width), height),
            (int(center_x - half_width * 0.35), int(height - peak_height * 0.72)),
            (int(center_x), int(peak_y)),
            (int(center_x + half_width * 0.35), int(height - peak_height * 0.72)),
            (int(center_x + half_width), height),
        ]
        pygame.draw.polygon(surface, color, points)
        stripe_points = [
            (int(center_x - half_width * 0.08), int(peak_y + peak_height * 0.14)),
            (int(center_x + half_width * 0.26), int(height - peak_height * 0.4)),
            (int(center_x + half_width * 0.02), int(height - peak_height * 0.4)),
        ]
        pygame.draw.polygon(surface, stripe, stripe_points)
    pygame.draw.rect(surface, color, (0, height - 2, width, 2))


def draw_background(
    surface: pygame.Surface,
    camera_x: float,
    theme_name: str = "day",
    time: float = 0.0,
) -> None:
    """Render a scene background that scrolls gently with *camera_x*."""
    if theme_name not in THEMES:
        theme_name = "day"
    theme = THEMES[theme_name]
    width, height = surface.get_size()

    surface.blit(_gradient(theme_name, width, height), (0, 0))
    if theme_name == "night":
        _draw_stars(surface, theme, width, time)
    _draw_orb(surface, theme_name, theme, width)

    cloud = theme["cloud"]
    cloud_shade = theme["cloud_shade"]
    assert isinstance(cloud, tuple) and isinstance(cloud_shade, tuple)
    cloud_period = width + 300.0
    for index in range(6):
        base_x = index * 218.0 + 40.0
        x = _wrap(base_x - camera_x * 0.12 - time * 5.0, cloud_period) - 150.0
        y = 42.0 + (index * 47) % 118
        scale = 0.72 + (index % 3) * 0.16
        _draw_cloud(surface, x, y, scale, cloud, cloud_shade)

    hill_far = theme["hill_far"]
    hill_near = theme["hill_near"]
    hill_stripe = theme["hill_stripe"]
    assert isinstance(hill_far, tuple)
    assert isinstance(hill_near, tuple)
    assert isinstance(hill_stripe, tuple)
    _draw_hill_layer(
        surface,
        camera_x,
        0.20,
        360.0,
        170.0,
        hill_far,
        hill_stripe,
        width,
        height,
    )
    _draw_hill_layer(
        surface,
        camera_x,
        0.42,
        280.0,
        112.0,
        hill_near,
        hill_stripe,
        width,
        height,
        phase=90.0,
    )


def menu_camera_x(time: float) -> float:
    """Convenience camera position for an automatically panning menu backdrop."""
    return _wrap(time * 28.0, 700.0)


__all__ = ["THEMES", "draw_background", "menu_camera_x"]
