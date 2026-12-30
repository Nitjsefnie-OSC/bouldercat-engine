# Sprites

A 2D game of colored rectangles looks unfinished, and you have nobody who draws. `sprite` draws people, animals, monsters and
things with large points, and they move: walking, jumping, fighting, falling. Without the internet, in a second or two each.

```sh
./bouldercat sprite my_game                                              # all kinds
./bouldercat sprite my_game sprites/hero --make hero
./bouldercat sprite my_game sprites/hero --make hero --view above        # four ways, for a game seen from above
./bouldercat sprite my_game sprites/villager --make person --count 5     # five that differ
./bouldercat sprite my_game sprites/coin --make coin
```

What comes out is yours: no license, no name to mention.

![A knight, a wizard, a king, a cat, a goblin, a dragon, a chest full of gold and more move in a small world at sunset](../site/img/sprites.webp)

*Every figure and thing here came out of `sprite`. The sky, hills and ground didn't.*

`sprites/hero` gives three files: `sprites/hero.tscn`, an `AnimatedSprite2D` to put in the game, `sprites/hero.tres` with its
animations, and `sprites/hero.png` with all pictures. The figure stands on the origin of the scene, so put it at the feet of your
`CharacterBody2D`. `body` in the answer is a size and place for its `RectangleShape2D`.

**Look at `data.picture`.** It shows every clip in a row of its own, enlarged.

| Kind | Clips |
|---|---|
| `person`, `hero`, `knight`, `wizard`, `archer`, `king`, `farmer`, `robber`, `zombie`, `skeleton`, `goblin`, `robot` | `idle`, `walk`, `run`, `jump`, `fall`, `attack`, `hurt`, `die`, `climb`, `sit` |
| `cat`, `dog`, `fox`, `wolf`, `bear`, `rabbit`, `pig`, `sheep`, `cow`, `horse`, `deer` | the same, with `sleep` instead of `climb` |
| `slime`, `ghost`, `spider`; `bat`, `bird`, `bee`, `dragon`; `fish` | what fits them, with `fly` or `swim` |
| `coin`, `gem`, `heart`, `star`, `key`, `potion`, `apple`, `bomb`, `sword`, `axe`, `shield`, `arrow` | `idle`: turns, beats or moves up and down |
| `chest`, `door` | `idle` and `open` |
| `torch`, `fire`, `flag`, `portal`, `flower`; `tree`, `pine`, `bush`, `rock`, `mushroom`, `cactus`, `crate`, `barrel`, `spikes`, `sign` | `idle` |
| `explosion`, `smoke`, `spark`, `fireball` | `idle`, the first three once |

## In the game

```gdscript
extends CharacterBody2D

@onready var _sprite: AnimatedSprite2D = $Hero


func _physics_process(_delta: float) -> void:
	velocity.x = Input.get_axis("ui_left", "ui_right") * 60.0
	move_and_slide()
	if velocity.x:
		_sprite.flip_h = velocity.x < 0.0
	_sprite.play("walk" if velocity.x else "idle")
```

- From the side everything looks to the right. `flip_h` turns it to the left, around its feet.
- With `--view above` the clips are `walk_down`, `walk_right`, `walk_up` and `walk_left`, and with `--view corner`, for an isometric
  game, also `walk_down_right` and so on. Things have one picture, seen from that side.
- A clip that plays once, such as `attack`, ends with the signal `animation_finished`.
- All of them fit next to each other: a person is as high as `--pixels`, 32 without it, and a tree is twice that. So use one
  `--pixels` for the whole game, and enlarge the picture, not the sprites:

```ini
[display]

window/size/viewport_width=480
window/size/viewport_height=270
window/stretch/mode="canvas_items"
window/stretch/scale_mode="integer"
```

A game looks like one whole when everything in it has the same few colors: `--palette '#0f380f,#306230,#8bac0f,#9bbc0f'`.

## Change one of them

`recipe` in the answer is what a figure was made of. A recipe with `make` begins with a kind and says what is different. This is a
captain with a large hat and a bag on the back:

```json
{"make": "robber", "holds": "sword", "hair": "ponytail", "colors": {"hat": "#2b2d3f", "shirt": "#b3432b"},
 "parts": [
  {"shape": "box", "on": "head", "at": [0, 11, 0], "size": [16, 2, 6], "color": "hat"},
  {"shape": "ball", "on": "body", "at": [0, 4, -4], "radius": [3.5, 4, 2.5], "color": "#8a5c38"}]}
```

