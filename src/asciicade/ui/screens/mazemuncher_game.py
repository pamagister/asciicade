"""Maze Muncher gameplay screen."""

from __future__ import annotations

from typing import cast

from rich.text import Text
from textual import events
from textual.app import ComposeResult
from textual.binding import Binding
from textual.containers import Vertical
from textual.screen import Screen
from textual.timer import Timer
from textual.widgets import Static

from asciicade.core.game import GameMode
from asciicade.core.input import Direction, InputAction, input_map_for_mode
from asciicade.core.options import GameOptions
from asciicade.core.player import GuestPlayer, PlayerProfile
from asciicade.core.registry import GameRegistration
from asciicade.games.mazemuncher import GhostState, MazeMuncherGame, Position
from asciicade.games.mazemuncher.models import GhostKind, GhostView
from asciicade.persistence import LastSession
from asciicade.ui.audio import SoundEffect
from asciicade.ui.context import AppContext
from asciicade.ui.navigation import go_to_game_menu, go_to_main_menu
from asciicade.ui.screens.game_over import GameOverScreen
from asciicade.ui.screens.leave_game import LeaveGameScreen

_DIRECTION_ACTIONS = {
    InputAction.UP,
    InputAction.DOWN,
    InputAction.LEFT,
    InputAction.RIGHT,
}

# Terminal cells are roughly twice as tall as they are wide. Rendering each
# logical cell as two horizontal characters keeps the maze visually square.
_CELL_WIDTH = 2

_HERO_OPEN_GLYPHS = {
    Direction.RIGHT: "◗◖",
    Direction.LEFT: "◖◗",
    Direction.UP: "◢◣",
    Direction.DOWN: "◥◤",
}
_HERO_CLOSED_GLYPH = "●●"
_GHOST_COLORS = {
    GhostKind.BLINKY: "red",
    GhostKind.PINKY: "magenta",
    GhostKind.INKY: "cyan",
    GhostKind.CLYDE: "dark_orange",
}
_WALL_GLYPH = "█" * _CELL_WIDTH
_DOT_GLYPH = "·" * _CELL_WIDTH
_DOOR_GLYPH = "▬" * _CELL_WIDTH
_FRUIT_GLYPH = "✿" * _CELL_WIDTH
_POWER_GLYPHS = ("◉◉", "◎◎")
_EYES_GLYPH = "◉◉"


