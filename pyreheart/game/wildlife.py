"""The wild life of a local map: who lives there, and how they spend the day.

A forest is not empty. Deer and elk graze in herds and go down to the water
to drink at dawn and dusk; in the heat of the day the herd lies down under
the trees. Boars root and wallow in the mud of the bank. Ibex climb the
rocks of a ridge. A fox or a lynx stalks a hare and runs it down for the
last few cells; what it leaves draws the crows. Owls sit in the trees at
night, rats live among the bones and the graves, and bats come out of a cave
at dusk. Crows circle the dead: the places with a story, a kill, and the
monsters the player slew.

The animals live apart from the fight: they are not on the timeline, the
player does not hunt them and they leave no loot. They move along with the
time the player's actions take (``Wildlife.pass_time``). What they do tells
the player something:

- They keep away from the monsters. Where a forest is silent, something
  waits there.
- They flee from whoever comes close, the player and the monsters alike;
  when one of a herd takes fright, the whole herd runs.
- Birds fly up when anyone walks under them. Birds that fly up out of
  sight are a warning: something moves there (``BIRDS_FLY_UP``).

Which animals live in a region comes with its character, how many with the
season, and what they do with the hour (``ANIMALS_OF``, ``about``).
Everything is left to the dice of the map, so the same game goes the same
way.
"""

from dataclasses import dataclass, field, replace

import numpy as np

from pyreheart.local.landscape import MANGROVE_CHARACTERS, SWAMP_CHARACTERS, TROPICAL_CHARACTERS, Character
from pyreheart.local.local_map import WATER, Ground, LocalMap
from pyreheart.local.places import BATTLEFIELD, BONES, CAVE, GALLOWS, GRAVES, PLAGUE_PIT, STRUCK_TREE

# The parts of the day (see sun.py).
DAWN, DAY, DUSK, NIGHT = "dawn", "day", "dusk", "night"
ALWAYS = frozenset((DAWN, DAY, DUSK, NIGHT))
SPRING, SUMMER, AUTUMN, WINTER = range(4)

# Where a kind of animal likes to be.
OPEN, UNDER_TREES, ROCKS, IN_A_TREE, AMONG_BONES = "open", "under trees", "rocks", "in a tree", "among bones"
BY_WATER = "by the water"

# What an animal is doing, as the look key tells it.
GRAZING, FLEEING, DRINKING, RESTING, SLEEPING, STALKING, EATING, WATCHING, WALLOWING = (
    "grazing", "fleeing", "drinking", "resting", "asleep", "stalking", "eating", "keeping watch", "wallowing",
)  # fmt: skip


@dataclass(frozen=True)
class AnimalKind:
    """One kind of animal."""

    name: str
    letter: str
    colour: tuple[int, int, int]
    group: tuple[int, int]  # how many walk together: at least, at most
    shy: int  # it flees from anyone who comes this close, in cells
    walk_ticks: int  # how long a calm step takes; a calm animal often stands still
    run_ticks: int  # ... and a step in flight, or the last rush of a hunt
    about: frozenset  # the parts of the day it is about; the rest of the day it sleeps
    likes: str  # where it likes to be (OPEN, UNDER_TREES, ...)
    winter_colour: tuple[int, int, int] | None = None  # its coat in winter, for a kind that turns white
    hunts: tuple[str, ...] = ()  # the kinds it goes after
    drinks: bool = False  # True when it goes down to the water at dawn and dusk
    rests_at_noon: bool = False  # True when it lies down under the trees in the heat of the day
    flies: bool = False  # True for a bird: it sits still and flies off when someone comes
    calm: str = "grazing"  # what it does when nothing else is going on, as the look key tells it
    bursts_up: bool = False  # True for a ground bird: it sits tight, then bursts up and flies off


