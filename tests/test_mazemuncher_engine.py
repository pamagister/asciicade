"""Tests for the deterministic Maze Muncher engine."""

from __future__ import annotations

import random

import pytest

from asciicade.core.game import GameMode
from asciicade.core.input import Direction, InputAction, InputEvent
from asciicade.core.options import GameOptions
from asciicade.core.player import GuestPlayer
from asciicade.games.mazemuncher import (
    CapsuleKind,
    GhostKind,
    GhostState,
    MazeConfig,
    MazeMuncherGame,
    Position,
    chase_target,
    parse_maze,
)
from asciicade.games.mazemuncher.engine import MazeMuncherGameOptions


def make_engine(
    *,
    seed: int = 1234,
    config: MazeConfig | None = None,
    options: GameOptions | None = None,
) -> MazeMuncherGame:
    """Create a started engine for tests."""
    engine = MazeMuncherGame(config or MazeConfig(), random.Random(seed))
    engine.start(GameMode.SINGLE_PLAYER, (GuestPlayer(1),), options=options)
    return engine


def place_hero(
    engine: MazeMuncherGame,
    position: Position,
    direction: Direction = Direction.RIGHT,
    desired: Direction | None = None,
) -> None:
    """Place the hero for a collision/movement scenario."""
    engine._hero_position = position
    engine._hero_direction = direction
    engine._desired_direction = desired or direction


def place_ghost(
    engine: MazeMuncherGame,
    kind: GhostKind,
    position: Position,
    *,
    direction: Direction = Direction.LEFT,
    state: GhostState = GhostState.ACTIVE,
) -> None:
    """Place one ghost for a scenario."""
    ghost = next(item for item in engine._ghosts if item.kind is kind)
    ghost.position = position
    ghost.direction = direction
    ghost.state = state
    ghost.release_tick = 0


def ghost_of(engine: MazeMuncherGame, kind: GhostKind):
    """Return the mutable ghost of a kind."""
    return next(item for item in engine._ghosts if item.kind is kind)


def freeze_ghosts(engine: MazeMuncherGame, ticks: int = 999) -> None:
    """Freeze active ghosts so hero scenarios are deterministic."""
    engine._freeze_ticks = ticks


# -- maze parsing ----------------------------------------------------------


def test_default_maze_is_valid_and_symmetric() -> None:
    maze = parse_maze()

    assert (maze.width, maze.height) == (21, 21)
    assert maze.door == Position(10, 9)
    assert maze.tunnel_row == 10
    assert len(maze.power_pellets) == 4
    assert len(maze.dots) > 200
    assert maze.hero_spawn == Position(10, 12)
    assert maze.hero_spawn not in maze.dots


def test_parse_maze_rejects_ragged_rows() -> None:
    with pytest.raises(ValueError, match="same width"):
        parse_maze(("#####", "###"))


def test_parse_maze_rejects_missing_door() -> None:
    rows = tuple("#########" if i in (0, 8) else "#.......#" for i in range(9))
    with pytest.raises(ValueError, match="exactly one"):
        parse_maze(rows)


# -- initial state and hero movement ---------------------------------------


def test_initial_snapshot() -> None:
    engine = make_engine()
    snapshot = engine.snapshot

    assert snapshot.hero.position == Position(10, 12)
    assert snapshot.hero.direction is Direction.RIGHT
    assert snapshot.lives == 3
    assert snapshot.level == 1
    assert snapshot.score == 0
    kinds = {ghost.kind: ghost.state for ghost in snapshot.ghosts}
    assert kinds[GhostKind.BLINKY] is GhostState.ACTIVE
    assert kinds[GhostKind.PINKY] is GhostState.LEAVING
    assert kinds[GhostKind.INKY] is GhostState.WAITING
    assert kinds[GhostKind.CLYDE] is GhostState.WAITING
    assert not engine.is_finished


def test_hero_moves_and_eats_dot() -> None:
    engine = make_engine()

    engine.tick()

    snapshot = engine.snapshot
    assert snapshot.hero.position == Position(11, 12)
    assert snapshot.score == 10
    assert Position(11, 12) not in snapshot.dots


def test_buffered_turn_and_wall_block() -> None:
    engine = make_engine()
    # Above the hero spawn is the ghost-house bottom wall: a buffered UP
    # cannot move, so the hero keeps going right.
    engine.handle_input(InputEvent(InputAction.UP, 1))
    engine.tick()
    assert engine.snapshot.hero.position == Position(11, 12)

    # At a real intersection the buffered turn applies.
    place_hero(engine, Position(10, 3), Direction.RIGHT, Direction.UP)
    engine.tick()
    assert engine.snapshot.hero.position == Position(10, 2)
    assert engine.snapshot.hero.direction is Direction.UP


