"""Makes small pictures with large points for a 2D game: people, animals, monsters and things that move, or what somebody drew as
text. Writes the picture, the animations and a scene. Needs no engine: pixels.py draws."""

from __future__ import annotations

import copy
import json
import math
import re
from collections import Counter
from pathlib import Path
from typing import Any

from . import pixels, project as projects, sprites, things
from .pixels import CLEAR, Color, Picture
from .result import Result, Stop
from .scenes import near

VIEWS = {"side": 1, "above": 4, "corner": 8}
_ABOVE = {"side": 0, "above": 38, "corner": 30}  # Degrees.
_WAYS = ("down", "down_right", "right", "up_right", "up", "up_left", "left", "down_left")
_SIGNS = "abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
_COLOR = re.compile(r"#(?:[0-9a-fA-F]{3}|[0-9a-fA-F]{6}|[0-9a-fA-F]{8})")
_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_-]*")
_LONG = 6000
_SHAPES = {"ball": {"radius"}, "tube": {"line", "radius"}, "box": {"size"}, "flat": {"line"}, "points": {"size", "faces"}}
_NEEDS = {"tube": "line", "box": "size", "flat": "line"}
_ANY_PART = {"shape", "at", "turn", "color", "mirror", "joined", "name", "on"}
_ON = ("body", "head", "right hand", "left hand")


class Wrong(ValueError):
    """The recipe can't be drawn. The message says why."""


def sprite(result: Result, project: Path, file: str, *, make: str, recipe: str, read: bool, clips: list[str], view: str, seed: int, count: int, size: int, color: str, palette: str, outline: str, frame: str) -> None:
    if read:
        _read(result, project, file, clips, frame)
        return
    if not make and not recipe:
        if file:
            raise Stop("usage", "What should be drawn?", f"Pass --make with one of: {', '.join([*sprites.KINDS, *things.THINGS])}. Or write a --recipe.", 2)
        result.data["can_make"] = {"figures": {name: what or "walks" for name, (what, _) in sprites.KINDS.items()}, "things": {name: what for name, (what, *_) in things.THINGS.items()}}
        result.next.append(f'./bouldercat sprite "{project}" sprites/hero --make hero')
        return
    if make and recipe:
        raise Stop("usage", "--make and --recipe each make a sprite. Pass one of them.", 'A recipe can begin with one of the kinds: {"make": "hero", ...}.', 2)
    for given, name in ((color, "--color"), ("" if outline in ("dark", "none") else outline, "--outline")):
        if given and not _COLOR.fullmatch(given):
            raise Stop("usage", f"{name}: '{given}' is no color.", 'Write it as "#8a4b32".', 2)
    if wrong := next((c for c in palette.split(",") if palette and not _COLOR.fullmatch(c.strip())), None):
        raise Stop("usage", f"--palette: '{wrong}' is no color.", "Such as '#0f380f,#306230,#8bac0f,#9bbc0f'.", 2)
    target = _target(project, file)
    targets = [target.with_name(f"{target.name}_{number + 1}") for number in range(count)] if count > 1 else [target]
    made = []
    try:
        given = _given(recipe) if recipe else {"make": make}
        for number, one in enumerate(targets):
            whole = _whole(given, seed + number, color)
            check(whole)
            frames, about = _frames(whole, clips, view, seed + number, size / 32, outline)
            if palette:
                colors = [pixels.color(c.strip()) for c in palette.split(",")]
                nearest: dict[Color, Color] = {c: min(colors, key=lambda other: pixels.distance(c, other)) for clip in frames.values() for f in clip["frames"] for c in set(f.points) if c[3]}
                for clip in frames.values():
                    clip["frames"] = [Picture(f.width, f.height, [nearest.get(c, c) for c in f.points]) for f in clip["frames"]]
            made.append((one, whole, frames, about))
    except Wrong as e:
        raise Stop("bad_recipe", str(e), "'./bouldercat docs sprite recipe' shows what a recipe can have.", 2) from None
    answers = [_write(project, one, frames, about) for one, _, frames, about in made]
    result.data["made"] = make or "recipe"
    result.data.update({"sprites": answers} if count > 1 else answers[0])
    for (_, whole, frames, _), answer in zip(made, answers):
        if "clips" in whole and "parts" not in whole:
            _doubts(result, frames, answer["scene"])
    preview = projects.output_folder(project) / f"{target.name}.png"
    preview.write_bytes(pixels.png(_preview([frames for _, _, frames, _ in made])))
    result.data["picture"] = str(preview)
    if count == 1:
        result.data["recipe"] = _short(project, target.name, made[0][1])
    scene = answers[0]["scene"]
    name = _title(targets[0].name)
    result.next += ["Look at data.picture: it shows every clip, one in each row.", f'./bouldercat scene "{project}" main.tscn --edit \'[{{"add": "{scene}", "name": "{name}"}}]\'']


