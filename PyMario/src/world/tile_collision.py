"""Pure tile collision, hazard, climbable and goal queries."""

from __future__ import annotations

from typing import Protocol, Sequence

import pygame

SOLID_CHARS: frozenset[str] = frozenset("#~B?MUP[]{}")
HAZARD_CHARS: frozenset[str] = frozenset("C")
CLIMBABLE_CHARS: frozenset[str] = frozenset("L")


class TileQueryMap(Protocol):
    """Minimal read-only tile grid interface used by the query helpers."""

    width: int
    height: int
    tile_size: int

    def get(self, tx: int, ty: int) -> str: ...


def is_solid(tilemap: TileQueryMap, tx: int, ty: int) -> bool:
    """Whether the tile at grid coordinates blocks movement."""
    return tilemap.get(tx, ty) in SOLID_CHARS


def is_hazard(tilemap: TileQueryMap, tx: int, ty: int) -> bool:
    """Whether the tile at grid coordinates hurts on contact."""
    return tilemap.get(tx, ty) in HAZARD_CHARS


def is_climbable(tilemap: TileQueryMap, tx: int, ty: int) -> bool:
    """Whether the tile at grid coordinates can be climbed like a vine."""
    return tilemap.get(tx, ty) in CLIMBABLE_CHARS


def _tile_span(
    tilemap: TileQueryMap, rect: pygame.Rect
) -> tuple[int, int, int, int]:
    """Return inclusive clamped ``(start_tx, end_tx, start_ty, end_ty)``."""
    size = tilemap.tile_size
    start_tx = max(0, int(rect.left // size))
    end_tx = min(tilemap.width - 1, int((rect.right - 1) // size))
    start_ty = max(0, int(rect.top // size))
    end_ty = min(tilemap.height - 1, int((rect.bottom - 1) // size))
    return start_tx, end_tx, start_ty, end_ty


def climbable_at_rect(tilemap: TileQueryMap, rect: pygame.Rect) -> bool:
    """Whether *rect* overlaps at least one climbable vine cell."""
    start_tx, end_tx, start_ty, end_ty = _tile_span(tilemap, rect)
    for ty in range(start_ty, end_ty + 1):
        for tx in range(start_tx, end_tx + 1):
            if is_climbable(tilemap, tx, ty):
                return True
    return False


def climbable_bounds_at_rect(
    tilemap: TileQueryMap, rect: pygame.Rect
) -> tuple[int, int] | None:
    """Return pixel ``(top, bottom)`` of the vine run *rect* overlaps.

    Only the contiguous vertical run of climbable cells containing an
    overlapped cell is considered, so stacked or bridged vines do not
    silently merge across gaps. Returns ``None`` when *rect* is not on a
    vine.
    """
    size = tilemap.tile_size
    start_tx, end_tx, start_ty, end_ty = _tile_span(tilemap, rect)
    if start_tx > end_tx or start_ty > end_ty:
        return None
    rows = {
        ty
        for ty in range(tilemap.height)
        if any(
            is_climbable(tilemap, tx, ty)
            for tx in range(start_tx, end_tx + 1)
        )
    }
    anchor: int | None = None
    for ty in range(start_ty, end_ty + 1):
        if ty in rows:
            anchor = ty
            break
    if anchor is None:
        return None
    top = bottom = anchor
    while top - 1 in rows:
        top -= 1
    while bottom + 1 in rows:
        bottom += 1
    return top * size, (bottom + 1) * size


def hazard_rect(tile_size: int, tx: int, ty: int) -> pygame.Rect:
    """Return the damaging contact box for a cactus cell."""
    return pygame.Rect(
        tx * tile_size + tile_size // 5,
        ty * tile_size + tile_size // 5,
        max(4, tile_size - 2 * (tile_size // 5)),
        max(4, tile_size - tile_size // 5),
    )


def make_finish_rect(
    tile_size: int, flag_cells: Sequence[tuple[int, int]]
) -> pygame.Rect | None:
    """Create the narrow full-height trigger rectangle around the flagpole."""
    if not flag_cells:
        return None
    min_x = min(x for x, _ in flag_cells)
    max_x = max(x for x, _ in flag_cells)
    max_y = max(y for _, y in flag_cells)
    center_x = ((min_x + max_x + 1) * tile_size) // 2
    # The trigger spans the full height of the level so a player who jumps
    # high over the flagpole still touches the goal band.
    return pygame.Rect(
        center_x - tile_size // 4,
        0,
        max(12, tile_size // 2),
        (max_y + 1) * tile_size,
    )
