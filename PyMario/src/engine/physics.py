"""Axis-separated AABB collision physics for tile-based platforming."""

from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import TYPE_CHECKING, Protocol

import pygame

from config import GRAVITY, MAX_FALL_SPEED

if TYPE_CHECKING:
    from src.world.tilemap import TileMap

_EPSILON = 1e-6


class PhysicsBody(Protocol):
    """Minimal mutable body interface required by the physics helpers."""

    x: float
    y: float
    width: int
    height: int
    vx: float
    vy: float
    on_ground: bool


@dataclass(frozen=True)
class TileHit:
    """A solid tile touched during collision resolution."""

    tx: int
    ty: int
    char: str


@dataclass
class CollisionInfo:
    """Collision flags and touched tiles for a movement step."""

    hit_left: bool = False
    hit_right: bool = False
    hit_top: bool = False
    hit_bottom: bool = False
    left_tiles: list[TileHit] = field(default_factory=list)
    right_tiles: list[TileHit] = field(default_factory=list)
    top_tiles: list[TileHit] = field(default_factory=list)
    bottom_tiles: list[TileHit] = field(default_factory=list)

    @property
    def hit_wall(self) -> bool:
        """Whether a wall was hit on either side."""
        return self.hit_left or self.hit_right

    def _merge(self, other: "CollisionInfo") -> None:
        """Accumulate collision data from a physics sub-step."""
        self.hit_left = self.hit_left or other.hit_left
        self.hit_right = self.hit_right or other.hit_right
        self.hit_top = self.hit_top or other.hit_top
        self.hit_bottom = self.hit_bottom or other.hit_bottom
        self.left_tiles.extend(other.left_tiles)
        self.right_tiles.extend(other.right_tiles)
        self.top_tiles.extend(other.top_tiles)
        self.bottom_tiles.extend(other.bottom_tiles)


def aabb_overlap(a: pygame.Rect, b: pygame.Rect) -> bool:
    """Return ``True`` only when two axis-aligned rectangles truly overlap.

    Touching edges do not count as an overlap, matching platformer collisions
    where a body resting exactly on a surface is not inside it.
    """
    return (
        a.left < b.right
        and a.right > b.left
        and a.top < b.bottom
        and a.bottom > b.top
    )


def apply_gravity(
    body: PhysicsBody,
    dt: float,
    gravity: float = GRAVITY,
    max_fall_speed: float = MAX_FALL_SPEED,
) -> None:
    """Accelerate *body* downward and clamp its terminal velocity."""
    if dt <= 0.0:
        return
    body.vy = min(body.vy + gravity * dt, max_fall_speed)


def _overlapping_solid_tiles(body: PhysicsBody, tilemap: "TileMap") -> list[TileHit]:
    """Collect every solid tile currently overlapping *body*."""
    size = tilemap.tile_size
    left = body.x
    right = body.x + body.width
    top = body.y
    bottom = body.y + body.height
    tx_start = math.floor(left / size)
    tx_end = math.floor((right - _EPSILON) / size)
    ty_start = math.floor(top / size)
    ty_end = math.floor((bottom - _EPSILON) / size)

    hits: list[TileHit] = []
    for ty in range(ty_start, ty_end + 1):
        for tx in range(tx_start, tx_end + 1):
            char = tilemap.get(tx, ty)
            if tilemap.is_solid(tx, ty):
                hits.append(TileHit(tx, ty, char))
    return hits


def _collide_x(body: PhysicsBody, tilemap: "TileMap", dx: float) -> CollisionInfo:
    """Move *body* horizontally by *dx* and push it out of solid tiles."""
    info = CollisionInfo()
    body.x += dx
    if dx == 0.0:
        return info

    size = tilemap.tile_size
    tiles = _overlapping_solid_tiles(body, tilemap)
    if dx > 0.0:
        for hit in sorted(tiles, key=lambda item: (item.tx, item.ty)):
            tile_left = hit.tx * size
            if body.x + body.width > tile_left:
                body.x = float(tile_left - body.width)
                info.hit_right = True
                info.right_tiles.append(hit)
        if info.hit_right:
            body.vx = 0.0
    else:
        for hit in sorted(tiles, key=lambda item: (-item.tx, item.ty)):
            tile_right = (hit.tx + 1) * size
            if body.x < tile_right:
                body.x = float(tile_right)
                info.hit_left = True
                info.left_tiles.append(hit)
        if info.hit_left:
            body.vx = 0.0
    return info


