"""What does a number in a game do? Plays the game with each value many times, by itself, and tells what came out."""

from __future__ import annotations

import itertools
import os
import random
import re
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .fuzz import Fuzzer
from .progress import Pool, tell
from .project import FPS, Session, ensure_imported, output_folder
from .result import Result, Stop, usable_cores
from .scenes import near, parse

MOST_VARIANTS = 40
_NUMBER = r"(?<![\w.])[-+]?(?:\d[\d_]*\.?[\d_]*(?:[eE][-+]?\d+)?|\.\d+)(?![\w.])"
_NOT_COPIED = {".git", ".bouldercat"}
_NOT_COPIED_OF_GODOT = {"editor", "shader_cache"}  # The engine writes in these, and nothing of it is needed.


@dataclass
class Place:
    """Where a value is in a file."""

    file: str
    name: str
    line: int
    begin: int
    end: int
    value: str

    def said(self) -> str:
        return f"{self.file}:{self.name}"


def _split(text: str) -> list[str]:
    """At the commas, but not at those of Vector2(1, 2) or of a text."""
    parts, depth, quoted, part = [], 0, False, ""
    for sign in text:
        if sign == '"':
            quoted = not quoted
        depth += 0 if quoted else (sign in "([{") - (sign in ")]}")
        if sign == "," and not depth and not quoted:
            parts.append(part.strip())
            part = ""
        else:
            part += sign
    return [p for p in [*parts, part.strip()] if p]


def _candidates(text: str, file: str) -> list[tuple[str, int, int]]:
    """Every value with a name in this file: the name, and where the value begins and ends."""
    if file.endswith(".gd"):
        # Without the comment behind it.
        line = re.compile(r"^[ \t]*(?:@\w+(?:\((?:\"[^\"\n]*\"|[^()\"\n])*\))?[ \t]+)*(?:static\s+)?(?:const|var)\s+(\w+)[^\n=]*?:?=[ \t]*((?:\"[^\"\n]*\"|'[^'\n]*'|[^\n#])*)", re.M)
        return [(m[1], m.start(2), m.start(2) + len(m[2].rstrip().removesuffix(":").rstrip())) for m in line.finditer(text)]
    if file.endswith((".tscn", ".tres", ".godot", ".cfg", ".import")):
        found = []
        for section in parse(text):
            node = section.get("name") if section.kind == "node" else section.get("id")
            if section.kind == "node" and section.get("parent") not in ("", "."):
                node = f"{section.get('parent')}/{node}"
            for name, (begin, end) in section.places_of_values.items():
                begin = text.index("=", begin) + 1
                begin += len(text[begin:end]) - len(text[begin:end].lstrip())
                found.append((f"{node}:{name}" if node else name, begin, end))
        return found
    return [(m[1] or m[2], *m.span(3)) for m in re.finditer(rf'(?:"([^"\n]+)"\s*:|^[ \t]*([\w.]+)[ \t]*=)[ \t]*("[^"\n]*"|{_NUMBER}|true|false)', text, re.M)]


