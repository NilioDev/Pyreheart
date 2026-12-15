"""The one place where the game tells what happens in it.

The rules of the game do not know about sound, and later not about music,
achievements or anything else that reacts to the game. They only *publish*
what happens: "the landscape changed", "night fell". Whoever wants to react
*subscribes* to the kind of event it cares about. That way sound can be
added, changed or left out without touching the rules.

The game publishes ``LandscapeChanged``, ``NightFell``, ``DayBroke`` and
``WeatherChanged``, and on a local map ``ArrivedOnLocalMap``,
``CombatStarted``, ``CombatEnded`` and ``BlowLanded``. ``BossPhaseChanged``
is one the design names; it is defined now so that sound can be built and
tested against it, and the game starts publishing it when bosses exist.
"""

from collections.abc import Callable
from dataclasses import dataclass

from pyreheart.worldgen.biomes import Biome


@dataclass(frozen=True)
class LandscapeChanged:
    """The player walked into another kind of landscape."""

    biome: Biome
    mountain_pass: bool = False  # True in a pass through the mountains


@dataclass(frozen=True)
class NightFell:
    """The sun went down."""


@dataclass(frozen=True)
class DayBroke:
    """The sun came up."""


@dataclass(frozen=True)
class WeatherChanged:
    """One kind of weather around the player got stronger or weaker, started or stopped.

    ``kind`` is one of WEATHER_KINDS. ``strength`` runs from 0.0 (it stopped)
    to 1.0 (as hard as it gets), in tenths. The weather can change because
    time passes, and because the player walks into other weather.
    """

    kind: str
    strength: float


WEATHER_KINDS = ("rain", "snow", "hail", "wind", "mist", "sandstorm", "thunder")


@dataclass(frozen=True)
class CombatStarted:
    """A fight began."""


@dataclass(frozen=True)
class CombatEnded:
    """The fight is over."""


@dataclass(frozen=True)
class ArrivedOnLocalMap:
    """The player arrived on a local map, or starts again on it: nothing of an earlier fight lies there."""


@dataclass(frozen=True)
class BlowLanded:
    """A blow from close by landed on a local map.

    ``attacker`` and ``target`` are the creatures; ``from_place`` and
    ``at_place`` are the cells where they stood when it landed. ``killed``
    is True when the target died of it. ``shot`` is True when it was a
    shot from afar: an arrow or a bolt flew from the one to the other.
    ``sweep`` is True when it was part of a sweep (see ``SweepMade``).
    """

    attacker: object
    target: object
    from_place: tuple[int, int]
    at_place: tuple[int, int]
    damage: int
    killed: bool = False
    shot: bool = False
    sweep: bool = False


@dataclass(frozen=True)
class HeavyBlowLanded:
    """A heavy blow came down on a local map, on these cells. It may have hit nobody.

    For everyone it did hit, a ``BlowLanded`` follows.
    """

    attacker: object
    cells: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class FireballBurst:
    """A ball of fire flew from the one place to the other and burst there.

    ``cells`` are the cells of the blast, the one where it landed first.
    ``burning`` are those of them whose ground burns on afterwards. For
    everyone the blast hit, a ``Burned`` follows.
    """

    thrower: object
    from_place: tuple[int, int]
    at_place: tuple[int, int]
    cells: tuple[tuple[int, int], ...]
    burning: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class GasFlared:
    """Swamp gas that bubbled up at ``vent`` caught fire and burst: a blast of flame like a ball of fire.

    ``cells`` are the cells of the blast; ``burning`` those of them that burn on a while.
    For everyone the blast hit, a ``Burned`` follows.
    """

    vent: tuple[int, int]
    cells: tuple[tuple[int, int], ...]
    burning: tuple[tuple[int, int], ...]


@dataclass(frozen=True)
class Burned:
    """Fire took life from a creature that stood on ``at_place``.

    ``blast`` is True when it was the blast of a ball of fire, and False
    when the creature was alight. ``killed`` is True when it died of it.
    """

    target: object
    at_place: tuple[int, int]
    damage: int
    killed: bool = False
    blast: bool = False


@dataclass(frozen=True)
class SweepMade:
    """Someone swung a weapon all the way round, standing on ``from_place``.

    For everyone it hit, a ``BlowLanded`` with ``sweep`` True follows.
    """

    attacker: object
    from_place: tuple[int, int]


@dataclass(frozen=True)
class PotionDrunk:
    """Someone standing on ``at_place`` drank a healing potion, and got ``healed`` life back."""

    drinker: object
    at_place: tuple[int, int]
    healed: int


@dataclass(frozen=True)
class Bled:
    """A creature that bleeds lost life, standing on ``at_place``. ``killed`` is True when it died of it."""

    target: object
    at_place: tuple[int, int]
    damage: int
    killed: bool = False


@dataclass(frozen=True)
class ChantBegan:
    """A creature began to chant a spell, standing on ``at_place``. Until it is done, the spell does nothing."""

    caster: object
    spell: object
    at_place: tuple[int, int]


@dataclass(frozen=True)
class ChantBroken:
    """A chant was broken before it was done: the spell is lost. ``part_done`` is how far it was, 0.0 to 1.0."""

    caster: object
    spell: object
    at_place: tuple[int, int]
    part_done: float


@dataclass(frozen=True)
class SpellWorked:
    """A chant was done and its spell works, on these creatures. ``targets`` is empty when it found nobody."""

    caster: object
    spell: object
    at_place: tuple[int, int]
    targets: tuple


@dataclass(frozen=True)
class SpellWoreOff:
    """A spell on a creature wore off. The creature stands on ``at_place``."""

    target: object
    spell: object
    at_place: tuple[int, int]


@dataclass(frozen=True)
class BossPhaseChanged:
    """A main boss entered a phase of its fight. Phases count from 1."""

    boss: str
    phase: int


class EventBus:
    """Passes every published event on to whoever subscribed to its kind."""

    def __init__(self) -> None:
        self._handlers: dict[type, list[Callable]] = {}

    def subscribe(self, kind: type, handler: Callable) -> None:
        """Call ``handler(event)`` for every event of this kind from now on."""
        self._handlers.setdefault(kind, []).append(handler)

    def publish(self, event: object) -> None:
        """Tell every subscriber of this kind of event, in the order they subscribed."""
        for handler in self._handlers.get(type(event), []):
            handler(event)
