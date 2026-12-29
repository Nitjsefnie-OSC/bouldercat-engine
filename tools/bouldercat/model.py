"""Makes 3D things for a game: a tree, a crate, a house. A recipe of parts becomes a mesh, by runtime/build.gd, and a scene with
what the physics needs."""

from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path
from random import Random
from typing import Any

from . import engine, models, project as projects
from .result import REPO, Result, Stop, TemporaryFolder
from .texture import _COLOR, _fits, _number, _COUNT, _NUMBER, _ONE_COLOR, _YES

_PLACE, _SIZE, _LINE_2D, _LINE_3D, _RADIUS, _COLOR_OR_MORE, _TWO = "[x, y, z] in meters", "a number or [x, y, z], each more than 0", "a list of [x, y]", "a list of at least two [x, y, z]", "a number or [bottom, top], from 0", 'a color such as "#8a4b32", or a list of them from the bottom to the top', "a number or two of them"
_ANY = {"shape": "", "at": _PLACE, "turn": _PLACE, "repeat": "", "mirror": "", "solid": _YES, "shown": _YES, "color": _COLOR_OR_MORE, "vary": _NUMBER, "material": "", "flat": _YES}
SHAPES: dict[str, dict[str, str]] = {
    "box": {"size": _SIZE, "round": _NUMBER, "taper": _TWO},
    "cylinder": {"radius": _RADIUS, "height": _NUMBER, "round": _NUMBER, "sides": _COUNT},
    "ball": {"radius": _SIZE, "bumpy": _NUMBER, "bumps": _NUMBER, "cuts": _COUNT, "detail": _COUNT},
    "turned": {"line": _LINE_2D, "sides": _COUNT, "ring": _YES},
    "plate": {"line": _LINE_2D, "depth": _NUMBER},
    "tube": {"line": _LINE_3D, "radius": "", "sides": _COUNT, "steps": _COUNT},
    "leaves": {"radius": _SIZE, "count": _COUNT, "leaf": _TWO, "sway": _NUMBER},
    "fronds": {"count": _COUNT, "length": _TWO, "width": _NUMBER, "up": _TWO, "droop": _NUMBER, "bends": _COUNT, "jagged": _NUMBER, "fold": _NUMBER, "begins": _NUMBER, "uneven": _NUMBER, "spread": _NUMBER, "rows": _COUNT, "height": _NUMBER, "sway": _NUMBER},
}
_NEEDED = {"box": ["size"], "cylinder": ["radius", "height"], "ball": ["radius"], "turned": ["line"], "plate": ["line", "depth"], "tube": ["line", "radius"], "leaves": ["radius"], "fronds": ["count", "length", "width"]}
_MOST = {"sides": 64, "detail": 5, "steps": 12, "count": 3000, "rows": 60, "bends": 24, "cuts": 60}
_MATERIAL = {"rough": _NUMBER, "metal": _NUMBER, "glow": _ONE_COLOR, "clear": _NUMBER, "sways": _YES}


class Wrong(ValueError):
    """The model can't be built from this recipe. The message says why."""


