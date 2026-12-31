"""Collectible coins, popping block coins, mushrooms and brick debris."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

from config import (
    COIN_SCORE,
    GRAVITY,
    MUSHROOM_EMERGE_TIME,
    MUSHROOM_SPEED,
    TILE_SIZE,
)
from src.engine.physics import (
    aabb_overlap,
    apply_gravity,
    move_and_collide,
    settle_on_ground,
)
from src.entities.base import Entity

if TYPE_CHECKING:
    from src.engine.camera import Camera
    from src.world.tilemap import TileMap

_COIN_DARK = (146, 86, 10)
_COIN_GOLD = (255, 208, 48)
_COIN_LIGHT = (255, 246, 180)
_COIN_SPIN_WIDTHS: tuple[int, ...] = (20, 14, 7, 14)
_COIN_SURFACE_SIZE: tuple[int, int] = (20, 26)
_COIN_FRAME_CACHE: dict[int, pygame.Surface] = {}

_MUSHROOM_SPRITE: pygame.Surface | None = None
_MUSHROOM_SCALE = 2


def _coin_surface(frame: int) -> pygame.Surface:
    """Build and cache one spinning-coin frame as a small sprite surface."""
    cached = _COIN_FRAME_CACHE.get(frame)
    if cached is not None:
        return cached
    width = _COIN_SPIN_WIDTHS[frame]
    sprite = pygame.Surface(_COIN_SURFACE_SIZE, pygame.SRCALPHA)
    # Preserve the original rounding of the left edge around the coin centre.
    left = _COIN_SURFACE_SIZE[0] // 2 + int(round(-width / 2.0))
    rect = pygame.Rect(left, 0, width, _COIN_SURFACE_SIZE[1])
    pygame.draw.ellipse(sprite, _COIN_DARK, rect)
    if width > 8:
        inner = rect.inflate(-4, -4)
        pygame.draw.ellipse(sprite, _COIN_GOLD, inner)
        pygame.draw.rect(
            sprite,
            _COIN_LIGHT,
            (
                inner.centerx - 1,
                inner.top + 4,
                2,
                max(2, inner.height - 8),
            ),
        )
    else:
        pygame.draw.line(
            sprite,
            _COIN_GOLD,
            (rect.centerx, rect.top + 3),
            (rect.centerx, rect.bottom - 3),
            2,
        )
    if pygame.display.get_surface() is not None:
        sprite = sprite.convert_alpha()
    _COIN_FRAME_CACHE[frame] = sprite
    return sprite


def _draw_coin_shape(
    surface: pygame.Surface,
    center_x: float,
    center_y: float,
    anim_time: float,
) -> None:
    """Blit a cached spinning coin frame centred on a screen point."""
    frame = int(anim_time * 8.0) % len(_COIN_SPIN_WIDTHS)
    sprite = _coin_surface(frame)
    surface.blit(
        sprite,
        (
            int(round(center_x)) - _COIN_SURFACE_SIZE[0] // 2,
            int(round(center_y)) - _COIN_SURFACE_SIZE[1] // 2,
        ),
    )


class Coin(Entity):
    """A static, spinning level coin collected by touching it."""

    WIDTH = 20
    HEIGHT = 26
    SCORE = COIN_SCORE

    def __init__(self, x: float, y: float) -> None:
        super().__init__(x, y, self.WIDTH, self.HEIGHT)
        self.anim_time: float = 0.0

    @classmethod
    def from_tile(
        cls, tile_x: int, tile_y: int, tile_size: int = TILE_SIZE
    ) -> "Coin":
        """Create a coin centred inside a tile cell."""
        x = tile_x * tile_size + (tile_size - cls.WIDTH) / 2.0
        y = tile_y * tile_size + (tile_size - cls.HEIGHT) / 2.0
        return cls(x, y)

    @property
    def collectible(self) -> bool:
        """Coins stay collectible until picked up."""
        return self.alive

    def update(self, dt: float) -> None:
        """Advance the coin spin animation."""
        if dt > 0.0:
            self.anim_time += dt

    def try_collect(self, player_rect: pygame.Rect) -> bool:
        """Collect the coin if it overlaps *player_rect* and is still active."""
        if not self.collectible or not aabb_overlap(self.rect, player_rect):
            return False
        self.alive = False
        return True

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Draw the spinning coin."""
        if not self.alive:
            return
        offset_x, offset_y = camera.offset
        _draw_coin_shape(
            surface,
            int(round(self.x)) + offset_x + self.width / 2.0,
            int(round(self.y)) + offset_y + self.height / 2.0,
            self.anim_time,
        )


