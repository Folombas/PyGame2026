"""Side-scrolling camera with smooth follow and world-bound clamping."""

from __future__ import annotations

import math

import pygame

from config import (
    CAMERA_ANCHOR_X,
    CAMERA_ANCHOR_Y,
    CAMERA_SMOOTHNESS,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)


class Camera:
    """A 2D camera that follows a target rect inside a rectangular world."""

    def __init__(
        self,
        viewport_width: int = WINDOW_WIDTH,
        viewport_height: int = WINDOW_HEIGHT,
        world_width: int = WINDOW_WIDTH,
        world_height: int = WINDOW_HEIGHT,
        smoothness: float = CAMERA_SMOOTHNESS,
    ) -> None:
        if viewport_width <= 0 or viewport_height <= 0:
            raise ValueError("Viewport dimensions must be positive")
        if smoothness <= 0:
            raise ValueError("Smoothness must be positive")
        self.viewport_width = viewport_width
        self.viewport_height = viewport_height
        self.world_width = max(world_width, viewport_width)
        self.world_height = max(world_height, viewport_height)
        self.smoothness = smoothness
        self.x: float = 0.0
        self.y: float = 0.0

    def _desired_position(
        self, target: pygame.Rect, look_ahead: float = 0.0
    ) -> tuple[float, float]:
        """Return the ideal top-left camera position for *target*."""
        desired_x = target.centerx + look_ahead - self.viewport_width * CAMERA_ANCHOR_X
        desired_y = target.centery - self.viewport_height * CAMERA_ANCHOR_Y
        return desired_x, desired_y

    def clamp(self) -> None:
        """Keep the view inside the world boundaries."""
        max_x = max(0.0, float(self.world_width - self.viewport_width))
        max_y = max(0.0, float(self.world_height - self.viewport_height))
        self.x = min(max(self.x, 0.0), max_x)
        self.y = min(max(self.y, 0.0), max_y)

    def snap_to(self, target: pygame.Rect, look_ahead: float = 0.0) -> None:
        """Immediately center the camera on *target* without smoothing."""
        self.x, self.y = self._desired_position(target, look_ahead)
        self.clamp()

    def follow(self, target: pygame.Rect, dt: float, look_ahead: float = 0.0) -> None:
        """Smoothly move the camera toward *target* using frame-rate safe easing."""
        if dt <= 0.0:
            return
        desired_x, desired_y = self._desired_position(target, look_ahead)
        alpha = 1.0 - math.exp(-self.smoothness * min(dt, 0.1))
        self.x += (desired_x - self.x) * alpha
        self.y += (desired_y - self.y) * alpha
        self.clamp()

    @property
    def offset(self) -> tuple[int, int]:
        """Integer world-to-screen translation for crisp pixel rendering."""
        return -int(round(self.x)), -int(round(self.y))

    @property
    def view_rect(self) -> pygame.Rect:
        """World-space rectangle currently visible through the camera."""
        return pygame.Rect(
            int(round(self.x)),
            int(round(self.y)),
            self.viewport_width,
            self.viewport_height,
        )

    def world_to_screen(self, x: float, y: float) -> tuple[int, int]:
        """Convert a world-space point to integer screen coordinates."""
        offset_x, offset_y = self.offset
        return int(round(x)) + offset_x, int(round(y)) + offset_y

    def screen_to_world(self, x: float, y: float) -> tuple[float, float]:
        """Convert a screen-space point to world coordinates."""
        return x + self.x, y + self.y