DEER = AnimalKind(
    "Deer", "d", (176, 132, 84), group=(3, 6), shy=7, walk_ticks=300, run_ticks=60,
    about=frozenset((DAWN, DAY, DUSK)), likes=OPEN, drinks=True, rests_at_noon=True,
)  # fmt: skip
ELK = AnimalKind(
    "Elk", "e", (128, 98, 70), group=(1, 3), shy=6, walk_ticks=350, run_ticks=70,
    about=frozenset((DAWN, DAY, DUSK)), likes=UNDER_TREES, drinks=True, rests_at_noon=True,
)  # fmt: skip
BOAR = AnimalKind(
    "Boar", "b", (124, 98, 78), group=(2, 4), shy=5, walk_ticks=250, run_ticks=70,
    about=ALWAYS, likes=UNDER_TREES, drinks=True, calm="rooting",
)  # fmt: skip
IBEX = AnimalKind(
    "Ibex", "i", (172, 160, 134), group=(2, 5), shy=8, walk_ticks=300, run_ticks=50,
    about=frozenset((DAWN, DAY, DUSK)), likes=ROCKS,
)  # fmt: skip
HARE = AnimalKind(
    "Hare", "h", (164, 150, 126), group=(1, 1), shy=6, walk_ticks=350, run_ticks=40,
    about=frozenset((DAWN, DUSK, NIGHT)), likes=OPEN, winter_colour=(214, 214, 206),
)  # fmt: skip
FOX = AnimalKind(
    "Fox", "f", (200, 112, 52), group=(1, 1), shy=7, walk_ticks=200, run_ticks=45,
    about=frozenset((DAWN, DUSK, NIGHT)), likes=UNDER_TREES, hunts=("Hare", "Pheasant"), calm="prowling",
)  # fmt: skip
LYNX = AnimalKind(
    "Lynx", "l", (178, 150, 104), group=(1, 1), shy=8, walk_ticks=220, run_ticks=40,
    about=frozenset((DAWN, DUSK, NIGHT)), likes=ROCKS, hunts=("Hare", "Ibex"), calm="prowling",
)  # fmt: skip
OWL = AnimalKind(
    "Owl", "o", (178, 166, 140), group=(1, 1), shy=3, walk_ticks=10**9, run_ticks=10**9,
    about=frozenset((DUSK, NIGHT)), likes=IN_A_TREE, flies=True,
)  # fmt: skip
RAT = AnimalKind(
    "Rat", "r", (120, 108, 96), group=(3, 6), shy=3, walk_ticks=150, run_ticks=35,
    about=ALWAYS, likes=AMONG_BONES, calm="scurrying",
)  # fmt: skip
# A pheasant walks in the grass at the edge of the trees. It sits tight until you are
# almost on it, then bursts up with a clatter of wings.
PHEASANT = AnimalKind(
    "Pheasant", "p", (176, 96, 52), group=(1, 3), shy=2, walk_ticks=250, run_ticks=60,
    about=frozenset((DAWN, DAY, DUSK)), likes=OPEN, calm="pecking", bursts_up=True,
)  # fmt: skip
# The animals of the jungle, in their own colours.
TAPIR = AnimalKind(
    "Tapir", "t", (92, 84, 80), group=(1, 2), shy=6, walk_ticks=320, run_ticks=70,
    about=frozenset((DAWN, DUSK, NIGHT)), likes=UNDER_TREES, drinks=True, calm="browsing",
)  # fmt: skip
PECCARY = AnimalKind(
    "Peccary", "p", (110, 96, 84), group=(4, 8), shy=5, walk_ticks=240, run_ticks=60,
    about=frozenset((DAWN, DAY, DUSK)), likes=UNDER_TREES, drinks=True, calm="rooting",
)  # fmt: skip
AGOUTI = AnimalKind(
    "Agouti", "a", (176, 128, 70), group=(1, 2), shy=6, walk_ticks=300, run_ticks=40,
    about=frozenset((DAWN, DAY, DUSK)), likes=UNDER_TREES, calm="gnawing",
)  # fmt: skip
OCELOT = AnimalKind(
    "Ocelot", "o", (196, 150, 84), group=(1, 1), shy=7, walk_ticks=210, run_ticks=40,
    about=frozenset((DUSK, NIGHT)), likes=UNDER_TREES, hunts=("Agouti",), calm="prowling",
)  # fmt: skip
JAGUAR = AnimalKind(
    "Jaguar", "j", (214, 168, 72), group=(1, 1), shy=9, walk_ticks=220, run_ticks=38,
    about=frozenset((DAWN, DUSK, NIGHT)), likes=BY_WATER, hunts=("Peccary", "Agouti", "Tapir"), calm="prowling",
)  # fmt: skip
# A caiman lies by the water and slides into it when someone comes.
CAIMAN = AnimalKind(
    "Caiman", "c", (104, 112, 76), group=(1, 3), shy=3, walk_ticks=600, run_ticks=80,
    about=ALWAYS, likes=BY_WATER, calm="basking",
)  # fmt: skip
# Howler monkeys sit in the crowns by day. Disturbed, they roar and go off through the roof:
# in the jungle they are the warning that the birds are in a forest.
HOWLER = AnimalKind(
    "Howler monkey", "m", (150, 82, 46), group=(1, 1), shy=4, walk_ticks=10**9, run_ticks=10**9,
    about=frozenset((DAWN, DAY, DUSK)), likes=IN_A_TREE, flies=True,
)  # fmt: skip
MACAW = AnimalKind(
    "Macaw", "v", (220, 60, 48), group=(1, 1), shy=4, walk_ticks=10**9, run_ticks=10**9,
    about=frozenset((DAWN, DAY, DUSK)), likes=IN_A_TREE, flies=True,
)  # fmt: skip
# The animals of the swamp (Niels chose 8 yes). Most of them keep to the water's edge.
SITATUNGA = AnimalKind(
    "Sitatunga", "a", (150, 108, 70), group=(1, 3), shy=7, walk_ticks=320, run_ticks=60,
    about=frozenset((DAWN, DUSK, NIGHT)), likes=BY_WATER, calm="browsing",
)  # fmt: skip
# A hippo lies by the water and wallows in it. It does not attack (yet): it sinks away when someone comes.
HIPPO = AnimalKind(
    "Hippo", "H", (128, 104, 110), group=(1, 3), shy=3, walk_ticks=500, run_ticks=120,
    about=ALWAYS, likes=BY_WATER, calm="wallowing",
)  # fmt: skip
SHOEBILL = AnimalKind(
    "Shoebill", "b", (132, 146, 158), group=(1, 1), shy=4, walk_ticks=900, run_ticks=60,
    about=frozenset((DAWN, DAY, DUSK)), likes=BY_WATER, calm="waiting", bursts_up=True,
)  # fmt: skip
HERON = AnimalKind(
    "Heron", "h", (176, 182, 186), group=(1, 2), shy=6, walk_ticks=700, run_ticks=50,
    about=frozenset((DAWN, DAY, DUSK)), likes=BY_WATER, calm="fishing", bursts_up=True,
)  # fmt: skip
OTTER = AnimalKind(
    "Otter", "o", (112, 86, 62), group=(1, 3), shy=6, walk_ticks=180, run_ticks=40,
    about=frozenset((DAWN, DUSK, NIGHT)), likes=BY_WATER, calm="playing",
)  # fmt: skip
# A crocodile lies by the water and slides into it when someone comes. It does not attack (yet).
CROCODILE = AnimalKind(
    "Crocodile", "c", (96, 108, 70), group=(1, 2), shy=3, walk_ticks=600, run_ticks=80,
    about=ALWAYS, likes=BY_WATER, calm="basking",
)  # fmt: skip
TURTLE = AnimalKind(
    "Turtle", "u", (110, 116, 84), group=(1, 3), shy=3, walk_ticks=900, run_ticks=300,
    about=frozenset((DAY,)), likes=BY_WATER, calm="basking",
)  # fmt: skip
WATER_SNAKE = AnimalKind(
    "Water snake", "s", (84, 96, 64), group=(1, 1), shy=4, walk_ticks=250, run_ticks=60,
    about=ALWAYS, likes=BY_WATER, calm="hunting",
)  # fmt: skip
# The animals of the mangrove (Niels chose 7 yes). Its warning is the fiddler crabs on the mud.
SCARLET_IBIS = AnimalKind(
    "Scarlet ibis", "i", (226, 70, 52), group=(2, 5), shy=6, walk_ticks=500, run_ticks=50,
    about=frozenset((DAWN, DAY, DUSK)), likes=BY_WATER, calm="probing", bursts_up=True,
)  # fmt: skip
PROBOSCIS_MONKEY = AnimalKind(
    "Proboscis monkey", "m", (196, 132, 84), group=(1, 1), shy=4, walk_ticks=10**9, run_ticks=10**9,
    about=frozenset((DAWN, DAY, DUSK)), likes=IN_A_TREE, flies=True,
)  # fmt: skip
# Flying foxes hang in the crowns by day; at dusk they fly off to feed.
FLYING_FOX = AnimalKind(
    "Flying fox", "x", (112, 84, 66), group=(1, 1), shy=3, walk_ticks=10**9, run_ticks=10**9,
    about=frozenset((DAWN, DAY)), likes=IN_A_TREE, flies=True,
)  # fmt: skip
SEA_COW = AnimalKind(
    "Sea cow", "w", (140, 140, 130), group=(1, 2), shy=3, walk_ticks=800, run_ticks=200,
    about=ALWAYS, likes=BY_WATER, calm="grazing",
)  # fmt: skip
ANIMALS = (DEER, ELK, BOAR, IBEX, HARE, FOX, LYNX, OWL, RAT, PHEASANT, TAPIR, PECCARY, AGOUTI, OCELOT, JAGUAR, CAIMAN,
           HOWLER, MACAW, SITATUNGA, HIPPO, SHOEBILL, HERON, OTTER, CROCODILE, TURTLE, WATER_SNAKE,
           SCARLET_IBIS, PROBOSCIS_MONKEY, FLYING_FOX, SEA_COW)

