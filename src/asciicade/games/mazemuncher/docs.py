"""Maze Muncher documentation content."""

from __future__ import annotations

from asciicade.core.game import GameDocs

MAZE_MUNCHER_SUMMARY = (
    "Eat every dot in the maze, dodge four ghosts with their own hunting "
    "styles, and survive ever faster levels."
)

MAZE_MUNCHER_SINGLE_PLAYER = (
    "- Eat all dots (10 points each) and the four power pellets (50 points) to clear the level.\n"
    "- Avoid the ghosts: Blinky chases you directly, Pinky cuts you off, Inky flanks you and "
    "Clyde loses his nerve up close.\n"
    "- A power pellet frightens the ghosts: eat them in a chain for 200/400/800/1600 points.\n"
    "- Use the side tunnel to escape — ghosts are slowed down in there.\n"
    "- Grab the bonus fruit below the ghost house and watch for mysterious `?` capsules.\n"
    "- Your score is stored in the single-player leaderboard."
)

MAZE_MUNCHER_CONTROLS_SHORT = "Arrows/WASD move · Esc/P pause · Q quit"

MAZE_MUNCHER_CONTROLS_LONG = (
    "Arrows move the muncher; WASD works too in single-player mode. Direction changes are "
    "buffered,\n"
    "so press early to turn corners smoothly. Escape or P pauses or resumes. The full, "
    "game-independent\n"
    "control list is on the [controls page](../index.md#controls)."
)

MAZE_MUNCHER_SECTIONS = (
    (
        "The ghosts",
        "- **Blinky (red)** chases your exact tile; late in a level he never gives up.\n"
        "- **Pinky (pink)** aims four tiles ahead of where you are facing —\n"
        "  double back to shake her.\n"
        "- **Inky (cyan)** flanks you using Blinky's position, so he often\n"
        "  approaches from the front.\n"
        "- **Clyde (orange)** chases from afar but retreats to his corner when he gets within "
        "eight tiles.\n"
        "- Ghosts alternate between scatter mode (each retreats to a corner) and chase mode on a "
        "timer.\n"
        "  A power pellet reverses them into slower, frightened fleeing ghosts that flash white "
        "when the\n"
        "  effect is about to end. Eaten ghosts return home as eyes and revive.",
    ),
    (
        "Roulette capsules",
        "Every so often a `?` capsule appears somewhere in the maze and vanishes after a while. "
        "You only\n"
        "find out what it does when you pick it up. Capsules cycle in a fixed order:\n"
        "- **Shield:** absorbs one ghost hit and briefly makes you invulnerable (you blink).\n"
        "- **Freeze:** all hunting ghosts stop for a few seconds; returning eyes are unaffected.\n"
        "- **Double:** dots, pellets and fruit score double points for a while (ghost chain "
        "points stay the same).",
    ),
    (
        "Scoring and levels",
        "- Dot: 10 points · Power pellet: 50 points · Bonus fruit: 500 points.\n"
        "- Frightened ghost chain per power pellet: 200 / 400 / 800 / 1600 points.\n"
        "- Extra life every 10,000 points. You start with three lives.\n"
        "- Clearing every dot starts the next level with a shorter frightened window.\n"
        "{options}",
    ),
    (
        "Rendering and animation",
        "Each maze cell is drawn two characters wide so the maze stays square in terminals. The "
        "muncher's\n"
        "mouth opens and closes as it moves, power pellets pulse, frightened ghosts flash before "
        "recovering,\n"
        "and a shielded or briefly invulnerable muncher is highlighted in the HUD alongside the "
        "active\n"
        "effect timers.",
    ),
)

DOCS = GameDocs(
    summary=MAZE_MUNCHER_SUMMARY,
    single_player=MAZE_MUNCHER_SINGLE_PLAYER,
    controls_short=MAZE_MUNCHER_CONTROLS_SHORT,
    controls_long=MAZE_MUNCHER_CONTROLS_LONG,
    sections=MAZE_MUNCHER_SECTIONS,
)
