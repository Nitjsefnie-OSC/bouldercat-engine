"""Tests of playing at random and of `same`, see docs/testing.md."""

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
from bouldercat import engine  # noqa: E402
from bouldercat.cli import call  # noqa: E402
from bouldercat.fuzz import Attempt, Places  # noqa: E402
from bouldercat.mcp import Server  # noqa: E402
from bouldercat.result import Stop  # noqa: E402
from bouldercat.same import differences  # noqa: E402

try:
    engine.find()
    HAS_ENGINE = True
except Stop:
    HAS_ENGINE = False


def run(*arguments: str) -> dict:
    return call(list(arguments))[0].as_dict()


def codes(answer: dict) -> list[str]:
    return [p["code"] for p in answer["problems"]]


def seen(**more: object) -> dict:
    return {"event": "observation", "state": {}, "done": False, "nodes": [], "texts": [], **more}


class Comparing(unittest.TestCase):
    def names(self, before: dict, now: dict, tolerance: float = 0.001, ignore: tuple[str, ...] = ()) -> list[str]:
        return [d["what"] for d in differences(before, now, tolerance, list(ignore))]

    def test_the_smallest_part_is_named(self) -> None:
        before = seen(state={"score": 1, "player": [1.0, 2.0], "foes": [{"health": 3}, {"health": 3}], "won": False})
        now = seen(state={"score": 1, "player": [1.0004, 2.5], "foes": [{"health": 3}, {"health": 2}], "won": True, "new": 1})
        self.assertEqual(self.names(before, now), ["player:y", "foes:1:health", "won", "new"])
        self.assertEqual(self.names(before, now, 1.0), ["won", "new"])
        self.assertEqual(self.names(before, now, ignore=("player", "foes:1", "new")), ["won"])
        self.assertEqual(self.names(seen(state={"a": 1}), seen(state={"a": True})), ["a"])

    def test_another_name_is_still_the_same_node(self) -> None:
        node = {"path": "Main/Player", "type": "Area2D", "position": [1.0, 2.0]}
        self.assertEqual(self.names(seen(nodes=[node]), seen(nodes=[{**node, "path": "Main/Actors/Cat"}])), [])
        self.assertEqual(self.names(seen(nodes=[node]), seen(nodes=[{**node, "path": "Main/Cat", "position": [9.0, 2.0]}])), ["Main/Player", "Main/Cat"])
        made = [{**node, "path": f"Main/@Area2D@{n}"} for n in (2, 3)]
        self.assertEqual(self.names(seen(nodes=made), seen(nodes=[{**node, "path": f"Main/@Area2D@{n}"} for n in (7, 9)])), [])
        self.assertEqual(self.names(seen(texts=[{"path": "Score", "text": "1"}]), seen(texts=[{"path": "Score", "text": "2"}])), ["Score:text"])

    def test_errors_and_the_end(self) -> None:
        def wrong(message: str, line: int) -> dict:
            return seen(problems=[{"severity": "error", "code": "script_error", "message": message, "line": line}])

        self.assertEqual(self.names(wrong("Index 3", 4), wrong("Index 5", 9)), [])
        self.assertEqual(self.names(seen(), wrong("Index 5", 9)), ["problems"])
        self.assertEqual(self.names(seen(), {"event": "ended"}), ["ended"])

    def test_the_furthest_places_are_kept(self) -> None:
        places = Places()
        steps = [{"cmd": "reset", "seed": 1}, *[{"frames": 10}] * 4]
        places.note(Attempt(steps, marks=[(1, 0, {"x": 0.0}, {}), (3, 20, {"x": 50.0, "door=open": True}, {}), (4, 30, {"x": 10.0}, {})]))
        self.assertEqual({key: way.frames for key, way in places.ways.items()}, {("x", "most"): 20, ("door=open", "new"): 20})
        places.note(Attempt(steps, marks=[(2, 10, {"x": 50.0}, {})]))  # As far, and sooner.
        self.assertEqual((places.ways["x", "most"].frames, len(places.ways["x", "most"].steps)), (10, 2))
        places.note(Attempt(steps, marks=[(5, 40, {"x": 90.0, "door=open": True}, {})]))
        self.assertEqual((places.ranges["x"], places.ways["x", "most"].frames, places.ways["door=open", "new"].frames), ([0.0, 90.0], 40, 20))