# How many groups of every kind live in a region of every character, in summer.
ANIMALS_OF = {
    Character.MIXED: {DEER: 2, ELK: 1, BOAR: 2, HARE: 3, FOX: 1, OWL: 2, PHEASANT: 1},
    Character.PINE_RIDGE: {DEER: 1, IBEX: 2, HARE: 2, FOX: 1, LYNX: 1, OWL: 1},
    Character.WET_HOLLOW: {DEER: 1, ELK: 2, BOAR: 3, HARE: 1, FOX: 1, OWL: 2, PHEASANT: 1},
    Character.OPEN_WOOD: {DEER: 3, BOAR: 1, HARE: 4, FOX: 2, OWL: 1, PHEASANT: 3},
    # Deep in the old forest it is quiet: few animals, and those keep away. The owls watch.
    Character.ANCIENT: {ELK: 1, BOAR: 1, LYNX: 1, OWL: 4},
    Character.DEEP_JUNGLE: {TAPIR: 1, PECCARY: 2, AGOUTI: 3, OCELOT: 1, JAGUAR: 1, HOWLER: 3, MACAW: 2},
    Character.RIVER_JUNGLE: {TAPIR: 2, PECCARY: 1, AGOUTI: 2, JAGUAR: 1, CAIMAN: 3, HOWLER: 2, MACAW: 3},
    Character.DROWNED_FOREST: {TAPIR: 2, PECCARY: 1, CAIMAN: 3, JAGUAR: 1, HOWLER: 2, MACAW: 1},
    Character.CLOUD_FOREST: {TAPIR: 1, AGOUTI: 2, OCELOT: 1, HOWLER: 2, MACAW: 1, OWL: 1},
    Character.BROKEN_JUNGLE: {PECCARY: 2, AGOUTI: 3, OCELOT: 1, HOWLER: 2, MACAW: 3},
    Character.KARST: {PECCARY: 1, AGOUTI: 2, JAGUAR: 1, HOWLER: 3, MACAW: 2},
    # The swamp. Its warning is the frogs, which fall silent around anything that moves.
    Character.GHOST_FOREST: {HERON: 2, CROCODILE: 2, WATER_SNAKE: 1, TURTLE: 1},
    Character.REED_SEA: {SITATUNGA: 2, HIPPO: 2, SHOEBILL: 1, HERON: 1, CROCODILE: 1, OTTER: 1},
    Character.CYPRESS_SWAMP: {HERON: 2, OTTER: 2, CROCODILE: 2, TURTLE: 2, WATER_SNAKE: 1, HOWLER: 1},
    Character.PEAT_SWAMP: {SITATUNGA: 1, OTTER: 1, WATER_SNAKE: 2, TURTLE: 1, HOWLER: 2},
    Character.PALM_SWAMP: {TAPIR: 2, CAIMAN: 2, HERON: 1, TURTLE: 2, MACAW: 2},
    Character.FLOOD_PLAIN: {SITATUNGA: 3, HIPPO: 1, SHOEBILL: 1, HERON: 2, CROCODILE: 2},
    Character.QUAKING_BOG: {SITATUNGA: 1, SHOEBILL: 1, WATER_SNAKE: 1},
    Character.CREEK_MAZE: {
        HERON: 1, SCARLET_IBIS: 2, OTTER: 1, CROCODILE: 1, PROBOSCIS_MONKEY: 2, FLYING_FOX: 1, SEA_COW: 1,
    },
    Character.TIDAL_FRINGE: {HERON: 2, SCARLET_IBIS: 3, CROCODILE: 1, SEA_COW: 1},
    Character.RIVER_MOUTH: {HERON: 1, SCARLET_IBIS: 2, OTTER: 2, CROCODILE: 2, PROBOSCIS_MONKEY: 2, FLYING_FOX: 1},
    Character.SALT_FLATS: {HERON: 1, SCARLET_IBIS: 2},
}
# The share of those groups there is in every season.
IN_SEASON = {SPRING: 1.0, SUMMER: 1.0, AUTUMN: 0.8, WINTER: 0.5}
# Rats live among the dead: a group at each of these places.
RAT_PLACES = frozenset((PLAGUE_PIT, GRAVES, BONES))

