"""Tests of the MCP server as a program: progress, several tools at the same time, and cancelling. See docs/mcp.md."""

import json
import os
import queue
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO / "tools"))
from bouldercat import engine, progress  # noqa: E402
from bouldercat.mcp import Turns  # noqa: E402
from bouldercat.result import Stop  # noqa: E402

try:
    engine.find()
    HAS_ENGINE = True
except Stop:
    HAS_ENGINE = False


class Program:
    """The program of an agent, as far as the server can tell."""

    def __init__(self, root: Path):
        self.process = subprocess.Popen([sys.executable, str(REPO / "bouldercat"), "mcp", "--root", str(root)], stdin=subprocess.PIPE, stdout=subprocess.PIPE, encoding="utf-8")
        self.said: queue.Queue[dict[str, Any] | None] = queue.Queue()
        threading.Thread(target=self._read, daemon=True).start()
        self.kept: list[dict[str, Any]] = []

    def _read(self) -> None:
        for line in self.process.stdout:
            self.said.put(json.loads(line))
        self.said.put(None)

    def say(self, method: str, number: Any = None, **params: Any) -> None:
        self.process.stdin.write(json.dumps({"jsonrpc": "2.0", **({"id": number} if number is not None else {}), "method": method, "params": params}) + "\n")
        self.process.stdin.flush()

    def call(self, number: Any, tool: str, token: Any = None, **arguments: Any) -> None:
        self.say("tools/call", number, name=tool, arguments=arguments, **({"_meta": {"progressToken": token}} if token is not None else {}))

    def next(self, timeout: float = 100) -> dict[str, Any] | None:
        message = self.said.get(timeout=timeout)
        if message:
            self.kept.append(message)
        return message

    def answer(self, number: Any) -> dict[str, Any]:
        """Reads until the answer to this request."""
        while message := self.next():
            if message.get("id") == number:
                return message["result"]["structuredContent"] if "result" in message and "structuredContent" in message["result"] else message
        raise AssertionError(f"The server ended without an answer to {number}: {self.kept}")

    def close(self) -> None:
        try:
            self.process.stdin.close()
        except OSError:
            pass
        self.process.wait(30)
        self.process.stdout.close()


def games_in(folder: Path) -> list[str]:
    """The programs that run a game in this folder. Only where there is /proc."""
    found = []
    for place in Path("/proc").glob("[0-9]*/cmdline"):
        try:
            line = place.read_bytes().decode("utf-8", "replace")
        except OSError:
            continue
        if str(folder) in line and "--path" in line:
            found.append(line)
    return found


class Order(unittest.TestCase):
    def test_who_waits_for_whom(self) -> None:
        turns, root = Turns(), Path("/games")
        calls = {name: progress.Job() for name in ("a", "a again", "b", "all", "docs", "game1")}
        for name, touches in (("a", [root / "a"]), ("a again", [root / "a"]), ("b", [root / "b"]), ("all", [root]), ("docs", []), ("game1", ["game1"])):
            turns.take(calls[name], touches)

        def free() -> list[str]:
            return [name for name, job in calls.items() if turns._is_free(job)]

        self.assertEqual(free(), ["a", "b", "docs", "game1"])
        for name, then in (("a", ["a again", "b", "docs", "game1"]), ("b", ["a again", "docs", "game1"]), ("a again", ["all", "docs", "game1"])):
            turns.leave(calls.pop(name))
            self.assertEqual(free(), then)

    def test_whoever_waits_can_be_cancelled(self) -> None:
        turns, first, second = Turns(), progress.Job(), progress.Job()
        turns.take(first, ["x"])
        turns.take(second, ["x"])
        threading.Timer(0.1, lambda: (second.cancel(), turns.look_again())).start()
        with self.assertRaises(progress.Cancelled):
            turns.wait(second)

    def test_a_program_ends_with_its_job(self) -> None:
        job, began = progress.Job(), time.monotonic()
        threading.Timer(0.3, job.cancel).start()
        with progress.doing(job), progress.Pool(2) as pool, self.assertRaises(progress.Cancelled):
            pool.submit(progress.run, [sys.executable, "-c", "import time; time.sleep(60)"], timeout=60).result()
        with progress.doing(job), self.assertRaises(progress.Cancelled):
            progress.run([sys.executable, "-c", ""], timeout=60)
        self.assertLess(time.monotonic() - began, 20)


