"""Who is next: everyone and everything on one timeline.

The game is played turn by turn: the player does one thing, the others do
theirs, and the game waits for the player again. But not every action takes
equally long. A step of a wolf is quicker than a step of the player, a step
of a troll is slower. So between two turns of the player a wolf sometimes
acts twice, and a troll sometimes not at all.

Time on a local map is counted in *ticks*. A hundred ticks are one *beat*:
the time of one ordinary step of the player. Every action costs a number of
ticks. Whoever acts is busy for that long, and is put back on the timeline
at the moment they are ready again. The one whose moment comes first is next.

Besides creatures the timeline holds *happenings*: things that take place
at a fixed moment, such as the blow of a troll that lands two beats after
he raised his club.

Nothing here is left to chance. When two moments are the same, a happening
comes first, then the player, then the monsters in the order they were put
on the timeline. So when a blow lands "in 2 beats", the player has exactly
two ordinary actions before it lands, and the same game played with the
same keys always goes the same way.
"""

import heapq
from collections.abc import Callable
from enum import IntEnum

TICKS_PER_BEAT = 100


class Rank(IntEnum):
    """Who goes first when two moments on the timeline are the same."""

    HAPPENING = 0
    PLAYER = 1
    MONSTER = 2


class Timeline:
    """The moments at which creatures are ready to act and happenings take place."""

    def __init__(self) -> None:
        self.now = 0  # the tick of the turn that is being taken
        # Every entry is (tick, rank, number, what). The number counts up, so
        # that of two equal moments the one put on the timeline first comes first.
        self._entries: list[tuple[int, int, int, object]] = []
        self._number = 0

    def put(self, what: object, ticks_from_now: int, rank: Rank) -> None:
        """Put a creature or a happening on the timeline, this many ticks after now."""
        if ticks_from_now < 0:
            raise ValueError("nothing can be put on the timeline in the past")
        entry = (self.now + ticks_from_now, int(rank), self._number, what)
        self._number += 1
        heapq.heappush(self._entries, entry)

    def take_next(self) -> object:
        """Take whoever or whatever comes first off the timeline. Time moves on to its moment."""
        tick, _, _, what = heapq.heappop(self._entries)
        self.now = tick
        return what

    def remove(self, what: object) -> None:
        """Take a creature or a happening off the timeline before its moment has come."""
        self._entries = [entry for entry in self._entries if entry[3] is not what]
        heapq.heapify(self._entries)

    def ticks_until(self, what: object) -> int | None:
        """How many ticks from now the moment of this creature or happening comes, if it is waiting."""
        moments = [tick for tick, _, _, waiting in self._entries if waiting is what]
        return min(moments) - self.now if moments else None

    def __len__(self) -> int:
        return len(self._entries)

    def order_ahead(self, count: int, pace: Callable[[object], int | None]) -> list[object]:
        """Return who and what comes next, the first ``count`` of them, without changing anything.

        Nobody knows what a creature will do, so this is a forecast: it
        assumes that every creature keeps acting at its own pace. ``pace``
        tells for a creature how many ticks lie between two of its turns,
        and None for a happening, which takes place only once.
        """
        entries = list(self._entries)
        heapq.heapify(entries)
        order = []
        while entries and len(order) < count:
            tick, rank, number, what = heapq.heappop(entries)
            order.append(what)
            ticks = pace(what)
            if ticks:
                heapq.heappush(entries, (tick + ticks, rank, number, what))
        return order


def beats(ticks: int) -> float:
    """Ticks as beats: 150 ticks are 1.5 beats."""
    return ticks / TICKS_PER_BEAT


def actions_before(ticks: int, ticks_per_action: int = TICKS_PER_BEAT) -> int:
    """How many actions of this length fit before something that takes place in ``ticks`` ticks.

    This is the number a countdown shows. A happening comes before the
    player when their moments are the same, so an action that would end
    exactly at that moment still fits, and the next one does not.
    """
    return max(0, -(-ticks // ticks_per_action))