ROOSTS = {  # how many hidden flocks of small birds sit in the crowns, by character
    Character.MIXED: 10, Character.PINE_RIDGE: 6, Character.WET_HOLLOW: 12,
    Character.OPEN_WOOD: 10, Character.ANCIENT: 3,
    Character.DEEP_JUNGLE: 8, Character.RIVER_JUNGLE: 12, Character.DROWNED_FOREST: 10,
    Character.CLOUD_FOREST: 8, Character.BROKEN_JUNGLE: 12, Character.KARST: 8,
    Character.GHOST_FOREST: 2, Character.REED_SEA: 6, Character.CYPRESS_SWAMP: 10, Character.PEAT_SWAMP: 8,
    Character.PALM_SWAMP: 10, Character.FLOOD_PLAIN: 6, Character.QUAKING_BOG: 3,
    Character.CREEK_MAZE: 8, Character.TIDAL_FRINGE: 6, Character.RIVER_MOUTH: 8, Character.SALT_FLATS: 3,
}  # fmt: skip
ROOSTS_IN_WINTER = 0.5
FROGS_PER_ROOST = 3  # a swamp has this many times as many places where frogs call as a wood has roosts
FLUSH_REACH = 3  # birds fly up when anyone comes this close
BIRDS_IN_A_FLOCK = (3, 6)
# Crows circle the dead and the bones of these places, and every kill and slain monster.
CROW_PLACES = frozenset((GALLOWS, BATTLEFIELD, GRAVES, PLAGUE_PIT, STRUCK_TREE))
CROWS = (3, 5)
CROWS_FLY_AT = 7  # the crows fly off when anyone comes this close to their place
CROWS_COME_AFTER = 1800  # ticks after a death before the crows find it (five minutes)
CROW = AnimalKind(
    "Crow", "c", (74, 74, 92), group=CROWS, shy=CROWS_FLY_AT, walk_ticks=0, run_ticks=0,
    about=frozenset((DAWN, DAY, DUSK)), likes=OPEN, flies=True,
)  # fmt: skip
# Bats come out of a cave at dusk and circle its mouth through the night.
BAT = AnimalKind(
    "Bat", "^", (96, 86, 96), group=(4, 7), shy=0, walk_ticks=0, run_ticks=0,
    about=frozenset((DUSK, NIGHT)), likes=OPEN, flies=True,
)  # fmt: skip
# In the jungle the vultures come to the dead, not the crows.
VULTURE = AnimalKind(
    "Vulture", "V", (60, 56, 60), group=CROWS, shy=CROWS_FLY_AT, walk_ticks=0, run_ticks=0,
    about=frozenset((DAWN, DAY, DUSK)), likes=OPEN, flies=True,
)  # fmt: skip
BIRD_COLOUR = (150, 140, 120)

KEEP_FROM_MONSTERS = 22  # no animal starts this close to a monster: where it is silent, something waits
KEEP_FROM_ARRIVAL = 8  # nor right where the player arrives
HERD_KEEPS_WITHIN = 3  # how far from each other a herd stands
HOME_RANGE = 10  # a calm animal wanders no further than this from where it started
STANDS_STILL = 0.6  # the chance that a calm animal stays where it is, when its moment comes
FLEES_FOR = 600  # ticks an animal keeps fleeing after it lost sight of what scared it
THIRST_REACH = 45  # an animal goes this far for water, at most
DRINK_AT_ONCE = 0.34  # this share of a herd drinks at once; the others keep watch
GATHERS_WITHIN = 3  # the herd gathers this close to its place by the water; those at the water drink
DRINKS_FOR = 18000  # ticks it drinks (or wallows, for a boar): half an hour
NOON = (11.0, 15.0)  # the heat of the day, in hours: a herd rests under the trees
RESTS_FOR = 54000  # an hour and a half
HUNTS_WITHIN = 40  # a hunter goes after prey this close: it roams far for it
RUSH_AT = 3  # ... stalks it until it is this close, then runs it down
CATCH_CHANCE = 0.5  # the chance that a hunter that reaches its prey catches it
EATS_FOR = 36000  # an hour
# What birds that fly up out of sight tell the player, with the way they go.
BIRDS_FLY_UP = "Birds take flight, {way}."
MONKEYS_ROAR = "Howler monkeys roar, {way}."
FROGS_FALL_SILENT = "The frogs fall silent, {way}."
CRABS_SCUTTLE = "Crabs scuttle away, {way}."
CRABS_PER_ROOST = 4  # a mangrove has this many times as many patches of fiddler crabs as a wood has roosts
CRABS_SHY_OF = 6  # the crabs go down their holes when anyone comes this close
WAYS = {
    (0, -1): "north", (1, -1): "north-east", (1, 0): "east", (1, 1): "south-east",
    (0, 1): "south", (-1, 1): "south-west", (-1, 0): "west", (-1, -1): "north-west",
}  # fmt: skip
HEARD_WITHIN = 30  # birds that fly up further than this from the player are not noticed


