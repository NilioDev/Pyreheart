"""The one place where the game tells what happens in it.

The rules of the game do not know about sound, and later not about music,
achievements or anything else that reacts to the game. They only *publish*
what happens: "the landscape changed", "night fell". Whoever wants to react
*subscribes* to the kind of event it cares about. That way sound can be
added, changed or left out without touching the rules.

The game publishes ``LandscapeChanged``, ``NightFell``, ``DayBroke`` and
``WeatherChanged``. The events of a fight (a fight begins, a boss enters a
new phase) are the ones the design names. They are defined now so that
sound can be built and tested against them; the game starts publishing
them when combat exists.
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
