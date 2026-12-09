"""Tests for the built-in game registry."""

from __future__ import annotations

from asciicade.core.game import GameMode
from asciicade.games import build_default_registry
from asciicade.games.blockfall import BlockfallGame
from asciicade.games.mazemuncher import MazeMuncherGame
from asciicade.games.pong import PongGame
from asciicade.games.snake import SnakeGame


def test_default_registry_contains_blockfall() -> None:
    registry = build_default_registry()

    registration = registry.get("blockfall")

    assert registration.metadata.name == "Blockfall"
    assert registration.modes == (
        GameMode.SINGLE_PLAYER,
        GameMode.MULTIPLAYER,
    )


def test_default_registry_contains_snake() -> None:
    registry = build_default_registry()

    registration = registry.get("snake")

    assert registration.metadata.name == "Snake"
    assert registration.modes == (
        GameMode.SINGLE_PLAYER,
        GameMode.MULTIPLAYER,
    )


def test_default_registry_contains_pong() -> None:
    registry = build_default_registry()

    registration = registry.get("pong")

    assert registration.metadata.name == "Pong"
    assert registration.modes == (
        GameMode.SINGLE_PLAYER,
        GameMode.MULTIPLAYER,
    )


def test_registered_factory_creates_blockfall_game() -> None:
    registry = build_default_registry()

    game = registry.get("blockfall").factory()

    assert isinstance(game, BlockfallGame)
    assert game.metadata.identifier == "blockfall"
    assert not game.is_finished


def test_registered_factory_creates_snake_game() -> None:
    registry = build_default_registry()

    game = registry.get("snake").factory()

    assert isinstance(game, SnakeGame)
    assert game.metadata.identifier == "snake"
    assert not game.is_finished


def test_default_registry_contains_mazemuncher_single_player_only() -> None:
    registry = build_default_registry()

    registration = registry.get("mazemuncher")

    assert registration.metadata.name == "Maze Muncher"
    assert registration.modes == (GameMode.SINGLE_PLAYER,)


def test_registered_factory_creates_mazemuncher_game() -> None:
    registry = build_default_registry()

    game = registry.get("mazemuncher").factory()

    assert isinstance(game, MazeMuncherGame)
    assert game.metadata.identifier == "mazemuncher"
    assert not game.is_finished


def test_registered_factory_creates_pong_game() -> None:
    registry = build_default_registry()

    game = registry.get("pong").factory()

    assert isinstance(game, PongGame)
    assert game.metadata.identifier == "pong"
    assert not game.is_finished


def test_default_registry_contains_all_builtin_games() -> None:
    registry = build_default_registry()

    assert len(registry) == 4
    assert registry.identifiers() == ("blockfall", "mazemuncher", "pong", "snake")


def test_builtin_games_expose_the_tick_contract() -> None:
    registry = build_default_registry()

    for registration in registry.all():
        game = registration.factory()

        assert game.tick_rate > 0
        game.clear_pending()
        assert not game.is_finished
