"""Safe optional asset loaders with procedural fallbacks.

The game ships with no external asset files: sprites, tiles, backgrounds and
audio are generated in code. These helpers are the single safe gateway for an
optional local override (image, font or sound). Any missing, unreadable or
corrupt file silently falls back to generated content instead of crashing.
"""

from __future__ import annotations

from pathlib import Path

import pygame

_DEFAULT_FONT_NAMES = "dejavusans,liberationsans,notosans,arial"
_DEFAULT_IMAGE_SIZE = (32, 32)
_DEFAULT_IMAGE_COLOR = (226, 48, 42)
_DEFAULT_IMAGE_ACCENT = (255, 208, 48)

_IMAGE_CACHE: dict[
    tuple[
        str,
        int,
        tuple[int, int] | None,
        tuple[int, int, int],
        tuple[int, int, int],
    ],
    pygame.Surface,
] = {}
_FONT_CACHE: dict[tuple[str, int, bool], pygame.font.Font] = {}
_SOUND_CACHE: dict[tuple[str, int, int, int], pygame.mixer.Sound | None] = {}


def _file_stamp(path: Path) -> int:
    """Return a cheap cache-busting stamp for *path* (0 when unavailable)."""
    try:
        return path.stat().st_mtime_ns
    except OSError:
        return 0


def _looks_like_font_file(path: Path) -> bool:
    """Cheaply validate an SFNT/OpenType file before handing it to SDL_ttf.

    Some pygame-ce/SDL_ttf builds segfault on arbitrary garbage passed to
    ``pygame.font.Font``. Checking the header and table directory rejects
    truncated or non-font files safely. Returns ``False`` on any problem.
    """
    try:
        if path.stat().st_size < 12 or path.stat().st_size > 32 * 1024 * 1024:
            return False
        data = path.read_bytes()
    except OSError:
        return False
    if len(data) < 12:
        return False
    if data[:4] not in (b"\x00\x01\x00\x00", b"OTTO", b"true", b"typ1"):
        return False
    num_tables = int.from_bytes(data[4:6], "big")
    if num_tables <= 0 or num_tables > 128:
        return False
    directory_end = 12 + num_tables * 16
    if directory_end > len(data):
        return False
    tags: set[bytes] = set()
    for index in range(num_tables):
        entry = 12 + index * 16
        tag = data[entry : entry + 4]
        offset = int.from_bytes(data[entry + 8 : entry + 12], "big")
        length = int.from_bytes(data[entry + 12 : entry + 16], "big")
        if length == 0 or offset > len(data) or offset + length > len(data):
            return False
        tags.add(tag)
    # Minimal tables every usable TrueType/OpenType font must contain.
    return {b"head", b"cmap", b"maxp"} <= tags


def _make_opaque(surface: pygame.Surface) -> pygame.Surface:
    """Convert *surface* for blitting when a display is available."""
    if pygame.display.get_surface() is None:
        return surface
    try:
        return surface.convert_alpha()
    except pygame.error:
        return surface


