"""Base entity shared by the player, enemies and items."""

from __future__ import annotations

from typing import TYPE_CHECKING

import pygame

if TYPE_CHECKING:
    from src.engine.camera import Camera


class Entity:
    """A rectangular dynamic object living in world coordinates."""

    def __init__(self, x: float, y: float, width: int, height: int) -> None:
        self.x: float = float(x)
        self.y: float = float(y)
        self.width: int = int(width)
        self.height: int = int(height)
        self.vx: float = 0.0
        self.vy: float = 0.0
        self.on_ground: bool = False
        self.alive: bool = True

    @property
    def rect(self) -> pygame.Rect:
        """Integer axis-aligned collision rectangle for overlap checks."""
        return pygame.Rect(
            int(round(self.x)),
            int(round(self.y)),
            self.width,
            self.height,
        )

    @property
    def centerx(self) -> float:
        """Horizontal centre of the entity in world coordinates."""
        return self.x + self.width * 0.5

    @property
    def centery(self) -> float:
        """Vertical centre of the entity in world coordinates."""
        return self.y + self.height * 0.5

    @property
    def bottom(self) -> float:
        """Bottom edge of the entity in world coordinates."""
        return self.y + self.height

    def update(self, dt: float) -> None:
        """Advance entity state. Subclasses override this as needed."""
        raise NotImplementedError

    def draw(self, surface: pygame.Surface, camera: "Camera") -> None:
        """Render the entity using the current camera. Subclasses override."""
        raise NotImplementedError