def _collide_y(body: PhysicsBody, tilemap: "TileMap", dy: float) -> CollisionInfo:
    """Move *body* vertically by *dy* and push it out of solid tiles."""
    info = CollisionInfo()
    body.y += dy
    if dy == 0.0:
        return info

    size = tilemap.tile_size
    tiles = _overlapping_solid_tiles(body, tilemap)
    if dy > 0.0:
        for hit in sorted(tiles, key=lambda item: (item.ty, item.tx)):
            tile_top = hit.ty * size
            if body.y + body.height > tile_top:
                body.y = float(tile_top - body.height)
                info.hit_bottom = True
                info.bottom_tiles.append(hit)
        if info.hit_bottom:
            body.vy = 0.0
    else:
        for hit in sorted(tiles, key=lambda item: (-item.ty, item.tx)):
            tile_bottom = (hit.ty + 1) * size
            if body.y < tile_bottom:
                body.y = float(tile_bottom)
                info.hit_top = True
                info.top_tiles.append(hit)
        if info.hit_top:
            body.vy = 0.0
    return info


def move_and_collide(
    body: PhysicsBody, tilemap: "TileMap", dt: float
) -> CollisionInfo:
    """Advance *body* by its velocity, resolving X first and then Y.

    Fast bodies are split into sub-steps no larger than half a tile so they
    cannot tunnel through thin solid tiles. Horizontal and vertical axes are
    resolved independently, which keeps the body sliding along walls and
    platforms without snagging.
    """
    info = CollisionInfo()
    if dt <= 0.0:
        return info

    size = tilemap.tile_size
    dx = body.vx * dt
    dy = body.vy * dt
    max_move = max(abs(dx), abs(dy))
    steps = max(1, math.ceil(max_move / (size * 0.5)))
    step_dt = dt / steps

    for _ in range(steps):
        if body.vx != 0.0:
            info._merge(_collide_x(body, tilemap, body.vx * step_dt))
        if body.vy != 0.0:
            info._merge(_collide_y(body, tilemap, body.vy * step_dt))
    return info


def _has_solid_in_bounds(
    tilemap: "TileMap", left: float, top: float, right: float, bottom: float
) -> bool:
    """Check whether any solid tile intersects the given float rectangle."""
    if right <= left or bottom <= top:
        return False
    size = tilemap.tile_size
    tx_start = math.floor(left / size)
    tx_end = math.floor((right - _EPSILON) / size)
    ty_start = math.floor(top / size)
    ty_end = math.floor((bottom - _EPSILON) / size)
    for ty in range(ty_start, ty_end + 1):
        for tx in range(tx_start, tx_end + 1):
            if tilemap.is_solid(tx, ty):
                return True
    return False


def rect_overlaps_solid(
    tilemap: "TileMap",
    left: float,
    top: float,
    width: float,
    height: float,
) -> bool:
    """Return ``True`` when a float rectangle overlaps any solid tile.

    Touching a solid tile boundary is not considered an overlap, matching the
    rest of the collision helpers. Used for safe body resize checks.
    """
    return _has_solid_in_bounds(tilemap, left, top, left + width, top + height)


def is_standing(body: PhysicsBody, tilemap: "TileMap") -> bool:
    """Return ``True`` if a solid tile is directly beneath *body*."""
    left = body.x + 0.25
    right = body.x + body.width - 0.25
    top = body.y + body.height
    return _has_solid_in_bounds(tilemap, left, top, right, top + 1.5)


def settle_on_ground(body: PhysicsBody, tilemap: "TileMap") -> bool:
    """Return whether *body* is supported, snapping it flush to the surface.

    A body landing within the :func:`is_standing` tolerance can otherwise rest
    a fraction of a pixel above the tile until gravity closes the gap. Snapping
    removes that one-pixel hover so grounded bodies always share the exact tile
    surface coordinate. Bodies moving upward are never pulled back down.
    """
    if body.vy < 0.0:
        return False
    if not is_standing(body, tilemap):
        return False
    size = tilemap.tile_size
    bottom = body.y + body.height
    row = math.floor((bottom + 1.49) / size)
    tx_start = math.floor((body.x + 0.25) / size)
    tx_end = math.floor((body.x + body.width - 0.25 - _EPSILON) / size)
    for tx in range(tx_start, tx_end + 1):
        if tilemap.is_solid(tx, row):
            body.y = float(row * size - body.height)
            if body.vy > 0.0:
                body.vy = 0.0
            break
    return True


def is_near_ledge(body: PhysicsBody, tilemap: "TileMap", direction: int) -> bool:
    """Check whether the platform ends just ahead of a patrolling body.

    *direction* is positive for right and negative for left. Out-of-bounds
    space counts as a ledge so enemies turn around at level edges as well.
    """
    if direction == 0:
        return False
    size = tilemap.tile_size
    probe_x = (
        body.x + body.width + 2.0 if direction > 0 else body.x - 2.0
    )
    probe_y = body.y + body.height + 4.0
    return not tilemap.is_solid(math.floor(probe_x / size), math.floor(probe_y / size))