@dataclass(frozen=True)
class Moment:
    """When the animals live: the part of the day, the hour and the day."""

    part: str
    hours: float
    day: int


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
    busy: int = 0  # ticks it goes on doing what it does (drinking, resting, eating)
    doing: str = ""  # what it is doing now; empty: its calm way (``AnimalKind.calm``)
    drank_on: int = -1  # the day it last drank
    rested_on: int = -1  # the day it last rested in the heat
    gather: tuple[int, int] | None = None  # where it stands while its herd drinks
    gather_on: int = -1

    def __post_init__(self) -> None:
        self.doing = self.doing or self.kind.calm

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
    crows: bool = False  # crows or vultures: drawn by their letter (``letter``), not as small birds
    number: int = 0  # every flight of a map has its own number, so the screen can tell them apart
    letter: str = "c"


@dataclass
class Circle:
    """Crows (or bats) that circle above a place, until someone comes too close."""

    x: int
    y: int
    crows: int
    gone: bool = False
    kind: AnimalKind = CROW
    arrives_in: int = 0  # ticks until they come


@dataclass(frozen=True)
class Carcass:
    """What a hunter left of its prey."""

    x: int
    y: int
    prey: str
    hunter: str


@dataclass
class Wildlife:
    """All the animals of one local map, and the birds above it."""

    animals: list[Animal] = field(default_factory=list)
    roosts: list[tuple[int, int]] = field(default_factory=list)  # hidden flocks of birds in the crowns
    circles: list[Circle] = field(default_factory=list)
    carcasses: list[Carcass] = field(default_factory=list)
    flights: list[Flight] = field(default_factory=list)  # the birds that flew up during the last action
    flown: int = 0  # how many flights there were on this map
    _seen_at: dict = field(default_factory=dict)  # where every mover was at the last action
    _drinks: np.ndarray | None = None  # the cells next to water where an animal can drink
    _drink_mask: np.ndarray | None = None  # ... as a grid
    scavenger: AnimalKind = CROW  # who comes to the dead: crows, or vultures in the jungle
    alarm: str = BIRDS_FLY_UP  # what the player hears when something is disturbed out of sight
    # In a swamp the roosts are frogs at the water's edge, not birds in the crowns: they fall silent, they fly nowhere.
    frogs: bool = False
    # In a mangrove the roosts are fiddler crabs on the mud: they vanish down their holes, further off than birds.
    crabs: bool = False

    def animal_at(self, x: int, y: int) -> Animal | None:
        for animal in self.animals:
            if animal.x == x and animal.y == y:
                return animal
        return None

    def carcass_at(self, x: int, y: int) -> Carcass | None:
        for carcass in self.carcasses:
            if carcass.x == x and carcass.y == y:
                return carcass
        return None

    def circles_now(self, part: str) -> list[Circle]:
        """The circles of birds in the air at this part of the day."""
        return [c for c in self.circles if not c.gone and c.arrives_in <= 0 and part in c.kind.about]

    def carrion(self, place: tuple[int, int]) -> None:
        """Something died here: after a while the crows come to circle over it."""
        if any(_close((c.x, c.y), place, 2) and not c.gone for c in self.circles):
            return
        crows = (CROWS[0] + CROWS[1]) // 2
        self.circles.append(Circle(place[0], place[1], crows, kind=self.scavenger, arrives_in=CROWS_COME_AFTER))

    def pass_time(self, local: LocalMap, movers: dict, ticks: int, moment: Moment, dice) -> list[Flight]:
        """Let ``ticks`` ticks go by. ``movers`` are the player and the monsters: {who: (x, y)}.

        Returns the birds that flew up in that time.
        """
        self.flights = []
        moved = [place for who, place in movers.items() if self._seen_at.get(who) != place]
        self._seen_at = dict(movers)
        places = list(movers.values())
        for circle in self.circles:
            circle.arrives_in -= ticks
        for place in moved:
            self._flush_roosts(place, dice)
            self._flush_owls(place, moment)
        for place in places:
            self._flush_crows(place, moment)
        taken = set(places) | {animal.place for animal in self.animals}
        for animal in list(self.animals):
            if animal in self.animals and not animal.kind.flies:
                self._live(animal, local, places, ticks, moment, taken, dice)
        return self.flights

    # ----- Birds -----

    def _flush_roosts(self, place: tuple[int, int], dice) -> None:
        for roost in list(self.roosts):
            if _close(roost, place, CRABS_SHY_OF if self.crabs else FLUSH_REACH):
                self.roosts.remove(roost)
                self._fly(roost, away_from=place, birds=int(dice.integers(*BIRDS_IN_A_FLOCK, endpoint=True)))

    def _flush_owls(self, place: tuple[int, int], moment: Moment) -> None:
        for owl in [a for a in self.animals if a.kind.likes == IN_A_TREE and moment.part in a.kind.about]:
            if _close(owl.place, place, owl.kind.shy):
                self.animals.remove(owl)
                self._fly(owl.place, away_from=place, birds=1)

    def _flush_crows(self, place: tuple[int, int], moment: Moment) -> None:
        for circle in self.circles_now(moment.part):
            if circle.kind is self.scavenger and _close((circle.x, circle.y), place, CROWS_FLY_AT):
                circle.gone = True
                self._fly((circle.x, circle.y), away_from=place, birds=circle.crows, crows=True)

    def _fly(self, start: tuple[int, int], away_from: tuple[int, int], birds: int, crows: bool = False) -> None:
        way = (_sign(start[0] - away_from[0]), _sign(start[1] - away_from[1]))
        if way == (0, 0):
            way = (0, -1)
        self.flown += 1
        self.flights.append(Flight(start[0], start[1], way, birds, crows, self.flown, self.scavenger.letter))

    # ----- Animals -----

    def _live(self, animal: Animal, local: LocalMap, movers, ticks: int, moment: Moment, taken: set, dice) -> None:
        kind = animal.kind
        danger = _nearest(animal.place, movers, kind.shy)
        if danger is None:
            hunters = [a.place for a in self.animals if kind.name in a.kind.hunts and a.doing != EATING]
            danger = _nearest(animal.place, hunters, kind.shy)
        if danger is not None and kind.bursts_up:
            # A ground bird does not run: it bursts up and is gone.
            self.animals.remove(animal)
            taken.discard(animal.place)
            self._fly(animal.place, away_from=danger, birds=1)
            return
        if danger is not None:
            # One takes fright, and the whole herd runs.
            for other in self.animals:
                if other.group == animal.group:
                    other.away_from, other.scared, other.busy = danger, FLEES_FOR, 0
        animal.ticks += ticks
        while animal in self.animals:
            fleeing = animal.scared > 0 and animal.away_from is not None
            rushing = animal.doing == STALKING and animal.busy < 0
            pace = kind.run_ticks if fleeing or rushing else kind.walk_ticks
            if animal.ticks < pace:
                return
            animal.ticks -= pace
            if fleeing:
                animal.scared -= pace
                animal.doing = FLEEING
                step = _step_away(animal, local, taken)
                if step is None and _at_the_edge(animal, local):
                    self.animals.remove(animal)  # it fled out of the region
                    taken.discard(animal.place)
                    return
            elif animal.busy > 0:
                animal.busy -= pace
                continue
            elif moment.part not in kind.about:
                animal.doing = SLEEPING
                continue
            else:
                step = self._calm_step(animal, local, moment, taken, dice)
            if step is None:
                continue
            taken.discard(animal.place)
            animal.x, animal.y = step
            taken.add(step)

    def _calm_step(self, animal: Animal, local: LocalMap, moment: Moment, taken: set, dice):
        """What a calm animal does next: hunt, drink, rest, or graze near its herd and its home."""
        kind = animal.kind
        animal.doing = kind.calm
        animal.busy = 0
        goal = None
        if kind.hunts:
            prey = [a for a in self.animals if a.kind.name in kind.hunts]
            near = _nearest(animal.place, [a.place for a in prey], HUNTS_WITHIN)
            if near is not None:
                animal.doing = STALKING
                animal.busy = -1 if _distance(animal.place, near) <= RUSH_AT else 0
                if _distance(animal.place, near) < 1.5:
                    return self._catch(animal, self.animal_at(*near), dice)
                goal = near
        if goal is None and kind.drinks and moment.part in (DAWN, DUSK) and animal.drank_on != moment.day:
            # A herd goes down to one place together; there a few drink and the others keep watch.
            spot = self._herd_spot(animal, local)
            if spot is not None:
                at_the_water = self._next_to_water(local, animal.place)
                herd = [other for other in self.animals if other.group == animal.group]
                drinker = herd.index(animal) < max(1, round(len(herd) * DRINK_AT_ONCE))
                if not drinker:
                    # Every one keeping watch picks its own place around the spot, so the herd stands loose.
                    if animal.gather is None or animal.gather_on != moment.day:
                        animal.gather, animal.gather_on = _loose_place(local, spot, dice), moment.day
                    spot = animal.gather
                near = _distance(animal.place, spot) <= (1.5 if not drinker else GATHERS_WITHIN)
                if at_the_water or (near and not drinker):
                    wallows = kind is BOAR and local.ground[animal.place] == Ground.BANK
                    animal.doing = WALLOWING if wallows else DRINKING if at_the_water else WATCHING
                    animal.busy, animal.drank_on = DRINKS_FOR, moment.day
                    return None
                goal = spot if not (drinker and near) else self._water_near(local, animal.place)
        if goal is None and kind.rests_at_noon and NOON[0] <= moment.hours < NOON[1] and animal.rested_on != moment.day:
            if local.canopy[animal.place] >= 0:
                animal.doing, animal.busy, animal.rested_on = RESTING, RESTS_FOR, moment.day
                return None
            goal = _shade_near(local, animal.place)
        if goal is None:
            if dice.random() < STANDS_STILL:
                return None
            herd = [a.place for a in self.animals if a.group == animal.group and a is not animal]
            if herd and _distance(animal.place, _middle(herd)) > HERD_KEEPS_WITHIN:
                goal = _middle(herd)
            elif _distance(animal.place, animal.home) > HOME_RANGE:
                goal = animal.home
        steps = [cell for cell in _around(animal.place) if _can_step(local, animal, cell, taken)]
        if not steps:
            return None
        if goal is not None:
            best = min(steps, key=lambda cell: _distance(cell, goal))
            if _distance(best, goal) < _distance(animal.place, goal):
                return best
            return steps[int(dice.integers(len(steps)))]  # something in the way: try around it
        liked = [cell for cell in steps if _likes(local, kind, cell)]
        choices = liked or steps
        return choices[int(dice.integers(len(choices)))]

    def _catch(self, hunter: Animal, prey: Animal | None, dice) -> None:
        if prey is None or dice.random() >= CATCH_CHANCE:
            return None
        self.animals.remove(prey)
        self.carcasses.append(Carcass(prey.x, prey.y, prey.kind.name, hunter.kind.name))
        self.carrion(prey.place)
        hunter.doing, hunter.busy = EATING, EATS_FOR
        return None

    def _herd_spot(self, animal: Animal, local: LocalMap) -> tuple[int, int] | None:
        """The one place by the water where the animal's herd drinks: the one nearest to its home."""
        return self._water_near(local, animal.home)

    def _next_to_water(self, local: LocalMap, place: tuple[int, int]) -> bool:
        self._water_near(local, place)
        return bool(self._drink_mask[place])

    def _water_near(self, local: LocalMap, place: tuple[int, int]) -> tuple[int, int] | None:
        if self._drinks is None:
            water = np.isin(local.ground, list(WATER))
            near = np.zeros_like(water)
            near[1:, :] |= water[:-1, :]
            near[:-1, :] |= water[1:, :]
            near[:, 1:] |= water[:, :-1]
            near[:, :-1] |= water[:, 1:]
            self._drink_mask = near & local.walkable & ~water
            self._drinks = np.argwhere(self._drink_mask)
        if not len(self._drinks):
            return None
        far = np.hypot(self._drinks[:, 0] - place[0], self._drinks[:, 1] - place[1])
        best = int(np.argmin(far))
        if far[best] > THIRST_REACH:
            return None
        return (int(self._drinks[best][0]), int(self._drinks[best][1]))


