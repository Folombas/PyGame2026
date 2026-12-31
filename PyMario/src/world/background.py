"""Procedural parallax backgrounds for the different level themes."""

from __future__ import annotations

import math

import pygame

Theme = dict[str, tuple[int, int, int] | int]

THEME_LABELS: dict[str, str] = {
    "day": "Grasslands",
    "sunset": "Sunset",
    "night": "Midnight",
    "desert": "Desert",
    "jungle": "Jungle",
}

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
    "desert": {
        "sky_top": (246, 132, 78),
        "sky_bottom": (255, 224, 160),
        "dune_far": (238, 190, 112),
        "dune_near": (208, 146, 70),
        "dune_shade": (178, 116, 54),
        "dune_light": (255, 216, 142),
        "cactus": (74, 122, 68),
        "cactus_dark": (42, 82, 48),
        "mesa": (196, 126, 92),
        "mesa_shade": (158, 96, 74),
        "orb": (255, 248, 210),
        "orb_glow": (255, 226, 150),
        "cloud": (255, 238, 208),
        "cloud_shade": (240, 196, 150),
    },
    "jungle": {
        "sky_top": (14, 74, 68),
        "sky_bottom": (112, 188, 112),
        "canopy_far": (34, 118, 84),
        "canopy_mid": (20, 92, 64),
        "canopy_near": (10, 62, 46),
        "leaf": (52, 148, 82),
        "leaf_light": (124, 206, 104),
        "leaf_dark": (18, 82, 52),
        "vine": (24, 76, 44),
        "trunk": (92, 62, 32),
        "orb": (236, 255, 196),
        "orb_glow": (164, 226, 136),
        "cloud": (190, 232, 170),
        "cloud_shade": (120, 186, 124),
    },
}

_GRADIENT_CACHE: dict[tuple[str, int, int], pygame.Surface] = {}
# Repeating parallax patterns for the newer themes are rendered once and
# blitted with wrap-around; this avoids re-tessellating foliage/dunes per frame.
_LAYER_CACHE: dict[tuple[str, str, int, int], pygame.Surface] = {}
_LAYER_CLIPS: dict[tuple[str, str, int, int], pygame.Rect] = {}
_GRADIENT_CACHE_LIMIT = 16
_LAYER_CACHE_LIMIT = 12
_LAYER_PERIOD = 960
_LAYER_COLORKEY = (255, 0, 255)

_STAR_COUNT = 48
_STAR_RADII = tuple(2 if index % 5 == 0 else 1 for index in range(_STAR_COUNT))
_STAR_COLOR_LUTS: dict[
    tuple[int, int, int], tuple[tuple[int, int, int], ...]
] = {}
_STAR_LEVELS = 32

_FIREFLY_COUNT = 16
_FIREFLY_RADII = tuple(
    3 if index % 4 == 0 else 2 for index in range(_FIREFLY_COUNT)
)
_FIREFLY_COLORS: tuple[tuple[int, int, int], ...] = tuple(
    (
        int(150 + 80 * (step / (_STAR_LEVELS - 1))),
        int(220 + 30 * (step / (_STAR_LEVELS - 1))),
        int(110 + 60 * (step / (_STAR_LEVELS - 1))),
    )
    for step in range(_STAR_LEVELS)
)


def _cache_put(
    cache: dict, key: object, value: object, limit: int
) -> None:
    """Insert *value* into *cache*, evicting the oldest entry at the cap."""
    if len(cache) >= limit:
        cache.pop(next(iter(cache)), None)
    cache[key] = value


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
    _cache_put(_GRADIENT_CACHE, key, surface, _GRADIENT_CACHE_LIMIT)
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


def _star_color_lut(
    star: tuple[int, int, int]
) -> tuple[tuple[int, int, int], ...]:
    """Return cached brightness steps for a star colour."""
    lut = _STAR_COLOR_LUTS.get(star)
    if lut is None:
        if len(_STAR_COLOR_LUTS) >= 4:
            _STAR_COLOR_LUTS.clear()
        lut = tuple(
            (
                int(star[0] * (0.45 + 0.55 * (step / (_STAR_LEVELS - 1)))),
                int(star[1] * (0.45 + 0.55 * (step / (_STAR_LEVELS - 1)))),
                int(star[2] * (0.45 + 0.55 * (step / (_STAR_LEVELS - 1)))),
            )
            for step in range(_STAR_LEVELS)
        )
        _STAR_COLOR_LUTS[star] = lut
    return lut


