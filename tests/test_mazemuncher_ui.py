"""Tests for the Maze Muncher screen and preview rendering."""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import cast

from rich.console import Console
from textual.widgets import Static

from asciicade.core.game import GameMode
from asciicade.core.player import GuestPlayer
from asciicade.games import build_default_registry
from asciicade.persistence import (
    Database,
    PlayerRepository,
    ResultRepository,
    SettingsRepository,
)
from asciicade.ui.app import AsciicadeApp
from asciicade.ui.context import AppContext
from asciicade.ui.preview import render_game_preview
from asciicade.ui.screens.game_screen_factory import create_game_screen
from asciicade.ui.screens.mazemuncher_game import MazeMuncherGameScreen


def _mazemuncher_registration():
    """Return the Maze Muncher registration from the default registry."""
    return build_default_registry().get("mazemuncher")


def test_preview_renders_maze_hud_and_hero() -> None:
    preview = render_game_preview(_mazemuncher_registration())

    assert preview is not None
    assert "MAZE MUNCHER — SINGLE-PLAYER" in preview
    assert "Guest 1" in preview
    assert "Lives:" in preview
    assert "Level: 1" in preview
    assert "██" in preview  # maze walls / ghost bodies
    # Board rows are 21 cells x 2 characters wide.
    board_lines = [line for line in preview.splitlines() if "█" in line]
    assert board_lines
    assert all(len(line) == 42 for line in board_lines[:3])


def test_hero_mouth_animates_between_frames() -> None:
    registration = _mazemuncher_registration()

    open_preview = render_game_preview(registration, ticks=1)
    closed_preview = render_game_preview(registration, ticks=2)

    assert open_preview is not None and closed_preview is not None
    # Tick 1 is an open-mouth frame facing right; tick 2 is closed.
    assert "◗◖" in open_preview
    assert "●●" in closed_preview


def test_all_rendered_styles_are_valid_rich_styles() -> None:
    """Regression test: every span style must parse when Textual converts
    the rendered Text (the headless preview's ``plain`` output hides
    invalid styles such as the former ``bold orange`` for Clyde)."""
    registration = _mazemuncher_registration()
    game = registration.factory()
    game.start(GameMode.SINGLE_PLAYER, (GuestPlayer(1),))
    for _ in range(8):
        game.tick()
    screen = create_game_screen(
        cast(AppContext, object()),
        registration,
        GameMode.SINGLE_PLAYER,
        (GuestPlayer(1),),
    )
    screen._game = game  # type: ignore[attr-defined]
    screen._paused = False  # type: ignore[attr-defined]

    rendered = screen.render_arena()
    console = Console()
    for span in rendered.spans:
        # Raises MissingStyle for invalid color names.
        console.get_style(str(span.style))


def test_screen_mounts_in_textual_app(tmp_path: Path) -> None:
    """The real app must mount the screen (Static.update converts styles)."""

    async def scenario() -> None:
        database = Database(tmp_path / "ui.db")
        database.initialize()
        app = AsciicadeApp(
            database=database,
            players=PlayerRepository(database),
            results=ResultRepository(database),
            settings=SettingsRepository(database),
        )
        async with app.run_test(size=(100, 40)) as pilot:
            await pilot.pause()
            registration = app.context.registry.get("mazemuncher")
            app.push_screen(
                MazeMuncherGameScreen(
                    app.context,
                    registration,
                    GameMode.SINGLE_PLAYER,
                    (GuestPlayer(1),),
                )
            )
            await pilot.pause()
            assert isinstance(app.screen, MazeMuncherGameScreen)
            assert app.screen.query_one("#arena", Static) is not None
            assert app.screen._game is not None

    asyncio.run(scenario())


def test_preview_is_deterministic() -> None:
    registration = _mazemuncher_registration()

    assert render_game_preview(registration) == render_game_preview(registration)