def birds_fly_up(way: str, alarm: str = BIRDS_FLY_UP) -> str:
    """What the player is told when birds fly up out of sight (or, in the jungle, the monkeys roar)."""
    return alarm.format(way=way)


def wildlife_of(local: LocalMap, monsters: list, season: int, dice) -> Wildlife:
    """The animals and the birds of a local map when the player arrives."""
    wild = Wildlife()
    character = Character(local.character)
    if character in TROPICAL_CHARACTERS or character in MANGROVE_CHARACTERS:
        wild.scavenger, wild.alarm = VULTURE, MONKEYS_ROAR
    if character in SWAMP_CHARACTERS:
        wild.alarm = FROGS_FALL_SILENT
    if character in MANGROVE_CHARACTERS:
        wild.alarm = CRABS_SCUTTLE
    free = _free_ground(local, monsters)
    share = IN_SEASON[season]
    group = 0
    trunks = np.argwhere(local.ground == Ground.TRUNK)
    for kind, groups in ANIMALS_OF[character].items():
        for _ in range(int(round(groups * share))):
            if kind.likes == IN_A_TREE:
                if len(trunks):
                    x, y = (int(value) for value in trunks[int(dice.integers(len(trunks)))])
                    group += 1
                    wild.animals.append(Animal(kind, x, y, home=(x, y), group=group, doing=WATCHING))
                continue
            liked = free & _liked_ground(local, kind)
            cells = np.argwhere(liked) if liked.any() else np.argwhere(free)
            if not len(cells):
                break
            x, y = (int(value) for value in cells[int(dice.integers(len(cells)))])
            group += 1
            _put_group(wild, kind, x, y, group, free, season, dice)
    for place in local.places:
        if place.kind in RAT_PLACES:
            group += 1
            _put_group(wild, RAT, place.x, place.y, group, local.walkable.copy(), season, dice)
    roosts = int(round(ROOSTS[character] * (ROOSTS_IN_WINTER if season == WINTER else 1.0)))
    if character in SWAMP_CHARACTERS:
        # The frogs call at the water's edge, in their places; around anything that moves they fall silent.
        wild.frogs = True
        edge = _water_edge(local)
        cells = np.argwhere(edge)
        if len(cells):
            for index in dice.choice(len(cells), size=min(roosts * FROGS_PER_ROOST, len(cells)), replace=False):
                wild.roosts.append((int(cells[index][0]), int(cells[index][1])))
    elif character in MANGROVE_CHARACTERS:
        # Fiddler crabs, thousands of them, on the mud the tide leaves bare. Around anything that moves
        # they go down their holes, and the mud lies empty.
        wild.crabs = True
        mud = np.isin(local.dry_ground, [Ground.MUDFLAT, Ground.BREATHING_ROOTS])
        mud &= _away_from_arrival(local, CRABS_SHY_OF + 2)
        cells = np.argwhere(mud)
        if len(cells):
            for index in dice.choice(len(cells), size=min(roosts * CRABS_PER_ROOST, len(cells)), replace=False):
                wild.roosts.append((int(cells[index][0]), int(cells[index][1])))
    elif len(trunks):
        for index in dice.choice(len(trunks), size=min(roosts, len(trunks)), replace=False):
            wild.roosts.append((int(trunks[index][0]), int(trunks[index][1])))
    for place in local.places:
        if place.kind in CROW_PLACES:
            crows = int(dice.integers(CROWS[0], CROWS[1], endpoint=True))
            wild.circles.append(Circle(place.x, place.y, crows, kind=wild.scavenger))
        elif place.kind == CAVE:
            bats = int(dice.integers(BAT.group[0], BAT.group[1], endpoint=True))
            wild.circles.append(Circle(place.x, place.y, bats, kind=BAT))
    return wild


