"""Deterministic Maze Muncher game engine."""

from __future__ import annotations

import random
from collections.abc import Sequence
from dataclasses import dataclass

from asciicade.core.game import GameMode
from asciicade.core.input import Direction, InputEvent, direction_for_action
from asciicade.core.options import GameOptions
from asciicade.core.player import Player
from asciicade.core.results import (
    GameResult,
    MatchOutcome,
    make_game_result,
    make_player_result,
)
from asciicade.games.mazemuncher.models import (
    CAPSULE_CYCLE,
    CAPSULE_EVENT_TEXT,
    EXTRA_LIFE_AT,
    GHOST_CHAIN_POINTS,
    POINTS_PER_DOT,
    POINTS_PER_FRUIT,
    POINTS_PER_POWER_PELLET,
    CapsuleKind,
    CapsuleView,
    Ghost,
    GhostKind,
    GhostState,
    GhostView,
    HeroView,
    Maze,
    MazeConfig,
    MazeSnapshot,
    Position,
)
from asciicade.games.mazemuncher.rules import (
    MAZE_ROWS,
    MODE_SCHEDULE,
    chase_target,
    choose_ghost_step,
    is_passable,
    parse_maze,
    random_free_cell,
    scatter_target,
    shortest_step,
    wrap_position,
)

_DIFFICULTY_SETTINGS = {
    "Easy": (6.0, 75),
    "Medium": (8.0, 60),
    "Hard": (11.0, 45),
}
_DEFAULT_DIFFICULTY = "Medium"

_PROTECTION_TICKS = 30
_FREEZE_TICKS = 40
_DOUBLE_TICKS = 150
_CAPSULE_TTL_TICKS = 120
_FRUIT_TTL_TICKS = 90
_DEATH_PAUSE_TICKS = 12
_FIRST_CAPSULE_AT = 30
_CAPSULE_INTERVAL = 60
_FRUIT_AT = (70, 170)
_GHOST_KINDS = (GhostKind.BLINKY, GhostKind.PINKY, GhostKind.INKY, GhostKind.CLYDE)
# Ticks after (re)spawn before house ghosts start leaving.
_RELEASE_DELAYS = {
    GhostKind.PINKY: 0,
    GhostKind.INKY: 40,
    GhostKind.CLYDE: 100,
}


@dataclass
class _Capsule:
    """Mutable roulette capsule state."""

    position: Position
    kind: CapsuleKind
    expires_tick: int