@unittest.skipUnless(HAS_ENGINE, "no engine; see ./bouldercat setup")
class Games(unittest.TestCase):
    def setUp(self) -> None:
        holder = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)
        self.addCleanup(holder.cleanup)
        self.folder = Path(holder.name) / "games"
        self.folder.mkdir()

    def git(self, *arguments: str) -> None:
        subprocess.run(["git", "-C", str(self.folder), "-c", "user.name=a", "-c", "user.email=a@example.com", "-c", "commit.gpgsign=false", *arguments], check=True, capture_output=True)

    def game(self) -> Path:
        """A game in a folder of a repository with something else in it."""
        path = self.folder / "game"
        run("new", str(path), "--template", "2d")
        (self.folder / "notes.txt").write_text("Not of the game.\n", encoding="utf-8")
        self.git("init", "-q")
        self.git("add", "-A")
        self.git("commit", "-qm", "First version")
        return path

    def change(self, path: Path, before: str, after: str) -> None:
        text = path.read_text(encoding="utf-8")
        self.assertIn(before, text)
        path.write_text(text.replace(before, after), encoding="utf-8")

    def test_going_on_from_the_furthest_place(self) -> None:
        path = self.folder / "far"
        shutil.copytree(REPO / "tests" / "projects" / "far", path)
        # From the start each time, eight seeds came to 200 to 528.
        reached = [run("fuzz", str(path), "--seed", str(seed), "--no-keep")["data"]["state"]["x"][1] for seed in (2, 4)]
        self.assertGreater(max(reached), 600)

    def test_cleaning_up_changes_nothing(self) -> None:
        game = self.game()
        self.change(game / "main.gd", "_on_coin_touched", "_take_coin")
        self.change(game / "main.gd", "\tscore += 1\n\t_reward += 1.0\n", "\t_add_point()\n")
        (game / "main.gd").write_text((game / "main.gd").read_text(encoding="utf-8") + "\n\nfunc _add_point() -> void:\n\tscore += 1\n\t_reward += 1.0\n", encoding="utf-8")
        for name in ("main.tscn", "main.gd"):
            self.change(game / name, '"Coins"' if name == "main.tscn" else "$Coins", '"Money"' if name == "main.tscn" else "$Money")
        answer = run("same", str(game), "--minutes", "2")
        self.assertEqual(answer["problems"], [])
        self.assertIn("First version", answer["data"]["before"])
        self.assertGreater(answer["data"]["compared"]["state"]["score"][1], 0)
        self.assertFalse((game / ".bouldercat" / "before" / "notes.txt").exists())

    def test_the_first_difference_is_told(self) -> None:
        game = self.game()
        self.change(game / "main.gd", "score += 1", "score += 1 if score < 1 else 2")  # Only from the second coin on.
        answer = run("same", str(game))
        self.assertEqual(codes(answer), ["not_the_same_as_before"])
        self.assertIn("score is 3. Before it was 2.", answer["problems"][0]["message"])
        self.assertEqual(answer["data"]["differences"][0], {"what": "score", "before": 2, "now": 3})
        steps = json.dumps(answer["data"]["steps"])
        scores = [run("play", folder, "--steps", steps)["data"]["observations"][-1]["state"]["score"] for folder in (answer["data"]["folder_before"], str(game))]
        self.assertEqual(scores, [2, 3])
        self.assertEqual(codes(run("same", str(game), "--steps", steps)), ["not_the_same_as_before"])
        self.assertEqual(run("same", str(game), "--steps", steps, "--ignore", "score,reward,Main/Hud")["problems"], [])

        # A game that was kept as a test comes first, and leads there at once.
        steps_there = [{k: v for k, v in step.items() if k != "expect"} for step in answer["data"]["steps"]]
        (game / "tests" / "two.play.json").write_text(json.dumps({"steps": steps_there}), encoding="utf-8")
        self.assertEqual(run("same", str(game))["data"]["in_test"], "two")
        self.git("add", "-A")
        self.git("commit", "-qm", "Second version")
        self.assertEqual(run("same", str(game), "--minutes", "0.2")["problems"], [])
        self.assertEqual(codes(run("same", str(game), "--before", "HEAD~1", "--minutes", "0.2")), ["not_the_same_as_before"])

    def test_a_game_that_looks_at_the_clock(self) -> None:
        game = self.game()
        self.change(game / "main.gd", '"score": score}', '"score": score, "clock": Time.get_ticks_usec()}')
        self.git("commit", "-qam", "With a clock")
        answer = run("same", str(game), "--minutes", "0.5")
        self.assertEqual((codes(answer), answer["ok"]), (["not_repeatable"], True))
        self.assertIn("clock", answer["problems"][0]["message"])

    def test_no_earlier_version(self) -> None:
        path = self.folder / "alone"
        run("new", str(path), "--template", "2d")
        self.assertEqual(codes(run("same", str(path))), ["no_earlier_version"])  # Not in a repository.
        game = self.game()
        for name in ("nothing", "--output=x", "HEAD~5"):
            self.assertEqual(codes(run("same", str(game), f"--before={name}")), ["no_earlier_version"], name)
        self.assertEqual(run("same", str(game), "--before", str(path), "--minutes", "0.1")["problems"], [])

        server = Server(self.folder / "game", None)
        tool = lambda **a: server.answer({"id": 1, "method": "tools/call", "params": {"name": "same", "arguments": a}})["result"]["structuredContent"]  # noqa: E731
        self.assertEqual(codes(tool(before="../alone")), ["outside_root"])
        self.assertEqual((tool(minutes=0.1)["problems"]), [])


if __name__ == "__main__":
    unittest.main()
