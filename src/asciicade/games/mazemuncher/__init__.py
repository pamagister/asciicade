"""Maze Muncher game package."""

from __future__ import annotations

from asciicade.games.mazemuncher.engine import MazeMuncherEngine
from asciicade.games.mazemuncher.game import MazeMuncherGame
from asciicade.games.mazemuncher.models import (
    CapsuleKind,
    GhostKind,
    GhostState,
    MazeConfig,
    MazeSnapshot,
    Position,
)
from asciicade.games.mazemuncher.rules import MAZE_ROWS, chase_target, parse_maze

__all__ = [
    "MAZE_ROWS",
    "CapsuleKind",
    "GhostKind",
    "GhostState",
    "MazeConfig",
    "MazeMuncherEngine",
    "MazeMuncherGame",
    "MazeSnapshot",
    "Position",
    "chase_target",
    "parse_maze",
]
