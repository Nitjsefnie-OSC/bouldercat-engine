# The right numbers

How fast, how high, how many, how strong: most of what makes a game good is a number in a script. You can't feel it, but you can
measure what it does.

```sh
./bouldercat tune my_game --set player.gd:JUMP=x0.9,x1.1
```

This plays the game as it is, and with each of those values: five times each, by itself, once as well as `agent_play()` can and once
as somebody who reacts too late now and then. That function is explained in "A game that plays itself" in `docs/playing.md`. Your
files stay as they are. `data.games` has a line for each value and each skill, with what came out on average:

```json
{"set": {"player.gd:JUMP": "236.5"}, "skill": 0.8, "done": 0.8, "seconds": 52.1, "falls": 4.2, "more": ["falls", "seconds"]}
```

- `done` is how often it reached the end: 0.8 is four of five. The rest are the numbers of `agent_state()` at the end. What is the
  same in all games is left out.
- The line with `"now": true` is the game as it is. `more` and `less` name what differs from that in every single try, with the same
  seed. Everything else can be chance: play more with `--tries 20`.
- `--skill 1,0.8,0.6` chooses the players. A game that only the first one wins is too hard; one that all win equally well has no
  difficulty.
- `--measure player:y` also tells the least and the most of it during the game.

## Where a value is

| Written as | Means |
|---|---|
| `player.gd:SPEED=200,240` | a `const` or `var` at the top of a script |
| `enemy.tscn:Enemy:speed=40,60` | a property of a node in a scene. `Body/Eye` is a node further down |
| `levels.json:gravity=600,900` | a name in a `.json`, `.cfg` or `.tres` file, or in `project.godot` |
| `weapons.gd:31=8,12` | the number on that line; `weapons.gd:31:2` is the second one |
| `x0.8`, `x1.2` | as a value: so many times what it is now |

A value is written as in the file: `"red"` with its quotes, `Vector2(1, 2)` with its brackets. With several `--set` every value of one
is played with every value of the others, at most 40 games next to each other.

## One jump instead of a whole game

For how something moves you need no player. Give the input, and measure:

```sh
./bouldercat tune my_game --set player.gd:JUMP=180,215,250 --steps '[{"frames": 40}, {"frames": 60, "actions": ["jump"]}]' --measure player:y --tries 1
```

Without `agent_play()` and without `--steps` the game is played at random, the same way with each value, with the warning
`no_agent_play`. That tells whether something breaks, but little about how hard it is.

## Then

Write the value you choose into the file, and look at how it plays yourself: `play`, or a person. Numbers tell how hard and how long
a game is, not whether it is fun. Keep what must stay true as a test, such as how far a jump goes: `docs/testing.md`.
