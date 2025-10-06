from __future__ import annotations

import sys
from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple

import pygame

from . import settings
from .audio import AudioManager
from .characters import Ghost, Pacman
from .maze import Maze
from .settings import (
    BLACK,
    FPS,
    FRUIT_SPAWN_THRESHOLDS,
    GameState,
    GhostMode,
    GHOST_PELLET_RELEASES,
    PELLET_SCORE,
    POWER_PELLET,
    POWER_PELLET_SCORE,
    RAGE_MODE_DURATION,
    RAGE_SPEED_MULTIPLIER,
    SCORE_PANEL_HEIGHT,
    SCREEN_HEIGHT,
    SCREEN_WIDTH,
    UI_TEXT_COLOR,
)


GHOST_CONFIG: Dict[str, Dict[str, object]] = {
    settings.BLINKY: {
        "start": (13, 11),
        "home": (13, 15),
        "delay": 0.0,
        "inside": False,
        "pellet_threshold": None,
    },
    settings.PINKY: {
        "start": (13, 15),
        "home": (13, 15),
        "delay": 2.5,
        "inside": True,
        "pellet_threshold": GHOST_PELLET_RELEASES.get(settings.PINKY),
    },
    settings.INKY: {
        "start": (14, 15),
        "home": (14, 15),
        "delay": 5.0,
        "inside": True,
        "pellet_threshold": GHOST_PELLET_RELEASES.get(settings.INKY),
    },
    settings.CLYDE: {
        "start": (12, 15),
        "home": (12, 15),
        "delay": 8.0,
        "inside": True,
        "pellet_threshold": GHOST_PELLET_RELEASES.get(settings.CLYDE),
    },
}

# Additional ghosts for 2-player mode
GHOST_CONFIG_2P: Dict[str, Dict[str, object]] = {
    settings.SUE: {
        "start": (11, 15),
        "home": (11, 15),
        "delay": 3.5,
        "inside": True,
        "pellet_threshold": GHOST_PELLET_RELEASES.get(settings.SUE),
    },
    settings.FUNKY: {
        "start": (15, 15),
        "home": (15, 15),
        "delay": 6.5,
        "inside": True,
        "pellet_threshold": GHOST_PELLET_RELEASES.get(settings.FUNKY),
    },
}


@dataclass
class ScorePopUp:
    text: str
    position: pygame.math.Vector2
    duration: float = 1.0
    age: float = 0.0
    float_speed: float = -40.0

    def update(self, dt: float) -> bool:
        self.age += dt
        self.position.y += self.float_speed * dt
        return self.age < self.duration

    def draw(self, surface: pygame.Surface, font: Optional[pygame.font.Font]) -> None:
        if not font:
            return
        label = font.render(self.text, True, UI_TEXT_COLOR)
        rect = label.get_rect(center=(int(self.position.x), int(self.position.y)))
        surface.blit(label, rect)


@dataclass
class BonusFruit:
    position: pygame.math.Vector2
    value: int
    duration: float = 10.0
    age: float = 0.0
    radius: float = settings.TILE_SIZE * 0.4

    def update(self, dt: float) -> bool:
        self.age += dt
        return self.age < self.duration

    def draw(self, surface: pygame.Surface) -> None:
        center = (int(self.position.x), int(self.position.y))
        pygame.draw.circle(surface, (255, 80, 80), center, int(self.radius))
        pygame.draw.circle(surface, (255, 255, 255), center, int(self.radius * 0.4))


@dataclass
class LevelTuning:
    level: int = 1
    pacman_speed: float = settings.PACMAN_SPEED
    ghost_speed: float = settings.GHOST_SPEED
    frightened_speed: float = settings.FRIGHTENED_SPEED
    power_pellet_duration: float = settings.POWER_PELLET_DURATION

    def advance(self) -> None:
        self.level += 1
        self.pacman_speed += settings.LEVEL_PACMAN_SPEED_INCREASE
        self.ghost_speed += settings.LEVEL_GHOST_SPEED_INCREASE
        self.frightened_speed = max(
            settings.FRIGHTENED_SPEED * 0.9, self.frightened_speed * 0.95
        )
        self.power_pellet_duration = max(
            settings.MIN_POWER_PELLET_DURATION,
            self.power_pellet_duration * settings.LEVEL_POWER_PELLET_DECAY,
        )


