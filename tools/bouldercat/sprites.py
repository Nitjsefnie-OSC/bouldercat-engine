"""What `sprite` can draw: people, animals, monsters and things, and how they move. Lengths are in points of a figure 27 high.

A figure looks to +z, stands on y = 0, and has its right hand at -x. pixels.py draws it from any side."""

from __future__ import annotations

import math
import random
from typing import Any, Callable

from .pixels import Color, Figure, Point, add, between, color, turned

TAU = math.tau
# How many pictures, how many of them in a second, and whether it goes round.
CLIPS: dict[str, tuple[int, float, bool]] = {
    "idle": (4, 5, True), "walk": (8, 10, True), "run": (6, 12, True), "jump": (3, 12, False), "fall": (2, 8, True), "attack": (6, 14, False),
    "hurt": (3, 10, False), "die": (6, 10, False), "climb": (4, 8, True), "fly": (6, 12, True), "swim": (6, 10, True), "sit": (4, 4, True), "sleep": (4, 2, True),
    "spin": (8, 12, True), "open": (5, 12, False), "burn": (6, 12, True), "wave": (6, 10, True), "burst": (7, 16, False),
}
_PERSON = ("idle", "walk", "run", "jump", "fall", "attack", "hurt", "die", "climb", "sit")
_ANIMAL = ("idle", "walk", "run", "jump", "fall", "attack", "hurt", "die", "sit", "sleep")

SKINS = ("#f6cfa8", "#eab68c", "#c98d5e", "#96613b", "#6b4226")
HAIRS = ("#3a2a26", "#6d4024", "#a8622d", "#e0b054", "#2b2d3f", "#b3432b", "#c9c5bd")
CLOTHES = ("#3f7fbf", "#c0423a", "#4c9a52", "#8a5fb0", "#d98c2b", "#3aa1a0", "#d35c86", "#7a8794")
TROUSERS = ("#4a4a68", "#6b4f3a", "#3f5568", "#5a5a5a")

# For people. What is left out is chosen by the seed.
PERSON: dict[str, Any] = {
    "hair": ("none", "short", "long", "spiky", "ponytail", "bun"), "hat": ("none", "pointed", "helmet", "cap", "crown", "hood", "straw"),
    "face": ("eyes", "skull", "visor", "angry", "mask"), "clothes": ("shirt", "robe", "dress", "armor", "bones"), "holds": ("none", "sword", "staff", "bow", "axe", "spear", "torch"),
    "arms": ("down", "forward"), "beard": bool, "cape": bool, "shield": bool, "ears": ("round", "pointed"), "head": float, "wide": float, "legs": float,
}
ANIMAL: dict[str, Any] = {
    "ears": ("pointed", "floppy", "round", "long", "none"), "tail": ("long", "bushy", "short", "curled", "none"), "horns": ("none", "short", "long", "antlers"),
    "long": float, "wide": float, "legs": float, "head": float, "snout": float, "neck": float, "mane": bool, "wool": bool, "spots": bool,
}
MONSTER: dict[str, Any] = {"eyes": int, "wide": float, "wings": ("bat", "bird", "insect", "none"), "tail": bool, "horns": bool}


def _about(figure: str, colors: dict[str, str], **fields: Any) -> dict[str, Any]:
    return {"figure": figure, **fields, "colors": colors}


KINDS: dict[str, tuple[str, dict[str, Any]]] = {
    "person": ("somebody, another one with each --seed", _about("person", {}, clothes="shirt", hat="none", holds="none")),
    "hero": ("with a sword and a cape", _about("person", {"shirt": "#3b6fc4", "cape": "#c23b3b", "hair": "#e0b054"}, clothes="shirt", hair="spiky", hat="none", holds="sword", cape=True, beard=False)),
    "knight": ("in armor, with a sword and a shield", _about("person", {"shirt": "#9aa7b8", "hat": "#aab6c6", "cape": "#b23a48", "trousers": "#6d7889"}, clothes="armor", hat="helmet", holds="sword", shield=True, beard=False)),
    "wizard": ("with a robe, a pointed hat and a staff", _about("person", {"shirt": "#5b4bb5", "hat": "#5b4bb5", "hair": "#d8d5cf"}, clothes="robe", hat="pointed", holds="staff", beard=True, hair="long")),
    "archer": ("with a hood and a bow", _about("person", {"shirt": "#4f8a4b", "hat": "#3f7040"}, clothes="shirt", hat="hood", holds="bow", beard=False)),
    "king": ("with a crown and a cape", _about("person", {"shirt": "#b8413f", "cape": "#7d3aa0", "hair": "#c9c5bd"}, clothes="robe", hat="crown", holds="none", cape=True, beard=True)),
    "farmer": ("with a straw hat", _about("person", {"shirt": "#c0573f", "trousers": "#4a6fa5"}, clothes="shirt", hat="straw", holds="none")),
    "robber": ("with a mask and an axe", _about("person", {"shirt": "#4a4f5c", "trousers": "#33363f"}, clothes="shirt", hat="cap", face="mask", holds="axe", beard=False)),
    "zombie": ("green and slow", _about("person", {"skin": "#8fae6b", "shirt": "#6f6a55", "trousers": "#4d4a58", "hair": "#4b4a36", "eyes": "#d9e86a"}, clothes="shirt", hat="none", face="angry", holds="none", hair="short", arms="forward", beard=False)),
    "skeleton": ("bones with a sword", _about("person", {"skin": "#e9e4cf", "shirt": "#e9e4cf", "trousers": "#e9e4cf", "boots": "#d8d2b8", "eyes": "#2a2233"}, clothes="bones", hair="none", hat="none", face="skull", holds="sword", beard=False)),
    "goblin": ("small, green, with large ears", _about("person", {"skin": "#7fb24c", "shirt": "#8a5a35", "trousers": "#5e4630", "eyes": "#ffe45c"}, clothes="shirt", hair="none", hat="none", face="angry", holds="spear", ears="pointed", head=1.1, legs=0.65, beard=False)),
    "robot": ("of metal, with one long eye", _about("person", {"skin": "#a9b8c8", "shirt": "#7f93ab", "trousers": "#5f7085", "boots": "#4a586a", "eyes": "#58e6ff"}, clothes="armor", hair="none", hat="none", face="visor", holds="none", beard=False)),
    "cat": ("", _about("animal", {"coat": "#e08a3c", "belly": "#f7e3c4"}, ears="pointed", tail="long", head=1.1, snout=0.35)),
    "dog": ("", _about("animal", {"coat": "#b9824f", "belly": "#efdcbf"}, ears="floppy", tail="curled", snout=0.8)),
    "fox": ("", _about("animal", {"coat": "#d9652b", "belly": "#f6eee2", "feet": "#3d2b2b"}, ears="pointed", tail="bushy", snout=0.9)),
    "wolf": ("", _about("animal", {"coat": "#77808f", "belly": "#c9ced6", "eyes": "#e8c34a"}, ears="pointed", tail="bushy", snout=1.0, legs=1.15, long=1.15)),
    "bear": ("", _about("animal", {"coat": "#7a4e2f", "belly": "#a9774d"}, ears="round", tail="short", snout=0.7, wide=1.45, long=1.15, head=1.1)),
    "rabbit": ("", _about("animal", {"coat": "#cbb9a5", "belly": "#f7f1e8"}, ears="long", tail="short", snout=0.3, long=0.7, legs=0.75)),
    "pig": ("", _about("animal", {"coat": "#eda5a5", "belly": "#f6c5c0", "nose": "#d97f86"}, ears="floppy", tail="curled", snout=0.55, wide=1.35, legs=0.7)),
    "sheep": ("", _about("animal", {"coat": "#efeae0", "belly": "#efeae0", "head": "#4a4046", "feet": "#4a4046"}, ears="floppy", tail="short", snout=0.5, wide=1.3, legs=0.85, wool=True)),
    "cow": ("", _about("animal", {"coat": "#f1ece4", "belly": "#f1ece4", "spots": "#4d3b38", "nose": "#e2a3a0"}, ears="floppy", tail="long", snout=0.8, wide=1.35, long=1.25, legs=1.05, horns="short", spots=True)),
    "horse": ("", _about("animal", {"coat": "#96592f", "belly": "#96592f", "mane": "#3b2620", "feet": "#3b2620"}, ears="pointed", tail="bushy", snout=1.1, long=1.25, legs=1.6, neck=1.6, mane=True, head=0.9)),
    "deer": ("", _about("animal", {"coat": "#b57a45", "belly": "#efdcc0"}, ears="pointed", tail="short", snout=0.8, legs=1.5, neck=1.3, horns="antlers", head=0.9)),
    "slime": ("jumps along", _about("slime", {"body": "#4fc36b"}, eyes=2)),
    "ghost": ("floats", _about("ghost", {"body": "#e6ecff", "eyes": "#39406b"}, eyes=2)),
    "bat": ("flies", _about("flyer", {"body": "#5d4a7d", "wings": "#7a5f9e", "eyes": "#ffd34d"}, wings="bat", eyes=2)),
    "bird": ("flies", _about("flyer", {"body": "#4a90d9", "wings": "#356fb0", "belly": "#f3e9d6", "beak": "#f0a830"}, wings="bird", tail=True, eyes=2)),
    "bee": ("flies", _about("flyer", {"body": "#f2c230", "wings": "#dfeef7", "stripes": "#3a2f2a"}, wings="insect", eyes=2)),
    "dragon": ("small, and it flies", _about("flyer", {"body": "#c8473c", "wings": "#8f2f3a", "belly": "#f0c27a", "horns": "#f3e6c8"}, wings="bat", tail=True, horns=True, eyes=2, wide=1.15)),
    "spider": ("with eight legs", _about("spider", {"body": "#4a3f55", "eyes": "#ff5a4d"}, eyes=4)),
    "fish": ("swims", _about("fish", {"body": "#f28a3a", "fins": "#f7c04a"}, eyes=1)),
}