def model(result: Result, project: Path, file: str, *, make: str, recipe: str, seed: int, count: int, color: str, use: str, moves: bool, given: str | None, timeout: float) -> None:
    if not make and not recipe:
        if file:
            raise Stop("usage", "What should the model be?", f"Pass --make with one of: {', '.join(models.KINDS)}. Or write a --recipe.", 2)
        result.data["can_make"] = {name: what for name, (what, _) in models.KINDS.items()}
        result.next.append(f'./bouldercat model "{project}" models/oak --make tree')
        return
    if make and recipe:
        raise Stop("usage", "--make and --recipe each make a model. Pass one of them.", exit_code=2)
    if color and not _COLOR.fullmatch(color):
        raise Stop("usage", f"'{color}' is no color.", 'Write it as "#8a4b32".', 2)
    if color and recipe:
        raise Stop("usage", "--color goes with --make. A recipe has its own colors.", exit_code=2)
    target = _target(project, file)
    targets = [target.with_name(f"{target.name}_{number + 1}") for number in range(count)] if count > 1 else [target]
    try:
        recipes = [_read(recipe) if recipe else _kind(make, seed + number, color) for number in range(count)]
        for made in recipes:
            check(made)
    except Wrong as e:
        raise Stop("bad_recipe", str(e), "'./bouldercat docs model recipe' shows what a recipe can have.", 2) from None
    path = engine.find(given)["path"]
    shader = project / "addons" / "bouldercat" / "leaves.gdshader"
    leaves = str(shader) if shader.is_file() else ""
    target.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryFolder() as folder:
        jobs = [{"recipe": made, "materials": {"leaves": {"sways": True}, **made.get("materials", {})}, "seed": seed + number, "moves": moves, "leaves": leaves, "file": str(Path(folder) / f"{number}.res")} for number, made in enumerate(recipes)]
        answers = _build(path, jobs, Path(folder), timeout)
        for answer in answers:
            if "wrong" in answer:
                raise Stop("bad_recipe", answer["wrong"], "'./bouldercat docs model recipe' shows what a recipe can have.", 2)
        used = [_used(project, use, answer["materials"]) for answer in answers]
        for number, one in enumerate(targets):
            one.with_suffix(".res").write_bytes((Path(folder) / f"{number}.res").read_bytes())
    result.data["made"] = make or "recipe"
    about = []
    for one, answer, materials in zip(targets, answers, used):
        mesh, scene = _name(project, one.with_suffix(".res")), _name(project, one.with_suffix(".tscn"))
        one.with_suffix(".tscn").write_text(_scene(one.name, mesh, answer, materials, moves), encoding="utf-8")
        about.append({"scene": scene, "mesh": mesh, "size": answer["size"], "triangles": answer["triangles"], "shapes": len(answer["solids"]), "materials": answer["materials"]})
        if answer["floats"]:
            result.problem("part_floats", f"Nothing holds up {'part' if len(answer['floats']) == 1 else 'the parts'} {', '.join(answer['floats'][:6])}.", file=scene, hint="The number is the place in 'parts' of the recipe. Its 'at' is the middle of the part, not its underside.", severity="warning")
        if answer["lowest"] > 0.05:
            result.problem("part_floats", f"The model begins {answer['lowest']:.2f} m above its origin.", file=scene, hint="Its foot belongs at y = 0, so that it stands on the ground where it is put.", severity="warning")
    result.data.update({"models": about} if count > 1 else about[0])
    _picture(result, path, project, target.name, [one["scene"] for one in about], max(answer["size"][0] for answer in answers), timeout)
    if count == 1 and len(text := json.dumps(recipes[0])) < 6000:
        result.data["recipe"] = text


def _target(project: Path, file: str) -> Path:
    if not file:
        raise Stop("usage", "What should the model be called?", "For example: ./bouldercat model my_game models/oak --make tree", 2)
    target = (project / file.removeprefix("res://")).resolve()
    if project not in target.parents:
        raise Stop("outside_project", f"{file} is outside the project.", exit_code=2)
    if target.suffix in (".tscn", ".res"):
        target = target.with_suffix("")
    if target.is_dir() or not re.fullmatch(r"[^.\"\\:@/%]+", target.name):
        raise Stop("usage", f"'{file}' can't be the name of a model.", "For example: models/oak. That gives the scene models/oak.tscn and the mesh models/oak.res.", 2)
    return target


def _name(project: Path, file: Path) -> str:
    return f"res://{file.relative_to(project).as_posix()}"


def _kind(kind: str, seed: int, color: str) -> dict[str, Any]:
    if kind not in models.KINDS:
        raise Stop("model_unknown", f"There is no model '{kind}'.", f"There are: {', '.join(models.KINDS)}. Or write a --recipe.", 2)
    return models.KINDS[kind][1](Random(seed), color)


def _read(given: str) -> dict[str, Any]:
    if not given.lstrip().startswith("{"):
        try:
            given = Path(given).expanduser().read_text(encoding="utf-8")
        except OSError as e:
            raise Wrong(f"The recipe is neither JSON nor a file that can be read: {e}") from None
    try:
        made = json.loads(given)
    except ValueError as e:
        raise Wrong(f"The recipe is no JSON: {e}") from None
    if not isinstance(made, dict):
        raise Wrong("A recipe is a JSON object with 'parts'.")
    return made


