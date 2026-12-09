"""Pure rules and helpers for Maze Muncher."""

from __future__ import annotations

import random
from collections import deque

from asciicade.core.input import Direction
from asciicade.games.mazemuncher.models import GhostKind, Maze, Position

# Symmetric 21x21 maze: '#' wall, '.' dot, 'o' power pellet, '-' ghost-house
# door, ' ' open path (tunnel row edges use spaces so actors wrap around).
MAZE_ROWS = (
    "#####################",
    "#o........#........o#",
    "#.##.###.#.#.###.##.#",
    "#...................#",
    "#.##.#.###.###.#.##.#",
    "#....#...#.#...#....#",
    "#.####.#.#.#.#.####.#",
    "#o......#...#......o#",
    "######...#.#...######",
    "   .....##-##.....   ",
    " .......#   #....... ",
    "   .....#####.....   ",
    "#...................#",
    "#.##.#.###.###.#.##.#",
    "#....#...#.#...#....#",
    "#.####.#.#.#.#.####.#",
    "#........#.#........#",
    "#.##.###.#.#.###.##.#",
    "#..#.....#.#.....#..#",
    "#..#.###.#.#.###.#..#",
    "#####################",
)

# Classic preference order used to break targeting ties.
_DIRECTION_ORDER = (Direction.UP, Direction.LEFT, Direction.DOWN, Direction.RIGHT)

# (is_scatter, duration_in_ticks) with ``None`` meaning forever. At the
# default 8 ticks/second this mirrors the arcade 7s/20s/7s/20s/5s/20s/5s/inf.
MODE_SCHEDULE: tuple[tuple[bool, int | None], ...] = (
    (True, 56),
    (False, 160),
    (True, 56),
    (False, 160),
    (True, 40),
    (False, 160),
    (True, 40),
    (False, None),
)

CLYDE_SHY_DISTANCE = 8


def parse_maze(rows: tuple[str, ...] = MAZE_ROWS) -> Maze:
    """Parse and validate maze rows into a :class:`Maze`.

    Raises:
        ValueError: If rows are ragged/too small, the door is missing or
            duplicated, spawn cells are walled in, or any dot/power pellet
            is unreachable by the hero.
    """
    if not rows:
        raise ValueError("Maze must have at least one row.")
    width = len(rows[0])
    if any(len(row) != width for row in rows):
        raise ValueError("All maze rows must have the same width.")
    if width < 9 or len(rows) < 9:
        raise ValueError("Maze must be at least 9x9.")

    walls: set[Position] = set()
    dots: set[Position] = set()
    powers: set[Position] = set()
    doors: list[Position] = []
    for y, row in enumerate(rows):
        for x, char in enumerate(row):
            position = Position(x, y)
            if char == "#":
                walls.add(position)
            elif char == ".":
                dots.add(position)
            elif char == "o":
                powers.add(position)
            elif char == "-":
                doors.append(position)
            elif char != " ":
                raise ValueError(f"Unknown maze character {char!r} at {position}.")
    if len(doors) != 1:
        raise ValueError("Maze must contain exactly one ghost-house door.")
    door = doors[0]
    tunnel_row = door.y + 1
    if tunnel_row >= len(rows):
        raise ValueError("Ghost house must have an interior row below the door.")

    hero_spawn = Position(door.x, door.y + 3)
    exit_cell = Position(door.x, door.y - 2)
    house_center = Position(door.x, tunnel_row)
    ghost_spawns = (
        exit_cell,
        house_center,
        Position(door.x - 1, tunnel_row),
        Position(door.x + 1, tunnel_row),
    )
    for label, cell in (
        ("hero spawn", hero_spawn),
        ("ghost exit", exit_cell),
        *zip(("ghost spawn",) * len(ghost_spawns), ghost_spawns, strict=False),
    ):
        if not (0 <= cell.x < width and 0 <= cell.y < len(rows)) or cell in walls or cell == door:
            raise ValueError(f"Maze {label} cell {cell} is not usable.")
    if not dots and not powers:
        raise ValueError("Maze must contain at least one dot or power pellet.")

    # The hero never stands on a dot at spawn; fruit appears there later.
    dots.discard(hero_spawn)
    maze = Maze(
        width=width,
        height=len(rows),
        walls=frozenset(walls),
        door=door,
        tunnel_row=tunnel_row,
        hero_spawn=hero_spawn,
        fruit_spawn=hero_spawn,
        ghost_spawns=ghost_spawns,
        exit_cell=exit_cell,
        dots=frozenset(dots),
        power_pellets=frozenset(powers),
    )
    reachable = _hero_reachable(maze)
    unreachable = (maze.dots | maze.power_pellets) - reachable
    if unreachable:
        raise ValueError(f"Maze contains unreachable dots/pellets: {sorted(unreachable)}")
    if maze.hero_spawn not in reachable:
        raise ValueError("Maze hero spawn is unreachable.")
    return maze


def wrap_position(maze: Maze, position: Position) -> Position | None:
    """Normalize a position, wrapping around the tunnel row edges."""
    if position.y == maze.tunnel_row and not (0 <= position.x < maze.width):
        return Position(position.x % maze.width, position.y)
    if not maze.contains(position):
        return None
    return position


