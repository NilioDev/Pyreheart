"""The wild life of a local map: deer, boars, hares, foxes, crows and birds.

A forest is not empty. Deer graze in the open in herds, boars root in the
undergrowth, a hare sits in the grass and a fox goes after it. Crows circle
the dead tree of a gallows, and small birds sit hidden in the crowns.

The animals live apart from the fight: they are not on the timeline, nobody
hunts them and they leave nothing behind. They move along with the time the
player's actions take (``Wildlife.pass_time``). What they do tells the
player something:

- They keep away from the monsters. Where a forest is silent, something
  waits there.
- They flee from whoever comes close, the player and the monsters alike.
- Birds fly up when anyone walks under them. Birds that fly up out of
  sight are a warning: something moves there (``BIRDS_FLY_UP``).

Which animals live in a region comes with its character, and how many with
the season; when they are about comes with the hour (``ANIMALS``,
``ANIMALS_OF``). Everything is left to the dice of the map, so the same
game goes the same way.
"""

from dataclasses import dataclass, field, replace

import numpy as np

from pyreheart.local.landscape import Character
from pyreheart.local.local_map import WATER, Ground, LocalMap
from pyreheart.local.places import BATTLEFIELD, GALLOWS, GRAVES, PLAGUE_PIT, STRUCK_TREE

# The parts of the day (see sun.py).
DAWN, DAY, DUSK, NIGHT = "dawn", "day", "dusk", "night"
SPRING, SUMMER, AUTUMN, WINTER = range(4)


@dataclass(frozen=True)
class AnimalKind:
    """One kind of animal."""

    name: str
    letter: str
    colour: tuple[int, int, int]
    group: tuple[int, int]  # how many walk together: at least, at most
    shy: int  # it flees from anyone who comes this close, in cells
    walk_ticks: int  # how long a calm step takes; a calm animal often stands still
    run_ticks: int  # ... and a step in flight
    about: frozenset  # the parts of the day it is about; the rest of the day it rests
    open_ground: bool  # True when it keeps to the open, False when it keeps under the crowns
    winter_colour: tuple[int, int, int] | None = None  # its coat in winter, for a kind that turns white
    hunts: str | None = None  # the kind it goes after


DEER = AnimalKind(
    "Deer", "d", (176, 132, 84), group=(3, 6), shy=7, walk_ticks=300, run_ticks=60,
    about=frozenset((DAWN, DAY, DUSK)), open_ground=True,
)  # fmt: skip
BOAR = AnimalKind(
    "Boar", "b", (124, 98, 78), group=(2, 4), shy=5, walk_ticks=250, run_ticks=70,
    about=frozenset((DUSK, NIGHT, DAWN, DAY)), open_ground=False,
)  # fmt: skip
HARE = AnimalKind(
    "Hare", "h", (164, 150, 126), group=(1, 1), shy=6, walk_ticks=350, run_ticks=40,
    about=frozenset((DAWN, DUSK, NIGHT)), open_ground=True, winter_colour=(214, 214, 206),
)  # fmt: skip
FOX = AnimalKind(
    "Fox", "f", (200, 112, 52), group=(1, 1), shy=7, walk_ticks=200, run_ticks=50,
    about=frozenset((DAWN, DUSK, NIGHT)), open_ground=False, hunts="Hare",
)  # fmt: skip
ANIMALS = (DEER, BOAR, HARE, FOX)

# How many groups of every kind live in a region of every character, in summer.
ANIMALS_OF = {
    Character.MIXED: {DEER: 2, BOAR: 2, HARE: 3, FOX: 1},
    Character.PINE_RIDGE: {DEER: 1, BOAR: 0, HARE: 2, FOX: 1},
    Character.WET_HOLLOW: {DEER: 1, BOAR: 3, HARE: 1, FOX: 1},
    Character.OPEN_WOOD: {DEER: 3, BOAR: 1, HARE: 4, FOX: 2},
    # Deep in the old forest it is quiet: few animals, and those keep away.
    Character.ANCIENT: {DEER: 0, BOAR: 1, HARE: 0, FOX: 1},
}
# The share of those groups there is in every season.
IN_SEASON = {SPRING: 1.0, SUMMER: 1.0, AUTUMN: 0.8, WINTER: 0.5}

