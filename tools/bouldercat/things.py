"""Things that `sprite` can draw: what lies in a game to pick up, to break, to open and to look at. Lengths as in sprites.py."""

from __future__ import annotations

import math
import random
from typing import Any, Callable

from .pixels import Figure, Point, add, between, color, turned
from .sprites import TAU, _along, _wave

Draw = Callable[[Figure, float, random.Random], None]


def _coin(f: Figure, t: float, _: random.Random) -> None:
    f.ball("main", (0.0, 7.0, 0.0), (6.0, 6.0, 1.3), "coin", y=t * TAU / 2)
    f.ball("inner", turned((0.0, 7.0, 0.35), y=t * TAU / 2), (3.6, 3.6, 1.25), "coin", y=t * TAU / 2)
    f.ball("inner", turned((0.0, 7.0, -0.35), y=t * TAU / 2), (3.6, 3.6, 1.25), "coin", y=t * TAU / 2)


def _gem(f: Figure, t: float, _: random.Random) -> None:
    turn, up = t * TAU / 6, 7.0 + 0.9 * _wave(t)
    ring = [turned((5.4, up + 1.6, 0.0), y=turn + i / 6 * TAU) for i in range(6)]
    top = [turned((3.0, up + 4.6, 0.0), y=turn + (i + 0.5) / 6 * TAU) for i in range(6)]
    for i in range(6):
        j = (i + 1) % 6
        f.flat("main", (ring[i], ring[j], (0.0, up - 5.6, 0.0)), "gem")
        f.flat("main", (ring[i], ring[j], top[i]), "gem")
        f.flat("main", (top[i], ring[j], top[j]), "gem")
    f.flat("main", top, "gem")


def _heart(f: Figure, t: float, _: random.Random) -> None:
    size = 1.0 + 0.1 * max(0.0, _wave(t))
    for side in (-1, 1):
        f.ball("main", (side * 2.8 * size, 6.6 + 2.6 * size, 0.0), (3.5 * size, 3.4 * size, 2.6), "heart")
        f.limb("main", (side * 2.7 * size, 6.6 + 1.7 * size, 0.0), (0.0, 6.6 - 4.6 * size, 0.0), 3.3 * size, 0.7, "heart")
    f.dot(color("#fff4f4"), (-3.4 * size, 6.6 + 4.0 * size, 3.0), (0.0, 0.0, 1.0), 2, 1)


def _star(f: Figure, t: float, _: random.Random) -> None:
    points = []
    for i in range(10):
        far, angle = (6.8 if i % 2 == 0 else 3.1), i / 10 * TAU
        points.append((math.sin(angle) * far, 7.4 + math.cos(angle) * far))
    turn = 0.55 * _wave(t)
    for i, (x, y) in enumerate(points):
        a, b = points[(i + 1) % 10]
        for z in (1.6, -1.6):
            f.flat("main", [turned(p, y=turn) for p in ((x, y, 0.0), (a, b, 0.0), (0.0, 7.4, z))], "star")


def _key(f: Figure, t: float, _: random.Random) -> None:
    turn, up = t * TAU / 2, 0.8 * _wave(t)

    def at(x: float, y: float) -> Point:
        return turned((x, y + up, 0.0), y=turn)

    for i in range(10):
        a, b = i / 10 * TAU, (i + 1) / 10 * TAU
        f.limb("main", at(math.cos(a) * 2.7, 10.6 + math.sin(a) * 2.7), at(math.cos(b) * 2.7, 10.6 + math.sin(b) * 2.7), 1.05, group="key")
    f.limb("main", at(0.0, 7.8), at(0.0, 1.4), 1.0, group="key")
    f.limb("main", at(0.0, 1.6), at(2.9, 1.6), 0.9, group="key")
    f.limb("main", at(0.0, 4.2), at(2.3, 4.2), 0.9, group="key")


