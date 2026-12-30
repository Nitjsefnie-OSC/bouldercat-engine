"""Tests of `tune`: other numbers in a game, and what comes out. See docs/tuning.md."""

import json
import os
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
from bouldercat import engine  # noqa: E402
from bouldercat.cli import call  # noqa: E402
from bouldercat.mcp import Server  # noqa: E402
from bouldercat.result import Stop  # noqa: E402
from bouldercat.tune import _copy, _find, _meant, _split  # noqa: E402

try:
    engine.find()
    HAS_ENGINE = True
except Stop:
    HAS_ENGINE = False


def run(*arguments: str) -> dict:
    return call(list(arguments))[0].as_dict()


def codes(answer: dict) -> list[str]:
    return [p["code"] for p in answer["problems"]]


class Values(unittest.TestCase):
    def setUp(self) -> None:
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.project = Path(place.name).resolve() / "game"
        files = {
            "project.godot": 'config_version=5\n\n[application]\n\nconfig/name="Game"\n',
            "actors/player.gd": '@tool\nextends Node\nconst SPEED := 220.0 # Pixels.\n@export_range(0, 10) var jump: float = 4.5\nstatic var lives = 3\nvar way := Vector2(1, 2)\n\n\nfunc a() -> void:\n\tvar lives := 5\n\tvar far = 2 if lives > 3 else 1\n',
            "weapons.gd": 'extends Node\nconst KINDS := {\n\t"rifle": {"damage": 10, "rate": 0.1}, # 7 in the old game\n\t"rocket": {"damage": -90},\n}\n',
            "enemy.tscn": '[gd_scene format=3]\n\n[sub_resource type="CircleShape2D" id="round"]\nradius = 8.0\n\n[node name="Enemy" type="Node2D"]\nposition = Vector2(3, 4)\nspeed = 40.0\n\n[node name="Eye" type="Node2D" parent="."]\nspeed = 2.0\n',
            "levels.json": '{"gravity": 900, "name": "One", "waves": [3, 5]}\n',
        }
        for name, text in files.items():
            (self.project / name).parent.mkdir(parents=True, exist_ok=True)
            (self.project / name).write_text(text, encoding="utf-8")

    def test_where_a_value_is(self) -> None:
        for given, value, line in (
            ("player.gd:SPEED", "220.0", 3), ("res://actors/player.gd:jump", "4.5", 4), ("player.gd:way", "Vector2(1, 2)", 6), ("player.gd:3", "220.0", 3), ("player.gd:far", "2 if lives > 3 else 1", 11),
            ("weapons.gd:3:2", "0.1", 3), ("weapons.gd:4", "-90", 4), ("enemy.tscn:Enemy:speed", "40.0", 8), ("enemy.tscn:Eye:speed", "2.0", 11), ("enemy.tscn:radius", "8.0", 4), ("levels.json:gravity", "900", 1), ("levels.json:1:2", "3", 1),
            ("project.godot:config/name", '"Game"', 5),
        ):
            with self.subTest(given):
                place = _find(self.project, given)
                self.assertEqual((place.value, place.line), (value, line))

    def test_what_is_wrong_is_told(self) -> None:
        for given, message, hint in (
            ("player.gd:SPED", "no value with the name SPED", "Did you mean SPEED?"), ("player.gd:lives", "2 values with the name lives", "player.gd:5"), ("weapons.gd:3", "has 2 numbers: 10, 0.1", "weapons.gd:3:2 is the second"),
            ("weapons.gd:90", "has 6 lines", ""), ("none.gd:A", "There is no file none.gd", ""), ("enemy.tscn:speed", "2 values", ""), ("player.gd", "names no value", ""), ("../other.gd:A", "There is no file", ""),
        ):
            with self.subTest(given), self.assertRaises(Stop) as stop:
                _find(self.project, given)
            self.assertIn(message, stop.exception.message)
            self.assertIn(hint, stop.exception.hint)

    def test_how_values_are_written(self) -> None:
        self.assertEqual(_split('1, Vector2(2, 3),"a,b", x1.5'), ["1", "Vector2(2, 3)", '"a,b"', "x1.5"])
        speed, damage, way = (_find(self.project, name) for name in ("player.gd:SPEED", "weapons.gd:3:1", "player.gd:way"))
        self.assertEqual([_meant(speed, v) for v in ("x0.5", "*1.1", "300", "x100000")], ["110.0", "242.0", "300", "2.2e+07"])
        self.assertEqual(_meant(damage, "x1.26"), "13")
        with self.assertRaises(Stop):
            _meant(way, "x2")

    def test_the_game_itself_stays_as_it_is(self) -> None:
        before = {p: p.read_bytes() for p in self.project.rglob("*") if p.is_file()}
        places = [_find(self.project, name) for name in ("player.gd:SPEED", "player.gd:jump", "enemy.tscn:Eye:speed")]
        (self.project / ".godot" / "editor").mkdir(parents=True)
        (self.project / ".godot" / "uid_cache.bin").write_bytes(b"1")
        copy = self.project / ".bouldercat" / "tune" / "1"
        _copy(self.project, copy, places, ("1.0", "22.5", "Vector2(1, 1)"))
        text = (copy / "actors" / "player.gd").read_text(encoding="utf-8")
        self.assertIn("const SPEED := 1.0 # Pixels.", text)
        self.assertIn("var jump: float = 22.5\n", text)
        self.assertIn("speed = Vector2(1, 1)", (copy / "enemy.tscn").read_text(encoding="utf-8"))
        self.assertFalse((copy / ".godot" / "editor").exists())
        self.assertFalse(os.path.samefile(copy / ".godot" / "uid_cache.bin", self.project / ".godot" / "uid_cache.bin"))
        shutil.rmtree(self.project / ".bouldercat")
        self.assertEqual({p: p.read_bytes() for p in before}, before)