ROOSTS = {  # how many hidden flocks of small birds sit in the crowns, by character
    Character.MIXED: 10, Character.PINE_RIDGE: 6, Character.WET_HOLLOW: 12,
    Character.OPEN_WOOD: 10, Character.ANCIENT: 3,
}  # fmt: skip
ROOSTS_IN_WINTER = 0.5
FLUSH_REACH = 3  # birds fly up when anyone comes this close
BIRDS_IN_A_FLOCK = (3, 6)
# Crows circle the dead and the bones of these places.
CROW_PLACES = frozenset((GALLOWS, BATTLEFIELD, GRAVES, PLAGUE_PIT, STRUCK_TREE))
CROWS = (3, 5)
CROWS_FLY_AT = 7  # the crows fly off when anyone comes this close to their place
CROW = AnimalKind(
    "Crow", "c", (74, 74, 92), group=CROWS, shy=CROWS_FLY_AT, walk_ticks=0, run_ticks=0,
    about=frozenset((DAWN, DAY, DUSK)), open_ground=True,
)  # fmt: skip
BIRD_COLOUR = (150, 140, 120)

KEEP_FROM_MONSTERS = 22  # no animal starts this close to a monster: where it is silent, something waits
KEEP_FROM_ARRIVAL = 8  # nor right where the player arrives
HERD_KEEPS_WITHIN = 3  # how far from each other a herd stands
HOME_RANGE = 10  # a calm animal wanders no further than this from where it started
STANDS_STILL = 0.6  # the chance that a calm animal stays where it is, when its moment comes
FLEES_FOR = 600  # ticks an animal keeps fleeing after it lost sight of what scared it
# What birds that fly up out of sight tell the player, with the way they go.
BIRDS_FLY_UP = "Birds take flight, {way}."
WAYS = {
    (0, -1): "north", (1, -1): "north-east", (1, 0): "east", (1, 1): "south-east",
    (0, 1): "south", (-1, 1): "south-west", (-1, 0): "west", (-1, -1): "north-west",
}  # fmt: skip
HEARD_WITHIN = 30  # birds that fly up further than this from the player are not noticed


@dataclass
class Animal:
    """One animal on a local map."""

    kind: AnimalKind
    x: int
    y: int
    home: tuple[int, int]
    group: int  # the animals of a herd share this number
    ticks: int = 0  # ticks it has had but not used for a step yet
    scared: int = 0  # ticks it keeps fleeing
    away_from: tuple[int, int] | None = None  # what it flees from

    @property
    def place(self) -> tuple[int, int]:
        return (self.x, self.y)


@dataclass
class Flight:
    """Birds that fly up: from a cell, away the way they go. The screen shows them fly off."""

    x: int
    y: int
    way: tuple[int, int]
    birds: int
    crows: bool = False
    number: int = 0  # every flight of a map has its own number, so the screen can tell them apart


@dataclass
class Circle:
    """Crows that circle above a place with a story, until someone comes too close."""

    x: int
    y: int
    crows: int
    gone: bool = False


