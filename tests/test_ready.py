"""Tests of `ready`: is this game finished? See docs/finished.md."""

import signal
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "tools"), str(REPO)]
from bouldercat import engine  # noqa: E402
from bouldercat.cli import call  # noqa: E402
from bouldercat.result import Stop  # noqa: E402

from tests.test_mcp import games_in  # noqa: E402

try:
    engine.find()
    HAS_ENGINE = True
except Stop:
    HAS_ENGINE = False


def run(*arguments: str) -> dict:
    return call(list(arguments))[0].as_dict()


def codes(answer: dict) -> list[str]:
    return [p["code"] for p in answer["problems"]]


@unittest.skipUnless(HAS_ENGINE, "no engine; run ./bouldercat setup")
class Ready(unittest.TestCase):
    def setUp(self) -> None:
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.path = Path(place.name).resolve() / "game"
        run("new", str(self.path), "--template", "2d")

    def change(self, file: str, *pairs: tuple[str, str]) -> None:
        path = self.path / file
        text = path.read_text(encoding="utf-8")
        for old, new in pairs:
            self.assertEqual(text.count(old), 1, old)
            text = text.replace(old, new)
        path.write_text(text, encoding="utf-8")

    def ready(self, *arguments: str) -> dict:
        return run("ready", str(self.path), "--minutes", "0.5", *arguments)

    def test_a_small_game(self) -> None:
        before = {p for p in self.path.rglob("*") if ".godot" not in p.parts and ".bouldercat" not in p.parts and p.suffix not in (".uid", ".import")}
        answer = self.ready()
        data = answer["data"]
        expected = ["no_icon", "no_new_game", "no_pause", "sound_nothing"]
        slow = data["parts"]["speed"]["frame_ms_p99"] > 1000 / 60  # A computer without a graphics card can really be too slow.
        if slow:
            expected.append("too_slow")
        self.assertEqual(sorted(codes(answer)), expected)
        self.assertEqual((data["ready"], data["errors"], data["warnings"]), ("almost", 0, len(expected)))
        self.assertEqual(list(data["parts"]), ["check", "play", "test", "fuzz", "pictures", "sound", "speed", "player"])
        self.assertTrue(all(part["ok"] for part in data["parts"].values()))
        self.assertEqual(data["parts"]["play"]["reached_the_end"], 3)
        for size, pictures in data["parts"]["pictures"]["pictures"].items():
            self.assertGreaterEqual(len(pictures), 2)
            self.assertTrue(all(size in name and Path(name).is_file() for name in pictures))
        self.assertIn("--only sound,speed,player" if slow else "--only sound,player", answer["next"][1])
        after = {p for p in self.path.rglob("*") if ".godot" not in p.parts and ".bouldercat" not in p.parts and p.suffix not in (".uid", ".import")}
        self.assertEqual(after, before)

    def test_the_same_mistake_is_told_once_and_errors_come_first(self) -> None:
        self.change("main.gd", ("func agent_play()", "func agent_rules() -> Dictionary:\n\treturn {\"The score stays below 3\": score < 3}\n\n\nfunc agent_play()"))
        self.change("project.godot", ("move_left={", "dance={\n\"deadzone\": 0.2,\n\"events\": [Object(InputEventKey,\"physical_keycode\":65,\"device\":-1)]\n}\nmove_left={"))
        answer = self.ready("--only", "play,fuzz,player,sound")
        self.assertEqual(answer["problems"][0]["severity"], "error")
        broken = [p for p in answer["problems"] if "below 3" in p["message"]]
        self.assertEqual((len(broken), broken[0]["found_by"][:2]), (1, ["play", "fuzz"]))
        self.assertEqual(answer["data"]["ready"], "no")
        gamepad = next(p for p in answer["problems"] if p["code"] == "no_gamepad")
        self.assertEqual((gamepad["message"], self.path.joinpath("project.godot").read_text(encoding="utf-8").splitlines()[gamepad["line"] - 1]), ("No button of a gamepad for: dance.", "dance={"))
        self.assertEqual(answer["data"]["not_looked_at"]["test"], "Left out with --only.")

    def test_what_check_finds_comes_before_everything_else(self) -> None:
        self.change("player.gd", ("extends ", "var a: int = \"b\"\nextends "))
        answer = self.ready()
        self.assertEqual((answer["data"]["ready"], list(answer["data"]["parts"])), ("no", ["check"]))
        self.assertEqual(answer["data"]["not_looked_at"]["fuzz"], "First repair what check found.")
        self.assertTrue(all(p["found_by"] == ["check"] for p in answer["problems"]))

    def test_what_a_player_expects(self) -> None:
        (self.path / "icon.svg").write_text('<svg xmlns="http://www.w3.org/2000/svg" width="8" height="8"><rect width="8" height="8" fill="red"/></svg>', encoding="utf-8")
        self.change("project.godot", ("[application]\n", "[application]\n\nconfig/icon=\"res://icon.svg\""))
        self.change("main.gd", ("func start()", "func _input(event: InputEvent) -> void:\n\tif event.is_action_pressed(\"ui_cancel\"):\n\t\tget_tree().paused = true\n\tif event.is_action_pressed(\"ui_accept\") and agent_done():\n\t\tstart()\n\n\nfunc start()"))
        answer = self.ready("--only", "player")
        self.assertEqual((answer["problems"], answer["data"]["ready"]), ([], "almost"))
        self.assertEqual({k: answer["data"]["parts"]["player"][k] for k in ("pauses", "again")}, {"pauses": True, "again": "Enter"})
        self.assertEqual(codes(run("ready", str(self.path), "--only", "tests")), ["usage"])

    @unittest.skipUnless(Path("/proc/self").is_dir(), "looks for the games in /proc")
    def test_a_signal_ends_every_game(self) -> None:
        self.change("main.gd", ("const COINS := 5", "const COINS := 500"))
        run("run", str(self.path), "--seconds", "1")
        for number in (signal.SIGTERM, signal.SIGINT):
            # A shell lets what it starts in the background ignore Ctrl+C, and that goes on to everything started from there.
            command = subprocess.Popen([sys.executable, str(REPO / "bouldercat"), "ready", str(self.path), "--only", "play,sound", "--seconds", "600"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, preexec_fn=lambda: signal.signal(signal.SIGINT, signal.SIG_DFL))
            until = time.monotonic() + 60
            while len(games_in(self.path)) < 3 and time.monotonic() < until:
                time.sleep(0.05)
            began = time.monotonic()
            command.send_signal(number)
            self.assertIn(command.wait(60), (128 + number, 130))
            self.assertLess(time.monotonic() - began, 10)
            self.assertEqual(games_in(self.path), [])

    def test_a_game_that_never_ends(self) -> None:
        self.change("main.gd", ("const COINS := 5", "const COINS := 500"))
        answer = self.ready("--only", "play", "--seconds", "4")
        self.assertEqual(codes(answer), ["not_finished"])
        self.assertIn("in 0 of 3 games within 4 seconds", answer["problems"][0]["message"])
        self.change("main.gd", ("func agent_done()", "func other()"))
        answer = self.ready("--only", "play", "--seconds", "4")
        self.assertEqual((codes(answer), answer["data"]["parts"]["play"]["ends"]), ([], False))
        self.assertIn("no agent_done()", answer["next"][0])


if __name__ == "__main__":
    unittest.main()