def _potion(f: Figure, t: float, _: random.Random) -> None:
    f.ball("glass", (0.0, 5.4, 0.0), (5.6, 5.2, 5.0), "glass", floor=True)
    f.ball("main", (0.0, 4.7, 0.4), (4.9, 4.2 + 0.25 * _wave(t), 5.0), "glass", floor=True)
    f.limb("glass", (0.0, 9.6, 0.0), (0.0, 12.2, 0.0), 1.9, group="glass")
    f.limb("wood", (0.0, 12.8, 0.0), (0.0, 14.0, 0.0), 1.9, 1.7, "cork")
    for i in range(3):
        rise = (t + i / 3) % 1.0
        f.dot(color("#ffffff"), ((-1.8, 1.6, 0.2)[i], 2.6 + rise * 5.0, 5.4), (0.0, 0.0, 1.0))


def _food(f: Figure, t: float, _: random.Random) -> None:
    up = 0.7 * _wave(t)
    for x in (-1.6, 1.6):
        f.ball("main", (x, 5.6 + up, 0.0), (4.0, 4.8, 4.0), "apple")
    f.limb("wood", (0.0, 9.4 + up, 0.0), (0.7, 12.4 + up, 0.0), 0.7, 0.6, "stem")
    f.limb("leaf", (0.8, 11.0 + up, 0.0), (4.0, 12.4 + up, 0.4), 1.3, 0.4, "leaf")


def _bomb(f: Figure, t: float, _: random.Random) -> None:
    f.ball("main", (0.0, 5.8, 0.0), 6.0, "bomb")
    f.limb("main", (2.2, 10.4, 0.0), (3.2, 12.2, 0.0), 1.7, group="bomb")
    f.limb("rope", (3.2, 12.4, 0.0), (5.4, 14.8, 0.0), 0.7, group="rope")
    big = 1.0 + 0.5 * _wave(2 * t)
    f.ball("fire", (5.8, 15.4, 0.4), 1.5 * big + 0.5, "spark")
    f.ball("inner", (5.8, 15.4, 1.6), 0.9 * big + 0.3, "spark")


def _chest(f: Figure, t: float, _: random.Random) -> None:
    f.box("main", (0.0, 3.8, 0.0), (15.0, 7.6, 10.0), "chest")
    for x in (-6.2, 6.2):
        f.box("trim", (x, 3.8, 0.0), (2.0, 7.9, 10.6), "chest")
    angle = -1.9 * t
    hinge: Point = (0.0, 7.6, -5.0)

    def at(p: Point) -> Point:
        return turned(add(hinge, p), x=angle, around=hinge)

    lid = Figure()
    for material, left, right, more in (("main", -7.5, 7.5, 0.0), ("trim", -7.2, -5.2, 0.35), ("trim", 5.2, 7.2, 0.35)):
        arc = [(5.0 - math.cos(i / 6 * math.pi) * (5.0 + more), math.sin(i / 6 * math.pi) * (4.4 + more)) for i in range(7)]
        for (z, y), (z2, y2) in zip(arc, arc[1:]):
            lid.flat(material, (at((left, y, z)), at((right, y, z)), at((right, y2, z2)), at((left, y2, z2))), "lid")
        for x in (left, right):
            lid.flat(material, [at((x, y, z)) for z, y in arc], "lid")
    f.parts += lid.parts
    if t < 0.15:
        f.box("trim", (0.0, 7.0, 5.4), (2.6, 3.4, 1.0), "lock")
    else:
        for i in range(7):
            f.ball("gold", (-4.8 + i * 1.6, 7.0 + (i % 3) * 0.8, 0.6 + (i % 2) * 1.8), (1.7, 1.4, 1.7), f"gold {i}")
    if 0.2 < t:
        for i, (x, y) in enumerate(((-4.0, 13.0), (0.5, 16.0), (4.6, 12.4))):
            f.limb("glow", (x, y + 3.0 * t - 1.2, 0.0), (x, y + 3.0 * t + 1.2, 0.0), 0.5, group=f"shine {i}")
            f.limb("glow", (x - 1.2, y + 3.0 * t, 0.0), (x + 1.2, y + 3.0 * t, 0.0), 0.5, group=f"shine {i}")


