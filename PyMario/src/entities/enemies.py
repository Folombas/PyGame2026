"""Patrolling and jumping enemies with stomp handling."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from config import (
    GOOMBA_SPEED,
    HOPPER_JUMP_INTERVAL,
    HOPPER_JUMP_SPEED,
    HOPPER_SPEED,
    SQUASH_TIME,
    TILE_SIZE,
)
from src.engine.physics import (
    CollisionInfo,
    apply_gravity,
    is_near_ledge,
    move_and_collide,
    settle_on_ground,
)
from src.entities.base import Entity

if TYPE_CHECKING:
    from src.engine.camera import Camera
    from src.world.tilemap import TileMap

_SCALE = 2

_OUTLINE = (50, 24, 12)
_GOOMBA_BODY = (166, 88, 40)
_GOOMBA_LIGHT = (204, 132, 72)
_GOOMBA_FOOT = (86, 44, 22)
_GOOMBA_DARK = (66, 32, 16)
_WHITE = (255, 255, 255)
_BLACK = (20, 18, 24)

_HOPPER_OUTLINE = (18, 58, 28)
_HOPPER_BODY = (56, 182, 72)
_HOPPER_LIGHT = (150, 232, 110)
_HOPPER_BELLY = (220, 242, 170)
_HOPPER_FOOT = (28, 116, 48)
_HOPPER_MOUTH = (14, 44, 20)

_GOOMBA_CACHE: dict[tuple[int, bool], pygame.Surface] = {}
_HOPPER_CACHE: dict[tuple[int, bool, bool], pygame.Surface] = {}


def _r(
    art: pygame.Surface,
    color: tuple[int, int, int],
    x: int,
    y: int,
    width: int,
    height: int,
) -> None:
    """Draw a logical pixel rectangle on an enemy art surface."""
    pygame.draw.rect(art, color, (x, y, width, height))


def _scaled(art: pygame.Surface) -> pygame.Surface:
    """Scale an art surface up with nearest-neighbour pixel scaling."""
    return pygame.transform.scale(
        art, (art.get_width() * _SCALE, art.get_height() * _SCALE)
    )


def _goomba_art(frame: int, squashed: bool) -> pygame.Surface:
    """Build and cache a walking or squashed Goomba sprite."""
    key = (frame, squashed)
    cached = _GOOMBA_CACHE.get(key)
    if cached is not None:
        return cached

    if squashed:
        art = pygame.Surface((15, 6), pygame.SRCALPHA)
        _r(art, _OUTLINE, 1, 2, 13, 4)
        _r(art, _GOOMBA_BODY, 2, 3, 11, 2)
        _r(art, _GOOMBA_LIGHT, 4, 3, 7, 1)
        _r(art, _WHITE, 4, 2, 2, 2)
        _r(art, _WHITE, 9, 2, 2, 2)
        _r(art, _BLACK, 5, 3, 1, 1)
        _r(art, _BLACK, 9, 3, 1, 1)
        sprite = _scaled(art)
        _GOOMBA_CACHE[key] = sprite
        return sprite

    art = pygame.Surface((15, 15), pygame.SRCALPHA)
    # Rounded mushroom-like body.
    _r(art, _OUTLINE, 5, 1, 5, 1)
    _r(art, _OUTLINE, 3, 2, 9, 1)
    _r(art, _GOOMBA_BODY, 4, 2, 7, 1)
    _r(art, _GOOMBA_BODY, 4, 3, 7, 1)
    _r(art, _OUTLINE, 1, 4, 13, 1)
    _r(art, _OUTLINE, 1, 5, 13, 7)
    _r(art, _GOOMBA_BODY, 2, 4, 11, 1)
    _r(art, _GOOMBA_BODY, 2, 5, 11, 6)
    _r(art, _GOOMBA_LIGHT, 3, 4, 7, 1)
    _r(art, _GOOMBA_LIGHT, 3, 5, 3, 2)
    # Angry eyes.
    _r(art, _WHITE, 3, 6, 4, 4)
    _r(art, _WHITE, 8, 6, 4, 4)
    _r(art, _BLACK, 6, 7, 1, 3)
    _r(art, _BLACK, 9, 7, 1, 3)
    _r(art, _GOOMBA_DARK, 3, 6, 4, 1)
    _r(art, _GOOMBA_DARK, 8, 6, 4, 1)
    _r(art, _GOOMBA_DARK, 4, 5, 3, 1)
    _r(art, _GOOMBA_DARK, 9, 5, 3, 1)
    # Mouth and small fangs.
    _r(art, _GOOMBA_DARK, 6, 10, 3, 1)
    _r(art, _WHITE, 5, 10, 1, 2)
    _r(art, _WHITE, 9, 10, 1, 2)
    # Waddling feet.
    left_shift = 0 if frame == 0 else -1
    right_shift = 0 if frame == 0 else 1
    _r(art, _GOOMBA_FOOT, 1 + left_shift, 12, 4, 2)
    _r(art, _GOOMBA_FOOT, 10 + right_shift, 12, 4, 2)
    _r(art, _GOOMBA_DARK, 1 + left_shift, 14, 4, 1)
    _r(art, _GOOMBA_DARK, 10 + right_shift, 14, 4, 1)
    sprite = _scaled(art)
    _GOOMBA_CACHE[key] = sprite
    return sprite


def _hopper_art(frame: int, airborne: bool, squashed: bool) -> pygame.Surface:
    """Build and cache a hopping enemy sprite in a given pose."""
    key = (frame, airborne, squashed)
    cached = _HOPPER_CACHE.get(key)
    if cached is not None:
        return cached

    if squashed:
        art = pygame.Surface((15, 6), pygame.SRCALPHA)
        _r(art, _HOPPER_OUTLINE, 1, 2, 13, 4)
        _r(art, _HOPPER_BODY, 2, 3, 11, 2)
        _r(art, _HOPPER_LIGHT, 4, 3, 7, 1)
        _r(art, _WHITE, 4, 2, 2, 2)
        _r(art, _WHITE, 9, 2, 2, 2)
        _r(art, _BLACK, 5, 3, 1, 1)
        _r(art, _BLACK, 9, 3, 1, 1)
        sprite = _scaled(art)
        _HOPPER_CACHE[key] = sprite
        return sprite

    art = pygame.Surface((15, 16), pygame.SRCALPHA)
    # Frog-like rounded body.
    _r(art, _HOPPER_OUTLINE, 5, 1, 5, 1)
    _r(art, _HOPPER_OUTLINE, 3, 2, 9, 1)
    _r(art, _HOPPER_OUTLINE, 2, 3, 11, 2)
    _r(art, _HOPPER_OUTLINE, 1, 5, 13, 6)
    _r(art, _HOPPER_OUTLINE, 2, 11, 11, 2)
    _r(art, _HOPPER_OUTLINE, 4, 13, 7, 1)
    _r(art, _HOPPER_BODY, 4, 2, 7, 1)
    _r(art, _HOPPER_BODY, 3, 3, 9, 2)
    _r(art, _HOPPER_BODY, 2, 5, 11, 6)
    _r(art, _HOPPER_BODY, 3, 11, 9, 2)
    _r(art, _HOPPER_BODY, 5, 13, 5, 1)
    _r(art, _HOPPER_LIGHT, 4, 2, 5, 1)
    _r(art, _HOPPER_BELLY, 5, 9, 5, 3)
    # Bulging eyes.
    _r(art, _WHITE, 3, 3, 4, 4)
    _r(art, _WHITE, 8, 3, 4, 4)
    _r(art, _BLACK, 5, 4, 2, 2)
    _r(art, _BLACK, 10, 4, 2, 2)
    # Smile.
    _r(art, _HOPPER_MOUTH, 5, 8, 5, 1)
    _r(art, _HOPPER_MOUTH, 4, 7, 1, 1)
    _r(art, _HOPPER_MOUTH, 10, 7, 1, 1)

    if airborne:
        _r(art, _HOPPER_FOOT, 1, 11, 4, 2)
        _r(art, _HOPPER_FOOT, 10, 11, 4, 2)
        _r(art, _HOPPER_OUTLINE, 0, 13, 4, 1)
        _r(art, _HOPPER_OUTLINE, 11, 13, 4, 1)
    else:
        left_shift = 0 if frame == 0 else -1
        right_shift = 0 if frame == 0 else 1
        _r(art, _HOPPER_FOOT, 1 + left_shift, 13, 4, 2)
        _r(art, _HOPPER_FOOT, 10 + right_shift, 13, 4, 2)
        _r(art, _HOPPER_OUTLINE, 1 + left_shift, 15, 4, 1)
        _r(art, _HOPPER_OUTLINE, 10 + right_shift, 15, 4, 1)
    sprite = _scaled(art)
    _HOPPER_CACHE[key] = sprite
    return sprite


class Enemy(Entity):
    """Common stomp, death animation and removal logic for enemies."""

    def __init__(self, x: float, y: float, width: int, height: int) -> None:
        super().__init__(x, y, width, height)
        self.squashed: bool = False
        self.death_timer: float = 0.0
        self.anim_time: float = 0.0
        self.direction: int = -1

    @property
    def removable(self) -> bool:
        """Whether the squashed enemy has finished its short death animation."""
        return (not self.alive) and self.death_timer <= 0.0

    def stomp(self) -> bool:
        """Defeat this enemy by stomping from above."""
        if not self.alive:
            return False
        self.alive = False
        self.squashed = True
        self.death_timer = SQUASH_TIME
        self.vx = 0.0
        self.vy = 0.0
        return True

    def update(self, dt: float, tilemap: "TileMap") -> None:
        """Advance animation or removal timer; live behaviour is subclassed."""
        if dt <= 0.0:
            return
        self.anim_time += dt
        if not self.alive:
            self.death_timer = max(0.0, self.death_timer - dt)
            return
        self._update_alive(dt, tilemap)

    def _update_alive(self, dt: float, tilemap: "TileMap") -> None:
        """Update a living enemy; subclasses must implement this."""
        raise NotImplementedError

    def _handle_patrol_collisions(self, tilemap: "TileMap") -> None:
        """Turn around after hitting a wall or reaching a platform edge."""
        if self.last_collision.hit_left:
            self.direction = 1
        elif self.last_collision.hit_right:
            self.direction = -1
        if self.on_ground and is_near_ledge(self, tilemap, self.direction):
            self.direction *= -1


class Goomba(Enemy):
    """Brown patrolling enemy that walks and turns at ledges."""

    WIDTH = 30
    HEIGHT = 30

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y, self.WIDTH, self.HEIGHT)
        self.direction = -1
        self.last_collision = CollisionInfo()

    def _update_alive(self, dt: float, tilemap: "TileMap") -> None:
        """Walk at constant speed under gravity and patrol platforms."""
        apply_gravity(self, dt)
        self.vx = self.direction * GOOMBA_SPEED
        self.last_collision = move_and_collide(self, tilemap, dt)
        self.on_ground = self.last_collision.hit_bottom or settle_on_ground(self, tilemap)
        self._handle_patrol_collisions(tilemap)
        self.vx = self.direction * GOOMBA_SPEED

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Draw the walking or squashed Goomba."""
        offset_x, offset_y = camera.offset
        screen_x = int(round(self.x)) + offset_x
        screen_y = int(round(self.y)) + offset_y
        if self.squashed:
            sprite = _goomba_art(0, True)
            surface.blit(sprite, (screen_x, screen_y + self.height - sprite.get_height()))
            return
        frame = int(self.anim_time * 6.0) % 2
        surface.blit(_goomba_art(frame, False), (screen_x, screen_y))