# --------------------------------------------------------------------------------------------------------------------------
# Recipes


def _numbers(value: Any, length: int) -> bool:
    return isinstance(value, list) and len(value) == length and all(map(_number, value))


def _is(value: Any, kind: str) -> bool:
    if kind == _PLACE:
        return _numbers(value, 3)
    if kind == _SIZE:
        return all(_number(v) and v > 0 for v in (value if isinstance(value, list) and len(value) == 3 else [value]))
    if kind == _RADIUS:
        both = value if isinstance(value, list) and len(value) == 2 else [value]
        return all(_number(v) and v >= 0 for v in both) and max(both) > 0
    if kind == _TWO:
        return _number(value) or _numbers(value, 2)
    if kind == _LINE_2D:
        return isinstance(value, list) and all(_numbers(v, 2) for v in value)
    if kind == _LINE_3D:
        return isinstance(value, list) and len(value) >= 2 and all(_numbers(v, 3) for v in value)
    if kind == _COLOR_OR_MORE:
        return all(_fits(v, _ONE_COLOR) for v in value) and 1 <= len(value) <= 16 if isinstance(value, list) else _fits(value, _ONE_COLOR)
    return _fits(value, kind)


def check(recipe: dict[str, Any]) -> None:
    """Every mistake is told in words, because an agent wrote it."""
    for unknown in recipe.keys() - {"parts", "materials"}:
        raise Wrong(f"A recipe has 'parts' and 'materials', and no '{unknown}'.")
    materials = recipe.get("materials", {})
    if not isinstance(materials, dict) or not all(isinstance(about, dict) for about in materials.values()):
        raise Wrong("'materials' has to be an object, such as {\"glass\": {\"rough\": 0.1}}.")
    for name, about in materials.items():
        _fields(f"Material '{name}'", about, _MATERIAL)
    _parts(recipe.get("parts"), "", {"", "leaves", *materials})


def _parts(parts: Any, above: str, materials: set[str]) -> None:
    if not isinstance(parts, list) or not 1 <= len(parts) <= 500 or not all(isinstance(part, dict) for part in parts):
        raise Wrong(f"'parts'{f' of part {above[:-1]}' if above else ''} has to be a list of 1 to 500 objects.")
    for number, part in enumerate(parts, 1):
        name = f"Part {above}{number}"
        if "parts" in part:
            _fields(name, part, {"parts": "", "at": _PLACE, "turn": _PLACE, "repeat": "", "mirror": ""})
            if above.count(".") > 5:
                raise Wrong(f"{name} is too deep: parts in parts go six deep.")
            _parts(part["parts"], f"{above}{number}.", materials)
        else:
            shape = part.get("shape")
            if shape not in SHAPES:
                raise Wrong(f"{name} has {f'the shape {shape!r}' if shape else 'no shape'}. There are: {', '.join(SHAPES)}. Or give it 'parts' of its own.")
            name += f" ({shape})"
            _fields(name, part, {**_ANY, **SHAPES[shape]})
            for field in _NEEDED[shape]:
                if field not in part:
                    raise Wrong(f"{name} needs '{field}'.")
            for field, most in _MOST.items():
                if part.get(field, 0) > most:
                    raise Wrong(f"'{field}' of {name[0].lower() + name[1:]} can be at most {most}.")
            _form(name, shape, part)
            if part.get("material", "") not in materials:
                raise Wrong(f"{name} has the material '{part['material']}', which isn't in 'materials' of the recipe.")
        for repeat in part["repeat"] if isinstance(part.get("repeat"), list) else [part["repeat"]] if "repeat" in part else []:
            if not isinstance(repeat, dict) or not _fits(repeat.get("count"), _COUNT) or repeat["count"] > 500:
                raise Wrong(f"'repeat' of {name[0].lower() + name[1:]} has to be {{\"count\": 4, \"step\": [0.5, 0, 0]}} for a row, or {{\"count\": 8}} for a ring around the middle.")
            _fields(f"'repeat' of {name}", repeat, {"count": _COUNT, "step": _PLACE, "turn": _NUMBER})
        if part.get("mirror", "x") not in ("x", "z", "xz"):
            raise Wrong(f"'mirror' of {name[0].lower() + name[1:]} has to be \"x\", \"z\" or \"xz\".")