@dataclass
class Wildlife:
    """All the animals of one local map, and the birds above it."""

    animals: list[Animal] = field(default_factory=list)
    roosts: list[tuple[int, int]] = field(default_factory=list)  # hidden flocks of birds in the crowns
    circles: list[Circle] = field(default_factory=list)
    flights: list[Flight] = field(default_factory=list)  # the birds that flew up during the last action
    flown: int = 0  # how many flights there were on this map
    _seen_at: dict = field(default_factory=dict)  # where every mover was at the last action

    def animal_at(self, x: int, y: int) -> Animal | None:
        for animal in self.animals:
            if animal.x == x and animal.y == y:
                return animal
        return None

    def pass_time(self, local: LocalMap, movers: dict, ticks: int, part_of_day: str, dice) -> list[Flight]:
        """Let ``ticks`` ticks go by. ``movers`` are the player and the monsters: {who: (x, y)}.

        Returns the birds that flew up in that time.
        """
        self.flights = []
        moved = [place for who, place in movers.items() if self._seen_at.get(who) != place]
        self._seen_at = dict(movers)
        movers = list(movers.values())
        for place in moved:
            self._flush_roosts(place, dice)
        for place in movers:
            self._flush_crows(place, dice)
        taken = set(movers) | {animal.place for animal in self.animals}
        for animal in list(self.animals):
            self._live(animal, local, movers, ticks, part_of_day, taken, dice)
        return self.flights

    # ----- Birds -----

    def _flush_roosts(self, place: tuple[int, int], dice) -> None:
        x, y = place
        for roost in list(self.roosts):
            if max(abs(roost[0] - x), abs(roost[1] - y)) <= FLUSH_REACH:
                self.roosts.remove(roost)
                self._fly(roost, away_from=place, birds=int(dice.integers(*BIRDS_IN_A_FLOCK, endpoint=True)))

    def _flush_crows(self, place: tuple[int, int], dice) -> None:
        x, y = place
        for circle in self.circles:
            if not circle.gone and max(abs(circle.x - x), abs(circle.y - y)) <= CROWS_FLY_AT:
                circle.gone = True
                self._fly((circle.x, circle.y), away_from=place, birds=circle.crows, crows=True)

    def _fly(self, start: tuple[int, int], away_from: tuple[int, int], birds: int, crows: bool = False) -> None:
        way = (_sign(start[0] - away_from[0]), _sign(start[1] - away_from[1]))
        if way == (0, 0):
            way = (0, -1)
        self.flown += 1
        self.flights.append(Flight(start[0], start[1], way, birds, crows, self.flown))

    # ----- Animals -----

    def _live(self, animal: Animal, local: LocalMap, movers, ticks: int, part_of_day: str, taken: set, dice) -> None:
        kind = animal.kind
        danger = _nearest(animal.place, movers, kind.shy)
        if danger is None and kind.hunts is None:
            danger = _nearest(animal.place, [a.place for a in self.animals if a.kind.hunts == kind.name], kind.shy)
        if danger is not None:
            animal.away_from, animal.scared = danger, FLEES_FOR
        animal.ticks += ticks
        while True:
            fleeing = animal.scared > 0 and animal.away_from is not None
            pace = kind.run_ticks if fleeing else kind.walk_ticks
            if animal.ticks < pace:
                return
            animal.ticks -= pace
            if fleeing:
                animal.scared -= pace
                step = _step_away(animal, local, taken)
            elif part_of_day not in kind.about or dice.random() < STANDS_STILL:
                continue
            else:
                step = self._wander(animal, local, taken, dice)
            if step is None:
                if fleeing and _at_the_edge(animal, local):
                    self.animals.remove(animal)  # it fled out of the region
                    taken.discard(animal.place)
                    return
                continue
            taken.discard(animal.place)
            animal.x, animal.y = step
            taken.add(step)

    def _wander(self, animal: Animal, local: LocalMap, taken: set, dice) -> tuple[int, int] | None:
        """A calm step: a hunter goes after its prey, a herd keeps together, everyone stays near home."""
        kind = animal.kind
        goal = None
        if kind.hunts is not None:
            prey = [a.place for a in self.animals if a.kind.name == kind.hunts]
            goal = _nearest(animal.place, prey, HOME_RANGE * 2)
        if goal is None:
            herd = [a.place for a in self.animals if a.group == animal.group and a is not animal]
            if herd and _distance(animal.place, _middle(herd)) > HERD_KEEPS_WITHIN:
                goal = _middle(herd)
            elif _distance(animal.place, animal.home) > HOME_RANGE:
                goal = animal.home
        steps = [cell for cell in _around(animal.place) if _can_step(local, animal, cell, taken)]
        if not steps:
            return None
        if goal is not None:
            return min(steps, key=lambda cell: _distance(cell, goal))
        liked = [cell for cell in steps if _likes(local, animal.kind, cell)]
        choices = liked or steps
        return choices[int(dice.integers(len(choices)))]


def wildlife_of(local: LocalMap, monsters: list, season: int, dice) -> Wildlife:
    """The animals and the birds of a local map when the player arrives."""
    wild = Wildlife()
    character = Character(local.character)
    free = _free_ground(local, monsters)
    share = IN_SEASON[season]
    group = 0
    for kind, groups in ANIMALS_OF[character].items():
        for _ in range(int(round(groups * share))):
            ground = free & (local.canopy < 0 if kind.open_ground else local.canopy >= 0)
            cells = np.argwhere(ground) if ground.any() else np.argwhere(free)
            if not len(cells):
                break
            x, y = (int(value) for value in cells[int(dice.integers(len(cells)))])
            count = int(dice.integers(kind.group[0], kind.group[1], endpoint=True))
            group += 1
            for n in range(count):
                place = (x, y) if n == 0 else _near_free(free, x, y, dice)
                if place is None:
                    break
                free[place] = False
                colour_kind = kind
                if season == WINTER and kind.winter_colour is not None:
                    colour_kind = _in_winter_coat(kind)
                wild.animals.append(Animal(colour_kind, *place, home=(x, y), group=group))
    trunks = np.argwhere(local.ground == Ground.TRUNK)
    roosts = int(round(ROOSTS[character] * (ROOSTS_IN_WINTER if season == WINTER else 1.0)))
    if len(trunks):
        for index in dice.choice(len(trunks), size=min(roosts, len(trunks)), replace=False):
            wild.roosts.append((int(trunks[index][0]), int(trunks[index][1])))
    for place in local.places:
        if place.kind in CROW_PLACES:
            wild.circles.append(Circle(place.x, place.y, int(dice.integers(CROWS[0], CROWS[1], endpoint=True))))
    return wild


