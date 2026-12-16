"""The ingredients of a landscape: what grows there, how hilly and rocky it is.

A local map is made by one recipe (see forest.py). What it makes of a region
comes from two things: what the world says about the region (its brief, see
brief.py) and the ingredients of its landscape, which live here.

A forest is not one kind of forest. Every forest region has a character that
follows from the world: a forest high on a ridge grows pines among rocks, a
forest in a wet hollow is thick with birches, a forest next to the grassland
is open, with old oaks and meadows, and deep inside a great forest the trees
are old and close together. The character picks the ingredients.

A new landscape later is a new row of ingredients here, not new code.
"""

from dataclasses import dataclass
from enum import IntEnum

from pyreheart.local.places import (
    BATTLEFIELD, BURNT_HUT, CAVE, DOLMEN, DROWNED_CHAPEL, FALLEN_STATUE, GALLOWS, GRAVES, OLD_WELL, PLAGUE_PIT,
    STONE_CIRCLE, STRUCK_TREE, TOTEMS,
)  # fmt: skip
from pyreheart.local.trees import TreeKind


class Character(IntEnum):
    """The character of a region. The number is what a local map stores."""

    MIXED = 0  # an ordinary mixed forest
    PINE_RIDGE = 1  # high and rocky: pines and spruces among rocks and drops
    WET_HOLLOW = 2  # low and wet: thick with birches, few rocks
    OPEN_WOOD = 3  # at the edge of open land: old oaks with meadows between them
    ANCIENT = 4  # deep inside a great forest: old trees, close together
    # The jungle.
    DEEP_JUNGLE = 5  # the closed roof, far from anything: twilight and leaf litter
    RIVER_JUNGLE = 6  # a river of the world runs through it: brown water, sandbanks, a green wall on the banks
    DROWNED_FOREST = 7  # low and wet: black pools under the trees, palms in the water
    CLOUD_FOREST = 8  # high in the hills: tree ferns and moss in the mist
    BROKEN_JUNGLE = 9  # beside open land: gaps, young trees, thickets of lianas and cane
    KARST = 10  # limestone: grey pinnacles between the trees, round sinkholes of black water, caves
    # The swamp (see swamp.py).
    GHOST_FOREST = 11  # where the sea came in: grey brackish water, dead trees, far sight
    REED_SEA = 12  # by a lake or dry land: walls of papyrus, open lagoons, floating mats
    CYPRESS_SWAMP = 13  # a river runs through it: shallow water everywhere, bald cypresses, low islands
    PEAT_SWAMP = 14  # still and far from all: a closed roof, firm peat, pools black as ink
    PALM_SWAMP = 15  # between jungles: moriche and sago palms in shallow water brown as tea
    FLOOD_PLAIN = 16  # by savanna or grassland: flooded grass, round islands on termite mounds
    QUAKING_BOG = 17  # deep in a wide swamp: a floating mat over deep water, with holes in it
    # The mangrove (see mangrove.py).
    CREEK_MAZE = 18  # a wide mangrove: a maze of creeks between red mangroves on their stilt roots
    TIDAL_FRINGE = 19  # a thin belt along the sea: bare mudflats, bars of sand and shells
    RIVER_MOUTH = 20  # a river of the world map runs out into the sea: a deep brown stream, nipa palms
    SALT_FLATS = 21  # next to dry land: only the highest tides come, the sun leaves salt and dead trees


CHARACTER_NAMES = {
    Character.MIXED: "Mixed forest",
    Character.PINE_RIDGE: "Pine ridge",
    Character.WET_HOLLOW: "Wet hollow",
    Character.OPEN_WOOD: "Open wood",
    Character.ANCIENT: "Ancient forest",
    Character.DEEP_JUNGLE: "Deep jungle",
    Character.RIVER_JUNGLE: "River jungle",
    Character.DROWNED_FOREST: "Drowned forest",
    Character.CLOUD_FOREST: "Cloud forest",
    Character.BROKEN_JUNGLE: "Broken jungle",
    Character.KARST: "Karst jungle",
    Character.GHOST_FOREST: "Ghost forest",
    Character.REED_SEA: "Reed sea",
    Character.CYPRESS_SWAMP: "Cypress swamp",
    Character.PEAT_SWAMP: "Peat swamp",
    Character.PALM_SWAMP: "Palm swamp",
    Character.FLOOD_PLAIN: "Flood plain",
    Character.QUAKING_BOG: "Quaking bog",
    Character.CREEK_MAZE: "Creek maze",
    Character.TIDAL_FRINGE: "Tidal fringe",
    Character.RIVER_MOUTH: "River mouth",
    Character.SALT_FLATS: "Salt flats",
}
JUNGLE_CHARACTERS = frozenset(range(Character.DEEP_JUNGLE, Character.KARST + 1))
SWAMP_CHARACTERS = frozenset(range(Character.GHOST_FOREST, Character.QUAKING_BOG + 1))
# The warm, wet lands: under their trees it is twilight, the rain only drips, and they share their monsters.
TROPICAL_CHARACTERS = JUNGLE_CHARACTERS | SWAMP_CHARACTERS
# The mangrove is warm too, but its roof is low and open to the sky: no twilight under it.
MANGROVE_CHARACTERS = frozenset(range(Character.CREEK_MAZE, Character.SALT_FLATS + 1))


