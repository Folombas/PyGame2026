"""ASCII tile map loading, rendering and interactive block logic."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import TYPE_CHECKING, Sequence

import pygame

from config import BLOCK_BUMP_TIME, COLORS, TILE_SIZE

if TYPE_CHECKING:
    from src.engine.camera import Camera

SOLID_CHARS: frozenset[str] = frozenset("#B?MU[]{}")
TILE_CHARS: frozenset[str] = SOLID_CHARS | frozenset(" F")
SPAWN_CHARS: frozenset[str] = frozenset("Sgho")
ALL_CHARS: frozenset[str] = TILE_CHARS | SPAWN_CHARS
ENEMY_MARKERS: dict[str, str] = {"g": "goomba", "h": "hopper"}

_QUESTION_GLYPH: tuple[str, ...] = (
    "01110",
    "10001",
    "00001",
    "00010",
    "00100",
    "00000",
    "00100",
)

# Tile art depends only on size and tile appearance, never on map contents.
# Sharing it across TileMap instances avoids rebuilding surfaces on respawns
# and level transitions.
_TILE_SURFACE_CACHE: dict[tuple[int, str, bool, bool], pygame.Surface] = {}


@dataclass(frozen=True)
class BlockHit:
    """Result of hitting an interactive block from below."""

    tx: int
    ty: int
    kind: str


def _pixel_rect(
    surface: pygame.Surface,
    color: tuple[int, int, int],
    box: tuple[float, float, float, float],
    unit: float,
) -> None:
    """Draw a rectangle whose coordinates are expressed on a 36px art board."""
    x, y, width, height = box
    pygame.draw.rect(
        surface,
        color,
        (
            int(round(x * unit)),
            int(round(y * unit)),
            max(1, int(round(width * unit))),
            max(1, int(round(height * unit))),
        ),
    )


def _new_surface(size: int) -> pygame.Surface:
    surface = pygame.Surface((size, size), pygame.SRCALPHA)
    if pygame.display.get_surface() is not None:
        surface = surface.convert_alpha()
    return surface


def _build_ground_tile(size: int, top: bool) -> pygame.Surface:
    """Build a grass-topped ground tile or a textured dirt fill tile."""
    surface = _new_surface(size)
    unit = size / 36.0
    dirt = COLORS["dirt"]
    dark = COLORS["dirt_dark"]
    light = COLORS["dirt_light"]
    _pixel_rect(surface, dirt, (0, 0, 36, 36), unit)
    if top:
        _pixel_rect(surface, COLORS["green_dark"], (0, 0, 36, 11), unit)
        _pixel_rect(surface, COLORS["green"], (0, 0, 36, 8), unit)
        _pixel_rect(surface, COLORS["green_light"], (0, 0, 36, 3), unit)
        for x in (4, 13, 22, 31):
            _pixel_rect(surface, COLORS["green"], (x, 8, 5, 3), unit)
    else:
        _pixel_rect(surface, dark, (0, 0, 36, 2), unit)
    for box, color in (
        ((5, 15, 7, 4), dark),
        ((23, 19, 8, 4), light),
        ((13, 29, 6, 3), dark),
        ((30, 12, 4, 4), dark),
        ((2, 25, 5, 3), light),
    ):
        _pixel_rect(surface, color, box, unit)
    _pixel_rect(surface, dark, (0, 34, 36, 2), unit)
    return surface


def _build_brick_tile(size: int) -> pygame.Surface:
    """Build a classic breakable brick tile."""
    surface = _new_surface(size)
    unit = size / 36.0
    base = (198, 84, 24)
    dark = COLORS["brown_dark"]
    light = (240, 140, 66)
    _pixel_rect(surface, base, (0, 0, 36, 36), unit)
    _pixel_rect(surface, dark, (0, 0, 36, 2), unit)
    _pixel_rect(surface, dark, (0, 34, 36, 2), unit)
    _pixel_rect(surface, dark, (0, 0, 2, 36), unit)
    _pixel_rect(surface, dark, (34, 0, 2, 36), unit)
    _pixel_rect(surface, dark, (0, 12, 36, 3), unit)
    _pixel_rect(surface, dark, (0, 24, 36, 3), unit)
    _pixel_rect(surface, dark, (17, 2, 3, 10), unit)
    _pixel_rect(surface, dark, (6, 15, 3, 9), unit)
    _pixel_rect(surface, dark, (28, 15, 3, 9), unit)
    _pixel_rect(surface, dark, (17, 27, 3, 7), unit)
    for box in ((4, 3, 10, 2), (22, 3, 10, 2), (11, 15, 14, 2), (3, 27, 11, 2), (23, 27, 8, 2)):
        _pixel_rect(surface, light, box, unit)
    return surface


def _build_question_tile(size: int) -> pygame.Surface:
    """Build an animated-looking ``?`` block with a pixel glyph."""
    surface = _new_surface(size)
    unit = size / 36.0
    gold = (238, 148, 18)
    bright = (255, 207, 63)
    dark = (112, 54, 8)
    cream = (255, 248, 214)
    _pixel_rect(surface, gold, (0, 0, 36, 36), unit)
    _pixel_rect(surface, dark, (0, 0, 36, 2), unit)
    _pixel_rect(surface, dark, (0, 34, 36, 2), unit)
    _pixel_rect(surface, dark, (0, 0, 2, 36), unit)
    _pixel_rect(surface, dark, (34, 0, 2, 36), unit)
    _pixel_rect(surface, bright, (3, 3, 30, 4), unit)
    _pixel_rect(surface, bright, (3, 3, 4, 28), unit)
    _pixel_rect(surface, (184, 98, 8), (3, 27, 30, 4), unit)
    _pixel_rect(surface, (184, 98, 8), (29, 7, 4, 24), unit)
    for x, y in ((5, 8), (27, 8), (5, 24), (27, 24)):
        _pixel_rect(surface, dark, (x, y, 4, 4), unit)
        _pixel_rect(surface, cream, (x + 1, y + 1, 2, 2), unit)
    for offset, color in ((2, dark), (0, cream)):
        for row_index, row in enumerate(_QUESTION_GLYPH):
            for col_index, cell in enumerate(row):
                if cell == "1":
                    _pixel_rect(
                        surface,
                        color,
                        (10 + col_index * 3 + offset, 8 + row_index * 3 + offset, 3, 3),
                        unit,
                    )
    return surface


def _build_used_tile(size: int) -> pygame.Surface:
    """Build the dull block left behind after a question block is used."""
    surface = _new_surface(size)
    unit = size / 36.0
    base = (150, 102, 52)
    dark = (82, 50, 28)
    light = (194, 146, 86)
    _pixel_rect(surface, base, (0, 0, 36, 36), unit)
    _pixel_rect(surface, dark, (0, 0, 36, 3), unit)
    _pixel_rect(surface, dark, (0, 33, 36, 3), unit)
    _pixel_rect(surface, dark, (0, 0, 3, 36), unit)
    _pixel_rect(surface, dark, (33, 0, 3, 36), unit)
    _pixel_rect(surface, light, (5, 5, 26, 3), unit)
    _pixel_rect(surface, light, (5, 5, 3, 24), unit)
    for x, y in ((7, 8), (25, 8), (7, 24), (25, 24)):
        _pixel_rect(surface, dark, (x, y, 4, 4), unit)
    return surface


def _build_pipe_left(size: int, top: bool) -> pygame.Surface:
    """Build the left half of a vertical pipe (rim or body)."""
    surface = _new_surface(size)
    unit = size / 36.0
    dark = (18, 86, 36)
    green = (52, 168, 64)
    light = (132, 224, 104)
    if not top:
        _pixel_rect(surface, dark, (4, 0, 32, 36), unit)
        _pixel_rect(surface, green, (7, 0, 27, 36), unit)
        _pixel_rect(surface, light, (10, 0, 6, 36), unit)
        _pixel_rect(surface, (36, 132, 52), (31, 0, 4, 36), unit)
        return surface

    # Body continues below the wider rim.
    _pixel_rect(surface, dark, (4, 12, 32, 24), unit)
    _pixel_rect(surface, green, (7, 12, 27, 24), unit)
    _pixel_rect(surface, light, (10, 12, 6, 24), unit)
    _pixel_rect(surface, (36, 132, 52), (31, 12, 4, 24), unit)
    # Rim.
    _pixel_rect(surface, dark, (0, 0, 36, 14), unit)
    _pixel_rect(surface, green, (2, 2, 34, 10), unit)
    _pixel_rect(surface, light, (5, 4, 6, 7), unit)
    _pixel_rect(surface, light, (13, 2, 20, 2), unit)
    _pixel_rect(surface, (36, 132, 52), (2, 10, 34, 2), unit)
    return surface


def _build_flag_tile(size: int, top: bool, bottom: bool) -> pygame.Surface:
    """Build a non-solid flagpole segment, optionally with flag and base."""
    surface = _new_surface(size)
    unit = size / 36.0
    pole_dark = (92, 98, 116)
    pole_light = (232, 236, 244)
    _pixel_rect(surface, pole_dark, (15, 0, 6, 36), unit)
    _pixel_rect(surface, pole_light, (17, 0, 3, 36), unit)
    if top:
        _pixel_rect(surface, COLORS["yellow_dark"], (12, 2, 12, 8), unit)
        _pixel_rect(surface, COLORS["yellow"], (14, 3, 8, 6), unit)
        flag = [(21, 9), (35, 15), (29, 17), (35, 22), (21, 26)]
        points = [(int(round(x * unit)), int(round(y * unit))) for x, y in flag]
        pygame.draw.polygon(surface, COLORS["red_dark"], points)
        inner = [(23, 12), (32, 16), (26, 18), (32, 21), (23, 23)]
        inner_points = [(int(round(x * unit)), int(round(y * unit))) for x, y in inner]
        pygame.draw.polygon(surface, COLORS["red"], inner_points)
        _pixel_rect(surface, COLORS["white"], (24, 15, 3, 5), unit)
    if bottom:
        _pixel_rect(surface, COLORS["brown_dark"], (8, 29, 20, 7), unit)
        _pixel_rect(surface, COLORS["stone"], (10, 30, 16, 4), unit)
        _pixel_rect(surface, COLORS["white"], (12, 31, 4, 2), unit)
    return surface


class TileMap:
    """A grid of ASCII tiles with parsed spawn points and interactive blocks."""

    def __init__(self, rows: Sequence[str], tile_size: int = TILE_SIZE) -> None:
        if not rows:
            raise ValueError("A level must contain at least one row")
        width = len(rows[0])
        if width == 0:
            raise ValueError("A level row must not be empty")
        if tile_size <= 0:
            raise ValueError("Tile size must be positive")

        self.rows: tuple[str, ...] = tuple(rows)
        self.tile_size = tile_size
        self.width = width
        self.height = len(rows)
        self._grid: list[list[str]] = [[" "] * width for _ in range(self.height)]
        coin_positions: list[tuple[int, int]] = []
        enemy_spawns: list[tuple[str, int, int]] = []
        flag_cells: list[tuple[int, int]] = []
        player_spawn: tuple[int, int] | None = None

        for ty, row in enumerate(self.rows):
            if len(row) != width:
                raise ValueError(
                    f"Row {ty} has length {len(row)}, expected {width}"
                )
            for tx, char in enumerate(row):
                if char not in ALL_CHARS:
                    raise ValueError(
                        f"Unknown tile {char!r} at column {tx}, row {ty}"
                    )
                if char == "S":
                    if player_spawn is not None:
                        raise ValueError("Level must contain exactly one spawn 'S'")
                    player_spawn = (tx, ty)
                elif char in ENEMY_MARKERS:
                    enemy_spawns.append((ENEMY_MARKERS[char], tx, ty))
                elif char == "o":
                    coin_positions.append((tx, ty))
                else:
                    self._grid[ty][tx] = char
                    if char == "F":
                        flag_cells.append((tx, ty))

        if player_spawn is None:
            raise ValueError("Level is missing a player spawn 'S'")

        self.player_spawn: tuple[int, int] = player_spawn
        self.coin_positions: tuple[tuple[int, int], ...] = tuple(coin_positions)
        self.enemy_spawns: tuple[tuple[str, int, int], ...] = tuple(enemy_spawns)
        self.finish_rect: pygame.Rect | None = self._make_finish_rect(flag_cells)
        self._bumps: dict[tuple[int, int], float] = {}
        self._draw_grid: list[list[pygame.Surface | None]] | None = None

    def _make_finish_rect(
        self, flag_cells: Sequence[tuple[int, int]]
    ) -> pygame.Rect | None:
        """Create the narrow trigger rectangle around the flagpole."""
        if not flag_cells:
            return None
        size = self.tile_size
        min_x = min(x for x, _ in flag_cells)
        max_x = max(x for x, _ in flag_cells)
        min_y = min(y for _, y in flag_cells)
        max_y = max(y for _, y in flag_cells)
        center_x = ((min_x + max_x + 1) * size) // 2
        # The trigger spans the full height of the level so a player who jumps
        # high over the flagpole still touches the goal band.
        return pygame.Rect(
            center_x - size // 4,
            0,
            max(12, size // 2),
            (max_y + 1) * size,
        )

    @property
    def pixel_width(self) -> int:
        """Level width in pixels."""
        return self.width * self.tile_size

    @property
    def pixel_height(self) -> int:
        """Level height in pixels."""
        return self.height * self.tile_size

    @property
    def bumps(self) -> dict[tuple[int, int], float]:
        """Remaining bump-animation time for hit blocks (read-only use)."""
        return self._bumps

    def is_bumping(self, tx: int, ty: int) -> bool:
        """Whether the block at grid coordinates is mid bump animation."""
        return (tx, ty) in self._bumps

    def get(self, tx: int, ty: int) -> str:
        """Return the tile character at grid coordinates, or a space if outside."""
        if 0 <= tx < self.width and 0 <= ty < self.height:
            return self._grid[ty][tx]
        return " "

    def is_solid(self, tx: int, ty: int) -> bool:
        """Whether the tile at grid coordinates blocks movement."""
        return self.get(tx, ty) in SOLID_CHARS

    def set_tile(self, tx: int, ty: int, char: str) -> None:
        """Replace a tile character in-place (used for block state changes)."""
        if not (0 <= tx < self.width and 0 <= ty < self.height):
            raise IndexError("Tile coordinates are outside the map")
        if char not in TILE_CHARS:
            raise ValueError(f"Unsupported tile character: {char!r}")
        self._grid[ty][tx] = char
        # Ground-top and flag-end variants depend on neighbouring cells, so
        # invalidate the lazily rebuilt render grid rather than tracking them.
        self._draw_grid = None

    def hit_block(self, tx: int, ty: int, player_is_big: bool = False) -> BlockHit | None:
        """Apply a head-bump to a block and report what happened.

        ``?`` blocks always yield a coin, ``M`` blocks yield a mushroom, and
        bricks break only for a big player. All three become used or disappear
        after being triggered.
        """
        char = self.get(tx, ty)
        if char == "?":
            self.set_tile(tx, ty, "U")
            self._bumps[(tx, ty)] = BLOCK_BUMP_TIME
            return BlockHit(tx, ty, "coin")
        if char == "M":
            self.set_tile(tx, ty, "U")
            self._bumps[(tx, ty)] = BLOCK_BUMP_TIME
            return BlockHit(tx, ty, "mushroom")
        if char == "B":
            if player_is_big:
                self.set_tile(tx, ty, " ")
                self._bumps.pop((tx, ty), None)
                return BlockHit(tx, ty, "brick_break")
            self._bumps[(tx, ty)] = BLOCK_BUMP_TIME
            return BlockHit(tx, ty, "brick_bump")
        if char == "U":
            self._bumps[(tx, ty)] = BLOCK_BUMP_TIME
            return BlockHit(tx, ty, "used")
        return None

    def update(self, dt: float) -> None:
        """Advance visual block-bump animations."""
        if dt <= 0.0 or not self._bumps:
            return
        expired: list[tuple[int, int]] = []
        for position in list(self._bumps):
            remaining = self._bumps[position] - dt
            if remaining <= 0.0:
                expired.append(position)
            else:
                self._bumps[position] = remaining
        for position in expired:
            self._bumps.pop(position, None)

    def _bump_offset(self, tx: int, ty: int) -> int:
        """Return an upward pixel offset for a currently bumped block."""
        remaining = self._bumps.get((tx, ty))
        if remaining is None:
            return 0
        progress = 1.0 - remaining / BLOCK_BUMP_TIME
        return -int(round(math.sin(progress * math.pi) * 8))

    def _tile_surface(
        self, kind: str, top: bool = False, bottom: bool = False
    ) -> pygame.Surface:
        """Get or lazily build a cached procedural tile surface."""
        size = self.tile_size
        key = (size, kind, top, bottom)
        cached = _TILE_SURFACE_CACHE.get(key)
        if cached is not None:
            return cached

        if kind == "ground_top":
            surface = _build_ground_tile(size, top=True)
        elif kind == "ground":
            surface = _build_ground_tile(size, top=False)
        elif kind == "brick":
            surface = _build_brick_tile(size)
        elif kind == "question":
            surface = _build_question_tile(size)
        elif kind == "used":
            surface = _build_used_tile(size)
        elif kind in ("pipe_left", "pipe_right"):
            surface = _build_pipe_left(size, top=top)
            if kind == "pipe_right":
                surface = pygame.transform.flip(surface, True, False)
        elif kind == "flag":
            surface = _build_flag_tile(size, top=top, bottom=bottom)
        else:  # pragma: no cover - defensive guard for programmer errors
            raise ValueError(f"Unknown tile surface kind: {kind!r}")
        _TILE_SURFACE_CACHE[key] = surface
        return surface

    def _surface_for_cell(self, tx: int, ty: int) -> pygame.Surface:
        """Choose the correct cached tile surface for a grid cell."""
        char = self.get(tx, ty)
        if char == "#":
            above = self.get(tx, ty - 1)
            return self._tile_surface("ground_top" if above != "#" else "ground")
        if char == "B":
            return self._tile_surface("brick")
        if char in ("?", "M"):
            return self._tile_surface("question")
        if char == "U":
            return self._tile_surface("used")
        if char == "[":
            return self._tile_surface("pipe_left", top=True)
        if char == "]":
            return self._tile_surface("pipe_right", top=True)
        if char == "{":
            return self._tile_surface("pipe_left", top=False)
        if char == "}":
            return self._tile_surface("pipe_right", top=False)
        if char == "F":
            top = self.get(tx, ty - 1) != "F"
            bottom = self.get(tx, ty + 1) != "F"
            return self._tile_surface("flag", top=top, bottom=bottom)
        return self._tile_surface("ground")  # unreachable for drawn cells

    def _get_draw_grid(self) -> list[list[pygame.Surface | None]]:
        """Return the cached per-cell tile surfaces, rebuilding after edits."""
        if self._draw_grid is None:
            grid: list[list[pygame.Surface | None]] = []
            for ty, row in enumerate(self._grid):
                out: list[pygame.Surface | None] = [None] * self.width
                for tx, char in enumerate(row):
                    if char != " ":
                        out[tx] = self._surface_for_cell(tx, ty)
                grid.append(out)
            self._draw_grid = grid
        return self._draw_grid

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Draw all tiles visible through *camera* with bump offsets applied."""
        size = self.tile_size
        offset_x, offset_y = camera.offset
        start_col = max(0, int(camera.x // size))
        end_col = min(self.width - 1, int((camera.x + camera.viewport_width) // size))
        start_row = max(0, int(camera.y // size))
        end_row = min(self.height - 1, int((camera.y + camera.viewport_height) // size))
        grid = self._get_draw_grid()
        bumps = self._bumps

        for ty in range(start_row, end_row + 1):
            row = grid[ty]
            screen_y = ty * size + offset_y
            for tx in range(start_col, end_col + 1):
                tile = row[tx]
                if tile is None:
                    continue
                bump = self._bump_offset(tx, ty) if bumps else 0
                surface.blit(tile, (tx * size + offset_x, screen_y + bump))