Write it to a file and pass that: `./bouldercat sprite my_game sprites/captain --recipe captain.json`.

| Figure | What it can have |
|---|---|
| people | `hair` (none, short, long, spiky, ponytail, bun), `hat` (none, pointed, helmet, cap, crown, hood, straw), `face` (eyes, skull, visor, angry, mask), `clothes` (shirt, robe, dress, armor, bones), `holds` (none, sword, staff, bow, axe, spear, torch), `ears` (round, pointed), `arms` (down, forward), `beard`, `cape`, `shield` |
| animals | `ears` (pointed, floppy, round, long, none), `tail` (long, bushy, short, curled, none), `horns` (none, short, long, antlers), `mane`, `wool`, `spots`, `long`, `snout`, `neck` |
| monsters | `eyes`, a number; for those that fly `wings` (bat, bird, insect), `tail`, `horns` |

`wide`, `head` and `legs` are numbers, where 1 is as usual. `colors` has names such as `skin`, `hair`, `shirt`, `trousers`, `boots`,
`coat`, `belly` and `body`; a wrong one gives the list.

## Make something new from parts

Without `make`, a recipe with `parts` is a figure of your own. Places are `[x, y, z]`: x to the right, y up, z towards who looks, with
the ground at y = 0. A person is 27 high.

```json
{"colors": {"steel": "#8fa3b8", "eye": "#ff5a4d"},
 "parts": [
  {"shape": "ball", "at": [0, 14, 0], "radius": [8, 7, 8], "color": "steel"},
  {"shape": "ball", "at": [0, 14, 5], "radius": 4, "color": "eye"},
  {"shape": "tube", "line": [[5, 10, 0], [10, 14, 0], [13, 2, 0]], "radius": [2, 1.4, 1], "color": "#5b6272", "mirror": "x", "name": "leg"}],
 "clips": {
  "idle": {"frames": 6, "fps": 8, "moves": [{"move": [0, 1, 0]}]},
  "open": {"frames": 5, "fps": 10, "loop": false, "moves": [{"parts": "leg", "turn": [0, 0, 60], "around": [5, 10, 0], "how": "once"}]}}}
```

| `shape` | What it is | Its own fields |
|---|---|---|
| `ball` | a head, a body, a wheel seen from the side | `radius`, one number or `[x, y, z]` |
| `tube` | an arm, a tail, a horn | `line` of two or more places, `radius`, or a list of them along the line |
| `box` | a crate, a hat | `size` |
| `flat` | a wing, a sail | `line` of three or more corners |
| `points` | an eye: points of one color, only seen from the front | `size` such as `[1, 2]`, `faces` (the direction, `[0, 0, 1]`) |

Every part has a `color`, and can have `at` (its middle), `turn` in degrees, `mirror`: `"x"` for the other side too, `name` for the
moves, and `joined`, which leaves out the dark line between it and the part before. Light, shadows and the outline come by themselves.

A move is `turn`, in degrees `around` a place, or `move`. `how` it goes is `swing` (there and back), `round` (a whole turn: 360) or
`once`. `shift` lets it begin later: 0.5 is half a clip.

## Draw it yourself, as text

One sign is one point, and a dot is see-through. `mirror` adds the right half, so that both sides are the same, and `outline`: `"dark"`
puts a line around it. This is a space ship:

```json
{"colors": {"r": "#d8403f", "w": "#f4f4f4", "b": "#41a6f6", "y": "#ffcd75", "o": "#ef7d57"}, "mirror": true, "outline": "dark",
 "clips": {"idle": {"fps": 10, "frames": [
  ["....w",
   "...ww",
   "...wb",
   "..rwb",
   ".rrww",
   "rrrww",
   "r..yo",
   "....y"],
  ["....w",
   "...ww",
   "...wb",
   "..rwb",
   ".rrww",
   "rrrww",
   "r..oy",
   "...yo"]]}}}
```

All rows and frames need the same size, and a wrong row is named. What is probably a mistake, such as feet that jump up and down or a
loose point, comes as a warning.

`--read` does the opposite: it gives a picture back as such a drawing, also one that somebody else made. So you can see it without
eyes, change a few points and give it back:

```sh
./bouldercat sprite my_game sprites/hero.png --read --clips jump
./bouldercat sprite my_game art/enemies.png --read --frame 16x16
```

For walls and ground, and for 3D, look at `docs/looks.md` and `docs/open-worlds.md`.