# --------------------------------------------------------------------------------------------------------------------------
# Parts that somebody thought of


def build(parts: list[dict[str, Any]], moves: list[dict[str, Any]] | None = None, t: float = 0.0) -> Figure:
    """A figure from the parts of a recipe, at a moment of a clip. Colors are names of materials here."""
    whole, last = Figure(), ""
    for number, part in enumerate(parts):
        f, name = Figure(), part["color"]
        group = last = last if part.get("joined") and last else f"part {number}"
        at, shape, radius = tuple(part.get("at", (0.0, 0.0, 0.0))), part["shape"], part.get("radius", 1.0)
        if shape == "ball":
            f.ball(name, (0.0, 0.0, 0.0), tuple(radius) if isinstance(radius, list) else float(radius), group)
        elif shape == "tube":
            line = [tuple(p) for p in part["line"]]
            sizes = [_along(i / (len(line) - 1), radius) for i in range(len(line))] if isinstance(radius, list) else [float(radius)] * len(line)
            for a, b, r, r2 in zip(line, line[1:], sizes, sizes[1:]):
                f.limb(name, a, b, r, r2, group)
        elif shape == "box":
            f.box(name, (0.0, 0.0, 0.0), tuple(part["size"]), group)
        elif shape == "flat":
            f.flat(name, [tuple(p) for p in part["line"]], group)
        else:
            wide, high = part.get("size", (1, 1))
            f.dot(color(name), (0.0, 0.0, 0.0), tuple(part.get("faces", (0.0, 0.0, 1.0))), wide, high)
        x, y, z = (math.radians(v) for v in part.get("turn", (0.0, 0.0, 0.0)))
        f = f.moved(lambda p: add(turned(p, x, y, z), at))
        for one in [f, f.moved(lambda p: (-p[0], p[1], p[2]))] if part.get("mirror") == "x" else [f]:
            for move in moves or []:
                if move.get("parts") in (None, part.get("name")):
                    one = one.moved(_moving(move, t, one is not f))
            whole.take(one)
    return whole


def _moving(move: dict[str, Any], t: float, other_side: bool) -> Callable[[Point], Point]:
    when, how = t + move.get("shift", 0.0), move.get("how", "swing")
    share = _wave(when) if how == "swing" else when if how == "round" else min(max(when, 0.0), 1.0)
    side = -1.0 if other_side else 1.0  # What is mirrored moves mirrored too, as wings do.
    x, y, z = (math.radians(v) * share for v in move.get("turn", (0.0, 0.0, 0.0)))
    a, b, c = (v * share for v in move.get("move", (0.0, 0.0, 0.0)))
    px, py, pz = move.get("around", (0.0, 0.0, 0.0))
    return lambda p: add(turned(p, x, y * side, z * side, (px * side, py, pz)), (a * side, b, c))


# --------------------------------------------------------------------------------------------------------------------------
# People


def _wave(t: float, shift: float = 0.0) -> float:
    return math.sin(TAU * (t + shift))


def _along(t: float, values: list[float]) -> float:
    """Through these values, from the first at 0 to the last at 1."""
    at = min(max(t, 0.0), 1.0) * (len(values) - 1)
    i = min(int(at), len(values) - 2)
    return values[i] + (values[i + 1] - values[i]) * (at - i)


# How somebody holds it who does nothing with it: 0 is up, and a quarter turn, 1.6, is ahead. A blade in front of the face hides it.
_RESTS = {"sword": 1.95, "axe": 1.8, "staff": 0.06, "spear": 0.1, "torch": 0.3}


def _pose(clip: str, t: float, armed: str) -> dict[str, Any]:
    """Feet and hands are [right, left], each as x, y and z. `arms` count from the shoulder."""
    p: dict[str, Any] = {"hip": 0.0, "lean": 0.0, "nod": 0.0, "feet": [(-1.9, 0.0, 0.0), (1.9, 0.0, 0.0)], "arms": [(-1.0, -5.6, 0.6), (1.0, -5.6, 0.6)], "item": _RESTS.get(armed, 0.5), "fallen": 0.0, "up": 0.0, "eyes": True, "swing": None, "side": 0.0, "cape": 0.15, "glow": 0.0}
    calm = (-1.2, -3.4, 5.6) if armed in ("staff", "spear", "torch") else (-1.2, -4.6, 2.2) if armed else p["arms"][0]
    p["arms"][0] = calm
    if clip == "idle":
        breath = 0.5 - 0.5 * math.cos(TAU * t)
        p["hip"] = -0.5 * breath
        p["arms"] = [add(calm, (0.0, -0.3 * breath, 0.0)), (1.0, -5.5 - 0.3 * breath, 0.6)]
        p["cape"] = 0.15 + 0.06 * _wave(t)
    elif clip in ("walk", "run"):
        fast = clip == "run"
        step, lift = (5.4, 4.2) if fast else (3.6, 1.7)
        feet, arms = [], []
        for side, shift in ((-1, 0.0), (1, 0.5)):
            forward, up = _wave(t, shift), max(0.0, math.cos(TAU * (t + shift - (0.1 if fast else 0.0))))
            feet.append((side * (1.5 if fast else 1.8), up * lift + (max(0.0, -forward) * 1.8 if fast else 0.0), forward * step - (0.8 if fast else 0.0)))
            reach = -forward * (3.9 if fast else 2.9)
            arms.append((side * 0.9, -3.0 + abs(reach) * 0.15, reach + 1.2) if fast else (side * 1.0, -5.2 + abs(reach) * 0.18, reach + 0.4))
        p["feet"], p["arms"] = feet, arms
        if armed:
            p["arms"][0] = add(calm, (0.0, 0.3, 0.9 * arms[0][2] / 3))
        p["hip"] = (-0.9 if fast else -0.6) * abs(_wave(t)) + (0.9 if fast else 0.2)
        p["lean"], p["cape"] = (0.24, 0.95 + 0.18 * _wave(2 * t)) if fast else (0.05, 0.42 + 0.1 * _wave(2 * t))
        p["item"] += 0.12 * _wave(2 * t) - (0.35 if fast and p["item"] > 1 else -0.25 if fast else 0.0)
    elif clip == "jump":
        p["hip"] = _along(t, [-3.0, -0.4, 0.4])
        tuck = _along(t, [0.0, 0.0, 2.6])
        p["feet"] = [(-1.8, tuck * 0.4, -1.4 * tuck / 2.6), (1.8, tuck * 1.3, 2.2 * tuck / 2.6)]
        rise = _along(t, [-5.0, -1.0, 2.2])
        p["arms"] = [(-1.8, min(rise, 0.5) if armed else rise, 2.0), (1.8, rise, 1.4)]
        p["up"] = _along(t, [0.0, 1.0, 2.0])
        p["lean"], p["cape"] = _along(t, [0.3, 0.05, 0.0]), _along(t, [0.2, 0.1, 0.05])
    elif clip == "fall":
        p["feet"] = [(-2.1, 0.6 + 0.3 * _wave(t), -1.6), (2.1, 1.4 - 0.3 * _wave(t), 1.8)]
        p["arms"] = [(-3.2, 1.2 + 0.7 * _wave(t), 0.6), (3.2, 1.2 + 0.7 * _wave(t, 0.5), 0.6)]
        p["up"], p["cape"] = 2.0, 1.5 + 0.2 * _wave(t)
    elif clip == "attack":
        if armed == "bow":
            pull = _along(t, [0.0, 0.6, 1.0, 1.0, 0.0, 0.0])
            p["arms"] = [(1.2, -0.6, 3.6 - 3.4 * pull), (0.4, -0.4, 5.6)]
            p["item"], p["glow"] = 0.0, pull
        elif armed == "staff":
            rise = _along(t, [0.0, 0.8, 1.0, 1.0, 0.6, 0.0])
            p["arms"] = [(-1.0, -4.0 + 4.5 * rise, 2.6 + 1.2 * rise), (1.6, -4.5 + 2.5 * rise, 1.8 + 2.4 * rise)]
            p["item"], p["glow"] = 0.15 + 0.3 * rise, _along(t, [0.0, 0.3, 1.0, 0.8, 0.3, 0.0])
        elif armed:
            angle = _along(t, [-0.5, -1.3, 0.5, 1.9, 2.1, 1.1])
            p["arms"] = [(-0.6, _along(t, [-1.0, 2.4, 1.6, -2.2, -3.4, -4.2]), _along(t, [1.0, -1.0, 4.4, 5.0, 3.8, 2.4])), (1.6, -3.4, -1.0)]
            p["item"] = angle
            p["swing"] = {2: (-0.9, 0.6), 3: (0.1, 1.9)}.get(round(t * 5))
        else:
            reach = _along(t, [-1.0, -2.6, 5.4, 5.8, 3.0, 0.6])
            p["arms"] = [(0.4, _along(t, [-3.0, -2.2, -0.6, -0.6, -2.0, -4.6]), reach), (1.4, -2.4, 2.4 - reach * 0.4)]
        p["lean"] = _along(t, [-0.05, -0.16, 0.22, 0.26, 0.2, 0.06])
        p["feet"] = [(-1.9, 0.0, _along(t, [0.0, -1.6, -2.2, -2.2, -2.0, -0.6])), (1.9, 0.0, _along(t, [0.0, 0.6, 3.0, 3.0, 2.6, 0.8]))]
        p["hip"] = _along(t, [0.0, -0.2, -1.2, -1.2, -0.9, -0.2])
    elif clip == "hurt":
        much = _along(t, [1.0, 0.8, 0.2])
        p["lean"], p["nod"], p["eyes"] = -0.38 * much, -0.2 * much, False
        p["arms"] = [(-2.8 * much - 0.6, -3.6, 2.8 * much), (2.8 * much + 0.6, -3.6, 2.8 * much)]
        p["feet"] = [(-2.0, 0.0, -1.6 * much), (2.0, 1.0 * much, 1.8 * much)]
        p["hip"] = -0.8 * much
    elif clip == "die":
        p["fallen"] = _along(t, [0.12, 0.35, 0.75, 1.02, 0.97, 1.0])
        p["eyes"], p["hip"] = False, _along(t, [-0.8, -1.4, -1.0, 0.0, 0.0, 0.0])
        spread = _along(t, [0.6, 1.0, 1.0, 1.0, 1.0, 1.0])
        p["arms"] = [(-2.6 * spread, -3.6 + 3.0 * p["fallen"], 1.6 * (1 - p["fallen"])), (2.6 * spread, -3.6 + 3.0 * p["fallen"], 1.6 * (1 - p["fallen"]))]
        p["item"] = 1.5
        p["cape"] = 0.0
    elif clip == "climb":
        p["feet"] = [(-1.7, 1.5 + 1.7 * _wave(t), 1.4), (1.7, 1.5 - 1.7 * _wave(t), 1.4)]
        p["arms"] = [(-0.8, 1.6 + 2.4 * _wave(t, 0.5), 3.0), (0.8, 1.6 - 2.4 * _wave(t, 0.5), 3.0)]
        p["side"] = 0.4 * _wave(t)
    elif clip == "sit":
        p["hip"] = -5.2 - 0.2 * (0.5 - 0.5 * math.cos(TAU * t))
        p["feet"] = [(-2.0, 0.0, 5.0), (2.0, 0.0, 5.0)]
        p["arms"] = [(-0.6, -4.4, 3.0), (0.6, -4.4, 3.0)]
    return p


