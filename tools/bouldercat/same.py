"""Does a game still do the same as before? Plays the earlier version and this one with the same input, and tells the first
difference. For cleaning up code, moving things around and new versions of an add-on, where nothing may change for the player."""

from __future__ import annotations

import io
import json
import os
import re
import shutil
import subprocess
import tarfile
from pathlib import Path
from typing import Any

from .fuzz import Fuzzer, _seen, of_the_game, wander
from .progress import Pool, tell
from .project import FPS, Session, locate, output_folder
from .recording import ENDING, SKIP, _read
from .result import Result, Stop

CODE = "not_the_same_as_before"
MOST_TOLD = 8
MOST_REPLAYS = 150
_BY_ITSELF = re.compile(r"@([A-Za-z]\w*)@\d+")  # Names the engine makes up: the number depends on what was made before.


# --------------------------------------------------------------------------------------------------------------------------
# The earlier version


def _git(folder: Path, *arguments: str) -> bytes:
    try:
        done = subprocess.run(["git", "-C", str(folder), *arguments], capture_output=True, stdin=subprocess.DEVNULL, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
    except FileNotFoundError:
        raise Stop("no_earlier_version", "There is no git on this computer.", "Pass --before with a folder that holds the earlier version.") from None
    if done.returncode:
        said = done.stderr.decode("utf-8", "replace").strip().removeprefix("fatal: ").splitlines()
        raise Stop("no_earlier_version", f"git says: {said[0][:300]}" if said else "git gave no answer.", "Pass --before with a commit, a branch or a tag, or with a folder that holds the earlier version.", 2)
    return done.stdout


def earlier(project: Path, before: str) -> tuple[Path, str]:
    """The folder with the earlier version, and what to call it."""
    if (Path(before) / "project.godot").is_file():
        return locate(before), Path(before).name
    inside = _git(project, "rev-parse", "--show-prefix").decode().strip()
    commit = _git(project, "rev-parse", "--verify", "--end-of-options", f"{before}^{{commit}}").decode().strip()
    tree = _git(project, "rev-parse", "--verify", f"{commit}:{inside}").decode().strip()
    name = _git(project, "log", "-1", "--format=%h %s", commit).decode("utf-8", "replace").strip()
    folder = output_folder(project) / "before" / tree[:16]
    if not (folder / "project.godot").is_file():
        if folder.parent.is_dir():
            shutil.rmtree(folder.parent, ignore_errors=True)  # One earlier version is enough to keep.
        half = folder.with_name(folder.name + ".half")
        half.mkdir(parents=True, exist_ok=True)
        # From a folder inside the repository this is only that folder.
        with tarfile.open(fileobj=io.BytesIO(_git(project, "archive", "--format=tar", commit))) as files:
            for file in files:
                target = half / file.name
                if not file.isfile() or half not in target.parents or ".." in target.parts:
                    continue  # Folders come with their files. A link could lead to outside of the project.
                target.parent.mkdir(parents=True, exist_ok=True)
                target.write_bytes(files.extractfile(file).read())  # type: ignore[union-attr]
        if not (half / "project.godot").is_file():
            raise Stop("no_earlier_version", f"There was no project.godot in this folder at {name}.", "Pass a later commit.", 2)
        half.rename(folder)
    return folder, name


# --------------------------------------------------------------------------------------------------------------------------
# Comparing


def _alike(a: Any, b: Any, tolerance: float) -> bool:
    if isinstance(a, bool) or isinstance(b, bool) or not isinstance(a, (int, float)) or not isinstance(b, (int, float)):
        return type(a) is type(b) and a == b
    return abs(a - b) <= max(tolerance, 1e-6 * max(abs(a), abs(b)))


def _compare(name: str, before: Any, now: Any, tolerance: float, found: list[dict[str, Any]]) -> None:
    """Goes into lists and dictionaries, so that the smallest part that differs is told, by the name `expect` knows it by."""
    if isinstance(before, dict) and isinstance(now, dict):
        for key in [*before, *(k for k in now if k not in before)]:
            _compare(f"{name}:{key}" if name else str(key), before.get(key), now.get(key), tolerance, found)
    elif isinstance(before, list) and isinstance(now, list) and len(before) == len(now):
        for number, (a, b) in enumerate(zip(before, now)):
            _compare(f"{name}:{'xyzw'[number] if len(now) <= 4 and isinstance(b, (int, float)) else number}", a, b, tolerance, found)
    elif not _alike(before, now, tolerance):
        found.append({"what": name, "before": before, "now": now})


def _pairs(before: list[dict[str, Any]], now: list[dict[str, Any]], tolerance: float) -> list[tuple[dict[str, Any] | None, dict[str, Any] | None]]:
    """Which node or text belongs to which. One that only got another name or parent is still the same one."""
    left: dict[str, list[dict[str, Any]]] = {}
    for item in now:
        left.setdefault(_BY_ITSELF.sub(r"@\1", item["path"]), []).append(item)
    pairs: list[tuple[dict[str, Any] | None, dict[str, Any] | None]] = []
    alone = []
    for item in before:
        same = left.get(_BY_ITSELF.sub(r"@\1", item["path"]))
        if same:
            pairs.append((item, same.pop(0)))
        else:
            alone.append(item)
    rest = [item for items in left.values() for item in items]
    for item in alone:
        what = {k: v for k, v in item.items() if k != "path"}
        for other in rest:
            different: list[dict[str, Any]] = []
            _compare("", what, {k: v for k, v in other.items() if k != "path"}, tolerance, different)
            if not different:
                rest.remove(other)
                break
        else:
            pairs.append((item, None))
    return pairs + [(None, item) for item in rest]


def _errors(answer: dict[str, Any]) -> dict[str, str]:
    """What went wrong, without the numbers and the place: lines move when code is cleaned up."""
    return {p["code"] + re.sub(r"-?\d+(\.\d+)?", "#", p["message"]): p["message"] for p in answer.get("problems", []) if of_the_game(p)}


def differences(before: dict[str, Any], now: dict[str, Any], tolerance: float, ignore: list[str]) -> list[dict[str, Any]]:
    """What a player or an agent would notice, what matters most first."""
    found: list[dict[str, Any]] = []
    old, new = _errors(before), _errors(now)
    found += [{"what": "problems", "before": None, "now": new[k]} for k in new if k not in old]
    found += [{"what": "problems", "before": old[k], "now": None} for k in old if k not in new]
    if (before["event"] == "ended") != (now["event"] == "ended"):
        found.append({"what": "ended", "before": before["event"] == "ended", "now": now["event"] == "ended"})
    elif before["event"] != "ended":
        for name in ("state", "done", "reward"):
            _compare("" if name == "state" else name, before.get(name), now.get(name), tolerance, found)
        # Not the sounds: how long one takes is counted by the clock of the computer, also in a game that runs faster.
        for part in ("texts", "nodes"):
            for a, b in _pairs(before.get(part, []), now.get(part, []), tolerance):
                path = (a or b or {})["path"]
                if a is None or b is None:
                    found.append({"what": path, "before": a and {k: v for k, v in a.items() if k != "path"}, "now": b and {k: v for k, v in b.items() if k != "path"}})
                else:
                    _compare(path, {k: v for k, v in a.items() if k != "path"}, {k: v for k, v in b.items() if k != "path"}, tolerance, found)
    return [d for d in found if not any(d["what"] == name or d["what"].startswith((name + ":", name + "/")) for name in ignore)]


class Both:
    """The game as it was and as it is, played as if it were one."""

    def __init__(self, engine: str, before: Path, now: Path, *, tolerance: float, ignore: list[str], **options: Any):
        self.tolerance, self.ignore = tolerance, ignore
        self.pool = Pool(2)
        self.start = {k: options[k] for k in ("scene", "size") if options.get(k)}
        self.games: list[Session] = []
        self.compared = {"steps": 0, "nodes": 0, "texts": 0}
        starting = [self.pool.submit(Session, engine, folder, **options) for folder in (before, now)]
        for game in starting:
            if not game.exception():
                self.games.append(game.result())
        for game in starting:
            if game.exception():
                self.close()
                raise game.exception()  # type: ignore[misc]
        self.answers = [game.first for game in self.games]
        self.leader = 0 if self.answers[0].get("bot") else 1  # Whose agent_play() plays both.
        self.first = self._judge()

    def _judge(self) -> dict[str, Any]:
        before, now = self.answers
        self.compared["steps"] += 1
        for part in ("nodes", "texts"):
            self.compared[part] = max(self.compared[part], len(before.get(part, [])))
        answer = {**now, "bot": bool(before.get("bot") or now.get("bot")), "actions": [a for a in now.get("actions", []) if a in before.get("actions", [])], "problems": []}
        found = differences(before, now, self.tolerance, self.ignore)
        if found:
            answer["problems"] = [{"severity": "error", "code": CODE, "message": found[0]["what"], "differences": found}]
        if before["event"] == "ended":
            answer["event"] = "ended"
        return answer

    def ask(self, step: dict[str, Any]) -> dict[str, Any]:
        if "bot" in step:
            return self._follow(step)
        self.answers = list(self.pool.map(lambda game: game.ask(step), self.games))
        return self._judge()

    def _follow(self, step: dict[str, Any]) -> dict[str, Any]:
        """One game plays itself, and the other gets the same input. Else a better agent_play() would look like another game."""
        lead = self.answers[self.leader] = self.games[self.leader].ask({**step, "record": True})
        recorded = lead.get("recorded") or [{k: v for k, v in step.items() if k != "bot"}]
        reward, problems = 0.0, []
        for part in recorded:
            answer = self.games[1 - self.leader].ask({**part, "nodes": step.get("nodes", True), "limit": step.get("limit", 40)})
            problems += answer.pop("problems", [])
            reward += answer.get("reward", 0.0)
            if answer["event"] == "ended":
                break
        self.answers[1 - self.leader] = {**answer, **({"reward": reward} if "reward" in answer else {}), **({"problems": problems} if problems else {})}
        return {**self._judge(), "recorded": recorded}

    def close(self) -> None:
        list(self.pool.map(lambda game: game.close(), self.games))
        self.pool.shutdown()


class Comparer(Fuzzer):
    """Plays at random like fuzz does, but two versions at once."""

    def __init__(self, engine: str, before: Path, now: Path, *, tolerance: float, ignore: list[str], **options: Any):
        super().__init__(engine, now, together={}, **options)
        self.before, self.tolerance, self.ignore = before, tolerance, ignore
        self.compared: dict[str, int] = {}

    def open(self) -> dict[str, Any]:
        self.close()
        both = self.session = Both(self.engine, self.before, self.project, tolerance=self.tolerance, ignore=self.ignore, timeout=self.timeout, **self.start)  # type: ignore[assignment]
        self.actions, self.size = both.first.get("actions", []), both.first.get("size", self.size)
        return both.first

    def close(self) -> None:
        if self.session:
            for name, count in self.session.compared.items():  # type: ignore[union-attr]
                self.compared[name] = self.compared.get(name, 0) + count if name == "steps" else max(self.compared.get(name, 0), count)
        super().close()

    def ask(self, step: dict[str, Any], look: bool = True) -> dict[str, Any]:
        return super().ask(step, look=True)  # Also while making it shorter: the difference may be in a text or a place.


def _difference(answer: dict[str, Any]) -> dict[str, Any] | None:
    return next((p for p in answer.get("problems", []) if p["code"] == CODE), None)


def _recordings(project: Path, start: dict[str, Any]) -> list[tuple[str, list[dict[str, Any]]]]:
    """Games that were kept as a test get further than playing at random."""
    found = []
    for path in sorted(project.rglob("*" + ENDING)):
        if SKIP & set(path.relative_to(project).parts):
            continue
        try:
            kept = _read(path)
        except ValueError:
            continue  # `test` tells what is wrong with it.
        if "players" in kept or any(kept.get(k, "") not in ("", start.get(k, "")) for k in ("scene", "size")):
            continue
        steps = [{k: v for k, v in step.items() if k not in ("expect", "same")} for step in kept["steps"]]
        found.append((path.name.removesuffix(ENDING), steps if steps[0].get("cmd") == "reset" else [{"cmd": "reset", "seed": kept.get("seed", 1)}, *steps]))
    return found


def _said(value: Any) -> str:
    if value is None:
        return "nothing"
    text = value if isinstance(value, str) else json.dumps(round(value, 4) if isinstance(value, float) else value, ensure_ascii=False)
    return text if len(text) <= 160 else text[:157] + "..."


def same(result: Result, engine: str, project: Path, *, before: str, minutes: float, steps: list[dict[str, Any]], ignore: list[str], tolerance: float, seed: int, scene: str, size: str, timeout: float) -> None:
    folder, name = earlier(project, before)
    result.data["before"] = name
    made: list[Comparer] = []

    def make() -> Comparer:
        made.append(Comparer(engine, folder, project, tolerance=tolerance, ignore=ignore, scene=scene, size=size, seed=seed, timeout=timeout))
        return made[-1]

    playing = make()
    ranges: dict[str, list[Any]] = {}
    played = 0
    difference = _difference(playing.open())
    done: list[dict[str, Any]] = []
    leftover: tuple[dict[str, Any], list[dict[str, Any]]] | None = None
    try:
        if difference and not _repeats(playing, [], result):
            difference = None
        for kept, given in [] if difference else [("", steps)] if steps else _recordings(project, playing.start):
            for number, step in enumerate(given, 1):
                answer = playing.ask(step)
                played += step.get("frames", 0)
                _seen(answer.get("state", {}), ranges)
                difference = _difference(answer)
                if difference or answer["event"] == "ended":
                    break
            if difference and not _repeats(playing, given[:number], result):
                difference = None
            if difference:
                done = given[:number]
                if kept:
                    result.data["in_test"] = kept
                break
        if not difference and not steps:
            for player, attempt in wander(make, budget=max(FPS, round(minutes * 60 * FPS)), seed=seed, known=set(), first=playing):
                played += attempt.played
                tell(played / FPS, minutes * 60, f"the same for {played / FPS:.0f} seconds of the game")
                for of, (low, high) in attempt.ranges.items():
                    ranges[of] = [min(low, ranges.get(of, [low])[0]), max(high, ranges.get(of, [0, high])[1])]
                difference = next((p for p in attempt.problems if p["code"] == CODE), None)
                if difference and _repeats(playing, attempt.steps, result):
                    if player.replay(attempt.steps, (CODE,), fresh=True):
                        done, playing = attempt.steps, player  # type: ignore[assignment]
                        break
                    # Only in a game that was reset. Perhaps there is one that is easier to look at.
                    leftover = leftover or (difference, attempt.steps)
                difference = None
            if leftover and not difference:
                difference, done = leftover
                result.data["repeats"] = False
        if difference and len(done) > 1 and not steps and result.data.get("repeats", True):
            shorter = playing.shorten(done, (CODE,), MOST_REPLAYS)
            if playing.replay(shorter, (CODE,), fresh=True):
                done = shorter
            difference = _replayed(playing, done) or difference
    finally:
        for player in made:
            player.close()

    compared = {part: sum(player.compared.get(part, 0) for player in made) if part == "steps" else max(player.compared.get(part, 0) for player in made) for part in ("steps", "nodes", "texts")}
    result.data.update({"seconds": round(played / FPS), "compared": {**compared, "state": ranges}})
    if difference:
        _tell(result, project, folder, name, done, difference["differences"])
        return
    if not ranges:
        result.problem("compared_little", "The game has no agent_state(), so only places, texts and errors were compared.", severity="warning", hint="Give the main script agent_state() with what matters in this game, such as score and health, in both versions. See docs/playing.md.")
    if not steps:
        result.next.append(f"Look at data.compared.state: what stayed the same all the time was never tried. Play longer with --minutes {round(minutes * 5)}.")


def _repeats(playing: Comparer, steps: list[dict[str, Any]], result: Result) -> bool:
    """Whether it is a difference between the versions, and not a game that goes another way each time."""
    twice = Comparer(playing.engine, playing.before, playing.before, tolerance=playing.tolerance, ignore=playing.ignore, scene=playing.start["scene"], size=playing.start["size"], seed=1, timeout=playing.timeout)
    try:
        difference = _replayed(twice, steps)
    finally:
        twice.close()
    if difference is None:
        return True
    names = [d["what"] for d in difference["differences"][:MOST_TOLD]]
    playing.ignore += names
    result.problem("not_repeatable", f"The earlier version doesn't do the same twice: {', '.join(names)}. That was left out.", severity="warning", hint="Take chance only from randi(), randf() or a generator with a seed, and time from delta and not from the clock. Threads can also do this.")
    return False


def _replayed(playing: Comparer, steps: list[dict[str, Any]]) -> dict[str, Any] | None:
    """The first difference with these steps, from a new start."""
    difference = _difference(playing.open())
    for step in steps:
        if difference:
            break
        difference = _difference(playing.ask(step))
    return difference


def _tell(result: Result, project: Path, before: Path, name: str, steps: list[dict[str, Any]], found: list[dict[str, Any]]) -> None:
    first = found[0]
    frames = sum(step.get("frames", 1) for step in steps if step.get("cmd") != "reset")
    when = f"After {frames / FPS:.2f} s" if frames else "Right at the start"
    if first["what"] == "problems":
        text = f"{when} there is an error that wasn't there before: {first['now']}" if first["now"] else f"{when} an error is gone that was there before: {first['before']}"
    elif first["what"] == "ended":
        text = f"{when} the game {'ends by itself, and it did not before' if first['now'] else 'goes on, and it ended by itself before'}."
    else:
        text = f"{when} {first['what']} is {_said(first['now'])}. Before it was {_said(first['before'])}."
    if not result.data.get("repeats", True):
        text += " Only after other games: a new game with the same input does the same as before."
    result.problem(CODE, text, hint="data.differences has all that differs at that moment, data.steps the input. Changed on purpose? Leave it out with --ignore. A different number of calls to randi() also changes what follows.")
    result.data["differences"] = found[:MOST_TOLD]
    if len(found) > MOST_TOLD:
        result.data["more_differences"] = len(found) - MOST_TOLD
    result.data["steps"] = steps
    result.data["folder_before"] = str(before)
    given = json.dumps(steps)
    if len(given) < 1500 and "'" not in given:
        result.next += [f"./bouldercat play \"{folder}\" --steps '{given}'" for folder in (before, project)]