class PoppingCoin(Entity):
    """Visual coin that jumps out of a struck question block and fades away."""

    WIDTH = 20
    HEIGHT = 26
    DURATION = 0.55
    RISE = 52.0

    def __init__(self, tile_x: int, tile_y: int, tile_size: int = TILE_SIZE) -> None:
        self.center_x = tile_x * tile_size + tile_size / 2.0
        self.start_center_y = tile_y * tile_size - self.HEIGHT / 2.0
        super().__init__(
            self.center_x - self.WIDTH / 2.0,
            self.start_center_y - self.HEIGHT / 2.0,
            self.WIDTH,
            self.HEIGHT,
        )
        self.age: float = 0.0

    def update(self, dt: float) -> None:
        """Rise quickly and disappear when the animation completes."""
        if dt <= 0.0 or not self.alive:
            return
        self.age += dt
        progress = min(1.0, self.age / self.DURATION)
        eased = 1.0 - (1.0 - progress) ** 2
        self.y = self.start_center_y - self.RISE * eased - self.HEIGHT / 2.0
        if self.age >= self.DURATION:
            self.alive = False

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Draw the rising coin in its final animation phase."""
        if not self.alive:
            return
        offset_x, offset_y = camera.offset
        _draw_coin_shape(
            surface,
            self.center_x + offset_x,
            self.y + self.HEIGHT / 2.0 + offset_y,
            self.age,
        )


def _build_mushroom_surface() -> pygame.Surface:
    """Build and cache a red-and-white power-up mushroom sprite."""
    global _MUSHROOM_SPRITE
    if _MUSHROOM_SPRITE is not None:
        return _MUSHROOM_SPRITE

    outline = (74, 34, 22)
    red = (224, 52, 42)
    red_dark = (164, 28, 30)
    cream = (255, 236, 200)
    cream_dark = (214, 178, 132)
    art = pygame.Surface((14, 14), pygame.SRCALPHA)

    def rect(color: tuple[int, int, int], x: int, y: int, w: int, h: int) -> None:
        pygame.draw.rect(art, color, (x, y, w, h))

    # Cap outline and red dome.
    rect(outline, 4, 1, 6, 1)
    rect(outline, 2, 2, 10, 1)
    rect(outline, 1, 3, 12, 2)
    rect(outline, 0, 5, 14, 3)
    rect(red, 4, 2, 6, 1)
    rect(red, 3, 3, 8, 1)
    rect(red, 2, 4, 10, 1)
    rect(red_dark, 1, 6, 12, 1)
    # White spots.
    rect(cream, 3, 4, 2, 2)
    rect(cream, 9, 4, 2, 2)
    rect(cream, 6, 2, 2, 2)
    rect(cream, 6, 5, 2, 1)
    # Stem and face.
    rect(outline, 3, 7, 8, 1)
    rect(outline, 3, 8, 1, 5)
    rect(outline, 10, 7, 1, 6)
    rect(outline, 4, 13, 6, 1)
    rect(cream, 4, 8, 6, 5)
    rect(cream_dark, 4, 12, 6, 1)
    rect(outline, 5, 10, 1, 2)
    rect(outline, 8, 10, 1, 2)
    sprite = pygame.transform.scale(
        art, (art.get_width() * _MUSHROOM_SCALE, art.get_height() * _MUSHROOM_SCALE)
    )
    _MUSHROOM_SPRITE = sprite
    return sprite


class Mushroom(Entity):
    """Super-mushroom power-up that emerges from a block and walks around."""

    WIDTH = 28
    HEIGHT = 28

    def __init__(
        self,
        x: float,
        y: float,
        *,
        emerging_from_y: float | None = None,
        emerge_time: float = MUSHROOM_EMERGE_TIME,
    ) -> None:
        super().__init__(x, y, self.WIDTH, self.HEIGHT)
        self.target_y: float = float(y)
        self.start_y: float = float(
            y if emerging_from_y is None else emerging_from_y
        )
        self.emerging: bool = emerging_from_y is not None
        self.emerge_time: float = max(0.001, emerge_time) if self.emerging else 0.0
        self.emerge_timer: float = self.emerge_time
        if self.emerging:
            self.y = self.start_y
            self.vx = 0.0
        else:
            self.vx = float(MUSHROOM_SPEED)
        self.anim_time: float = 0.0

    @classmethod
    def from_block(
        cls, tile_x: int, tile_y: int, tile_size: int = TILE_SIZE
    ) -> "Mushroom":
        """Create a mushroom that rises out of the block above the tile grid."""
        x = tile_x * tile_size + (tile_size - cls.WIDTH) / 2.0
        block_top = float(tile_y * tile_size)
        target_y = block_top - cls.HEIGHT
        return cls(
            x,
            target_y,
            emerging_from_y=block_top,
            emerge_time=MUSHROOM_EMERGE_TIME,
        )

    @property
    def collectible(self) -> bool:
        """A mushroom can only be picked up after fully emerging."""
        return self.alive and not self.emerging

    def update(self, dt: float, tilemap: "TileMap") -> None:
        """Emerge, then walk under gravity with wall bounces."""
        if dt <= 0.0 or not self.alive:
            return
        self.anim_time += dt
        if self.emerging:
            self.emerge_timer = max(0.0, self.emerge_timer - dt)
            progress = 1.0 - self.emerge_timer / self.emerge_time
            self.y = self.start_y + (self.target_y - self.start_y) * progress
            if self.emerge_timer <= 0.0:
                self.emerging = False
                self.y = self.target_y
                self.vx = float(MUSHROOM_SPEED)
            return

        apply_gravity(self, dt)
        info = move_and_collide(self, tilemap, dt)
        if info.hit_right:
            self.vx = -abs(MUSHROOM_SPEED)
        elif info.hit_left:
            self.vx = abs(MUSHROOM_SPEED)
        self.on_ground = info.hit_bottom or settle_on_ground(self, tilemap)
        if self.y > tilemap.pixel_height + 96:
            self.alive = False
            self.vx = 0.0

    def try_collect(self, player_rect: pygame.Rect) -> bool:
        """Pick up the mushroom when touching an active player rectangle."""
        if not self.collectible or not aabb_overlap(self.rect, player_rect):
            return False
        self.alive = False
        self.vx = 0.0
        return True

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Draw the mushroom sprite."""
        if not self.alive:
            return
        offset_x, offset_y = camera.offset
        surface.blit(
            _build_mushroom_surface(),
            (int(round(self.x)) + offset_x, int(round(self.y)) + offset_y),
        )