def _person(r: dict[str, Any], clip: str, t: float) -> Figure:
    f, held = Figure(), r.get("holds", "none")
    armed = "" if held == "none" else held
    p = _pose(clip, t, armed)
    if r.get("arms") == "forward" and clip in ("idle", "walk", "run", "attack"):
        p["arms"] = [(0.6, y * 0.12 + side * 0.4, 5.6 + z * 0.2) for side, (_, y, z) in zip((-1, 1), p["arms"])]
    size, wide, bones = float(r.get("head", 1.0)), float(r.get("wide", 1.0)), r.get("clothes") == "bones"
    leg = 8.0 * float(r.get("legs", 1.0))
    hip: Point = (0.0, leg + p["hip"] + p["up"], 0.0)
    thin = 0.62 if bones else 1.0

    def body(at: Point) -> Point:  # Leans over the hips.
        x, y, z = turned(at, x=p["lean"])
        return x + p["side"], y + hip[1], z

    clothes = r.get("clothes", "shirt")
    long = clothes in ("robe", "dress")
    for side, foot in zip((-1, 1), p["feet"]):
        name = "right" if side < 0 else "left"
        top: Point = (side * 1.7 * wide, hip[1], 0.0)
        ankle: Point = (foot[0] * wide, foot[1] + 1.7 + p["up"], foot[2])
        # The knee goes forward by what the leg is shorter than when it is straight.
        length = math.dist(top, ankle)
        knee = add(between(top, ankle, 0.5), (0.0, 0.25, 1.0), math.sqrt(max(0.0, (leg * 0.54) ** 2 - (length / 2) ** 2)) * 0.9)
        if long:
            knee = between(ankle, (ankle[0], hip[1], 0.0), 0.3)
        else:
            f.limb("trousers", top, knee, 1.75 * thin, 1.6 * thin, f"leg {name}")
        f.limb("trousers", knee, ankle, 1.6 * thin, 1.35 * thin, f"leg {name}")
        point = -0.5 if foot[1] > 1.0 and foot[2] < 0 else 0.0
        f.limb("boots", add(ankle, (0.0, -0.3, -0.3)), add(ankle, (side * 0.2, -0.35 + point, 1.7)), 1.45 * thin ** 0.5, 1.35 * thin ** 0.5, f"leg {name}")

    # The body. A belt between it and the legs keeps them apart.
    shoulder = 6.4
    if long:
        hem = 2.2 if clothes == "robe" else 3.6
        spread = max(abs(p["feet"][0][2] - p["feet"][1][2]) * 0.22, 0.0)
        middle = (p["feet"][0][2] + p["feet"][1][2]) / 2
        f.limb("shirt", body((0.0, 0.8, 0.0)), (p["side"], min(hem + p["up"], hip[1] - 1.0), middle), 2.9 * wide, (4.3 + spread) * wide, "skirt", cut=True)
    if bones:
        f.limb("shirt", body((0.0, 0.0, 0.0)), body((0.0, shoulder, 0.0)), 0.9, 0.9, "spine")
        for height in (2.6, 4.4, 6.0):
            f.ball("shirt", body((0.0, height, 0.2)), (2.9, 0.75, 1.9), f"rib {height}")
        f.ball("shirt", body((0.0, 0.2, 0.0)), (2.4, 1.0, 1.4), "hips")
    else:
        f.limb("shirt", body((0.0, 1.0, 0.0)), body((0.0, shoulder - 0.9, 0.0)), 2.8 * wide, 3.1 * wide, "body")
        f.ball("belt", body((0.0, 0.7, 0.0)), (3.1 * wide, 0.95, 3.0 * wide), "body")
        if clothes == "armor":
            f.ball("metal", body((0.0, 4.6, 0.9)), (2.6 * wide, 2.3, 2.6), "body")
    if r.get("cape"):
        far = p["cape"]
        for x in (-1.0, -0.35, 0.35, 1.0):
            neck = body((x * 2.6 * wide, shoulder - 0.2, -2.2))
            middle = add(neck, (x * 0.7, -5.0 * math.cos(far * 0.7), -5.0 * math.sin(far * 0.7) - 0.9))
            f.limb("cape", neck, middle, 1.3, 1.5, "cape")
            f.limb("cape", middle, add(neck, (x * 1.5, -9.6 * math.cos(far), -9.6 * math.sin(far) - 1.1)), 1.5, 1.6, "cape")

    # Arms.
    hands = []
    for side, (x, y, z) in zip((-1, 1), p["arms"]):
        name = "right" if side < 0 else "left"
        top = body((side * 3.5 * wide, shoulder - 0.5, 0.0))
        hand = add(top, (x * wide, y, z))
        length = math.dist(top, hand)
        elbow = add(between(top, hand, 0.5), (side * 0.35, -0.35, -1.0), math.sqrt(max(0.0, 3.3 ** 2 - (min(length, 6.6) / 2) ** 2)) * 0.8)
        sleeve = "skin" if bones else "metal" if clothes == "armor" else "shirt"
        f.limb(sleeve, top, elbow, 1.45 * thin, 1.3 * thin, f"arm {name}")
        f.limb(sleeve, elbow, hand, 1.3 * thin, 1.15 * thin, f"arm {name}")
        f.ball("skin" if clothes != "armor" else "boots", hand, 1.35 * thin ** 0.5, f"arm {name}")
        if clothes == "armor":
            f.ball("metal", add(top, (side * 0.3, 0.4, 0.0)), (1.9, 1.7, 1.9), f"arm {name}")
        hands.append(hand)

    head = _head(f, r, body, p, shoulder, size)
    if r.get("parts"):
        places = {"head": head, "body": body, "right hand": lambda at: add(hands[0], at), "left hand": lambda at: add(hands[1], at)}
        for name, on in places.items():
            f.take(build([part for part in r["parts"] if part.get("on", "body") == name]).moved(on))
    if r.get("shield"):
        at = add(hands[1], (0.9, 0.2, 0.9))
        f.ball("metal", at, (0.9, 3.6, 3.2), "shield", y=-0.35)
        f.ball("cape", add(at, (0.45, 0.0, 0.15)), (0.8, 2.3, 2.0), "shield", y=-0.35)
    if armed and clip != "climb":  # That takes both hands.
        _held(f, held, hands, p)
    if p["fallen"]:
        angle, shift = p["fallen"] * TAU / 4, p["fallen"]
        return f.moved(lambda at: add(turned(at, x=-angle), (0.0, 2.6 * math.sin(angle), 12.5 * shift)))
    return f