def test_hero_wraps_through_tunnel() -> None:
    engine = make_engine()
    place_hero(engine, Position(0, 10), Direction.LEFT)

    engine.tick()

    assert engine.snapshot.hero.position == Position(20, 10)


def test_clear_pending_discards_buffered_direction() -> None:
    engine = make_engine()
    engine.handle_input(InputEvent(InputAction.UP, 1))
    engine.clear_pending()
    engine.tick()
    assert engine.snapshot.hero.position == Position(11, 12)


# -- ghost personalities ----------------------------------------------------


def test_chase_targets_match_classic_personalities() -> None:
    maze = parse_maze()
    hero = Position(10, 10)
    blinky_pos = Position(4, 10)

    blinky = chase_target(
        GhostKind.BLINKY,
        ghost_position=Position(0, 0),
        hero_position=hero,
        hero_direction=Direction.RIGHT,
        blinky_position=blinky_pos,
        maze=maze,
    )
    assert blinky == hero

    pinky = chase_target(
        GhostKind.PINKY,
        ghost_position=Position(0, 0),
        hero_position=hero,
        hero_direction=Direction.RIGHT,
        blinky_position=blinky_pos,
        maze=maze,
    )
    assert pinky == Position(14, 10)

    # Facing up triggers the arcade overflow quirk (also four tiles left).
    pinky_up = chase_target(
        GhostKind.PINKY,
        ghost_position=Position(0, 0),
        hero_position=hero,
        hero_direction=Direction.UP,
        blinky_position=blinky_pos,
        maze=maze,
    )
    assert pinky_up == Position(6, 6)

    inky = chase_target(
        GhostKind.INKY,
        ghost_position=Position(0, 0),
        hero_position=hero,
        hero_direction=Direction.RIGHT,
        blinky_position=blinky_pos,
        maze=maze,
    )
    # Pivot is (12,10); doubled vector from Blinky (4,10) lands on (20,10).
    assert inky == Position(20, 10)


def test_clyde_retreats_when_close_and_chases_when_far() -> None:
    maze = parse_maze()
    hero = Position(10, 10)
    far = chase_target(
        GhostKind.CLYDE,
        ghost_position=Position(10, 1),
        hero_position=hero,
        hero_direction=Direction.RIGHT,
        blinky_position=Position(0, 0),
        maze=maze,
    )
    near = chase_target(
        GhostKind.CLYDE,
        ghost_position=Position(10, 9),
        hero_position=hero,
        hero_direction=Direction.RIGHT,
        blinky_position=Position(0, 0),
        maze=maze,
    )
    assert far == hero
    assert near == Position(1, maze.height - 2)


def test_ghost_house_releases_staggered_ghosts() -> None:
    engine = make_engine(seed=5)
    released = {}
    place_hero(engine, Position(19, 12), Direction.RIGHT)
    for _ in range(150):
        freeze_ghosts(engine)
        engine.tick()
        place_hero(engine, Position(19, 12), Direction.RIGHT)
        for ghost in engine.snapshot.ghosts:
            if ghost.state is GhostState.ACTIVE:
                released[ghost.kind] = GhostState.ACTIVE
    assert released[GhostKind.PINKY] is GhostState.ACTIVE
    assert released[GhostKind.INKY] is GhostState.ACTIVE
    assert released[GhostKind.CLYDE] is GhostState.ACTIVE


def test_scatter_chase_switch_reverses_ghosts() -> None:
    engine = make_engine()
    blinky = ghost_of(engine, GhostKind.BLINKY)
    blinky.position = Position(5, 3)
    blinky.direction = Direction.RIGHT
    engine._phase_ticks = 1

    engine.tick()

    assert engine.snapshot.scatter_mode is False
    # Blinky moved right this tick, then the mode switch reversed him.
    assert blinky.direction is Direction.LEFT


# -- frightened mode ---------------------------------------------------------


def _eat_power_pellet(engine: MazeMuncherGame) -> None:
    """Place the hero so the next tick eats the (1,1) power pellet."""
    place_hero(engine, Position(2, 1), Direction.LEFT)
    engine.tick()