def _crate(f: Figure, _: float, chance: random.Random) -> None:
    f.box("main", (0.0, 7.0, 0.0), (13.0, 13.0, 13.0), "crate")
    for a in (-1, 1):
        for b in (-1, 1):
            f.box("trim", (a * 6.0, 7.0, b * 6.0), (2.4, 14.0, 2.4), "frame")
            f.box("trim", (0.0, 7.0 + a * 6.0, b * 6.0), (14.0, 2.4, 2.4), "frame")
            f.box("trim", (a * 6.0, 7.0 + b * 6.0, 0.0), (2.4, 2.4, 14.0), "frame")
    way = chance.choice((-1, 1))
    f.limb("trim", (-4.6 * way, 2.4, 6.4), (4.6 * way, 11.6, 6.4), 1.0, group="plank")
    f.limb("trim", (6.4, 2.4, -4.6 * way), (6.4, 11.6, 4.6 * way), 1.0, group="plank")


def _barrel(f: Figure, _: float, __: random.Random) -> None:
    levels = [(0.0, 5.2), (3.0, 6.2), (7.0, 6.7), (11.0, 6.2), (14.0, 5.2)]
    for (y, r), (y2, r2) in zip(levels, levels[1:]):
        for i in range(12):
            a, b = i / 12 * TAU, (i + 1) / 12 * TAU
            f.flat("main", ((math.cos(a) * r, y, math.sin(a) * r), (math.cos(b) * r, y, math.sin(b) * r), (math.cos(b) * r2, y2, math.sin(b) * r2), (math.cos(a) * r2, y2, math.sin(a) * r2)), "barrel" if i % 2 else "stave")
    for y, r in ((3.0, 6.5), (11.0, 6.5)):
        for i in range(12):
            a, b = i / 12 * TAU, (i + 1) / 12 * TAU
            f.flat("trim", ((math.cos(a) * r, y - 0.8, math.sin(a) * r), (math.cos(b) * r, y - 0.8, math.sin(b) * r), (math.cos(b) * r, y + 0.8, math.sin(b) * r), (math.cos(a) * r, y + 0.8, math.sin(a) * r)), "hoop")
    f.flat("inner", [(math.cos(i / 12 * TAU) * 5.2, 14.0, math.sin(i / 12 * TAU) * 5.2) for i in range(12)], "top")


def _flame(f: Figure, t: float, at: Point, size: float) -> None:
    for i in range(5):
        rise = (t + i / 5) % 1.0
        r = size * (1.0 - rise) ** 0.7 * (1.0 if i % 2 else 0.85)
        x = math.sin(TAU * (t + i * 0.37)) * size * 0.35 * rise
        f.ball("fire", add(at, (x, size * 0.4 + rise * size * 2.4, 0.0)), (max(r, 0.4), max(r * 1.25, 0.5), max(r, 0.4)), "flame")
        if rise < 0.6:
            f.ball("inner", add(at, (x * 0.6, size * 0.3 + rise * size * 1.5, size * 0.75)), (max(r * 0.6, 0.4), max(r * 0.75, 0.4), max(r * 0.5, 0.4)), "flame")


def _torch(f: Figure, t: float, _: random.Random) -> None:
    f.limb("wood", (0.0, 1.0, 0.0), (0.0, 10.0, 0.0), 1.0, 1.4, "stick")
    f.limb("trim", (0.0, 9.6, 0.0), (0.0, 11.0, 0.0), 1.9, 2.2, "cup")
    _flame(f, t, (0.0, 11.6, 0.0), 3.0)


def _fire(f: Figure, t: float, _: random.Random) -> None:
    for i in range(5):
        a = i / 5 * TAU + 0.3
        f.limb("wood", (math.cos(a) * 6.4, 1.2, math.sin(a) * 5.0), (math.cos(a) * -1.6, 3.6, math.sin(a) * -1.2), 1.3, 1.1, f"log {i}")
    _flame(f, t, (0.0, 3.4, 0.0), 4.4)


