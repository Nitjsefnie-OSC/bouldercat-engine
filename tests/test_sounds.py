"""Tests of listening to a running game, see "How the game sounds" in docs/playing.md."""

import json
import math
import shutil
import sys
import tempfile
import unittest
import wave
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
from bouldercat import ears, engine, hearing  # noqa: E402
from bouldercat.cli import call  # noqa: E402
from bouldercat.project import has_screen  # noqa: E402
from bouldercat.result import Stop  # noqa: E402

try:
    engine.find()
    HAS_ENGINE = True
except Stop:
    HAS_ENGINE = False


def run(*arguments: str) -> dict:
    return call(list(arguments))[0].as_dict()


def tone(pitch: float, seconds: float, loud: float, rate: int = 48000) -> list[float]:
    return [loud * math.sin(2 * math.pi * pitch * i / rate) for i in range(int(seconds * rate))]


class Numbers(unittest.TestCase):
    def test_loudness_is_what_the_standard_says(self) -> None:
        """BS.1770: a tone of 997 Hz as loud as can be is -3.01 LUFS from one loudspeaker, and 3 more from two."""
        full = tone(997, 0.4, 1.0)
        self.assertAlmostEqual(ears._loudness(full, [0.0] * len(full), 48000), -3.01, delta=0.1)
        self.assertAlmostEqual(ears._loudness(full, full, 48000), 0.0, delta=0.1)
        self.assertEqual(ears._loudness([0.0] * 100, [0.0] * 100, 48000), -80.0)

    def test_silence_does_not_count_in_the_whole(self) -> None:
        self.assertAlmostEqual(ears._together([-20.0, -20.0, -80.0, -80.0, -45.0]), -20.0)
        self.assertEqual(ears._together([-80.0]), -80.0)

    def test_a_short_fade_is_not_a_tick(self) -> None:
        """A fade of 5 milliseconds, as the hint of sound_cut_off asks for."""
        samples = tone(440, 0.2, 0.5)
        found = hearing.doubts(samples[:-30], 48000, hearing.describe(samples[:-30], 48000))
        self.assertEqual([code for code, *_ in found], ["sound_cut_off"])
        faded = [v * min(1.0, (len(samples) - i) / 240) for i, v in enumerate(samples)]
        self.assertEqual(hearing.doubts(faded, 48000, hearing.describe(faded, 48000)), [])


@unittest.skipUnless(HAS_ENGINE, "no engine: run ./bouldercat setup")
@unittest.skipUnless(has_screen() or shutil.which("xvfb-run"), "no screen")
class Games(unittest.TestCase):
    def setUp(self) -> None:
        self.folder = Path(tempfile.mkdtemp(prefix="bouldercat test "))
        self.addCleanup(shutil.rmtree, self.folder, ignore_errors=True)
        self.game = str(self.folder / "sounds")
        shutil.copytree(REPO / "tests" / "projects" / "sounds", self.game)

    def test_every_mistake_is_heard(self) -> None:
        """Each second of the game has another one, and the first has none."""
        answer = run("run", self.game, "--sound", "--seconds", "9.5")
        found = {(p["code"], p["message"].split(" (")[0].split(" ")[0].removeprefix("Main/").rstrip(":")) for p in answer["problems"]}
        self.assertEqual(found, {
            ("sound_too_loud", "At"), ("sound_silent", "Silent"), ("sound_unheard", "Muted"), ("sound_stopped", "Gone"),
            ("sound_stopped", "Again"), ("sound_drowned", "Covered"), ("sound_double", "music"),
        }, answer)
        texts = " ".join(p["message"] for p in answer["problems"])
        self.assertIn("At 2.0 s everything together is 5.1 dB louder", texts)
        self.assertIn("The loudest then: Main/LoudA, Main/LoudB, Main/LoudC.", texts)
        self.assertIn("because its node was removed", texts)
        self.assertIn("Main/Again was cut off 2 times", texts)
        self.assertTrue(answer["ok"], answer)  # They are warnings.
        sound = answer["data"]["sound"]
        self.assertEqual(sound["course"][0], "0")
        self.assertGreater(int(sound["course"][1]), 5)
        fine = sound["heard"][0]
        self.assertEqual((fine["node"], fine["times"], fine["seconds"]), ("Main/Fine", 1, 0.3))
        self.assertAlmostEqual(fine["at"][0], 1.0, delta=0.04)
        self.assertIn("a tone of about 440 Hz (A4)", fine["sounds"])
        self.assertAlmostEqual(fine["loudness"], -14.7, delta=0.5)  # 0.2 is -14 dB, a sine is 3 less, and two loudspeakers 3 more.
        self.assertEqual(sound["heard"][-1]["file"], "music")
        with wave.open(sound["file"]) as file:
            self.assertAlmostEqual(file.getnframes() / file.getframerate(), 9.5, delta=0.1)

    def test_playing_sounds_the_same_every_time(self) -> None:
        files = []
        for _ in range(2):
            answer = run("play", self.game, "--sound", "--steps", json.dumps([{"frames": 50}, {"until": {"sounds": {"has": "AudioStreamWAV"}}}, {"frames": 25}]))
            self.assertEqual([h["node"] for h in answer["data"]["sound"]["heard"]], ["Main/Fine"], answer)
            self.assertEqual(answer["problems"], [])
            files.append(Path(answer["data"]["sound"]["file"]).read_bytes())
        self.assertEqual(files[0], files[1])

    def test_a_game_without_sound(self) -> None:
        Path(self.game, "main.gd").write_text("extends Node2D\n", encoding="utf-8")
        answer = run("run", self.game, "--sound", "--seconds", "0.5")
        self.assertEqual([p["code"] for p in answer["problems"]], ["sound_nothing"], answer)
        self.assertEqual(run("play", self.game, "--sound", "--players", "2")["problems"][0]["code"], "usage")

    def test_the_templates_sound_right(self) -> None:
        """Among them are motors, wind and music that go round, which tick when the end doesn't fit the beginning."""
        for template in ("racing", "shooter", "multiplayer"):
            with self.subTest(template):
                path = str(self.folder / template)
                run("new", path, "--template", template)
                answer = run("run", path, "--sound", "--seconds", "1.5")
                self.assertEqual(answer["problems"], [])
                self.assertGreater(answer["data"]["sound"]["loudness"], -50, answer)


if __name__ == "__main__":
    unittest.main()
