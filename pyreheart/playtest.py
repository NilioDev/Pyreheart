"""The test list of this build: what to try in the game, and what the tester found.

Every test package comes with a list of tests. The tester plays each of them,
marks it as good or as a problem, and writes down what they found. The list
is shown in the game (see ui/playtest_screen.py) and can be copied as plain
text, to paste it where the build is talked about.

What the tester marked and wrote is kept in a small file in the folder of
the user, so it is still there when the game is started again. A list of
another package starts empty.

For a new test package: change PACKAGE, FILE_NAME and TESTS below.
"""

import json
import os
import sys
from dataclasses import dataclass
from pathlib import Path

PACKAGE = "Test package 43"
FILE_NAME = "playtest-43"  # the name of the file the findings of this package are kept in

OPEN, GOOD, PROBLEM = "open", "good", "problem"
STATUSES = (OPEN, GOOD, PROBLEM)  # in the order one key walks through them
NOTES_AT_MOST = 400  # characters of findings for one test: what fits on the screen


@dataclass(frozen=True)
class PlayTest:
    """One thing to try in the game."""

    title: str
    steps: tuple[str, ...]  # what to do and what to look at, one thing at a time
    counts: bool = True  # False: only a place to write, with nothing to mark


TESTS = (
    PlayTest(
        "Forest characters",
        (
            "Walk into four or five forests in different parts of the world.",
            (
                "The panel at the bottom right names the kind of forest: Mixed forest, Pine ridge, "
                "Wet hollow, Open wood or Ancient forest."
            ),
            "Do they feel like different places? Is one too dull, or too busy?",
        ),
    ),
    PlayTest(
        "Hills and water",
        (
            "Slopes are lighter on the side of the sun. Where the ground drops away there is a black edge.",
            "Rocks lie at the foot of a drop. You cannot walk over a drop or a rock.",
            "Wade through shallow water and a brook: a step takes longer. Deep water stops you.",
            "Cross a river at the stepping stones. Does the water flow? Is there mist early in the morning?",
        ),
    ),
    PlayTest(
        "Plants",
        (
            "Look at the forest floor: ferns, moss, heather, tall grass and brambles.",
            "Walk through brambles: a step takes twice as long. The other plants do not slow you.",
            "Are the plants too quiet, too busy or good? Can you still see the monsters between them?",
        ),
    ),
    PlayTest(
        "Trees",
        (
            (
                "The game starts on the first day of spring: the oaks, beeches and birches are still bare. "
                "Their boughs run out from the trunk in a haze of twigs."
            ),
            "From the third day of spring they are in leaf: wait a few days on the world map with the . key.",
            "Every crown has its own green and shape. Can you tell the trees apart in a dense forest?",
        ),
    ),
    PlayTest(
        "Game trails",
        (
            "Find a trail: a band of brown, trodden earth. The panel says Game trail when you stand on it.",
            "Follow one: it leads to the camp, the ruin, a place with a story, or over the edge of the map.",
            "A step on a trail takes a little less time than on the forest floor.",
            "Is a trail easy to follow? Too quiet, too loud or good?",
        ),
    ),
    PlayTest(
        "Places of a story",
        (
            (
                "Every forest has one to three: gallows tree, stone circle, old graves, burnt hut, cave mouth, "
                "battlefield, drowned chapel, totems, plague pit, statue, well, struck tree or dolmen."
            ),
            "Bones lie near every camp, on the side you come from. Do they warn you in time?",
            "Can you tell what a place is without the panel? Which one did you like most, or least?",
        ),
    ),
    PlayTest(
        "Other findings",
        (
            "Anything else you want to tell.",
            "A moment you did not understand what happened or why you lost life.",
            "Something that looked wrong, or the game stopping by itself.",
        ),
        counts=False,
    ),
)


@dataclass
class Progress:
    """What the tester marked and wrote, for every test of a list."""

    statuses: list[str]
    notes: list[str]

    @classmethod
    def new(cls, tests: tuple[PlayTest, ...]) -> "Progress":
        return cls([OPEN] * len(tests), [""] * len(tests))


def done(tests: tuple[PlayTest, ...], progress: Progress) -> tuple[int, int]:
    """Return how many tests are marked good or problem, and how many there are to mark."""
    counting = [status for test, status in zip(tests, progress.statuses) if test.counts]
    return sum(status != OPEN for status in counting), len(counting)


def report(tests: tuple[PlayTest, ...], progress: Progress, package: str = PACKAGE) -> str:
    """Return the whole list as plain text: every test with its mark and what was found."""
    marked, to_mark = done(tests, progress)
    lines = [f"Pyreheart, {package}: {marked} of {to_mark} tests done"]
    for number, (test, status, notes) in enumerate(zip(tests, progress.statuses, progress.notes), start=1):
        notes = " ".join(notes.split())
        if test.counts:
            lines.append(f"{number}. {test.title}: {status}" + (f". {notes}" if notes else ""))
        else:
            lines.append(f"{test.title}: {notes or '-'}")
    return "\n".join(lines)


def user_folder() -> Path:
    """The folder where the game keeps the files of this user."""
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or str(Path.home())
    else:
        base = os.environ.get("XDG_DATA_HOME") or str(Path.home() / ".local" / "share")
    return Path(base) / "pyreheart"


def save(progress: Progress, path: Path, package: str = PACKAGE) -> bool:
    """Keep the progress in a file. Returns False when the file could not be written."""
    kept = {"package": package, "statuses": progress.statuses, "notes": progress.notes}
    try:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(kept, indent=1), encoding="utf-8")
    except OSError:
        return False
    return True


def load(tests: tuple[PlayTest, ...], path: Path, package: str = PACKAGE) -> Progress:
    """Return the progress kept in a file, or an empty one when there is none that fits this list."""
    try:
        kept = json.loads(path.read_text(encoding="utf-8"))
        statuses, notes = kept["statuses"], kept["notes"]
        fits = (
            kept["package"] == package
            and len(statuses) == len(notes) == len(tests)
            and all(status in STATUSES for status in statuses)
            and all(isinstance(note, str) for note in notes)
        )
    except (OSError, ValueError, KeyError, TypeError):
        return Progress.new(tests)
    return Progress(list(statuses), list(notes)) if fits else Progress.new(tests)