class MazeMuncherEngine:
    """A UI-independent, deterministic Maze Muncher engine."""

    def __init__(
        self,
        config: MazeConfig | None = None,
        rng: random.Random | None = None,
    ) -> None:
        """Create an engine."""
        self.config = config or MazeConfig()
        self._rng = rng or random.Random()
        self._maze: Maze = parse_maze(self.config.maze_rows or MAZE_ROWS)
        self._players: tuple[Player, ...] = ()
        self._mode = GameMode.SINGLE_PLAYER
        self._hero_position = self._maze.hero_spawn
        self._hero_direction = Direction.RIGHT
        self._desired_direction = Direction.RIGHT
        self._ghosts: list[Ghost] = []
        self._dots: set[Position] = set(self._maze.dots)
        self._powers: set[Position] = set(self._maze.power_pellets)
        self._capsule: _Capsule | None = None
        self._capsule_spawns = 0
        self._next_capsule_at = _FIRST_CAPSULE_AT
        self._fruit_position: Position | None = None
        self._fruit_expires_tick = 0
        self._fruit_spawned = 0
        self._dots_eaten = 0
        self._score = 0
        self._lives = self.config.lives
        self._level = 1
        self._next_extra_life_at = EXTRA_LIFE_AT
        self._tick_count = 0
        self._frightened_ticks = 0
        self._ghost_chain = 0
        self._freeze_ticks = 0
        self._double_ticks = 0
        self._invulnerable_ticks = 0
        self._shield = False
        self._death_pause_ticks = 0
        self._phase_index = 0
        self._phase_ticks = MODE_SCHEDULE[0][1]
        self._event_text = ""
        self._event_expires_tick = 0
        self._finished = False

    @property
    def maze(self) -> Maze:
        """Return the parsed maze."""
        return self._maze

    @property
    def tick_rate(self) -> float:
        """Return the number of simulation ticks per second."""
        return self.config.tick_rate

    @property
    def is_finished(self) -> bool:
        """Return whether the current session has ended."""
        return self._finished

    @property
    def snapshot(self) -> MazeSnapshot:
        """Return an immutable snapshot suitable for rendering."""
        event = self._event_text if self._tick_count < self._event_expires_tick else ""
        return MazeSnapshot(
            width=self._maze.width,
            height=self._maze.height,
            walls=self._maze.walls,
            door=self._maze.door,
            tunnel_row=self._maze.tunnel_row,
            hero=HeroView(
                position=self._hero_position,
                direction=self._hero_direction,
                shield=self._shield,
                invulnerable_ticks=self._invulnerable_ticks,
            ),
            ghosts=tuple(
                GhostView(ghost.kind, ghost.position, ghost.direction, ghost.state)
                for ghost in self._ghosts
            ),
            dots=frozenset(self._dots),
            power_pellets=frozenset(self._powers),
            capsule=(
                CapsuleView(self._capsule.position, self._capsule.kind, self._capsule.expires_tick)
                if self._capsule is not None
                else None
            ),
            fruit_position=self._fruit_position,
            score=self._score,
            lives=self._lives,
            level=self._level,
            tick_count=self._tick_count,
            scatter_mode=MODE_SCHEDULE[self._phase_index][0],
            frightened_ticks=self._frightened_ticks,
            freeze_ticks=self._freeze_ticks,
            double_ticks=self._double_ticks,
            death_pause_ticks=self._death_pause_ticks,
            last_event=event,
            finished=self._finished,
        )

    @property
    def result(self) -> GameResult | None:
        """Return the structured result once the session has ended."""
        if not self._finished or not self._players:
            return None
        player_result = make_player_result(self._players[0], self._score, MatchOutcome.LOSS)
        return make_game_result(
            "mazemuncher",
            self._mode,
            (player_result,),
            winner_name=None,
            is_draw=False,
        )

    def start(
        self,
        mode: GameMode,
        players: Sequence[Player],
        *,
        options: GameOptions | None = None,
    ) -> None:
        """Initialize a new single-player session."""
        if mode is not GameMode.SINGLE_PLAYER:
            raise ValueError(f"Unsupported Maze Muncher mode: {mode}")
        if len(players) != 1:
            raise ValueError("Maze Muncher single-player requires 1 player.")
        resolved = options or MazeMuncherGameOptions.defaults()
        tick_rate, frightened = _DIFFICULTY_SETTINGS.get(
            resolved.value_for("difficulty"),
            _DIFFICULTY_SETTINGS[_DEFAULT_DIFFICULTY],
        )
        # Preserve explicitly configured values only when no options were
        # supplied by the caller via a custom config at construction time.
        if options is None and self.config.maze_rows is None:
            tick_rate, frightened = self.config.tick_rate, self.config.frightened_ticks
        self.config = MazeConfig(
            tick_rate=tick_rate,
            frightened_ticks=frightened,
            lives=self.config.lives,
            maze_rows=self.config.maze_rows,
        )
        self._mode = mode
        self._players = tuple(players)
        self._maze = parse_maze(self.config.maze_rows or MAZE_ROWS)
        self._score = 0
        self._lives = self.config.lives
        self._level = 1
        self._next_extra_life_at = EXTRA_LIFE_AT
        self._tick_count = 0
        self._finished = False
        self._reset_level()
        self._reset_positions()

    def handle_input(self, event: InputEvent) -> None:
        """Buffer a direction request for the hero."""
        if self._finished or event.player not in (None, 1):
            return
        direction = direction_for_action(event.action)
        if direction is not None:
            self._desired_direction = direction

    def clear_pending(self) -> None:
        """Discard the buffered direction request."""
        self._desired_direction = self._hero_direction

    def tick(self) -> None:
        """Advance the game by one deterministic tick."""
        if self._finished or not self._players:
            return
        self._tick_count += 1

        if self._death_pause_ticks > 0:
            self._death_pause_ticks -= 1
            if self._death_pause_ticks == 0:
                if self._lives <= 0:
                    self._finished = True
                else:
                    self._reset_positions()
            return

        self._expire_timed_items()
        hero_before = self._hero_position
        ghost_before = {ghost.kind: ghost.position for ghost in self._ghosts}
        self._move_hero()
        self._eat_at_hero()
        if self._dots_eaten and not self._dots and not self._powers:
            self._advance_level()
            return
        self._move_ghosts()
        self._resolve_ghost_collisions(hero_before, ghost_before)
        self._tick_timers()

    # -- movement ---------------------------------------------------------

    def _move_hero(self) -> None:
        """Move the hero in the desired (or current) direction if passable."""
        for direction in (self._desired_direction, self._hero_direction):
            candidate = wrap_position(self._maze, self._hero_position.step(direction))
            if candidate is not None and is_passable(self._maze, candidate):
                self._hero_position = candidate
                self._hero_direction = direction
                return

    def _move_ghosts(self) -> None:
        """Move every ghost according to its state and personality."""
        blinky_position = self._ghost(GhostKind.BLINKY).position
        for ghost in self._ghosts:
            if ghost.state is GhostState.WAITING:
                if self._tick_count >= ghost.release_tick:
                    ghost.state = GhostState.LEAVING
                else:
                    continue
            if ghost.state is GhostState.LEAVING:
                self._move_ghost_toward(ghost, self._leaving_target(ghost))
                if ghost.position == self._maze.exit_cell:
                    ghost.state = GhostState.ACTIVE
                continue
            if ghost.state is GhostState.EYES:
                self._move_ghost_toward(ghost, self._maze.door)
                if ghost.position == self._maze.door:
                    ghost.state = GhostState.ENTERING
                continue
            if ghost.state is GhostState.ENTERING:
                target = self._house_cell(ghost.kind)
                self._move_ghost_toward(ghost, target)
                if ghost.position == target:
                    ghost.state = GhostState.LEAVING
                continue
            # ACTIVE ghosts.
            if self._freeze_ticks > 0:
                continue
            if ghost.position.y == self._maze.tunnel_row and self._tick_count % 2 == 1:
                continue
            frightened = self._frightened_ticks > 0
            if frightened and self._tick_count % 2 == 1:
                continue
            if frightened:
                target = self._hero_position
            elif MODE_SCHEDULE[self._phase_index][0]:
                target = scatter_target(ghost.kind, self._maze)
            else:
                target = chase_target(
                    ghost.kind,
                    ghost_position=ghost.position,
                    hero_position=self._hero_position,
                    hero_direction=self._hero_direction,
                    blinky_position=blinky_position,
                    maze=self._maze,
                )
            step = choose_ghost_step(
                self._maze,
                ghost.position,
                ghost.direction,
                target,
                rng=self._rng,
                frightened=frightened,
            )
            if step is not None:
                ghost.direction, ghost.position = step

    def _leaving_target(self, ghost: Ghost) -> Position:
        """Return the tile a ghost leaving the house is heading for."""
        if ghost.position.y <= self._maze.door.y:
            return self._maze.exit_cell
        return self._maze.door

    def _move_ghost_toward(self, ghost: Ghost, target: Position) -> None:
        """Move a house/eyes ghost one step along a shortest path."""
        step = shortest_step(self._maze, ghost.position, target)
        if step is not None:
            ghost.direction, ghost.position = step

    def _house_cell(self, kind: GhostKind) -> Position:
        """Return a ghost's revival cell inside the ghost house."""
        if kind is GhostKind.BLINKY:
            return self._maze.ghost_spawns[1]
        return self._maze.ghost_spawns[_GHOST_KINDS.index(kind)]

    # -- eating, scoring, items ------------------------------------------

    def _eat_at_hero(self) -> None:
        """Apply dot/power/fruit/capsule effects at the hero's cell."""
        position = self._hero_position
        multiplier = 2 if self._double_ticks > 0 else 1
        if position in self._dots:
            self._dots.discard(position)
            self._add_score(POINTS_PER_DOT * multiplier)
            self._dots_eaten += 1
        elif position in self._powers:
            self._powers.discard(position)
            self._add_score(POINTS_PER_POWER_PELLET * multiplier)
            self._dots_eaten += 1
            self._frightened_ticks = self._frightened_duration()
            self._ghost_chain = 0
            for ghost in self._ghosts:
                if ghost.state is GhostState.ACTIVE:
                    ghost.direction = ghost.direction.opposite
            self._set_event("Power pellet! Ghosts are frightened!")
        if self._fruit_position == position:
            self._fruit_position = None
            self._add_score(POINTS_PER_FRUIT * multiplier)
            self._set_event("Bonus fruit!")
        if self._capsule is not None and self._capsule.position == position:
            self._apply_capsule(self._capsule.kind)
            self._capsule = None
        self._maybe_spawn_bonus_items()

    def _apply_capsule(self, kind: CapsuleKind) -> None:
        """Apply a picked-up roulette capsule effect."""
        if kind is CapsuleKind.SHIELD:
            self._shield = True
        elif kind is CapsuleKind.FREEZE:
            self._freeze_ticks = _FREEZE_TICKS
        else:
            self._double_ticks = _DOUBLE_TICKS
        self._set_event(CAPSULE_EVENT_TEXT[kind])

    def _maybe_spawn_bonus_items(self) -> None:
        """Spawn fruit at its thresholds and schedule roulette capsules."""
        if (
            self._fruit_position is None
            and self._fruit_spawned < len(_FRUIT_AT)
            and self._dots_eaten >= _FRUIT_AT[self._fruit_spawned]
            and self._hero_position != self._maze.fruit_spawn
            and not (self._capsule is not None and self._capsule.position == self._maze.fruit_spawn)
        ):
            self._fruit_position = self._maze.fruit_spawn
            self._fruit_expires_tick = self._tick_count + _FRUIT_TTL_TICKS
            self._fruit_spawned += 1
        if self._capsule is None and self._dots_eaten >= self._next_capsule_at:
            occupied = set(self._powers) | {self._hero_position}
            occupied.update(ghost.position for ghost in self._ghosts)
            if self._fruit_position is not None:
                occupied.add(self._fruit_position)
            cell = random_free_cell(self._maze, occupied, self._rng)
            if cell is not None:
                kind = CAPSULE_CYCLE[self._capsule_spawns % len(CAPSULE_CYCLE)]
                self._capsule_spawns += 1
                self._capsule = _Capsule(cell, kind, self._tick_count + _CAPSULE_TTL_TICKS)
                self._next_capsule_at = self._dots_eaten + _CAPSULE_INTERVAL

    def _add_score(self, points: int) -> None:
        """Add points, granting an extra life at each 10k threshold."""
        self._score += points
        while self._score >= self._next_extra_life_at:
            self._lives += 1
            self._next_extra_life_at += EXTRA_LIFE_AT
            self._set_event("Extra life!")

    def _expire_timed_items(self) -> None:
        """Remove expired capsule/fruit items."""
        if self._capsule is not None and self._tick_count >= self._capsule.expires_tick:
            self._capsule = None
            self._next_capsule_at = self._dots_eaten + _CAPSULE_INTERVAL
        if self._fruit_position is not None and self._tick_count >= self._fruit_expires_tick:
            self._fruit_position = None

    # -- collisions --------------------------------------------------------

    def _resolve_ghost_collisions(
        self,
        hero_before: Position,
        ghost_before: dict[GhostKind, Position],
    ) -> None:
        """Resolve hero/ghost contact after movement."""
        if self._death_pause_ticks > 0:
            return
        for ghost in self._ghosts:
            if ghost.state is not GhostState.ACTIVE:
                continue
            same_cell = ghost.position == self._hero_position
            crossed = (
                ghost.position == hero_before
                and self._hero_position == ghost_before[ghost.kind]
                and hero_before != self._hero_position
            )
            if not (same_cell or crossed):
                continue
            if self._frightened_ticks > 0:
                points = GHOST_CHAIN_POINTS[min(self._ghost_chain, len(GHOST_CHAIN_POINTS) - 1)]
                self._ghost_chain += 1
                self._add_score(points)
                ghost.state = GhostState.EYES
                self._set_event(f"Ghost eaten! +{points}")
                continue
            if self._invulnerable_ticks > 0:
                continue
            if self._shield:
                self._shield = False
                self._invulnerable_ticks = _PROTECTION_TICKS
                ghost.state = GhostState.EYES
                self._set_event("Shield absorbed the hit!")
                continue
            self._die()
            return

    def _die(self) -> None:
        """Lose a life and pause before resetting positions."""
        self._lives -= 1
        self._death_pause_ticks = _DEATH_PAUSE_TICKS
        self._frightened_ticks = 0
        self._freeze_ticks = 0
        self._double_ticks = 0
        self._invulnerable_ticks = 0
        self._shield = False
        self._capsule = None
        self._fruit_position = None
        self._set_event("Caught by a ghost!")

    # -- timers, levels, resets -------------------------------------------

    def _tick_timers(self) -> None:
        """Decrement effect timers and advance the scatter/chase schedule."""
        if self._frightened_ticks > 0:
            self._frightened_ticks -= 1
        elif self._phase_ticks is not None:
            self._phase_ticks -= 1
            if self._phase_ticks <= 0 and self._phase_index < len(MODE_SCHEDULE) - 1:
                self._phase_index += 1
                self._phase_ticks = MODE_SCHEDULE[self._phase_index][1]
                for ghost in self._ghosts:
                    if ghost.state is GhostState.ACTIVE:
                        ghost.direction = ghost.direction.opposite
        if self._freeze_ticks > 0:
            self._freeze_ticks -= 1
        if self._double_ticks > 0:
            self._double_ticks -= 1
        if self._invulnerable_ticks > 0:
            self._invulnerable_ticks -= 1

    def _frightened_duration(self) -> int:
        """Return the frightened duration for the current level."""
        reduction = (self._level - 1) * 5
        return max(20, self.config.frightened_ticks - reduction)

    def _advance_level(self) -> None:
        """Advance to the next level with a fresh, harder maze."""
        self._level += 1
        self._set_event(f"Level {self._level}!")
        self._reset_level()
        self._reset_positions()

    def _reset_level(self) -> None:
        """Restore dots/pellets and clear level-scoped state."""
        self._dots = set(self._maze.dots)
        self._powers = set(self._maze.power_pellets)
        self._dots_eaten = 0
        self._fruit_spawned = 0
        self._fruit_position = None
        self._capsule = None
        self._capsule_spawns = 0
        self._next_capsule_at = _FIRST_CAPSULE_AT
        self._frightened_ticks = 0
        self._ghost_chain = 0
        self._freeze_ticks = 0
        self._double_ticks = 0
        self._phase_index = 0
        self._phase_ticks = MODE_SCHEDULE[0][1]

    def _reset_positions(self) -> None:
        """Place the hero and ghosts at their spawn cells."""
        self._hero_position = self._maze.hero_spawn
        self._hero_direction = Direction.RIGHT
        self._desired_direction = Direction.RIGHT
        self._ghosts = []
        for index, kind in enumerate(_GHOST_KINDS):
            spawn = self._maze.ghost_spawns[index]
            if kind is GhostKind.BLINKY:
                state, release = GhostState.ACTIVE, self._tick_count
                direction = Direction.LEFT
            elif kind is GhostKind.PINKY:
                state, release = GhostState.LEAVING, self._tick_count
                direction = Direction.UP
            else:
                state = GhostState.WAITING
                release = self._tick_count + _RELEASE_DELAYS[kind]
                direction = Direction.LEFT
            self._ghosts.append(Ghost(kind, spawn, direction, state, release))

    def _ghost(self, kind: GhostKind) -> Ghost:
        """Return the ghost of a kind (engine always holds all four)."""
        return next(ghost for ghost in self._ghosts if ghost.kind is kind)

    def _set_event(self, text: str) -> None:
        """Record a HUD event message for the next few seconds."""
        self._event_text = text
        self._event_expires_tick = self._tick_count + 24


class MazeMuncherGameOptions:
    """Resolved option values for Maze Muncher."""

    DIFFICULTY_KEY = "difficulty"

    @staticmethod
    def defaults() -> GameOptions:
        """Return the default option values for Maze Muncher."""
        return GameOptions(((MazeMuncherGameOptions.DIFFICULTY_KEY, "Medium"),))
