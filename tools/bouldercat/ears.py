"""How a whole game sounds while it runs, in words and numbers. docs/playing.md says where the limits come from."""

from __future__ import annotations

import json
import math
import struct
import wave
from array import array
from pathlib import Path
from typing import Any

from . import hearing
from .project import FPS, output_folder
from .result import Result

MOVIE = "game.avi"
_BLOCK = 0.4  # Seconds, as in ITU-R BS.1770.
_BOTH = 3.0  # Decibel: what comes from two loudspeakers instead of one.
_NOBODY, _DROWNED, _NEVER = -60.0, 20.0, -200.0
_MUSIC = 5.0  # Seconds. What is longer goes on in the background.


def arguments(place: str) -> list[str]:
    """Godot then mixes the sound of each frame when it makes that frame, so it is the same every time and needs no sound card."""
    return ["--write-movie", str(Path(place) / MOVIE)]


def _movie(path: Path) -> tuple[list[float], list[float], int]:
    """The sound in an AVI file that Godot wrote, left and right."""
    data = path.read_bytes()
    form = data.index(b"strf", data.index(b"auds")) + 8
    channels, rate, bits = struct.unpack_from("<2xHI6xH", data, form)
    at, parts = data.index(b"movi", form) + 4, []
    while at + 8 <= len(data) and data[at:at + 4] in (b"00db", b"01wb"):
        size = int.from_bytes(data[at + 4:at + 8], "little")
        if data[at:at + 4] == b"01wb":
            parts.append(data[at + 8:at + 8 + size])
        at += 8 + size + size % 2
    values = array("h" if bits == 16 else "i")
    values.frombytes(b"".join(parts))
    most = float(1 << (bits - 1))
    return *([(v + 0.5) / most if v else 0.0 for v in values[side::channels]] for side in (0, 1)), rate


def _loudness(left: list[float], right: list[float], rate: int) -> float:
    """In LUFS, of one piece."""
    power = sum(10 ** (hearing.loudness(side, rate) / 10) for side in (left, right) if any(side))
    return max(10 * math.log10(power), -80.0) if power else -80.0


def _together(blocks: list[float]) -> float:
    """The loudness of the whole. Silence doesn't count, and neither does what is much quieter than the rest (BS.1770)."""
    for gate in (lambda _: -70.0, lambda mean: mean - 10.0):
        blocks = [b for b in blocks if b > gate(_mean(blocks))]
    return _mean(blocks)


def _mean(blocks: list[float]) -> float:
    return 10 * math.log10(sum(10 ** (b / 10) for b in blocks) / len(blocks)) if blocks else -80.0


def listen(result: Result, project: Path, place: str) -> None:
    """Puts together what ears.gd wrote down and what came out of the loudspeaker."""
    log = Path(place, "heard.json")
    if not log.is_file() or not Path(place, MOVIE).is_file():
        return  # The engine stopped early, and that is a problem already.
    heard = json.loads(log.read_text(encoding="utf-8"))
    left, right, rate = _movie(Path(place, MOVIE))
    louder, begin = 10 ** (-heard["quieter"] / 20), heard["first"] * rate // FPS
    left, right = ([v * louder for v in side[begin:]] for side in (left, right))
    if not left:
        return
    size = int(_BLOCK * rate)
    blocks = [_loudness(left[i:i + size], right[i:i + size], rate) for i in range(0, len(left), size)]
    peak = max(max(map(abs, side)) for side in (left, right))
    target = output_folder(project) / "sound.wav"
    _write(target, left, right, rate)
    streams = [_Stream(about, Path(place, f"{i}.raw"), int(heard["rate"])) for i, about in enumerate(heard["streams"])]
    sounds = [_Sound(streams, *entry) for entry in heard["sounds"]]
    whole = [max(blocks[int(s / _BLOCK):int((s + 1) / _BLOCK)] or [-80.0]) for s in range(math.ceil(len(left) / rate))]
    result.data["sound"] = {
        "file": str(target), "seconds": round(len(left) / rate, 2), "loudness": round(_together(blocks), 1), "peak_db": round(20 * math.log10(max(peak, 1e-4)), 1),
        "course": "".join(str(min(max(int((level + 50) / 4), 0), 9)) for level in whole), "heard": [s.told([e for e in sounds if e.stream is s]) for s in streams][:40],
    }
    if max(blocks) < _NOBODY:
        why = ("no sound began to play", "Give the game sounds, and play() them.") if not sounds else (f"{len(sounds)} sounds began", "Look at volume_db of the players, at the volume and mute of their bus, and how far they are from the camera.")
        result.problem("sound_nothing", f"There is nothing to hear in the whole run: {why[0]}.", severity="warning", hint=why[1])
        return
    _too_loud(result, left, right, rate, sounds)
    for stream in streams:
        _one(result, stream, [e for e in sounds if e.stream is stream], left, right, rate)