def _flag(f: Figure, t: float, _: random.Random) -> None:
    f.limb("wood", (0.0, 0.6, 0.0), (0.0, 26.0, 0.0), 0.8, group="pole")
    f.ball("trim", (0.0, 26.6, 0.0), 1.4, "knob")
    steps = 8

    def at(i: int, y: float) -> Point:
        x = 1.0 + i * 1.7
        return x, y + 0.8 * _wave(-t, i / 7) * i / steps, 1.6 * _wave(-t, i / 6) * i / steps

    for i in range(steps):
        cut = 1.8 * max(0, i - steps + 3) / 3
        f.flat("main", (at(i, 24.8), at(i + 1, 24.8 - cut * 0.4), at(i + 1, 16.4 + cut * 0.4), at(i, 16.4)), "cloth")


def _tree(f: Figure, _: float, chance: random.Random) -> None:
    lean = chance.uniform(-1.4, 1.4)
    f.limb("wood", (0.0, 0.8, 0.0), (lean * 0.6, 11.0, 0.0), 2.2, 1.5, "trunk")
    for side in (-1, 1):
        f.limb("wood", (0.0, 1.0, 0.0), (side * 3.0, 0.4, 0.8), 1.4, 0.5, "trunk")
        f.limb("wood", (lean * 0.5, 8.0, 0.0), (side * 4.4, 14.0, 0.6), 1.0, 0.7, "trunk")
    middle: Point = (lean, 18.6, 0.0)
    f.ball("main", middle, (7.4, 6.2, 6.4), "leaves")
    for i in range(9):
        a = i / 9 * TAU + chance.uniform(-0.2, 0.2)
        r = chance.uniform(3.2, 4.4)
        f.ball("main", add(middle, (math.cos(a) * 6.0, math.sin(a) * 4.6, chance.uniform(0.0, 3.4))), (r, r * 0.88, r), f"leaves {i % 4}")
    f.ball("main", add(middle, (-1.6, 1.6, 4.4)), (4.0, 3.4, 3.4), "leaves 9")


def _pine(f: Figure, _: float, chance: random.Random) -> None:
    f.limb("wood", (0.0, 0.8, 0.0), (0.0, 7.0, 0.0), 1.8, 1.5, "trunk")
    y, r = 5.6, chance.uniform(7.4, 8.6)
    for i in range(4):
        high = 8.8 - i * 0.6
        points = 9
        for k in range(points):
            a, b = k / points * TAU + i * 0.4, (k + 1) / points * TAU + i * 0.4
            droop = 0.9 if k % 2 else 0.0
            f.flat("main", ((math.cos(a) * r, y - droop, math.sin(a) * r), (math.cos(b) * r, y - 0.9 + droop, math.sin(b) * r), (0.0, y + high, 0.0)), f"branch {i}")
        y, r = y + 5.0, r * 0.78


def _bush(f: Figure, _: float, chance: random.Random) -> None:
    for i in range(7):
        a = i / 7 * TAU
        r = chance.uniform(3.2, 4.4)
        f.ball("main", (math.cos(a) * 5.0, 3.0 + chance.uniform(0.0, 2.4) + (2.0 if i % 2 else 0.0), math.sin(a) * 3.0), (r, r * 0.9, r), f"leaf {i % 4}", floor=True)
    f.ball("main", (0.0, 6.2, 0.0), (5.0, 4.0, 4.6), "leaf 5", floor=True)
    for _i in range(5):
        x, y = chance.uniform(-6.0, 6.0), chance.uniform(2.0, 7.0)
        f.ball("trim", (x, y, 5.6), 0.9, "berry")


def _rock(f: Figure, _: float, chance: random.Random) -> None:
    rings, corners = [(0.0, 1.0), (4.6, 1.02), (8.8, 0.62)], 6
    size = [[chance.uniform(0.78, 1.16) for _i in range(corners)] for _j in rings]
    high = chance.uniform(0.85, 1.2)
    points = [[(math.cos(i / corners * TAU + j * 0.4) * 7.0 * r * size[j][i], y * high, math.sin(i / corners * TAU + j * 0.4) * 5.6 * r * size[j][i]) for i in range(corners)] for j, (y, r) in enumerate(rings)]
    for low, up in zip(points, points[1:]):
        for i in range(corners):
            j = (i + 1) % corners
            f.flat("main", (low[i], low[j], up[i]), "rock")
            f.flat("main", (up[i], low[j], up[j]), "rock")
    for i in range(corners):
        f.flat("main", (points[2][i], points[2][(i + 1) % corners], (chance.uniform(-0.6, 0.6), 11.4 * high, 0.0)), "rock")