def _water_edge(local: LocalMap) -> np.ndarray:
    """The cells one can stand on right next to water: where frogs sit."""
    water = np.isin(local.ground, list(WATER))
    near = water.copy()
    near[1:, :] |= water[:-1, :]
    near[:-1, :] |= water[1:, :]
    near[:, 1:] |= water[:, :-1]
    near[:, :-1] |= water[:, 1:]
    edge = near & local.walkable & ~water
    return edge & _away_from_arrival(local)


def _away_from_arrival(local: LocalMap, reach: int = FLUSH_REACH + 2) -> np.ndarray:
    """The cells not too close to where the player arrives, nor to the edge of the map."""
    away = np.ones(local.ground.shape, dtype=bool)
    away[:4, :] = away[-4:, :] = away[:, :4] = away[:, -4:] = False
    ax, ay = local.arrival
    xs, ys = np.indices(away.shape)
    return away & (np.hypot(xs - ax, ys - ay) > reach)


def _put_group(wild: Wildlife, kind: AnimalKind, x: int, y: int, group: int, free, season: int, dice) -> None:
    count = int(dice.integers(kind.group[0], kind.group[1], endpoint=True))
    if season == WINTER and kind.winter_colour is not None:
        kind = replace(kind, colour=kind.winter_colour)
    for n in range(count):
        place = (x, y) if n == 0 and free[x, y] else _near_free(free, x, y, dice)
        if place is None:
            break
        free[place] = False
        wild.animals.append(Animal(kind, *place, home=(x, y), group=group))


