"""PyMario entry point, game state machine and main loop."""

from __future__ import annotations

from pathlib import Path

import pygame

from config import (
    AUDIO_BUFFER,
    AUDIO_CHANNELS,
    AUDIO_SAMPLE_RATE,
    BLOCK_COIN_SCORE,
    BRICK_SCORE,
    CAMERA_DEADZONE,
    CAMERA_LOOK_AHEAD,
    COIN_SCORE,
    FIXED_DT,
    FPS,
    GAME_TITLE,
    MAX_DT,
    MAX_FRAME_TIME,
    MAX_STEPS_PER_FRAME,
    MUSHROOM_SCORE,
    PLAYER_SMALL_SIZE,
    RESPAWN_INVULNERABILITY,
    STOMP_SCORE,
    WINDOW_HEIGHT,
    WINDOW_WIDTH,
)
from src.audio.sound_manager import SoundManager
from src.audio.theme_audio import ThemeAudio
from src.progress import ProgressState, on_coin_collected, on_enemy_stomped, on_player_damaged, on_vine_climb, on_level_completed, on_level_start
from src.engine.camera import Camera
from src.engine.physics import aabb_overlap
from src.entities.base import Entity
from src.entities.enemies import Enemy, make_enemy
from src.entities.items import (
    Coin,
    Mushroom,
    PoppingCoin,
    spawn_brick_debris,
)
from src.entities.player import Player, PlayerInput
from src.ui.hud import HUD
from src.ui.menus import (
    GameState,
    draw_game_over,
    draw_level_complete,
    draw_main_menu,
    draw_pause,
    draw_victory,
)
from src.world.background import THEME_LABELS, draw_background, menu_camera_x
from src.world.levels import LEVELS, LevelDefinition
from src.save import default_save_path, load_high_score, save_high_score  # re-exported for patch points
from src.session import GameSession, LevelSession
from src.world.tilemap import BlockHit, TileMap

_LEFT_KEYS = (pygame.K_LEFT, pygame.K_a)
_RIGHT_KEYS = (pygame.K_RIGHT, pygame.K_d)
_JUMP_KEYS = (pygame.K_SPACE, pygame.K_UP, pygame.K_w)
_UP_KEYS = (pygame.K_UP, pygame.K_w)
_DOWN_KEYS = (pygame.K_DOWN, pygame.K_s)
_PAUSE_KEYS = (pygame.K_p, pygame.K_ESCAPE)
_CONFIRM_KEYS = (pygame.K_RETURN, pygame.K_KP_ENTER)
_FALLBACK_FILL = (86, 148, 255)


