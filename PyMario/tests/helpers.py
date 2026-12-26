"""Shared headless helpers and map builders for the PyMario tests."""

from __future__ import annotations

from typing import Mapping

import pygame

from config import TILE_SIZE
from src.world.tilemap import TileMap


def init_pygame() -> None:
    """Initialise pygame modules needed by rendering and sound tests."""
    if not pygame.get_init():
        pygame.init()
    if not pygame.font.get_init():
        pygame.font.init()


def flat_rows(
    width: int = 20,
    height: int = 7,
    blocks: Mapping[tuple[int, int], str] | None = None,
) -> list[str]:
    """Build an ASCII map with a spawn marker and a solid floor.

    The floor occupies the bottom two rows, ``S`` sits just above the floor
    near the left edge, and *blocks* can add or replace individual cells.
    """
    if width < 2 or height < 3:
        raise ValueError("Flat test maps need width >= 2 and height >= 3")
    grid = [[" "] * width for _ in range(height)]
    grid[height - 3][1] = "S"
    for tx in range(width):
        grid[height - 2][tx] = "#"
        grid[height - 1][tx] = "#"
    for (tx, ty), char in (blocks or {}).items():
        grid[ty][tx] = char
    return ["".join(row) for row in grid]


def flat_tilemap(
    width: int = 20,
    height: int = 7,
    blocks: Mapping[tuple[int, int], str] | None = None,
) -> TileMap:
    """Create a :class:`TileMap` from :func:`flat_rows`."""
    return TileMap(flat_rows(width, height, blocks))


def key_event(kind: int, key: int) -> pygame.event.Event:
    """Create a keyboard event suitable for ``Game.handle_event``."""
    return pygame.event.Event(kind, key=key)