@dataclass(frozen=True)
class Landscape:
    """The ingredients of one character of a landscape."""

    # Trees stand on a loose grid: one tree in most squares of this many cells.
    spacing: int
    # The share of squares that has a tree, before the forest gets thicker or thinner.
    tree_share: float
    # Which broad-leaved trees grow, with how often each is picked.
    broadleaved: tuple[tuple[TreeKind, int], ...]
    # Which needle trees grow, with how often each is picked.
    needles: tuple[tuple[TreeKind, int], ...]
    # Needle trees grow in patches where a soft noise lies above this: from -1.0
    # (needle trees everywhere) to 1.0 (none).
    needle_patches: float
    # How many open clearings of grass the region has, the arrival included.
    clearings: int
    # How hilly the land is: 0.0 flat, 1.0 ordinary hills, more is steeper.
    relief: float
    # The chance that a steep cell has a loose rock on it.
    rocks: float
    # How steep the land must be before it drops away in an edge; None: never.
    drops_from: float | None
    # The share of the forest floor that is open grass in place of undergrowth.
    grass: float = 0.0
    # Water stands in a hollow that lies this much lower than the land around it
    # (a negative height, see water.py); None means the landscape has no pools.
    pools: float | None = None
    # How much of each plant grows on the forest floor, from 0.0 (none) to 1.0 (all over; see plants.py).
    moss: float = 0.3
    ferns: float = 0.35
    brambles: float = 0.2
    heather: float = 0.0
    tall_grass: float = 0.2
    # Which places with a story the region can have, with how often each is picked (see places.py).
    places: tuple[tuple[str, int], ...] = (
        (GALLOWS, 3), (GRAVES, 3), (BURNT_HUT, 3), (STONE_CIRCLE, 2), (BATTLEFIELD, 2), (FALLEN_STATUE, 2),
        (OLD_WELL, 2), (STRUCK_TREE, 2), (TOTEMS, 1),
    )  # fmt: skip
    # Limestone: grey pinnacles stand where a soft noise lies above this (None: no pinnacles; see karst.py) ...
    pinnacles: float | None = None
    # ... and this many round sinkholes of deep water lie in the region.
    sinkholes: int = 0
    # Cloud hangs between the trees all day this thick (0.0 none to 1.0, as the mist of the weather):
    # it takes sight away like mist does.
    mist: float = 0.0


_OAKS_AND_BIRCHES = ((TreeKind.OAK, 45), (TreeKind.OLD_OAK, 25), (TreeKind.BIRCH, 22), (TreeKind.BEECH, 8))
_NEEDLE_TREES = ((TreeKind.PINE, 50), (TreeKind.SPRUCE, 22), (TreeKind.TALL_SPRUCE, 28))