def _in_winter_coat(kind: AnimalKind) -> AnimalKind:
    return replace(kind, colour=kind.winter_colour)


def _free_ground(local: LocalMap, monsters: list) -> np.ndarray:
    """Where an animal may start: open, dry ground, away from the monsters, the arrival and the edge."""
    free = local.walkable & ~np.isin(local.ground, list(WATER))
    free[:4, :] = free[-4:, :] = free[:, :4] = free[:, -4:] = False
    xs, ys = np.indices(free.shape)
    for x, y in [monster.place for monster in monsters] + ([local.camp] if local.camp else []):
        free &= np.hypot(xs - x, ys - y) > KEEP_FROM_MONSTERS
    ax, ay = local.arrival
    free &= np.hypot(xs - ax, ys - ay) > KEEP_FROM_ARRIVAL
    return free


def _near_free(free: np.ndarray, x: int, y: int, dice) -> tuple[int, int] | None:
    for _ in range(20):
        cell = (x + int(dice.integers(-2, 3)), y + int(dice.integers(-2, 3)))
        if 0 <= cell[0] < free.shape[0] and 0 <= cell[1] < free.shape[1] and free[cell]:
            return cell
    return None


def _likes(local: LocalMap, kind: AnimalKind, cell: tuple[int, int]) -> bool:
    under_a_crown = local.canopy[cell] >= 0
    return under_a_crown != kind.open_ground


def _can_step(local: LocalMap, animal: Animal, cell: tuple[int, int], taken: set) -> bool:
    x, y = cell
    if not local.inside(x, y) or cell in taken or not local.can_stand(x, y):
        return False
    if local.ground[cell] in WATER and animal.kind is not BOAR:
        return False
    return not local.squeezes(animal.x, animal.y, x, y)


def _step_away(animal: Animal, local: LocalMap, taken: set) -> tuple[int, int] | None:
    steps = [cell for cell in _around(animal.place) if _can_step(local, animal, cell, taken)]
    if not steps:
        return None
    best = max(steps, key=lambda cell: _distance(cell, animal.away_from))
    if _distance(best, animal.away_from) < _distance(animal.place, animal.away_from):
        return None
    return best


def _at_the_edge(animal: Animal, local: LocalMap) -> bool:
    return min(animal.x, animal.y, local.width - 1 - animal.x, local.height - 1 - animal.y) <= 1


def _around(place: tuple[int, int]) -> list[tuple[int, int]]:
    x, y = place
    return [(x + dx, y + dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


def _nearest(place: tuple[int, int], others: list, within: int) -> tuple[int, int] | None:
    near = [other for other in others if _distance(place, other) <= within]
    return min(near, key=lambda other: _distance(place, other)) if near else None


def _distance(first: tuple[int, int], second: tuple[int, int]) -> float:
    return float(np.hypot(first[0] - second[0], first[1] - second[1]))


def _middle(places: list) -> tuple[int, int]:
    return (round(sum(p[0] for p in places) / len(places)), round(sum(p[1] for p in places) / len(places)))


def _sign(value: int) -> int:
    return int(value > 0) - int(value < 0)


def birds_fly_up(way: str) -> str:
    """What the player is told when birds fly up out of sight."""
    return BIRDS_FLY_UP.format(way=way)


def way_from(start: tuple[int, int], end: tuple[int, int]) -> str:
    """The way from one place to another, in words: north, south-east, ..."""
    return WAYS.get((_sign(end[0] - start[0]), _sign(end[1] - start[1])), "nearby")
