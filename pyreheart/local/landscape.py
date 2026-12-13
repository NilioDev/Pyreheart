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


CHARACTER_NAMES = {
    Character.MIXED: "Mixed forest",
    Character.PINE_RIDGE: "Pine ridge",
    Character.WET_HOLLOW: "Wet hollow",
    Character.OPEN_WOOD: "Open wood",
    Character.ANCIENT: "Ancient forest",
}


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


def landscape_of(character: Character) -> Landscape:
    """The ingredients of a forest of this character."""
    return FOREST[character]