FOREST = {
    Character.MIXED: Landscape(
        spacing=5, tree_share=0.78, broadleaved=_OAKS_AND_BIRCHES, needles=_NEEDLE_TREES,
        needle_patches=0.18, clearings=5, relief=1.0, rocks=0.12, drops_from=0.023,
    ),
    Character.PINE_RIDGE: Landscape(
        spacing=6, tree_share=0.72,
        broadleaved=((TreeKind.PINE, 60), (TreeKind.BIRCH, 25), (TreeKind.OAK, 15)),
        needles=((TreeKind.PINE, 60), (TreeKind.SPRUCE, 15), (TreeKind.TALL_SPRUCE, 25)),
        needle_patches=-0.35, clearings=4, relief=1.3, rocks=0.2, drops_from=0.025,
        moss=0.25, ferns=0.15, brambles=0.1, heather=0.35, tall_grass=0.15,
        places=((CAVE, 4), (STONE_CIRCLE, 3), (GALLOWS, 2), (DOLMEN, 3), (STRUCK_TREE, 3), (BATTLEFIELD, 2)),
    ),
    Character.WET_HOLLOW: Landscape(
        spacing=4, tree_share=0.8,
        broadleaved=((TreeKind.BIRCH, 45), (TreeKind.OAK, 25), (TreeKind.BEECH, 30)),
        needles=((TreeKind.SPRUCE, 100),),
        needle_patches=0.4, clearings=4, relief=0.5, rocks=0.04, drops_from=None, pools=-0.025,
        moss=0.55, ferns=0.45, brambles=0.15, tall_grass=0.35,
        places=((GRAVES, 3), (BURNT_HUT, 2), (GALLOWS, 2), (DROWNED_CHAPEL, 4), (PLAGUE_PIT, 2), (TOTEMS, 3)),
    ),
    Character.OPEN_WOOD: Landscape(
        spacing=8, tree_share=0.6,
        broadleaved=((TreeKind.OLD_OAK, 55), (TreeKind.OAK, 35), (TreeKind.BEECH, 10)),
        needles=((TreeKind.OLD_OAK, 70), (TreeKind.PINE, 30)),
        needle_patches=0.45, clearings=7, relief=0.8, rocks=0.1, drops_from=0.022, grass=0.75,
        moss=0.15, ferns=0.2, brambles=0.3, tall_grass=0.4,
        places=(
            (GALLOWS, 3), (STONE_CIRCLE, 3), (BURNT_HUT, 2), (BATTLEFIELD, 3), (DOLMEN, 2), (OLD_WELL, 3),
            (FALLEN_STATUE, 2), (STRUCK_TREE, 2),
        ),
    ),
    Character.ANCIENT: Landscape(
        spacing=4, tree_share=0.95,
        broadleaved=((TreeKind.OLD_OAK, 60), (TreeKind.BEECH, 30), (TreeKind.OAK, 10)),
        needles=((TreeKind.TALL_SPRUCE, 80), (TreeKind.SPRUCE, 20)),
        needle_patches=0.3, clearings=3, relief=1.0, rocks=0.15, drops_from=0.025,
        moss=0.6, ferns=0.5, brambles=0.1, tall_grass=0.05,
        places=((STONE_CIRCLE, 4), (GRAVES, 2), (CAVE, 2), (TOTEMS, 3), (FALLEN_STATUE, 3), (DOLMEN, 3)),
    ),
}  # fmt: skip


_ROOF = ((TreeKind.IRONWOOD, 62), (TreeKind.STRANGLER_FIG, 22), (TreeKind.KAPOK, 9), (TreeKind.TREE_FERN, 7))
_PALMS = ((TreeKind.PALM, 70), (TreeKind.TREE_FERN, 20), (TreeKind.IRONWOOD, 10))
_OLD_STONES = (
    (STONE_CIRCLE, 3), (FALLEN_STATUE, 4), (TOTEMS, 4), (GRAVES, 2), (CAVE, 2), (DOLMEN, 2), (OLD_WELL, 2),
)  # fmt: skip

# The jungle: the inverse of a forest. Under the closed roof the floor is bare
# leaf litter (``ferns``, ``brambles`` and the rest grow where light reaches it);
# the thicket is where the roof opens. The palms take the place of the needle
# trees: they grow in patches.
JUNGLE = {
    Character.DEEP_JUNGLE: Landscape(
        spacing=4, tree_share=0.97, broadleaved=_ROOF, needles=_PALMS, needle_patches=0.62, clearings=3,
        relief=0.8, rocks=0.06, drops_from=0.026,
        moss=0.3, ferns=0.3, brambles=0.3, heather=0.0, tall_grass=0.0, places=_OLD_STONES,
    ),
    Character.RIVER_JUNGLE: Landscape(
        spacing=4, tree_share=0.93,
        broadleaved=(
            (TreeKind.IRONWOOD, 50), (TreeKind.STRANGLER_FIG, 20), (TreeKind.KAPOK, 6), (TreeKind.TRUMPET_TREE, 14),
            (TreeKind.TREE_FERN, 10),
        ),
        needles=_PALMS, needle_patches=0.3, clearings=4, relief=0.6, rocks=0.03, drops_from=None,
        moss=0.2, ferns=0.4, brambles=0.45, heather=0.12, tall_grass=0.5,
        places=((BURNT_HUT, 3), (GRAVES, 3), (TOTEMS, 3), (BATTLEFIELD, 2), (FALLEN_STATUE, 2), (PLAGUE_PIT, 2)),
    ),
    Character.DROWNED_FOREST: Landscape(
        spacing=5, tree_share=0.9,
        broadleaved=(
            (TreeKind.IRONWOOD, 45), (TreeKind.STRANGLER_FIG, 30), (TreeKind.MORICHE_PALM, 15), (TreeKind.TREE_FERN, 10),
        ),
        needles=((TreeKind.MORICHE_PALM, 60), (TreeKind.PALM, 25), (TreeKind.TREE_FERN, 15)),
        needle_patches=0.2, clearings=3, relief=0.35, rocks=0.0, drops_from=None, pools=-0.004,
        moss=0.6, ferns=0.4, brambles=0.3, heather=0.0, tall_grass=0.2,
        places=((DROWNED_CHAPEL, 4), (PLAGUE_PIT, 2), (TOTEMS, 3), (GRAVES, 2), (BURNT_HUT, 2)),
    ),
    Character.CLOUD_FOREST: Landscape(
        spacing=5, tree_share=0.88,
        broadleaved=((TreeKind.IRONWOOD, 40), (TreeKind.TREE_FERN, 34), (TreeKind.STRANGLER_FIG, 20), (TreeKind.KAPOK, 6)),
        needles=((TreeKind.TREE_FERN, 70), (TreeKind.PALM, 30)), needle_patches=0.2, clearings=4, relief=1.5,
        rocks=0.2, drops_from=0.024, moss=0.7, ferns=0.6, brambles=0.2, heather=0.1, tall_grass=0.0,
        places=((CAVE, 4), (STONE_CIRCLE, 3), (DOLMEN, 3), (FALLEN_STATUE, 2), (TOTEMS, 2)), mist=0.5,
    ),
    Character.BROKEN_JUNGLE: Landscape(
        spacing=6, tree_share=0.72,
        broadleaved=(
            (TreeKind.IRONWOOD, 34), (TreeKind.TRUMPET_TREE, 30), (TreeKind.STRANGLER_FIG, 16), (TreeKind.PALM, 14),
            (TreeKind.KAPOK, 6),
        ),
        needles=_PALMS, needle_patches=0.1, clearings=6, relief=0.8, rocks=0.08, drops_from=0.025, grass=0.35,
        moss=0.1, ferns=0.35, brambles=0.4, heather=0.2, tall_grass=0.4,
        places=((BURNT_HUT, 4), (BATTLEFIELD, 3), (GRAVES, 3), (OLD_WELL, 2), (TOTEMS, 2), (STONE_CIRCLE, 1)),
    ),
    Character.KARST: Landscape(
        spacing=4, tree_share=0.92, broadleaved=_ROOF, needles=_PALMS, needle_patches=0.7, clearings=3,
        relief=1.1, rocks=0.1, drops_from=0.024,
        moss=0.4, ferns=0.35, brambles=0.25, heather=0.0, tall_grass=0.0,
        places=((CAVE, 6), (STONE_CIRCLE, 2), (FALLEN_STATUE, 3), (TOTEMS, 3), (GRAVES, 2)),
        pinnacles=0.2, sinkholes=3,
    ),
}  # fmt: skip