def _target(project: Path, file: str) -> Path:
    if not file:
        raise Stop("usage", "What should the sprite be called?", "For example: ./bouldercat sprite my_game sprites/hero --make hero", 2)
    target = (project / file.removeprefix("res://")).resolve()
    if project not in target.parents:
        raise Stop("outside_project", f"{file} is outside the project.", exit_code=2)
    if target.suffix in (".png", ".tres", ".tscn"):
        target = target.with_suffix("")
    if target.is_dir() or not re.fullmatch(r"[^.\"\\:@/%]+", target.name):
        raise Stop("usage", f"'{file}' can't be the name of a sprite.", "For example: sprites/hero. That gives sprites/hero.png, .tres and .tscn.", 2)
    return target


def _title(name: str) -> str:
    return "".join(word[:1].upper() + word[1:] for word in re.split(r"[\s_-]+", name))


def _short(project: Path, name: str, recipe: dict[str, Any]) -> str:
    text = json.dumps(recipe)
    if len(text) <= _LONG:
        return text
    file = projects.output_folder(project) / f"{name}.json"  # --recipe takes a file too.
    file.write_text(_lines(recipe), encoding="utf-8")
    return str(file)


def _lines(recipe: dict[str, Any]) -> str:
    """A drawing with each row on a line of its own, so that it looks like what it is."""
    text = json.dumps(recipe, indent=1)
    return re.sub(r"\[\s*((?:-?[\d.]+,\s*)*-?[\d.]+)\s*\]", lambda m: "[" + re.sub(r"\s+", " ", m[1]) + "]", text)


# --------------------------------------------------------------------------------------------------------------------------
# Recipes


def _given(text: str) -> dict[str, Any]:
    if not text.lstrip().startswith("{"):
        try:
            text = Path(text).expanduser().read_text(encoding="utf-8")
        except OSError as e:
            raise Wrong(f"The recipe is neither JSON nor a file that can be read: {e}") from None
    try:
        made = json.loads(text)
    except ValueError as e:
        raise Wrong(f"The recipe is no JSON: {e}") from None
    if not isinstance(made, dict):
        raise Wrong("A recipe is a JSON object.")
    return made


def _whole(given: dict[str, Any], seed: int, main: str) -> dict[str, Any]:
    """A recipe with "make" begins with one of the kinds, and changes that."""
    recipe = copy.deepcopy(given)
    if (kind := recipe.pop("make", None)) is not None:
        if kind in things.THINGS:
            if more := recipe.keys() - {"colors"}:
                raise Wrong(f"Next to a thing such as '{kind}' a recipe can only have 'colors', and no '{min(more)}'.")
            recipe = {"thing": kind, "colors": recipe.get("colors", {})}
        elif kind in sprites.KINDS:
            base = copy.deepcopy(sprites.KINDS[kind][1])
            if not isinstance(recipe.get("colors", {}), dict):
                raise Wrong("'colors' has to be an object, such as {\"shirt\": \"#3b6fc4\"}.")
            recipe = {**base, **recipe, "colors": {**base["colors"], **recipe.get("colors", {})}}
        else:
            raise Stop("sprite_unknown", f"There is no sprite '{kind}'.", f"{_meant(str(kind), [*sprites.KINDS, *things.THINGS])}There are: {', '.join([*sprites.KINDS, *things.THINGS])}. Or write a --recipe.", 2)
    if "figure" in recipe and recipe["figure"] in sprites.FIGURES:
        if not isinstance(recipe.setdefault("colors", {}), dict):
            raise Wrong("'colors' has to be an object, such as {\"shirt\": \"#3b6fc4\"}.")
        recipe = sprites.chosen(recipe, seed)
        if main:
            recipe["colors"][{"person": "shirt", "animal": "coat"}.get(recipe["figure"], "body")] = main
    elif main and "thing" in recipe:
        recipe["colors"]["main"] = main
    elif main:
        raise Wrong("--color goes with one of the kinds. In a recipe of your own the colors are yours.")
    return recipe


def _is_numbers(value: Any, count: int) -> bool:
    return isinstance(value, (list, tuple)) and len(value) == count and all(isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and abs(v) < 1000 for v in value)


def _is_number(value: Any) -> bool:
    return _is_numbers([value], 1)