class _Stream:
    def __init__(self, about: dict[str, Any], raw: Path, rate: int):
        self.file, self.name, self.loop, self.rate = about["file"], about["file"] or about["name"], about["loop"], rate
        self.samples: list[float] = []
        if raw.is_file():
            values = array("f")
            values.frombytes(raw.read_bytes())
            self.samples = [(a + b) / 2 for a, b in zip(values[::2], values[1::2])]
        self.goes_on: list[float] = []
        if self.loop:
            self.samples, self.goes_on = self.samples[:-8], self.samples[-8:]
        self.seconds = about["seconds"] or len(self.samples) / rate
        self.about = hearing.describe(self.samples, rate, self.loop) if self.samples else {}
        self.level = self.about.get("loudness", -80.0) + _BOTH

    def told(self, sounds: list[_Sound]) -> dict[str, Any]:
        """What the answer says about it, with every time that it began."""
        name = {"file": self.name} if self.name else {"node": sounds[0].node}
        times = {"times": len(sounds), "at": [round(e.start, 2) for e in sounds[:8]]}
        return {**name, **times, **({"seconds": round(self.seconds, 2), "sounds": self.about["sounds"]} if self.about else {}), "loudness": round(max(e.level for e in sounds), 1)}


class _Sound:
    """One time that a stream was played."""

    def __init__(self, streams: list[_Stream], node: str, stream: int, start: int, end: int | None, why: str, place: float, gain: float, pitch: float):
        self.stream, self.node, self.why, self.place = streams[stream], node, why, place
        self.start = max(start, 0) / FPS
        self.end = math.inf if end is None else end / FPS
        self.level, self.never = max(self.stream.level + gain, -80.0), gain <= _NEVER

    @property
    def name(self) -> str:
        return f"{self.stream.name} ({self.node})" if self.stream.name else self.node


def _write(target: Path, left: list[float], right: list[float], rate: int) -> None:
    values = array("h", bytes(4 * len(left)))
    for side, samples in enumerate((left, right)):
        values[side::2] = array("h", [int(max(-1.0, min(1.0, v)) * 32767) for v in samples])
    with wave.open(str(target), "wb") as file:
        file.setnchannels(2)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(values.tobytes())


def _too_loud(result: Result, left: list[float], right: list[float], rate: int, sounds: list[_Sound]) -> None:
    """More than a loudspeaker can play: the tops of the waves are cut off."""
    moments: list[list[float]] = []  # Second, how much, and how many samples.
    for i, value in enumerate(max(abs(a), abs(b)) for a, b in zip(left, right)):
        if value > 1.0:
            if not moments or i / rate - moments[-1][3] > 0.5:
                moments.append([i / rate, value, 0, 0.0])
            last = moments[-1]
            last[1:] = [max(last[1], value), last[2] + 1, i / rate]
    moments = [m for m in moments if m[2] > 8]
    if not moments:
        return
    second, most, *_ = max(moments, key=lambda m: m[1])
    much = 20 * math.log10(most)
    those = sorted((e for e in sounds if e.start <= second + 0.05 and e.end >= second - 0.05 and e.level > _NOBODY), key=lambda e: -e.level)
    names = ", ".join(dict.fromkeys(e.name for e in those[:3]))
    times = f" That happens {len(moments)} times." if len(moments) > 1 else ""
    result.problem("sound_too_loud", f"At {second:.1f} s everything together is {much:.1f} dB louder than a loudspeaker can play, so it sounds torn. The loudest then: {names or 'unknown'}.{times}", severity="warning", hint=f"Make the bus Master or these players {math.ceil(much + 1)} dB quieter, or give Master an AudioEffectHardLimiter.")


