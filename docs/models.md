# Models

`model` makes 3D things without a program for drawing and without the internet: a tree, a crate, a house. Each is a scene that you
can put in the game at once, with its mesh, its colors and what the physics needs.

```sh
./bouldercat model my_game                                              # all kinds
./bouldercat model my_game models/oak --make tree
./bouldercat model my_game models/pine --make pine --count 4            # four that differ, for a forest
./bouldercat model my_game models/crate --make crate --moves            # falls, and can be pushed
```

What comes out is yours: no license, no name to mention.

![A village with two houses, a well, trees, a fence and high grass. Everything in it was made by commands](../site/img/village.webp)

![All 40 kinds next to each other](../site/img/models.webp)

What grows: `tree`, `birch`, `pine`, `palm`, `bush`, `grass`, `fern`, `flower`, `mushroom`, `cactus`, `rock`, `rocks`, `cliff`, `stump`,
`log`. Things: `crate`, `barrel`, `chest`, `pot`, `coin`, `gem`, `crystals`, `table`, `chair`, `bench`, `lamp`, `torch`, `campfire`,
`sign`, `ladder`. Buildings: `fence`, `stone_wall`, `well`, `pillar`, `arch`, `stairs`, `bridge`, `tent`, `house`, `tower`.

**Look at `data.picture`.** It shows the model from the front and from behind. `--seed 2` gives another one of the same kind, and
`--color '#c23b2a'` another main color: the leaves of a tree, the wood of a crate, the walls of a house.

## Use a model

`models/oak --make tree` gives `models/oak.tscn` and `models/oak.res`. The scene is a `StaticBody3D`, or a `RigidBody3D` with
`--moves`. Its origin is at its foot and its front is at +z, so put it on the ground as it is:

```sh
./bouldercat scene my_game main.tscn --edit '[{"add": "res://models/oak.tscn", "name": "Oak", "set": {"position": [4, 0, -2]}}]'
```

- For hundreds of trees or tufts of grass give the mesh to a `BcScatter`, as in `docs/open-worlds.md`: `scatter.mesh = load("res://models/oak.res")`.
- From far away the engine draws it with fewer triangles by itself. `triangles` in the answer is what it has close by.
- The shadows in the corners are in its colors. They cost nothing, also on a phone.
- Leaves and grass move in the wind. Their material is `mesh.surface_get_material()` with a `wind` in meters per second. In the `outside`
  of a `BcSky` they follow the weather, and get wet and white. For this the project needs `addons/bouldercat`; without it they stand still.
- You can walk into a `house`. `lamp`, `torch` and `campfire` glow and light nothing: add an `OmniLight3D`.

Real materials make a building look finished. `materials` in the answer says which parts can have one of their own, and `--use` puts
those of `./bouldercat texture` on it. A roof leans over, so its material needs `--moves`:

```sh
./bouldercat texture my_game textures/plaster --make plaster
./bouldercat texture my_game textures/roof --make roof --moves
./bouldercat model my_game models/house --make house --use wall=textures/plaster,roof=textures/roof
```

## A model of your own: the recipe

A recipe is a list of parts. This is a desk with a screen on it. Write it to `desk.json`, and make it with
`./bouldercat model my_game models/desk --recipe desk.json`:

```json
{"materials": {"screen": {"rough": 0.1, "glow": "#1d5fa8"}},
 "parts": [
  {"shape": "box", "size": [1.4, 0.05, 0.7], "at": [0, 0.74, 0], "round": 0.01, "color": "#b98d5a"},
  {"shape": "box", "size": [0.06, 0.72, 0.06], "at": [0.63, 0.36, 0.28], "mirror": "xz", "color": "#3a3d42"},
  {"at": [0, 0.765, -0.15], "parts": [
    {"shape": "cylinder", "radius": [0.12, 0.09], "height": 0.03, "at": [0, 0.015, 0], "color": "#24262a"},
    {"shape": "box", "size": [0.04, 0.2, 0.03], "at": [0, 0.12, -0.02], "color": "#24262a"},
    {"shape": "box", "size": [0.62, 0.38, 0.03], "at": [0, 0.35, 0], "round": 0.008, "color": "#24262a"},
    {"shape": "box", "size": [0.58, 0.33, 0.01], "at": [0, 0.355, 0.015], "color": "#7fb6e8", "material": "screen", "solid": false}]}]}
```

Lengths are in meters, y is up, and the ground is at y = 0. **`at` is the middle of a part, not its underside**, as with the meshes of
Godot. When a part hangs in the air, `model` warns with `part_floats`.

`recipe` in the answer is what a kind was made of, when it isn't too long. That is the easiest begin: make a `chair`, change its recipe
and give it back.

| `shape` | What it is | Its own fields |
|---|---|---|
| `box` | a plank, a wall, a stone | `size`, `round` (how far the edges are taken off), `taper` (0.5: half as wide at the top) |
| `cylinder` | a post, a wheel, a cone | `radius` or `[bottom, top]`, `height`, `sides`, `round` |
| `ball` | a head, and with `cuts` a rock | `radius` or `[x, y, z]`, `bumpy` (0 to 1), `bumps`, `cuts` (how many flat sides), `detail` (0 to 5) |
| `turned` | a pot, a barrel, a lamp post: a line that goes around | `line` of `[from the middle, height]`, `sides`, `ring` (a tire: the line is closed) |
| `plate` | a shape cut out of a board: a gable, an arrow, a star | `line` of `[x, y]` around it, `depth` |
| `tube` | a branch, a pipe, a rope | `line` of `[x, y, z]`, `radius` or a list of them, `sides`, `steps` (3: bent, without corners) |
| `leaves` | a ball of leaves | `radius`, `count`, `leaf` as `[length, width]`, `sway` |
| `fronds` | long leaves from a stem: grass, a fern, petals, the branches of a pine | `count`, `length`, `width`, `up` and `droop` in degrees, `bends`, `jagged`, `fold`, `begins`, `uneven`, `spread`, `rows` over a `height`, `sway` |

Every part can have:

| Field | What it does |
|---|---|
| `at`, `turn` | where its middle is, and how it is turned, in degrees around x, y and z |
| `color`, `vary` | one color, or a list from its underside to its top; how much lighter or darker each one may be, such as 0.1 |
| `repeat` | `{"count": 5, "step": [0.4, 0, 0]}` for a row, `{"count": 8}` for a ring around the middle, or a list of both |
| `mirror` | `"x"`, `"z"` or `"xz"`: also on the other side. For the four legs of a table |
| `parts` | instead of a shape: parts that belong together, to put, turn and repeat as one |
| `material` | a name from `materials`: `rough` and `metal` from 0 to 1, `glow` as a color, `clear` (1 is invisible), `sways` in the wind |
| `flat` | every triangle shows, as in a game of few polygons |
| `solid`, `shown` | false: not for the physics; not to be seen |

A box, cylinder or ball becomes that shape for the physics, and anything else a shape around its points without dents. Many small parts
make many shapes, so give a fence one box with `"shown": false`, and its boards `"solid": false`. The kinds do that too.

## Look at one scene

`shot` with `--scene` shows any scene, also one enemy or one model that has no camera: then the tool brings a camera, light and a
floor, and `seen_with` in the answer says so. Each next picture is from another side, so this goes all around it:

```sh
./bouldercat shot my_game --scene res://models/desk.tscn --at 0.1,0.2,0.3,0.4 --strip
```

A person or an animal with bones that moves can't be made this way. For those take a `.glb` from somewhere with a free license, and let
`BcMotion` move it: `docs/gameplay.md`.
