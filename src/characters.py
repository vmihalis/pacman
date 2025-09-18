from __future__ import annotations

import math
from typing import List, Optional, Tuple

import pygame

from . import settings
from .maze import Maze, TilePos

Vector = pygame.math.Vector2


class Pacman:
    def __init__(self, maze: Maze) -> None:
        self.maze = maze
        spawn_tile = maze.get_spawn_position()
        self.position = Vector(maze.tile_to_pixel_center(spawn_tile))
        self.direction = Vector(0, 0)
        self.desired_direction = Vector(0, 0)
        self.speed = settings.PACMAN_SPEED
        self.radius = settings.TILE_SIZE * 0.45
        self.mouth_timer = 0.0
        self.alive = True
        self.invulnerable = False
        self.invulnerability_timer = 0.0
        self.facing = Vector(1, 0)
        self.dying = False
        self.death_time = 0.0
        self.death_duration = 1.0

    def reset(self, *, full: bool = False) -> None:
        spawn_tile = self.maze.get_spawn_position()
        self.position = Vector(self.maze.tile_to_pixel_center(spawn_tile))
        self.direction = Vector(0, 0)
        self.desired_direction = Vector(0, 0)
        self.facing = Vector(1, 0)
        self.alive = True
        self.dying = False
        self.death_time = 0.0
        if full:
            self.invulnerable = False
            self.invulnerability_timer = 0.0

    def set_speed(self, pixels_per_second: float) -> None:
        self.speed = pixels_per_second

    def handle_input(self, event: pygame.event.Event) -> None:
        if event.type != pygame.KEYDOWN:
            return
        key_map = {
            pygame.K_UP: Vector(0, -1),
            pygame.K_w: Vector(0, -1),
            pygame.K_DOWN: Vector(0, 1),
            pygame.K_s: Vector(0, 1),
            pygame.K_LEFT: Vector(-1, 0),
            pygame.K_a: Vector(-1, 0),
            pygame.K_RIGHT: Vector(1, 0),
            pygame.K_d: Vector(1, 0),
        }
        if event.key in key_map:
            self.desired_direction = key_map[event.key]

    def update(self, dt: float) -> None:
        if not self.alive:
            return

        if self.invulnerable:
            self.invulnerability_timer -= dt
            if self.invulnerability_timer <= 0:
                self.invulnerable = False

        if self.dying:
            self.death_time += dt
            self.mouth_timer += dt * 4
            return

        self._attempt_direction_change()
        movement = self.direction * self.speed * dt
        if movement.length_squared() > 0:
            new_pos = Vector(self.position + movement)
            new_pos = Vector(self.maze.wrap_pixel(new_pos))
            if not self._collides(new_pos):
                self.position = new_pos
                if self.direction.length_squared() > 0:
                    self.facing = Vector(self.direction)
            else:
                self.position = Vector(self._snap_to_center(self.position))
                self.direction = Vector(0, 0)

        self.mouth_timer += dt * 8

    def _attempt_direction_change(self) -> None:
        if self.desired_direction.length_squared() == 0:
            return
        if self.direction.length_squared() > 0 and self.desired_direction == -self.direction:
            # Instant reversal allowed if opposite direction and tile is clear.
            if not self._would_hit_block(self.desired_direction):
                self.direction = Vector(self.desired_direction)
            return

        if not self._is_at_tile_center():
            return

        if self.direction == self.desired_direction:
            return

        if not self._would_hit_block(self.desired_direction):
            self.position = Vector(self._snap_to_center(self.position))
            self.direction = Vector(self.desired_direction)

    def _would_hit_block(self, direction: Vector) -> bool:
        next_tile = self._next_tile(direction)
        return self.maze.is_blocking(next_tile)

    def _next_tile(self, direction: Vector) -> TilePos:
        current_tile = self.maze.pixel_to_tile(self.position)
        next_tile = (current_tile[0] + int(direction.x), current_tile[1] + int(direction.y))
        return self.maze.wrap_tile(next_tile)

    def _is_at_tile_center(self) -> bool:
        col, row = self.maze.pixel_to_tile(self.position)
        target = Vector(self.maze.tile_to_pixel_center((col, row)))
        return (self.position - target).length() < 2

    def _collides(self, pos: Vector) -> bool:
        half = self.radius * 0.9
        corners = [
            (pos.x - half, pos.y - half),
            (pos.x + half, pos.y - half),
            (pos.x - half, pos.y + half),
            (pos.x + half, pos.y + half),
        ]
        for corner in corners:
            tile = self.maze.pixel_to_tile(corner)
            tile = self.maze.wrap_tile(tile)
            if self.maze.is_blocking(tile):
                return True
        return False

    def _snap_to_center(self, pos: Vector) -> Tuple[float, float]:
        col, row = self.maze.pixel_to_tile(pos)
        return self.maze.tile_to_pixel_center((col, row))

    def draw(self, surface: pygame.Surface, target: Optional[Vector] = None) -> None:
        color = settings.YELLOW
        if self.invulnerable and not self.dying:
            if int(self.invulnerability_timer * 10) % 2 == 0:
                color = (255, 255, 180)
        center = (int(self.position.x), int(self.position.y))
        if self.dying:
            progress = min(1.0, self.death_time / self.death_duration)
            radius = max(2, int(self.radius * (1 - 0.4 * progress)))
            mouth_angle = 10 + progress * 170
        else:
            radius = int(self.radius)
            phase = (math.sin(self.mouth_timer) + 1) / 2
            mouth_angle = 10 + phase * 35
        pygame.draw.circle(surface, color, center, radius)

        # Mouth animation (simple wedge carved out with background color).
        facing = Vector(self.facing)
        if facing.length_squared() == 0:
            facing = Vector(1, 0)
        left_vec = facing.rotate(mouth_angle)
        right_vec = facing.rotate(-mouth_angle)
        mouth_points = [
            center,
            (int(center[0] + left_vec.x * radius), int(center[1] + left_vec.y * radius)),
            (int(center[0] + right_vec.x * radius), int(center[1] + right_vec.y * radius)),
        ]
        pygame.draw.polygon(surface, settings.BLACK, mouth_points)

    def consume_tile(self) -> Optional[int]:
        if self.dying:
            return None
        tile = self.maze.pixel_to_tile(self.position)
        return self.maze.consume_pellet(tile)

    def start_death(self) -> None:
        self.dying = True
        self.death_time = 0.0
        self.direction = Vector(0, 0)
        self.desired_direction = Vector(0, 0)
        self.alive = False

    def death_finished(self) -> bool:
        return self.dying and self.death_time >= self.death_duration

    def make_invulnerable(self, duration: float) -> None:
        self.invulnerable = True
        self.invulnerability_timer = duration

    def current_tile(self) -> TilePos:
        return self.maze.pixel_to_tile(self.position)

    def tile_direction(self) -> Tuple[int, int]:
        vec = self.direction if self.direction.length_squared() > 0 else self.facing
        dx = int(round(vec.x))
        dy = int(round(vec.y))
        return dx, dy