def _head(f: Figure, r: dict[str, Any], body: Callable[[Point], Point], p: dict[str, Any], shoulder: float, size: float) -> Callable[[Point], Point]:
    """Returns where a place on the head is: from the neck, with y up and z towards the nose."""
    neck: Point = (0.0, shoulder + 0.6, 0.2)

    def at(x: float, y: float, z: float) -> Point:
        return body(add(neck, turned((x * size, y * size, z * size), x=p["nod"] - p["lean"] * 0.6)))

    def facing(x: float, y: float, z: float) -> Point:
        return add(at(x, y, z), at(0.0, 0.0, 0.0), -1.0)

    face, hair, hat = r.get("face", "eyes"), r.get("hair", "short"), r.get("hat", "none")
    f.ball("skin", at(0.0, 5.0, 0.5), (4.9 * size, 4.9 * size, 4.7 * size), "head")
    if face == "skull":
        f.limb("skin", at(0.0, 2.2, 2.0), at(0.0, 1.0, 2.2), 2.4 * size, 2.1 * size, "head")
    if face == "visor":
        f.box("dark", at(0.0, 5.4, 3.4), (7.4 * size, 2.6 * size, 3.4 * size), "head")
        f.limb("metal", at(0.0, 9.4, 0.4), at(0.0, 11.6, 0.4), 0.5, 0.5, "feeler")
        f.ball("eyes", at(0.0, 12.2, 0.4), 1.0, "feeler")
    for side in (-1, 1):
        if r.get("ears") == "pointed":
            f.limb("skin", at(side * 4.4, 5.0, 0.2), at(side * 7.6, 7.6, -4.4), 1.5 * size, 0.35 * size, f"ear {side}")
        elif face not in ("skull", "visor") and hat not in ("helmet", "hood") and hair not in ("long",):
            f.ball("skin", at(side * 4.8, 4.6, 0.2), (0.9 * size, 1.2 * size, 1.0 * size), "head")
    if hair != "none" and hat not in ("helmet", "hood"):
        f.ball("hair", at(0.0, 6.1, -1.9), (5.5 * size, 5.2 * size, 4.4 * size), "hair")
        if hat != "cap":
            f.ball("hair", at(0.0, 8.3, 0.2), (5.0 * size, 2.9 * size, 4.9 * size), "hair")
            f.limb("hair", at(-3.4, 8.4, 2.8), at(2.2, 8.9, 3.4), 1.4 * size, 1.2 * size, "hair")
        if hair == "long":
            for side in (-1, 1):
                f.limb("hair", at(side * 4.3, 5.8, -0.8), at(side * 4.4, -0.6, -1.4), 1.7 * size, 1.3 * size, "hair")
            f.limb("hair", at(0.0, 5.6, -3.0), at(0.0, -1.2, -3.2), 3.6 * size, 2.8 * size, "hair")
        elif hair == "spiky":
            for x, y, z, a, b, c in ((-3.2, 9.0, 1.4, -5.8, 12.6, 2.2), (0.0, 10.0, 1.4, 0.4, 14.2, 2.6), (3.0, 9.2, 1.0, 5.6, 12.4, 1.6), (0.0, 9.0, -3.2, 0.2, 12.2, -6.4), (0.0, 6.0, -4.6, 0.0, 6.4, -8.4), (2.4, 9.6, -1.4, 3.4, 13.2, -3.4)):
                f.limb("hair", at(x, y, z), at(a, b, c), 2.0 * size, 0.3 * size, "hair")
        elif hair == "ponytail":
            f.limb("hair", at(0.0, 7.6, -5.0), at(0.0, 7.0, -7.4), 1.3 * size, 1.9 * size, "tail")
            f.limb("hair", at(0.0, 7.0, -7.4), at(0.0, 1.0, -8.0 - 3.0 * p["cape"]), 1.9 * size, 0.7 * size, "tail")
        elif hair == "bun":
            f.ball("hair", at(0.0, 11.4, -2.2), 2.3 * size, "tail")
    if r.get("beard"):
        f.limb("hair", at(0.0, 2.4, 2.6), at(0.0, -1.6, 3.6), 3.2 * size, 1.5 * size, "beard")
    if hat == "pointed":
        f.ball("hat", at(0.0, 8.0, -0.2), (7.6 * size, 1.1 * size, 7.2 * size), "brim")
        f.limb("hat", at(0.0, 8.8, -0.2), at(0.0, 13.6, -1.0), 4.3 * size, 2.2 * size, "hat")
        f.limb("hat", at(0.0, 13.6, -1.0), at(0.6, 17.4, -3.4), 2.2 * size, 0.4 * size, "hat")
    elif hat == "straw":
        f.ball("hat", at(0.0, 7.8, 0.0), (8.0 * size, 1.0 * size, 7.8 * size), "brim")
        f.ball("hat", at(0.0, 8.8, -0.2), (4.8 * size, 3.4 * size, 4.6 * size), "hat")
    elif hat == "cap":
        f.ball("hat", at(0.0, 7.6, -0.6), (5.8 * size, 4.4 * size, 5.8 * size), "hat")
        f.ball("hat", at(0.0, 7.0, 4.6), (3.9 * size, 0.8 * size, 3.2 * size), "brim")
    elif hat == "helmet":
        f.ball("hat", at(0.0, 5.8, -1.8), (5.7 * size, 5.6 * size, 4.6 * size), "hat")
        f.ball("hat", at(0.0, 8.0, 0.2), (5.3 * size, 3.5 * size, 5.2 * size), "hat")
        for side in (-1, 1):
            f.limb("hat", at(side * 4.6, 5.0, 0.4), at(side * 3.9, 1.4, 1.6), 1.4 * size, 1.1 * size, "hat")
        f.limb("hat", at(0.0, 8.6, 4.6), at(0.0, 4.0, 5.6), 0.8 * size, 0.6 * size, "nose")
        f.limb("cape", at(0.0, 11.4, 1.6), at(0.0, 10.6, -4.2), 1.2 * size, 1.5 * size, "plume")
    elif hat == "hood":
        f.ball("hat", at(0.0, 5.6, -1.0), (5.9 * size, 5.9 * size, 5.4 * size), "hat")
        f.limb("hat", at(0.0, 9.4, -2.4), at(0.0, 9.4, -6.8), 2.8 * size, 0.6 * size, "hat")
        f.limb("hat", at(0.0, 0.6, 0.0), at(0.0, 0.0, 0.0), 4.2 * size, 4.4 * size, "collar")
        f.limb("hair", at(-2.4, 7.6, 4.0), at(2.0, 8.0, 4.2), 1.0 * size, 0.8 * size, "head")
    elif hat == "crown":
        f.limb("gold", at(0.0, 9.0, -0.4), at(0.0, 10.4, -0.4), 4.6 * size, 4.6 * size, "crown")
        for turn in range(6):
            x, z = math.sin(turn / 6 * TAU) * 4.2, math.cos(turn / 6 * TAU) * 4.2 - 0.4
            f.limb("gold", at(x, 10.6, z), at(x * 1.12, 14.0, z * 1.12), 1.3 * size, 0.3 * size, "crown")
    # What is on the face goes last, as single points.
    dark, skin = color("#2a2030"), color(r["colors"].get("skin", SKINS[0]))
    bright = color(r["colors"].get("eyes") or ("#fff3e2" if sum(skin[:3]) < 330 else "#2a2030"))
    if face == "visor":
        for side in (-1.6, 0.0, 1.6):
            f.dot(bright, at(side, 5.4, 5.6), facing(side * 0.35, 0.0, 1.0), 2, 1)
        return lambda place: at(*place)
    if face == "mask":
        f.limb("dark", at(-3.4, 5.2, 3.0), at(3.4, 5.2, 3.0), 1.9 * size, 1.9 * size, "mask")
    for side in (-1, 1):
        look = facing(side * 0.42, 0.0, 1.0)
        spot, aside = at(side * 2.1, 4.7, 5.0), at(side * 3.6, 4.7, 3.5)
        if face == "skull":
            f.dot(bright, spot, look, 2, 2, aside)
        elif not p["eyes"]:
            f.dot(dark, spot, look, 2, 1, aside)
        else:
            f.dot(color("#ffffff") if face == "mask" else bright, spot, look, 1, 2, aside)
    return lambda place: at(*place)