def test_power_pellet_frightens_and_reverses_ghosts() -> None:
    engine = make_engine()
    blinky_before = ghost_of(engine, GhostKind.BLINKY).direction
    _eat_power_pellet(engine)

    assert engine.snapshot.score == 50
    assert engine.snapshot.frightened_ticks > 0
    assert ghost_of(engine, GhostKind.BLINKY).direction is blinky_before.opposite


def test_frightened_chain_scores_double_each_time() -> None:
    engine = make_engine()
    _eat_power_pellet(engine)
    base = engine.snapshot.score

    for kind, expected in (
        (GhostKind.BLINKY, 200),
        (GhostKind.PINKY, 400),
    ):
        hero_x = engine.snapshot.hero.position.x
        direction = Direction.RIGHT if hero_x < 10 else Direction.LEFT
        delta = direction.delta
        target = Position(hero_x + delta[0], engine.snapshot.hero.position.y + delta[1])
        place_ghost(engine, kind, target, direction=direction)
        engine._dots.discard(target)
        place_hero(
            engine,
            engine.snapshot.hero.position,
            direction,
            direction,
        )
        freeze_ghosts(engine)
        before = engine.snapshot.score
        engine.tick()
        assert engine.snapshot.score - before == expected
        assert ghost_of(engine, kind).state is GhostState.EYES
    assert engine.snapshot.score >= base + 600


def test_eaten_ghost_returns_as_eyes_and_revives() -> None:
    engine = make_engine()
    _eat_power_pellet(engine)
    place_ghost(engine, GhostKind.BLINKY, Position(2, 1), direction=Direction.RIGHT)
    place_hero(engine, Position(1, 1), Direction.RIGHT)
    freeze_ghosts(engine)
    engine.tick()
    assert ghost_of(engine, GhostKind.BLINKY).state is GhostState.EYES

    place_hero(engine, Position(19, 12), Direction.RIGHT)
    for _ in range(120):
        freeze_ghosts(engine)
        engine.tick()
        if ghost_of(engine, GhostKind.BLINKY).state is GhostState.ACTIVE:
            break
    assert ghost_of(engine, GhostKind.BLINKY).state is GhostState.ACTIVE


# -- death, shield, levels, fruit --------------------------------------------


def test_lethal_contact_costs_life_and_resets_positions() -> None:
    engine = make_engine()
    place_ghost(engine, GhostKind.BLINKY, Position(11, 12), direction=Direction.RIGHT)
    place_hero(engine, Position(10, 12), Direction.RIGHT)
    freeze_ghosts(engine)

    engine.tick()

    assert engine.snapshot.lives == 2
    assert engine.snapshot.death_pause_ticks > 0
    for _ in range(12):
        engine.tick()
    assert engine.snapshot.hero.position == engine.maze.hero_spawn
    assert engine.snapshot.lives == 2
    assert not engine.is_finished


def test_last_life_ends_game_with_result() -> None:
    engine = make_engine()
    engine._lives = 1
    place_ghost(engine, GhostKind.BLINKY, Position(11, 12), direction=Direction.RIGHT)
    place_hero(engine, Position(10, 12), Direction.RIGHT)
    freeze_ghosts(engine)
    engine.tick()
    for _ in range(12):
        engine.tick()

    assert engine.is_finished
    result = engine.result
    assert result is not None
    assert result.game_id == "mazemuncher"
    assert result.scores == {"Guest 1": engine.snapshot.score}
    assert result.winner_name is None


def test_clearing_all_dots_advances_level() -> None:
    engine = make_engine()
    engine._dots = {Position(11, 12)}
    engine._powers = set()
    place_hero(engine, Position(10, 12), Direction.RIGHT)

    engine.tick()

    snapshot = engine.snapshot
    assert snapshot.level == 2
    assert len(snapshot.dots) > 200
    assert snapshot.hero.position == engine.maze.hero_spawn


def test_fruit_spawns_at_threshold() -> None:
    engine = make_engine()
    engine._dots_eaten = 69
    place_hero(engine, Position(10, 12), Direction.RIGHT)

    engine.tick()

    assert engine.snapshot.fruit_position == engine.maze.fruit_spawn


def test_extra_life_at_ten_thousand_points() -> None:
    engine = make_engine()
    engine._score = 9990
    place_hero(engine, Position(10, 12), Direction.RIGHT)

    engine.tick()

    assert engine.snapshot.score == 10000
    assert engine.snapshot.lives == 4


# -- roulette capsules --------------------------------------------------------