def check(recipe: dict[str, Any]) -> None:
    """Every mistake is told in words, because an agent wrote it."""
    colors = recipe.get("colors", {})
    if not isinstance(colors, dict) or not all(isinstance(c, str) and _COLOR.fullmatch(c) for c in colors.values()):
        raise Wrong("'colors' has to be an object with names and colors, such as {\"shirt\": \"#3b6fc4\"}.")
    if "thing" in recipe:
        if recipe["thing"] not in things.THINGS:
            raise Wrong(f"There is no thing '{recipe['thing']}'.")
        _known("colors", colors, {**sprites.ALWAYS, **things.THINGS[recipe["thing"]][4]})
    elif "figure" in recipe:
        if recipe["figure"] not in sprites.FIGURES:
            raise Wrong(f"There is no figure {json.dumps(recipe['figure'])}. There are: {', '.join(sprites.FIGURES)}.")
        _, fields, _, _, own = sprites.FIGURES[recipe["figure"]]
        _known("colors", colors, {**sprites.ALWAYS, **own})
        for name, value in recipe.items():
            if name in ("figure", "colors") or name == "parts" and recipe["figure"] == "person":
                continue
            if name not in fields:
                raise Wrong(f"A {recipe['figure']} has no '{name}'. It can have: {', '.join([*fields, 'colors'])}{', parts' if recipe['figure'] == 'person' else ''}.")
            kind = fields[name]
            if isinstance(kind, tuple) and value not in kind:
                raise Wrong(f"'{name}' has to be one of: {', '.join(kind)}. It is {json.dumps(value)}.")
            if kind is bool and not isinstance(value, bool):
                raise Wrong(f"'{name}' has to be true or false. It is {json.dumps(value)}.")
            if kind is float and not (_is_number(value) and 0.2 <= value <= 3):
                raise Wrong(f"'{name}' has to be a number from 0.2 to 3, where 1 is as usual. It is {json.dumps(value)}.")
            if kind is int and not (isinstance(value, int) and not isinstance(value, bool) and 0 <= value <= 8):
                raise Wrong(f"'{name}' has to be a whole number from 0 to 8. It is {json.dumps(value)}.")
        _check_parts(recipe.get("parts", []), {**sprites.ALWAYS, **own, **colors}, True)
    elif "parts" in recipe:
        _known("the recipe", recipe, {"parts", "colors", "clips"})
        _check_parts(recipe["parts"], colors, False)
        _check_moves(recipe.get("clips", {}), {part.get("name") for part in recipe["parts"]})
    elif "clips" in recipe:
        _check_drawing(recipe)
    else:
        raise Wrong("A recipe has one of: 'make' (one of the kinds), 'figure', 'parts' (balls, tubes, boxes and flat pieces), or 'clips' with a drawing in text.")


def _meant(name: str, known: Any) -> str:
    return f"Did you mean '{close}'? " if (close := near(name, known)) else ""


def _known(where: str, given: Any, known: Any) -> None:
    for name in given:
        if name not in known:
            raise Wrong(f"There is no '{name}' in {where}. {_meant(name, known)}It can have: {', '.join(sorted(known))}.")


def _check_parts(parts: Any, colors: dict[str, str], on_person: bool) -> None:
    if not isinstance(parts, list) or len(parts) > 300 or not all(isinstance(part, dict) for part in parts) or not (parts or on_person):
        raise Wrong("'parts' has to be a list of 1 to 300 objects.")
    for number, part in enumerate(parts, 1):
        shape = part.get("shape")
        if shape not in _SHAPES:
            raise Wrong(f"Part {number} has the shape {json.dumps(shape)}. There are: {', '.join(_SHAPES)}.")
        where = f"part {number} ({shape})"
        _known(where, part, _ANY_PART | _SHAPES[shape])
        if shape in _NEEDS and _NEEDS[shape] not in part:
            raise Wrong(f"{where.capitalize()} needs '{_NEEDS[shape]}'.")
        used = part.get("color")
        if not isinstance(used, str) or used not in colors and not _COLOR.fullmatch(used):
            raise Wrong(f"'color' of {where} has to be a color such as \"#8a4b32\", or a name from 'colors'. It is {json.dumps(used)}.")
        for name in ("at", "turn", "faces"):
            if name in part and not _is_numbers(part[name], 3):
                raise Wrong(f"'{name}' of {where} has to be [x, y, z]. It is {json.dumps(part[name])}.")
        if shape == "box" and not (_is_numbers(part["size"], 3) and min(part["size"]) > 0):
            raise Wrong(f"'size' of {where} has to be [width, height, depth].")
        if shape == "points" and not (_is_numbers(part.get("size", [1, 1]), 2) and all(isinstance(v, int) and 1 <= v <= 16 for v in part.get("size", [1, 1]))):
            raise Wrong(f"'size' of {where} has to be [across, down], two whole numbers from 1 to 16.")
        if "line" in part and not (isinstance(part["line"], list) and len(part["line"]) >= (3 if shape == "flat" else 2) and all(_is_numbers(p, 3) for p in part["line"])):
            raise Wrong(f"'line' of {where} has to be a list of {'three' if shape == 'flat' else 'two'} or more places, each [x, y, z].")
        radius = part.get("radius", 1.0)
        if not (_is_number(radius) and radius > 0 or shape == "ball" and _is_numbers(radius, 3) and min(radius) > 0 or shape == "tube" and isinstance(radius, list) and 2 <= len(radius) <= 50 and all(_is_number(r) and r >= 0 for r in radius)):
            raise Wrong(f"'radius' of {where} has to be a number above 0, or {'[x, y, z]' if shape == 'ball' else 'a list of them along the line'}. It is {json.dumps(radius)}.")
        if part.get("mirror", "x") != "x":
            raise Wrong(f"'mirror' of {where} can only be \"x\": also on the other side.")
        if "on" in part and (not on_person or part["on"] not in _ON):
            raise Wrong(f"'on' of {where} has to be one of: {', '.join(_ON)}." if on_person else f"'on' of {where} only goes with a figure that is a person.")


