"""The creatures on a local map: the player and the monsters.

A *kind* of creature is what all wolves share: their name, their letter,
how long a step takes them and how far they see. A *creature* is one wolf:
where it stands, how fast it is right now and what it is up to.

How long an action takes depends on two things: the action itself (its
cost in ticks at normal speed, see timeline.py) and the speed of the
creature. There are three speeds, each a percentage: moving, attacking and
casting. At 100 an action takes its normal time, at 200 half of it, at 50
twice as long. Spells that hasten or slow, and later items, change these
percentages; nothing else has to know about them.

Every creature has *life*. A blow takes some of it away; a creature without
life is dead. What is left of a dead monster is a *corpse*: it stays where
the monster fell.
"""

from dataclasses import dataclass, field
from enum import Enum

from pyreheart.game.timeline import TICKS_PER_BEAT


class Speed(Enum):
    """The three things a creature can be fast or slow at."""

    MOVE = "move"
    ATTACK = "attack"
    CAST = "cast"


class Mood(Enum):
    """What a monster is up to."""

    WANDERING = "wanders"  # it has not seen the player, or lost them
    HUNTING = "hunts you"  # it sees the player and comes for them
    SEARCHING = "searches"  # it lost sight of the player and goes where it last saw them


@dataclass(frozen=True)
class Kind:
    """What all creatures of one kind have in common."""

    name: str
    letter: str
    colour: tuple[int, int, int]
    step_ticks: int  # how long one step takes at normal speed; 100 is the player's step
    sight: int = 0  # how many cells far it sees in full daylight
    night_sight: int = 0  # ... and in the darkest night
    life: int = 1  # how much life it has when it is unhurt
    # Its blow from close by: what it is called ("The wolf bites you."), how
    # long it takes at normal speed, and how much life it takes: at least, at most.
    blow: str = "hits"
    blow_ticks: int = TICKS_PER_BEAT
    damage: tuple[int, int] = (1, 1)


# These numbers are a first guess. They are tuned at the end of the combat
# trial, when a test bot has fought the whole fight a few hundred times.
# The player strikes with a sword: two blows fell a wolf, five or six a troll.
PLAYER = Kind("You", "@", (255, 255, 255), step_ticks=TICKS_PER_BEAT, life=40, blow="hit", damage=(6, 9))
# A wolf is fast and sees well in the dark; its bite is quick and light.
WOLF = Kind(
    "Wolf", "w", (214, 222, 238), step_ticks=60, sight=18, night_sight=14,
    life=12, blow="bites", blow_ticks=80, damage=(2, 4),
)  # fmt: skip
# A troll is slow and half blind at night; it takes a lot and hits hard.
TROLL = Kind(
    "Troll", "T", (226, 186, 120), step_ticks=150, sight=14, night_sight=7,
    life=40, blow="hits", blow_ticks=150, damage=(4, 7),
)  # fmt: skip


def _normal_speeds() -> dict[Speed, int]:
    return {speed: 100 for speed in Speed}


@dataclass(eq=False)
class Creature:
    """One creature on the local map. Two creatures are never "equal": each is itself."""

    kind: Kind
    x: int
    y: int
    # How fast it moves, attacks and casts, in percent of normal.
    speed: dict[Speed, int] = field(default_factory=_normal_speeds)
    # How much life it has left. Left out, it is unhurt: as much as its kind has.
    life: int | None = None

    # --- what goes on in the head of a monster (see minds.py) ---
    mood: Mood = Mood.WANDERING
    last_seen: tuple[int, int] | None = None  # where it last saw the player
    path: list[tuple[int, int]] = field(default_factory=list)  # the cells it means to walk

    def __post_init__(self) -> None:
        if self.life is None:
            self.life = self.kind.life

    @property
    def is_player(self) -> bool:
        return self.kind is PLAYER

    @property
    def is_alive(self) -> bool:
        return self.life > 0

    @property
    def place(self) -> tuple[int, int]:
        return self.x, self.y

    def ticks_for(self, ticks_at_normal_speed: int, speed: Speed) -> int:
        """How long an action takes this creature: its normal cost, at the creature's speed."""
        return max(1, round(ticks_at_normal_speed * 100 / self.speed[speed]))

    @property
    def step_ticks(self) -> int:
        """How long one step takes this creature right now."""
        return self.ticks_for(self.kind.step_ticks, Speed.MOVE)

    @property
    def blow_ticks(self) -> int:
        """How long one blow from close by takes this creature right now."""
        return self.ticks_for(self.kind.blow_ticks, Speed.ATTACK)

    def sight_in(self, daylight: float) -> float:
        """How many cells far this creature sees in this much daylight (0.0 night to 1.0 day)."""
        daylight = min(max(daylight, 0.0), 1.0)
        return self.kind.night_sight + (self.kind.sight - self.kind.night_sight) * daylight**2

    def next_to(self, x: int, y: int) -> bool:
        """True when (x, y) is one of the eight cells around this creature."""
        return max(abs(self.x - x), abs(self.y - y)) == 1


@dataclass(frozen=True)
class Corpse:
    """What is left of a dead monster: it lies where the monster fell."""

    kind: Kind
    x: int
    y: int

    @property
    def place(self) -> tuple[int, int]:
        return self.x, self.y