def _mushroom(f: Figure, _: float, __: random.Random) -> None:
    f.limb("stem", (0.0, 1.8, 0.0), (0.0, 7.0, 0.0), 2.9, 2.4, "stem")
    f.ball("main", (0.0, 8.0, 0.0), (7.4, 5.6, 7.0), "cap", floor=True)
    f.ball("stem", (0.0, 5.6, 0.0), (6.4, 2.6, 6.0), "under")
    for x, y, z, r in ((-3.4, 11.2, 4.6, 1.5), (2.2, 12.4, 3.2, 1.7), (4.6, 9.2, 5.0, 1.3), (-0.4, 8.8, 6.6, 1.3)):
        f.ball("spots", (x, y, z), (r, r * 0.8, 1.2), "cap")


def _flower(f: Figure, t: float, _: random.Random) -> None:
    x = 1.0 * _wave(t)
    f.limb("leaf", (0.0, 0.6, 0.0), (x * 0.4, 5.0, 0.0), 0.8, group="stem")
    f.limb("leaf", (x * 0.4, 5.0, 0.0), (x, 9.6, 0.0), 0.8, group="stem")
    for side in (-1, 1):
        f.limb("leaf", (0.0, 2.0, 0.0), (side * 4.0, 5.0, 0.6), 1.2, 0.4, f"leaf {side}")
    for i in range(6):
        a = i / 6 * TAU + 0.3
        f.ball("main", (x + math.cos(a) * 3.0, 11.6 + math.sin(a) * 3.0, 0.6), (2.0, 2.0, 1.2), f"petal {i}")
    f.ball("trim", (x, 11.6, 1.6), 1.9, "heart")


def _cactus(f: Figure, _: float, __: random.Random) -> None:
    f.limb("main", (0.0, 0.0, 0.0), (0.0, 17.0, 0.0), 3.4, 3.2, "body")
    for side, low, high in ((-1, 7.0, 13.4), (1, 9.4, 16.0)):
        f.limb("main", (side * 2.0, low, 0.0), (side * 6.6, low + 0.6, 0.0), 2.0, group=f"arm {side}")
        f.limb("main", (side * 6.6, low + 0.6, 0.0), (side * 6.8, high, 0.0), 2.0, 1.9, f"arm {side}")
    for x, y in ((-1.2, 4.0), (1.4, 7.0), (-0.6, 10.4), (1.2, 14.0), (-6.8, 10.6), (6.8, 13.6)):
        f.dot(color("#f3f0c8"), (x, y, 3.6), (0.0, 0.0, 1.0))
    f.ball("trim", (0.0, 20.4, 0.0), (2.2, 1.4, 2.2), "flower")


def _spikes(f: Figure, _: float, __: random.Random) -> None:
    f.box("trim", (0.0, 0.9, 0.0), (16.0, 1.8, 6.0), "base")
    for i in range(3):
        x = -5.4 + i * 5.4
        f.limb("main", (x, 1.8, 0.0), (x, 11.0, 0.0), 2.5, 0.15, f"spike {i}")


def _door(f: Figure, t: float, _: random.Random) -> None:
    for x in (-7.4, 7.4):
        f.box("stone", (x, 11.0, 0.0), (3.2, 22.0, 4.4), "frame")
    f.box("stone", (0.0, 22.8, 0.0), (18.0, 3.0, 4.4), "frame")
    f.box("dark", (0.0, 10.6, -1.4), (11.6, 21.2, 0.4), "hole")
    angle = -1.35 * t
    hinge: Point = (-5.8, 0.0, 0.6)

    def at(x: float, y: float, z: float) -> Point:
        return turned(add(hinge, (x, y, z)), y=angle, around=hinge)

    for i in range(4):
        f.flat("main", (at(i * 2.9, 0.4, 0.0), at(i * 2.9 + 2.9, 0.4, 0.0), at(i * 2.9 + 2.9, 21.0, 0.0), at(i * 2.9, 21.0, 0.0)), f"plank {i % 2}")
        f.flat("main", (at(i * 2.9, 0.4, 0.9), at(i * 2.9 + 2.9, 0.4, 0.9), at(i * 2.9 + 2.9, 21.0, 0.9), at(i * 2.9, 21.0, 0.9)), f"plank {i % 2}")
    for y in (4.6, 16.6):
        f.flat("trim", (at(0.0, y, 1.3), at(11.0, y, 1.3), at(11.0, y + 1.7, 1.3), at(0.0, y + 1.7, 1.3)), "iron")
    f.ball("gold", at(9.4, 10.6, 1.8), 1.1, "knob")