def _check_clip(name: str, clip: Any) -> None:
    if not _NAME.fullmatch(name):
        raise Wrong(f"'{name}' can't be the name of a clip. Use letters, digits and _, such as walk.")
    if not isinstance(clip, dict):
        raise Wrong(f"Clip '{name}' has to be an object with 'frames'.")
    if not (_is_number(clip.get("fps", 8)) and 0.1 <= clip.get("fps", 8) <= 60):
        raise Wrong(f"'fps' of '{name}' has to be a number from 0.1 to 60.")
    if not isinstance(clip.get("loop", True), bool):
        raise Wrong(f"'loop' of '{name}' has to be true or false.")


def _check_moves(clips: Any, names: set[str | None]) -> None:
    if not isinstance(clips, dict):
        raise Wrong("'clips' has to be an object, such as {\"idle\": {\"frames\": 6, \"moves\": [{\"move\": [0, 1, 0]}]}}.")
    for name, clip in clips.items():
        _check_clip(name, clip)
        _known(f"clip '{name}'", clip, {"frames", "fps", "loop", "moves"})
        if not isinstance(clip.get("frames", 6), int) or not 1 <= clip.get("frames", 6) <= 60:
            raise Wrong(f"'frames' of '{name}' has to be a whole number from 1 to 60: how many pictures.")
        if not isinstance(clip.get("moves", []), list) or not all(isinstance(m, dict) for m in clip.get("moves", [])):
            raise Wrong(f"'moves' of '{name}' has to be a list of objects.")
        for move in clip.get("moves", []):
            _known(f"a move of '{name}'", move, {"parts", "turn", "move", "around", "how", "shift"})
            if "parts" in move and move["parts"] not in names:
                raise Wrong(f"A move of '{name}' is for the parts '{move['parts']}', but no part has that 'name'.")
            if move.get("how", "swing") not in ("swing", "round", "once"):
                raise Wrong(f"'how' of a move of '{name}' has to be swing (there and back), round (goes on, for a whole turn) or once (from 0 to all of it).")
            if any(key in move and not _is_numbers(move[key], 3) for key in ("turn", "move", "around")) or not _is_number(move.get("shift", 0.0)):
                raise Wrong(f"'turn', 'move' and 'around' of a move of '{name}' have to be [x, y, z], and 'shift' a number.")


def _check_drawing(recipe: dict[str, Any]) -> None:
    _known("the recipe", recipe, {"clips", "colors", "mirror", "outline", "feet"})
    colors, clips = recipe.get("colors", {}), recipe["clips"]
    if any(len(sign) != 1 or sign in ". " for sign in colors):
        raise Wrong("In a drawing every color has one sign, such as {\"k\": \"#1a1c2c\"}. A dot is see-through.")
    if not isinstance(clips, dict) or not clips:
        raise Wrong("'clips' has to be an object, such as {\"idle\": {\"fps\": 4, \"frames\": [[\"..kk..\", \".kwwk.\"]]}}.")
    if not isinstance(recipe.get("mirror", False), bool):
        raise Wrong("'mirror' of a drawing has to be true or false.")
    if not (recipe.get("outline", "none") in ("dark", "none") or isinstance(recipe.get("outline"), str) and _COLOR.fullmatch(recipe["outline"])):
        raise Wrong("'outline' has to be \"dark\", \"none\" or a color.")
    if "feet" in recipe and not _is_numbers(recipe["feet"], 2):
        raise Wrong("'feet' has to be [across, down]: which point of a frame stands on the ground.")
    size: tuple[int, int, str] | None = None
    for name, clip in clips.items():
        _check_clip(name, clip)
        _known(f"clip '{name}'", clip, {"frames", "fps", "loop"})
        frames = clip.get("frames")
        if not isinstance(frames, list) or not 1 <= len(frames) <= 200:
            raise Wrong(f"'frames' of '{name}' has to be a list of 1 to 200 drawings.")
        for number, rows in enumerate(frames, 1):
            where = f"frame {number} of '{name}'"
            if not isinstance(rows, list) or not rows or not all(isinstance(row, str) for row in rows):
                raise Wrong(f"{where.capitalize()} has to be a list of rows, each a text with one sign for each point.")
            wide = Counter(map(len, rows)).most_common(1)[0][0]
            for at, row in enumerate(rows, 1):
                if len(row) != wide:
                    raise Wrong(f"Row {at} of {where} has {len(row)} signs, and the others have {wide}: \"{row}\".")
                if odd := next((sign for sign in row if sign not in colors and sign not in ". "), None):
                    raise Wrong(f"Row {at} of {where} has the sign '{odd}', and 'colors' has no such color.")
            if not 1 <= wide <= 512 or len(rows) > 512:
                raise Wrong(f"{where.capitalize()} is too large. The most is 512 by 512 points.")
            if size and size[:2] != (wide, len(rows)):
                raise Wrong(f"{where.capitalize()} is {wide} by {len(rows)}, and {size[2]} is {size[0]} by {size[1]}. All frames need the same size.")
            size = size or (wide, len(rows), where)