def is_passable(maze: Maze, position: Position, *, for_ghost: bool = False) -> bool:
    """Return whether an actor may enter a cell."""
    normalized = wrap_position(maze, position)
    if normalized is None or normalized in maze.walls:
        return False
    if normalized == maze.door and not for_ghost:
        return False
    return True


def neighbors(
    maze: Maze,
    position: Position,
    *,
    for_ghost: bool = False,
) -> tuple[tuple[Direction, Position], ...]:
    """Return passable neighbouring cells in classic preference order."""
    result: list[tuple[Direction, Position]] = []
    for direction in _DIRECTION_ORDER:
        candidate = wrap_position(maze, position.step(direction))
        if candidate is not None and is_passable(maze, candidate, for_ghost=for_ghost):
            result.append((direction, candidate))
    return tuple(result)


def scatter_target(kind: GhostKind, maze: Maze) -> Position:
    """Return the corner a ghost retreats to in scatter mode."""
    corners = {
        GhostKind.BLINKY: Position(maze.width - 2, 1),
        GhostKind.PINKY: Position(1, 1),
        GhostKind.INKY: Position(maze.width - 2, maze.height - 2),
        GhostKind.CLYDE: Position(1, maze.height - 2),
    }
    return corners[kind]


def chase_target(
    kind: GhostKind,
    *,
    ghost_position: Position,
    hero_position: Position,
    hero_direction: Direction,
    blinky_position: Position,
    maze: Maze,
) -> Position:
    """Return a ghost's chase target tile (classic arcade personalities)."""
    if kind is GhostKind.BLINKY:
        return hero_position
    if kind is GhostKind.PINKY:
        # Arcade quirk: facing up also shifts the target four tiles left.
        if hero_direction is Direction.UP:
            return Position(hero_position.x - 4, hero_position.y - 4)
        return hero_position.offset(hero_direction, 4)
    if kind is GhostKind.INKY:
        if hero_direction is Direction.UP:
            pivot = Position(hero_position.x - 2, hero_position.y - 2)
        else:
            pivot = hero_position.offset(hero_direction, 2)
        return Position(
            2 * pivot.x - blinky_position.x,
            2 * pivot.y - blinky_position.y,
        )
    # Clyde chases until he gets close, then retreats to his corner.
    distance = abs(ghost_position.x - hero_position.x) + abs(ghost_position.y - hero_position.y)
    if distance > CLYDE_SHY_DISTANCE:
        return hero_position
    return scatter_target(GhostKind.CLYDE, maze)


def choose_ghost_step(
    maze: Maze,
    position: Position,
    direction: Direction,
    target: Position,
    *,
    rng: random.Random | None = None,
    frightened: bool = False,
    allow_reverse: bool = False,
    through_door: bool = False,
) -> tuple[Direction, Position] | None:
    """Choose a ghost's next step toward ``target``.

    Ghosts never reverse unless no other cell is available (or
    ``allow_reverse`` is set for house/eyes navigation). Frightened
    ghosts pick uniformly at random among the allowed cells. Only
    house/eyes navigation may pass through the ghost-house door;
    hunting ghosts treat it as a wall.
    """
    candidates = neighbors(maze, position, for_ghost=through_door)
    if not candidates:
        return None
    forward = [item for item in candidates if item[0] is not direction.opposite]
    pool = candidates if allow_reverse else (forward or candidates)
    if frightened and rng is not None:
        return rng.choice(pool)

    def distance(item: tuple[Direction, Position]) -> int:
        cell = item[1]
        return abs(cell.x - target.x) + abs(cell.y - target.y)

    return min(pool, key=distance)


def shortest_step(
    maze: Maze,
    position: Position,
    target: Position,
) -> tuple[Direction, Position] | None:
    """Return the first step of a BFS shortest path through the maze.

    Used for ghost-house and eyes navigation, where greedy Manhattan
    choices can circle forever behind walls. The ghost-house door is
    passable for this navigation.
    """
    if position == target:
        return None
    visited: dict[Position, tuple[Direction, Position] | None] = {position: None}
    queue: deque[Position] = deque([position])
    while queue:
        current = queue.popleft()
        for direction, candidate in neighbors(maze, current, for_ghost=True):
            if candidate in visited:
                continue
            first_step = (direction, candidate) if current == position else visited[current]
            visited[candidate] = first_step
            if candidate == target:
                return first_step
            queue.append(candidate)
    return None


def random_free_cell(
    maze: Maze,
    occupied: set[Position],
    rng: random.Random,
) -> Position | None:
    """Choose a random hero-passable cell that is not occupied."""
    free = [
        Position(x, y)
        for y in range(maze.height)
        for x in range(maze.width)
        if Position(x, y) not in occupied
        and Position(x, y) not in maze.walls
        and Position(x, y) != maze.door
    ]
    # Only cells the hero can actually reach (excludes the ghost house).
    reachable = _hero_reachable(maze)
    free = [cell for cell in free if cell in reachable]
    if not free:
        return None
    return rng.choice(free)


def _hero_reachable(maze: Maze) -> set[Position]:
    """Return every cell the hero can reach from spawn (tunnel-aware)."""
    start = maze.hero_spawn
    seen = {start}
    queue: deque[Position] = deque([start])
    while queue:
        position = queue.popleft()
        for _, candidate in neighbors(maze, position, for_ghost=False):
            if candidate not in seen:
                seen.add(candidate)
                queue.append(candidate)
    return seen
