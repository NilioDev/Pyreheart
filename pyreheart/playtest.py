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

PACKAGE = "Test package 40"
FILE_NAME = "playtest-40"  # the name of the file the findings of this package are kept in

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
        "Crossbow",
        (
            "Walk into a forest and find a monster.",
            "F shoots, and reloads when the crossbow is empty. Tab aims at another monster.",
            (
                "Shoot at a monster behind a tree trunk and at one behind a bush: the trunk should "
                "stop the bolt, the bush should not."
            ),
            "Is the bolt in flight too quiet, too loud or good?",
        ),
    ),
    PlayTest(
        "Fireball",
        (
            "Key 1 throws a ball of fire at the monster you aim at.",
            (
                "It hits nine cells and the ground burns for four beats. Stand in the fire once: "
                "you should burn too."
            ),
            "After a throw it takes a while before the next one is ready.",
            "Are the ball and the burning ground too quiet, too loud or good?",
        ),
    ),
    PlayTest(
        "Sweep",
        (
            "Let two or three wolves come next to you and press 2.",
            "The sweep should hit all of them and make them bleed for a few beats.",
            "Are the sweep and the bleeding too quiet, too loud or good?",
        ),
    ),
    PlayTest(
        "Shaman",
        (
            "The violet s walks with the wolves. When it chants, a ring fills around it in three beats.",
            "Hit or shoot it before the ring is full: the chant should break.",
            "Let one chant finish too: the wolves get faster or you get slower.",
            "Are the ring, the haste and the slowness too quiet, too loud or good?",
        ),
    ),
    PlayTest(
        "Potions",
        (
            "Get hurt and press Q. A potion gives 20 life and you carry three.",
            "The bottles next to your life bar should go dim one by one.",
            "With full life you should keep the potion.",
            "Is the glow of a potion too quiet, too loud or good?",
        ),
    ),
    PlayTest(
        "The camp",
        (
            "Find the campfire with the troll and the two archers.",
            "The troll raises its club and the ground under the blow turns red. Step aside before it lands.",
            "The archers shoot from afar and step back when you come close.",
            "Are the campfire and the warning for the club too quiet, too loud or good?",
        ),
    ),
    PlayTest(
        "Fall and try again",
        (
            "Let the monsters win once. The screen should say that you have fallen.",
            (
                "Press Enter: you start again in the same forest, with full life, three potions "
                "and all monsters back."
            ),
        ),
    ),
    PlayTest(
        "Clear the forest",
        (
            (
                "Beat all nine monsters of one forest: the three wolves with their shaman, the camp, "
                "and the two loose wolves."
            ),
            "After the last one the game should say: No monster is left in this forest.",
        ),
    ),
    PlayTest(
        "A night",
        (
            "On the world map the . key waits an hour. The game starts at 08:00.",
            "Walk into a forest after dark. You should see the campfire and burning ground from afar.",
            "After this night: should monsters see your lantern from afar?",
        ),
    ),
    PlayTest(
        "Tree crowns",
        (
            (
                "Look at the crowns of the trees. The game starts on the first day of spring, so oaks, "
                "beeches and birches are still bare."
            ),
            "Pines and spruces show the new look at once.",
            "Do the crowns look good, also with a monster or yourself under them?",
        ),
    ),
    PlayTest(
        "Messages",
        (
            "Read the messages while you play. Every message should fit on its row.",
            "Write down any text that is cut off, unclear or reads strangely.",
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