def _one(result: Result, stream: _Stream, sounds: list[_Sound], left: list[float], right: list[float], rate: int) -> None:
    def problem(code: str, message: str, hint: str) -> None:
        result.problem(code, message, severity="warning", file=stream.file, hint=hint)

    name = sounds[0].name
    if stream.about.get("sounds") == "silence":
        problem("sound_silent", f"{name}: there is nothing to hear in it.", "Make it again, or leave it out.")
        return
    if stream.samples:
        whole = stream.seconds * stream.rate <= len(stream.samples) + stream.rate / 10
        for code, message, hint in hearing.doubts(stream.samples, stream.rate, stream.about, stream.goes_on):
            if whole or code not in ("sound_cut_off", "sound_seam"):  # Of a long one only the beginning was looked at.
                problem(code, f"{name}: {message[0].lower()}{message[1:]}", hint)
        # A loop often waits without a sound until the game makes it louder.
        lasts = stream.loop or stream.seconds >= _MUSIC
        if all(e.never if lasts else e.level < _NOBODY for e in sounds):
            problem("sound_unheard", f"{name} began {_times(sounds)}, but it is too quiet for anybody to hear.", "Look at volume_db, at the volume and mute of its bus, and how far it is from the camera.")
            return
        if not lasts:
            covered = [mix - e.level for e in sounds if (mix := _around(e, left, right, rate)) is not None]
            if covered and min(covered) > _DROWNED:
                problem("sound_drowned", f"{name} can't be heard, because everything together is {min(covered):.0f} dB louder at that moment.", "Make it louder, or the music and the rest quieter.")
    for why, reason, hint in (
        ("gone", "its node was removed", "Play it from a node that stays, or remove the node only when the player sends 'finished'."),
        ("again", "the same player began again", "Set max_polyphony of the player to 4 or so. If it begins in every frame: call play() only when 'playing' is false."),
    ):
        cut = [e for e in sounds if e.why == why and _is_missed(stream, e.place)]
        if cut:
            problem("sound_stopped", f"{name} was cut off {_times(cut)}, after {min(max(e.place, 0.0) for e in cut):.2f} of its {stream.seconds:.2f} seconds, because {reason}.", hint)
    if stream.seconds >= _MUSIC:
        loud = sorted((e for e in sounds if e.level > _NOBODY), key=lambda e: e.start)
        twice = next((b for a, b in zip(loud, loud[1:]) if b.start < min(a.end, math.inf if stream.loop else a.start + stream.seconds)), None)
        if twice:
            problem("sound_double", f"{name} begins at {twice.start:.1f} s while it is still playing.", "Is there a second player, or was the scene with the music loaded twice? Let one autoload play the music.")


def _times(sounds: list[_Sound]) -> str:
    return "once" if len(sounds) == 1 else f"{len(sounds)} times"


def _around(sound: _Sound, left: list[float], right: list[float], rate: int) -> float | None:
    """How loud everything is while a sound begins."""
    start = int(sound.start * rate)
    end = start + int(min(_BLOCK, sound.stream.seconds) * rate)
    return _loudness(left[start:end], right[start:end], rate) if start < end <= len(left) else None


def _is_missed(stream: _Stream, place: float) -> bool:
    """Whether there was still something to hear after this place."""
    start = int(max(place, 0.0) * stream.rate)
    rest = stream.samples[start:start + int(_BLOCK * stream.rate)]
    return len(rest) > stream.rate / 20 and hearing.loudness(rest, stream.rate) + _BOTH > stream.level - _DROWNED
