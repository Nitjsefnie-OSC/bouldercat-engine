"""Makes the files of a release of Bouldercat Engine, for .github/workflows/engine.yml. See docs/engine/releasing.md.

    python3 tools/release_engine.py pack <executable> --tag engine-4.8-1 --part editor --system windows-x86_64 --output out
    python3 tools/release_engine.py pin <folder with the archives> --tag engine-4.8-1     # writes engine/downloads.json
    python3 tools/release_engine.py unpack <folder with the archives>   # as if they were downloaded, to try a draft
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from bouldercat.engine import ENGINE, SOURCE, STATE, fetch  # noqa: E402
from bouldercat.result import REPO  # noqa: E402

PARTS = ("editor", "template")
SYSTEMS = ("linux-x86_64", "windows-x86_64")
URL = "https://github.com/laaielichter/bouldercat-engine/releases/download"


def stem(tag: str, part: str, system: str) -> str:
    return f"bouldercat-{tag}-{part}-{system}"


def executable(tag: str, part: str, system: str) -> str:
    return stem(tag, part, system) + (".exe" if system.startswith("windows") else "")


def licenses(system: str) -> dict[str, bytes]:
    found = {"LICENSE.txt": REPO / "LICENSE", "licenses/godot.txt": SOURCE / "LICENSE.txt", "licenses/godot-third-party.txt": SOURCE / "COPYRIGHT.txt"}
    found["licenses/streamline-headers.txt"] = REPO / "licenses/streamline-headers.txt"
    if system.startswith("windows"):
        found["licenses/mimalloc.txt"] = REPO / "licenses/mimalloc.txt"
    return {name: path.read_bytes() for name, path in found.items()}


ABOUT = """Bouldercat Engine ({tag}, {part}, {system})
Based on Godot 4.8. An independent project, not made, endorsed or supported by the Godot Foundation.
https://github.com/laaielichter/bouldercat-engine

A game made with this has to include the texts in the folder "licenses".
"""


def pack(binary: Path, tag: str, part: str, system: str, output: Path) -> Path:
    """The same files always give the same archive, so that anybody can compare."""
    output.mkdir(parents=True, exist_ok=True)
    archive = output / (stem(tag, part, system) + ".zip")
    content = {executable(tag, part, system): binary.read_bytes(), "README.txt": ABOUT.format(tag=tag, part=part, system=system).encode(), **licenses(system)}
    with zipfile.ZipFile(archive, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for name, data in content.items():
            entry = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            entry.compress_type, entry.create_system = zipfile.ZIP_DEFLATED, 3
            entry.external_attr = (0o100755 if data is content[executable(tag, part, system)] else 0o100644) << 16
            z.writestr(entry, data)
    return archive


def pin(folder: Path, tag: str) -> None:
    target = ENGINE / "downloads.json"
    listed = json.loads(target.read_text(encoding="utf-8"))
    listed["tag"] = tag
    for part in PARTS:
        listed[part] = {}
        for system in SYSTEMS:
            archive = folder / (stem(tag, part, system) + ".zip")
            listed[part][system] = {"url": f"{URL}/{tag}/{archive.name}", "sha512": hashlib.sha512(archive.read_bytes()).hexdigest(), "executable": executable(tag, part, system)}
    target.write_text(json.dumps(listed, indent=1) + "\n", encoding="utf-8")


def unpack(folder: Path) -> None:
    listed = json.loads((ENGINE / "downloads.json").read_text(encoding="utf-8"))
    for part in PARTS:
        for system, wanted in listed[part].items():
            archive = folder / wanted["url"].rpartition("/")[2]
            fetch({**wanted, "url": archive.resolve().as_uri()}, STATE / "bouldercat" / listed["tag"] / f"{part}-{system}", "engine/downloads.json")


def main() -> None:
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    p = commands.add_parser("pack")
    p.add_argument("binary", type=Path)
    p.add_argument("--part", choices=PARTS, required=True)
    p.add_argument("--system", choices=SYSTEMS, required=True)
    p.add_argument("--output", type=Path, required=True)
    p.add_argument("--tag", required=True)
    p = commands.add_parser("pin")
    p.add_argument("folder", type=Path)
    p.add_argument("--tag", required=True)
    commands.add_parser("unpack").add_argument("folder", type=Path)
    a = parser.parse_args()
    if a.command == "pack":
        print(pack(a.binary, a.tag, a.part, a.system, a.output))
    elif a.command == "pin":
        pin(a.folder, a.tag)
    else:
        unpack(a.folder)


if __name__ == "__main__":
    main()