def _find(project: Path, given: str) -> Place:
    """player.gd:SPEED, enemy.tscn:Body:speed, levels.json:gravity, or a number on a line: weapons.gd:31, weapons.gd:31:2."""
    file, _, name = given.removeprefix("res://").partition(":")
    if not file or not name:
        raise Stop("usage", f'"{given}" names no value.', "Such as --set player.gd:SPEED=200,240", 2)
    path = (project / file).resolve()
    if not path.is_file():
        same = [p for p in project.rglob(Path(file).name) if p.is_file() and not {".godot", *_NOT_COPIED} & set(p.relative_to(project).parts)] if "/" not in file else []
        if len(same) != 1:
            raise Stop("value_unknown", f"There is no file {file} in this project." if not same else f"There are {len(same)} files {file}: {', '.join(p.relative_to(project).as_posix() for p in same)}.", "Name it as res:// does, such as actors/player.gd.", 2)
        path = same[0]
    if project not in path.parents:
        raise Stop("value_unknown", f"{file} is outside of the project.", exit_code=2)
    file = path.relative_to(project).as_posix()
    try:
        text = path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        raise Stop("value_unknown", f"{file} is no text file.", exit_code=2) from None

    def place(begin: int, end: int) -> Place:
        return Place(file, name, text.count("\n", 0, begin) + 1, begin, end, text[begin:end])

    if on_line := re.fullmatch(r"(\d+)(?::(\d+))?", name):
        lines = text.split("\n")
        number = int(on_line[1])
        if not 1 <= number <= len(lines):
            raise Stop("value_unknown", f"{file} has {len(lines)} lines, not {number}.", exit_code=2)
        start = sum(len(line) + 1 for line in lines[:number - 1])
        numbers = list(re.finditer(_NUMBER, lines[number - 1].split("#")[0] if file.endswith(".gd") else lines[number - 1]))
        which = int(on_line[2] or (1 if len(numbers) == 1 else 0))
        if not 1 <= which <= len(numbers):
            raise Stop("value_unknown", f"Line {number} of {file} has {len(numbers)} numbers: {', '.join(m[0] for m in numbers) or lines[number - 1].strip()[:80]}.", f"Say which one: {file}:{number}:2 is the second." if numbers else "", 2)
        return place(start + numbers[which - 1].start(), start + numbers[which - 1].end())
    all_of_them = _candidates(text, file)
    found = [c for c in all_of_them if c[0] == name] or [c for c in all_of_them if c[0].split(":")[-1] == name]
    if len(found) == 1:
        return place(found[0][1], found[0][2])
    if found:
        raise Stop("value_unknown", f"{file} has {len(found)} values with the name {name}: " + ", ".join(f"{c[0]} on line {text.count(chr(10), 0, c[1]) + 1}" for c in found[:12]) + ".", f"Use the line: {file}:{text.count(chr(10), 0, found[0][1]) + 1}", 2)
    if file.endswith(".gd"):  # Those at the top of the script. What is inside functions has a name there too, but is seldom meant.
        all_of_them = [c for c in all_of_them if text[text.rfind("\n", 0, c[1]) + 1] not in " \t"] or all_of_them
    close = near(name, dict.fromkeys(c[0] for c in all_of_them))
    raise Stop("value_unknown", f"{file} has no value with the name {name}.", f"Did you mean {close}?" if close else f"It has: {', '.join(dict.fromkeys(c[0] for c in all_of_them[:40])) or 'none. A number on a line is written as ' + file + ':12'}.", 2)


def _meant(place: Place, given: str) -> str:
    """A value as it is written in the file. x1.5 is one and a half times what it is now."""
    times = re.fullmatch(r"[x*](\d*\.?\d+)", given)
    if not times:
        return given
    if not re.fullmatch(_NUMBER, place.value):
        raise Stop("usage", f"{place.said()} is {place.value[:60]}, and that can't be multiplied.", "Write the values themselves.", 2)
    number = float(place.value.replace("_", "")) * float(times[1])
    whole = not re.search(r"[.eE]", place.value)
    return str(round(number)) if whole else f"{number:.6g}" + ("" if re.search(r"[.e]", f"{number:.6g}") else ".0")