def _liked_ground(local: LocalMap, kind: AnimalKind) -> np.ndarray:
    """Where a kind of animal likes to start."""
    if kind.likes == OPEN:
        return local.canopy < 0
    if kind.likes == UNDER_TREES:
        return local.canopy >= 0
    if kind.likes in (ROCKS, BY_WATER):
        near = np.isin(local.ground, (Ground.BOULDER, Ground.DROP) if kind.likes == ROCKS else tuple(WATER))
        for _ in range(3):
            grown = near.copy()
            grown[1:, :] |= near[:-1, :]
            grown[:-1, :] |= near[1:, :]
            grown[:, 1:] |= near[:, :-1]
            grown[:, :-1] |= near[:, 1:]
            near = grown
        return near
    return np.ones(local.ground.shape, dtype=bool)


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
    for _ in range(30):
        cell = (x + int(dice.integers(-3, 4)), y + int(dice.integers(-3, 4)))
        if 0 <= cell[0] < free.shape[0] and 0 <= cell[1] < free.shape[1] and free[cell]:
            return cell
    return None


def _loose_place(local: LocalMap, spot: tuple[int, int], dice) -> tuple[int, int]:
    """A free place on land a few cells from a herd's spot by the water."""
    for _ in range(20):
        cell = (spot[0] + int(dice.integers(-4, 5)), spot[1] + int(dice.integers(-4, 5)))
        if local.can_stand(*cell) and local.ground[cell] not in WATER and _distance(cell, spot) >= 1.5:
            return cell
    return spot


def _shade_near(local: LocalMap, place: tuple[int, int]) -> tuple[int, int] | None:
    x, y = place
    for reach in range(1, 9):
        for dx in range(-reach, reach + 1):
            for dy in (-reach, reach):
                for cell in ((x + dx, y + dy), (x + dy, y + dx)):
                    if local.can_stand(*cell) and local.canopy[cell] >= 0:
                        return cell
    return None


def _likes(local: LocalMap, kind: AnimalKind, cell: tuple[int, int]) -> bool:
    under_a_crown = local.canopy[cell] >= 0
    if kind.likes == OPEN:
        return not under_a_crown
    if kind.likes == UNDER_TREES:
        return under_a_crown
    return True


def _can_step(local: LocalMap, animal: Animal, cell: tuple[int, int], taken: set) -> bool:
    x, y = cell
    if not local.inside(x, y) or cell in taken or not local.can_stand(x, y):
        return False
    if local.ground[cell] in WATER and animal.kind not in (BOAR, ELK):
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


def _close(first: tuple[int, int], second: tuple[int, int], reach: int) -> bool:
    return max(abs(first[0] - second[0]), abs(first[1] - second[1])) <= reach


def _nearest(place: tuple[int, int], others: list, within: int) -> tuple[int, int] | None:
    near = [other for other in others if _distance(place, other) <= within]
    return min(near, key=lambda other: _distance(place, other)) if near else None


def _distance(first: tuple[int, int], second: tuple[int, int]) -> float:
    return float(np.hypot(first[0] - second[0], first[1] - second[1]))


def _middle(places: list) -> tuple[int, int]:
    return (round(sum(p[0] for p in places) / len(places)), round(sum(p[1] for p in places) / len(places)))


def _sign(value: int) -> int:
    return int(value > 0) - int(value < 0)


def way_from(start: tuple[int, int], end: tuple[int, int]) -> str:
    """The way from one place to another, in words: north, south-east, ..."""
    return WAYS.get((_sign(end[0] - start[0]), _sign(end[1] - start[1])), "nearby")
