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

PACKAGE = "Test package 42"
FILE_NAME = "playtest-42"  # the name of the file the findings of this package are kept in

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
        "Aim the crossbow",
        (
            "Find a monster and press F: a crosshair appears on the nearest monster, with a line to it.",
            "Move the crosshair with the arrow keys or the mouse. Tab jumps to the next monster.",
            "F again, Enter or a click shoots at the crosshair. So F twice shoots at once.",
            (
                "Put the crosshair behind a tree trunk: it turns red and the shot is refused. "
                "Esc or Backspace lowers the aim."
            ),
            "Does aiming feel good? Is the crosshair with its line too quiet, too loud or good?",
        ),
    ),
    PlayTest(
        "Aim the fireball",
        (
            "Press 1: the crosshair shows in orange the nine cells the ball of fire will burst on.",
            "Move it so the burst takes two monsters at once, then press 1 again, Enter or click.",
            "Throw one at empty ground next to a monster too.",
            "Are the orange cells too quiet, too loud or good?",
        ),
    ),
    PlayTest(
        "Reach of a chant",
        (
            "Find the violet s with the three wolves and let it begin a chant.",
            "A soft haze over the ground shows how far the chant carries.",
            "Step out of the haze before the chant is done: its slowness should not reach you.",
            "Is the haze too quiet, too loud or good? Can you tell where it ends?",
        ),
    ),
    PlayTest(
        "Sun and shadows",
        (
            "Walk into a forest in the morning (the game starts at 08:00) and look at the shadows of the trees.",
            (
                "Leave with Backspace, wait on the world map with the . key until about noon, and go "
                "in again. Do the same for the evening."
            ),
            (
                "The shadows should point west in the morning, north and short at noon, and east in the "
                "evening. The light side of a crown turns along."
            ),
            "Are the shadows too dark, too light or good? Does the game stutter when they move?",
        ),
    ),
    PlayTest(
        "Messages and log",
        (
            "The messages stand at the top of the map, in the middle, the newest lowest with an arrow.",
            "Walk to the top edge of a forest: the messages should move to the bottom of the map.",
            (
                "Press M after a fight: the message log opens. Scroll back with Up, Page Up or the "
                "mouse wheel. M or Esc closes it."
            ),
            "Words for fire, blood and chants have a colour of their own. C turns those colours off and on.",
            "Can you read the messages on every ground? Do they hide something you wanted to see?",
        ),
    ),
    PlayTest(
        "Cursor in notes",
        (
            "Type a few words here on the right.",
            "Left and Right move the cursor through your text. Home and End jump to its ends.",
            "Type in the middle of a word, and take a letter away with Backspace and with Delete.",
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