class Hopper(Enemy):
    """Green jumping enemy that patrols like a Goomba but leaps periodically."""

    WIDTH = 30
    HEIGHT = 32

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y, self.WIDTH, self.HEIGHT)
        self.direction = -1
        self.jump_timer: float = HOPPER_JUMP_INTERVAL * 0.65
        self.last_collision = CollisionInfo()

    def _update_alive(self, dt: float, tilemap: "TileMap") -> None:
        """Hop forward, patrol platforms and react to walls."""
        apply_gravity(self, dt)
        if self.on_ground:
            self.jump_timer -= dt
            if self.jump_timer <= 0.0:
                self.vy = HOPPER_JUMP_SPEED
                self.jump_timer = HOPPER_JUMP_INTERVAL
                self.on_ground = False
        self.vx = self.direction * HOPPER_SPEED
        self.last_collision = move_and_collide(self, tilemap, dt)
        self.on_ground = self.last_collision.hit_bottom or settle_on_ground(self, tilemap)
        self._handle_patrol_collisions(tilemap)
        self.vx = self.direction * HOPPER_SPEED

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Draw the hopping or squashed Hopper."""
        offset_x, offset_y = camera.offset
        screen_x = int(round(self.x)) + offset_x
        screen_y = int(round(self.y)) + offset_y
        if self.squashed:
            sprite = _hopper_art(0, False, True)
            surface.blit(sprite, (screen_x, screen_y + self.height - sprite.get_height()))
            return
        frame = int(self.anim_time * 8.0) % 2
        sprite = _hopper_art(frame, not self.on_ground, False)
        surface.blit(sprite, (screen_x, screen_y))


def make_enemy(
    kind: str, tile_x: int, tile_y: int, tile_size: int = TILE_SIZE
) -> Enemy:
    """Create an enemy standing on the bottom edge of its spawn tile."""
    bottom = (tile_y + 1) * tile_size
    if kind == "goomba":
        cls: type[Enemy] = Goomba
    elif kind == "hopper":
        cls = Hopper
    else:
        raise ValueError(f"Unknown enemy kind: {kind!r}")
    x = tile_x * tile_size + (tile_size - cls.WIDTH) / 2.0
    return cls(x, float(bottom - cls.HEIGHT))
