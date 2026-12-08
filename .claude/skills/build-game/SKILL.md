---
name: build-game
description: Builds playable games and game prototypes with a mechanic-first, feel-focused workflow. Use when the user asks to make or build a game, game demo, prototype, or to add gameplay features.
---

# Building Games That Are Actually Playable

## 0. Scope the core loop first

Write it as one sentence: *"You [verb] to [goal] while [threat]."* Can't
write it? Ask the user. Then pick the simplest tech that runs on their device:

- **Default:** single HTML file, `<canvas>` + vanilla JS — runs in any
  browser, including a tablet, zero installs.
- **Python/Termux:** pygame.
- Suggest engines (Godot, Unity) only if the user already uses one. A
  prototype in the wrong big tool dies before it's fun.

## 1. Playable within the first working session

Minimum loop before anything else: draw something → move it with input → one
collision → a score → game over → restart. **A boring playable thing beats an
impressive unplayable one.**

## 2. The game loop (get this right or everything wobbles)

- `requestAnimationFrame`; movement multiplied by **delta time** (`dt` in
  seconds) so speed is framerate-independent.
- Separate `update(dt)` from `render()`; never mutate game state while
  drawing.
- Scenes as explicit states: `menu → playing → gameover`; restart resets
  state fully (no leftover bullets/scores).

## 3. Feel — the difference between toy and game

- Input responds **the same frame** it's pressed.
- Cheap juice, huge payoff: screen shake on hits, flash on pickups, simple
  particles. A few `WebAudio` beeps cost almost nothing.
- Difficulty curve: first 30 seconds gentle, then ramp.

## 4. Assets last

Colored shapes until the mechanic is provably fun. Only after a real
playtest does it deserve art and sound files.

## 5. Playtest loop

After each slice, hand it to the human: "play this, tell me the least fun
part." Fix that first. Repeat. You cannot feel a game from code reading.

## Definition of done

Opens by double-click / single URL; restart works cleanly; no console errors;
playable one-handed in a phone-sized window; difficulty ramps from gentle.

## Report format

The core loop sentence → what's playable now → how to run it → the one thing
most worth adding next.
