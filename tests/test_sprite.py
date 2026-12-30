"""Tests `sprite`: figures and things that move, drawings in text, and the files that a game uses."""

from __future__ import annotations

import json
import re
import struct
import sys
import tempfile
import unittest
import zlib
from pathlib import Path

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "tools"), str(REPO / "tests")]

from bouldercat import pixels, sprite, sprites, things  # noqa: E402
from test_tools import HAS_ENGINE, run  # noqa: E402

SHIP = {"colors": {"r": "#d8403f", "w": "#f4f4f4"}, "clips": {"idle": {"fps": 10, "loop": True, "frames": [["..ww", ".rww", "rrww", "r..w"], ["..ww", ".rww", "rrww", "r.ww"]]}}}


def codes(answer: dict) -> list[str]:
    return [p["code"] for p in answer["problems"]]


class Drawing(unittest.TestCase):
    def test_every_kind_moves(self) -> None:
        for kind in [*sprites.KINDS, *things.THINGS]:
            with self.subTest(kind):
                recipe = sprite._whole({"make": kind}, 1, "")
                sprite.check(recipe)
                clips, about = sprite._frames(recipe, [], "side", 1, 1.0, "dark")
                for name, clip in clips.items():
                    frames = clip["frames"]
                    self.assertTrue(frames[0].box(), name)
                    if len(frames) > 1:
                        self.assertGreater(len({tuple(f.points) for f in frames}), 1, f"{name} stands still")
                    if name in ("idle", "walk") and recipe.get("figure") in ("person", "animal"):
                        self.assertEqual({f.box()[1] + f.box()[3] for f in frames}, {about["feet"][1] + 1}, f"{name}: the feet leave the ground")
                first = next(iter(clips.values()))["frames"][0]
                self.assertLess(max(first.width, first.height), 96)

    def test_nothing_falls_off_the_canvas(self) -> None:
        for kind in ("wizard", "dragon", "horse", "tree", "flag", "explosion"):
            recipe = sprite._whole({"make": kind}, 1, "")
            for view in sprite.VIEWS:
                clips, about = sprite._frames(recipe, [], view, 1, 0.5, "dark")
                scale = 0.5 * things.LARGER.get(kind, 1.0)
                first = next(iter(clips.values()))["frames"][0]
                self.assertLess(first.width, round(112 * scale) - 1, (kind, view))
                self.assertLess(first.height, round(88 * scale) - 1, (kind, view))

    def test_png_goes_round(self) -> None:
        some = pixels.Picture(3, 2, [(1, 2, 3, 255), pixels.CLEAR, (9, 9, 9, 128), (255, 0, 0, 255), (0, 255, 0, 255), (1, 2, 3, 255)])
        many = pixels.Picture(20, 20, [(i % 256, i // 2, 7, 255) for i in range(400)])
        for picture in (some, many):
            back = pixels.read(pixels.png(picture))
            self.assertEqual((back.width, back.height, back.points), (picture.width, picture.height, picture.points))

    def test_png_of_others(self) -> None:
        def png(kind: int, bits: int, wide: int, rows: list[bytes], *more: tuple[bytes, bytes]) -> bytes:
            chunks = [(b"IHDR", struct.pack(">IIBBBBB", wide, len(rows), bits, kind, 0, 0, 0)), *more, (b"IDAT", zlib.compress(b"".join(rows))), (b"IEND", b"")]
            return b"\x89PNG\r\n\x1a\n" + b"".join(struct.pack(">I", len(d)) + n + d + struct.pack(">I", zlib.crc32(n + d)) for n, d in chunks)

        # Every way to store a row as the difference with its neighbors: all give the rows 10 20 30, 11 22 33 and so on.
        rows = [b"\x00" + bytes([10, 20, 30]), b"\x01" + bytes([11, 11, 11]), b"\x02" + bytes([1, 2, 3]), b"\x03" + bytes([7, 7, 7]), b"\x04" + bytes([1, 1, 1])]
        gray = [c[0] for c in pixels.read(png(0, 8, 3, rows)).points]
        self.assertEqual(gray, [10, 20, 30, 11, 22, 33, 12, 24, 36, 13, 25, 37, 14, 26, 38])
        few = pixels.read(png(3, 2, 5, [b"\x00\x1b\x40"], (b"PLTE", bytes(range(12))), (b"tRNS", b"\x00\x80")))
        self.assertEqual(few.points, [pixels.CLEAR, (3, 4, 5, 128), (6, 7, 8, 255), (9, 10, 11, 255), (3, 4, 5, 128)])
        self.assertEqual(pixels.read(png(0, 1, 3, [b"\x00\xa0"])).points, [(255,) * 4, (0, 0, 0, 255), (255,) * 4])
        self.assertEqual(pixels.read(png(4, 8, 1, [b"\x00\x05\x06"])).points, [(5, 5, 5, 6)])
        self.assertEqual(pixels.read(png(2, 8, 2, [b"\x00\x01\x02\x03\x04\x05\x06"], (b"tRNS", b"\x00\x01\x00\x02\x00\x03"))).points, [pixels.CLEAR, (4, 5, 6, 255)])
        for broken in (b"GIF89a", png(0, 16, 1, [b"\x00\x00\x00"]), png(0, 8, 3, rows)[:60], png(0, 8, 9999, [b"\x00"] * 9999)):
            with self.assertRaises(pixels.NotReadable):
                pixels.read(broken)

    def test_mistakes_are_told_in_words(self) -> None:
        def drawn(**more: object) -> dict:
            return {**SHIP, **more}

        for recipe, words in (
            ({}, "one of: 'make'"),
            ({"make": "hero", "hat": "helm"}, "'hat' has to be one of: none, pointed, helmet"),
            ({"make": "hero", "wings": "bat"}, "A person has no 'wings'"),
            ({"make": "hero", "colors": {"shrit": "#ff0000"}}, "Did you mean 'shirt'"),
            ({"make": "hero", "colors": {"shirt": "red"}}, "names and colors"),
            ({"make": "hero", "head": 9}, "from 0.2 to 3"),
            ({"make": "coin", "hat": "cap"}, "only have 'colors'"),
            ({"make": "cat", "parts": [{"shape": "ball", "color": "#ffffff"}]}, "An animal has no 'parts'".replace("An", "A")),
            ({"figure": "car"}, "There are: person, animal"),
            ({"parts": []}, "1 to 300"),
            ({"parts": [{"shape": "cone", "color": "#ffffff"}]}, "There are: ball, tube"),
            ({"parts": [{"shape": "tube", "color": "#ffffff"}]}, "needs 'line'"),
            ({"parts": [{"shape": "ball", "color": "steel"}]}, "a name from 'colors'"),
            ({"parts": [{"shape": "ball", "color": "#ffffff", "at": [1, 2]}]}, "[x, y, z]"),
            ({"parts": [{"shape": "ball", "color": "#ffffff", "radius": 0}]}, "above 0"),
            ({"parts": [{"shape": "ball", "color": "#ffffff", "on": "head"}]}, "a person"),
            ({"parts": [{"shape": "ball", "color": "#ffffff"}], "clips": {"idle": {"moves": [{"parts": "leg"}]}}}, "no part has that 'name'"),
            (drawn(clips={"idle": {"frames": [["..ww", ".rw"]]}}), "Row 2 of frame 1 of 'idle' has 3 signs, and the others have 4"),
            (drawn(clips={"idle": {"frames": [["..wx"]]}}), "has the sign 'x'"),
            (drawn(clips={"idle": {"frames": [["ww"], ["w"]]}}), "All frames need the same size"),
            (drawn(clips={"idle": {"frames": [["w"]], "fps": 0}}), "from 0.1 to 60"),
            (drawn(clips={"my walk": {"frames": [["w"]]}}), "name of a clip"),
            (drawn(colors={"red": "#ff0000"}), "one sign"),
        ):
            with self.subTest(recipe), self.assertRaises(sprite.Wrong) as wrong:
                sprite.check(sprite._whole(recipe, 1, ""))
            self.assertIn(words, str(wrong.exception))

    def test_recipes_of_the_documentation(self) -> None:
        recipes = [json.loads(code) for code in re.findall(r"(?ms)^```json\n(.*?)^```", (REPO / "docs/sprites.md").read_text(encoding="utf-8"))]
        self.assertGreater(len(recipes), 2)
        for recipe in recipes:
            whole = sprite._whole(recipe, 1, "")
            sprite.check(whole)
            self.assertTrue(sprite._frames(whole, [], "side", 1, 1.0, "dark")[0])


class Files(unittest.TestCase):
    def setUp(self) -> None:
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name).resolve() / "game"
        run("new", str(self.path), "--template", "2d")

    def sprite(self, *arguments: str) -> dict:
        return run("sprite", str(self.path), *arguments)

    def test_list(self) -> None:
        kinds = self.sprite()["data"]["can_make"]
        self.assertIn("hero", kinds["figures"])
        self.assertIn("coin", kinds["things"])
        answer = self.sprite("sprites/x", "--make", "wizzard")
        self.assertEqual((codes(answer), "wizard" in answer["problems"][0]["hint"]), (["sprite_unknown"], True))
        self.assertEqual(codes(self.sprite("../x", "--make", "coin")), ["outside_project"])
        self.assertEqual(codes(self.sprite("x", "--make", "coin", "--clips", "fly")), ["usage"])

    def test_the_same_each_time(self) -> None:
        def made(*arguments: str) -> bytes:
            self.sprite("sprites/one", *arguments)
            return (self.path / "sprites/one.png").read_bytes()

        first = made("--make", "person", "--clips", "idle")
        self.assertEqual(first, made("--make", "person", "--clips", "idle"))
        self.assertNotEqual(first, made("--make", "person", "--clips", "idle", "--seed", "2"))
        self.assertNotEqual(first, made("--make", "person", "--clips", "idle", "--color", "#ff00ff"))
        four = made("--make", "person", "--palette", "#0f380f,#306230,#8bac0f,#9bbc0f")
        self.assertEqual({pixels.written(c) for c in pixels.read(four).points if c[3]}, {"#0f380f", "#306230", "#8bac0f", "#9bbc0f"})

    def test_ways_to_look(self) -> None:
        self.assertEqual(list(self.sprite("sprites/a", "--make", "cat", "--view", "above", "--clips", "walk")["data"]["clips"]), ["walk_down", "walk_right", "walk_up", "walk_left"])
        self.assertEqual(len(self.sprite("sprites/a", "--make", "cat", "--view", "corner", "--clips", "walk")["data"]["clips"]), 8)
        self.assertEqual(list(self.sprite("sprites/a", "--make", "chest", "--view", "above")["data"]["clips"]), ["idle", "open"])

    def test_a_drawing_there_and_back(self) -> None:
        self.assertEqual(self.sprite("sprites/ship", "--recipe", json.dumps(SHIP))["problems"], [])
        back = self.sprite("sprites/ship.png", "--read")["data"]
        self.assertEqual((back["frame_size"], back["clips"]), ([4, 4], {"idle": 2}))
        recipe = json.loads(back["recipe"])
        self.assertEqual(recipe["clips"]["idle"]["fps"], 10)
        signs = {sign: {"#d8403f": "r", "#f4f4f4": "w"}[c] for sign, c in recipe["colors"].items()}
        self.assertEqual([["".join(signs.get(s, s) for s in row) for row in frame] for frame in recipe["clips"]["idle"]["frames"]], SHIP["clips"]["idle"]["frames"])
        (self.path / "sprites/ship.tres").unlink()  # As a picture of somebody else.
        self.assertEqual(self.sprite("sprites/ship.png", "--read", "--frame", "4x4")["data"]["clips"], {"idle": 2})
        self.assertEqual(codes(self.sprite("sprites/ship.png", "--read", "--frame", "40x4")), ["usage"])
        self.assertEqual(codes(self.sprite("sprites/none.png", "--read")), ["file_not_found"])

    def test_what_is_probably_wrong_in_a_drawing(self) -> None:
        def doubts(clips: dict) -> list[str]:
            return codes(self.sprite("sprites/odd", "--recipe", json.dumps({"colors": SHIP["colors"], "clips": clips})))

        self.assertEqual(doubts({"walk": {"frames": [["ww", "ww", ".."], ["ww", "ww", "ww"], ["w.", "ww", "ww"]]}}), ["sprite_jumps"])
        self.assertEqual(doubts({"spin": {"frames": [["ww", "ww"], ["ww", "ww"]]}}), ["sprite_stands_still"])
        self.assertEqual(doubts({"spin": {"frames": [["ww..", "ww..", "...r"], ["ww..", "ww..", "...."]]}}), ["sprite_loose_point"])
        self.assertEqual(doubts({"spin": {"frames": [["ww"], [".."]]}}), ["sprite_empty"])

    @unittest.skipUnless(HAS_ENGINE, "needs the engine")
    def test_in_a_game(self) -> None:
        self.assertTrue(self.sprite("sprites/hero", "--make", "hero")["ok"])
        self.assertTrue(self.sprite("sprites/oak", "--make", "tree")["ok"])
        answer = run("scene", str(self.path), "main.tscn", "--edit", json.dumps([{"add": "res://sprites/hero.tscn", "name": "Hero", "set": {"position": [100, 100]}}]))
        self.assertTrue(answer["ok"], answer)
        (self.path / "tests/test_sprite.gd").write_text('''extends RefCounted


func test_hero(t) -> void:
	var main: Node = await t.scene("res://main.tscn")
	var hero: AnimatedSprite2D = main.get_node("Hero")
	var clips := hero.sprite_frames
	t.eq(clips.get_animation_names().size(), 10)
	t.eq(clips.get_frame_count("walk"), 8)
	t.eq([clips.get_animation_loop("walk"), clips.get_animation_loop("jump")], [true, false])
	t.eq(clips.get_animation_speed("walk"), 10.0)
	t.ok(hero.is_playing(), "it stands still")
	# The lowest point that can be seen is at its origin, with the line around it below that.
	var picture := clips.get_frame_texture("idle", 0).get_image()
	var lowest := picture.get_used_rect().end.y - picture.get_height() / 2.0 + hero.offset.y
	t.ok(lowest >= 0.0 and lowest <= 2.0, "its feet are at %s" % lowest)
''', encoding="utf-8")
        answer = run("test", str(self.path), "--filter", "test_hero")
        self.assertTrue(answer["ok"], answer)
        self.assertEqual(run("check", str(self.path))["problems"], [])


if __name__ == "__main__":
    unittest.main()
