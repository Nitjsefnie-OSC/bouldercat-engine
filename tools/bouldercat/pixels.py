"""Draws small pictures with large points, and reads and writes PNG files. Needs no engine and no other package.

A figure is made of balls, limbs and flat pieces in 3D. Each point of the picture takes one of a few tones of the color of what is
in front there. So a figure can be turned and moved, and still looks as if somebody put every point in its place."""

from __future__ import annotations

import colorsys
import math
import struct
import zlib
from typing import Any, Iterable, Sequence

Color = tuple[int, int, int, int]
Point = tuple[float, float, float]
CLEAR: Color = (0, 0, 0, 0)


class NotReadable(ValueError):
    """The PNG file has something in it that this can't read. The message says what."""


class Picture:
    """Rows of colors from the top."""

    def __init__(self, width: int, height: int, points: list[Color] | None = None) -> None:
        self.width, self.height = width, height
        self.points = points or [CLEAR] * (width * height)

    def get(self, x: int, y: int) -> Color:
        return self.points[y * self.width + x] if 0 <= x < self.width and 0 <= y < self.height else CLEAR

    def put(self, x: int, y: int, color: Color) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            self.points[y * self.width + x] = color

    def paste(self, other: "Picture", x: int, y: int) -> None:
        for row in range(other.height):
            begin = (y + row) * self.width + x
            self.points[begin:begin + other.width] = other.points[row * other.width:(row + 1) * other.width]

    def cut(self, x: int, y: int, width: int, height: int) -> "Picture":
        return Picture(width, height, [self.get(x + i, y + j) for j in range(height) for i in range(width)])

    def box(self) -> tuple[int, int, int, int] | None:
        """The smallest rectangle around everything that can be seen: left, top, width and height."""
        there = [i for i, color in enumerate(self.points) if color[3]]
        if not there:
            return None
        across = [i % self.width for i in there]
        top, bottom = there[0] // self.width, there[-1] // self.width
        return min(across), top, max(across) - min(across) + 1, bottom - top + 1


def color(text: str) -> Color:
    text = text.removeprefix("#")
    if len(text) in (3, 4):
        text = "".join(c * 2 for c in text)
    return tuple(int(text[i:i + 2], 16) for i in range(0, 6, 2)) + (int(text[6:8], 16) if len(text) == 8 else 255,)  # type: ignore[return-value]


def written(value: Color) -> str:
    return "#" + "".join(f"{v:02x}" for v in (value if value[3] < 255 else value[:3]))


def distance(a: Color, b: Color) -> float:
    """How different two colors look, from 0 to about 1."""
    mean = (a[0] + b[0]) / 512
    red, green, blue = a[0] - b[0], a[1] - b[1], a[2] - b[2]
    return math.sqrt((2 + mean) * red * red + 4 * green * green + (3 - mean) * blue * blue) / 765 + abs(a[3] - b[3]) / 255


def tones(base: Color, count: int = 4) -> list[Color]:
    """From dark to light. Shadows go towards blue and light towards yellow, as painters do it: that looks better than less light."""
    hue, saturation, value = colorsys.rgb_to_hsv(*(v / 255 for v in base[:3]))
    result = []
    for step in range(count):
        way = step - (count - 2)  # The base is the last but one.
        towards, most = (0.7, 0.05) if way < 0 else (0.14, 0.04)
        turn = (towards - hue + 0.5) % 1.0 - 0.5
        new = (hue + max(-most, min(most, turn)) * min(abs(way), 2)) % 1.0
        if way < 0:
            rich, light = min(1.0, saturation * (1 - 0.1 * way) + (0.05 if saturation > 0.02 else 0.08)), value * (0.74 ** -way) * (1 - 0.02 * way * way)
        else:
            rich, light = saturation * (1 - 0.28 * way), value + (1 - value) * 0.42 * way
        result.append(tuple(round(v * 255) for v in colorsys.hsv_to_rgb(new, min(rich, 1.0), min(light, 1.0))) + (base[3],))
    return result  # type: ignore[return-value]


