from __future__ import annotations

from dataclasses import dataclass
from typing import List, Optional, Sequence, Set, Tuple

import pygame

from . import settings
from .settings import (
    GHOST_HOME_DOOR,
    POWER_PELLET,
    POWER_PELLET_COLOR,
    PELLET,
    PELLET_COLOR,
    SCORE_PANEL_HEIGHT,
    TILE_SIZE,
    WALL,
)

TilePos = Tuple[int, int]

MAZE_LAYOUT: Sequence[str] = (
    "############################",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#o####.#####.##.#####.####o#",
    "#.####.#####.##.#####.####.#",
    "#..........................#",
    "#.####.##.########.##.####.#",
    "#.####.##.########.##.####.#",
    "#......##....##....##......#",
    "######.#####.##.#####.######",
    "#....#.#####.##.#####.#....#",
    "#....#.##..........##.#....#",
    "#.####.##.###==###.##.####.#",
    "#.####.##.#      #.##.####.#",
    "#.####.##.#      #.##.####.#",
    "#......G..#      #..G......#",
    "#.####.##.#      #.##.####.#",
    "#.####.##.#      #.##.####.#",
    "#.####.##.########.##.####.#",
    "#....#.##..........##.#....#",
    "#....#.##.########.##.#....#",
    "######.##.########.##.######",
    "#............##............#",
    "#.####.#####.##.#####.####.#",
    "#.####.#####.##.#####.####.#",
    "#o..##.......P........##..o#",
    "###.##.##.########.##.##.###",
    " ......##....##....##...... ",
    "#.##########.##.##########.#",
    "#..........................#",
    "############################",
)


@dataclass
class Portal:
    left: TilePos
    right: TilePos


