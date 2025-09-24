from __future__ import annotations

# Core configuration constants for the Pac-Man game.

FPS: int = 60
TILE_SIZE: int = 24
MAZE_COLS: int = 28
MAZE_ROWS: int = 31
SCREEN_WIDTH: int = MAZE_COLS * TILE_SIZE
SCREEN_HEIGHT: int = (MAZE_ROWS + 3) * TILE_SIZE  # Extra space for UI banner

# Colors (RGB)
BLACK = (0, 0, 0)
NAVY = (0, 0, 80)
YELLOW = (255, 255, 0)
WHITE = (255, 255, 255)
RED = (228, 0, 43)
PINK = (255, 184, 255)
CYAN = (0, 255, 255)
ORANGE = (255, 184, 82)
BLUE = (33, 33, 255)
FRIGHTENED_BLUE = (33, 33, 198)
FRIGHTENED_WHITE = (255, 255, 255)
PELLET_COLOR = (255, 184, 174)
POWER_PELLET_COLOR = (255, 255, 255)
UI_TEXT_COLOR = (255, 255, 0)

# Gameplay pacing
PACMAN_SPEED = 90  # pixels per second
GHOST_SPEED = 80
FRIGHTENED_SPEED = 60
TUNNEL_SPEED_FACTOR = 0.7

# Post-frightened rage tuning
RAGE_MODE_DURATION = 6.0
RAGE_SPEED_MULTIPLIER = 1.3

# Timings (seconds)
POWER_PELLET_DURATION = 8.0
FRIGHTENED_END_FLASH_TIME = 2.0
SCATTER_DURATION = 7.0
CHASE_DURATION = 20.0
FRIGHTENED_RESPAWN_DELAY = 1.0
READY_MESSAGE_DURATION = 3.0
RESPAWN_INVULNERABILITY = 2.0

# Scoring
PELLET_SCORE = 10
POWER_PELLET_SCORE = 50
FRIGHTENED_GHOST_BASE = 200
EXTRA_LIFE_SCORE = 10000

# UI configuration
FONT_NAME = "PressStart2P-Regular"
FONT_SIZE = 16
SCORE_PANEL_HEIGHT = TILE_SIZE * 3

# Asset placeholders (can be swapped for actual assets later)
FONT_PATH = "assets/fonts/PressStart2P-Regular.ttf"

# Maze map symbols
WALL = 0
PELLET = 1
POWER_PELLET = 2
EMPTY = 3
GHOST_HOME_DOOR = 4
SPAWN = 5

# Wall rendering constants
WALL_COLOR = BLUE
WALL_THICKNESS = max(2, TILE_SIZE // 6)

# Ghost identifiers
BLINKY = "blinky"
PINKY = "pinky"
INKY = "inky"
CLYDE = "clyde"

GHOST_COLORS = {
    BLINKY: RED,
    PINKY: PINK,
    INKY: CYAN,
    CLYDE: ORANGE,
}

SCATTER_TARGETS = {
    BLINKY: (MAZE_COLS - 3, 1),
    PINKY: (2, 1),
    INKY: (MAZE_COLS - 3, MAZE_ROWS - 4),
    CLYDE: (2, MAZE_ROWS - 4),
}

# Realistic arcade thresholds for in-level events.
FRUIT_SPAWN_THRESHOLDS = (70, 170)

GHOST_PELLET_RELEASES = {
    PINKY: 0,
    INKY: 30,
    CLYDE: 60,
}

# Level tuning adjustments
LEVEL_GHOST_SPEED_INCREASE = 5
LEVEL_PACMAN_SPEED_INCREASE = 2
LEVEL_POWER_PELLET_DECAY = 0.85
MIN_POWER_PELLET_DURATION = 3.0


class GameState:
    SPLASH = "splash"
    READY = "ready"
    PLAYING = "playing"
    PAUSED = "paused"
    LIFE_LOST = "life_lost"
    LEVEL_COMPLETE = "level_complete"
    GAME_OVER = "game_over"


class GhostMode:
    SCATTER = "scatter"
    CHASE = "chase"
    FRIGHTENED = "frightened"
    EATEN = "eaten"