@unittest.skipUnless(HAS_ENGINE, "no engine; run ./bouldercat setup")
class AtTheSameTime(unittest.TestCase):
    def setUp(self) -> None:
        place = tempfile.TemporaryDirectory()
        self.addCleanup(place.cleanup)
        self.root = Path(place.name).resolve()
        self.program = Program(self.root)
        self.addCleanup(self.program.close)
        for name in ("one", "two"):
            self.program.call(name, "new", folder=name, template="2d")
            self.assertTrue(self.program.answer(name)["ok"])
        self.program.kept.clear()

    def test_a_long_tool_tells_how_far_it_is_and_others_go_on(self) -> None:
        p = self.program
        change = {"scene": "res://main.tscn", "edit": [{"node": ".", "set": {"position": [1, 0]}}]}
        p.call(0, "check", project="two")  # The first time takes longest, because everything is imported.
        self.assertEqual(p.answer(0)["problems"], [])
        p.kept.clear()
        p.call(1, "fuzz", "my token", project="one", minutes=20)
        p.call(2, "scene", project="one", **change)
        p.call(3, "api", words="Node2D")
        p.call(4, "scene", project="two", **change)
        p.say("ping", 5)
        self.assertEqual(p.answer(1)["command"], "fuzz")
        answered = [m["id"] for m in p.kept if "id" in m]
        self.assertEqual(sorted(answered), [1, 3, 4, 5])  # 2 is for the same project, so it waited.
        self.assertEqual(p.answer(2)["problems"], [])
        news = [m["params"] for m in p.kept if m.get("method") == "notifications/progress"]
        self.assertGreater(len(news), 1)
        self.assertEqual({(n["progressToken"], n.get("total", 100)) for n in news}, {("my token", 100)})
        self.assertTrue(all(a["progress"] < b["progress"] for a, b in zip(news, news[1:])))
        self.assertIn("attempts", news[-1]["message"])
        last = max(n for n, m in enumerate(p.kept) if "method" in m)
        self.assertLess(last, next(n for n, m in enumerate(p.kept) if m.get("id") == 1))

    def test_cancelling(self) -> None:
        p = self.program
        p.call(1, "train", "t", project="one", axes="move_left:move_right", limit=60)
        p.call("2", "check", project="one")
        while (p.next() or {}).get("method") != "notifications/progress":
            pass
        p.kept.clear()
        p.say("notifications/cancelled", requestId="1")  # Another request: that has the number 1, not a text.
        p.say("notifications/cancelled", requestId=1, reason="enough")
        began = time.monotonic()
        self.assertEqual(p.answer("2")["command"], "check")
        self.assertLess(time.monotonic() - began, 30)
        self.assertNotIn(1, [m.get("id") for m in p.kept])
        if os.path.isdir("/proc/self"):
            time.sleep(0.5)
            self.assertEqual(games_in(self.root), [])

    def test_cancelling_a_step_ends_that_game(self) -> None:
        p = self.program
        for number, project in ((1, "one"), (2, "two")):
            p.call(number, "play_start", project=project)
        games = [p.answer(1)["data"]["session"], None]
        games[1] = next(m for m in p.kept if m.get("id") == 2)["result"]["structuredContent"]["data"]["session"] if any(m.get("id") == 2 for m in p.kept) else p.answer(2)["data"]["session"]
        p.call(3, "play_step", session=games[0], until={"never": 1}, frames=36000)
        p.say("notifications/cancelled", requestId=3)
        p.call(4, "play_step", session=games[1], frames=5)
        self.assertEqual(p.answer(4)["problems"], [])
        p.call(5, "play_step", session=games[0], frames=5)
        answer = p.answer(5)
        self.assertIn([problem["code"] for problem in answer["problems"]], ([], ["no_session"]))  # It may have been done already.
        self.assertNotIn(3, [m.get("id") for m in p.kept if answer["problems"]])

    def test_the_end_of_the_input_ends_everything(self) -> None:
        p = self.program
        p.call(1, "play_start", project="one")
        p.answer(1)
        p.call(2, "check", project="two")
        p.process.stdin.close()
        self.assertEqual(p.answer(2)["problems"], [])  # What was asked before still gets its answer.
        self.assertIsNone(p.next())
        self.assertEqual(p.process.wait(30), 0)
        if os.path.isdir("/proc/self"):
            self.assertEqual(games_in(self.root), [])


if __name__ == "__main__":
    unittest.main()
