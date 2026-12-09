"""Tests for the Maze Muncher screen and preview rendering."""

from __future__ import annotations

from asciicade.games import build_default_registry
from asciicade.ui.preview import render_game_preview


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


def test_preview_is_deterministic() -> None:
    registration = _mazemuncher_registration()

    assert render_game_preview(registration) == render_game_preview(registration)