class Maze:
    def __init__(self) -> None:
        self.cols = settings.MAZE_COLS
        self.rows = settings.MAZE_ROWS
        self.grid: List[List[int]] = []
        self.initial_pellets: Set[TilePos] = set()
        self.initial_power_pellets: Set[TilePos] = set()
        self.pellets: Set[TilePos] = set()
        self.power_pellets: Set[TilePos] = set()
        self.pacman_start: TilePos = (13, 23)
        self.ghost_home_tiles: Set[TilePos] = set()
        self.ghost_entries: Set[TilePos] = set()
        self.portals: List[Portal] = []
        self.tunnel_rows: Set[int] = set()
        self._maze_surface = pygame.Surface(
            (settings.SCREEN_WIDTH, settings.SCREEN_HEIGHT)
        ).convert()
        self._maze_surface.set_colorkey((0, 0, 0))

        self._parse_layout()
        self.total_pellet_count = len(self.initial_pellets) + len(self.initial_power_pellets)
        self.reset_pellets()
        self._build_portals()
        self.tunnel_rows = {portal.left[1] for portal in self.portals}
        self._render_static_maze()

    def _parse_layout(self) -> None:
        self.grid = []
        self.initial_pellets.clear()
        self.initial_power_pellets.clear()
        self.ghost_entries.clear()
        self.ghost_home_tiles.clear()

        for row, line in enumerate(MAZE_LAYOUT):
            grid_row: List[int] = []
            for col, char in enumerate(line):
                if char == '#':
                    tile_value = WALL
                elif char == '.':
                    tile_value = PELLET
                    self.initial_pellets.add((col, row))
                elif char == 'o':
                    tile_value = POWER_PELLET
                    self.initial_power_pellets.add((col, row))
                elif char == '=':
                    tile_value = GHOST_HOME_DOOR
                    self.ghost_entries.add((col, row))
                elif char == 'G':
                    tile_value = settings.SPAWN
                    self.ghost_home_tiles.add((col, row))
                elif char == 'P':
                    tile_value = settings.EMPTY
                    self.pacman_start = (col, row)
                else:
                    tile_value = settings.EMPTY
                grid_row.append(tile_value)
            self.grid.append(grid_row)

        if len(self.grid) != self.rows:
            raise ValueError("Maze layout row count does not match configuration")

    def reset_pellets(self) -> None:
        self.pellets = set(self.initial_pellets)
        self.power_pellets = set(self.initial_power_pellets)

    def _build_portals(self) -> None:
        self.portals.clear()
        for row_index, row in enumerate(self.grid):
            if row[0] != WALL and row[-1] != WALL:
                self.portals.append(Portal((0, row_index), (self.cols - 1, row_index)))

    def is_door(self, tile: TilePos) -> bool:
        col, row = tile
        if not self._in_bounds(col, row):
            return False
        return self.grid[row][col] == GHOST_HOME_DOOR

    def in_tunnel(self, tile: TilePos) -> bool:
        return tile[1] in self.tunnel_rows

    def _render_static_maze(self) -> None:
        self._maze_surface.fill((0, 0, 0))
        wall_color = settings.WALL_COLOR
        door_color = settings.WHITE
        thickness = settings.WALL_THICKNESS
        for row_idx, row in enumerate(self.grid):
            for col_idx, value in enumerate(row):
                rect = pygame.Rect(
                    col_idx * TILE_SIZE,
                    row_idx * TILE_SIZE + SCORE_PANEL_HEIGHT,
                    TILE_SIZE,
                    TILE_SIZE,
                )
                if value == WALL:
                    self._draw_wall_tile(rect, row_idx, col_idx, wall_color, thickness)
                elif value == GHOST_HOME_DOOR:
                    door_rect = pygame.Rect(
                        rect.left,
                        rect.centery - thickness // 2,
                        rect.width,
                        max(2, thickness),
                    )
                    pygame.draw.rect(self._maze_surface, door_color, door_rect)

    def _draw_wall_tile(
        self,
        rect: pygame.Rect,
        row: int,
        col: int,
        color: Tuple[int, int, int],
        thickness: int,
    ) -> None:
        top_open = not self._is_wall(row - 1, col)
        bottom_open = not self._is_wall(row + 1, col)
        left_open = not self._is_wall(row, col - 1)
        right_open = not self._is_wall(row, col + 1)

        if top_open:
            pygame.draw.rect(
                self._maze_surface,
                color,
                pygame.Rect(rect.left, rect.top, rect.width, thickness),
            )
        if bottom_open:
            pygame.draw.rect(
                self._maze_surface,
                color,
                pygame.Rect(
                    rect.left,
                    rect.bottom - thickness,
                    rect.width,
                    thickness,
                ),
            )
        if left_open:
            pygame.draw.rect(
                self._maze_surface,
                color,
                pygame.Rect(rect.left, rect.top, thickness, rect.height),
            )
        if right_open:
            pygame.draw.rect(
                self._maze_surface,
                color,
                pygame.Rect(
                    rect.right - thickness,
                    rect.top,
                    thickness,
                    rect.height,
                ),
            )

        if top_open and left_open:
            pygame.draw.rect(
                self._maze_surface,
                color,
                pygame.Rect(rect.left, rect.top, thickness, thickness),
            )
        if top_open and right_open:
            pygame.draw.rect(
                self._maze_surface,
                color,
                pygame.Rect(rect.right - thickness, rect.top, thickness, thickness),
            )
        if bottom_open and left_open:
            pygame.draw.rect(
                self._maze_surface,
                color,
                pygame.Rect(
                    rect.left,
                    rect.bottom - thickness,
                    thickness,
                    thickness,
                ),
            )
        if bottom_open and right_open:
            pygame.draw.rect(
                self._maze_surface,
                color,
                pygame.Rect(
                    rect.right - thickness,
                    rect.bottom - thickness,
                    thickness,
                    thickness,
                ),
            )

    def _is_wall(self, row: int, col: int) -> bool:
        if not self._in_bounds(col, row):
            return False
        return self.grid[row][col] == WALL

    def draw(self, surface: pygame.Surface) -> None:
        surface.blit(self._maze_surface, (0, 0))
        self._draw_pellets(surface)

    def _draw_pellets(self, surface: pygame.Surface) -> None:
        pellet_radius = max(2, TILE_SIZE // 8)
        ticks = pygame.time.get_ticks()
        flash = (ticks // 200) % 2 == 0
        power_radius = TILE_SIZE // 3 if flash else max(2, TILE_SIZE // 4)
        for col, row in self.pellets:
            center = self.tile_to_pixel_center((col, row))
            pygame.draw.circle(surface, PELLET_COLOR, center, pellet_radius)
        for col, row in self.power_pellets:
            center = self.tile_to_pixel_center((col, row))
            pygame.draw.circle(surface, POWER_PELLET_COLOR, center, power_radius)

    def tile_to_pixel_center(self, tile: TilePos) -> Tuple[int, int]:
        col, row = tile
        x = col * TILE_SIZE + TILE_SIZE // 2
        y = row * TILE_SIZE + TILE_SIZE // 2 + SCORE_PANEL_HEIGHT
        return x, y

    def pixel_to_tile(self, pos: Tuple[float, float]) -> TilePos:
        x, y = pos
        col = int(x // TILE_SIZE)
        row = int((y - SCORE_PANEL_HEIGHT) // TILE_SIZE)
        return col, row

    def is_wall(self, tile: TilePos) -> bool:
        col, row = tile
        if not self._in_bounds(col, row):
            return False
        return self.grid[row][col] == WALL

    def is_blocking(self, tile: TilePos) -> bool:
        col, row = tile
        if not self._in_bounds(col, row):
            return False
        value = self.grid[row][col]
        return value in {WALL, GHOST_HOME_DOOR}

    def inside_ghost_house(self, tile: TilePos) -> bool:
        return tile in self.ghost_home_tiles

    def _in_bounds(self, col: int, row: int) -> bool:
        return 0 <= col < self.cols and 0 <= row < self.rows

    def wrap_tile(self, tile: TilePos) -> TilePos:
        col, row = tile
        if col < 0:
            return self.cols - 1, row
        if col >= self.cols:
            return 0, row
        return col, row

    def wrap_pixel(self, pos: Tuple[float, float]) -> Tuple[float, float]:
        x, y = pos
        max_x = self.cols * TILE_SIZE
        if x < -TILE_SIZE / 2:
            x = max_x + TILE_SIZE / 2
        elif x > max_x + TILE_SIZE / 2:
            x = -TILE_SIZE / 2
        return x, y

    def consume_pellet(self, tile: TilePos) -> Optional[int]:
        if tile in self.pellets:
            self.pellets.remove(tile)
            return PELLET
        if tile in self.power_pellets:
            self.power_pellets.remove(tile)
            return POWER_PELLET
        return None

    def remaining_pellets(self) -> int:
        return len(self.pellets) + len(self.power_pellets)

    def get_spawn_position(self) -> TilePos:
        return self.pacman_start

    def ghost_home_center(self) -> Tuple[float, float]:
        if not self.ghost_home_tiles:
            return self.tile_to_pixel_center(self.pacman_start)
        avg_x = sum(col for col, _ in self.ghost_home_tiles) / len(self.ghost_home_tiles)
        avg_y = sum(row for _, row in self.ghost_home_tiles) / len(self.ghost_home_tiles)
        return self.tile_to_pixel_center((int(avg_x), int(avg_y)))

    def is_portal(self, tile: TilePos) -> Optional[TilePos]:
        for portal in self.portals:
            if tile == portal.left:
                return portal.right
            if tile == portal.right:
                return portal.left
        return None