def _form(name: str, shape: str, part: dict[str, Any]) -> None:
    line = part.get("line", [])
    if shape == "plate":
        if len(line) < 3 or _crosses(line):
            raise Wrong(f"'line' of {name[0].lower() + name[1:]} has to go around something: at least three corners, and it can't cross itself.")
    if shape == "turned" and (len(line) < 2 or any(point[0] < 0 for point in line) or not any(point[0] > 0 for point in line)):
        raise Wrong(f"'line' of {name[0].lower() + name[1:]} is a list of at least two [distance from the middle, height], and that distance can't be below 0.")
    if shape == "tube":
        radius = part["radius"]
        if not (_number(radius) and radius > 0 or isinstance(radius, list) and len(radius) >= 2 and all(_number(v) and v >= 0 for v in radius) and max(radius) > 0):
            raise Wrong(f"'radius' of {name[0].lower() + name[1:]} has to be a number, or a list of them from its begin to its end.")
        if any(a == b for a, b in zip(line, line[1:])):
            raise Wrong(f"'line' of {name[0].lower() + name[1:]} has the same point twice after each other.")
    for field in ("height", "depth", "width"):
        if field in part and not (part[field] > 0 or shape == "fronds" and field == "height" and part[field] == 0):
            raise Wrong(f"'{field}' of {name[0].lower() + name[1:]} has to be more than 0.")
    if part.get("sides", 3) < 3:
        raise Wrong(f"{name} needs at least 3 sides.")


def _crosses(line: list[list[float]]) -> bool:
    def side(a: list[float], b: list[float], c: list[float]) -> float:
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])

    edges = list(zip(line, [*line[1:], line[0]]))
    return any(side(a, b, c) * side(a, b, d) < 0 and side(c, d, a) * side(c, d, b) < 0 for i, (a, b) in enumerate(edges) for c, d in edges[i + 1:])


def _fields(name: str, given: dict[str, Any], known: dict[str, str]) -> None:
    for field, value in given.items():
        if field not in known:
            raise Wrong(f"{name} has no '{field}'. It can have: {', '.join(known)}.")
        if known[field] and not _is(value, known[field]):
            raise Wrong(f"'{field}' of {name[0].lower() + name[1:]} has to be {known[field]}. It is {json.dumps(value)}.")


# --------------------------------------------------------------------------------------------------------------------------
# Files


def _build(path: str, jobs: list[dict[str, Any]], place: Path, timeout: float) -> list[dict[str, Any]]:
    (place / "jobs.json").write_text(json.dumps(jobs), encoding="utf-8")
    try:
        done = engine.work([path, "--headless", "--script", str(REPO / "runtime" / "build.gd"), "--", str(place / "jobs.json"), str(place / "answers.json")], timeout, place)
    except subprocess.TimeoutExpired:
        raise Stop("timeout", f"Building took longer than {timeout:.0f} seconds.", "Make the recipe smaller or pass a longer --timeout.", 1) from None
    if not (place / "answers.json").is_file():
        raise Stop("model_failed", f"The model wasn't built: {(done.stderr or done.stdout).decode('utf-8', 'replace').strip()[-600:]}", exit_code=1)
    return json.loads((place / "answers.json").read_text(encoding="utf-8"))


def _used(project: Path, use: str, materials: list[str]) -> dict[int, str]:
    """wall=textures/wall.tres: which surface of the mesh gets which material of the project."""
    used = {}
    for pair in filter(None, (one.strip() for one in use.split(","))):
        name, _, file = pair.partition("=")
        file = file.removeprefix("res://")
        file += "" if file.endswith((".tres", ".res", ".material")) else ".tres"
        if name not in materials:
            raise Stop("usage", f"This model has no material '{name}'.", f"It has: {', '.join(repr(m) for m in materials)}. Such as --use {materials[0]}=textures/wall.tres", 2)
        if not (project / file).is_file():
            raise Stop("usage", f"There is no {file} in the project.", f'./bouldercat texture "{project}" {file} --make brick', 2)
        used[materials.index(name)] = f"res://{file}"
    return used


