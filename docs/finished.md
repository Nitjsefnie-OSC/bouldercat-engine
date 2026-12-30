# Is it finished?

```sh
./bouldercat ready my_game
```

One command that looks at everything, in one to three minutes, and gives one list with the worst first. `data.ready` is `"no"` as
long as there are errors, `"almost"` when there are only warnings or something was not looked at, and `"yes"` when nothing was found.

| Part | What it looks at |
|---|---|
| `check` | every script, scene and resource. When this finds an error, the rest waits |
| `play` | does the game play itself to the end, in three games with other chances? For this it needs `agent_play()` and `agent_done()`: `docs/playing.md` |
| `test` | your tests and saved games |
| `fuzz` | what goes wrong when anything can be pressed, and whether `agent_rules()` hold: `docs/testing.md` |
| `pictures` | texts and buttons that are cut off, covered or hard to read, in a usual window, on a phone held upright, and on a very wide screen |
| `sound` | is there any, and is it too loud, silent, cut off or drowned? |
| `speed` | the time of a frame. Without a graphics card only that of scripts and physics |
| `player` | what somebody tries who never saw the game: Escape for a pause, something to begin a new game after the end, a gamepad |

After a repair look only at what was wrong, and at the end at everything once more:

```sh
./bouldercat ready my_game --only player,sound
```

- `found_by` of a problem names the parts that saw it, `sizes` the windows. The same mistake is told once.
- `data.not_looked_at` tells what was left out, and why. Don't call a game finished before you know what is in there.
- A game that takes longer than three minutes needs `--seconds 600`. `--minutes 30` plays more at random, and finds more.
- `--sizes` chooses the windows.
- Without `agent_play()` the game is played at random for the pictures and the sound, so most of it is never seen.
- `ready` writes nothing in your game. `fuzz` keeps the way to a mistake as a test: use it when `ready` found one there.

A warning is what most players miss, not a law. A game for a museum needs no pause. Leave such a warning, and say why you did.

## What no command can tell

Whether it is fun, whether it is beautiful, and whether somebody understands what to do. Look at the pictures it made
(`data.parts.pictures`), listen to `data.parts.sound.file` if you can, and let a person play it who never saw it.
