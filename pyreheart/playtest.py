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

PACKAGE = "Test package 46"
FILE_NAME = "playtest-46"  # the name of the file the findings of this package are kept in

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
        "Animals",
        (
            "Deer d, elk e, boars b, ibex i, hares h, foxes f, lynx l, owls o, rats r, pheasants p.",
            "Ibex and lynx on a pine ridge, elk in wet hollows, owls in an ancient forest, rats at bones and graves.",
            "They flee when you come close; when one deer takes fright, the herd runs. A pheasant bursts up.",
            "Press L on one: what it is and what it does. Too many, too few? Do they show well?",
        ),
    ),
    PlayTest(
        "A day of animals",
        (
            "At dawn and dusk herds go down to the water to drink; boars wallow on the bank.",
            "Around noon the deer lie down under the trees. At night they sleep and the owls are about.",
            "A fox or a lynx stalks a hare and runs it down. What is left (%) draws the crows.",
            "Wait (.) for a few hours near water or on a ridge and watch. Does it feel alive?",
        ),
    ),
    PlayTest(
        "Birds and crows",
        (
            "Walk under the trees: now and then birds (v) fly up from the crowns.",
            "Crows (c) circle the gallows tree and the graves, and later the monsters you slew.",
            "They fly off when you come close. Bats (^) circle a cave mouth at dusk and night.",
            "When a monster walks under birds out of sight: Birds take flight, and where.",
        ),
    ),
    PlayTest(
        "Silence",
        (
            "Near the monsters there are no animals at all. Does the silence warn you?",
        ),
    ),
    PlayTest(
        "Trails under trees",
        (
            "Walk along a trail under the crowns. Near you it now shows, also under the edge of a crown.",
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