class Ghost:
    DIR_ORDER = [(0, -1), (-1, 0), (0, 1), (1, 0)]

    def __init__(
        self,
        name: str,
        color: Tuple[int, int, int],
        maze: Maze,
        scatter_target: TilePos,
        start_tile: TilePos,
        home_tile: TilePos,
        release_delay: float,
        starts_inside: bool,
        pellet_threshold: Optional[int],
    ) -> None:
        self.name = name
        self.color = color
        self.maze = maze
        self.scatter_target = scatter_target
        self.start_tile = start_tile
        self.home_tile = home_tile
        self.release_delay = release_delay
        self.starts_inside = starts_inside
        self.pellet_threshold = pellet_threshold
        self.pellet_release_triggered = False

        self.speed = settings.GHOST_SPEED
        self.frightened_speed = settings.FRIGHTENED_SPEED
        self.mode = settings.GhostMode.SCATTER
        self.base_mode = settings.GhostMode.SCATTER
        self.frightened_timer = 0.0
        self.animation_timer = 0.0
        self.release_timer = release_delay
        self.in_house = starts_inside
        self.leaving_house = False
        self.allow_door = starts_inside
        self.radius = settings.TILE_SIZE * 0.45
        self.flash = False
        self.direction = Vector(0, -1)
        self.position = Vector(maze.tile_to_pixel_center(self.home_tile if starts_inside else start_tile))

        self.reset(level_reset=True)

    def reset(self, *, level_reset: bool) -> None:
        tile = self.home_tile if self.starts_inside else self.start_tile
        self.position = Vector(self.maze.tile_to_pixel_center(tile))
        if self.starts_inside:
            self.direction = Vector(0, -1)
        else:
            self.direction = Vector(1, 0)
        self.mode = settings.GhostMode.SCATTER
        self.base_mode = settings.GhostMode.SCATTER
        self.frightened_timer = 0.0
        self.in_house = self.starts_inside
        self.leaving_house = False
        self.allow_door = self.starts_inside
        self.pellet_release_triggered = (
            self.pellet_threshold is None or not self.starts_inside
        )
        delay = self.release_delay if level_reset else max(0.5, self.release_delay * 0.5)
        self.release_timer = delay

    def set_speeds(self, base_speed: float, frightened_speed: float) -> None:
        self.speed = base_speed
        self.frightened_speed = frightened_speed

    def set_base_mode(self, mode: str) -> None:
        self.base_mode = mode
        if self.mode not in {settings.GhostMode.FRIGHTENED, settings.GhostMode.EATEN}:
            if self.mode != mode:
                self.reverse_direction()
            self.mode = mode

    def reverse_direction(self) -> None:
        if self.direction.length_squared() > 0:
            self.direction = -self.direction

    def become_frightened(self, duration: float) -> None:
        if self.mode == settings.GhostMode.EATEN:
            return
        self.mode = settings.GhostMode.FRIGHTENED
        self.frightened_timer = duration
        self.reverse_direction()

    def eaten(self) -> None:
        self.mode = settings.GhostMode.EATEN
        self.allow_door = True
        self.frightened_timer = 0.0
        self.reverse_direction()

    def update(self, dt: float, pacman: Pacman, blinky: Optional["Ghost"]) -> None:
        self.animation_timer += dt
        if self.mode == settings.GhostMode.FRIGHTENED:
            self.frightened_timer -= dt
            if self.frightened_timer <= settings.FRIGHTENED_END_FLASH_TIME:
                self.flash = int(self.frightened_timer * 6) % 2 == 0
            if self.frightened_timer <= 0:
                self.mode = self.base_mode
                self.frightened_timer = 0.0
                self.flash = False
        else:
            self.flash = False

        if self.in_house:
            self.release_timer -= dt
            if self.release_timer <= 0 and not self.leaving_house:
                self._start_leaving_house()
            self._move(dt, pacman, blinky)
            return

        if self.mode == settings.GhostMode.EATEN:
            # Once inside ghost house tile, reset to base mode.
            if self.current_tile() == self.home_tile:
                self.mode = self.base_mode
                self.in_house = True
                self.leaving_house = False
                self.release_timer = 2.0
                self.allow_door = True
                self.frightened_timer = 0.0
                self.flash = False
                self.position = Vector(self.maze.tile_to_pixel_center(self.home_tile))
                self.direction = Vector(0, -1)
                return

        self._move(dt, pacman, blinky)

    def _start_leaving_house(self) -> None:
        if not self.in_house or self.leaving_house:
            return
        self.leaving_house = True
        self.allow_door = True
        self.direction = Vector(0, -1)
        self.release_timer = 0.0
        self.pellet_release_triggered = True

    def check_release(self, pellets_since_respawn: int) -> None:
        if self.pellet_threshold is None:
            return
        if self.pellet_release_triggered:
            return
        if not self.in_house or self.mode == settings.GhostMode.EATEN:
            return
        if pellets_since_respawn >= self.pellet_threshold:
            self._start_leaving_house()

    def _move(self, dt: float, pacman: Pacman, blinky: Optional["Ghost"]) -> None:
        if self._is_at_tile_center():
            self._choose_direction(pacman, blinky)

        speed = self._current_speed()
        movement = self.direction * speed * dt
        new_pos = Vector(self.position + movement)
        new_pos = Vector(self.maze.wrap_pixel(new_pos))
        if not self._collides(new_pos):
            self.position = new_pos
        else:
            self.position = Vector(self._snap_to_center(self.position))
            self.direction = Vector(0, 0)

        if self.leaving_house and self.in_house:
            tile_row = self.current_tile()[1]
            if tile_row <= self.home_tile[1] - 3:
                self.in_house = False
                self.leaving_house = False
                self.allow_door = False
        elif self.leaving_house and not self.in_house:
            self.allow_door = False

    def _current_speed(self) -> float:
        speed = self.speed
        tile = self.current_tile()
        if self.mode == settings.GhostMode.FRIGHTENED:
            speed = self.frightened_speed
        elif self.mode == settings.GhostMode.EATEN:
            speed = self.speed * 1.6
        if self.maze.in_tunnel(tile):
            speed *= settings.TUNNEL_SPEED_FACTOR
        return speed

    def _choose_direction(self, pacman: Pacman, blinky: Optional["Ghost"]) -> None:
        if self.in_house and not self.leaving_house and self.mode != settings.GhostMode.EATEN:
            self.direction = Vector(0, 0)
            return
        allow_door = self.allow_door or self.mode == settings.GhostMode.EATEN
        options = self._available_directions(allow_door)
        if not options:
            return

        if self.mode == settings.GhostMode.FRIGHTENED:
            import random

            self.direction = Vector(random.choice(options))
            return

        target_tile = self._target_tile(pacman, blinky)
        best_dir = options[0]
        best_dist = float("inf")
        current_direction = (int(round(self.direction.x)), int(round(self.direction.y)))
        for opt in options:
            tile = self._next_tile(Vector(opt))
            dist = self._distance(tile, target_tile)
            if dist < best_dist:
                best_dist = dist
                best_dir = opt
            elif dist == best_dist:
                if self._direction_priority(opt) < self._direction_priority(best_dir):
                    best_dir = opt
        self.direction = Vector(best_dir)

    def _target_tile(self, pacman: Pacman, blinky: Optional["Ghost"]) -> TilePos:
        if self.mode == settings.GhostMode.SCATTER:
            return self.scatter_target
        if self.mode == settings.GhostMode.EATEN:
            return self.home_tile
        if self.leaving_house:
            # Aim just outside the door
            return (self.home_tile[0], self.home_tile[1] - 3)

        pac_tile = pacman.current_tile()
        pac_dir = pacman.tile_direction()
        if pac_dir == (0, 0):
            pac_dir = (1, 0)

        if self.name == settings.BLINKY:
            return pac_tile
        if self.name == settings.PINKY:
            target = self._pinky_target(pac_tile, pac_dir)
            return self._clamp_tile(target)
        if self.name == settings.INKY and blinky is not None:
            target = self._inky_target(pac_tile, pac_dir, blinky)
            return self._clamp_tile(target)
        if self.name == settings.CLYDE:
            ghost_tile = self.current_tile()
            distance_sq = self._distance(ghost_tile, pac_tile)
            if distance_sq >= 64:
                return pac_tile
            return self.scatter_target
        return pac_tile

    def _pinky_target(self, pac_tile: TilePos, pac_dir: Tuple[int, int]) -> TilePos:
        dx, dy = pac_dir
        target = (pac_tile[0] + 4 * dx, pac_tile[1] + 4 * dy)
        if pac_dir == (0, -1):
            target = (target[0] - 4, target[1])
        return target

    def _inky_target(self, pac_tile: TilePos, pac_dir: Tuple[int, int], blinky: "Ghost") -> TilePos:
        dx, dy = pac_dir
        lead = (pac_tile[0] + 2 * dx, pac_tile[1] + 2 * dy)
        if pac_dir == (0, -1):
            lead = (lead[0] - 2, lead[1])
        blinky_tile = blinky.current_tile()
        vector = (lead[0] - blinky_tile[0], lead[1] - blinky_tile[1])
        target = (lead[0] + vector[0], lead[1] + vector[1])
        return target

    def _clamp_tile(self, tile: TilePos) -> TilePos:
        col = max(0, min(self.maze.cols - 1, tile[0]))
        row = max(0, min(self.maze.rows - 1, tile[1]))
        return col, row

    def _available_directions(self, allow_door: bool) -> List[Tuple[int, int]]:
        options: List[Tuple[int, int]] = []
        current = (int(round(self.direction.x)), int(round(self.direction.y)))
        for dx, dy in self.DIR_ORDER:
            if self.direction.length_squared() != 0 and (dx, dy) == (-current[0], -current[1]):
                continue
            tile = self._next_tile(Vector((dx, dy)))
            if self.maze.is_blocking(tile):
                if self.maze.is_door(tile) and allow_door:
                    options.append((dx, dy))
                continue
            if self.maze.is_door(tile) and not allow_door:
                continue
            options.append((dx, dy))
        if not options and self.direction.length_squared() != 0:
            options.append((-current[0], -current[1]))
        return options

    def _distance(self, a: TilePos, b: TilePos) -> float:
        return (a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2

    def _direction_priority(self, direction: Tuple[int, int]) -> int:
        return self.DIR_ORDER.index(direction)

    def _next_tile(self, direction: Vector) -> TilePos:
        col, row = self.maze.pixel_to_tile(self.position)
        next_tile = (col + int(direction.x), row + int(direction.y))
        return self.maze.wrap_tile(next_tile)

    def _is_at_tile_center(self) -> bool:
        col, row = self.maze.pixel_to_tile(self.position)
        target = Vector(self.maze.tile_to_pixel_center((col, row)))
        return (self.position - target).length() < 2

    def _collides(self, pos: Vector) -> bool:
        half = self.radius * 0.9
        corners = [
            (pos.x - half, pos.y - half),
            (pos.x + half, pos.y - half),
            (pos.x - half, pos.y + half),
            (pos.x + half, pos.y + half),
        ]
        for corner in corners:
            tile = self.maze.pixel_to_tile(corner)
            tile = self.maze.wrap_tile(tile)
            if self.maze.is_blocking(tile) and not (self.maze.is_door(tile) and self.allow_door):
                return True
        return False

    def _snap_to_center(self, pos: Vector) -> Tuple[float, float]:
        return self.maze.tile_to_pixel_center(self.maze.pixel_to_tile(pos))

    def draw(self, surface: pygame.Surface, target: Optional[Vector] = None) -> None:
        center = (int(self.position.x), int(self.position.y))
        radius = int(self.radius)
        body_color = self.color
        if self.mode == settings.GhostMode.FRIGHTENED:
            body_color = settings.FRIGHTENED_WHITE if self.flash else settings.FRIGHTENED_BLUE
        elif self.mode == settings.GhostMode.EATEN:
            body_color = settings.BLACK

        if self.mode != settings.GhostMode.EATEN:
            pygame.draw.circle(surface, body_color, (center[0], center[1] - radius // 2), radius)
            pygame.draw.rect(
                surface,
                body_color,
                pygame.Rect(center[0] - radius, center[1] - radius // 2, radius * 2, radius),
            )
            for i in range(4):
                x = center[0] - radius + i * radius // 2
                pygame.draw.circle(surface, body_color, (x, center[1] + radius // 2), radius // 2)
        # Eyes
        eye_color = settings.WHITE if self.mode != settings.GhostMode.FRIGHTENED else settings.BLACK
        pupil_color = settings.BLACK if self.mode != settings.GhostMode.FRIGHTENED else settings.WHITE
        if target is not None:
            look_vector = Vector(target) - self.position
            if look_vector.length_squared() > 0:
                look_vector = look_vector.normalize()
            else:
                look_vector = Vector(self.direction) if self.direction.length_squared() > 0 else Vector(1, 0)
        else:
            look_vector = self.direction if self.direction.length_squared() > 0 else Vector(1, 0)
        for offset in (-radius // 2, radius // 2):
            eye_center = (center[0] + offset // 2, center[1] - radius // 4)
            pygame.draw.circle(surface, eye_color, eye_center, radius // 3)
            pupil_offset = (int(look_vector.x * radius // 5), int(look_vector.y * radius // 5))
            pygame.draw.circle(
                surface,
                pupil_color,
                (eye_center[0] + pupil_offset[0], eye_center[1] + pupil_offset[1]),
                radius // 5,
            )

    def current_tile(self) -> TilePos:
        return self.maze.pixel_to_tile(self.position)
