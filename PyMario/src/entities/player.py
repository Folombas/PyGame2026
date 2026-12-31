"""Player controller: movement, jump physics and small/big power states."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

import pygame

from config import (
    CLIMB_REGRAB_LOCK,
    CLIMB_SPEED,
    COYOTE_TIME,
    GRAVITY,
    INVULNERABILITY_TIME,
    JUMP_BUFFER_TIME,
    JUMP_CUT_MULTIPLIER,
    MAX_FALL_SPEED,
    PLAYER_ACCEL,
    PLAYER_AIR_ACCEL,
    PLAYER_AIR_FRICTION,
    PLAYER_BIG_SIZE,
    PLAYER_FRICTION,
    PLAYER_JUMP_SPEED,
    PLAYER_MAX_SPEED,
    PLAYER_SMALL_SIZE,
    STOMP_BOUNCE_HELD_SPEED,
    STOMP_BOUNCE_SPEED,
)
from src.engine.physics import (
    CollisionInfo,
    TileHit,
    move_and_collide,
    rect_overlaps_solid,
    settle_on_ground,
)
from src.entities.base import Entity

if TYPE_CHECKING:
    from src.engine.camera import Camera
    from src.world.tilemap import TileMap

JUMP_CUT_VELOCITY: float = PLAYER_JUMP_SPEED * JUMP_CUT_MULTIPLIER


@dataclass(frozen=True)
class PlayerInput:
    """One frame of player intent, independent from the keyboard layer."""

    left: bool = False
    right: bool = False
    jump_pressed: bool = False
    jump_held: bool = False
    up: bool = False
    down: bool = False


def _move_towards(value: float, target: float, max_delta: float) -> float:
    """Move *value* toward *target* by at most *max_delta*."""
    if value < target:
        return min(value + max_delta, target)
    if value > target:
        return max(value - max_delta, target)
    return value


# Sprite palette used by the procedural hero drawing helpers.
_RED = (226, 48, 42)
_RED_DARK = (148, 24, 28)
_SKIN = (255, 202, 150)
_SKIN_DARK = (208, 142, 96)
_BROWN = (96, 48, 22)
_BROWN_DARK = (62, 30, 14)
_BLUE = (44, 96, 220)
_BLUE_DARK = (24, 52, 140)
_YELLOW = (255, 208, 48)
_WHITE = (255, 255, 255)
_BLACK = (24, 20, 30)
_SCALE = 2

_SMALL_ART_SIZE: tuple[int, int] = (12, 16)
_BIG_ART_SIZE: tuple[int, int] = (14, 22)

_SPRITE_CACHE: dict[tuple[bool, int, int, bool], pygame.Surface] = {}


def _rect(
    surface: pygame.Surface,
    color: tuple[int, int, int],
    x: int,
    y: int,
    width: int,
    height: int,
) -> None:
    """Draw a logical pixel rectangle on an art-sized surface."""
    pygame.draw.rect(surface, color, (x, y, width, height))


def _draw_small_hero(
    art: pygame.Surface, frame: int, airborne: bool
) -> None:
    """Draw the 12x16 logical-pixel small hero."""
    # Cap and face.
    _rect(art, _RED, 4, 0, 5, 1)
    _rect(art, _RED, 3, 1, 7, 1)
    _rect(art, _RED, 2, 2, 9, 1)
    _rect(art, _WHITE, 6, 2, 2, 1)
    _rect(art, _RED_DARK, 2, 3, 10, 1)
    _rect(art, _BROWN, 2, 4, 2, 3)
    _rect(art, _SKIN, 4, 4, 5, 3)
    _rect(art, _SKIN_DARK, 9, 5, 1, 2)
    _rect(art, _BLACK, 7, 4, 1, 2)
    _rect(art, _BROWN, 5, 6, 4, 1)

    # Shirt, arms and overalls.
    _rect(art, _RED, 2, 7, 8, 3)
    _rect(art, _RED_DARK, 1, 7, 2, 3)
    _rect(art, _RED, 9, 7, 2, 3)
    if airborne:
        _rect(art, _SKIN, 1, 6, 2, 1)
        _rect(art, _SKIN, 9, 6, 2, 1)
    else:
        _rect(art, _SKIN, 1, 10, 2, 1)
        _rect(art, _SKIN, 9, 10, 2, 1)
    _rect(art, _BLUE, 3, 9, 6, 4)
    _rect(art, _BLUE_DARK, 3, 12, 6, 1)
    _rect(art, _YELLOW, 4, 10, 1, 1)
    _rect(art, _YELLOW, 7, 10, 1, 1)

    _draw_small_legs(art, frame, airborne)


def _draw_small_legs(art: pygame.Surface, frame: int, airborne: bool) -> None:
    """Draw legs and shoes of the small hero for a walk/air pose."""
    if airborne:
        _rect(art, _BLUE, 3, 13, 2, 2)
        _rect(art, _BROWN, 2, 15, 3, 1)
        _rect(art, _BLUE, 7, 14, 2, 1)
        _rect(art, _BROWN, 7, 15, 4, 1)
        return
    _rect(art, _BLUE, 3, 13, 2, 2)
    _rect(art, _BLUE, 7, 13, 2, 2)
    if frame == 1:
        _rect(art, _BROWN, 1, 15, 4, 1)
        _rect(art, _BROWN, 8, 15, 3, 1)
    elif frame == 3:
        _rect(art, _BROWN, 2, 15, 3, 1)
        _rect(art, _BROWN, 7, 15, 4, 1)
    else:
        _rect(art, _BROWN, 2, 15, 3, 1)
        _rect(art, _BROWN, 7, 15, 3, 1)


def _draw_big_hero(art: pygame.Surface, frame: int, airborne: bool) -> None:
    """Draw the 14x22 logical-pixel big hero."""
    # Cap and face.
    _rect(art, _RED, 5, 0, 4, 1)
    _rect(art, _RED, 4, 1, 6, 1)
    _rect(art, _RED, 3, 2, 8, 1)
    _rect(art, _WHITE, 7, 2, 2, 1)
    _rect(art, _RED, 2, 3, 10, 1)
    _rect(art, _RED_DARK, 2, 4, 11, 1)
    _rect(art, _BROWN, 3, 5, 2, 4)
    _rect(art, _SKIN, 5, 5, 6, 4)
    _rect(art, _SKIN_DARK, 11, 6, 1, 3)
    _rect(art, _BLACK, 8, 6, 1, 2)
    _rect(art, _BROWN, 6, 8, 5, 1)

    # Shirt, arms and overalls.
    _rect(art, _RED, 2, 9, 10, 4)
    _rect(art, _RED_DARK, 1, 9, 2, 4)
    _rect(art, _RED, 11, 9, 2, 4)
    if airborne:
        _rect(art, _SKIN, 1, 8, 2, 1)
        _rect(art, _SKIN, 11, 8, 2, 1)
    else:
        _rect(art, _SKIN, 1, 12, 2, 2)
        _rect(art, _SKIN, 11, 12, 2, 2)
    _rect(art, _BLUE, 4, 11, 6, 6)
    _rect(art, _BLUE_DARK, 4, 16, 6, 1)
    _rect(art, _BLUE, 5, 9, 1, 2)
    _rect(art, _BLUE, 8, 9, 1, 2)
    _rect(art, _YELLOW, 5, 12, 1, 1)
    _rect(art, _YELLOW, 8, 12, 1, 1)

    _draw_big_legs(art, frame, airborne)


def _draw_big_legs(art: pygame.Surface, frame: int, airborne: bool) -> None:
    """Draw legs and shoes of the big hero for a walk/air pose."""
    if airborne:
        _rect(art, _BLUE, 4, 17, 2, 3)
        _rect(art, _BROWN, 3, 20, 4, 2)
        _rect(art, _BLUE, 8, 18, 2, 2)
        _rect(art, _BROWN, 8, 20, 4, 2)
        return
    _rect(art, _BLUE, 4, 17, 2, 3)
    _rect(art, _BLUE, 8, 17, 2, 3)
    if frame == 1:
        _rect(art, _BROWN, 2, 20, 5, 2)
        _rect(art, _BROWN, 9, 20, 4, 2)
    elif frame == 3:
        _rect(art, _BROWN, 3, 20, 4, 2)
        _rect(art, _BROWN, 8, 20, 5, 2)
    else:
        _rect(art, _BROWN, 3, 20, 4, 2)
        _rect(art, _BROWN, 8, 20, 4, 2)


def _build_sprite(big: bool, facing: int, frame: int, airborne: bool) -> pygame.Surface:
    """Build and cache a procedural hero sprite."""
    cache_key = (big, facing, frame, airborne)
    cached = _SPRITE_CACHE.get(cache_key)
    if cached is not None:
        return cached

    art_width, art_height = _BIG_ART_SIZE if big else _SMALL_ART_SIZE
    art = pygame.Surface((art_width, art_height), pygame.SRCALPHA)
    if big:
        _draw_big_hero(art, frame, airborne)
    else:
        _draw_small_hero(art, frame, airborne)
    sprite = pygame.transform.scale(
        art, (art_width * _SCALE, art_height * _SCALE)
    )
    if facing < 0:
        sprite = pygame.transform.flip(sprite, True, False)
    _SPRITE_CACHE[cache_key] = sprite
    return sprite


class Player(Entity):
    """Hero with acceleration, friction, variable jump and power-up states."""

    def __init__(self, x: float, y: float, invulnerable: float = 0.0) -> None:
        width, height = PLAYER_SMALL_SIZE
        super().__init__(x, y, width, height)
        self.is_big: bool = False
        self.facing: int = 1
        self.coyote_timer: float = 0.0
        self.jump_buffer_timer: float = 0.0
        self.invulnerable_timer: float = max(0.0, invulnerable)
        self.anim_time: float = 0.0
        self.prev_bottom: float = self.y + self.height
        self.head_bumps: list[TileHit] = []
        self.last_collision: CollisionInfo = CollisionInfo()
        self.jumped_this_frame: bool = False
        self.climbing: bool = False
        self.climb_lock_timer: float = 0.0

    @property
    def power_state(self) -> str:
        """Return ``"big"`` for super state and ``"small"`` otherwise."""
        return "big" if self.is_big else "small"

    def grow(self, tilemap: "TileMap | None" = None) -> bool:
        """Switch from small to big while keeping the feet in place.

        When *tilemap* is supplied, the larger body is checked for headroom
        and wall clearance first. If there is not enough room (for example
        under a low ceiling), the player stays small and ``False`` is returned
        instead of clipping into solid tiles.
        """
        if self.is_big:
            return False
        bottom = self.y + self.height
        center_x = self.centerx
        new_width, new_height = PLAYER_BIG_SIZE
        new_y = bottom - new_height
        new_x = center_x - new_width * 0.5
        if tilemap is not None:
            max_shift = max(0, int(new_width - self.width))
            offsets = [0.0]
            for distance in range(1, max_shift + 1):
                offsets.extend((-float(distance), float(distance)))
            placed_x: float | None = None
            for offset in offsets:
                candidate_x = new_x + offset
                if not rect_overlaps_solid(
                    tilemap, candidate_x, new_y, new_width, new_height
                ):
                    placed_x = candidate_x
                    break
            if placed_x is None:
                return False
            new_x = placed_x
        self.is_big = True
        self.width, self.height = new_width, new_height
        self.x = new_x
        self.y = new_y
        return True

    def shrink(self) -> bool:
        """Switch from big to small and grant temporary invulnerability."""
        if not self.is_big:
            return False
        bottom = self.y + self.height
        center_x = self.centerx
        self.is_big = False
        self.width, self.height = PLAYER_SMALL_SIZE
        self.x = center_x - self.width * 0.5
        self.y = bottom - self.height
        self.invulnerable_timer = max(self.invulnerable_timer, INVULNERABILITY_TIME)
        return True

    def take_damage(self) -> str:
        """Apply enemy damage.

        Returns ``"ignored"`` during invulnerability, ``"shrink"`` when a big
        player loses the power-up, or ``"dead"`` when a small player is hit.
        """
        if not self.alive or self.invulnerable_timer > 0.0:
            return "ignored"
        if self.is_big:
            self.shrink()
            return "shrink"
        self.alive = False
        return "dead"

    def bounce(self, held_jump: bool) -> None:
        """Bounce upward after stomping an enemy."""
        self.vy = STOMP_BOUNCE_HELD_SPEED if held_jump else STOMP_BOUNCE_SPEED
        self.on_ground = False
        self.coyote_timer = 0.0

    def _try_jump(self) -> bool:
        """Spend the jump buffer and coyote window to start a jump."""
        if self.jump_buffer_timer <= 0.0 or self.coyote_timer <= 0.0:
            return False
        self.vy = PLAYER_JUMP_SPEED
        self.on_ground = False
        self.coyote_timer = 0.0
        self.jump_buffer_timer = 0.0
        self.jumped_this_frame = True
        return True

    def update(
        self, dt: float, player_input: PlayerInput, tilemap: "TileMap"
    ) -> None:
        """Simulate one frame of input, jump logic and tile collisions."""
        self.head_bumps = []
        self.jumped_this_frame = False
        self.prev_bottom = self.y + self.height
        if dt <= 0.0:
            return

        self.anim_time += dt
        if self.invulnerable_timer > 0.0:
            self.invulnerable_timer = max(0.0, self.invulnerable_timer - dt)
        if self.climb_lock_timer > 0.0:
            self.climb_lock_timer = max(0.0, self.climb_lock_timer - dt)
        if not self.alive:
            return

        # Horizontal acceleration and friction.
        direction = 0
        if player_input.left and not player_input.right:
            direction = -1
        elif player_input.right and not player_input.left:
            direction = 1

        if direction != 0:
            self.facing = direction
            accel = PLAYER_ACCEL if self.on_ground else PLAYER_AIR_ACCEL
            self.vx = _move_towards(
                self.vx, direction * PLAYER_MAX_SPEED, accel * dt
            )
        else:
            friction = PLAYER_FRICTION if self.on_ground else PLAYER_AIR_FRICTION
            self.vx = _move_towards(self.vx, 0.0, friction * dt)

        # Coyote time counts down after leaving the ground.
        if self.on_ground:
            self.coyote_timer = COYOTE_TIME
        else:
            self.coyote_timer = max(0.0, self.coyote_timer - dt)

        # A jump press opens the buffer for a short time.
        if player_input.jump_pressed:
            self.jump_buffer_timer = JUMP_BUFFER_TIME
        else:
            self.jump_buffer_timer = max(0.0, self.jump_buffer_timer - dt)

        # Vines: holding up/down while overlapping a climbable cell grabs the
        # vine. While attached gravity is suspended and vertical input moves
        # at CLIMB_SPEED; a jump press leaps off the vine.
        on_vine = tilemap.climbable_at_rect(self.rect)
        can_grab = self.climb_lock_timer <= 0.0
        climb_up = player_input.up and not player_input.down
        climb_down = player_input.down and not player_input.up
        # Down only grabs while airborne: standing on the floor at the foot of
        # a vine must not trap the hero in a climbing state.
        wants_climb = climb_up or (climb_down and not self.on_ground)
        if on_vine and can_grab and wants_climb:
            self.climbing = True
        elif not on_vine or (self.on_ground and not wants_climb):
            self.climbing = False

        jumped = False
        if self.climbing:
            bounds = tilemap.climbable_bounds_at_rect(self.rect)
            if bounds is not None:
                # Keep the body inside the vine segment so holding up/down at
                # either end hangs safely instead of drifting past the tip.
                min_y = float(bounds[0])
                max_y = max(min_y, float(bounds[1] - self.height))
                if self.y < min_y:
                    self.y = min_y
                elif self.y > max_y:
                    self.y = max_y
            if player_input.up and not player_input.down:
                self.vy = -CLIMB_SPEED
            elif player_input.down and not player_input.up:
                self.vy = CLIMB_SPEED
            else:
                self.vy = 0.0
            if bounds is not None:
                if self.vy < 0.0 and self.y + self.vy * dt <= min_y:
                    self.vy = 0.0 if self.y <= min_y else (min_y - self.y) / dt
                elif self.vy > 0.0 and self.y + self.vy * dt >= max_y:
                    self.vy = 0.0 if self.y >= max_y else (max_y - self.y) / dt
            if self.jump_buffer_timer > 0.0:
                # Jump off the vine with the same launch speed as a ground jump.
                self.climbing = False
                self.climb_lock_timer = CLIMB_REGRAB_LOCK
                self.vy = PLAYER_JUMP_SPEED
                self.on_ground = False
                self.coyote_timer = 0.0
                self.jump_buffer_timer = 0.0
                self.jumped_this_frame = True
                jumped = True
            else:
                # Horizontal input does not drag the hero off the vine while
                # attached; use the jump button to leap away instead.
                self.vx = 0.0
        else:
            self.vy = min(self.vy + GRAVITY * dt, MAX_FALL_SPEED)
            jumped = self._try_jump()

            # Releasing jump early clips upward velocity for a variable jump
            # height. Do not cut on the very frame the jump starts: a very fast
            # tap between two simulation steps must still give a minimum hop.
            if (
                not player_input.jump_held
                and not jumped
                and self.vy < JUMP_CUT_VELOCITY
            ):
                self.vy = JUMP_CUT_VELOCITY

        self.last_collision = move_and_collide(self, tilemap, dt)
        info = self.last_collision
        self.on_ground = info.hit_bottom or settle_on_ground(self, tilemap)
        if info.hit_top:
            self.head_bumps = list(info.top_tiles)
        if self.climbing and (
            not tilemap.climbable_at_rect(self.rect)
            or (self.on_ground and self.vy >= 0.0)
        ):
            # Leaving the vine or reaching solid ground while descending
            # dismounts cleanly so normal walking/jumping resumes on the floor.
            self.climbing = False
        if self.on_ground:
            self.coyote_timer = COYOTE_TIME
            # A buffered press landing on the same frame still triggers a jump.
            if not jumped and self.jump_buffer_timer > 0.0:
                self._try_jump()

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Render the hero with a blinking effect while invulnerable."""
        if not self.alive:
            return
        if self.invulnerable_timer > 0.0 and int(self.invulnerable_timer * 20) % 2 == 0:
            return
        airborne = not self.on_ground
        if airborne:
            frame = 0
        elif abs(self.vx) > 20.0:
            frame = int(self.anim_time * 10.0) % 4
        else:
            frame = 0
        sprite = _build_sprite(self.is_big, self.facing, frame, airborne)
        offset_x, offset_y = camera.offset
        surface.blit(
            sprite,
            (int(round(self.x)) + offset_x, int(round(self.y)) + offset_y),
        )
