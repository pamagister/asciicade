# Maze Muncher — Pac-Man-style maze game for Asciicade

## Objective and desired outcome

Add a new single-player terminal game, **Maze Muncher** (identifier
`mazemuncher`), in the style of Pac-Man (1980): eat every dot in a maze,
grab power pellets to turn the tables on four ghosts with distinct
personalities, use warp tunnels and bonus fruit, and survive as many levels
as possible. The game follows the existing Asciicade extension Points
(`Game` protocol, UI-independent engine, game-specific Textual screen,
generated docs) so it integrates with the menu, leaderboard and preview
pipeline like Snake/Blockfall/Pong.

Pac-Man research summary (drives the design):

- Fixed maze, ~240 dots, 4 corner power pellets, side warp tunnels, central
  ghost house; levels differ by ghost speed, frightened duration and fruit.
- Four ghosts with fixed targeting personalities: Blinky chases the hero's
  tile directly, Pinky targets four tiles ahead of the hero, Inky flanks via
  a vector from Blinky through the tile two ahead of the hero, Clyde chases
  until within 8 tiles then retreats to his corner.
- Global scatter/chase mode timer (scatter → chase alternating), plus
  "frightened" mode on power pellet: ghosts turn blue, slow/reverse and pick
  random turns; eating chained ghosts scores 200/400/800/1600 per pellet.
- Bonus fruit appears mid-level twice for bonus points; extra life at a
  score threshold; ghosts cannot reverse except on mode changes; ghost
  eyes return home after being eaten.

## Extra feature beyond classic Pac-Man: Roulette Capsules + animation

Classic elements alone would be a clone; Maze Muncher adds a surprise
mechanic plus stronger terminal animation:

- **Roulette `?` capsules:** periodically (and deterministically cycling) a
  `?` capsule spawns on a free maze cell and expires after a while. Its
  effect is only revealed on pickup (surprise), cycling
  Shield → Freeze → Double points:
  - *Shield:* absorbs one lethal ghost contact, then brief invulnerability
    (hero blinks in the renderer).
  - *Freeze:* all active ghosts stop for a few seconds (eyes still return).
  - *Double:* dot/power-pellet/fruit points doubled for a few seconds.
- **Animation:** chomping mouth (open/closed frames alternate by tick and
  face the moving direction), pulsing power pellets, frightened ghosts
  flash white before frightened mode ends, shielded/invulnerable hero
  blinks, and a HUD/event line announcing capsule pickups and active
  effects. All animation derives from snapshot tick counters so previews
  stay deterministic.

## Scope, constraints and explicit non-goals

In scope:

- Single-player only (classic Pac-Man is single-player; avoids inventing a
  two-player shared-maze ruleset). Multiplayer is a non-goal for this plan.
- Deterministic, UI-independent engine (injectable RNG, no Textual/SQL),
  tick-based movement on a fixed maze layout with wall/door/tunnel rules.
- Buffered hero direction (cornering-friendly), classic ghost targeting for
  all four ghosts, scatter/chase schedule, frightened + chain scoring,
  ghost house release/eyes-return, lives, levels, fruit, extra life.
- Roulette capsules with the three effects above.
- Textual screen mirroring the Snake screen lifecycle (pause/leave/finish,
  2-char-wide cells, one-line control hint), registry + screen-factory
  wiring, options (difficulty), generated docs via `make syncdocs`.
- Deterministic pytest coverage for engine rules and UI/registry wiring.

Constraints / conventions (from repo `AGENTS.md` and architecture docs):

- Python 3.11, Ruff (100 chars, double quotes), type hints on public APIs.
- Every logical cell renders two characters wide (`_CELL_WIDTH = 2`);
  borders span `2 * width`.
- `docs/index.md` is the source for `README.md`; generated game docs are
  produced by `make syncdocs`, never edited by hand.
- Player 1 = arrows (right-side convention is irrelevant single-player);
  WASD alternative accepted in single-player via the shared input map.
- No copyrighted assets/names from Pac-Man: original name, maze and glyphs.

Non-goals: multiplayer/co-op versus modes, rotating mazes (Ms. Pac-Man),
online leaderboards, sound-asset changes beyond reusing existing effects,
pixel-accurate arcade speed fractions, the level-256 kill screen.

## Architecture and decisions

Mirror the Snake package structure under
`src/asciicade/games/mazemuncher/`:

- `models.py` — `Position` reuse, `Maze` layout parsing, `Ghost`/`Hero`
  state, `GhostKind`/`GhostState`/`CapsuleKind` enums, immutable
  `MazeSnapshot` (+ views) for rendering, `MazeConfig`.
- `rules.py` — pure helpers: maze parsing/validation, passability
  (hero vs ghost, door, tunnel wrap), ghost target selection
  (chase personalities, scatter corners, frightened random), schedule.
- `engine.py` — `MazeMuncherEngine`: start/handle_input/clear_pending/
  tick/tick_rate/is_finished/result, scoring, lives/levels, capsules,
  fruit, mode timers. `MazeMuncherGame` registration in `game.py` with a
  difficulty option (Easy/Medium/Hard → tick rate + frightened duration).
- `docs.py` — `GameDocs` (single-player only, scoring/effects sections).
- `ui/screens/mazemuncher_game.py` — Textual screen cloned in lifecycle
  from `snake_game.py` (timer, pause, leave dialog, game-over, sounds).
- Register in `games.build_default_registry` and
  `ui.screens.game_screen_factory.build_default_screen_registry`;
  regenerate docs with `make syncdocs`.

Key decisions:

- Grid-discrete movement (1 cell/tick for hero and ghosts; ghosts slowed
  in the tunnel row and during frightened via tick parity) keeps the
  engine deterministic and testable without sub-tick physics.
- Ghosts never reverse outside mode switches/frightened entry/death
  resets, matching the arcade feel and making patterns learnable.
- Pinky keeps the famous arcade overflow quirk (target offset when facing
  up) as a documented easter egg, covered by a unit test.
- Capsule effect cycle is deterministic (not RNG) so tests and docs can
  state the order; only the capsule spawn cell uses the injected RNG.

## Phase 1: Engine foundation — maze, hero, classic ghosts [x]

**Objective:** A playable, deterministic core loop without the extra
capsule effects.

- [x] P1-W01: Maze layout + models/rules (walls, dots, powers, door,
  tunnel row, spawn/house cells) with layout validation.
- [x] P1-W02: Hero movement (buffered direction, wall blocking, tunnel
  wrap) and dot/power scoring.
- [x] P1-W03: Ghosts: house release staggering, scatter/chase schedule,
  four chase personalities, frightened mode with chain scoring, eyes
  return and revive.
- [x] P1-W04: Lives, death pause/reset, level completion and progression
  (shorter frightened per level), fruit spawns, extra life, result.
- [x] P1-W05: Engine tests for movement, targeting, frightened chain,
  tunnel wrap, death/level flow.

**Acceptance criteria**

- Hero clears dots, dies on ghost contact, and finishes a level when all
  dots are eaten; score/lives/level in the snapshot reflect each event.
- Each ghost's target tile matches its classic personality in unit tests
  (including Pinky's up-overflow and Clyde's 8-tile retreat).
- Frightened ghosts reverse and flee randomly; chained eats score
  200/400/800/1600 and respawn as eyes.

**Phase gate:** `make test` (or at least the new engine tests + lint)
green before Phase 2.

## Phase 2: Roulette capsules, effects and animation state [x]

**Objective:** The beyond-classic surprise feature, fully in the engine.

- [x] P2-W01: Capsule spawning/expiry and deterministic effect cycle
  (Shield → Freeze → Double) with HUD event text in the snapshot.
- [x] P2-W02: Effect mechanics: shield absorbs one hit + invulnerability
  blink window; freeze halts active ghosts (not eyes); double points for
  dots/pellets/fruit (not ghost chain).
- [x] P2-W03: Animation state in snapshot (tick counters per effect,
  frightened flash window) and tests for each effect incl. expiry,
  stacking rules and interaction with death/level resets.

**Acceptance criteria**

- Picking up a capsule applies exactly the next effect in the cycle and
  expires predictably; shield consumption saves a life exactly once.
- Snapshot exposes enough state for the renderer to animate mouth,
  pellets, ghosts and hero without reaching into engine internals.

**Phase gate:** Engine tests green; no regression in Phase 1 tests.

## Phase 3: UI screen, wiring and generated docs [x]

**Objective:** Playable in the TUI and listed everywhere other games are.

- [x] P3-W01: `MazeMuncherGameScreen` (2-char cells, animated glyphs,
  HUD for score/lives/level/effects, pause/leave/game-over lifecycle).
- [x] P3-W02: Registration in game registry + screen registry; options
  (difficulty) in metadata; `docs.py` content.
- [x] P3-W03: `make syncdocs` regenerates `docs/games/mazemuncher.md`,
  the index game list and `README.md`; update registry/screen tests and
  architecture listing if it enumerates games.
- [x] P3-W04: UI/registry/preview tests (screen creates, preview renders,
  identifiers list updated).

**Acceptance criteria**

- Game appears in the menu, starts via the factory, renders a maze with
  animated hero/ghosts, and the docs preview block is generated.
- `make test` green locally; pushed commits' CI green.

**Phase gate:** Full local test suite + CI green on the pushed branch.

## Acceptance criteria and verification expectations

- `make lint` and `make test` pass; new behaviour has deterministic tests.
- `uv run ./scripts/render_game_docs.py --check` passes after syncdocs.
- Manual smoke: launch the TUI game headlessly via the preview renderer
  and confirm non-empty deterministic output.

## Dependencies, risks and unresolved questions

- Dependency: none external; follows Snake's patterns (screen lifecycle,
  options, leak-free timer). Ghost pathing is greedy-at-intersections,
  which needs a connected maze without greedy traps — mitigate with a
  layout test asserting every dot cell is reachable from hero spawn.
- Risk: screenshot/preview size (maze height) vs terminal; keep the maze
  compact (~21 rows) so the screen fits typical terminals.
- Risk: frightened-mode RNG in tests — always inject a seeded RNG.
- Open question (non-blocking, default chosen): single-player only for
  v1. Multiplayer shared-maze rules can be a follow-up plan.

## Progress / Handoff

- **Mode:** autopilot
- **Plan:** `docs/plans/2026-12-09-maze-muncher.md`
- **Completed:** research; P1+P2 engine (commit d2467c8); P3 UI screen, registration and generated docs
- **Active:** none — all phases complete locally; push + CI pending at handoff time
- **Next:** push and monitor CI for the Maze Muncher commits
- **Relevant files:** `src/asciicade/games/snake/` (pattern template),
  `src/asciicade/core/game.py`, `src/asciicade/ui/screens/snake_game.py`
- **Decisions:** single-player v1; grid-discrete 1 cell/tick movement;
  deterministic capsule effect cycle; animated glyphs from snapshot ticks
- **Blockers:** none
- **Last verified:** 2026-12-09, `make test` 345 passed (lint incl. mypy clean); `render_game_docs.py --check` clean
- **Context status:** clean