class Game:
    def __init__(self) -> None:
        pygame.init()
        try:
            pygame.mixer.init()
        except pygame.error:
            pygame.mixer = None  # type: ignore
        pygame.display.set_caption("Pac-Man")
        self.screen = pygame.display.set_mode((SCREEN_WIDTH, SCREEN_HEIGHT))
        self.clock = pygame.time.Clock()
        self.running = True

        self.state = GameState.SPLASH
        self.num_players = 1  # 1 or 2 players
        self.level = LevelTuning()
        self.font: Optional[pygame.font.Font] = None
        self.small_font: Optional[pygame.font.Font] = None
        self.elapsed_state_time = 0.0

        self.maze: Optional[Maze] = None
        self.pacman: Optional[Pacman] = None
        self.pacman2: Optional[Pacman] = None
        self.ghosts: List[Ghost] = []

        self.score = 0
        self.high_score = 0
        self.lives = 3
        self.score2 = 0
        self.lives2 = 3
        self.pending_extra_life = True
        self.pending_extra_life2 = True
        self.ghost_eaten_streak = 0
        self.score_popups: List[ScorePopUp] = []
        self.pellet_flashes: List[Tuple[pygame.math.Vector2, float]] = []
        self.fruit: Optional[BonusFruit] = None
        self.fruit_spawn_targets: List[int] = []
        self.next_fruit_index = 0
        self.pellets_eaten = 0
        self.pellets_since_respawn = 0

        self.global_mode: GhostMode = GhostMode.SCATTER
        self.mode_timer = settings.SCATTER_DURATION
        self.mode_schedule = []
        self.mode_index = 0
        self.frightened_active = False
        self.frightened_timer = 0.0
        self.rage_active = False
        self.rage_timer = 0.0
        self.rage_pending = False
        self.rage_resume_mode: GhostMode = GhostMode.SCATTER

        self._load_fonts()
        self.audio = AudioManager()
        self.audio_muted = not self.audio.enabled if hasattr(self.audio, "enabled") else False
        if hasattr(self.audio, "set_muted"):
            self.audio.set_muted(self.audio_muted)
        self.previous_pac_tile = (0, 0)
        self.previous_pac2_tile = (0, 0)
        self.mute_button_rect = pygame.Rect(SCREEN_WIDTH - 140, 10, 120, 26)
        self._initialize_game_objects()

    def _load_fonts(self) -> None:
        try:
            self.font = pygame.font.Font(settings.FONT_PATH, settings.FONT_SIZE)
            self.small_font = pygame.font.Font(settings.FONT_PATH, settings.FONT_SIZE - 2)
        except FileNotFoundError:
            fallback = pygame.font.get_default_font()
            self.font = pygame.font.SysFont(fallback, settings.FONT_SIZE)
            self.small_font = pygame.font.SysFont(fallback, settings.FONT_SIZE - 2)

    def _initialize_game_objects(self) -> None:
        self.maze = Maze()
        self.pacman = Pacman(self.maze, control_scheme="arrows")
        if self.num_players == 2:
            self.pacman2 = Pacman(self.maze, control_scheme="wasd")
        else:
            self.pacman2 = None
        self.ghosts = []

        # Add standard ghosts
        for name, config in GHOST_CONFIG.items():
            ghost = Ghost(
                name=name,
                color=settings.GHOST_COLORS[name],
                maze=self.maze,
                scatter_target=settings.SCATTER_TARGETS[name],
                start_tile=config["start"],
                home_tile=config["home"],
                release_delay=config["delay"],
                starts_inside=config["inside"],
                pellet_threshold=config.get("pellet_threshold"),
            )
            ghost.set_speeds(self.level.ghost_speed, self.level.frightened_speed)
            self.ghosts.append(ghost)

        # Add extra ghosts for 2-player mode
        if self.num_players == 2:
            for name, config in GHOST_CONFIG_2P.items():
                ghost = Ghost(
                    name=name,
                    color=settings.GHOST_COLORS[name],
                    maze=self.maze,
                    scatter_target=settings.SCATTER_TARGETS[name],
                    start_tile=config["start"],
                    home_tile=config["home"],
                    release_delay=config["delay"],
                    starts_inside=config["inside"],
                    pellet_threshold=config.get("pellet_threshold"),
                )
                ghost.set_speeds(self.level.ghost_speed, self.level.frightened_speed)
                self.ghosts.append(ghost)

        self._prepare_level(reset_maze=True)

    def _prepare_level(self, *, reset_maze: bool) -> None:
        if not self.maze or not self.pacman:
            return
        self.pellets_since_respawn = 0
        if reset_maze:
            self.maze.reset_pellets()
            self.pellets_eaten = 0
            self.next_fruit_index = 0
            total = self.maze.total_pellet_count
            self.fruit_spawn_targets = [
                target for target in FRUIT_SPAWN_THRESHOLDS if target <= total
            ]
        self.score_popups.clear()
        self.pellet_flashes.clear()
        self.fruit = None
        self.audio.reset()
        self._reset_mode_cycle()
        self.pacman.reset(full=reset_maze)
        self.pacman.set_speed(self.level.pacman_speed)
        self.pacman.make_invulnerable(settings.RESPAWN_INVULNERABILITY)
        self.previous_pac_tile = self.pacman.current_tile()
        if self.pacman2:
            self.pacman2.reset(full=reset_maze)
            self.pacman2.set_speed(self.level.pacman_speed)
            self.pacman2.make_invulnerable(settings.RESPAWN_INVULNERABILITY)
            self.previous_pac2_tile = self.pacman2.current_tile()
        for ghost in self.ghosts:
            ghost.set_speeds(self.level.ghost_speed, self.level.frightened_speed)
            ghost.reset(level_reset=reset_maze)
            ghost.set_base_mode(self.global_mode)
        self._update_ghost_releases()
        self.frightened_active = False
        self.frightened_timer = 0.0
        self._stop_rage_mode()
        self.rage_pending = False
        self.ghost_eaten_streak = 0
        self.elapsed_state_time = 0.0

    def _reset_mode_cycle(self) -> None:
        self.mode_schedule = self._build_mode_schedule()
        self.mode_index = 0
        self.global_mode = self.mode_schedule[0][0]
        self.mode_timer = self.mode_schedule[0][1]
        for ghost in self.ghosts:
            ghost.set_base_mode(self.global_mode)

    def _build_mode_schedule(self) -> List[Tuple[GhostMode, float]]:
        if self.level.level == 1:
            scatter = [7.0, 7.0, 5.0, 5.0]
            chase = [20.0, 20.0, 20.0, 0.0]
        elif self.level.level in (2, 3, 4):
            scatter = [7.0, 7.0, 5.0, 1 / 60]
            chase = [20.0, 20.0, 20.0, 0.0]
        else:
            scatter = [5.0, 5.0, 5.0, 1 / 60]
            chase = [20.0, 20.0, 20.0, 0.0]
        schedule: List[Tuple[GhostMode, float]] = []
        for s, c in zip(scatter, chase):
            schedule.append((GhostMode.SCATTER, s))
            if c == 0.0:
                schedule.append((GhostMode.CHASE, 0.0))
            else:
                schedule.append((GhostMode.CHASE, c))
        return schedule

    def _start_new_game(self) -> None:
        self.score = 0
        self.lives = 3
        self.score2 = 0
        self.lives2 = 3
        self.pending_extra_life = True
        self.pending_extra_life2 = True
        self.level = LevelTuning()
        self.ghost_eaten_streak = 0
        self._reset_mode_cycle()
        self._prepare_level(reset_maze=True)
        self.audio.play_intro()
        self.state = GameState.READY
        self.elapsed_state_time = 0.0

    def run(self) -> None:
        while self.running:
            dt = self.clock.tick(FPS) / 1000.0
            self._handle_events()
            self._update(dt)
            self._draw()
        pygame.quit()
        sys.exit()

    def _handle_events(self) -> None:
        for event in pygame.event.get():
            if event.type == pygame.QUIT:
                self.running = False
                continue

            if event.type == pygame.MOUSEBUTTONDOWN and event.button == 1:
                if self._handle_mouse_click(event.pos):
                    continue

            if event.type == pygame.KEYDOWN:
                if event.key in (pygame.K_ESCAPE, pygame.K_q):
                    self.running = False
                    continue
                if event.key in (pygame.K_RETURN, pygame.K_SPACE):
                    if self.state == GameState.SPLASH:
                        self.state = GameState.PLAYER_SELECT
                        self.elapsed_state_time = 0.0
                        continue
                    if self.state == GameState.GAME_OVER:
                        self.state = GameState.PLAYER_SELECT
                        self.elapsed_state_time = 0.0
                        continue
                if self.state == GameState.PLAYER_SELECT:
                    if event.key == pygame.K_1:
                        self.num_players = 1
                        self._initialize_game_objects()
                        self._start_new_game()
                        continue
                    if event.key == pygame.K_2:
                        self.num_players = 2
                        self._initialize_game_objects()
                        self._start_new_game()
                        continue
                if event.key == pygame.K_p:
                    self._toggle_pause()
                    continue

            if self.state in {GameState.PLAYING, GameState.READY, GameState.PAUSED}:
                if self.pacman:
                    self.pacman.handle_input(event)
                if self.pacman2:
                    self.pacman2.handle_input(event)

    def _toggle_audio(self) -> None:
        if not getattr(self.audio, "enabled", False):
            return
        self.audio_muted = not self.audio_muted
        if hasattr(self.audio, "set_muted"):
            self.audio.set_muted(self.audio_muted)

    def _handle_mouse_click(self, pos: Tuple[int, int]) -> bool:
        if self.mute_button_rect.collidepoint(pos):
            self._toggle_audio()
            return True
        return False

    def _toggle_pause(self) -> None:
        if self.state == GameState.PLAYING:
            self.state = GameState.PAUSED
        elif self.state == GameState.PAUSED:
            self.state = GameState.PLAYING

    def _update(self, dt: float) -> None:
        self.audio.update_siren(
            active=self.state == GameState.PLAYING,
            frightened=self.frightened_active,
            pellet_ratio=self._pellet_ratio(),
        )
        if self.state == GameState.SPLASH or self.state == GameState.PAUSED:
            return

        self.elapsed_state_time += dt

        if self.state == GameState.READY:
            if self.elapsed_state_time >= settings.READY_MESSAGE_DURATION:
                self.state = GameState.PLAYING
                self.elapsed_state_time = 0.0
            return

        if self.state == GameState.PLAYING:
            self._update_gameplay(dt)
        elif self.state == GameState.LEVEL_COMPLETE:
            self._update_level_complete(dt)
        elif self.state == GameState.LIFE_LOST:
            self._update_life_lost(dt)

    def _update_gameplay(self, dt: float) -> None:
        if not self.pacman or not self.maze:
            return

        # Update Player 1
        self.pacman.set_speed(self.level.pacman_speed)
        self.pacman.update(dt)

        if self.pacman.alive and not self.pacman.dying:
            current_tile = self.pacman.current_tile()
            if current_tile != self.previous_pac_tile:
                self.audio.play_wakka_step()
                self.previous_pac_tile = current_tile

        tile_consumed = self.pacman.consume_tile()
        if tile_consumed == settings.PELLET:
            self._add_score(PELLET_SCORE, player=1)
            self._register_pellet_eaten()
        elif tile_consumed == POWER_PELLET:
            self._add_score(POWER_PELLET_SCORE, player=1)
            self._register_pellet_eaten()
            self.audio.play_power_pellet()
            self._enter_frightened_mode(self.level.power_pellet_duration)

        # Update Player 2
        if self.pacman2:
            self.pacman2.set_speed(self.level.pacman_speed)
            self.pacman2.update(dt)

            if self.pacman2.alive and not self.pacman2.dying:
                current_tile = self.pacman2.current_tile()
                if current_tile != self.previous_pac2_tile:
                    self.previous_pac2_tile = current_tile

            tile_consumed2 = self.pacman2.consume_tile()
            if tile_consumed2 == settings.PELLET:
                self._add_score(PELLET_SCORE, player=2)
                self._register_pellet_eaten()
            elif tile_consumed2 == POWER_PELLET:
                self._add_score(POWER_PELLET_SCORE, player=2)
                self._register_pellet_eaten()
                self.audio.play_power_pellet()
                self._enter_frightened_mode(self.level.power_pellet_duration)

        self._update_mode_timers(dt)
        self._update_fruit(dt)
        self._update_ghosts(dt)
        self._update_score_popups(dt)
        self._update_pellet_flashes(dt)
        self._update_rage_mode(dt)

        if self.maze.remaining_pellets() == 0 and self.state == GameState.PLAYING:
            self.audio.play_victory()
            self.state = GameState.LEVEL_COMPLETE
            self.elapsed_state_time = 0.0

    def _update_mode_timers(self, dt: float) -> None:
        if self.frightened_active:
            self.frightened_timer -= dt
            if self.frightened_timer <= 0:
                self._exit_frightened_mode()
            return

        if self.rage_active:
            return

        if not self.mode_schedule:
            return
        if self.mode_timer == 0.0:
            return
        self.mode_timer -= dt
        if self.mode_timer > 0:
            return
        self.mode_index = min(self.mode_index + 1, len(self.mode_schedule) - 1)
        self.global_mode = self.mode_schedule[self.mode_index][0]
        self.mode_timer = self.mode_schedule[self.mode_index][1]
        for ghost in self.ghosts:
            ghost.set_base_mode(self.global_mode)

    def _update_ghosts(self, dt: float) -> None:
        # Choose which player to target based on who's alive
        target_pacman = None
        if self.pacman and self.pacman.alive and not self.pacman.dying:
            target_pacman = self.pacman
        elif self.pacman2 and self.pacman2.alive and not self.pacman2.dying:
            target_pacman = self.pacman2
        elif self.pacman and self.pacman.alive:
            target_pacman = self.pacman
        elif self.pacman2 and self.pacman2.alive:
            target_pacman = self.pacman2

        if not target_pacman:
            return

        blinky = self._get_ghost(settings.BLINKY)
        for ghost in self.ghosts:
            base_speed = self.level.ghost_speed
            if self.rage_active:
                base_speed *= RAGE_SPEED_MULTIPLIER
            ghost.set_speeds(base_speed, self.level.frightened_speed)

            # In 2-player mode, target the closest alive player
            if self.num_players == 2:
                closest = target_pacman
                min_dist = float('inf')

                if self.pacman and self.pacman.alive and not self.pacman.dying:
                    dist = (ghost.position - self.pacman.position).length()
                    if dist < min_dist:
                        min_dist = dist
                        closest = self.pacman

                if self.pacman2 and self.pacman2.alive and not self.pacman2.dying:
                    dist = (ghost.position - self.pacman2.position).length()
                    if dist < min_dist:
                        min_dist = dist
                        closest = self.pacman2

                ghost.update(dt, closest, blinky)
            else:
                ghost.update(dt, target_pacman, blinky)

        self._check_pacman_ghost_collisions()
    def _register_pellet_eaten(self) -> None:
        self.pellets_eaten += 1
        self.pellets_since_respawn += 1
        if self.pacman:
            self._add_pellet_flash(self.pacman.position)
        self._update_ghost_releases()
        self._maybe_spawn_fruit()

    def _update_ghost_releases(self) -> None:
        pellets = self.pellets_since_respawn
        for ghost in self.ghosts:
            ghost.check_release(pellets)

    def _add_pellet_flash(self, position: pygame.math.Vector2) -> None:
        self.pellet_flashes.append((pygame.math.Vector2(position), 0.2))

    def _pellet_ratio(self) -> float:
        if not self.maze or getattr(self.maze, "total_pellet_count", 0) == 0:
            return 1.0
        return self.maze.remaining_pellets() / max(1, self.maze.total_pellet_count)

    def _maybe_spawn_fruit(self) -> None:
        if not self.maze or self.fruit is not None:
            return
        if self.next_fruit_index >= len(self.fruit_spawn_targets):
            return
        target = self.fruit_spawn_targets[self.next_fruit_index]
        if self.pellets_eaten < target:
            return
        center_tile = (13, 17)
        position = pygame.math.Vector2(self.maze.tile_to_pixel_center(center_tile))
        self.fruit = BonusFruit(position=position, value=self._fruit_value_for_level())
        self.next_fruit_index += 1

    def _fruit_value_for_level(self) -> int:
        values = [100, 300, 500, 700, 1000, 2000, 5000, 5000]
        index = min(self.level.level - 1, len(values) - 1)
        return values[index]

    def _update_fruit(self, dt: float) -> None:
        if not self.fruit:
            return
        if not self.fruit.update(dt):
            self.fruit = None
            return
        if self.pacman and (self.pacman.position - self.fruit.position).length() <= (self.pacman.radius + self.fruit.radius):
            value = self.fruit.value
            self._add_score(value)
            self.score_popups.append(
                ScorePopUp(str(value), pygame.math.Vector2(self.fruit.position))
            )
            self.audio.play_fruit()
            self.fruit = None

    def _update_score_popups(self, dt: float) -> None:
        self.score_popups = [popup for popup in self.score_popups if popup.update(dt)]

    def _update_pellet_flashes(self, dt: float) -> None:
        updated: List[Tuple[pygame.math.Vector2, float]] = []
        for pos, timer in self.pellet_flashes:
            timer -= dt
            if timer > 0:
                updated.append((pos, timer))
        self.pellet_flashes = updated


    def _enter_frightened_mode(self, duration: float) -> None:
        self._stop_rage_mode()
        self.frightened_active = True
        self.frightened_timer = duration
        self.ghost_eaten_streak = 0
        self.rage_pending = True
        for ghost in self.ghosts:
            ghost.become_frightened(duration)

    def _exit_frightened_mode(self) -> None:
        self.frightened_active = False
        self.frightened_timer = 0.0
        for ghost in self.ghosts:
            ghost.set_base_mode(self.global_mode)
            if ghost.mode == GhostMode.FRIGHTENED:
                ghost.mode = self.global_mode
        if self.rage_pending:
            self._start_rage_mode()

    def _start_rage_mode(self) -> None:
        if not self.ghosts:
            return
        self.rage_pending = False
        self.rage_active = True
        self.rage_timer = RAGE_MODE_DURATION
        self.rage_resume_mode = self.global_mode
        for ghost in self.ghosts:
            ghost.set_base_mode(GhostMode.CHASE)

    def _stop_rage_mode(self) -> None:
        if not self.rage_active:
            return
        self.rage_active = False
        self.rage_timer = 0.0
        for ghost in self.ghosts:
            ghost.set_base_mode(self.rage_resume_mode)

    def _update_rage_mode(self, dt: float) -> None:
        if not self.rage_active:
            return
        self.rage_timer -= dt
        if self.rage_timer <= 0:
            self._stop_rage_mode()

    def _check_pacman_ghost_collisions(self) -> None:
        # Check Player 1 collisions
        if self.pacman and self.pacman.alive:
            pac_pos = self.pacman.position
            pac_radius = self.pacman.radius
            for ghost in self.ghosts:
                if ghost.mode == GhostMode.EATEN:
                    continue
                distance = (pac_pos - ghost.position).length()
                if distance <= (pac_radius + ghost.radius) * 0.9:
                    if ghost.mode == GhostMode.FRIGHTENED:
                        self._ghost_eaten(ghost, player=1)
                    elif not self.pacman.invulnerable:
                        self._on_pacman_caught(player=1)

        # Check Player 2 collisions
        if self.pacman2 and self.pacman2.alive:
            pac_pos = self.pacman2.position
            pac_radius = self.pacman2.radius
            for ghost in self.ghosts:
                if ghost.mode == GhostMode.EATEN:
                    continue
                distance = (pac_pos - ghost.position).length()
                if distance <= (pac_radius + ghost.radius) * 0.9:
                    if ghost.mode == GhostMode.FRIGHTENED:
                        self._ghost_eaten(ghost, player=2)
                    elif not self.pacman2.invulnerable:
                        self._on_pacman_caught(player=2)

    def _ghost_eaten(self, ghost: Ghost, player: int = 1) -> None:
        ghost.eaten()
        self.ghost_eaten_streak += 1
        points = settings.FRIGHTENED_GHOST_BASE * (2 ** (self.ghost_eaten_streak - 1))
        self._add_score(points, player=player)
        self.score_popups.append(
            ScorePopUp(str(points), pygame.math.Vector2(ghost.position))
        )
        self.audio.play_ghost_eaten()

    def _on_pacman_caught(self, player: int = 1) -> None:
        if self.state != GameState.PLAYING:
            return

        if player == 1 and self.pacman:
            if self.pacman.dying:
                return
            self.pacman.start_death()
            self.audio.play_death()
            self.lives -= 1
            # In 2-player mode, only trigger LIFE_LOST if both players are dead or out of lives
            if self.num_players == 2:
                if self.lives <= 0 and (not self.pacman2 or self.lives2 <= 0 or not self.pacman2.alive):
                    self.state = GameState.LIFE_LOST
                    self.elapsed_state_time = 0.0
            else:
                self.state = GameState.LIFE_LOST
                self.elapsed_state_time = 0.0
        elif player == 2 and self.pacman2:
            if self.pacman2.dying:
                return
            self.pacman2.start_death()
            self.lives2 -= 1
            # Check if both players are out
            if self.lives2 <= 0 and (not self.pacman or self.lives <= 0 or not self.pacman.alive):
                self.state = GameState.LIFE_LOST
                self.elapsed_state_time = 0.0

    def _get_ghost(self, name: str) -> Optional[Ghost]:
        for ghost in self.ghosts:
            if ghost.name == name:
                return ghost
        return None

    def _update_level_complete(self, dt: float) -> None:
        if self.elapsed_state_time > 3.0:
            self.level.advance()
            self._reset_mode_cycle()
            self._prepare_level(reset_maze=True)
            self.state = GameState.READY
            self.elapsed_state_time = 0.0

    def _update_life_lost(self, dt: float) -> None:
        if self.elapsed_state_time > 2.0:
            if self.lives <= 0:
                self.state = GameState.GAME_OVER
            else:
                self._reset_mode_cycle()
                self._prepare_level(reset_maze=False)
                self.state = GameState.READY
            self.elapsed_state_time = 0.0

    def _add_score(self, value: int, player: int = 1) -> None:
        if player == 1:
            self.score += value
            if self.score > self.high_score:
                self.high_score = self.score
            if self.pending_extra_life and self.score >= settings.EXTRA_LIFE_SCORE:
                self.lives += 1
                self.pending_extra_life = False
                if self.pacman:
                    self.score_popups.append(
                        ScorePopUp("1UP", pygame.math.Vector2(self.pacman.position))
                    )
        else:  # player == 2
            self.score2 += value
            if self.score2 > self.high_score:
                self.high_score = self.score2
            if self.pending_extra_life2 and self.score2 >= settings.EXTRA_LIFE_SCORE:
                self.lives2 += 1
                self.pending_extra_life2 = False
                if self.pacman2:
                    self.score_popups.append(
                        ScorePopUp("2UP", pygame.math.Vector2(self.pacman2.position))
                    )

    def _draw(self) -> None:
        self.screen.fill(BLACK)
        if self.state == GameState.SPLASH:
            self._draw_splash()
        elif self.state == GameState.PLAYER_SELECT:
            self._draw_player_select()
        else:
            self._draw_gameplay()
            if self.state == GameState.GAME_OVER:
                self._draw_game_over()
        pygame.display.flip()

    def _draw_splash(self) -> None:
        if not self.font or not self.small_font:
            return
        title = self.font.render("PAC-MAN", True, UI_TEXT_COLOR)
        rect = title.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 30))
        self.screen.blit(title, rect)
        prompt = self.small_font.render("Press Enter to Start", True, UI_TEXT_COLOR)
        prompt_rect = prompt.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 20))
        self.screen.blit(prompt, prompt_rect)

    def _draw_player_select(self) -> None:
        if not self.font or not self.small_font:
            return
        title = self.font.render("SELECT PLAYERS", True, UI_TEXT_COLOR)
        rect = title.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 60))
        self.screen.blit(title, rect)

        option1 = self.small_font.render("Press 1 for 1 Player", True, UI_TEXT_COLOR)
        option1_rect = option1.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2))
        self.screen.blit(option1, option1_rect)

        option2 = self.small_font.render("Press 2 for 2 Players", True, UI_TEXT_COLOR)
        option2_rect = option2.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 40))
        self.screen.blit(option2, option2_rect)

        controls = self.small_font.render("P1: Arrows  P2: WASD", True, (180, 180, 180))
        controls_rect = controls.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 90))
        self.screen.blit(controls, controls_rect)

    def _draw_gameplay(self) -> None:
        self._draw_hud()
        if self.maze:
            self.maze.draw(self.screen)
        if self.fruit:
            self.fruit.draw(self.screen)
        target = self.pacman.position if self.pacman else None
        for ghost in self.ghosts:
            ghost.draw(self.screen, target)
        if self.pacman:
            self.pacman.draw(self.screen)
        if self.pacman2:
            self.pacman2.draw(self.screen)
        for pos, timer in self.pellet_flashes:
            intensity = max(0.0, min(1.0, timer / 0.2))
            radius = max(1, int((settings.TILE_SIZE // 3) * intensity))
            pygame.draw.circle(
                self.screen, UI_TEXT_COLOR, (int(pos.x), int(pos.y)), radius, width=1
            )
        self._draw_lives_icons()
        for popup in self.score_popups:
            popup.draw(self.screen, self.small_font)

        if not self.font:
            return
        center_y = SCORE_PANEL_HEIGHT + settings.MAZE_ROWS * settings.TILE_SIZE // 2
        if self.state == GameState.READY:
            remaining = max(0.0, settings.READY_MESSAGE_DURATION - self.elapsed_state_time)
            countdown = max(1, int(remaining) + 1)
            ready_text = self.font.render(f"READY {countdown}", True, UI_TEXT_COLOR)
            ready_rect = ready_text.get_rect(center=(SCREEN_WIDTH // 2, center_y))
            self.screen.blit(ready_text, ready_rect)
        elif self.state == GameState.PAUSED:
            paused_text = self.font.render("PAUSED", True, UI_TEXT_COLOR)
            paused_rect = paused_text.get_rect(center=(SCREEN_WIDTH // 2, center_y))
            self.screen.blit(paused_text, paused_rect)
        elif self.state == GameState.LEVEL_COMPLETE:
            complete_text = self.font.render("LEVEL COMPLETE!", True, UI_TEXT_COLOR)
            complete_rect = complete_text.get_rect(center=(SCREEN_WIDTH // 2, center_y - 40))
            self.screen.blit(complete_text, complete_rect)
            progress = min(1.0, self.elapsed_state_time / 3.0)
            icon_x = int(settings.TILE_SIZE + progress * (SCREEN_WIDTH - 2 * settings.TILE_SIZE))
            icon_y = center_y + settings.TILE_SIZE
            self._draw_pacman_icon((icon_x, icon_y), settings.TILE_SIZE // 2, (1, 0), settings.YELLOW)

    def _draw_hud(self) -> None:
        if not self.font or not self.small_font:
            return
        hud_rect = pygame.Rect(0, 0, SCREEN_WIDTH, SCORE_PANEL_HEIGHT)
        pygame.draw.rect(self.screen, BLACK, hud_rect)

        if self.num_players == 2:
            # Two player HUD
            p1_score = self.small_font.render(f"P1 {self.score:05d}", True, settings.YELLOW)
            p2_score = self.small_font.render(f"P2 {self.score2:05d}", True, settings.GREEN)
            high_text = self.small_font.render(f"HIGH {self.high_score:05d}", True, UI_TEXT_COLOR)
            level_text = self.small_font.render(f"LV{self.level.level}", True, UI_TEXT_COLOR)

            self.screen.blit(p1_score, (10, 10))
            self.screen.blit(p2_score, (10, 32))
            self.screen.blit(high_text, (SCREEN_WIDTH // 2 - high_text.get_width() // 2, 10))
            self.screen.blit(level_text, (SCREEN_WIDTH - level_text.get_width() - 10, 20))
        else:
            # Single player HUD
            score_text = self.small_font.render(f"SCORE {self.score:06d}", True, UI_TEXT_COLOR)
            high_text = self.small_font.render(
                f"HIGH {max(self.high_score, self.score):06d}", True, UI_TEXT_COLOR
            )
            level_text = self.small_font.render(f"LEVEL {self.level.level}", True, UI_TEXT_COLOR)
            self.screen.blit(score_text, (20, 10))
            self.screen.blit(high_text, (SCREEN_WIDTH // 2 - high_text.get_width() // 2, 10))
            self.screen.blit(level_text, (SCREEN_WIDTH - level_text.get_width() - 20, 10))

        self._draw_audio_toggle()

    def _draw_lives_icons(self) -> None:
        radius = max(8, settings.TILE_SIZE // 2 - 4)
        y = SCREEN_HEIGHT - radius - 10

        if self.num_players == 2:
            # Player 1 lives (yellow, left side)
            count1 = max(0, self.lives - 1)
            for i in range(count1):
                x = 20 + i * (radius * 2 + 8)
                self._draw_pacman_icon((x, y), radius, (-1, 0), settings.YELLOW)

            # Player 2 lives (green, right side)
            count2 = max(0, self.lives2 - 1)
            for i in range(count2):
                x = SCREEN_WIDTH - 20 - i * (radius * 2 + 8)
                self._draw_pacman_icon((x, y), radius, (1, 0), settings.GREEN)
        else:
            # Single player lives
            count = max(0, self.lives - 1)
            for i in range(count):
                x = 40 + i * (radius * 2 + 12)
                self._draw_pacman_icon((x, y), radius, (-1, 0), settings.YELLOW)

    def _draw_pacman_icon(self, center: Tuple[int, int], radius: int, direction: Tuple[int, int], color: Tuple[int, int, int] = None) -> None:
        if color is None:
            color = settings.YELLOW
        pygame.draw.circle(self.screen, color, center, radius)
        facing = pygame.math.Vector2(direction)
        if facing.length_squared() == 0:
            facing = pygame.math.Vector2(1, 0)
        mouth_angle = 35
        left_vec = facing.rotate(mouth_angle)
        right_vec = facing.rotate(-mouth_angle)
        points = [
            center,
            (int(center[0] + left_vec.x * radius), int(center[1] + left_vec.y * radius)),
            (int(center[0] + right_vec.x * radius), int(center[1] + right_vec.y * radius)),
        ]
        pygame.draw.polygon(self.screen, BLACK, points)

    def _draw_audio_toggle(self) -> None:
        if not self.small_font:
            return
        rect = self.mute_button_rect
        enabled = getattr(self.audio, "enabled", False)
        if not enabled:
            bg_color = (40, 40, 40)
            label = "Muted"
        else:
            bg_color = (150, 60, 60) if self.audio_muted else (60, 150, 80)
            label = "Sound Off" if self.audio_muted else "Sound On"
        pygame.draw.rect(self.screen, bg_color, rect, border_radius=6)
        pygame.draw.rect(self.screen, UI_TEXT_COLOR, rect, width=2, border_radius=6)
        text_surf = self.small_font.render(label, True, UI_TEXT_COLOR)
        text_rect = text_surf.get_rect(center=rect.center)
        self.screen.blit(text_surf, text_rect)

    def _draw_game_over(self) -> None:
        if not self.font:
            return
        title = self.font.render("GAME OVER", True, UI_TEXT_COLOR)
        rect = title.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 - 20))
        self.screen.blit(title, rect)
        if self.small_font:
            prompt = self.small_font.render("Press Enter to Restart", True, UI_TEXT_COLOR)
            prompt_rect = prompt.get_rect(center=(SCREEN_WIDTH // 2, SCREEN_HEIGHT // 2 + 20))
            self.screen.blit(prompt, prompt_rect)


def main() -> None:
    game = Game()
    game.run()


if __name__ == "__main__":
    main()
