# Maze Muncher

Eat every dot in the maze, dodge four ghosts with their own hunting styles, and
survive ever faster levels.

## Gameplay preview

```text
MAZE MUNCHER — SINGLE-PLAYER
Guest 1: 80   Lives: ●●●   Level: 1
SCATTER
██████████████████████████████████████████
██◉◉················██················◉◉██
██··████··██████··██████··██████··████··██
██······················██··············██
██··████··██··██████··██████··██··████··██
██········██······██··██······██········██
██··████████··██··██··██··██··████████··██
██◉◉············██······██············◉◉██
████████████······██··██······████████████
      ··········████▬▬████··········
  ··············████  ████··············
      ··········██████████··········
██··················                ●●··██
██··████··██··██████··██████··██··████··██
██········██······██··██······██········██
██··████████··██··██··██··██··████████··██
██················██··██················██
██··████··██████··██··██··██████··████··██
██····██··········██··██··········██····██
██····██··██████··██··██··██████··██····██
██████████████████████████████████████████

Arrows/WASD move · Esc/P pause · Q quit
```

## Single player

- Eat all dots (10 points each) and the four power pellets (50 points) to clear
  the level.
- Avoid the ghosts: Blinky chases you directly, Pinky cuts you off, Inky flanks
  you and Clyde loses his nerve up close.
- A power pellet frightens the ghosts: eat them in a chain for 200/400/800/1600
  points.
- Use the side tunnel to escape — ghosts are slowed down in there.
- Grab the bonus fruit below the ghost house and watch for mysterious `?`
  capsules.
- Your score is stored in the single-player leaderboard.

## The ghosts

- **Blinky (red)** chases your exact tile; late in a level he never gives up.
- **Pinky (pink)** aims four tiles ahead of where you are facing — double back
  to shake her.
- **Inky (cyan)** flanks you using Blinky's position, so he often approaches
  from the front.
- **Clyde (orange)** chases from afar but retreats to his corner when he gets
  within eight tiles.
- Ghosts alternate between scatter mode (each retreats to a corner) and chase
  mode on a timer. A power pellet reverses them into slower, frightened fleeing
  ghosts that flash white when the effect is about to end. Eaten ghosts return
  home as eyes and revive.

## Roulette capsules

Every so often a `?` capsule appears somewhere in the maze and vanishes after a
while. You only find out what it does when you pick it up. Capsules cycle in a
fixed order:
- **Shield:** absorbs one ghost hit and briefly makes you invulnerable (you
  blink).
- **Freeze:** all hunting ghosts stop for a few seconds; returning eyes are
  unaffected.
- **Double:** dots, pellets and fruit score double points for a while (ghost
  chain points stay the same).

## Scoring and levels

- Dot: 10 points · Power pellet: 50 points · Bonus fruit: 500 points.
- Frightened ghost chain per power pellet: 200 / 400 / 800 / 1600 points.
- Extra life every 10,000 points. You start with three lives.
- Clearing every dot starts the next level with a shorter frightened window.
  | Option | Values | Default |
|---|---|---|
| Difficulty | Easy, Medium, Hard | Medium |

## Rendering and animation

Each maze cell is drawn two characters wide so the maze stays square in
terminals. The muncher's mouth opens and closes as it moves, power pellets
pulse, frightened ghosts flash before recovering, and a shielded or briefly
invulnerable muncher is highlighted in the HUD alongside the active effect
timers.

## Controls

**Quick:** Arrows/WASD move · Esc/P pause · Q quit

Arrows move the muncher; WASD works too in single-player mode. Direction changes
are buffered, so press early to turn corners smoothly. Escape or P pauses or
resumes. The full, game-independent control list is on the [controls
page](../index.md#controls).
