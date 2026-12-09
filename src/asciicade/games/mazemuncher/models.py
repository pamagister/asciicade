"""Data structures for the Maze Muncher game engine."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

from asciicade.core.input import Direction

POINTS_PER_DOT = 10
POINTS_PER_POWER_PELLET = 50
POINTS_PER_FRUIT = 500
GHOST_CHAIN_POINTS = (200, 400, 800, 1600)
EXTRA_LIFE_AT = 10000


@dataclass(frozen=True, slots=True, order=True)
class Position:
    """A cell coordinate in the maze."""

    x: int
    y: int

    def step(self, direction: Direction) -> Position:
        """Return the adjacent position in a direction."""
        delta_x, delta_y = direction.delta
        return Position(self.x + delta_x, self.y + delta_y)

    def offset(self, direction: Direction, amount: int) -> Position:
        """Return the position ``amount`` cells away in a direction."""
        delta_x, delta_y = direction.delta
        return Position(self.x + delta_x * amount, self.y + delta_y * amount)


class GhostKind(StrEnum):
    """One of the four ghosts, each with its own targeting personality."""

    BLINKY = "blinky"
    PINKY = "pinky"
    INKY = "inky"
    CLYDE = "clyde"


class GhostState(StrEnum):
    """Lifecycle state of a ghost."""

    WAITING = "waiting"
    LEAVING = "leaving"
    ACTIVE = "active"
    EYES = "eyes"
    ENTERING = "entering"


class CapsuleKind(StrEnum):
    """Effect granted by a roulette capsule, revealed on pickup."""

    SHIELD = "shield"
    FREEZE = "freeze"
    DOUBLE = "double"


CAPSULE_CYCLE = (CapsuleKind.SHIELD, CapsuleKind.FREEZE, CapsuleKind.DOUBLE)

CAPSULE_EVENT_TEXT = {
    CapsuleKind.SHIELD: "Shield up! One hit absorbed.",
    CapsuleKind.FREEZE: "Ghosts frozen!",
    CapsuleKind.DOUBLE: "Double points!",
}


@dataclass(frozen=True, slots=True)
class Maze:
    """A parsed and validated maze layout."""

    width: int
    height: int
    walls: frozenset[Position]
    door: Position
    tunnel_row: int
    hero_spawn: Position
    fruit_spawn: Position
    ghost_spawns: tuple[Position, ...]
    exit_cell: Position
    dots: frozenset[Position]
    power_pellets: frozenset[Position]

    def contains(self, position: Position) -> bool:
        """Return whether a position is inside the maze bounds."""
        return 0 <= position.x < self.width and 0 <= position.y < self.height


@dataclass
class Ghost:
    """Mutable ghost state used by the engine."""

    kind: GhostKind
    position: Position
    direction: Direction
    state: GhostState = GhostState.ACTIVE
    release_tick: int = 0


@dataclass(frozen=True, slots=True)
class HeroView:
    """An immutable snapshot of the hero for rendering."""

    position: Position
    direction: Direction
    shield: bool
    invulnerable_ticks: int


@dataclass(frozen=True, slots=True)
class GhostView:
    """An immutable snapshot of one ghost for rendering."""

    kind: GhostKind
    position: Position
    direction: Direction
    state: GhostState


@dataclass(frozen=True, slots=True)
class CapsuleView:
    """An immutable snapshot of a roulette capsule for rendering."""

    position: Position
    kind: CapsuleKind
    expires_tick: int


@dataclass(frozen=True, slots=True)
class MazeSnapshot:
    """An immutable snapshot of the complete game state."""

    width: int
    height: int
    walls: frozenset[Position]
    door: Position
    tunnel_row: int
    hero: HeroView
    ghosts: tuple[GhostView, ...]
    dots: frozenset[Position]
    power_pellets: frozenset[Position]
    capsule: CapsuleView | None
    fruit_position: Position | None
    score: int
    lives: int
    level: int
    tick_count: int
    scatter_mode: bool
    frightened_ticks: int
    freeze_ticks: int
    double_ticks: int
    death_pause_ticks: int
    last_event: str
    finished: bool


@dataclass(frozen=True, slots=True)
class MazeConfig:
    """Configuration for the Maze Muncher engine."""

    tick_rate: float = 8.0
    frightened_ticks: int = 60
    lives: int = 3
    maze_rows: tuple[str, ...] | None = None

    def __post_init__(self) -> None:
        """Validate the configuration."""
        if self.tick_rate <= 0:
            raise ValueError("Tick rate must be positive.")
        if self.frightened_ticks <= 0:
            raise ValueError("Frightened duration must be positive.")
        if self.lives <= 0:
            raise ValueError("Lives must be positive.")