class MazeMuncherGameScreen(Screen[None]):
    """Render and drive a Maze Muncher session."""

    BINDINGS = [
        Binding("escape", "toggle_pause", "Pause", show=True),
        Binding("p", "toggle_pause", "Pause", show=False),
    ]

    def __init__(
        self,
        context: AppContext,
        registration: GameRegistration,
        mode: GameMode,
        players: tuple[PlayerProfile | GuestPlayer, ...],
        *,
        options: GameOptions | None = None,
    ) -> None:
        """Store the session configuration."""
        super().__init__()
        self._app_context = context
        self._registration = registration
        self._mode = mode
        self._players = players
        self._options = options
        self._game: MazeMuncherGame | None = None
        self._input_map = input_map_for_mode(mode)
        self._timer: Timer | None = None
        self._paused = False
        self._finished = False
        self._last_score = 0

    def compose(self) -> ComposeResult:
        """Build the maze view."""
        yield Vertical(
            Static("", id="arena"),
            classes="game-screen",
        )

    def on_mount(self) -> None:
        """Start the game and the tick timer."""
        self._game = cast(MazeMuncherGame, self._registration.factory())
        self._game.start(self._mode, self._players, options=self._options)
        profile_ids = tuple(
            player.id for player in self._players if isinstance(player, PlayerProfile)
        )
        self._app_context.settings.save_last_session(
            LastSession(self._registration.identifier, self._mode, profile_ids)
        )
        self._app_context.players.mark_played(profile_ids)
        self._timer = self.set_interval(1.0 / self._game.config.tick_rate, self._on_tick)
        self._update_display()
        self.focus()

    def on_unmount(self) -> None:
        """Stop the timer when the screen closes."""
        if self._timer is not None:
            self._timer.stop()
            self._timer = None

    def on_key(self, event: events.Key) -> None:
        """Feed direction keys into the engine and handle pause actions."""
        if self._game is None or self._finished:
            return
        if self._paused and event.key == "enter":
            event.stop()
            event.prevent_default()
            self._open_leave_dialog()
            return
        input_event = self._input_map.resolve(event.key)
        if input_event is None:
            return
        if input_event.action in _DIRECTION_ACTIONS:
            event.stop()
            event.prevent_default()
            if not self._paused:
                self._game.handle_input(input_event)

    def action_toggle_pause(self) -> None:
        """Pause or resume the game."""
        if self._game is None:
            return
        if self._finished:
            self._open_leave_dialog()
            return
        self._paused = not self._paused
        self._clear_pending()
        self._update_display()
        self.notify("Paused" if self._paused else "Resumed")

    def _clear_pending(self) -> None:
        """Discard buffered direction requests."""
        if self._game is not None:
            self._game.clear_pending()

    def _open_leave_dialog(self) -> None:
        """Ask whether to leave the current game."""
        self.app.push_screen(
            LeaveGameScreen(self._registration.metadata.name, self._mode),
            self._on_leave_choice,
        )

    def _on_leave_choice(self, choice: str | None) -> None:
        """Handle the leave-game dialog result."""
        if choice == "game-menu":
            go_to_game_menu(
                self.app,
                self._app_context,
                self._registration,
                self._mode,
                self._players,
                self._options,
            )
            return
        if choice == "main-menu":
            go_to_main_menu(self.app, self._app_context)
            return
        self._paused = False
        self._clear_pending()
        self._update_display()
        self.notify("Resumed")

    def _on_tick(self) -> None:
        """Advance the engine and refresh the display."""
        if self._game is None or self._paused or self._finished:
            return
        self._game.tick()
        self._play_score_sound()
        self._update_display()
        if self._game.is_finished:
            self._finish()

    def _play_score_sound(self) -> None:
        """Play the collect effect when the score increases."""
        if self._game is None:
            return
        score = self._game.snapshot.score
        if score > self._last_score:
            self._app_context.audio.play(SoundEffect.FOOD_EATEN)
        self._last_score = score

    def _finish(self) -> None:
        """Persist the result and show the game-over screen."""
        if self._game is None or self._finished:
            return
        self._finished = True
        if self._timer is not None:
            self._timer.stop()
            self._timer = None
        result = self._game.result
        if result is None:
            self.notify("The game finished without a result.", severity="error")
            go_to_game_menu(
                self.app,
                self._app_context,
                self._registration,
                self._mode,
                self._players,
                self._options,
            )
            return
        self._app_context.results.record(result)
        self.app.push_screen(
            GameOverScreen(
                self._app_context,
                self._registration,
                self._mode,
                self._players,
                result,
                options=self._options,
            )
        )
        self._update_display()

    def _update_display(self) -> None:
        """Render the current snapshot."""
        if self._game is not None:
            self.query_one("#arena", Static).update(self.render_arena())

    def render_arena(self) -> Text:
        """Build a text rendering of the maze, animated by tick counters."""
        if self._game is None:
            return Text("Starting...")

        snapshot = self._game.snapshot
        tick = snapshot.tick_count
        text = Text()
        text.append(f"MAZE MUNCHER — {self._mode.value.upper()}\n", style="bold yellow")
        player = self._players[0]
        lives_glyph = "●" * max(0, snapshot.lives)
        text.append(
            f"{player.name}: {snapshot.score}   Lives: {lives_glyph}   Level: {snapshot.level}\n",
            style="bold white",
        )

        effects: list[str] = []
        if snapshot.hero.shield:
            effects.append("Shield")
        if snapshot.freeze_ticks > 0:
            effects.append(f"Frozen {snapshot.freeze_ticks // 8}s")
        if snapshot.double_ticks > 0:
            effects.append(f"Double {snapshot.double_ticks // 8}s")
        if snapshot.frightened_ticks > 0:
            effects.append(f"Frightened {snapshot.frightened_ticks // 8}s")
        mode_label = "SCATTER" if snapshot.scatter_mode else "CHASE"
        status = mode_label if not effects else f"{mode_label} · {' · '.join(effects)}"
        text.append(f"{status}\n", style="dim cyan")
        if snapshot.last_event:
            text.append(f"{snapshot.last_event}\n", style="bold magenta")

        ghost_cells = {ghost.position: ghost for ghost in snapshot.ghosts}
        for y in range(snapshot.height):
            for x in range(snapshot.width):
                position = Position(x, y)
                glyph, style = self._cell_rendering(position, tick, ghost_cells)
                text.append(glyph, style=style)
            text.append("\n")

        if self._paused:
            text.append(
                "\nPAUSED — Esc/P resume · Enter leave · Q quit\n",
                style="bold yellow",
            )
        else:
            text.append(
                f"\n{self._registration.metadata.docs.controls_hint(self._mode)}\n",
                style="white",
            )
        if self._finished:
            text.append("\nGAME OVER\n", style="bold red")
        return text

    def _cell_rendering(
        self,
        position: Position,
        tick: int,
        ghost_cells: dict[Position, GhostView],
    ) -> tuple[str, str]:
        """Return the glyph and style for one maze cell."""
        snapshot = self._game.snapshot  # type: ignore[union-attr]
        if position == snapshot.hero.position:
            return self._hero_rendering(tick)
        ghost = ghost_cells.get(position)
        if ghost is not None:
            return self._ghost_rendering(ghost, tick)
        capsule = snapshot.capsule
        if capsule is not None and capsule.position == position:
            glyph = "??" if tick // 4 % 2 == 0 else "?!"
            return glyph, "bold magenta"
        if snapshot.fruit_position == position:
            return _FRUIT_GLYPH, "bold red"
        if position in snapshot.power_pellets:
            return _POWER_GLYPHS[tick // 4 % 2], "bold yellow"
        if position in snapshot.dots:
            return _DOT_GLYPH, "yellow"
        if position == snapshot.door:
            return _DOOR_GLYPH, "bold magenta"
        if position in snapshot.walls:
            return _WALL_GLYPH, "bold blue"
        return " " * _CELL_WIDTH, ""

    def _hero_rendering(self, tick: int) -> tuple[str, str]:
        """Return the animated hero glyph for this tick."""
        snapshot = self._game.snapshot  # type: ignore[union-attr]
        hero = snapshot.hero
        if snapshot.death_pause_ticks > 0:
            return "✕✕", "bold red"
        glyph = _HERO_OPEN_GLYPHS[hero.direction] if tick % 2 == 1 else _HERO_CLOSED_GLYPH
        if hero.shield:
            return glyph, "bold black on cyan"
        if hero.invulnerable_ticks > 0 and tick // 3 % 2 == 0:
            return glyph, "dim yellow"
        return glyph, "bold yellow"

    def _ghost_rendering(self, ghost: GhostView, tick: int) -> tuple[str, str]:
        """Return the ghost glyph, flashing when frightened mode ends."""
        snapshot = self._game.snapshot  # type: ignore[union-attr]
        if ghost.state is GhostState.EYES:
            return _EYES_GLYPH, "bold white"
        if ghost.state is GhostState.ACTIVE and snapshot.frightened_ticks > 0:
            if snapshot.frightened_ticks <= 12 and tick // 2 % 2 == 0:
                return _WALL_GLYPH, "bold white"
            return _WALL_GLYPH, "bold blue"
        return _WALL_GLYPH, f"bold {_GHOST_COLORS[ghost.kind]}"