def _held(f: Figure, held: str, hands: list[Point], p: dict[str, Any]) -> None:
    hand, angle = hands[0], p["item"]
    way: Point = (-0.12, math.cos(angle), math.sin(angle))

    def on(far: float, aside: float = 0.0) -> Point:
        side = (0.0, -way[2], way[1])
        return add(add(hand, way, far), side, aside)

    if held == "sword":
        f.limb("wood", on(-1.8), on(1.0), 0.7, 0.7, "grip")
        f.limb("gold", on(1.2, -1.9), on(1.2, 1.9), 0.75, 0.75, "grip")
        f.limb("steel", on(1.8), on(10.5), 1.1, 0.95, "blade")
        f.limb("steel", on(10.5), on(12.2), 0.95, 0.2, "blade")
    elif held == "axe":
        f.limb("wood", on(-2.0), on(8.6), 0.7, 0.7, "grip")
        f.flat("steel", (on(8.4, 0.2), on(9.6, 3.6), on(5.2, 3.6), on(6.4, 0.2)), "blade")
    elif held == "spear":
        f.limb("wood", on(-6.0), on(10.0), 0.6, 0.6, "grip")
        f.limb("steel", on(10.0), on(13.0), 1.2, 0.2, "blade")
    elif held == "torch":
        f.limb("wood", on(-1.6), on(4.6), 0.8, 0.9, "grip")
        f.ball("fire", on(6.4), (1.9, 2.6, 1.9), "flame")
        f.ball("glow", on(6.0), (1.1, 1.5, 2.0), "flame")
    elif held == "staff":
        f.limb("wood", on(-7.0), on(8.0), 0.8, 0.8, "grip")
        f.ball("glow", on(9.6), 1.9 + 1.5 * p["glow"], "gem")
    elif held == "bow":
        grip = hands[1] if p["glow"] or angle == 0.0 else hand
        for end in (-1, 1):
            f.limb("wood", add(grip, (0.0, 0.0, 0.9)), add(grip, (0.0, end * 3.6, 0.3)), 0.8, 0.7, "grip")
            f.limb("wood", add(grip, (0.0, end * 3.6, 0.3)), add(grip, (0.0, end * 6.6, -1.8)), 0.7, 0.5, "grip")
        if p["glow"]:
            string = hands[0]
            for end in (-1, 1):
                f.limb("steel", add(grip, (0.0, end * 6.4, -1.8)), string, 0.3, 0.3, "string")
            f.limb("wood", string, add(grip, (0.0, 0.0, 3.0)), 0.5, 0.5, "arrow")
            f.limb("steel", add(grip, (0.0, 0.0, 3.0)), add(grip, (0.0, 0.0, 5.0)), 0.9, 0.1, "arrow")
        else:
            for end in (-1, 1):
                f.limb("steel", add(grip, (0.0, end * 6.4, -1.8)), add(grip, (0.0, 0.0, -1.8)), 0.3, 0.3, "string")
    if p["swing"]:  # The light that a blade leaves behind.
        begin, end = p["swing"]
        middle = add(hand, (0.4, -1.0, -2.6))
        steps = 7
        for i in range(steps):
            a, b = begin + (end - begin) * i / steps, begin + (end - begin) * (i + 1) / steps
            thick, more = 3.4 * i / steps, 3.4 * (i + 1) / steps

            def ring(at: float, far: float) -> Point:
                return add(middle, (0.0, math.cos(at) * far, math.sin(at) * far))

            f.flat("swing", (ring(a, 14.0 - thick), ring(a, 14.0), ring(b, 14.0), ring(b, 14.0 - more)), "swing")


# --------------------------------------------------------------------------------------------------------------------------
# Animals on four legs