# --------------------------------------------------------------------------------------------------------------------------
# Pictures


def _materials(colors: dict[str, str], own: dict[str, str]) -> dict[str, list[Color]]:
    """What has no color of its own takes that of what it belongs to."""
    whole = {**sprites.ALWAYS, **own, **colors}
    main = whole.get(next(iter(own)), "#888888") if own else "#888888"
    like = {"feet": "coat", "head": "coat", "legs": "body", "wings": "body", "belly": "body", "fins": "body"}
    return {name: pixels.tones(pixels.color(value or whole.get(like.get(name, "")) or main)) for name, value in whole.items()}


def _parts(parts: list[dict[str, Any]], colors: dict[str, str], materials: dict[str, list[Color]]) -> list[dict[str, Any]]:
    """Points have the color itself, and everything else has a material, of which this makes the ones that aren't there yet."""
    for part in parts:
        if part["color"] not in materials:
            materials[part["color"]] = pixels.tones(pixels.color(part["color"]))
    return [{**part, "color": colors.get(part["color"]) or part["color"]} if part["shape"] == "points" else part for part in parts]


def _frames(recipe: dict[str, Any], wanted: list[str], view: str, seed: int, scale: float, outline: str) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """Every clip with its pictures, all of one size, and where the feet are in them."""
    if "clips" in recipe and "parts" not in recipe:
        return _drawn(recipe, wanted)
    ways = VIEWS[view] if "figure" in recipe or "parts" in recipe and view == "corner" else 1
    if "figure" in recipe:
        draw_it, _, there, side, own = sprites.FIGURES[recipe["figure"]]
        materials = _materials(recipe["colors"], own)
        recipe = {**recipe, "parts": _parts(recipe.get("parts", []), {**sprites.ALWAYS, **own, **recipe["colors"]}, materials)}
        plan = {name: (name, *sprites.CLIPS[name]) for name in there}
        # Two pictures are at the two ends of a wave, and not both in the middle of it.
        figure = lambda clip, t: draw_it(recipe, clip, t + 0.25 if clip == "fall" else t)  # noqa: E731
    elif "thing" in recipe:
        _, _, names, side, own = things.THINGS[recipe["thing"]]
        materials, scale = _materials(recipe["colors"], own), scale * things.LARGER.get(recipe["thing"], 1.0)
        plan = {name: (name, *(sprites.CLIPS[motion] if motion else (1, 5.0, True))) for name, motion in names.items()}
        figure = lambda clip, t: things.figure(recipe["thing"], clip, t, seed)  # noqa: E731
    else:
        side, own = (0, 0), {}
        materials = {name: pixels.tones(pixels.color(c)) for name, c in recipe.get("colors", {}).items()}
        parts = _parts(recipe["parts"], recipe.get("colors", {}), materials)
        given = recipe.get("clips") or {"idle": {"frames": 1}}
        plan = {name: (name, clip.get("frames", 6), clip.get("fps", 8), clip.get("loop", True)) for name, clip in given.items()}
        figure = lambda clip, t: sprites.build(parts, given[clip].get("moves"), t)  # noqa: E731
    if unknown := next((name for name in wanted if name not in plan), None):
        raise Stop("usage", f"There is no clip '{unknown}'.", f"There are: {', '.join(plan)}.", 2)
    wide, high = round(112 * scale), round(88 * scale)
    feet = (wide // 2, high - round(28 * scale))
    result: dict[str, dict[str, Any]] = {}
    for name in wanted or plan:
        clip, count, fps, loop = plan[name]
        for number in range(ways):
            way = _WAYS[number * (8 // ways)] if ways > 1 else ""
            turn, tilt = (side if view == "side" else (45.0 * _WAYS.index(way) if way else 0 if view == "above" or "figure" in recipe else 45, _ABOVE[view]))
            pictures = []
            for i in range(count):
                t = i / count if loop else i / max(count - 1, 1)
                pictures.append(pixels.draw(figure(clip, t), materials, wide, high, scale=scale, turn=math.radians(turn), tilt=math.radians(tilt), feet=feet, outline=outline))
            result[f"{name}_{way}" if way else name] = {"frames": pictures, "fps": fps, "loop": loop}
    return _cropped(result, feet)


def _cropped(clips: dict[str, dict[str, Any]], feet: tuple[int, int]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    """As small as fits all of them, with the feet in the middle, so that a sprite can be flipped."""
    boxes = [box for clip in clips.values() for picture in clip["frames"] if (box := picture.box())]
    if not boxes:
        raise Wrong("There is nothing to see in it.")
    half = max(max(feet[0] - x, x + w - feet[0]) for x, _, w, _ in boxes)
    half += half % 2
    top, bottom = min(y for _, y, _, _ in boxes), max(y + h for _, y, _, h in boxes)
    bottom += (bottom - top) % 2
    for clip in clips.values():
        clip["frames"] = [picture.cut(feet[0] - half, top, half * 2, bottom - top) for picture in clip["frames"]]
    return clips, {"feet": [half, feet[1] - top]}


def _drawn(recipe: dict[str, Any], wanted: list[str]) -> tuple[dict[str, dict[str, Any]], dict[str, Any]]:
    colors = {sign: pixels.color(c) for sign, c in recipe.get("colors", {}).items()}
    if unknown := next((name for name in wanted if name not in recipe["clips"]), None):
        raise Stop("usage", f"There is no clip '{unknown}'.", f"There are: {', '.join(recipe['clips'])}.", 2)
    result, line = {}, recipe.get("outline", "none")
    for name, clip in recipe["clips"].items():
        if wanted and name not in wanted:
            continue
        pictures = []
        for rows in clip["frames"]:
            rows = [row + row[::-1] for row in rows] if recipe.get("mirror") else rows
            if line != "none":  # Room for the line.
                rows = ["." * (len(rows[0]) + 2), *(f".{row}." for row in rows), "." * (len(rows[0]) + 2)]
            picture = Picture(len(rows[0]), len(rows), [colors.get(sign, CLEAR) for row in rows for sign in row])
            if line != "none":
                pixels.around(picture, None if line == "dark" else pixels.color(line))
            pictures.append(picture)
        result[name] = {"frames": pictures, "fps": clip.get("fps", 8), "loop": clip.get("loop", True)}
    first = next(iter(result.values()))["frames"][0]
    if "feet" in recipe:
        across, down = recipe["feet"]
        feet = [across + (line != "none"), down + (line != "none")]
    else:
        boxes = [box for clip in result.values() for picture in clip["frames"] if (box := picture.box())]
        if not boxes:
            raise Wrong("There is nothing to see in it: all points are see-through.")
        feet = [first.width / 2, max(y + h for _, y, _, h in boxes)]
    return result, {"feet": feet}


def _doubts(result: Result, clips: dict[str, dict[str, Any]], scene: str) -> None:
    """What is probably a mistake in a drawing. Who drew it can't always see it."""
    def warn(code: str, message: str, hint: str) -> None:
        result.problem(code, message, severity="warning", file=scene, hint=hint)

    for name, clip in clips.items():
        frames: list[Picture] = clip["frames"]
        for number, picture in enumerate(frames, 1):
            if picture.box() is None:
                warn("sprite_empty", f"Frame {number} of '{name}' is empty.", "Leave it out, or draw it.")
                continue
            loose = [(x, y) for y in range(picture.height) for x in range(picture.width) if picture.get(x, y)[3] and not any(picture.get(x + i, y + j)[3] for i in (-1, 0, 1) for j in (-1, 0, 1) if i or j)]
            if 0 < len(loose) <= 3:
                warn("sprite_loose_point", f"Frame {number} of '{name}' has {'a point' if len(loose) == 1 else f'{len(loose)} points'} that nothing touches: {', '.join(f'column {x + 1} of row {y + 1}' for x, y in loose)}.", "Take it out if it isn't meant as a spark or a star.")
        if len(frames) > 1 and all(f.points == frames[0].points for f in frames):
            warn("sprite_stands_still", f"All {len(frames)} frames of '{name}' are the same.", "Then one is enough, or change them.")
        boxes = [box for f in frames if (box := f.box())]
        grounds = [y + h for _, y, _, h in boxes]
        if name.split("_")[0] in ("idle", "walk", "run") and len(set(grounds)) > 1:
            odd = Counter(grounds).most_common()[-1][0]
            warn("sprite_jumps", f"The feet in '{name}' are not at the same height: in frame {grounds.index(odd) + 1} the lowest point is in row {odd}, in most in row {Counter(grounds).most_common(1)[0][0]}.", "One foot always stands on the ground, so let the body go up and down instead.")
    colors = {c for clip in clips.values() for f in clip["frames"] for c in f.points if c[3]}
    if len(colors) > 40:
        warn("sprite_many_colors", f"It has {len(colors)} colors. Drawings with large points look better with 8 to 24.", "Pass --palette with the colors of the game.")


# --------------------------------------------------------------------------------------------------------------------------
# Files


def _write(project: Path, target: Path, clips: dict[str, dict[str, Any]], about: dict[str, Any]) -> dict[str, Any]:
    first = next(iter(clips.values()))["frames"][0]
    wide, high = first.width, first.height
    sheet = Picture(wide * max(len(clip["frames"]) for clip in clips.values()), high * len(clips))
    for row, clip in enumerate(clips.values()):
        for column, picture in enumerate(clip["frames"]):
            sheet.paste(picture, column * wide, row * high)
    target.parent.mkdir(parents=True, exist_ok=True)
    files = {ending: target.with_suffix(f".{ending}") for ending in ("png", "tres", "tscn")}
    names = {ending: f"res://{file.relative_to(project).as_posix()}" for ending, file in files.items()}
    files["png"].write_bytes(pixels.png(sheet))
    files["tres"].write_text(_library(names["png"], clips, wide, high), encoding="utf-8")
    start = next((name for name in ("idle", "idle_down", "fly", "fly_down", "swim") if name in clips), next(iter(clips)))
    left, down = about["feet"]
    offset = f"Vector2({wide / 2 - left:g}, {high / 2 - down:g})"
    files["tscn"].write_text(
        f'[gd_scene load_steps=2 format=3]\n\n[ext_resource type="SpriteFrames" path="{names["tres"]}" id="1"]\n\n'
        f'[node name="{_title(target.name)}" type="AnimatedSprite2D"]\ntexture_filter = 1\nsprite_frames = ExtResource("1")\nanimation = &"{start}"\nautoplay = "{start}"\noffset = {offset}\n', encoding="utf-8")
    box = clips[start]["frames"][0].box() or (0, 0, wide, high)
    body = {"size": [max(box[2] - 2, 1), max(box[3] - 1, 1)], "position": [round(box[0] + box[2] / 2 - left, 1), round(box[1] + box[3] / 2 - down + 0.5, 1)]}
    colors = len({c for c in sheet.points if c[3]})
    return {"scene": names["tscn"], "frames": names["tres"], "sheet": names["png"], "frame_size": [wide, high], "colors": colors, "clips": {name: f"{len(clip['frames'])} at {clip['fps']:g} fps, {'goes round' if clip['loop'] else 'once'}" for name, clip in clips.items()}, "body": body}


def _library(sheet: str, clips: dict[str, dict[str, Any]], wide: int, high: int) -> str:
    pieces, animations = [], []
    for row, (name, clip) in enumerate(clips.items()):
        frames = []
        for column in range(len(clip["frames"])):
            pieces.append(f'[sub_resource type="AtlasTexture" id="{name}_{column}"]\natlas = ExtResource("1")\nregion = Rect2({column * wide}, {row * high}, {wide}, {high})\n')
            frames.append(f'{{\n"duration": 1.0,\n"texture": SubResource("{name}_{column}")\n}}')
        animations.append('{\n"frames": [' + ", ".join(frames) + f'],\n"loop": {str(clip["loop"]).lower()},\n"name": &"{name}",\n"speed": {float(clip["fps"])}\n}}')
    return f'[gd_resource type="SpriteFrames" load_steps={len(pieces) + 2} format=3]\n\n[ext_resource type="Texture2D" path="{sheet}" id="1"]\n\n' + "\n".join(pieces) + "\n[resource]\nanimations = [" + ", ".join(animations) + "]\n"


def _preview(made: list[dict[str, dict[str, Any]]]) -> Picture:
    """Every clip in a row. With many directions only the walk is shown in all of them."""
    rows = [clip["frames"] for clips in made for name, clip in clips.items() if len(clips) <= 12 or name.endswith("_right") and not name.endswith(("up_right", "down_right")) or name.startswith(("walk", "fly", "swim"))]
    if len(made) > 1:
        rows = [[f for row in rows[i:i + max(1, 12 // len(rows[0]))] for f in row] for i in range(0, len(rows), max(1, 12 // len(rows[0])))]
    wide, high = max(f.width for row in rows for f in row), max(f.height for row in rows for f in row)
    whole = Picture(wide * max(map(len, rows)), high * len(rows))
    for y, row in enumerate(rows):
        for x, picture in enumerate(row):
            whole.paste(picture, x * wide, y * high)
    return pixels.enlarged(whole, max(1, min(8, 1500 // whole.width, 1600 // whole.height)), lines=(wide, high))


def _read(result: Result, project: Path, file: str, wanted: list[str], frame: str) -> None:
    """A picture back as a drawing in text, to look at without eyes or to change."""
    path = (project / file.removeprefix("res://")).resolve()
    if not path.suffix:
        path = path.with_suffix(".png")
    if project not in path.parents:
        raise Stop("outside_project", f"{file} is outside the project.", exit_code=2)
    if not path.is_file():
        raise Stop("file_not_found", f"There is no {file} in this project.", "Give the .png, such as sprites/hero.png.", 2)
    try:
        picture = pixels.read(path.read_bytes())
    except pixels.NotReadable as e:
        raise Stop("sprite_unreadable", f"{path.name} can't be read. {e}", exit_code=1) from None
    clips = _parts_of(path.with_suffix(".tres"), picture) if not frame else {}
    if not clips:
        size = re.fullmatch(r"(\d+)x(\d+)", frame or f"{picture.width}x{picture.height}")
        if not size or not 0 < int(size[1]) <= picture.width or not 0 < int(size[2]) <= picture.height:
            raise Stop("usage", f"--frame has to be the size of one frame, such as 16x16. The picture is {picture.width}x{picture.height}.", exit_code=2)
        wide, high = int(size[1]), int(size[2])
        rows = [[f for x in range(picture.width // wide) if (f := picture.cut(x * wide, y * high, wide, high)).box()] for y in range(picture.height // high)]
        clips = {f"row_{y + 1}" if len(rows) > 1 else "idle": {"frames": row, "fps": 8, "loop": True} for y, row in enumerate(rows) if row}
    if unknown := next((name for name in wanted if name not in clips), None):
        raise Stop("usage", f"There is no clip '{unknown}'.", f"There are: {', '.join(clips)}.", 2)
    clips = {name: clip for name, clip in clips.items() if not wanted or name in wanted}
    if not clips:
        raise Stop("sprite_unreadable", f"There is nothing to see in {path.name}.", exit_code=1)
    count = Counter(c for clip in clips.values() for f in clip["frames"] for c in f.points if c[3])
    if len(count) > len(_SIGNS):
        raise Stop("sprite_unreadable", f"{path.name} has {len(count)} colors, and a drawing in text can have {len(_SIGNS)}.", "This is for pictures with large points and few colors.", 1)
    signs = {c: _SIGNS[i] for i, (c, _) in enumerate(count.most_common())}
    recipe = {"colors": {sign: pixels.written(c) for c, sign in signs.items()}, "clips": {name: {"fps": clip["fps"], "loop": clip["loop"], "frames": [["".join(signs.get(c, ".") for c in f.points[y * f.width:(y + 1) * f.width]) for y in range(f.height)] for f in clip["frames"]]} for name, clip in clips.items()}}
    first = next(iter(clips.values()))["frames"][0]
    result.data = {"read": f"res://{path.relative_to(project).as_posix()}", "frame_size": [first.width, first.height], "colors": len(signs), "clips": {name: len(clip["frames"]) for name, clip in clips.items()}, "recipe": _short(project, path.stem, recipe)}
    result.next.append(f'Change data.recipe and give it back: ./bouldercat sprite "{project}" {path.relative_to(project).with_suffix("").as_posix()} --recipe FILE')


def _parts_of(library: Path, sheet: Picture) -> dict[str, dict[str, Any]]:
    """The clips in a SpriteFrames file of which the frames are pieces of this picture."""
    if not library.is_file():
        return {}
    text = library.read_text(encoding="utf-8", errors="replace")
    pieces = {m[1]: tuple(round(float(v)) for v in m[2].split(",")) for m in re.finditer(r'\[sub_resource type="AtlasTexture" id="([^"]+)"\][^\[]*?region = Rect2\(([^)]*)\)', text)}
    clips = {}
    for m in re.finditer(r'"frames": \[(.*?)\],\s*"loop(?:_mode)?": (\w+),\s*"name": &"([^"]+)",\s*"speed": ([\d.]+)', text, re.S):
        frames = [sheet.cut(*pieces[name]) for name in re.findall(r'SubResource\("([^"]+)"\)', m[1]) if name in pieces]
        if frames:
            clips[m[3]] = {"frames": frames, "fps": float(m[4]), "loop": m[2] not in ("false", "0")}
    return clips
