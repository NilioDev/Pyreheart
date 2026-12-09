"""Copies the Klankwerk sound engine into the game.

Klankwerk lives as a web page: an ``index.html`` with a ``js`` folder next to
it. The game needs the engine, the instruments and the moods, but not the
page itself. This script copies those files to ``sound/klankwerk/`` and
writes down the order in which they must be loaded.

Run from the repository root:

    python tools/import_klankwerk.py <folder with index.html> --version <label>

Run it again whenever Klankwerk has changed; the old copy is replaced.
"""

import argparse
import json
import re
import shutil
from pathlib import Path

TARGET = Path(__file__).resolve().parent.parent / "sound" / "klankwerk"
# The page's own code: buttons, sliders, the Sound lab. The game has no page.
PAGE_ONLY = ("js/app.js",)


def scripts_in_order(page: str) -> list[str]:
    """Return the script files a page loads, in the order it loads them."""
    return re.findall(r'<script src="([^"]+)"', page)


def import_klankwerk(source: Path, version: str, target: Path = TARGET) -> list[str]:
    """Copy Klankwerk from ``source`` to ``target``; return the files copied."""
    page = (source / "index.html").read_text(encoding="utf-8")
    files = [name for name in scripts_in_order(page) if name not in PAGE_ONLY]
    if not files:
        raise SystemExit(f"{source / 'index.html'} loads no scripts: is this Klankwerk?")
    if target.exists():
        shutil.rmtree(target)
    for name in files:
        (target / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source / name, target / name)
    order = {"version": version, "files": files}
    (target / "load-order.json").write_text(json.dumps(order, indent=2) + "\n", encoding="utf-8")
    return files


def main() -> None:
    parser = argparse.ArgumentParser(description="Copy the Klankwerk sound engine into the game.")
    parser.add_argument("source", type=Path, help="the folder that holds Klankwerk's index.html")
    parser.add_argument("--version", required=True, help="a label for this copy, such as a date")
    arguments = parser.parse_args()
    files = import_klankwerk(arguments.source, arguments.version)
    print(f"Copied {len(files)} files of Klankwerk {arguments.version} to {TARGET}")


if __name__ == "__main__":
    main()