def _animal(r: dict[str, Any], clip: str, t: float) -> Figure:
    f = Figure()
    long, wide, head_size = 5.2 * float(r.get("long", 1.0)), 3.3 * float(r.get("wide", 1.0)), float(r.get("head", 1.0))
    leg, snout, neck = 5.6 * float(r.get("legs", 1.0)), float(r.get("snout", 0.6)), 2.4 * float(r.get("neck", 1.0))
    bob = lean = nod = up = 0.0
    wag, eyes, fallen, lying = 0.35 * _wave(t), True, 0.0, 0.0
    feet = [[0.0, 0.0] for _ in range(4)]  # Front right, front left, back right, back left: how high and how far.
    if clip == "idle":
        bob = -0.4 * (0.5 - 0.5 * math.cos(TAU * t))
        nod = 0.06 * _wave(t)
    elif clip == "walk":
        for i, shift in enumerate((0.0, 0.5, 0.75, 0.25)):
            feet[i] = [max(0.0, math.cos(TAU * (t + shift))) * 1.5, _wave(t, shift) * 2.5]
        bob, nod = 0.25 * _wave(2 * t), 0.07 * _wave(2 * t, 0.2)
    elif clip == "run":
        for i, shift in enumerate((0.0, 0.1, 0.5, 0.6)):
            feet[i] = [max(0.0, math.cos(TAU * (t + shift))) * 3.0, _wave(t, shift) * 5.0]
        bob, lean = 1.2 + 1.2 * _wave(t, 0.1), 0.16 * _wave(t, 0.35)
        wag = 0.5 * _wave(t)
    elif clip == "jump":
        stretch = _along(t, [-0.6, 0.6, 1.0])
        bob, up, lean = _along(t, [-2.0, 0.0, 0.5]), _along(t, [0.0, 0.5, 2.0]), _along(t, [0.12, -0.42, -0.25])
        feet = [[max(0.0, stretch) * 1.6, 3.0 * stretch]] * 2 + [[0.0, -3.4 * max(stretch, 0.0)]] * 2
    elif clip == "fall":
        up, lean, wag = 2.0, 0.22, 0.9
        feet = [[0.4 + 0.3 * _wave(t), 2.4]] * 2 + [[1.4 - 0.3 * _wave(t), -1.4]] * 2
    elif clip == "attack":
        reach = _along(t, [-1.4, -2.2, 3.0, 3.6, 1.6, 0.2])
        lean, bob, up = _along(t, [0.1, 0.18, -0.34, -0.2, 0.0, 0.0]), _along(t, [-1.4, -1.8, 0.6, 0.0, 0.0, 0.0]), 0.0
        feet = [[max(0.0, reach) * 1.1, max(0.0, reach) * 1.3]] * 2 + [[0.0, -0.4 * reach]] * 2
        nod = _along(t, [0.0, 0.2, -0.35, 0.3, 0.1, 0.0])
    elif clip == "hurt":
        much = _along(t, [1.0, 0.7, 0.1])
        lean, bob, nod, eyes = -0.2 * much, -0.8 * much, -0.4 * much, False
        feet = [[0.8 * much, 1.6 * much]] * 2 + [[0.0, 0.8 * much]] * 2
    elif clip == "die":
        fallen, eyes, wag = _along(t, [0.1, 0.4, 0.8, 1.05, 0.98, 1.0]), False, 0.0
        feet = [[0.0, 1.2], [0.0, 0.4], [0.0, -1.2], [0.0, -0.4]]
    elif clip == "sit":
        lean, bob = -0.62, -0.6 - 0.2 * (0.5 - 0.5 * math.cos(TAU * t))
        nod = 0.55
        wag = 0.5 * _wave(t)
        feet = [[0.0, -1.8]] * 2 + [[0.0, 2.2]] * 2
    elif clip == "sleep":
        lying, eyes, wag = 1.0, False, 0.0
        bob = -leg + 0.2 + 0.35 * (0.5 - 0.5 * math.cos(TAU * t))
        nod = 0.35
        feet = [[0.0, 1.6]] * 2 + [[0.0, 1.4]] * 2
    high = leg + wide * 0.55 + bob + up
    sit = clip == "sit"
    pivot: Point = (0.0, high, -long * 0.55 if sit or clip in ("jump", "attack") else 0.0)

    def body(p: Point) -> Point:
        return turned(add(p, (0.0, high, 0.0)), x=lean, around=pivot)

    front, back = body((0.0, 0.2, long * 0.62)), body((0.0, 0.0, -long * 0.62))
    if sit:
        back = add(back, (0.0, -leg * 0.75, 0.0))
    for i, (lift, far) in enumerate(feet):
        side, fore = -1 if i % 2 == 0 else 1, i < 2
        top = add(front if fore else back, (side * wide * 0.52, -0.6, 0.0))
        foot: Point = (top[0], max(0.9, lift + 0.9 + up), top[2] + far)
        if lying:
            foot = (side * wide * 0.7, 1.0, top[2] + far + (1.4 if fore else 0.6))
        length = math.dist(top, foot)
        bend = math.sqrt(max(0.0, ((leg + 1.6) * 0.52) ** 2 - (length / 2) ** 2)) * 0.75
        joint = add(between(top, foot, 0.5), (0.0, 0.0, -1.0 if fore else (1.0 if sit else -0.8)), bend)
        name = f"leg {i}"
        f.limb("coat", top, joint, 1.75 if fore else 2.1, 1.25, name)
        f.limb("coat", joint, foot, 1.25, 1.05, name)
        f.limb("feet", add(foot, (0.0, 0.1, -0.1)), add(foot, (0.0, 0.0, 1.0)), 1.1, 1.05, name)
    f.limb("coat", back, front, wide * 0.98, wide, "body")
    f.limb("belly", add(back, (0.0, -0.9, 0.6)), add(front, (0.0, -0.8, 0.7)), wide * 0.72, wide * 0.8, "body")
    if r.get("wool"):
        for i in range(9):
            a = i / 9 * TAU
            f.ball("coat", add(between(back, front, 0.5 + 0.5 * math.cos(a)), (math.sin(a * 2) * wide * 0.4, 1.3 + math.sin(a) * 1.3, 0.0)), wide * 0.72, f"wool {i % 3}")
    if r.get("spots"):
        for share, x, y, size in ((0.2, 0.75, 1.0, 1.9), (0.75, -0.7, 0.8, 1.7), (0.55, 0.8, -0.2, 1.5), (0.35, -0.8, 0.4, 2.0)):
            f.ball("spots", add(between(back, front, share), (x * wide * 0.75, y, 0.0)), (wide * 0.42, size, size), "body")

    # The head keeps looking ahead when the body leans.
    root = add(front, (0.0, 1.2, 0.8))
    skull = add(root, turned((0.0, 1.6 + neck, 1.6 + neck * 0.35), x=(nod if not sit else 0.0) + lean * 0.35))
    if lying:
        skull = add(root, (0.0, 0.4 - 0.2 * bob / max(leg, 1.0), 2.8))
    if clip == "attack":
        skull = add(skull, (0.0, -0.8, 1.2))
    f.limb("coat", root, skull, wide * 0.72, 2.7 * head_size, "head")

    def on(x: float, y: float, z: float) -> Point:
        return add(skull, turned((x * head_size, y * head_size, z * head_size), x=nod * 0.6))

    face = "head" if "head" in r["colors"] else "coat"
    f.ball(face, on(0.0, 0.4, 0.4), (3.9 * head_size, 3.6 * head_size, 3.7 * head_size), "head")
    f.limb("belly" if face == "coat" else face, on(0.0, -0.9, 1.6), on(0.0, -1.2, 2.6 + 2.9 * snout), 2.2 * head_size, 1.5 * head_size, "snout")
    f.ball("nose", on(0.0, -0.6, 3.6 + 3.3 * snout), (1.0 * head_size, 0.75 * head_size, 0.7), "nose")
    ears = r.get("ears", "pointed")
    for side in (-1, 1):
        if ears == "pointed":
            f.limb(face, on(side * 2.3, 2.6, 0.2), on(side * 3.2, 6.4, 0.0), 1.7 * head_size, 0.3, f"ear {side}")
        elif ears == "round":
            f.ball(face, on(side * 2.9, 3.4, 0.0), (1.6 * head_size, 1.6 * head_size, 0.9), f"ear {side}")
        elif ears == "floppy":
            f.limb(face, on(side * 3.0, 2.4, 0.0), on(side * 4.8, -0.6, 0.2), 1.3 * head_size, 1.1 * head_size, f"ear {side}")
        elif ears == "long":
            f.limb(face, on(side * 1.5, 3.0, -0.4), on(side * 2.2, 9.6, -1.6 - 1.5 * abs(wag)), 1.2 * head_size, 0.9 * head_size, f"ear {side}")
        f.dot(color(r["colors"].get("eyes", "#2a2030")) if eyes else color("#2a2030"), on(side * 1.9, 0.9, 3.4), (side * 0.75, 0.1, 0.8), 1 if eyes else 2, 2 if eyes else 1, on(side * 3.4, 0.9, 1.9))
        horns = r.get("horns", "none")
        if horns in ("short", "long"):
            f.limb("horns", on(side * 1.9, 3.3, 0.4), on(side * 3.8, 5.6 if horns == "short" else 8.6, 0.8), 0.9, 0.3, "horns")
        elif horns == "antlers":
            f.limb("horns", on(side * 1.4, 3.4, -0.2), on(side * 3.6, 7.4, -1.6), 0.7, 0.6, "horns")
            for a, b in (((3.6, 7.4, -1.6), (3.0, 11.0, -1.0)), ((3.6, 7.4, -1.6), (6.2, 9.6, -2.4)), ((2.6, 5.6, -1.0), (4.6, 7.0, 1.6))):
                f.limb("horns", on(side * a[0], a[1], a[2]), on(side * b[0], b[1], b[2]), 0.6, 0.3, "horns")
    if r.get("mane"):
        for i in range(6):
            f.ball("mane", add(between(add(front, (0.0, 1.8, -0.4)), on(0.0, 3.4, -1.0), i / 5), (0.0, 0.8, -1.4)), 1.6, "mane")
    tail, root = r.get("tail", "long"), add(back, (0.0, 1.4, -wide * 0.8))
    hang = 0.9 if lying else 0.0
    if tail == "long":
        middle = add(root, (wag * 1.8, 1.6 - 3.0 * hang, -3.2))
        f.limb("coat", root, middle, 0.95, 0.85, "tail")
        f.limb("coat", middle, add(middle, (wag * 3.0, 3.4 - 5.0 * hang, -0.6)), 0.85, 0.7, "tail")
    elif tail == "bushy":
        middle = add(root, (wag * 1.4, -0.4, -3.2))
        f.limb("mane" if r.get("mane") else "coat", root, middle, 1.1, 2.1, "tail")
        f.limb("mane" if r.get("mane") else "belly", middle, add(middle, (wag * 2.2, -1.2, -2.6)), 1.9, 0.4, "tail")
    elif tail == "short":
        f.ball("belly", add(root, (wag * 0.6, 0.4, -0.4)), 1.5, "tail")
    elif tail == "curled":
        middle = add(root, (wag * 1.2, 1.8 - hang, -1.6))
        f.limb("coat", root, middle, 0.95, 0.9, "tail")
        f.limb("coat", middle, add(middle, (wag * 1.6, 1.8 - hang, 0.9)), 0.9, 0.6, "tail")
    if fallen:
        angle = fallen * TAU / 4
        return f.moved(lambda p: add(turned(p, z=angle), (0.0, wide * math.sin(angle), 0.0)))
    return f


# --------------------------------------------------------------------------------------------------------------------------
# Monsters and what flies


def _eyes(f: Figure, count: int, value: Color, open_: bool, at: Callable[[float], Point], out: float = 0.35, high: int = 2) -> None:
    for i in range(count):
        side = (i - (count - 1) / 2) * 2 if count > 1 else 0.0
        f.dot(value if open_ else color("#2a2030"), at(side), (side * out, 0.05, 1.0), 1 if open_ else 2, high if open_ else 1)