def _draw_stars(
    surface: pygame.Surface, theme: Theme, width: int, time: float
) -> None:
    """Draw deterministic twinkling stars for the night theme."""
    star = theme["star"]
    assert isinstance(star, tuple)
    lut = _star_color_lut(star)
    for index in range(_STAR_COUNT):
        x = (index * 137 + 47) % width
        y = (index * 83 + 23) % 280
        pulse = 0.5 + 0.5 * math.sin(time * 2.2 + index * 1.7)
        color = lut[min(_STAR_LEVELS - 1, int(pulse * (_STAR_LEVELS - 1)))]
        pygame.draw.circle(surface, color, (x, y), _STAR_RADII[index])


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


def _build_desert_layer(kind: str, width: int, height: int) -> pygame.Surface:
    """Build a seamless desert parallax strip (far mesas/dunes or near dunes)."""
    theme = THEMES["desert"]
    far = theme["dune_far"]
    near = theme["dune_near"]
    shade = theme["dune_shade"]
    light = theme["dune_light"]
    mesa = theme["mesa"]
    mesa_shade = theme["mesa_shade"]
    cactus = theme["cactus"]
    cactus_dark = theme["cactus_dark"]
    assert all(
        isinstance(c, tuple)
        for c in (far, near, shade, light, mesa, mesa_shade, cactus, cactus_dark)
    )
    layer = pygame.Surface((width, height))
    layer.fill(_LAYER_COLORKEY)
    layer.set_colorkey(_LAYER_COLORKEY)
    if kind == "far":
        # Flat-topped mesas sitting on the horizon.
        for start, top, span in ((70, height - 210, 150), (300, height - 176, 110)):
            pygame.draw.rect(
                layer, mesa, (start, top, span, height - top)
            )
            pygame.draw.rect(
                layer, mesa_shade, (start + span - 26, top, 26, height - top)
            )
            pygame.draw.rect(layer, mesa_shade, (start, top, span, 10))
        # Seamless rolling dunes: sine curve periodic over the strip width.
        points = [(0, height)]
        for x in range(0, width + 1, 16):
            wave = math.sin(x / width * math.tau) * 46.0
            wave2 = math.sin(x / width * math.tau * 3.0 + 0.8) * 14.0
            points.append((x, int(height - 132 + wave + wave2)))
        points.append((width, height))
        pygame.draw.polygon(layer, far, points)
        for x in range(24, width, 74):
            y = int(height - 118 + math.sin(x / width * math.tau) * 30.0)
            pygame.draw.rect(layer, light, (x, y, 22, 4))
            pygame.draw.rect(layer, light, (x + 6, y + 12, 14, 3))
    else:
        points = [(0, height)]
        for x in range(0, width + 1, 16):
            wave = math.sin(x / width * math.tau + 2.2) * 38.0
            wave2 = math.sin(x / width * math.tau * 2.0) * 16.0
            points.append((x, int(height - 98 + wave + wave2)))
        points.append((width, height))
        pygame.draw.polygon(layer, near, points)
        # Dune crest highlights.
        for x in range(30, width, 96):
            y = int(height - 82 + math.sin(x / width * math.tau + 2.2) * 20.0)
            pygame.draw.rect(layer, light, (x, y, 34, 4))
            pygame.draw.rect(layer, shade, (x + 44, y + 16, 18, 3))
        # Saguaro silhouettes on the near dunes.
        for cx in (60, 214, 378):
            base_y = height - 86
            pygame.draw.rect(layer, cactus_dark, (cx - 6, base_y - 62, 12, 68))
            pygame.draw.rect(layer, cactus, (cx - 4, base_y - 58, 8, 62))
            pygame.draw.rect(layer, cactus_dark, (cx - 24, base_y - 44, 8, 26))
            pygame.draw.rect(layer, cactus_dark, (cx - 24, base_y - 44, 22, 8))
            pygame.draw.rect(layer, cactus_dark, (cx + 16, base_y - 54, 8, 36))
            pygame.draw.rect(layer, cactus_dark, (cx + 2, base_y - 54, 22, 8))
    return layer


