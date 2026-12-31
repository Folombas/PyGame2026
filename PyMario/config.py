"""Configuration constants for PyMario."""

from __future__ import annotations

# Window and loop
GAME_TITLE: str = "PyMario"
WINDOW_WIDTH: int = 960
WINDOW_HEIGHT: int = 540
FPS: int = 60
FIXED_DT: float = 1.0 / 60.0
MAX_DT: float = 1.0 / 30.0
MAX_FRAME_TIME: float = 0.25
MAX_STEPS_PER_FRAME: int = 5
TILE_SIZE: int = 36

# Game rules
START_LIVES: int = 3
MAX_LIVES: int = 9
COIN_SCORE: int = 100
BLOCK_COIN_SCORE: int = 200
STOMP_SCORE: int = 200
MUSHROOM_SCORE: int = 1000
BRICK_SCORE: int = 50
LEVEL_CLEAR_BONUS: int = 1000
TIME_BONUS_PER_SECOND: int = 10
COINS_FOR_EXTRA_LIFE: int = 100
INVULNERABILITY_TIME: float = 2.0
RESPAWN_INVULNERABILITY: float = 1.5

# Player physics
GRAVITY: float = 2100.0
MAX_FALL_SPEED: float = 900.0
PLAYER_MAX_SPEED: float = 250.0
PLAYER_ACCEL: float = 2300.0
PLAYER_AIR_ACCEL: float = 1650.0
PLAYER_FRICTION: float = 2600.0
PLAYER_AIR_FRICTION: float = 350.0
PLAYER_JUMP_SPEED: float = -760.0
JUMP_CUT_MULTIPLIER: float = 0.5
COYOTE_TIME: float = 0.10
JUMP_BUFFER_TIME: float = 0.12
STOMP_BOUNCE_SPEED: float = -530.0
STOMP_BOUNCE_HELD_SPEED: float = -750.0
CLIMB_SPEED: float = 170.0
CLIMB_REGRAB_LOCK: float = 0.25
PLAYER_SMALL_SIZE: tuple[int, int] = (24, 32)
PLAYER_BIG_SIZE: tuple[int, int] = (28, 44)

# Enemies and items
GOOMBA_SPEED: float = 65.0
HOPPER_SPEED: float = 48.0
HOPPER_JUMP_SPEED: float = -560.0
HOPPER_JUMP_INTERVAL: float = 1.35
MUSHROOM_SPEED: float = 90.0
MUSHROOM_EMERGE_TIME: float = 0.45
BLOCK_BUMP_TIME: float = 0.18
SQUASH_TIME: float = 0.35

# Audio
AUDIO_SAMPLE_RATE: int = 22050
AUDIO_CHANNELS: int = 1
AUDIO_BUFFER: int = 512

# Rendering
CAMERA_SMOOTHNESS: float = 7.0
CAMERA_LOOK_AHEAD: float = 56.0
CAMERA_ANCHOR_X: float = 0.40
CAMERA_ANCHOR_Y: float = 0.58
CAMERA_DEADZONE: float = 44.0

# Palette (pixel-art inspired)
COLORS: dict[str, tuple[int, int, int]] = {
    "sky_top": (78, 140, 255),
    "sky_bottom": (168, 224, 255),
    "white": (255, 255, 255),
    "black": (20, 18, 28),
    "hud_bg": (15, 18, 40),
    "hud_text": (255, 255, 255),
    "hud_accent": (255, 214, 76),
    "red": (226, 48, 42),
    "red_dark": (150, 24, 28),
    "skin": (255, 202, 150),
    "skin_dark": (214, 150, 100),
    "brown": (116, 62, 28),
    "brown_dark": (68, 34, 18),
    "blue": (44, 96, 220),
    "blue_dark": (24, 52, 140),
    "yellow": (255, 208, 48),
    "yellow_dark": (196, 124, 12),
    "green": (58, 176, 68),
    "green_dark": (24, 104, 42),
    "green_light": (144, 224, 96),
    "dirt": (178, 100, 42),
    "dirt_dark": (124, 62, 30),
    "dirt_light": (218, 142, 74),
    "stone": (156, 160, 178),
    "stone_dark": (86, 88, 112),
}