def _spawn_capsule_by_eating(engine: MazeMuncherGame) -> CapsuleKind:
    """Force the next capsule spawn by eating a dot at the threshold."""
    engine._dots_eaten = engine._next_capsule_at - 1
    place_hero(engine, Position(10, 12), Direction.RIGHT)
    engine._dots.add(Position(11, 12))
    engine.tick()
    capsule = engine.snapshot.capsule
    assert capsule is not None
    return capsule.kind


def _pick_up_capsule(engine: MazeMuncherGame) -> None:
    """Place the hero next to the capsule and step onto it."""
    capsule = engine.snapshot.capsule
    assert capsule is not None
    place_hero(engine, Position(capsule.position.x - 1, capsule.position.y), Direction.RIGHT)
    freeze_ghosts(engine)
    engine.tick()


def test_capsule_cycle_shield_freeze_double() -> None:
    engine = make_engine(seed=3)

    assert _spawn_capsule_by_eating(engine) is CapsuleKind.SHIELD
    _pick_up_capsule(engine)
    assert engine.snapshot.hero.shield is True
    assert "Shield" in engine.snapshot.last_event

    assert _spawn_capsule_by_eating(engine) is CapsuleKind.FREEZE
    _pick_up_capsule(engine)
    assert engine.snapshot.freeze_ticks > 0
    assert "frozen" in engine.snapshot.last_event

    assert _spawn_capsule_by_eating(engine) is CapsuleKind.DOUBLE
    _pick_up_capsule(engine)
    assert engine.snapshot.double_ticks > 0
    assert "Double" in engine.snapshot.last_event


def test_shield_absorbs_one_hit_then_grants_invulnerability() -> None:
    engine = make_engine()
    engine._shield = True
    place_ghost(engine, GhostKind.BLINKY, Position(11, 12), direction=Direction.RIGHT)
    place_hero(engine, Position(10, 12), Direction.RIGHT)
    freeze_ghosts(engine)

    engine.tick()

    snapshot = engine.snapshot
    assert snapshot.lives == 3
    assert snapshot.hero.shield is False
    assert snapshot.hero.invulnerable_ticks > 0
    assert ghost_of(engine, GhostKind.BLINKY).state is GhostState.EYES


def test_double_points_doubles_dot_score() -> None:
    engine = make_engine()
    engine._double_ticks = 50
    place_hero(engine, Position(10, 12), Direction.RIGHT)

    engine.tick()

    assert engine.snapshot.score == 20


def test_freeze_halts_active_ghost() -> None:
    engine = make_engine()
    _spawn_capsule_by_eating(engine)
    # Advance the cycle to FREEZE by consuming the shield capsule off-board.
    assert engine.snapshot.capsule is not None
    _pick_up_capsule(engine)  # shield
    _spawn_capsule_by_eating(engine)
    capsule = engine.snapshot.capsule
    assert capsule is not None and capsule.kind is CapsuleKind.FREEZE

    place_ghost(engine, GhostKind.BLINKY, Position(5, 3), direction=Direction.RIGHT)
    _pick_up_capsule(engine)

    assert ghost_of(engine, GhostKind.BLINKY).position == Position(5, 3)


def test_capsule_expires_without_pickup() -> None:
    engine = make_engine(seed=11)
    _spawn_capsule_by_eating(engine)
    capsule = engine.snapshot.capsule
    assert capsule is not None

    place_hero(engine, Position(19, 12), Direction.RIGHT)
    for _ in range(130):
        freeze_ghosts(engine)
        engine.tick()
        if engine.snapshot.capsule is None:
            break
    assert engine.snapshot.capsule is None


# -- modes and options ---------------------------------------------------------


def test_multiplayer_mode_is_rejected() -> None:
    engine = MazeMuncherGame(MazeConfig(), random.Random(1))
    with pytest.raises(ValueError, match="Unsupported"):
        engine.start(
            GameMode.MULTIPLAYER,
            (GuestPlayer(1), GuestPlayer(2)),
        )


def test_difficulty_option_changes_tick_rate() -> None:
    engine = make_engine(options=GameOptions((("difficulty", "Hard"),)))
    assert engine.tick_rate == 11.0

    engine = make_engine(options=GameOptions((("difficulty", "Easy"),)))
    assert engine.tick_rate == 6.0


def test_default_options_match_medium() -> None:
    options = MazeMuncherGameOptions.defaults()
    assert options.value_for("difficulty") == "Medium"