def _sign(f: Figure, _: float, __: random.Random) -> None:
    f.limb("wood", (0.0, 0.8, -0.6), (0.0, 13.0, -0.6), 1.2, group="pole")
    f.box("main", (0.0, 11.0, 0.8), (15.0, 8.0, 1.6), "board")
    for y in (12.8, 10.8, 8.8):
        f.limb("wood", (-5.0, y, 1.8), (5.0 if y > 9 else 1.0, y, 1.8), 0.45, group="board")


def _weapon(kind: str) -> Draw:
    def draw(f: Figure, t: float, _: random.Random) -> None:
        up = 0.8 * _wave(t)
        turn = -0.7

        def at(x: float, y: float, z: float = 0.0) -> Point:
            return add(turned((x, y - 10.0, z), z=turn), (0.0, 9.0 + up, 0.0))

        if kind == "sword":
            f.limb("wood", at(0.0, 0.0), at(0.0, 3.6), 0.9, group="grip")
            f.ball("gold", at(0.0, -0.6), 1.3, "grip")
            f.limb("gold", at(-3.2, 4.4), at(3.2, 4.4), 1.0, group="guard")
            f.limb("main", at(0.0, 5.0), at(0.0, 17.6), 1.7, 1.4, "blade")
            f.limb("main", at(0.0, 17.6), at(0.0, 20.4), 1.4, 0.2, "blade")
        elif kind == "axe":
            f.limb("wood", at(0.0, 0.0), at(0.0, 18.0), 1.0, group="grip")
            for side in (-1, 1):
                f.flat("main", (at(side * 0.6, 17.0), at(side * 4.8, 19.4), at(side * 6.0, 15.0), at(side * 4.8, 10.6), at(side * 0.6, 13.0)), "blade")
        elif kind == "shield":
            f.ball("trim", (0.0, 9.0 + up, 0.0), (7.4, 8.4, 2.4), "shield")
            f.ball("main", (0.0, 9.0 + up, 1.0), (5.9, 6.9, 2.4), "shield")
            f.ball("gold", (0.0, 9.0 + up, 3.2), 1.8, "boss")
        elif kind == "arrow":
            f.limb("wood", at(0.0, 1.0), at(0.0, 17.0), 0.6, group="shaft")
            f.limb("main", at(0.0, 17.0), at(0.0, 20.4), 1.7, 0.1, "head")
            for side in (-1, 1):
                f.flat("feather", (at(0.0, 0.4), at(side * 2.2, -0.8), at(side * 2.2, 3.4), at(0.0, 5.0)), "feather")
    return draw


def _burst(colors: tuple[str, ...], up: float) -> Draw:
    def draw(f: Figure, t: float, chance: random.Random) -> None:
        for i in range(13):
            a, tall = i / 13 * TAU * 5, chance.uniform(-0.7, 1.0)
            far, late, size = chance.uniform(0.75, 1.0), chance.uniform(0.0, 0.25), chance.uniform(3.4, 5.4)
            along = max(0.0, min(1.0, (t - late * 0.5) / (1.0 - late * 0.5)))
            out = (1 - (1 - along) ** 2.4) * 9.5 * far
            r = size * min(1.0, 0.8 + along * 2.0) * max(0.0, 1.0 - along ** 2.2)
            if r < 0.5:
                continue
            stage = min(int((along * 1.15 + chance.uniform(-0.05, 0.1)) * len(colors)), len(colors) - 1)
            f.ball(colors[max(stage, 0)], (math.cos(a) * out, 11.0 + tall * out * 0.8 + along * up, math.sin(a) * out * 0.7), r, f"puff {i}")
    return draw