def _slime(r: dict[str, Any], clip: str, t: float) -> Figure:
    f, size, up = Figure(), 7.6 * float(r.get("wide", 1.0)), 0.0
    flat = 1.0 + 0.06 * _wave(t)
    if clip in ("walk", "run"):
        flat, up = _along(t, [1.0, 0.7, 1.25, 1.12, 1.0, 1.1, 0.68, 0.9]), _along(t, [0.0, 0.0, 2.6, 5.0, 5.0, 2.4, 0.0, 0.0])
    elif clip == "jump":
        flat, up = _along(t, [0.65, 1.3, 1.15]), _along(t, [0.0, 1.0, 3.0])
    elif clip == "fall":
        flat, up = 1.18 + 0.05 * _wave(t), 3.0
    elif clip == "attack":
        flat, up = _along(t, [0.8, 0.6, 1.35, 1.2, 0.8, 1.0]), _along(t, [0.0, 0.0, 3.0, 3.0, 0.0, 0.0])
    elif clip == "hurt":
        flat = _along(t, [0.7, 1.2, 0.95])
    elif clip == "die":
        flat = _along(t, [0.9, 0.7, 0.5, 0.34, 0.24, 0.18])
    elif clip == "sleep":
        flat = 0.72 + 0.04 * _wave(t)
    wide, high = size / math.sqrt(flat), size * 0.92 * flat
    reach = _along(t, [0.0, -1.0, 4.0, 4.0, 1.0, 0.0]) if clip == "attack" else 0.0
    f.ball("body", (0.0, high * (0.6 if up < 0.5 else 0.95) + up, reach), (wide, high, wide), "body", floor=True)
    f.ball("shine", (-wide * 0.42, high * 1.12 + up, wide * 0.55 + reach), (1.5, 1.0 * min(flat, 1.0), 1.0), "body")
    _eyes(f, int(r.get("eyes", 2)), color(r["colors"].get("eyes", "#1f2a33")), clip not in ("hurt", "die", "sleep"), lambda x: (x * 2.3, high * 0.75 + up, wide * 0.92 + reach))
    return f


def _ghost(r: dict[str, Any], clip: str, t: float) -> Figure:
    f, wide = Figure(), 6.0 * float(r.get("wide", 1.0))
    up = 4.0 + 1.1 * _wave(t)
    reach = _along(t, [0.0, -1.6, 4.0, 5.0, 2.0, 0.0]) if clip == "attack" else 0.0
    away = _along(t, [0.0, 0.15, 0.35, 0.55, 0.78, 0.95]) if clip == "die" else 0.0
    trail = {"walk": 1.6, "run": 3.0, "fly": 2.2}.get(clip, 0.5)
    size = 1.0 - away
    f.limb("body", (0.0, up + 11.0, reach), (0.0, up + 3.4 + 6.0 * away, reach - trail), wide * size, wide * 0.96 * size, "body", cut=True)
    for i in range(6):
        a = (i + 0.5) / 6 * TAU
        end = up + 2.4 + 0.9 * _wave(t, i * 0.37) + 7.0 * away
        f.limb("body", (math.cos(a) * wide * 0.7 * size, up + 4.4 + 6.0 * away, math.sin(a) * wide * 0.7 * size + reach - trail * 0.9), (math.cos(a) * wide * 0.78 * size, end, math.sin(a) * wide * 0.78 * size + reach - trail * 1.3), 1.7 * size, 1.1 * size, "body")
    for side in (-1, 1):
        lift = 3.0 if clip == "attack" else 0.8 * _wave(t, 0.25)
        f.limb("body", (side * wide * 0.8 * size, up + 9.0, reach + 1.0), (side * wide * 1.35 * size, up + 8.0 + lift, reach + 3.4), 1.7 * size, 1.2 * size, f"arm {side}")
    if away < 0.7:
        _eyes(f, int(r.get("eyes", 2)), color(r["colors"].get("eyes", "#39406b")), clip != "hurt", lambda x: (x * 2.0, up + 11.4, wide * 0.96 * size + reach))
        f.dot(color(r["colors"].get("eyes", "#39406b")), (0.0, up + 8.8, wide * 0.96 * size + reach), (0.0, 0.0, 1.0), 2, 2 if clip == "attack" else 1)
    return f


def _flyer(r: dict[str, Any], clip: str, t: float) -> Figure:
    f, size, wings = Figure(), 4.6 * float(r.get("wide", 1.0)), r.get("wings", "bird")
    flap, up, lean, eyes = _wave(t), 9.0, 0.25, clip not in ("hurt", "die", "sleep")
    if wings == "insect":
        flap = _wave(3 * t, 0.1)
    if clip == "attack":
        lean, up = _along(t, [0.0, -0.4, 0.7, 0.8, 0.4, 0.2]), _along(t, [9.0, 11.0, 7.0, 6.0, 7.5, 9.0])
    elif clip == "hurt":
        lean, flap = -0.5, 0.9
    elif clip == "die":
        up, flap, lean = _along(t, [9.0, 8.5, 6.0, 3.0, 0.6, 0.0]), _along(t, [0.6, 1.0, 1.2, 1.2, 0.0, -0.1]), _along(t, [0.0, 0.6, 1.0, 1.2, 0.1, 0.0])
    elif clip in ("sit", "sleep"):
        up, flap, lean = 0.9 + 0.5 * _wave(t), -1.25, 0.0
    if clip not in ("die", "sit", "sleep"):
        up -= 0.9 * _wave(t, -0.12)
    middle: Point = (0.0, up + size, 0.0)

    def at(x: float, y: float, z: float) -> Point:
        return turned(add(middle, (x * size, y * size, z * size)), x=lean, around=middle)

    f.ball("body", middle, (size * 0.92, size * 0.95, size * 1.25), "body", x=lean)
    f.ball("belly", at(0.0, -0.22, 0.25), (size * 0.72, size * 0.75, size * 0.95), "body", x=lean)
    f.ball("body", at(0.0, 0.62, 0.95), size * 0.8, "head")
    if "stripes" in r["colors"]:
        for z in (-0.75, -0.1):
            f.ball("stripes", at(0.0, 0.03, z), (size * (0.96 if z else 0.8), size * 0.98, size * 0.17), "body", x=lean)
        f.limb("stripes", at(0.0, 0.0, -1.1), at(0.0, 0.0, -1.6), 0.8, 0.2, "sting")
        for side in (-1, 1):
            f.limb("stripes", at(side * 0.3, 1.2, 1.2), at(side * 0.5, 1.9, 1.7), 0.45, 0.45, "feelers")
    beak = "beak" if "beak" in r["colors"] else "body"
    f.limb(beak, at(0.0, 0.5, 1.6), at(0.0, 0.38, 2.4 if beak == "beak" else 2.0), size * (0.3 if beak == "beak" else 0.5), 0.3 if beak == "beak" else size * 0.38, "snout")
    for side in (-1, 1):
        if wings == "bat" and not r.get("horns"):
            f.limb("body", at(side * 0.42, 1.2, 0.8), at(side * 0.7, 2.1, 0.7), size * 0.3, 0.3, f"ear {side}")
        if r.get("horns"):
            f.limb("horns", at(side * 0.35, 1.2, 0.8), at(side * 0.7, 2.2, 0.1), size * 0.22, 0.3, "horns")
        root = at(side * 0.7, 0.35, 0.1)
        far = size * {"bat": 2.7, "insect": 1.8}.get(wings, 2.3)
        angle = flap * 0.95 + 0.25

        def tip(share: float, z: float, bend: float = 0.0) -> Point:
            a = angle - bend * share * (0.6 + 0.5 * flap)
            return add(root, (side * math.cos(a) * far * share, math.sin(a) * far * share, z * size))

        if wings == "bat":
            f.flat("wings", (root, tip(0.5, 0.55), tip(1.0, 0.1, 0.5), tip(0.8, -0.7, 0.4), tip(0.55, -0.35, 0.2), tip(0.35, -0.95), tip(0.1, -0.5)), f"wing {side}")
            f.limb("body", root, tip(0.5, 0.55), 0.8, 0.6, f"wing {side}")
            f.limb("body", tip(0.5, 0.55), tip(1.0, 0.1, 0.5), 0.6, 0.3, f"wing {side}")
        elif wings == "bird":
            f.flat("wings", (tip(0.0, 0.55), tip(0.55, 0.6, 0.2), tip(1.0, -0.15, 0.6), tip(0.75, -0.75, 0.4), tip(0.35, -0.95, 0.1), tip(0.0, -0.75)), f"wing {side}")
        elif wings == "insect":
            f.ball("wings", tip(0.55, -0.25), (far * 0.5, 0.5, size * 0.52), f"wing {side}", z=side * angle)
    if r.get("tail"):
        end = at(0.0, 0.1 + 0.2 * _wave(t, 0.3), -2.4)
        if wings == "bird":
            f.flat("wings", (at(-0.3, 0.1, -1.0), at(0.3, 0.1, -1.0), add(end, (1.8, 0.0, 0.0)), add(end, (-1.8, 0.0, 0.0))), "tail")
        else:
            f.limb("body", at(0.0, -0.1, -1.0), end, size * 0.42, 0.6, "tail")
            f.limb("wings", end, add(end, (0.0, 1.0, -1.6)), 1.3, 0.2, "tail")
    _eyes(f, 2, color(r["colors"].get("eyes", "#2a2030")), eyes, lambda x: at(x * 0.38, 0.85, 1.6), 0.7)
    return f


