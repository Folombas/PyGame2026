"""PyMario entry point and main game loop."""

from __future__ import annotations

import pygame

from config import FPS, GAME_TITLE, MAX_DT, WINDOW_HEIGHT, WINDOW_WIDTH


class Game:
    """Owns the window, the game loop and (eventually) the whole game state."""

    def __init__(self) -> None:
        pygame.init()
        self.screen = pygame.display.set_mode((WINDOW_WIDTH, WINDOW_HEIGHT))
        pygame.display.set_caption(GAME_TITLE)
        self.clock = pygame.time.Clock()
        self.running = True

    def handle_event(self, event: pygame.event.Event) -> None:
        """React to a single pygame event."""
        if event.type == pygame.QUIT:
            self.running = False
        elif event.type == pygame.KEYDOWN and event.key == pygame.K_ESCAPE:
            self.running = False

    def update(self, dt: float) -> None:
        """Advance the game simulation by *dt* seconds."""

    def draw(self) -> None:
        """Render the current frame."""
        self.screen.fill((86, 148, 255))
        pygame.display.flip()

    def run(self) -> None:
        """Run the main loop at a fixed target frame rate."""
        while self.running:
            dt = min(self.clock.tick(FPS) / 1000.0, MAX_DT)
            for event in pygame.event.get():
                self.handle_event(event)
            self.update(dt)
            self.draw()
        pygame.quit()


def main() -> None:
    """Start PyMario."""
    Game().run()


if __name__ == "__main__":
    main()
