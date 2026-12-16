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

PACKAGE = "Test package 53"
FILE_NAME = "playtest-53"  # the name of the file the findings of this package are kept in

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
        "Sight 12",
        (
            "By day you now see 12 cells everywhere, in the open and under the trees.",
            "Mist, heavy rain and the cloud forest make it smaller. Does 12 feel right?",
            "A calm monster notices you only at 9: you see it first. Did you?",
            "Crossbow and bows reach 12 now. The fireball still reaches 8.",
        ),
    ),
    PlayTest(
        "Crowns and V",
        (
            "Walk under trees: in your sight the crowns are a haze, their edges see-through.",
            "Walk on: behind you the crowns close again.",
            "Hold V: all crowns are gone. Where you have been you see the floor, grey.",
            "Let go of V: the crowns are back. It takes no time.",
        ),
    ),
    PlayTest(
        "Into the jungle",
        (
            "You start in the jungle: press Enter there now. Try several regions.",
            "Six kinds: deep, river, drowned, cloud forest, broken and karst jungle.",
            "Under the roof it is twilight, brown leaf litter; green where light falls.",
            "Look (L) at the trees: kapok with plank roots, fig, palms, tree fern.",
            "Rivers are brown with sandbanks, still pools black.",
        ),
    ),
    PlayTest(
        "Karst",
        (
            "Find a karst jungle (its name shows on the world map).",
            "Grey pinnacles block sight; round sinkholes of black water lie in it.",
            "Too many pinnacles, too few, or good?",
        ),
    ),
    PlayTest(
        "Jungle life",
        (
            "Animals: tapir, peccary, agouti, ocelot, jaguar, caiman, monkeys, macaws.",
            "Out of sight the howler monkeys roar where birds would fly up.",
            "Vultures circle the dead, not crows.",
            "Monsters: shrike, knell, fevered and swollen. Same fight, other look.",
        ),
    ),
    PlayTest(
        "Night and rain",
        (
            "At night (W to wait) fungi glow under the roof, fireflies blink in gaps.",
            "When it rains, it pours in the gaps and only drips under the roof.",
        ),
    ),
    PlayTest(
        "Into the swamp",
        (
            "Find a swamp on the world map, along big rivers and lakes in the south.",
            "Seven kinds: ghost forest, reed sea, cypress, peat and palm swamp, flood plain, quaking bog.",
            "Each has its own water: black, dark green, blue-grey, grey, brown.",
            "Does it move calmly enough (papyrus in the wind, duckweed drifting)?",
        ),
    ),
    PlayTest(
        "Swamp ground",
        (
            "Sucking mud is three times as slow; you see it by its sheen.",
            "Papyrus hides you and what is behind it, and is slow.",
            "Floating mats carry you over deep water; cypress knees are slow.",
            "Old trackways of planks are quick, but in the open.",
        ),
    ),
    PlayTest(
        "Duckweed",
        (
            "In a cypress swamp duckweed covers the water.",
            "Further than 3 cells you cannot tell how deep it is; close by, deep shows as a dark hole.",
            "Where anyone waded it is torn open, and closes slowly: a track.",
            "Is this fair and not too frustrating, but felt?",
        ),
    ),
    PlayTest(
        "Swamp gas",
        (
            "In peat and cypress swamps gas bubbles up out of the mud.",
            "Throw a fireball (1) near a vent: it flares up around it.",
            "A torch or lantern does not light it.",
        ),
    ),
    PlayTest(
        "Wisps",
        (
            "At night pale wisps wander over the water.",
            "They back away from you, and gather over the dead.",
        ),
    ),
    PlayTest(
        "Swamp life",
        (
            "Frogs call at the water's edge (a note sign, now and then).",
            "Near anything that moves they fall silent; out of sight you read where.",
            "Animals: sitatunga, hippo, shoebill, heron, otter, crocodile, turtle, water snake.",
            "Monsters: Kept (k, pack) and Wick (w), with fevered and swollen.",
        ),
    ),
    PlayTest(
        "Leeches",
        (
            "Wade through swamp water or mud: now and then leeches cling to you.",
            "The YOU panel then says Leeches. They take 1 life now and then, never your last.",
            "Wait a turn (.) on firm ground: you pull them off.",
            "Felt, but fair?",
        ),
    ),
    PlayTest(
        "Into the mangrove",
        (
            "Find a mangrove on the coast of the south (its name shows on the world map).",
            "Four kinds: creek maze, tidal fringe, river mouth, salt flats.",
            "Red mangroves stand on cages of stilt roots: you see through, you cannot walk or shoot through.",
            "The water is grey-green; at a river mouth it is silty.",
        ),
    ),
    PlayTest(
        "The tide",
        (
            "The panel says when the tide is high or low next (also on the world map).",
            "Wait (W) a few hours and watch the water come and go. Only the water moves.",
            "At high tide creeks are too deep; at low tide you cross on the mud or an oyster bar.",
            "Standing in water that turns deep, you can wade out, not further in.",
        ),
    ),
    PlayTest(
        "Mangrove life",
        (
            "At low tide fiddler crabs sit on the mud: red dots.",
            "Near anything that moves they go down their holes; out of sight you read where.",
            "Animals: scarlet ibis, proboscis monkey, flying fox, sea cow, heron, otter, crocodile.",
            "Monsters: Robber (r, a big crab, pack) and Drummer (D), with fevered and swollen.",
        ),
    ),
    PlayTest(
        "Mangrove night",
        (
            "At night, wade through water: a glowing wake follows you, and the monsters too.",
            "Fireflies blink in the crowns along the creeks.",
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