def _spark(f: Figure, t: float, _: random.Random) -> None:
    long = _along(t, [0.5, 1.0, 1.1, 1.0, 0.8, 0.5, 0.25])
    near = _along(t, [0.0, 0.1, 0.35, 0.6, 0.8, 0.9, 0.97])
    for i in range(8):
        a = i / 8 * TAU + 0.2
        far = (10.0 if i % 2 == 0 else 6.4) * long
        begin = far * near
        f.limb("main" if i % 2 == 0 else "inner", (math.cos(a) * begin, 11.0 + math.sin(a) * begin, 0.0), (math.cos(a) * far, 11.0 + math.sin(a) * far, 0.0), 1.7 * (1.05 - t), 0.3, f"ray {i}")
    if t < 0.4:
        f.ball("inner", (0.0, 11.0, 1.0), 3.6 * (1 - t * 1.8), "middle")


def _fireball(f: Figure, t: float, _: random.Random) -> None:
    for i in range(6):
        back = i / 6
        r = 4.4 * (1 - back) ** 0.8
        f.ball("fire", (0.9 * math.sin(TAU * (t + i * 0.3)) * back, 8.0 + 1.6 * back * math.cos(TAU * (t + i * 0.4)), 3.0 - back * 13.0), r, "flame")
    for side in (-1, 1):
        f.ball("inner", (side * 2.4, 7.8, 3.6), 2.7 + 0.3 * _wave(2 * t), "flame")


def _portal(f: Figure, t: float, _: random.Random) -> None:
    for i in range(16):
        a, b = i / 16 * TAU, (i + 1) / 16 * TAU
        f.limb("stone", (math.cos(a) * 8.0, 11.0 + math.sin(a) * 10.4, 0.0), (math.cos(b) * 8.0, 11.0 + math.sin(b) * 10.4, 0.0), 1.7, group=f"stone {i % 2}")
    f.ball("main", (0.0, 11.0, -1.0), (7.4, 9.8, 0.8), "light")
    for i in range(14):
        a, r = (i / 14 + t / 2) * TAU * 1.5, i / 14
        for half in (0.0, math.pi):
            f.ball("inner", (math.cos(a + half) * 6.4 * r, 11.0 + math.sin(a + half) * 8.8 * r, 0.2), (1.1, 1.0, 0.8), "light")