# --------------------------------------------------------------------------------------------------------------------------
# PNG


def png(picture: Picture) -> bytes:
    """With a list of colors when there are few enough of them, which makes a small file."""
    colors = sorted(set(picture.points), key=lambda c: (c[3], c))
    if len(colors) <= 256:
        number = {c: i for i, c in enumerate(colors)}
        data = bytes(number[c] for c in picture.points)
        raw = b"".join(b"\0" + data[y * picture.width:(y + 1) * picture.width] for y in range(picture.height))
        kind, extra = 3, _chunk(b"PLTE", bytes(v for c in colors for v in c[:3]))
        if see_through := [c[3] for c in colors if c[3] < 255]:
            extra += _chunk(b"tRNS", bytes(see_through))  # They come first.
    else:
        data = bytes(v for c in picture.points for v in c)
        raw = b"".join(b"\0" + data[y * picture.width * 4:(y + 1) * picture.width * 4] for y in range(picture.height))
        kind, extra = 6, b""
    return b"\x89PNG\r\n\x1a\n" + _chunk(b"IHDR", struct.pack(">IIBBBBB", picture.width, picture.height, 8, kind, 0, 0, 0)) + extra + _chunk(b"IDAT", zlib.compress(raw, 9)) + _chunk(b"IEND", b"")


def _chunk(kind: bytes, data: bytes) -> bytes:
    return struct.pack(">I", len(data)) + kind + data + struct.pack(">I", zlib.crc32(kind + data))