def _build_jungle_layer(kind: str, width: int, height: int) -> pygame.Surface:
    """Build a seamless jungle parallax strip (canopy, palms or foreground)."""
    theme = THEMES["jungle"]
    far = theme["canopy_far"]
    mid = theme["canopy_mid"]
    near = theme["canopy_near"]
    leaf = theme["leaf"]
    leaf_light = theme["leaf_light"]
    leaf_dark = theme["leaf_dark"]
    vine = theme["vine"]
    trunk = theme["trunk"]
    assert all(
        isinstance(c, tuple)
        for c in (far, mid, near, leaf, leaf_light, leaf_dark, vine, trunk)
    )
    layer = pygame.Surface((width, height))
    layer.fill(_LAYER_COLORKEY)
    layer.set_colorkey(_LAYER_COLORKEY)
    if kind == "far":
        # Distant misty tree crowns along the horizon.
        for x in range(0, width, 64):
            r = 44 + (x // 64 % 3) * 10
            cy = height - 118 - (x // 64 % 2) * 18
            pygame.draw.circle(layer, far, (x + 20, cy), r)
            pygame.draw.circle(layer, far, (x + 62, cy + 12), r - 8)
        pygame.draw.rect(layer, far, (0, height - 118, width, 118))
    elif kind == "mid":
        # Denser mid canopy with trunks rising from mist.
        for x in range(20, width, 120):
            pygame.draw.rect(layer, mid, (x, height - 176, 22, 176))
            pygame.draw.rect(layer, trunk, (x + 5, height - 150, 6, 150))
            crown_y = height - 186
            for ox, oy, r in ((0, 0, 46), (40, -14, 38), (-38, 8, 36), (16, -34, 34)):
                pygame.draw.circle(layer, mid, (x + 11 + ox, crown_y + oy), r)
        pygame.draw.rect(layer, mid, (0, height - 96, width, 96))
    else:
        # Foreground palm fronds, broad leaves and hanging vines.
        for x in (28, 188, 344, 452):
            base_y = height
            top_y = height - 170
            pygame.draw.rect(layer, trunk, (x - 5, top_y, 10, base_y - top_y))
            for angle in (-2.6, -2.1, -1.6, -1.1, -0.5):
                ex = x + int(math.cos(angle) * 64)
                ey = top_y + int(math.sin(angle) * 38)
                pygame.draw.line(layer, leaf_dark, (x, top_y), (ex, ey), 8)
                pygame.draw.line(layer, leaf, (x, top_y), (ex, ey), 4)
                pygame.draw.circle(layer, leaf_light, (ex, ey), 4)
        for x in (104, 268, 412):
            for y in range(0, height - 150, 26):
                pygame.draw.rect(layer, vine, (x + (y // 26 % 2) * 6, y + 90, 4, 24))
            pygame.draw.rect(layer, leaf, (x - 12, 60, 30, 8))
            pygame.draw.rect(layer, leaf, (x + 4, 84, 26, 8))
        # Leafy bottom border framing the playfield.
        for x in range(0, width, 48):
            pygame.draw.ellipse(layer, leaf_dark, (x - 10, height - 44, 64, 54))
            pygame.draw.ellipse(layer, leaf, (x + 4, height - 38, 38, 32))
    return layer


def _layer_entry(
    theme_name: str, kind: str, height: int
) -> tuple[pygame.Surface, pygame.Rect]:
    """Return a cached repeating layer and the bounds of its drawn pixels."""
    key = (theme_name, kind, _LAYER_PERIOD, height)
    cached = _LAYER_CACHE.get(key)
    if cached is not None:
        clip = _LAYER_CLIPS.get(key)
        if clip is None:
            clip = cached.get_bounding_rect()
            _LAYER_CLIPS[key] = clip
        return cached, clip
    if theme_name == "desert":
        layer = _build_desert_layer(kind, _LAYER_PERIOD, height)
    else:
        layer = _build_jungle_layer(kind, _LAYER_PERIOD, height)
    clip = layer.get_bounding_rect()
    if clip.width == 0 or clip.height == 0:
        clip = layer.get_rect()
    if len(_LAYER_CACHE) >= _LAYER_CACHE_LIMIT:
        oldest = next(iter(_LAYER_CACHE))
        _LAYER_CACHE.pop(oldest, None)
        _LAYER_CLIPS.pop(oldest, None)
    _LAYER_CACHE[key] = layer
    _LAYER_CLIPS[key] = clip
    return layer, clip


def _layer(theme_name: str, kind: str, height: int) -> pygame.Surface:
    """Return a cached repeating parallax pattern for the active theme."""
    return _layer_entry(theme_name, kind, height)[0]


def _blit_layer(
    surface: pygame.Surface,
    layer: pygame.Surface,
    camera_x: float,
    parallax: float,
    clip: pygame.Rect | None = None,
) -> None:
    """Blit a cached repeating layer at a parallax offset without allocation.

    Only the horizontally visible source span and the non-key vertical bounds
    are blitted, which avoids processing off-screen and transparent pixels
    twice per wrap.
    """
    period = layer.get_width()
    shift = _wrap(camera_x * parallax, period)
    width = surface.get_width()
    src_top = clip.top if clip is not None else 0
    src_height = clip.height if clip is not None else layer.get_height()
    x = -int(shift)
    while x < width:
        dest_x = max(0, x)
        src_x = dest_x - x
        span = min(period - src_x, width - dest_x)
        if span > 0:
            surface.blit(
                layer,
                (dest_x, src_top),
                (src_x, src_top, span, src_height),
            )
        x += period


def _draw_fireflies(
    surface: pygame.Surface, width: int, height: int, time: float
) -> None:
    """Draw a handful of softly pulsing jungle fireflies."""
    span = max(1, height - 220)
    for index in range(_FIREFLY_COUNT):
        x = int((index * 157 + 61 + math.sin(time * 0.4 + index) * 26) % width)
        y = int(130 + (index * 97) % span + math.sin(time * 1.3 + index) * 14)
        glow = 0.5 + 0.5 * math.sin(time * 3.0 + index * 1.9)
        step = min(_STAR_LEVELS - 1, int(glow * (_STAR_LEVELS - 1)))
        pygame.draw.circle(
            surface,
            _FIREFLY_COLORS[step],
            (x, y),
            _FIREFLY_RADII[index],
        )


def _draw_themed_background(
    surface: pygame.Surface,
    theme_name: str,
    theme: Theme,
    camera_x: float,
    time: float,
    width: int,
    height: int,
) -> None:
    """Render the cached-layer backgrounds for desert and jungle themes."""
    if theme_name == "desert":
        # Warm sun plus a few thin haze bands.
        orb = theme["orb"]
        glow = theme["orb_glow"]
        assert isinstance(orb, tuple) and isinstance(glow, tuple)
        pygame.draw.circle(surface, glow, (int(width * 0.78), 128), 74)
        pygame.draw.circle(surface, orb, (int(width * 0.78), 128), 52)
        far_layer, far_clip = _layer_entry("desert", "far", height)
        near_layer, near_clip = _layer_entry("desert", "near", height)
        _blit_layer(surface, far_layer, camera_x, 0.14, far_clip)
        _blit_layer(surface, near_layer, camera_x, 0.34, near_clip)
        return

    # Jungle: a soft sun glimpsed through the canopy and drifting fireflies.
    orb = theme["orb"]
    glow = theme["orb_glow"]
    assert isinstance(orb, tuple) and isinstance(glow, tuple)
    pygame.draw.circle(surface, glow, (int(width * 0.76), 96), 68)
    pygame.draw.circle(surface, orb, (int(width * 0.76), 96), 42)
    far_layer, far_clip = _layer_entry("jungle", "far", height)
    mid_layer, mid_clip = _layer_entry("jungle", "mid", height)
    near_layer, near_clip = _layer_entry("jungle", "near", height)
    _blit_layer(surface, far_layer, camera_x, 0.10, far_clip)
    _blit_layer(surface, mid_layer, camera_x, 0.24, mid_clip)
    _blit_layer(surface, near_layer, camera_x, 0.46, near_clip)
    _draw_fireflies(surface, width, height, time)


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
    if theme_name in ("desert", "jungle"):
        _draw_themed_background(
            surface, theme_name, theme, camera_x, time, width, height
        )
        return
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


__all__ = ["THEMES", "THEME_LABELS", "draw_background", "menu_camera_x"]