def _copy(project: Path, folder: Path, places: list[Place], values: tuple[str, ...]) -> None:
    """The project with other values in it. All other files are links to the same data, so a large game takes no time or room."""
    changed: dict[str, list[tuple[Place, str]]] = {}
    for place, value in zip(places, values):
        changed.setdefault(place.file, []).append((place, value))
    for root, folders, names in os.walk(project):
        here = Path(root).relative_to(project)
        folders[:] = [f for f in folders if f not in _NOT_COPIED and not (here == Path(".godot") and f in _NOT_COPIED_OF_GODOT)]
        (folder / here).mkdir(parents=True, exist_ok=True)
        for name in names:
            source, target = Path(root, name), folder / here / name
            if (here / name).as_posix() in changed:
                text = source.read_bytes().decode("utf-8")
                for place, value in sorted(changed[(here / name).as_posix()], key=lambda c: -c[0].begin):
                    text = text[:place.begin] + value + text[place.end:]
                target.write_bytes(text.encode())  # A new file, never through a link.
                continue
            try:
                if here.parts[:1] == (".godot",) and len(here.parts) == 1:
                    raise OSError  # Small lists that the engine may write anew.
                os.link(source, target)
            except OSError:
                try:
                    shutil.copy2(source, target)
                except OSError:
                    pass  # A link to nothing.
    known = project / ".bouldercat" / "imported"
    if known.is_file():
        shutil.copy2(known, output_folder(folder) / "imported")


def attempt(session: Session, steps: list[dict[str, Any]]) -> tuple[dict[str, float], list[dict[str, Any]]]:
    """Plays once, and gives the numbers of how it ended."""
    ranges: dict[str, list[float]] = {}
    numbers: dict[str, float] = {}
    problems: list[dict[str, Any]] = []
    reward = 0.0
    for step in steps:
        answer = session.ask({**step, "nodes": False})
        problems += answer.get("problems", [])
        if answer["event"] != "observation":
            break
        reward += answer.get("reward", 0.0)
        for name, found in answer.get("measured", {}).items():
            known = ranges.setdefault(name, [found["least"], found["most"]])
            known[:] = [min(known[0], found["least"]), max(known[1], found["most"])]
        numbers = {"done": float(answer["done"]), "seconds": answer["seconds"], **({"reward": reward} if "reward" in answer else {})}
        numbers |= {k: float(v) for k, v in answer["state"].items() if isinstance(v, (int, float))}
        if answer["done"]:
            break
    numbers |= {f"{name}, {side}": value for name, found in ranges.items() for side, value in zip(("least", "most"), found)}
    return numbers, problems


def at_random(session: Session, engine: str, project: Path, seconds: float, seed: int) -> list[dict[str, Any]]:
    """The same input for every value. It says little, but more than nothing."""
    player = Fuzzer(engine, project, scene="", size="", seed=seed, timeout=60.0, together={})
    player.actions, player.around, player.random = session.first.get("actions", []), True, random.Random(seed)
    steps: list[dict[str, Any]] = []
    left = round(seconds * FPS)
    while left > 0:
        style = player.style()
        for _ in range(20):
            steps.append(player.step({**style, "mouse": 0.0}, []))
            left -= steps[-1]["frames"]
            if left <= 0:
                break
    return steps


def _mean(numbers: list[float]) -> float:
    return round(sum(numbers) / len(numbers), 3)


