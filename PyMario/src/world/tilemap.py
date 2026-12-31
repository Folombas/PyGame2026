"""ASCII tile map data, parsing, block logic and collision queries."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING, Sequence

import pygame

from config import BLOCK_BUMP_TIME, TILE_SIZE
from src.world import tile_collision
from src.world.tile_collision import (
    CLIMBABLE_CHARS,
    HAZARD_CHARS,
    SOLID_CHARS,
)
from src.world.tile_renderer import TileRenderer, bump_offset

if TYPE_CHECKING:
    from src.engine.camera import Camera

TILE_CHARS: frozenset[str] = SOLID_CHARS | frozenset(" FCL")
SPAWN_CHARS: frozenset[str] = frozenset("Sgho")
ALL_CHARS: frozenset[str] = TILE_CHARS | SPAWN_CHARS
ENEMY_MARKERS: dict[str, str] = {"g": "goomba", "h": "hopper"}


@dataclass(frozen=True)
class BlockHit:
    """Result of hitting an interactive block from below."""

    tx: int
    ty: int
    kind: str


class TileMap:
    """A grid of ASCII tiles with parsed spawn points and interactive blocks."""

    def __init__(
        self,
        rows: Sequence[str],
        tile_size: int = TILE_SIZE,
        theme: str = "day",
    ) -> None:
        if not rows:
            raise ValueError("A level must contain at least one row")
        width = len(rows[0])
        if width == 0:
            raise ValueError("A level row must not be empty")
        if tile_size <= 0:
            raise ValueError("Tile size must be positive")

        self.rows: tuple[str, ...] = tuple(rows)
        self.tile_size = tile_size
        self.theme: str = theme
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
        self.hazard_positions: tuple[tuple[int, int], ...] = tuple(
            (tx, ty)
            for ty in range(self.height)
            for tx in range(width)
            if self._grid[ty][tx] in HAZARD_CHARS
        )
        self.climbable_positions: tuple[tuple[int, int], ...] = tuple(
            (tx, ty)
            for ty in range(self.height)
            for tx in range(width)
            if self._grid[ty][tx] in CLIMBABLE_CHARS
        )
        self.palm_positions: tuple[tuple[int, int], ...] = tuple(
            (tx, ty)
            for ty in range(self.height)
            for tx in range(width)
            if self._grid[ty][tx] == "P"
        )
        self.hazard_rects: tuple[pygame.Rect, ...] = tuple(
            self._hazard_rect(tx, ty) for tx, ty in self.hazard_positions
        )
        self.finish_rect: pygame.Rect | None = self._make_finish_rect(flag_cells)
        self._bumps: dict[tuple[int, int], float] = {}
        self.renderer = TileRenderer(self)

    def _hazard_rect(self, tx: int, ty: int) -> pygame.Rect:
        """Return the damaging contact box for a cactus cell."""
        return tile_collision.hazard_rect(self.tile_size, tx, ty)

    def _make_finish_rect(
        self, flag_cells: Sequence[tuple[int, int]]
    ) -> pygame.Rect | None:
        """Create the narrow trigger rectangle around the flagpole."""
        return tile_collision.make_finish_rect(self.tile_size, flag_cells)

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
        return tile_collision.is_solid(self, tx, ty)

    def is_hazard(self, tx: int, ty: int) -> bool:
        """Whether the tile at grid coordinates hurts on contact."""
        return tile_collision.is_hazard(self, tx, ty)

    def is_climbable(self, tx: int, ty: int) -> bool:
        """Whether the tile at grid coordinates can be climbed like a vine."""
        return tile_collision.is_climbable(self, tx, ty)

    def climbable_at_rect(self, rect: pygame.Rect) -> bool:
        """Whether *rect* overlaps at least one climbable vine cell."""
        return tile_collision.climbable_at_rect(self, rect)

    def climbable_bounds_at_rect(
        self, rect: pygame.Rect
    ) -> tuple[int, int] | None:
        """Return pixel ``(top, bottom)`` of the vine run *rect* overlaps."""
        return tile_collision.climbable_bounds_at_rect(self, rect)

    def set_tile(self, tx: int, ty: int, char: str) -> None:
        """Replace a tile character in-place (used for block state changes)."""
        if not (0 <= tx < self.width and 0 <= ty < self.height):
            raise IndexError("Tile coordinates are outside the map")
        if char not in TILE_CHARS:
            raise ValueError(f"Unsupported tile character: {char!r}")
        self._grid[ty][tx] = char
        # Ground-top and flag-end variants depend on neighbouring cells, so
        # invalidate the renderer's lazily rebuilt grid rather than tracking
        # those variants separately.
        self.renderer.invalidate()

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
        return bump_offset(self._bumps, tx, ty)

    def _tile_surface(
        self, kind: str, top: bool = False, bottom: bool = False
    ) -> pygame.Surface:
        """Get or lazily build a cached procedural tile surface."""
        return self.renderer.tile_surface(kind, top=top, bottom=bottom)

    def _surface_for_cell(self, tx: int, ty: int) -> pygame.Surface:
        """Choose the correct cached tile surface for a grid cell."""
        return self.renderer.surface_for_cell(tx, ty)

    def _get_draw_grid(self) -> list[list[pygame.Surface | None]]:
        """Return the cached per-cell tile surfaces, rebuilding after edits."""
        return self.renderer.draw_grid()

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Draw all tiles visible through *camera* with bump offsets applied."""
        self.renderer.draw(surface, camera)