@unittest.skipUnless(HAS_ENGINE, "no engine; run ./bouldercat setup")
class Games(unittest.TestCase):
    def setUp(self) -> None:
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.path = Path(place.name) / "game"

    def test_the_game_plays_itself_with_each_value(self) -> None:
        run("new", str(self.path), "--template", "2d")
        answer = run("tune", str(self.path), "--set", "player.gd:SPEED=110,440", "--tries", "3", "--measure", "player:x")
        self.assertEqual(answer["problems"], [])
        self.assertEqual((answer["data"]["played_by"], answer["data"]["tries"]), ("agent_play()", 3))
        games = answer["data"]["games"]
        self.assertEqual([(g["set"]["player.gd:SPEED"], g["skill"], g.get("now", False)) for g in games], [("220.0", 1, True), ("220.0", 0.8, True), ("110", 1, False), ("110", 0.8, False), ("440", 1, False), ("440", 0.8, False)])
        self.assertGreater(games[2]["seconds"], 1.6 * games[0]["seconds"])
        self.assertIn("seconds", games[2]["more"])
        self.assertIn("seconds", games[4]["less"])
        self.assertNotIn("score", games[0])  # Always all of them.
        self.assertIn("player:x, most", games[0])
        self.assertFalse((self.path / ".bouldercat" / "tune").exists())
        self.assertIn("SPEED := 220.0", (self.path / "player.gd").read_text(encoding="utf-8"))

    def test_one_jump(self) -> None:
        run("new", str(self.path), "--template", "platformer")
        answer = run("tune", str(self.path), "--set", "player.gd:JUMP=x1.2", "--set", "player.gd:GRAVITY=1800.0,1500", "--steps", '[{"frames": 40}, {"frames": 60, "actions": ["jump"]}]', "--measure", "player:y", "--tries", "1")
        self.assertEqual((answer["problems"], answer["data"]["played_by"]), ([], "--steps"))
        highest = [g["player:y, least"] for g in answer["data"]["games"]]
        self.assertEqual(len(highest), 3)
        self.assertGreater(highest[0], highest[1])
        self.assertGreater(highest[1], highest[2])

    def test_a_value_that_does_nothing(self) -> None:
        run("new", str(self.path), "--template", "2d")
        script = self.path / "main.gd"
        script.write_text(script.read_text(encoding="utf-8") + "\n\nvar nobody_uses_this := 3\n", encoding="utf-8")
        answer = run("tune", str(self.path), "--set", "main.gd:nobody_uses_this=4,5", "--tries", "2", "--skill", "0.9")
        self.assertEqual((codes(answer), len(answer["data"]["games"])), (["no_difference"], 3))

    def test_through_mcp(self) -> None:
        run("new", str(self.path), "--template", "2d")
        server = Server(self.path.parent, None)
        self.addCleanup(server.close)
        steps = [{"frames": 30, "actions": ["move_right"]}]
        answer = server.tool("tune", {"project": "game", "set": ["player.gd:SPEED=x2", "main.gd:COINS=5,2"], "steps": steps, "tries": 1, "measure": "player:x"})
        self.assertEqual((answer["problems"], len(answer["data"]["games"])), ([], 3))
        far = [game["player:x, most"] for game in answer["data"]["games"]]
        self.assertAlmostEqual(far[1] - far[0], 220 * 30 / 60, delta=5)

    def test_what_goes_wrong_names_the_value(self) -> None:
        run("new", str(self.path), "--template", "2d")
        script = self.path / "main.gd"
        script.write_text(script.read_text(encoding="utf-8").replace("func agent_play()", "func other()"), encoding="utf-8")
        answer = run("tune", str(self.path), "--set", 'main.gd:COINS=2,"many"', "--tries", "1", "--seconds", "3")
        self.assertIn("With main.gd:COINS = \"many\": ", answer["problems"][0]["message"])
        self.assertFalse(any("COINS = 2" in p["message"] or "COINS = 5" in p["message"] for p in answer["problems"]))
        self.assertEqual((codes(answer)[-1], answer["data"]["played_by"]), ("no_agent_play", "chance"))
        self.assertEqual(codes(run("tune", str(self.path), "--set", "main.gd:COINS=" + ",".join(map(str, range(50))))), ["usage"])
        self.assertEqual(codes(run("tune", str(self.path), "--set", "main.gd:COINS=2", "--skill", "3")), ["usage"])

    def test_measure_in_play(self) -> None:
        run("new", str(self.path), "--template", "2d")
        steps = [{"frames": 30, "actions": ["move_right"]}, {"frames": 20, "actions": ["move_left"], "measure": ["player:x", "Main/Player:velocity:x"]}, {"measure": ["lives"]}]
        answer = run("play", str(self.path), "--steps", json.dumps(steps))
        measured = answer["data"]["observations"][2]["measured"]
        self.assertAlmostEqual(measured["player:x"]["most"] - measured["player:x"]["least"], 220 * 19 / 60, places=1)
        self.assertEqual(measured["Main/Player:velocity:x"], {"least": -220, "most": -220})
        self.assertEqual(codes(answer), ["not_measured"])


if __name__ == "__main__":
    unittest.main()