def _swamp(trees: tuple[tuple[TreeKind, int], ...], places: tuple[tuple[str, int], ...]) -> Landscape:
    """The ingredients of a swamp. Its land is laid by swamp.py; this keeps what the rest of the game asks."""
    return Landscape(
        spacing=5, tree_share=0.8, broadleaved=trees, needles=trees, needle_patches=1.0, clearings=2,
        relief=0.0, rocks=0.0, drops_from=None, pools=-0.004, places=places,
    )  # fmt: skip


_DROWNED = ((DROWNED_CHAPEL, 4), (PLAGUE_PIT, 2), (GRAVES, 3), (TOTEMS, 3), (BURNT_HUT, 2))
SWAMP = {
    Character.GHOST_FOREST: _swamp(((TreeKind.WATER_TUPELO, 60), (TreeKind.SAGO_PALM, 40)), _DROWNED),
    Character.REED_SEA: _swamp(((TreeKind.RAFFIA_PALM, 60), (TreeKind.WATER_TUPELO, 40)), _DROWNED),
    Character.CYPRESS_SWAMP: _swamp(((TreeKind.BALD_CYPRESS, 60), (TreeKind.WATER_TUPELO, 40)), _DROWNED),
    Character.PEAT_SWAMP: _swamp(((TreeKind.RAMIN, 60), (TreeKind.SCREW_PINE, 40)), _DROWNED),
    Character.PALM_SWAMP: _swamp(((TreeKind.MORICHE_PALM, 60), (TreeKind.SAGO_PALM, 40)), _DROWNED),
    Character.FLOOD_PLAIN: _swamp(((TreeKind.RAFFIA_PALM, 50), (TreeKind.WATER_TUPELO, 50)), _DROWNED),
    Character.QUAKING_BOG: _swamp(((TreeKind.RAMIN, 50), (TreeKind.SCREW_PINE, 50)), _DROWNED),
}
# The mangrove lays its own land too (see mangrove.py); its places come in a later step.
_MANGROVE = _swamp(((TreeKind.RED_MANGROVE, 60), (TreeKind.GREY_MANGROVE, 40)), ())
MANGROVE = {character: _MANGROVE for character in Character if character >= Character.CREEK_MAZE}


def landscape_of(character: Character) -> Landscape:
    """The ingredients of a forest, a jungle, a swamp or a mangrove of this character."""
    if character in SWAMP_CHARACTERS:
        return SWAMP[character]
    if character in MANGROVE_CHARACTERS:
        return MANGROVE[character]
    return JUNGLE[character] if character in JUNGLE_CHARACTERS else FOREST[character]
