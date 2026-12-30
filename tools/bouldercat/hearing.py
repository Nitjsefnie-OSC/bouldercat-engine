"""Tells in words and numbers how a sound sounds, for who can't hear it."""

from __future__ import annotations

import cmath
import math
import subprocess
from array import array
from functools import lru_cache
from pathlib import Path
from typing import Any

from . import engine
from .result import REPO, Result, Stop, TemporaryFolder

KINDS = (".wav", ".ogg", ".mp3")
_SIZE = 2048
_TURNS = [cmath.exp(-2j * math.pi * i / _SIZE) for i in range(_SIZE // 2)]
_WINDOW = [0.5 - 0.5 * math.cos(2 * math.pi * i / _SIZE) for i in range(_SIZE)]
_NAMES = ("C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B")
_LATE, _QUIET = 0.04, -60.0


def _spectrum(values: list[complex]) -> list[complex]:
    size = len(values)
    if size == 1:
        return values
    even, odd, skip = _spectrum(values[::2]), _spectrum(values[1::2]), _SIZE // size
    turned = [_TURNS[i * skip] * value for i, value in enumerate(odd)]
    return [a + b for a, b in zip(even, turned)] + [a - b for a, b in zip(even, turned)]


def _moment(samples: list[float], middle: int, rate: int) -> tuple[float, float, float]:
    """The pitch at a moment, how clear that pitch is, and where the middle of the spectrum lies."""
    start = max(0, min(middle - _SIZE // 2, len(samples) - _SIZE))
    piece = samples[start:start + _SIZE]
    piece += [0.0] * (_SIZE - len(piece))
    power = [abs(v) ** 2 for v in _spectrum([complex(v * w) for v, w in zip(piece, _WINDOW)])]
    half = [p * w for p, w in zip(power[1:_SIZE // 2], _heard(rate))]
    total = sum(half)
    if total < 1e-9:
        return 0.0, 0.0, 0.0
    center = math.exp(sum(p * math.log((i + 1) * rate / _SIZE) for i, p in enumerate(half)) / total)
    # How much the sound is like itself a little later. The first place where that is highest gives the pitch.
    alike = [v.real for v in _spectrum([complex(p) for p in power])[:_SIZE // 2]]
    alike = [a / alike[0] / max(w, 0.05) for a, w in zip(alike, _WINDOW_ALIKE)]
    least, most = max(rate // 5000, 2), min(rate // 45, _SIZE // 2 - 2)
    dip = next((i for i in range(1, most) if alike[i] < 0.3), None)
    if dip is None:
        return 0.0, 0.0, center
    peaks = [i for i in range(max(dip, least), most) if alike[i - 1] <= alike[i] > alike[i + 1]]
    best = max((alike[i] for i in peaks), default=0.0)
    if best < 0.3:
        return 0.0, best, center
    at = next(i for i in peaks if alike[i] > best * 0.9)
    before, here, after = alike[at - 1:at + 2]
    bend = before - 2 * here + after
    return rate / (at + ((before - after) / (2 * bend) if bend else 0.0)), min(best, 1.0), center


_WINDOW_ALIKE = _spectrum([complex(abs(v) ** 2) for v in _spectrum([complex(w) for w in _WINDOW])])[:_SIZE // 2]
_WINDOW_ALIKE = [v.real / _WINDOW_ALIKE[0].real for v in _WINDOW_ALIKE]


@lru_cache
def _heard(rate: int) -> list[float]:
    """How well an ear hears each part of the spectrum: the A curve of IEC 61672."""
    found = []
    for i in range(1, _SIZE // 2):
        f = (i * rate / _SIZE) ** 2
        found.append((12194 ** 2 * f * f / ((f + 20.6 ** 2) * math.sqrt((f + 107.7 ** 2) * (f + 737.9 ** 2)) * (f + 12194 ** 2))) ** 2)
    return found


def loudness(samples: list[float], rate: int) -> float:
    """In LUFS, as radio and games measure it (ITU-R BS.1770), with both channels in one. The loudest 0.4 seconds count."""
    k = math.tan(math.pi * 1681.974 / rate)
    high = 10 ** (3.99984 / 20)
    band = high ** 0.49967
    down = 1 + k / 0.7071752 + k * k
    shelf = ((high + band * k / 0.7071752 + k * k) / down, 2 * (k * k - high) / down, (high - band * k / 0.7071752 + k * k) / down, 2 * (k * k - 1) / down, (1 - k / 0.7071752 + k * k) / down)
    k = math.tan(math.pi * 38.13547 / rate)
    down = 1 + k / 0.5003270 + k * k
    values = samples
    for b0, b1, b2, a1, a2 in (shelf, (1.0, -2.0, 1.0, 2 * (k * k - 1) / down, (1 - k / 0.5003270 + k * k) / down)):
        out, x1, x2, y1, y2 = [], 0.0, 0.0, 0.0, 0.0
        for x in values:
            y = b0 * x + b1 * x1 + b2 * x2 - a1 * y1 - a2 * y2
            x2, x1, y2, y1 = x1, x, y1, y
            out.append(y)
        values = out
    size, best = max(1, int(0.4 * rate)), 0.0
    for start in range(0, max(1, len(values) - size + 1), size // 4 or 1):
        piece = values[start:start + size]
        best = max(best, sum(v * v for v in piece) / max(len(piece), 1))
    return -0.691 + 10 * math.log10(max(best, 1e-12))


def _db(value: float) -> float:
    return 20 * math.log10(max(value, 1e-6))


def note(hz: float) -> str:
    number = round(69 + 12 * math.log2(hz / 440))
    return f"{_NAMES[number % 12]}{number // 12 - 1}"


def describe(samples: list[float], rate: int, loop: bool = False) -> dict[str, Any]:
    peak = max(map(abs, samples), default=0.0)
    seconds = len(samples) / rate
    if peak < 10 ** (_QUIET / 20):
        return {"seconds": round(seconds, 2), "sounds": "silence", "peak_db": round(_db(peak), 1), "loop": loop}
    first = next(i for i, v in enumerate(samples) if abs(v) > peak * 0.004) / rate
    parts = 16
    size = max(len(samples) / parts, 1.0)
    course = [math.sqrt(sum(v * v for v in piece) / len(piece)) if (piece := samples[int(i * size):max(int((i + 1) * size), int(i * size) + 1)]) else 0.0 for i in range(parts)]
    top = max(course) or 1.0
    moments = []
    for i in range(12):
        middle = int((i + 0.5) * len(samples) / 12)
        strong = course[min(int((i + 0.5) / 12 * parts), parts - 1)] / top
        if strong > 0.05:
            moments.append((middle / rate, strong, *_moment(samples, middle, rate)))
    weight = sum(m[1] for m in moments) or 1.0
    clear = sum(m[1] * m[3] for m in moments) / weight
    center = math.exp(sum(m[1] * math.log(max(m[4], 20.0)) for m in moments) / weight) if moments else 0.0
    tones = [m for m in moments if m[3] > 0.6]

    words = []
    if loop:
        words.append("goes round")
    top_at = course.index(max(course)) / parts
    if not loop:
        words.append("stays as loud until it stops" if min(course[1:-1]) > top * 0.8 else "begins at once and fades" if top_at < 0.2 and course[-1] < top * 0.35 else "swells and fades" if course[-1] < top * 0.35 else "grows" if top_at > 0.6 else "stays as loud until it stops")
    if clear > 0.6 and tones:
        low, high, last = min(m[2] for m in tones), max(m[2] for m in tones), tones[-1][2]
        begin = tones[0][2]
        way = "" if loop or seconds > 5 else "rises" if last > begin * 1.1 and last > high * 0.9 else "falls" if last < begin * 0.9 and last < low * 1.1 else ""
        words.append(f"a tone that {way} from {begin:.0f} Hz ({note(begin)}) to {last:.0f} Hz ({note(last)})" if way else f"a tone of about {begin:.0f} Hz ({note(begin)})" if high < low * 1.1 else f"tones between {low:.0f} Hz ({note(low)}) and {high:.0f} Hz ({note(high)})")
    else:
        words.append("noise, or too low to have a pitch" if clear < 0.35 and center < 300 else "noise without a pitch" if clear < 0.35 else "partly noise, partly a tone")
    words.append("very dark" if center < 250 else "dark" if center < 700 else "neither dark nor bright" if center < 1800 else "bright" if center < 5000 else "very bright")
    return {
        "seconds": round(seconds, 2), "sounds": ", ".join(words), "loudness": round(loudness(samples, rate), 1), "peak_db": round(_db(peak), 1),
        "course": "".join(str(min(int(v / top * 10), 9)) for v in course), "pitches": " ".join(f"{m[2]:.0f}" if m[3] > 0.6 else "-" for m in moments), "loop": loop, "starts_after": round(first, 3),
    }


def doubts(samples: list[float], rate: int, about: dict[str, Any], goes_on: list[float] | None = None) -> list[tuple[str, str, str]]:
    """What is probably wrong: a code, what it is, and what to do. `goes_on` is what comes after the end of a loop."""
    if about["sounds"] == "silence":
        return [("sound_silent", "There is nothing to hear in it.", "Make it again, or leave it out.")]
    found, peak = [], max(map(abs, samples))
    if about["starts_after"] > _LATE and not about["loop"]:
        found.append(("sound_late", f"It is silent for the first {about['starts_after']:.2f} seconds, so it comes too late.", "Cut the beginning off: set edit/trim=true in its .import file."))
    row = most = 0
    for value in samples:
        row = row + 1 if abs(value) >= peak * 0.9999 else 0
        most = max(most, row)
    if peak > 0.97 and most > 8:
        found.append(("sound_clipped", "The tops of its waves are cut off, which sounds torn.", "Make it again with less loudness."))
    end = max(map(abs, samples[-max(int(rate * 0.001), 1):]))
    if not about["loop"] and end > peak * 0.3:  # A fade of 5 milliseconds is at 0.2 then.
        found.append(("sound_cut_off", "It stops in the middle of a wave, which gives a tick.", "Let it fade in the last 5 milliseconds, or make it a loop."))
    if about["loop"]:
        steps = sorted(abs(a - b) for a, b in zip(samples[-2000:], samples[-1999:]))
        around = samples[-8:] + (goes_on or samples)[:8]
        jump = max(abs(a - b) for a, b in zip(around, around[1:]))
        if jump > 0.05 * peak and jump > 4 * steps[int(len(steps) * 0.98)]:
            found.append(("sound_seam", "Its end doesn't fit its beginning, which gives a tick every time it goes round.", "Let a piece of the end fade over the beginning."))
    return found


def through_engine(result: Result, path: str, project: Path, files: list[str], timeout: float) -> dict[str, tuple[list[float], int, bool, list[float]]]:
    """Plays files of a project without a loudspeaker. Returns the samples, how many there are in a second, whether it is a loop,
    and what comes after the end of a loop."""
    found = {}
    with TemporaryFolder() as place:
        for start in range(0, len(files), 50):
            part = files[start:start + 50]
            try:
                engine.work([path, "--headless", "--audio-driver", "Dummy", "--path", str(project), "--script", str(REPO / "runtime" / "hear.gd"), "--", place, *part], timeout)
            except subprocess.TimeoutExpired:
                raise Stop("timeout", f"Listening took longer than {timeout:.0f} seconds.", "Pass --timeout.", 1) from None
            for number, file in enumerate(part, 1):
                raw = Path(place) / f"{number}.raw"
                if raw.is_file():
                    data = raw.read_bytes()
                    raw.unlink()
                    values = array("f")
                    values.frombytes(data[8:])
                    samples, more = values.tolist(), 8 if data[4] == 1 else 0
                    found[file] = (samples[:len(samples) - more], int.from_bytes(data[:4], "little"), bool(more), samples[len(samples) - more:])
    return found