def _spider(r: dict[str, Any], clip: str, t: float) -> Figure:
    f, up = Figure(), 5.0 + 0.3 * _wave(t)
    lean = 0.0
    fast = {"walk": 1.0, "run": 1.5}.get(clip, 0.0)
    if clip == "attack":
        up, lean = _along(t, [5.0, 4.0, 7.0, 6.5, 5.5, 5.0]), _along(t, [0.0, 0.15, -0.5, -0.3, 0.0, 0.0])
    elif clip == "hurt":
        up, lean = _along(t, [3.4, 6.0, 5.2]), _along(t, [-0.35, -0.2, 0.0])
    elif clip == "jump":
        up = _along(t, [2.6, 6.5, 8.0])
    elif clip == "fall":
        up = 8.0 + 0.9 * _wave(t)
    elif clip in ("die", "sleep", "sit"):
        up = _along(t, [4.6, 3.8, 3.0, 2.6, 2.6, 2.6]) if clip == "die" else 2.8 + 0.15 * _wave(t)
    middle: Point = (0.0, up, 0.0)

    def at(p: Point) -> Point:
        return turned(add(middle, p), x=lean, around=middle)

    f.ball("body", at((0.0, 1.2, -5.2)), (4.8, 4.3, 5.4), "back")
    f.ball("shine", at((0.0, 3.4, -5.6)), (1.5, 2.4, 2.6), "back")
    f.ball("body", at((0.0, 0.3, 1.6)), (3.1, 2.7, 3.0), "head")
    curl = _along(t, [0.0, 0.3, 0.7, 1.0, 1.0, 1.0]) if clip == "die" else 0.0
    for i in range(8):
        side, row = -1 if i % 2 else 1, i // 2
        swing = _wave(t, (row * 0.5 + (0.5 if side > 0 else 0.0)) % 1.0)
        lift = max(0.0, math.cos(TAU * (t + (row * 0.5 + (0.5 if side > 0 else 0.0)) % 1.0))) * 1.8 * min(fast, 1.0)
        spread = (row - 1.5) * 5.4
        foot: Point = (side * (11.0 - abs(row - 1.5) * 1.6) * (1 - 0.55 * curl), 0.5 + lift + (up - 5.0 if clip in ("jump", "fall") else 0.0), 0.8 + spread * -1.0 + swing * 1.9 * fast)
        if clip == "attack" and row == 0:
            foot = add(foot, (0.0, _along(t, [0.0, 1.0, 6.0, 4.0, 1.0, 0.0]), 3.0))
        root = at((side * 2.0, 0.2, 1.6 - row * 0.9))
        knee = add(between(root, foot, 0.48), (0.0, (4.2 + up * 0.25) * (1 - 0.5 * curl), 0.0))
        f.limb("legs", root, knee, 0.85, 0.75, f"leg {i}")
        f.limb("legs", knee, foot, 0.75, 0.45, f"leg {i}")
    _eyes(f, int(r.get("eyes", 4)), color(r["colors"].get("eyes", "#ff5a4d")), clip not in ("die", "sleep"), lambda x: at((x * 0.95, 1.0, 4.4)), 0.25, 1)
    return f


def _fish(r: dict[str, Any], clip: str, t: float) -> Figure:
    f, up = Figure(), 10.0 + 0.7 * _wave(t, 0.2)
    sway = _wave(t) * (0.35 if clip == "idle" else 0.7)
    open_, turn = clip not in ("hurt", "die"), 0.0
    if clip == "die":
        turn, sway = _along(t, [0.0, 0.5, 1.4, 2.4, 3.0, math.pi]), 0.1
    forward = _along(t, [0.0, -2.0, 4.0, 4.0, 1.0, 0.0]) if clip == "attack" else 0.0
    middle: Point = (0.0, up, forward)

    def at(x: float, y: float, z: float) -> Point:
        behind = max(0.0, -z) / 9.0
        return turned(add(middle, (x + sway * behind * 5.0, y, z)), z=turn, around=middle)

    f.ball("body", at(0.0, 0.0, 0.6), (3.0, 4.6, 6.6), "body", z=turn)
    f.limb("body", at(0.0, 0.0, -3.0), at(0.0, 0.0, -7.6), 3.2, 1.0, "body")
    f.ball("belly", at(0.0, -1.5, 1.2), (2.5, 3.2, 5.2), "body", z=turn)
    f.flat("fins", (at(0.0, 0.0, -7.0), at(0.0, 5.0, -12.0), at(0.0, 0.8, -10.2), at(0.0, -5.0, -12.0)), "tail")
    f.flat("fins", (at(0.0, 3.8, 2.4), at(0.0, 7.8, -2.6), at(0.0, 3.0, -4.6)), "fin")
    for side in (-1, 1):
        f.flat("fins", (at(side * 2.6, -0.6, 1.6), at(side * 4.6, -3.0 + 1.2 * sway, -2.4), at(side * 2.6, -2.2, -0.4)), f"side {side}")
        f.dot(color("#ffffff") if open_ else color("#2a2030"), at(side * 2.6, 1.3, 4.0), turned((float(side), 0.0, 0.35), z=turn), 2, 2 if open_ else 1)
        if open_:
            f.dot(color(r["colors"].get("eyes", "#2a2030")), at(side * 2.7, 1.3, 4.6), turned((float(side), 0.0, 0.35), z=turn), 1, 2)
    return f


# What draws it, what a recipe can say, the clips, from where it is seen in a game from the side (degrees that it is turned to the
# right, and seen from above), and its colors.
FIGURES: dict[str, tuple[Callable[[dict[str, Any], str, float], Figure], dict[str, Any], tuple[str, ...], tuple[int, int], dict[str, str]]] = {
    "person": (_person, PERSON, _PERSON, (75, 0), {"skin": SKINS[0], "hair": HAIRS[1], "shirt": CLOTHES[0], "trousers": TROUSERS[0], "boots": "#5a3d2b", "hat": "#8a5a35", "cape": "#c23b3b", "belt": "#4b3a30", "metal": "#b6c2d2", "eyes": "#2a2030"}),
    "animal": (_animal, ANIMAL, _ANIMAL, (80, 0), {"coat": "#b9824f", "belly": "#efdcbf", "nose": "#3a2a2e", "feet": "", "spots": "#4d3b38", "mane": "#3b2620", "horns": "#eadfc4", "head": "", "eyes": "#2a2030"}),
    "slime": (_slime, MONSTER, ("idle", "walk", "run", "jump", "fall", "attack", "hurt", "die", "sleep"), (45, 0), {"body": "#4fc36b", "shine": "#ffffff", "eyes": "#1f2a33"}),
    "ghost": (_ghost, MONSTER, ("idle", "walk", "fly", "run", "attack", "hurt", "die"), (45, 0), {"body": "#e6ecff", "eyes": "#39406b"}),
    "flyer": (_flyer, MONSTER, ("fly", "idle", "attack", "hurt", "die", "sit", "sleep"), (60, 0), {"body": "#4a90d9", "wings": "", "belly": "", "beak": "#f0a830", "horns": "#f3e6c8", "stripes": "#3a2f2a", "eyes": "#2a2030"}),
    "spider": (_spider, MONSTER, ("idle", "walk", "run", "jump", "fall", "attack", "hurt", "die", "sleep"), (90, 50), {"body": "#4a3f55", "legs": "", "shine": "#c0503e", "eyes": "#ff5a4d"}),
    "fish": (_fish, MONSTER, ("swim", "idle", "attack", "hurt", "die"), (75, 0), {"body": "#f28a3a", "belly": "#fbe3c2", "fins": "", "eyes": "#2a2030"}),
}
# The same for all, unless `colors` says otherwise.
ALWAYS = {"wood": "#8a5c38", "steel": "#c4d0de", "gold": "#f0b93a", "dark": "#33303f", "fire": "#f2722b", "glow": "#7fe8ff", "swing": "#e9f4ff"}


def chosen(recipe: dict[str, Any], seed: int) -> dict[str, Any]:
    """What the recipe leaves out, chosen by the seed."""
    chance = random.Random(f"{recipe['figure']} {seed}")
    r: dict[str, Any] = {**recipe, "colors": dict(recipe.get("colors", {}))}
    if r["figure"] != "person":
        return r
    colors = r["colors"]
    for name, choices in (("skin", SKINS), ("hair", HAIRS), ("shirt", CLOTHES), ("trousers", TROUSERS)):
        picked = chance.choice(choices)
        colors.setdefault(name, picked)
    hair, beard = chance.choice(("short", "short", "long", "spiky", "ponytail", "bun")), chance.random() < 0.2
    r.setdefault("hair", hair)
    r.setdefault("beard", beard and r["hair"] in ("short", "none"))
    return r