def procedural_placeholder(
    size: tuple[int, int] = _DEFAULT_IMAGE_SIZE,
    color: tuple[int, int, int] = _DEFAULT_IMAGE_COLOR,
    accent: tuple[int, int, int] = _DEFAULT_IMAGE_ACCENT,
) -> pygame.Surface:
    """Draw a small checkerboard used when an image cannot be loaded."""
    width, height = int(size[0]), int(size[1])
    if width <= 0 or height <= 0:
        raise ValueError("Fallback image dimensions must be positive")
    surface = pygame.Surface((width, height), pygame.SRCALPHA)
    surface.fill((*color, 255))
    cell = max(4, min(width, height) // 4)
    for y in range(0, height, cell):
        for x in range(0, width, cell):
            if ((x // cell) + (y // cell)) % 2 == 0:
                pygame.draw.rect(
                    surface,
                    (*accent, 255),
                    pygame.Rect(x, y, cell, cell).clip(surface.get_rect()),
                )
    return _make_opaque(surface)


def load_image(
    path: str | Path | None,
    *,
    size: tuple[int, int] | None = None,
    fallback_size: tuple[int, int] = _DEFAULT_IMAGE_SIZE,
    fallback_color: tuple[int, int, int] = _DEFAULT_IMAGE_COLOR,
    fallback_accent: tuple[int, int, int] = _DEFAULT_IMAGE_ACCENT,
) -> pygame.Surface:
    """Load an image if possible, otherwise return a procedural placeholder.

    ``size`` (when given) scales either the loaded image or the placeholder to
    exactly ``(width, height)``. Results are cached by path, file stamp and
    target size so repeated draws do not hit the filesystem.
    """
    if size is not None and (size[0] <= 0 or size[1] <= 0):
        raise ValueError("Requested image dimensions must be positive")
    if fallback_size[0] <= 0 or fallback_size[1] <= 0:
        raise ValueError("Fallback image dimensions must be positive")

    key_path = Path(path).expanduser() if path is not None else Path("")
    stamp = _file_stamp(key_path) if path is not None else 0
    cache_key = (
        str(key_path),
        stamp,
        None if size is None else (int(size[0]), int(size[1])),
        tuple(fallback_color),
        tuple(fallback_accent),
    )
    cached = _IMAGE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    image: pygame.Surface | None = None
    if path is not None and key_path.is_file():
        try:
            loaded = pygame.image.load(str(key_path))
            if pygame.display.get_surface() is not None:
                try:
                    loaded = loaded.convert_alpha()
                except pygame.error:
                    pass
            image = loaded
        except (pygame.error, OSError, ValueError):
            image = None

    if image is None:
        target = size if size is not None else fallback_size
        image = procedural_placeholder(
            target, fallback_color, fallback_accent
        )
    elif size is not None:
        try:
            image = pygame.transform.smoothscale(image, size)
        except (pygame.error, ValueError):
            image = procedural_placeholder(
                size, fallback_color, fallback_accent
            )

    _IMAGE_CACHE[cache_key] = image
    return image


def load_font(
    path: str | Path | None,
    size: int,
    *,
    bold: bool = False,
    fallback_names: str = _DEFAULT_FONT_NAMES,
) -> pygame.font.Font:
    """Load a font from *path* and fall back to system/built-in fonts.

    Invalid or missing files never raise: the next candidate is tried, ending
    with pygame's built-in default font.
    """
    size = max(1, int(size))
    if not pygame.font.get_init():
        pygame.font.init()

    key_path = Path(path).expanduser() if path is not None else None
    stamp = _file_stamp(key_path) if key_path is not None else 0
    cache_key = (f"{key_path}|{stamp}" if key_path is not None else "", size, bold)
    cached = _FONT_CACHE.get(cache_key)
    if cached is not None:
        return cached

    font: pygame.font.Font | None = None
    if key_path is not None and _looks_like_font_file(key_path):
        try:
            font = pygame.font.Font(str(key_path), size)
        except (pygame.error, OSError, ValueError):
            font = None
    if font is None:
        try:
            matched = pygame.font.match_font(fallback_names, bold=bold)
        except (pygame.error, OSError):
            matched = None
        if matched:
            try:
                font = pygame.font.Font(matched, size)
            except (pygame.error, OSError, ValueError):
                font = None
    if font is None:
        # Built-in pygame font: always available once font is initialised.
        try:
            font = pygame.font.Font(None, size)
        except (pygame.error, OSError):
            font = pygame.font.SysFont(None, size)
    font.set_bold(bold)
    _FONT_CACHE[cache_key] = font
    return font


def load_sound(path: str | Path | None) -> pygame.mixer.Sound | None:
    """Load a sound file, returning ``None`` for missing/corrupt/unavailable.

    Mixer failures (no audio device, incompatible format, invalid file) are
    swallowed so callers can simply skip the effect.
    """
    if path is None:
        return None
    file_path = Path(path).expanduser()
    if not file_path.is_file() or pygame.mixer.get_init() is None:
        return None
    stamp = _file_stamp(file_path)
    init_info = pygame.mixer.get_init() or (0, 0, 0)
    cache_key = (
        str(file_path),
        stamp,
        int(init_info[0]),
        int(init_info[2]),
    )
    if cache_key in _SOUND_CACHE:
        return _SOUND_CACHE[cache_key]
    try:
        sound: pygame.mixer.Sound | None = pygame.mixer.Sound(str(file_path))
    except (pygame.error, OSError, ValueError):
        sound = None
    _SOUND_CACHE[cache_key] = sound
    return sound