# What it is, how it is drawn, its clips, from where it is seen in a game from the side, and its colors.
THINGS: dict[str, tuple[str, Draw, dict[str, str], tuple[int, int], dict[str, str]]] = {
    "coin": ("turns round", _coin, {"idle": "spin"}, (0, 0), {"main": "#f0b62c", "inner": "#ffd95e"}),
    "gem": ("turns round", _gem, {"idle": "spin"}, (0, 12), {"main": "#38c6e8"}),
    "heart": ("beats", _heart, {"idle": "wave"}, (0, 0), {"main": "#e2394b"}),
    "star": ("", _star, {"idle": "wave"}, (0, 0), {"main": "#ffcf3d"}),
    "key": ("turns round", _key, {"idle": "spin"}, (0, 0), {"main": "#f0b62c"}),
    "potion": ("bubbles", _potion, {"idle": "wave"}, (0, 0), {"main": "#d8405f", "glass": "#cfe6ee"}),
    "apple": ("to eat", _food, {"idle": "wave"}, (0, 0), {"main": "#d83b3b", "leaf": "#58a83f"}),
    "bomb": ("with a burning rope", _bomb, {"idle": "burn"}, (0, 0), {"main": "#3b3f52", "rope": "#c9a877", "inner": "#ffe27a"}),
    "sword": ("to pick up", _weapon("sword"), {"idle": "wave"}, (0, 0), {"main": "#c9d6e4"}),
    "axe": ("to pick up", _weapon("axe"), {"idle": "wave"}, (0, 0), {"main": "#b9c5d3"}),
    "shield": ("to pick up", _weapon("shield"), {"idle": "wave"}, (0, 0), {"main": "#3f6fc0", "trim": "#c2ccd8"}),
    "arrow": ("points up to the right", _weapon("arrow"), {"idle": ""}, (0, 0), {"main": "#c9d6e4", "feather": "#e35d4f"}),
    "chest": ("opens", _chest, {"idle": "", "open": "open"}, (25, 25), {"main": "#a3672f", "trim": "#8b95a3", "glow": "#fff0a8"}),
    "crate": ("", _crate, {"idle": ""}, (0, 0), {"main": "#b57f45", "trim": "#8f5f30"}),
    "barrel": ("", _barrel, {"idle": ""}, (0, 15), {"main": "#a0683a", "trim": "#7f8894", "inner": "#7a4c28"}),
    "torch": ("burns", _torch, {"idle": "burn"}, (0, 0), {"inner": "#ffe27a", "trim": "#6b6f7c"}),
    "fire": ("burns on wood", _fire, {"idle": "burn"}, (0, 10), {"inner": "#ffe27a"}),
    "flag": ("waves", _flag, {"idle": "wave"}, (0, 0), {"main": "#d8403f", "trim": "#f0b62c"}),
    "tree": ("another one with each --seed", _tree, {"idle": ""}, (0, 0), {"main": "#4fa045"}),
    "pine": ("another one with each --seed", _pine, {"idle": ""}, (0, 0), {"main": "#2f7d55"}),
    "bush": ("another one with each --seed", _bush, {"idle": ""}, (0, 0), {"main": "#4f9a3f", "trim": "#d8405f"}),
    "rock": ("another one with each --seed", _rock, {"idle": ""}, (0, 0), {"main": "#8b8f9c"}),
    "mushroom": ("", _mushroom, {"idle": ""}, (0, 0), {"main": "#d5423d", "stem": "#f0e2c8", "spots": "#fff6e8"}),
    "flower": ("", _flower, {"idle": "wave"}, (0, 0), {"main": "#e86a92", "leaf": "#4f9a3f", "trim": "#ffd34d"}),
    "cactus": ("", _cactus, {"idle": ""}, (0, 0), {"main": "#4e9c57", "trim": "#e86a92"}),
    "spikes": ("", _spikes, {"idle": ""}, (0, 0), {"main": "#b9c3d0", "trim": "#5b6272"}),
    "door": ("opens", _door, {"idle": "", "open": "open"}, (0, 0), {"main": "#8a5a32", "trim": "#5f6675", "stone": "#8f94a0", "dark": "#231d2c"}),
    "portal": ("of stone, with light inside", _portal, {"idle": "wave"}, (0, 0), {"main": "#6a4fd8", "inner": "#c9b6ff", "stone": "#7d8292"}),
    "sign": ("", _sign, {"idle": ""}, (0, 0), {"main": "#b98a52"}),
    "explosion": ("once", _burst(("white", "inner", "fire", "fire", "smoke", "smoke"), 3.0), {"idle": "burst"}, (0, 0), {"white": "#fff8e0", "inner": "#ffd75a", "smoke": "#5b5661"}),
    "smoke": ("once", _burst(("main", "main", "main"), 5.0), {"idle": "burst"}, (0, 0), {"main": "#cfd3da"}),
    "spark": ("once, for a hit", _spark, {"idle": "burst"}, (0, 0), {"main": "#ffd34d", "inner": "#fffbe8"}),
    "fireball": ("flies", _fireball, {"idle": "burn"}, (90, 0), {"inner": "#ffe27a"}),
}


# How much larger than drawn above, so that they fit next to a person.
LARGER = {"tree": 2.0, "pine": 2.0, "door": 1.45, "portal": 1.7, "explosion": 1.5, "cactus": 1.4, "sign": 1.3, "flag": 1.5, "fire": 1.2, "bush": 1.2, "rock": 1.2, "crate": 1.2, "barrel": 1.3}


def figure(kind: str, clip: str, t: float, seed: int) -> Figure:
    f = Figure()
    THINGS[kind][1](f, t if THINGS[kind][2][clip] else 0.0, random.Random(f"{kind} {seed}"))
    return f