class Debris(Entity):
    """Small brick fragment kicked out when a big player breaks a brick."""

    def __init__(
        self,
        x: float,
        y: float,
        vx: float,
        vy: float,
        color: tuple[int, int, int],
        size: int = 8,
        lifetime: float = 0.75,
    ) -> None:
        super().__init__(x, y, size, size)
        self.vx = vx
        self.vy = vy
        self.color = color
        self.age = 0.0
        self.lifetime = lifetime

    def update(self, dt: float) -> None:
        """Fly under gravity and expire after the lifetime."""
        if dt <= 0.0 or not self.alive:
            return
        self.age += dt
        self.vy += GRAVITY * 0.6 * dt
        self.x += self.vx * dt
        self.y += self.vy * dt
        if self.age >= self.lifetime:
            self.alive = False

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Draw a small rotating-looking brick square."""
        if not self.alive:
            return
        offset_x, offset_y = camera.offset
        rect = pygame.Rect(
            int(round(self.x)) + offset_x,
            int(round(self.y)) + offset_y,
            self.width,
            self.height,
        )
        pygame.draw.rect(surface, self.color, rect)
        pygame.draw.rect(surface, (112, 52, 24), rect, 1)


def spawn_brick_debris(
    tile_x: int, tile_y: int, tile_size: int = TILE_SIZE
) -> list[Debris]:
    """Create four debris particles for a brick broken at *tile_x, tile_y*."""
    origin_x = tile_x * tile_size + tile_size / 2.0
    origin_y = tile_y * tile_size + tile_size / 2.0
    velocities = (
        (-130.0, -330.0),
        (120.0, -360.0),
        (-90.0, -230.0),
        (150.0, -250.0),
    )
    particles: list[Debris] = []
    for index, (vx, vy) in enumerate(velocities):
        size = 8 if index % 2 == 0 else 7
        particles.append(
            Debris(
                origin_x - size / 2.0,
                origin_y - size / 2.0,
                vx,
                vy,
                (214, 96, 32) if index % 2 == 0 else (178, 70, 24),
                size=size,
            )
        )
    return particles