def read(data: bytes, most: int = 4_000_000) -> Picture:
    if data[:8] != b"\x89PNG\r\n\x1a\n":
        raise NotReadable("It is no PNG file.")
    at, parts, colors, clear, packed = 8, (0,) * 7, b"", b"", b""
    while at + 12 <= len(data):
        size, kind = int.from_bytes(data[at:at + 4], "big"), data[at + 4:at + 8]
        piece = data[at + 8:at + 8 + size]
        at += 12 + size
        if kind == b"IHDR":
            parts = struct.unpack(">IIBBBBB", piece)
        elif kind == b"PLTE":
            colors = piece
        elif kind == b"tRNS":
            clear = piece
        elif kind == b"IDAT":
            packed += piece
    width, height, bits, kind_of, _, _, woven = parts
    if woven or bits == 16 or kind_of not in (0, 2, 3, 4, 6):
        raise NotReadable("It is a kind of PNG that isn't read here: with 16 bits, or interlaced. Save it again as a plain one.")
    if width * height > most:
        raise NotReadable(f"It is {width} by {height} points. This is for small pictures.")
    channels = {0: 1, 2: 3, 3: 1, 4: 2, 6: 4}[kind_of]
    row = (width * channels * bits + 7) // 8
    try:
        raw = zlib.decompressobj().decompress(packed, (row + 1) * height)
    except zlib.error as e:
        raise NotReadable(f"It is damaged: {e}") from None
    if len(raw) < (row + 1) * height:
        raise NotReadable("It is damaged: it ends too early.")
    step, before, points = max(channels * bits // 8, 1), bytearray(row), []
    for y in range(height):
        how, line = raw[y * (row + 1)], bytearray(raw[y * (row + 1) + 1:(y + 1) * (row + 1)])
        _undo(how, line, before, step)
        before = line
        if bits < 8:
            values: Sequence[int] = [line[x * bits // 8] >> (8 - bits - x * bits % 8) & (1 << bits) - 1 for x in range(width)]
        else:
            values = line
        if kind_of == 3:
            points += [(*colors[v * 3:v * 3 + 3], clear[v] if v < len(clear) else 255) for v in values]
        elif kind_of == 0:
            most_value = (1 << bits) - 1
            gone = int.from_bytes(clear, "big") if clear else -1
            points += [(v * 255 // most_value,) * 3 + (0 if v == gone else 255,) for v in values]
        elif kind_of == 2:
            gone_color = tuple(clear[1::2]) if clear else None
            points += [(*c, 0 if c == gone_color else 255) for i in range(0, row, 3) for c in [tuple(values[i:i + 3])]]
        elif kind_of == 4:
            points += [(values[i],) * 3 + (values[i + 1],) for i in range(0, row, 2)]
        else:
            points += [tuple(values[i:i + 4]) for i in range(0, row, 4)]
    return Picture(width, height, [c if c[3] else CLEAR for c in points])


def _undo(how: int, line: bytearray, before: bytearray, step: int) -> None:
    """A row is stored as its difference with what is next to it."""
    if how == 1:
        for i in range(step, len(line)):
            line[i] = line[i] + line[i - step] & 255
    elif how == 2:
        for i, up in enumerate(before):
            line[i] = line[i] + up & 255
    elif how == 3:
        for i, up in enumerate(before):
            line[i] = line[i] + ((line[i - step] if i >= step else 0) + up) // 2 & 255
    elif how == 4:
        for i, up in enumerate(before):
            left, corner = (line[i - step], before[i - step]) if i >= step else (0, 0)
            guess = left + up - corner
            a, b, c = abs(guess - left), abs(guess - up), abs(guess - corner)
            line[i] = line[i] + (left if a <= b and a <= c else up if b <= c else corner) & 255


def enlarged(picture: Picture, times: int, behind: tuple[Color, Color] = ((86, 92, 104, 255), (96, 102, 114, 255)), lines: tuple[int, int] = (0, 0)) -> Picture:
    """For looking at: each point as a square, on a board of two grays that shows what is see-through. `lines` is the size of one frame."""
    wide, rows = picture.width * times, []
    for y in range(picture.height):
        row: list[Color] = []
        for x in range(picture.width):
            c = picture.points[y * picture.width + x]
            back = behind[(x // 4 + y // 4) % 2]
            row += [c if c[3] == 255 else tuple(round((a * c[3] + b * (255 - c[3])) / 255) for a, b in zip(c[:3], back)) + (255,)] * times  # type: ignore[list-item]
        rows += [list(row) for _ in range(times)]
    line: Color = (60, 64, 74, 255)
    if lines[0]:
        for x in range(0, wide, lines[0] * times):
            for row in rows:
                row[x] = line
        for y in range(0, len(rows), lines[1] * times):
            rows[y] = [line] * wide
    return Picture(wide, len(rows), [c for row in rows for c in row])


# --------------------------------------------------------------------------------------------------------------------------
# Figures in 3D: x to the right, y up, z towards who looks


def add(a: Point, b: Point, times: float = 1.0) -> Point:
    return a[0] + b[0] * times, a[1] + b[1] * times, a[2] + b[2] * times


def between(a: Point, b: Point, share: float) -> Point:
    return a[0] + (b[0] - a[0]) * share, a[1] + (b[1] - a[1]) * share, a[2] + (b[2] - a[2]) * share


def turned(p: Point, x: float = 0.0, y: float = 0.0, z: float = 0.0, around: Point = (0.0, 0.0, 0.0)) -> Point:
    """Turned by angles in radians: first around z, then around x, then around y."""
    a, b, c = p[0] - around[0], p[1] - around[1], p[2] - around[2]
    if z:
        a, b = a * math.cos(z) - b * math.sin(z), a * math.sin(z) + b * math.cos(z)
    if x:
        b, c = b * math.cos(x) - c * math.sin(x), b * math.sin(x) + c * math.cos(x)
    if y:
        a, c = a * math.cos(y) + c * math.sin(y), c * math.cos(y) - a * math.sin(y)
    return a + around[0], b + around[1], c + around[2]


class Figure:
    """What is to be drawn. `group` keeps apart what should have a line between it, such as an arm in front of a body."""

    def __init__(self) -> None:
        self.parts: list[tuple[Any, ...]] = []
        self.dots: list[tuple[Any, ...]] = []

    def limb(self, material: str, a: Point, b: Point, wide: float, wide_end: float | None = None, group: str = "", cut: bool = False) -> None:
        """Round at both ends. With `cut` it stops flat at the second one, as the hem of a skirt."""
        self.parts.append(("limb", material, group or material, a, b, wide, wide if wide_end is None else wide_end, cut))

    def ball(self, material: str, center: Point, radii: float | Point, group: str = "", x: float = 0.0, y: float = 0.0, z: float = 0.0, floor: bool = False) -> None:
        """With `floor` there is nothing of it below y = 0, so it lies flat on the ground."""
        size = (radii,) * 3 if isinstance(radii, (int, float)) else radii
        axes = tuple(turned(axis, x, y, z) for axis in ((1.0, 0.0, 0.0), (0.0, 1.0, 0.0), (0.0, 0.0, 1.0)))
        self.parts.append(("ball", material, group or material, center, size, axes, floor))

    def flat(self, material: str, corners: Iterable[Point], group: str = "") -> None:
        """A flat piece with three or more corners, seen from both sides."""
        self.parts.append(("flat", material, group or material, tuple(corners)))

    def box(self, material: str, center: Point, size: Point, group: str = "", y: float = 0.0, x: float = 0.0, z: float = 0.0) -> None:
        a, b, c = (s / 2 for s in size)
        corners = [turned(add(center, (i * a, j * b, k * c)), x, y, z, center) for i in (-1, 1) for j in (-1, 1) for k in (-1, 1)]
        for side in ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)):
            self.flat(material, [corners[i] for i in side], group)

    def dot(self, value: Color, at: Point, faces: Point, wide: int = 1, high: int = 1, aside: Point | None = None) -> None:
        """Points of one color, such as an eye. Only there when that side is turned to who looks, and nothing is in front.
        `aside` is its place when seen from the side: an eye lies further back there than it really is."""
        self.dots.append((at, aside or at, faces, value, wide, high))

    def take(self, other: "Figure") -> None:
        self.parts += other.parts
        self.dots += other.dots

    def moved(self, change: Any) -> "Figure":
        """The same with every place changed by a function. Balls keep how they are turned."""
        new = Figure()
        for part in self.parts:
            if part[0] == "limb":
                new.parts.append((*part[:3], change(part[3]), change(part[4]), *part[5:]))
            elif part[0] == "ball":
                zero = change((0.0, 0.0, 0.0))
                new.parts.append((*part[:3], change(part[3]), part[4], tuple(add(change(axis), zero, -1.0) for axis in part[5]), part[6]))
            else:
                new.parts.append((*part[:3], tuple(map(change, part[3]))))
        zero = change((0.0, 0.0, 0.0))
        new.dots = [(change(at), change(aside), add(change(faces), zero, -1.0), *rest) for at, aside, faces, *rest in self.dots]
        return new


_LIGHT = (-0.42, 0.68, 0.60)  # From above on the left, as in most games.
_STEPS = (-0.25, 0.18, 0.80)


def draw(figure: Figure, materials: dict[str, list[Color]], width: int, height: int, *, scale: float = 1.0, turn: float = 0.0, tilt: float = 0.0, feet: tuple[float, float] | None = None, outline: str = "dark") -> Picture:
    """`turn` is how far the figure is turned to the right, `tilt` how much it is seen from above. `feet` is where (0, 0, 0) comes."""
    middle, ground = feet or (width / 2, height - 1.0)
    cos_turn, sin_turn, cos_tilt, sin_tilt = math.cos(turn), math.sin(turn), math.cos(tilt), math.sin(tilt)

    def way(p: Point) -> Point:  # A direction, as who looks sees it.
        x, z = p[0] * cos_turn + p[2] * sin_turn, p[2] * cos_turn - p[0] * sin_turn
        return x, p[1] * cos_tilt - z * sin_tilt, z * cos_tilt + p[1] * sin_tilt

    def place(p: Point) -> Point:
        x, y, z = way(p)
        return middle + x * scale, ground - y * scale, z * scale

    depth = [-1e9] * (width * height)
    tone: list[tuple[str, int]] = [("", 0)] * (width * height)
    groups = [""] * (width * height)

    def put(index: int, z: float, normal: Point, material: str, group: str, small: bool) -> None:
        if z <= depth[index]:
            return
        depth[index], groups[index] = z, group
        light = normal[0] * _LIGHT[0] + normal[1] * _LIGHT[1] + normal[2] * _LIGHT[2]
        level = sum(light > step for step in _STEPS)
        count = len(materials[material])
        level = level - 4 + count
        tone[index] = (material, max(0, min(level, count - 2 if small else count - 1)))

    for kind, material, group, *rest in figure.parts:
        if kind == "limb":
            a, b, wide, wide_end = place(rest[0]), place(rest[1]), max(rest[2] * scale, 0.6), max(rest[3] * scale, 0.2 if rest[3] < 0.5 else 0.6)
            most = max(wide, wide_end)
            along = (b[0] - a[0], b[1] - a[1])
            length = along[0] ** 2 + along[1] ** 2
            last = 1.0 + (0.3 / math.sqrt(length) if rest[4] and length > 1e-6 else 1e9)
            small = most < 1.6
            for y in range(max(0, math.floor(min(a[1], b[1]) - most)), min(height, math.ceil(max(a[1], b[1]) + most) + 1)):
                for x in range(max(0, math.floor(min(a[0], b[0]) - most)), min(width, math.ceil(max(a[0], b[0]) + most) + 1)):
                    px, py = x + 0.5, y + 0.5
                    share = ((px - a[0]) * along[0] + (py - a[1]) * along[1]) / length if length > 1e-6 else 0.0 if a[2] > b[2] else 1.0
                    if share > last:
                        continue
                    share = max(0.0, min(1.0, share))
                    r = wide + (wide_end - wide) * share
                    dx, dy = px - a[0] - along[0] * share, py - a[1] - along[1] * share
                    away = dx * dx + dy * dy
                    if away <= r * r:
                        up = math.sqrt(r * r - away)
                        put(y * width + x, a[2] + (b[2] - a[2]) * share + up, (dx / r, -dy / r, up / r), material, group, small)
        elif kind == "ball":
            center, radii = place(rest[0]), [r * scale for r in rest[1]]
            axes = [way(axis) for axis in rest[2]]
            m = [[sum(axis[i] * axis[j] / (r * r) for axis, r in zip(axes, radii)) for j in range(3)] for i in range(3)]
            most, small = max(radii), max(radii) < 1.6
            # A row of one or two points at the top of a large ball looks like a mistake.
            across, high = (reach - 0.22 if reach > 2.5 else reach for reach in (math.sqrt(sum((axis[i] * r) ** 2 for axis, r in zip(axes, radii))) for i in (0, 1)))
            for y in range(max(0, math.floor(center[1] - most)), min(height, math.ceil(center[1] + most) + 1)):
                for x in range(max(0, math.floor(center[0] - most)), min(width, math.ceil(center[0] + most) + 1)):
                    dx, dy = x + 0.5 - center[0], center[1] - y - 0.5
                    if abs(dx) > across or abs(dy) > high:
                        continue
                    half = m[0][2] * dx + m[1][2] * dy
                    under = half * half - m[2][2] * (m[0][0] * dx * dx + 2 * m[0][1] * dx * dy + m[1][1] * dy * dy - 1)
                    if under >= 0:
                        dz = (-half + math.sqrt(under)) / m[2][2]
                        if rest[3] and (ground - y - 0.5) * cos_tilt + (center[2] + dz) * sin_tilt < 0:
                            continue
                        n = [m[i][0] * dx + m[i][1] * dy + m[i][2] * dz for i in range(3)]
                        size = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2) or 1.0
                        put(y * width + x, center[2] + dz, (n[0] / size, n[1] / size, n[2] / size), material, group, small)
        else:
            corners = [place(p) for p in rest[0]]
            for one, two in zip(corners[1:], corners[2:]):
                _triangle(corners[0], one, two, width, height, lambda i, z, n: put(i, z, n, material, group, False))

    picture = Picture(width, height)
    for i, (material, level) in enumerate(tone):
        if not material:
            continue
        x, y = i % width, i // width
        # A line where something else is well in front of it.
        for j, there in ((i - 1, x > 0), (i + 1, x < width - 1), (i - width, y > 0), (i + width, y < height - 1)):
            if there and groups[j] and groups[j] != groups[i] and depth[j] > depth[i] + 1.1:
                level = max(0, min(level - 1, len(materials[material]) - 3))
                break
        picture.points[i] = materials[material][level]
    for at, aside, faces, value, wide, high in figure.dots:
        x, y, z = place(between(at, aside, sin_turn * sin_turn))
        if way(faces)[2] < 0.25:
            continue
        wide, high = max(1, round(wide * scale)), max(1, round(high * scale))
        left, top = math.floor(x - (wide - 1) / 2), math.floor(y - (high - 1) / 2)
        for i in range(wide):
            for j in range(high):
                if 0 <= left + i < width and 0 <= top + j < height and depth[(top + j) * width + left + i] <= z + 2.2 * scale and groups[(top + j) * width + left + i]:
                    picture.put(left + i, top + j, value)
    if outline != "none":
        around(picture, None if outline == "dark" else color(outline))
    return picture


def _triangle(a: Point, b: Point, c: Point, width: int, height: int, put: Any) -> None:
    area = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    if abs(area) < 1e-6:
        return
    u, v = (b[0] - a[0], a[1] - b[1], b[2] - a[2]), (c[0] - a[0], a[1] - c[1], c[2] - a[2])
    n = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    size = math.sqrt(sum(i * i for i in n)) * (1 if n[2] >= 0 else -1) or 1.0
    normal = (n[0] / size, n[1] / size, n[2] / size)
    for y in range(max(0, math.floor(min(a[1], b[1], c[1]))), min(height, math.ceil(max(a[1], b[1], c[1])) + 1)):
        for x in range(max(0, math.floor(min(a[0], b[0], c[0]))), min(width, math.ceil(max(a[0], b[0], c[0])) + 1)):
            px, py = x + 0.5, y + 0.5
            s = ((px - a[0]) * (c[1] - a[1]) - (py - a[1]) * (c[0] - a[0])) / area
            t = ((b[0] - a[0]) * (py - a[1]) - (b[1] - a[1]) * (px - a[0])) / area
            if s >= -1e-6 and t >= -1e-6 and s + t <= 1.000001:
                put(y * width + x, a[2] + s * (b[2] - a[2]) + t * (c[2] - a[2]), normal)


def around(picture: Picture, value: Color | None) -> None:
    """A line around everything. Without a color it is a very dark tone of what is next to it, which is softer than black."""
    new = {}
    for y in range(picture.height):
        for x in range(picture.width):
            if picture.get(x, y)[3]:
                continue
            near = [c for c in (picture.get(x, y + 1), picture.get(x - 1, y), picture.get(x + 1, y), picture.get(x, y - 1)) if c[3]]
            if near:
                new[x, y] = value or _very_dark(min(near, key=sum))
    for (x, y), c in new.items():
        picture.put(x, y, c)


def _very_dark(c: Color) -> Color:
    hue, saturation, value = colorsys.rgb_to_hsv(*(v / 255 for v in c[:3]))
    # Only a few of them, or every shade has a line of its own.
    hue = round(hue * 6) / 6 if saturation > 0.15 else 0.68
    return tuple(round(v * 255) for v in colorsys.hsv_to_rgb(hue % 1.0, 0.5, 0.2)) + (255,)  # type: ignore[return-value]
