"""Maze Muncher game registration and metadata."""

from __future__ import annotations

from asciicade.core.game import GameMetadata, GameMode
from asciicade.core.options import ChoiceOptionDefinition, GameOptionRegistry
from asciicade.games.mazemuncher.docs import DOCS
from asciicade.games.mazemuncher.engine import MazeMuncherEngine

MAZE_MUNCHER_OPTIONS = GameOptionRegistry(
    definitions=(
        ChoiceOptionDefinition(
            key="difficulty",
            label="Difficulty",
            values=("Easy", "Medium", "Hard"),
            default="Medium",
        ),
    )
)


class MazeMuncherGame(MazeMuncherEngine):
    """Maze Muncher as a registered :class:`~asciicade.core.game.Game`."""

    metadata = GameMetadata(
        identifier="mazemuncher",
        name="Maze Muncher",
        modes=(GameMode.SINGLE_PLAYER,),
        options=MAZE_MUNCHER_OPTIONS,
        docs=DOCS,
    )