def tune(result: Result, engine: str, project: Path, *, sets: list[str], skills: list[float], tries: int, seconds: float, steps: list[dict[str, Any]], measure: list[str], scene: str, seed: int, size: str, timeout: float) -> None:
    if not skills or not all(0.0 <= skill <= 1.0 for skill in skills):
        raise Stop("usage", "--skill goes from 0 to 1.", "Such as --skill 1,0.8,0.6", 2)
    places, values = [], []
    for given in sets:
        name, _, wanted = given.partition("=")
        place = _find(project, name.strip())
        all_of_them = [_meant(place, value) for value in _split(wanted)]
        if not all_of_them:
            raise Stop("usage", f"No values for {name}. It is {place.value} now.", f"Such as --set {name}={place.value},x1.2", 2)
        places.append(place)
        values.append(list(dict.fromkeys(all_of_them)))
    now = tuple(p.value for p in places)
    variants = [now, *(v for v in itertools.product(*values) if v != now)]
    if len(variants) > MOST_VARIANTS:
        raise Stop("usage", f"That makes {len(variants)} games to compare. At most {MOST_VARIANTS} go together.", "Every value of one --set is tried with every value of the others.", 2)
    ensure_imported(engine, project, timeout)
    folders = output_folder(project) / "tune"
    shutil.rmtree(folders, ignore_errors=True)
    extra = {"measure": measure} if measure else {}
    kind, finished = "", list[int]()

    def play(number: int) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        nonlocal kind
        folder = folders / str(number)
        _copy(project, folder, places, variants[number])
        session = Session(engine, folder, scene=scene, seed=seed, size=size, timeout=timeout)
        found, problems = [], list(session.first.get("problems", []))
        try:
            bot = bool(session.first.get("bot")) and not steps
            kind = "agent_play()" if bot else "--steps" if steps else "chance"
            for skill in skills if bot else [None]:
                each = []
                for number_of_try in range(tries):
                    if bot:
                        played = [{"bot": skill, "frames": round(seconds * FPS), "until": {"done": True}, **extra}]
                    else:
                        played = [{**step, **extra} for step in steps or at_random(session, engine, project, seconds, seed + number_of_try)]
                    session.ask({"cmd": "reset", "seed": seed + number_of_try, "nodes": False})
                    numbers, wrong = attempt(session, played)
                    problems += [p for p in wrong if not (bot and p["code"] == "not_reached")]
                    if not numbers or any(p["severity"] == "error" and p["code"] in ("timeout", "engine_stopped") for p in wrong):
                        break
                    each.append(numbers)
                    finished.append(number)
                    tell(len(finished), len(variants) * tries * (len(skills) if bot else 1), f"{len(finished)} games played")
                found.append({"skill": skill, "each": each})
        finally:
            session.close()
        return found, problems

    try:
        with Pool(min(len(variants), usable_cores())) as pool:
            played = list(pool.map(play, range(len(variants))))
    finally:
        shutil.rmtree(folders, ignore_errors=True)

    result.data.update({"played_by": kind, "tries": tries, "games": []})
    base = {game["skill"]: game["each"] for game in played[0][0]}
    names = [name for name in dict.fromkeys(name for found, _ in played for game in found for one in game["each"] for name in one)]
    # What is the same in every game says nothing.
    told = [name for name in names if len({one.get(name) for found, _ in played for game in found for one in game["each"]}) > 1]
    for variant, (found, problems) in zip(variants, played):
        said = {p.said(): value for p, value in zip(places, variant)}
        for game in found:
            each = game["each"]
            row: dict[str, Any] = {"set": said, **({"now": True} if variant == now else {})}
            if game["skill"] is not None:
                row["skill"] = game["skill"]
            row |= {name: _mean([one[name] for one in each if name in one]) for name in told if any(name in one for one in each)}
            if variant != now:
                pairs = list(zip(base[game["skill"]], each))
                for word, holds in (("more", lambda a, b: b > a), ("less", lambda a, b: b < a)):
                    if always := [name for name in told if len(pairs) > 1 and all(name in a and name in b and holds(a[name], b[name]) for a, b in pairs)]:
                        row[word] = always
            result.data["games"].append(row)
        where = ", ".join(f"{k} = {v}" for k, v in said.items())
        for p in {(p["code"], p["message"]): p for p in problems}.values():
            result.problems.append({**p, "message": f"With {where}: {p['message']}"})
    if len(variants) > 1 and base and all(game["each"] == base.get(game["skill"]) for found, _ in played for game in found):
        result.problem("no_difference", "Every game went exactly the same, whatever the value.", severity="warning", hint="Is it used? A scene can give an @export variable a value of its own: then name it there, such as enemy.tscn:Enemy:speed. --measure tells more of what happens.")
    if kind == "chance":
        result.problem("no_agent_play", "The game can't play itself, so it was played at random, the same way with each value.", severity="warning", hint="Give the main script agent_play(), see docs/playing.md. Or pass --steps with what matters, such as one jump.")
    if len(variants) == 1:
        result.next.append(f"That is what comes out now. Try other values: --set {sets[0].partition('=')[0]}={places[0].value},x0.8,x1.2")
