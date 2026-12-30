"""Tests of games that play themselves with agent_play(), see docs/playing.md."""

import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
from bouldercat import engine  # noqa: E402
from bouldercat.cli import call  # noqa: E402
from bouldercat.project import wrong_step  # noqa: E402
from bouldercat.result import Stop  # noqa: E402

try:
    engine.find()
    HAS_ENGINE = True
except Stop:
    HAS_ENGINE = False


def run(*arguments: str) -> dict:
    return call(list(arguments))[0].as_dict()


def codes(answer: dict) -> list[str]:
    return [p["code"] for p in answer["problems"]]


class Steps(unittest.TestCase):
    def test_what_goes_with_bot(self) -> None:
        for step in ({"bot": True}, {"bot": 0.5, "frames": 60, "until": {"done": True}}, {"bot": 0, "record": True}):
            self.assertEqual(wrong_step(step), "")
        self.assertIn("from 0 to 1", wrong_step({"bot": 2}))
        self.assertIn("from 0 to 1", wrong_step({"bot": False}))
        self.assertIn("Leave out actions, mouse", wrong_step({"bot": True, "mouse": {"x": 1}, "actions": ["jump"]}))


@unittest.skipUnless(HAS_ENGINE, "no engine; run ./bouldercat setup")
class Games(unittest.TestCase):
    def setUp(self) -> None:
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.folder = Path(place.name)

    def new(self, template: str) -> str:
        path = str(self.folder / template)
        self.assertEqual(run("new", path, "--template", template)["problems"], [])
        return path

    def play(self, path: str, *steps: dict, **options: str) -> dict:
        return run("play", path, "--steps", json.dumps(steps), *(f"--{k}={v}" for k, v in options.items()))

    def test_templates_play_themselves_to_the_end(self) -> None:
        for template, seconds in (("2d", 15), ("3d", 10), ("balance", 10), ("platformer", 40), ("complete", 40), ("world", 60)):
            with self.subTest(template):
                answer = self.play(self.new(template), {"bot": True, "frames": seconds * 60, "until": {"done": True}, "nodes": False})
                self.assertEqual(answer["problems"], [])
                self.assertTrue(answer["data"]["observations"][0]["bot"])

    def test_who_reacts_less_does_worse(self) -> None:
        path = self.new("platformer")
        steps = [step for skill in (1, 0.6) for step in ({"cmd": "reset", "seed": 1}, {"bot": skill, "frames": 1500, "nodes": False})]
        seen = [o["state"] for o in self.play(path, *steps)["data"]["observations"]]
        self.assertEqual(seen[2]["falls"], 0)
        self.assertGreater(seen[4]["falls"], 0)

    def test_what_was_recorded_does_the_same(self) -> None:
        path = self.new("world")  # Strengths with many decimals.
        first = self.play(path, {"cmd": "reset", "seed": 2}, {"bot": 0.7, "frames": 400, "record": True})["data"]["observations"][-1]
        self.assertGreater(len(first["recorded"]), 20)
        self.assertNotIn("bot", json.dumps(first["recorded"]))
        again = self.play(path, {"cmd": "reset", "seed": 2}, *first["recorded"])["data"]["observations"][-1]
        self.assertEqual((again["state"], again["frame"]), (first["state"], first["frame"]))
        parts = self.play(path, {"cmd": "reset", "seed": 2}, *[{"bot": 0.7, "frames": 40}] * 10)["data"]["observations"][-1]
        self.assertEqual(parts["state"], first["state"])

    def test_random_play_gets_to_the_end(self) -> None:
        answer = run("fuzz", self.new("platformer"), "--minutes", "6")
        self.assertEqual(answer["problems"], [])
        self.assertGreater(answer["data"]["reached_the_end"], 0)

    def test_the_bot_of_before_plays_both_versions(self) -> None:
        old = self.new("2d")
        new = shutil.copytree(old, self.folder / "new")
        script = new / "main.gd"
        script.write_text(script.read_text(encoding="utf-8").replace("absf(to.x) > 4.0", "absf(to.x) > 9.0"), encoding="utf-8")
        self.assertEqual(run("same", str(new), "--before", old, "--minutes", "1")["problems"], [])
        script.write_text(script.read_text(encoding="utf-8").replace("COINS := 5", "COINS := 4"), encoding="utf-8")
        self.assertEqual(codes(run("same", str(new), "--before", old, "--minutes", "1")), ["not_the_same_as_before"])

    def test_without_agent_play_or_with_nonsense(self) -> None:
        path = self.new("2d")
        script = Path(path, "main.gd")
        text = script.read_text(encoding="utf-8")
        script.write_text(text.replace("func agent_play() -> Array:", "func agent_play() -> Variant:\n\tif score == 0:\n\t\treturn 3"), encoding="utf-8")
        answer = self.play(path, {"bot": True, "frames": 20})
        self.assertEqual(codes(answer), ["bad_play"])
        self.assertIn("Main gives 3", answer["problems"][0]["message"])
        script.write_text(text.replace("agent_play", "plays"), encoding="utf-8")
        answer = self.play(path, {"bot": True})
        self.assertEqual((codes(answer), answer["data"]["observations"][0]["bot"]), (["no_agent_play"], False))
        test = "extends RefCounted\n\n\nfunc test_bot(t) -> void:\n\tawait t.scene(\"res://main.tscn\")\n\tawait t.step({\"bot\": true, \"frames\": 9})\n\tt.ok(true)\n"
        Path(path, "tests", "test_bot.gd").write_text(test, encoding="utf-8")
        answer = run("test", path, "--filter", "test_bot")
        self.assertEqual(codes(answer), ["test_failed"])
        self.assertIn("can't play itself", answer["problems"][0]["message"])

    def test_a_whole_step_and_keys(self) -> None:
        path = self.new("2d")
        script = Path(path, "main.gd")
        text = script.read_text(encoding="utf-8")
        begin = text.index("func agent_play()")
        script.write_text(text[:begin] + 'var clicks := 0\n\n\nfunc _input(event: InputEvent) -> void:\n\tclicks += int(event is InputEventMouseButton and event.pressed or event is InputEventKey and event.pressed)\n\n\nfunc agent_play() -> Dictionary:\n\treturn {"mouse": {"x": 100, "y": 40, "click": "left"}, "keys": ["A"]} if clicks < 5 else {}\n', encoding="utf-8")
        answer = self.play(path, {"bot": True, "frames": 30, "expect": {"Main:clicks": 5}, "record": True})
        self.assertEqual(answer["problems"], [])
        self.assertEqual(answer["data"]["observations"][-1]["recorded"][0], {"frames": 1, "keys": ["A"], "mouse": {"x": 100, "y": 40, "click": "left"}})

    def test_several_players(self) -> None:
        answer = self.play(self.new("multiplayer"), {"bot": True, "frames": 330, "nodes": False}, {"bot": True, "players": {"2": {"actions": ["jump"]}}, "frames": 120}, players="2")
        self.assertEqual(answer["problems"], [])
        places = [{k: v["state"]["you"]["place"] for k, v in o["players"].items()} for o in answer["data"]["observations"][1:]]
        self.assertNotEqual(places[0]["1"], places[1]["1"])


if __name__ == "__main__":
    unittest.main()