class Game:
    """Coordinates input, simulation, rendering and the state machine."""

    def __init__(
        self,
        screen: pygame.Surface | None = None,
        sound_enabled: bool = True,
        save_path: str | Path | None = None,
    ) -> None:
        pygame.mixer.pre_init(
            AUDIO_SAMPLE_RATE, -16, AUDIO_CHANNELS, AUDIO_BUFFER
        )
        pygame.init()
        if screen is None:
            try:
                self.screen = pygame.display.set_mode(
                    (WINDOW_WIDTH, WINDOW_HEIGHT), vsync=1
                )
            except pygame.error:
                # Drivers without vsync support still get a normal window.
                self.screen = pygame.display.set_mode(
                    (WINDOW_WIDTH, WINDOW_HEIGHT)
                )
            pygame.display.set_caption(GAME_TITLE)
        else:
            self.screen = screen
            if pygame.display.get_surface() is not None:
                pygame.display.set_caption(GAME_TITLE)

        self.clock = pygame.time.Clock()
        self.sound = SoundManager(enabled=sound_enabled)
        self.theme_audio = ThemeAudio(enabled=sound_enabled)
        self.hud = HUD()
        self.progress = ProgressState()
        self.running = True
        self.accumulator = 0.0

        self.state = GameState.MENU
        self.menu_time = 0.0
        self.state_timer = 0.0
        self.session = GameSession(save_path)
        self.level_session = LevelSession()

        self.tilemap: TileMap | None = None
        self.player: Player | None = None
        self.camera: Camera | None = None
        self.coins_entities: list[Coin] = []
        self.enemies: list[Enemy] = []
        self.powerups: list[Mushroom] = []
        self.effects: list[Entity] = []

        self._held_keys: set[int] = set()
        self._jump_queued = False
        self._jump_was_held = False
        self._space_jump_queued = False

    # ------------------------------------------------------------------
    # Public run/level properties (delegating to session objects)
    # ------------------------------------------------------------------
    @property
    def score(self) -> int:
        return self.session.score

    @score.setter
    def score(self, value: int) -> None:
        self.session.score = value

    @property
    def coins(self) -> int:
        return self.session.coins

    @coins.setter
    def coins(self, value: int) -> None:
        self.session.coins = value

    @property
    def lives(self) -> int:
        return self.session.lives

    @lives.setter
    def lives(self, value: int) -> None:
        self.session.lives = value

    @property
    def high_score(self) -> int:
        return self.session.high_score

    @high_score.setter
    def high_score(self, value: int) -> None:
        self.session.high_score = value

    @property
    def save_path(self) -> Path | None:
        return self.session.save_path

    @save_path.setter
    def save_path(self, value: str | Path | None) -> None:
        self.session.save_path = (
            Path(value).expanduser() if value is not None else None
        )

    @property
    def menu_level_index(self) -> int:
        return self.session.menu_level_index

    @menu_level_index.setter
    def menu_level_index(self, value: int) -> None:
        self.session.menu_level_index = value

    @property
    def level_index(self) -> int:
        return self.level_session.index

    @level_index.setter
    def level_index(self, value: int) -> None:
        self.level_session.index = value

    @property
    def level(self) -> LevelDefinition:
        return self.level_session.level

    @level.setter
    def level(self, value: LevelDefinition) -> None:
        self.level_session.level = value

    @property
    def level_bonus(self) -> int:
        return self.level_session.bonus

    @level_bonus.setter
    def level_bonus(self, value: int) -> None:
        self.level_session.bonus = value

    @property
    def time_left(self) -> float:
        return self.level_session.time_left

    @time_left.setter
    def time_left(self, value: float) -> None:
        self.level_session.time_left = value

    # ------------------------------------------------------------------
    # State transitions and level lifecycle
    # ------------------------------------------------------------------
    def _reset_input(self) -> None:
        """Clear queued jumps while preserving currently held movement keys.

        Held keys are tracked through KEYDOWN/KEYUP events, so a player who
        keeps holding right during a respawn or pause resume keeps moving
        without having to release and press the key again.
        """
        self._jump_queued = False
        self._space_jump_queued = False
        self._jump_was_held = self._is_held(_JUMP_KEYS)

    def _change_state(self, new_state: GameState) -> None:
        """Switch the state machine and restart its animation timer."""
        self.state = new_state
        self.state_timer = 0.0
        self._reset_input()

    def _load_level(self, index: int, invulnerable: float = 0.0) -> None:
        """Build a fresh tile map, entities and camera for level *index*."""
        level = self.level_session.load(index)
        self.level = level
        tilemap = TileMap(self.level.rows, theme=self.level.theme)
        self.tilemap = tilemap

        tile_size = tilemap.tile_size
        spawn_tx, spawn_ty = tilemap.player_spawn
        spawn_x = spawn_tx * tile_size + (tile_size - PLAYER_SMALL_SIZE[0]) / 2.0
        spawn_bottom = (spawn_ty + 1) * tile_size
        spawn_y = spawn_bottom - PLAYER_SMALL_SIZE[1]
        self.player = Player(spawn_x, spawn_y, invulnerable=invulnerable)
        self.theme_audio.play_theme(self.level.theme)
        self.progress = on_level_start(self.progress)

        self.coins_entities = [
            Coin.from_tile(tx, ty, tile_size) for tx, ty in tilemap.coin_positions
        ]
        self.enemies = [
            make_enemy(kind, tx, ty, tile_size)
            for kind, tx, ty in tilemap.enemy_spawns
        ]
        self.powerups = []
        self.effects = []

        camera = Camera(
            WINDOW_WIDTH,
            WINDOW_HEIGHT,
            tilemap.pixel_width,
            tilemap.pixel_height,
            deadzone=CAMERA_DEADZONE,
        )
        camera.snap_to(
            self.player.rect, look_ahead=self.player.facing * CAMERA_LOOK_AHEAD
        )
        self.camera = camera

    def _sync_high_score(self, persist: bool = False) -> None:
        """Track the best score and optionally flush it to disk."""
        self.session.sync_high_score(persist)

    def start_new_game(self, start_index: int = 0) -> None:
        """Reset all run statistics and start from *start_index* (level 0 by default)."""
        self._sync_high_score(persist=True)
        self.session.reset_run()
        if not LEVELS:
            raise RuntimeError("No levels are defined")
        self._load_level(start_index, invulnerable=0.0)
        self._change_state(GameState.PLAYING)

    def restart_level(self) -> None:
        """Restart the current level while keeping score, coins and lives."""
        self._load_level(self.level_index, invulnerable=0.0)
        self._change_state(GameState.PLAYING)

    def go_to_menu(self) -> None:
        """Return to the title screen."""
        self._sync_high_score(persist=True)
        self.sound.stop_all()
        self._change_state(GameState.MENU)

    def _next_level(self) -> None:
        """Load the next level or finish the game after the last one."""
        next_index = self.level_session.next_index()
        if next_index is None:
            self._change_state(GameState.VICTORY)
            return
        self._load_level(next_index, invulnerable=0.0)
        self._change_state(GameState.PLAYING)

    def _lose_life(self) -> None:
        """Handle death or timeout by respawning or ending the game."""
        if self.state is not GameState.PLAYING:
            return
        self.session.lose_life()
        self.sound.play("death")
        if self.lives == 0:
            self._sync_high_score(persist=True)
            self._change_state(GameState.GAME_OVER)
            return
        self._load_level(self.level_index, invulnerable=RESPAWN_INVULNERABILITY)
        self._change_state(GameState.PLAYING)

    def _complete_level(self) -> None:
        """Award the clear/time bonus and move to the summary or victory."""
        if self.state is not GameState.PLAYING:
            return
        self.progress = on_level_completed(self.progress, self.level_session.index, self.level.theme)
        completion_score = self.level_session.award_completion_bonus()
        self.session.add_score(completion_score)
        self._sync_high_score(persist=True)
        self.sound.play("victory")
        if self.level_session.is_last:
            self._change_state(GameState.VICTORY)
        else:
            self._change_state(GameState.LEVEL_COMPLETE)

    # ------------------------------------------------------------------
    # Event handling and input
    # ------------------------------------------------------------------
    def handle_event(self, event: pygame.event.Event) -> None:
        """Process one pygame event and update the state machine."""
        if event.type == pygame.QUIT:
            self.running = False
            return
        if event.type == pygame.KEYUP:
            self._held_keys.discard(event.key)
            return
        if event.type != pygame.KEYDOWN:
            return

        key = event.key
        if key == pygame.K_m:
            self.sound.toggle_mute()
            return
        self._held_keys.add(key)
        if key in _JUMP_KEYS:
            self._jump_queued = True
            if key == pygame.K_SPACE:
                self._space_jump_queued = True

        if self.state is GameState.MENU:
            if key in _CONFIRM_KEYS:
                self.start_new_game(self.menu_level_index)
            elif key in _LEFT_KEYS:
                self.menu_level_index = (self.menu_level_index - 1) % len(LEVELS)
            elif key in _RIGHT_KEYS:
                self.menu_level_index = (self.menu_level_index + 1) % len(LEVELS)
            elif key == pygame.K_ESCAPE:
                self.running = False
        elif self.state is GameState.PLAYING:
            if key in _PAUSE_KEYS:
                self.sound.stop_all()
                self._change_state(GameState.PAUSED)
            elif key == pygame.K_r:
                self.restart_level()
        elif self.state is GameState.PAUSED:
            if key in _PAUSE_KEYS or key in _CONFIRM_KEYS:
                self._change_state(GameState.PLAYING)
            elif key == pygame.K_r:
                self.restart_level()
        elif self.state is GameState.LEVEL_COMPLETE:
            if key in _CONFIRM_KEYS:
                self._next_level()
        elif self.state is GameState.GAME_OVER:
            if key == pygame.K_r:
                self.start_new_game(self.menu_level_index)
            elif key in _CONFIRM_KEYS:
                self.go_to_menu()
        elif self.state is GameState.VICTORY:
            if key in _CONFIRM_KEYS:
                self.go_to_menu()
            elif key == pygame.K_r:
                self.start_new_game(self.menu_level_index)

    def _is_held(self, keys: tuple[int, ...]) -> bool:
        """Whether any key from *keys* is currently held."""
        return any(key in self._held_keys for key in keys)

    def _current_input(self) -> PlayerInput:
        """Build this frame's player intent from keyboard state."""
        jump_held = self._is_held(_JUMP_KEYS)
        up_held = self._is_held(_UP_KEYS)
        down_held = self._is_held(_DOWN_KEYS)
        on_vine = (
            self.player is not None
            and self.tilemap is not None
            and (
                self.player.climbing
                or self.tilemap.climbable_at_rect(self.player.rect)
            )
        )
        jump_queued = self._jump_queued
        space_queued = self._space_jump_queued
        self._jump_queued = False
        self._space_jump_queued = False
        # While grabbing a vine, UP/W climbs instead of jumping; SPACE still
        # jumps off. Elsewhere UP/W behaves as a normal jump key as before.
        suppress_up_jump = on_vine and up_held and not space_queued
        jump_pressed = (
            jump_queued or (jump_held and not self._jump_was_held)
        ) and not suppress_up_jump
        self._jump_was_held = jump_held
        return PlayerInput(
            left=self._is_held(_LEFT_KEYS),
            right=self._is_held(_RIGHT_KEYS),
            jump_pressed=jump_pressed,
            jump_held=jump_held,
            up=up_held,
            down=down_held,
        )

    # ------------------------------------------------------------------
    # Gameplay simulation
    # ------------------------------------------------------------------
    def add_coin(self, score_value: int = COIN_SCORE) -> None:
        """Register a collected coin, add score and grant extra lives."""
        if self.session.add_coin(score_value):
            self.progress = on_coin_collected(self.progress, count=1)
            self.sound.play("oneup")

    def _apply_block_hit(self, hit: BlockHit, tilemap: TileMap) -> None:
        """Translate an interactive block hit into score, items and effects."""
        if hit.kind == "coin":
            self.add_coin(BLOCK_COIN_SCORE)
            self.effects.append(
                PoppingCoin(hit.tx, hit.ty, tilemap.tile_size)
            )
            self.sound.play("coin")
        elif hit.kind == "mushroom":
            self.powerups.append(
                Mushroom.from_block(hit.tx, hit.ty, tilemap.tile_size)
            )
            self.sound.play("powerup")
        elif hit.kind == "brick_break":
            self.score += BRICK_SCORE
            self.effects.extend(
                spawn_brick_debris(hit.tx, hit.ty, tilemap.tile_size)
            )
            self.sound.play("break")
        elif hit.kind in ("brick_bump", "used"):
            self.sound.play("bump")

    def _handle_head_bumps(self) -> None:
        """Trigger blocks hit from below by the player's head."""
        if self.tilemap is None or self.player is None:
            return
        processed: set[tuple[int, int]] = set()
        for tile_hit in self.player.head_bumps:
            position = (tile_hit.tx, tile_hit.ty)
            if position in processed:
                continue
            processed.add(position)
            # Ignore rapid re-hits while the block is still bumping: this
            # keeps bump sound/animation timing stable and prevents repeated
            # reactions from a single jump under a low ceiling.
            if self.tilemap.is_bumping(tile_hit.tx, tile_hit.ty):
                continue
            result = self.tilemap.hit_block(
                tile_hit.tx, tile_hit.ty, self.player.is_big
            )
            if result is not None:
                self._apply_block_hit(result, self.tilemap)

    def _update_items(self, dt: float) -> None:
        """Move power-ups and visual effects, then collect mushrooms."""
        if self.tilemap is None or self.player is None:
            return
        for powerup in self.powerups:
            powerup.update(dt, self.tilemap)
        for effect in self.effects:
            effect.update(dt)
        self.effects = [effect for effect in self.effects if effect.alive]

        remaining: list[Mushroom] = []
        for powerup in self.powerups:
            if not powerup.alive:
                continue
            if powerup.try_collect(self.player.rect):
                self.player.grow(self.tilemap)
                self.score += MUSHROOM_SCORE
                self.sound.play("powerup")
            else:
                remaining.append(powerup)
        self.powerups = remaining

    def _update_coins(self, dt: float) -> None:
        """Animate coins and collect those touched by the player."""
        if self.player is None:
            return
        for coin in self.coins_entities:
            coin.update(dt)
        for coin in self.coins_entities:
            if coin.try_collect(self.player.rect):
                self.add_coin(COIN_SCORE)
                self.sound.play("coin")
        self.coins_entities = [
            coin for coin in self.coins_entities if coin.alive
        ]

    def _update_enemies(self, dt: float) -> None:
        """Advance enemies, removing squashed or fallen ones."""
        if self.tilemap is None:
            return
        for enemy in self.enemies:
            enemy.update(dt, self.tilemap)
        fall_limit = self.tilemap.pixel_height + 160
        self.enemies = [
            enemy
            for enemy in self.enemies
            if not enemy.removable and enemy.y < fall_limit
        ]

    def _handle_enemy_collisions(self, jump_held: bool) -> bool:
        """Resolve player/enemy contacts.

        Returns ``True`` when the player was hurt and the run was reset or
        ended, so the caller can stop processing the current frame.
        """
        if self.player is None:
            return False
        player = self.player
        # Capture the descending state once: bouncing off one enemy must not
        # turn another simultaneously overlapped enemy into side damage.
        descending = player.vy > 0.0
        previous_bottom = player.prev_bottom
        stomped_any = False
        for enemy in self.enemies:
            if not enemy.alive:
                continue
            if not aabb_overlap(player.rect, enemy.rect):
                continue
            enemy_rect = enemy.rect
            from_above = previous_bottom <= enemy_rect.top + 10.0
            if descending and from_above and enemy.stomp():
                self.score += STOMP_SCORE
                self.sound.play("stomp")
                self.progress = on_enemy_stomped(self.progress)
                stomped_any = True
                continue

            # Invulnerability may have been granted earlier in this same frame
            # (for example by a cactus); side contacts neither hurt nor call
            # take_damage again, while stomps above remain possible.
            if player.invulnerable_timer > 0.0:
                continue
            outcome = player.take_damage()
            self.progress = on_player_damaged(self.progress)
            if outcome == "shrink":
                self.sound.play("shrink")
                # One damaging contact per frame: the granted invulnerability
                # covers the remaining overlaps and avoids duplicate or mixed
                # side-damage/stomp resolutions in the same simulation step.
                break
            if outcome == "dead":
                self._lose_life()
                return True
        if stomped_any:
            player.bounce(jump_held)
        return False

    def _handle_hazard_collisions(self) -> bool:
        """Apply static hazard damage (cacti) with shared invulnerability.

        Returns ``True`` when the hit killed the player and the run was reset
        or ended, so the caller can stop processing the current frame.
        """
        if self.tilemap is None or self.player is None:
            return False
        player = self.player
        for hazard in self.tilemap.hazard_rects:
            if not aabb_overlap(player.rect, hazard):
                continue
            # One damaging contact per frame is enough: a shrink grants
            # invulnerability and a lethal hit respawns the run. Stopping here
            # also prevents stacked cactus cells from calling take_damage()
            # repeatedly during the same simulation step.
            outcome = player.take_damage()
            self.progress = on_player_damaged(self.progress)
            if outcome == "shrink":
                self.sound.play("shrink")
            elif outcome == "dead":
                self._lose_life()
                return True
            break
        return False

    def _update_playing(self, dt: float) -> None:
        """Advance one frame of active gameplay."""
        if (
            self.tilemap is None
            or self.player is None
            or self.camera is None
        ):
            return

        if self.level_session.tick(dt):
            self._lose_life()
            return

        player_input = self._current_input()
        player = self.player
        tilemap = self.tilemap

        player.update(dt, player_input, tilemap)
        if player.jumped_this_frame:
            self.sound.play("jump")
        # Keep the hero inside the horizontal limits of the level.
        max_x = float(tilemap.pixel_width - player.width)
        if player.x < 0.0:
            player.x = 0.0
            player.vx = max(0.0, player.vx)
        elif player.x > max_x:
            player.x = max_x
            player.vx = min(0.0, player.vx)

        tilemap.update(dt)
        self._handle_head_bumps()
        if self._handle_hazard_collisions():
            return
        self._update_items(dt)
        self._update_coins(dt)
        self._update_enemies(dt)

        if self._handle_enemy_collisions(player_input.jump_held):
            return

        if (
            tilemap.finish_rect is not None
            and aabb_overlap(player.rect, tilemap.finish_rect)
        ):
            self._complete_level()
            return

        if player.y > tilemap.pixel_height + 96:
            self._lose_life()
            return

        self.camera.follow(
            player.rect,
            dt,
            look_ahead=player.facing * CAMERA_LOOK_AHEAD,
        )

    def update(self, dt: float) -> None:
        """Advance the simulation by *dt* seconds."""
        dt = max(0.0, min(dt, MAX_DT))
        self.menu_time += dt
        self.state_timer += dt
        if self.state is GameState.PLAYING:
            self._update_playing(dt)
        self._sync_high_score()

    def advance(self, frame_dt: float) -> int:
        """Feed a rendered frame's duration into the fixed-step accumulator.

        Physics and gameplay always run in ``FIXED_DT`` (60 Hz) increments so
        behaviour does not depend on the monitor refresh rate. Long hitches are
        clamped and capped to avoid a spiral of death. Returns the number of
        simulation steps performed.
        """
        frame_dt = max(0.0, min(frame_dt, MAX_FRAME_TIME))
        self.accumulator += frame_dt
        steps = 0
        while (
            self.accumulator >= FIXED_DT
            and steps < MAX_STEPS_PER_FRAME
        ):
            self.update(FIXED_DT)
            self.accumulator -= FIXED_DT
            steps += 1
        if steps == MAX_STEPS_PER_FRAME and self.accumulator >= FIXED_DT:
            # Drop leftover backlog after a long stall; keep the fraction.
            self.accumulator %= FIXED_DT
        return steps

    # ------------------------------------------------------------------
    # Rendering and main loop
    # ------------------------------------------------------------------
    def _draw_world(self) -> None:
        """Render the active level, entities and HUD."""
        if (
            self.tilemap is None
            or self.player is None
            or self.camera is None
        ):
            self.screen.fill(_FALLBACK_FILL)
            return

        draw_background(
            self.screen,
            self.camera.x,
            self.level.theme,
            self.menu_time,
        )
        # Power-ups are drawn before tiles so they appear to emerge from blocks.
        for powerup in self.powerups:
            powerup.draw(self.screen, self.camera)
        self.tilemap.draw(self.screen, self.camera)
        for coin in self.coins_entities:
            coin.draw(self.screen, self.camera)
        for enemy in self.enemies:
            enemy.draw(self.screen, self.camera)
        self.player.draw(self.screen, self.camera)
        for effect in self.effects:
            effect.draw(self.screen, self.camera)

        self.hud.draw(
            self.screen,
            score=self.score,
            coins=self.coins,
            lives=self.lives,
            time_left=self.time_left,
            level_index=self.level_index,
            total_levels=len(LEVELS),
            level_name=self.level.name,
            power_state=self.player.power_state,
            theme_name=self.level.theme,
        )

    def draw(self) -> None:
        """Render the current state into the game window."""
        if self.state is GameState.MENU:
            selected_index = self.menu_level_index % len(LEVELS)
            selected = LEVELS[selected_index]
            draw_background(
                self.screen,
                menu_camera_x(self.menu_time),
                selected.theme,
                self.menu_time,
            )
            draw_main_menu(
                self.screen,
                self.menu_time,
                high_score=self.high_score,
                sound_muted=self.sound.muted,
                selected_level=selected_index,
                total_levels=len(LEVELS),
                level_name=selected.name,
                theme_label=THEME_LABELS.get(selected.theme, selected.theme),
                progress=self.progress,
            )
            return

        self._draw_world()
        if self.state is GameState.PAUSED:
            draw_pause(
                self.screen,
                self.state_timer,
                sound_muted=self.sound.muted,
            )
        elif self.state is GameState.LEVEL_COMPLETE:
            next_level = (
                LEVELS[self.level_index + 1]
                if self.level_index + 1 < len(LEVELS)
                else None
            )
            draw_level_complete(
                self.screen,
                self.state_timer,
                level_index=self.level_index,
                total_levels=len(LEVELS),
                score=self.score,
                coins=self.coins,
                time_bonus=self.level_bonus,
                level_name=self.level.name,
                theme_label=THEME_LABELS.get(self.level.theme, self.level.theme),
                next_level_name=next_level.name if next_level else "",
            )
        elif self.state is GameState.GAME_OVER:
            draw_game_over(
                self.screen,
                self.state_timer,
                score=self.score,
                level_index=self.level_index,
                total_levels=len(LEVELS),
                high_score=self.high_score,
            )
        elif self.state is GameState.VICTORY:
            draw_victory(
                self.screen,
                self.state_timer,
                score=self.score,
                coins=self.coins,
                lives=self.lives,
                high_score=self.high_score,
            )

    def run(self) -> None:
        """Run the capped event/update/render loop with fixed 60 Hz steps."""
        self.accumulator = 0.0
        while self.running:
            frame_dt = self.clock.tick(FPS) / 1000.0
            for event in pygame.event.get():
                self.handle_event(event)
            if not self.running:
                break
            self.advance(frame_dt)
            self.draw()
            pygame.display.flip()
        self._sync_high_score(persist=True)
        self.sound.stop_all()
        pygame.quit()


def main() -> None:
    """Start the PyMario application."""
    Game(save_path=default_save_path()).run()


if __name__ == "__main__":
    main()
