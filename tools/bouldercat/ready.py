"""Is this game finished? Everything that can go wrong, looked at in one go, with the worst first. See docs/finished.md."""

from __future__ import annotations

import re
import time
from pathlib import Path
from typing import Any

from . import project as games
from .actions import _describe
from .fuzz import fuzz, of_the_game
from .progress import Pool, quiet, tell
from .project import FPS, Session
from .result import Result, Stop, usable_cores
from .scenes import parse
from .testing import test
from .tune import at_random, attempt

# In this order: a mistake of the first ones often is the reason of those that come later.
PARTS = ("check", "play", "test", "fuzz", "pictures", "sound", "speed", "player")
SIZES = "1280x720,390x844,2560x1080"  # A usual window, a phone held upright, and a very wide screen.
TRIES = 3
LOOKS = (0.5, 5.0, 20.0)  # Seconds after which there is a picture, and one more at the end.
SLOW = "Drawing took longer than {:g} seconds. Pass --timeout, or do this on a computer with a graphics card."
AT_MOST = 1000 / 60  # Milliseconds for a frame.
_NOT_THERE = ("no_screen",)  # Of this computer, not of the game.


class _Ready:
    def __init__(self, engine: str, project: Path, *, scene: str, seed: int, seconds: float, minutes: float, sizes: list[str], timeout: float):
        self.engine, self.project, self.minutes, self.sizes = engine, project, minutes, sizes
        self.scene, self.seed, self.seconds, self.timeout = scene, seed, seconds, timeout
        self.told: dict[str, dict[str, Any]] = {}
        self.problems: dict[str, list[dict[str, Any]]] = {}
        self.not_looked_at: dict[str, str] = {}

    def look(self, part: str) -> None:
        """One part, whatever happens in it."""
        begin, result = time.monotonic(), Result(part)
        try:
            with quiet():
                getattr(self, part)(result)
        except Stop as stop:
            if stop.code in _NOT_THERE:
                self.not_looked_at[part] = stop.message
            else:
                result.problem(stop.code, stop.message, hint=stop.hint)
        self.problems[part] = [p for p in result.problems if of_the_game(p)]
        if part not in self.not_looked_at:
            self.told[part] = {"ok": result.ok, **result.data, "took": round(time.monotonic() - begin, 1)}
        tell(len(self.problems), len(PARTS), f"{part}: {len(result.problems)} problems" if result.problems else f"{part}: fine")

    def session(self, **options: Any) -> Session:
        return Session(self.engine, self.project, scene=self.scene, seed=self.seed, timeout=self.timeout, **options)

    def plays(self, session: Session, frames: int, last: dict[str, Any]) -> list[dict[str, Any]]:
        """Goes on for so many frames, or until the game is over: by itself, or else at random. The last step also has what is in last."""
        if session.first.get("bot"):
            return [session.ask({"bot": True, "frames": frames, "until": {"done": True}, "nodes": False, **last})]
        steps, answers = at_random(session, self.engine, self.project, frames / FPS, self.seed + frames), []
        steps[-1]["frames"] -= sum(step["frames"] for step in steps) - frames  # The last one often goes on for too long.
        for step in steps:
            answers.append(session.ask({**step, "nodes": False, **(last if step is steps[-1] else {})}))
            if answers[-1]["event"] != "observation":
                break
        return answers

    def check(self, result: Result) -> None:
        full = Result("check")
        games.check(full, self.engine, self.project, self.timeout)
        result.problems = full.problems

    def test(self, result: Result) -> None:
        full = Result("test")
        test(full, self.engine, self.project, seed=self.seed, timeout=self.timeout)
        result.problems = [{**p, "severity": "warning"} if p["code"] == "no_tests" else p for p in full.problems]
        result.data["tests"] = len(full.data.get("tests", []))

    def play(self, result: Result) -> None:
        """Does the game play itself to the end?"""

        endless = False

        def one(seed: int) -> tuple[bool, dict[str, float], list[dict[str, Any]]]:
            nonlocal endless
            session = self.session()
            try:
                endless = session.first.get("ends") is False
                problems = list(session.first.get("problems", []))
                if session.first["event"] != "observation" or not session.first.get("bot"):
                    return False, {}, problems
                session.ask({"cmd": "reset", "seed": seed, "nodes": False})
                numbers, more = attempt(session, [{"bot": True, "frames": round(min(self.seconds, 60.0 if endless else self.seconds) * FPS), "until": {"done": True}}])
                return True, numbers, problems + [p for p in more if p["code"] != "not_reached"]
            finally:
                session.close()

        with Pool(min(TRIES, usable_cores())) as pool:
            tries = list(pool.map(one, range(self.seed, self.seed + TRIES)))
        result.problems = list({(p["code"], p["message"]): p for _, _, problems in tries for p in problems}.values())
        if not all(can for can, _, _ in tries):
            if result.ok:
                result.problem("no_agent_play", "The game can't play itself, so nobody knows whether it can be finished.", severity="warning", hint="Give the main script agent_play() and agent_done(): docs/playing.md, 'A game that plays itself'.")
            return
        if endless:
            result.data["ends"] = False  # Nobody can say whether that is right, so it is no problem, but it is told.
            return
        ends = [round(numbers["seconds"], 1) for _, numbers, _ in tries if numbers.get("done")]
        result.data.update({"tries": TRIES, "reached_the_end": len(ends), "seconds": ends})
        if len(ends) < TRIES:
            result.problem("not_finished", f"agent_play() reached the end in {len(ends)} of {TRIES} games within {self.seconds:g} seconds.", severity="warning", hint="Look where it stops: play with a step such as {\"bot\": true, \"frames\": 3600, \"image\": true}. A game that is longer needs more --seconds.")

    def fuzz(self, result: Result) -> None:
        """Everything a player could press."""
        full = Result("fuzz")
        fuzz(full, self.engine, self.project, minutes=self.minutes, seed=self.seed, scene=self.scene, size="", keep=False, timeout=min(self.timeout, 30.0))
        result.problems = full.problems
        result.data.update({k: full.data[k] for k in ("seconds", "attempts", "never_used", "found") if full.data.get(k)})

    def pictures(self, result: Result) -> None:
        """Texts and buttons, at several sizes of the window."""

        def one(size: str) -> tuple[str, list[dict[str, Any]], list[str]]:
            session = self.session(window=True, size=size, image_width=min(int(size.split("x")[0]), 1280), name=size)
            looks = {"image": True, "layout": True, "nodes": False}
            try:
                answers, now = [session.first, session.ask({"frames": round(LOOKS[0] * FPS), **looks})], LOOKS[0]
                # Without a graphics card each picture can take many seconds.
                for until in (*(LOOKS[1:] if session.first.get("graphics_card") else []), min(self.seconds, 60.0)):
                    if answers[-1]["event"] != "observation" or answers[-1].get("done"):
                        break
                    answers += self.plays(session, max(1, round((until - now) * FPS)), looks)
                    now = until
                if answers[-1].get("done"):  # Most of what a player reads comes a moment later.
                    answers.append(session.ask({"frames": 2 * FPS, **looks}))
            finally:
                session.close()
            return size, [p for a in answers for p in a.get("problems", []) if p["code"] != "not_reached"], [a["image"]["path"] for a in answers if isinstance(a.get("image"), dict)]

        with Pool(min(len(self.sizes), max(1, usable_cores() // 2))) as pool:
            answers = list(pool.map(one, self.sizes))
        for size, problems, _ in answers:
            if any(p["code"] == "timeout" for p in problems):
                problems = [p for p in problems if p["code"] != "timeout"]
                self.not_looked_at[f"pictures of {size}"] = SLOW.format(self.timeout)
            result.problems += [{**p, "size": size} for p in {(p["code"], _plain(p["message"])): p for p in problems}.values()]
        result.data["pictures"] = {size: made for size, _, made in answers}

    def sound(self, result: Result) -> None:
        session = self.session(sound=True, renderer="gl_compatibility")
        try:
            answer = self.plays(session, round(min(self.seconds, 45.0) * FPS), {})[-1]
        finally:
            session.close()
        if any(p["code"] == "timeout" for p in answer.get("problems", [])):
            self.not_looked_at["sound"] = SLOW.format(self.timeout)
            return
        full = Result("sound")
        session.listen(full)
        result.problems = full.problems
        if sound := full.data.get("sound"):
            result.data.update({k: sound[k] for k in ("file", "seconds", "loudness")} | {"sounds": len(sound["heard"])})

    def speed(self, result: Result) -> None:
        def measure(window: bool) -> Result:
            full = Result("bench")
            games.bench(full, self.engine, self.project, rounds=1, compare="", output=str(games.output_folder(self.project) / "ready_bench.json"), baseline="", tolerance=10.0, most="", seconds=6.0, warmup=2.0, scene=self.scene, size="1920x1080" if window else "", renderer="", window=window, adapt=False, counts=False, seed=self.seed, timeout=self.timeout)
            return full

        full = measure(True) if games.has_screen() else Result("bench")
        drawn = bool(full.data.get("graphics_card"))
        if not drawn:
            full = measure(False)
            self.not_looked_at["drawing"] = "This computer has no graphics card, so only scripts and physics were measured. Run bench on one that has."
        slowest = full.data["measured"]["frame_ms_p99"]
        result.problems = [p for p in full.problems if p["code"] != "not_drawn"]
        result.data.update({"drawn": drawn, "frame_ms_median": full.data["measured"]["frame_ms_median"], "frame_ms_p99": slowest, **({"gpu": full.data["gpu"]} if drawn else {})})
        if slowest > AT_MOST:
            result.problem("too_slow", f"One of 100 frames takes {slowest:g} ms or longer{'' if drawn else ', without drawing anything'}. For 60 frames in a second there are {AT_MOST:.1f}.", severity="warning", hint="docs/every-computer.md")

    def player(self, result: Result) -> None:
        """What somebody who never saw the game would try."""
        sections = {s.kind: {name: (value, line) for name, value, line in s.properties} for s in parse((self.project / "project.godot").read_text(encoding="utf-8-sig"))}
        if not sections.get("application", {}).get("config/icon", ("", 0))[0].strip('"'):
            result.problem("no_icon", "The game has no icon of its own.", severity="warning", file="res://project.godot", hint="Make a square picture, and name it in config/icon under [application].")
        actions = {name: _describe(value) for name, (value, _) in sections.get("input", {}).items() if not name.startswith("ui_")}
        for kinds, code, what in ((("gamepad",), "no_gamepad", "button of a gamepad"), (("keys", "mouse"), "no_key", "key or mouse button")):
            if without := [name for name, events in actions.items() if events and not any(kind in events for kind in kinds)]:
                result.problem(code, f"No {what} for: {', '.join(without)}.", severity="warning", file="res://project.godot", line=sections["input"][without[0]][1], hint=f"./bouldercat input <project> {without[0]} " + ("--gamepad a" if code == "no_gamepad" else "--keys Space"))
        session = self.session()
        try:
            bot = {"bot": True} if session.first.get("bot") else {}
            if session.first["event"] != "observation":
                return
            before = self.plays(session, 2 * FPS, {"limit": 200, "nodes": True})[-1]
            if before["event"] != "observation":
                return
            result.data["pauses"] = _pauses(session, before)
            if not result.data["pauses"]:
                result.problem("no_pause", "Escape does nothing while playing: no pause, no menu.", severity="warning", hint="Listen to ui_cancel, set get_tree().paused, and show what can be done: go on, begin again, stop.")
            if not bot:
                return
            session.ask({"cmd": "reset", "seed": self.seed})
            end = session.ask({**bot, "frames": round(self.seconds * FPS), "until": {"done": True}, "limit": 200})
            if end.get("done"):
                result.data["again"] = _again(session, list(actions))
                if not result.data["again"]:
                    result.problem("no_new_game", "After the end nothing begins a new game: not Enter, Space, a click, or one of the actions.", severity="warning", hint="Say on the screen what to press, and begin again when it is.")
        finally:
            session.close()


def _plain(message: str) -> str:
    return re.sub(r"\d[\d.]*", "", message)


def _texts(answer: dict[str, Any]) -> set[str]:
    return {t["path"] for t in answer.get("texts", [])}


def _pauses(session: Session, before: dict[str, Any]) -> bool:
    answer = session.ask({"keys": ["Escape"], "frames": 3, "limit": 200})
    if answer["event"] == "observation":
        answer = session.ask({"frames": 30, "limit": 200})
    # A game that stops at once, also leaves no one behind.
    return answer["event"] != "observation" or bool(answer.get("paused")) or not _texts(answer) <= _texts(before)


def _again(session: Session, own: list[str]) -> str:
    """What begins a new game after the end, or nothing."""
    answer = session.ask({"frames": 2 * FPS, "limit": 200})  # Many games wait a moment, so that nobody presses it by accident.
    if answer["event"] == "observation" and not answer["done"]:
        return "by itself"
    buttons = [{"mouse": {**t["click"], "click": "left"}} for t in answer.get("texts", []) if "click" in t and not t.get("disabled")]
    for given in ({"keys": ["Enter"]}, {"keys": ["Space"]}, {"keys": ["R"]}, *({"actions": [name]} for name in own), *buttons[:12], {"mouse": {"x": 20, "y": 20, "click": "left"}}):
        for step in ({**given, "frames": 4}, {"frames": 40}):
            answer = session.ask(step)
            if answer["event"] != "observation":
                return ""
            if not answer["done"]:
                return ", ".join(given.get("keys") or given.get("actions") or ["a click"])
    return ""


def ready(result: Result, engine: str, project: Path, *, only: list[str], minutes: float, sizes: str, seconds: float, scene: str, seed: int, timeout: float) -> None:
    if unknown := [part for part in only if part not in PARTS]:
        raise Stop("usage", f"There is no part '{unknown[0]}'.", f"There are: {', '.join(PARTS)}.", 2)
    wanted = [part for part in PARTS if not only or part in only]
    looks = _Ready(engine, project, scene=scene, seed=seed, seconds=seconds, minutes=minutes, sizes=[s.strip() for s in sizes.split(",") if s.strip()], timeout=timeout)
    games.ensure_imported(engine, project, timeout)
    stages = [["check"], ["play", "test", "pictures", "sound", "player"], ["speed"], ["fuzz"]]  # The last two need the whole computer.
    for stage in stages:
        now = [part for part in stage if part in wanted]
        if stage != ["check"] and any(p["severity"] == "error" for p in looks.problems.get("check", [])):
            looks.not_looked_at.update(dict.fromkeys(now, "First repair what check found."))
            continue
        with Pool(max(1, len(now))) as pool:
            list(pool.map(looks.look, now))

    found: dict[tuple[Any, ...], dict[str, Any]] = {}
    for part in PARTS:
        for p in looks.problems.get(part, []):
            key = (p["severity"], p["code"], p.get("file"), p.get("line"), _plain(p["message"]))
            known = found.setdefault(key, {**p, "found_by": []})
            if part not in known["found_by"]:
                known["found_by"].append(part)
            if "size" in p:
                known["sizes"] = list(dict.fromkeys([*known.get("sizes", []), p["size"]]))
    for p in found.values():
        p.pop("size", None)
    result.problems = sorted(found.values(), key=lambda p: p["severity"] != "error")
    errors = sum(p["severity"] == "error" for p in result.problems)
    complete = not result.problems and set(wanted) == set(PARTS) and not looks.not_looked_at
    result.data.update({
        "ready": "no" if errors else "yes" if complete else "almost", "errors": errors, "warnings": len(result.problems) - errors,
        "parts": {part: looks.told[part] for part in PARTS if part in looks.told}, "not_looked_at": {**{part: "Left out with --only." for part in PARTS if part not in wanted}, **looks.not_looked_at},
    })
    if result.problems:
        again = ",".join(dict.fromkeys(part for p in result.problems for part in p["found_by"]))
        result.next.append("Repair the first problem first: the others often come from it.")
        result.next.append(f'./bouldercat ready "{project}" --only {again}')
    if looks.told.get("play", {}).get("ends") is False:
        result.next.append("The game has no agent_done(), so nobody looked whether it can be finished. If it has an end, tell so there: docs/playing.md.")
    if "pictures" in looks.told:
        result.next.append("Look at the pictures in data.parts.pictures: no command can tell whether a game is beautiful.")