def _scene(name: str, mesh: str, answer: dict[str, Any], used: dict[int, str], moves: bool) -> str:
    """The body, what is seen of it, and what the physics sees."""
    solids = answer["solids"]
    files = [f'[ext_resource type="ArrayMesh" path="{mesh}" id="1"]', *(f'[ext_resource type="Material" path="{file}" id="{number}"]' for number, file in enumerate(used.values(), 2))]
    shapes, nodes = [], []
    for number, solid in enumerate(solids, 1):
        kind = solid["kind"]
        if kind == "box":
            shapes += [f'[sub_resource type="BoxShape3D" id="{number}"]', f"size = Vector3({_text(solid['size'])})", ""]
        elif kind == "cylinder":
            shapes += [f'[sub_resource type="CylinderShape3D" id="{number}"]', f"height = {solid['height']:g}", f"radius = {solid['radius']:g}", ""]
        elif kind == "ball":
            shapes += [f'[sub_resource type="SphereShape3D" id="{number}"]', f"radius = {solid['radius']:g}", ""]
        else:
            shapes += [f'[sub_resource type="ConvexPolygonShape3D" id="{number}"]', f"points = PackedVector3Array({_text(solid['points'])})", ""]
        nodes += [f'[node name="Shape{number if len(solids) > 1 else ""}" type="CollisionShape3D" parent="."]', *([f"transform = Transform3D({_text(solid['at'])})"] if "at" in solid else []), f'shape = SubResource("{number}")', ""]
    kind = "RigidBody3D" if moves and solids else "StaticBody3D" if solids else "Node3D"
    # About what a wooden thing of this size weighs that isn't solid all through.
    size = answer["size"]
    weight = [f"mass = {max(round(size[0] * size[1] * size[2] * 60, 2), 0.05):g}"] if kind == "RigidBody3D" else []
    head = f"[gd_scene load_steps={len(files) + len(solids) + 1} format=3]"
    looks = [f'surface_material_override/{surface} = ExtResource("{number}")' for number, surface in enumerate(used, 2)]
    title = "".join(word[:1].upper() + word[1:] for word in re.split(r"[\s_-]+", name))
    return "\n".join([head, "", *files, "", *shapes, f'[node name="{title}" type="{kind}"]', *weight, "", '[node name="Mesh" type="MeshInstance3D" parent="."]', 'mesh = ExtResource("1")', *looks, "", *nodes])


def _text(numbers: list[float]) -> str:
    return ", ".join(f"{v:g}" for v in numbers)


def _picture(result: Result, path: str, project: Path, name: str, scenes: list[str], wide: float, timeout: float) -> None:
    """From two sides. Without a screen there is no picture, and still a model."""
    seen, picture, row = Result("shot"), projects.output_folder(project) / f"{name}.png", projects.output_folder(project) / "row.tscn"
    if len(scenes) > 1:  # Next to each other.
        files = [f'[ext_resource type="PackedScene" path="{scene}" id="{number}"]' for number, scene in enumerate(scenes)]
        nodes = [f'[node name="N{number}" parent="." instance=ExtResource("{number}")]\ntransform = Transform3D(1, 0, 0, 0, 1, 0, 0, 0, 1, {number * wide * 1.15:g}, 0, 0)\n' for number in range(len(scenes))]
        row.write_text("\n".join([f"[gd_scene load_steps={len(files) + 1} format=3]", "", *files, "", '[node name="Row" type="Node3D"]', "", *nodes]), encoding="utf-8")
    try:
        projects.shot(seen, path, project, moments=[0.05, 0.1] if len(scenes) == 1 else [0.05], strip=len(scenes) == 1, output=str(picture), size="640x640" if len(scenes) == 1 else "1280x480", scene=scenes[0] if len(scenes) == 1 else _name(project, row), seed=1, renderer="", timeout=timeout)
    except Stop as e:
        result.problem("no_picture", f"The model is there, but no picture of it could be made. {e.message}", hint=e.hint, severity="warning")
        return
    finally:
        row.unlink(missing_ok=True)
    result.problems += [p for p in seen.problems if p["severity"] == "error"]
    if seen.data.get("pictures"):
        result.data["picture"] = seen.data["pictures"][0]["path"]
        result.next.append("Look at data.picture: it shows " + ("the model from the front and from behind." if len(scenes) == 1 else "them next to each other."))
