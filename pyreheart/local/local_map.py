"""The LocalMap: one region of the world, up close.

On the world map one cell is a whole region. A local map is that same region
at full detail: 128 x 128 cells, where one cell is a few steps of ground with
a tree, a patch of grass or a piece of wall on it.

Like the world, a local map is a set of grids (numpy arrays) indexed
``[x, y]``: x counts cells from west to east, y from north to south.
"""

from dataclasses import dataclass, field
from enum import IntEnum

import numpy as np

from pyreheart.local.trees import Tree

LOCAL_SIZE = 128  # cells per side of a local map (the design document says 128 x 128)


class Ground(IntEnum):
    """What lies in a cell of a local map. The number is what the map stores."""

    GRASS = 0  # open grass, as in a clearing
    UNDERGROWTH = 1  # the floor of the forest: moss, ferns and leaves
    TRUNK = 2  # the trunk of a tree; its crown is in ``LocalMap.trees``
    BUSH = 3  # a low bush: you can push through it
    LOG = 4  # the trunk of a tree that fell down
    BROOK = 5  # shallow running water, ankle deep
    FLAGSTONE = 6  # the stone floor of a ruin
    WALL = 7  # a wall of a ruin that still stands
    PILLAR = 8  # a stone pillar
    RUBBLE = 9  # stones of a wall that fell down
    CAMPFIRE = 10  # a fire that is kept burning: it lights the dark around it
    BOULDER = 11  # a loose rock, as high as a man: you walk around it and hide behind it
    DROP = 12  # the edge of a steep drop, where the ground falls away to a lower level


@dataclass(frozen=True)
class GroundRule:
    """What a kind of ground does in the game. The player, the monsters and every route follow these."""

    walk: bool  # True when you can stand on it and walk through it
    sight: bool  # True when you can look past it (a trunk is special: see sight.py)
    shot: bool  # True when a bolt or an arrow flies past it; False means it gives cover
    step: float = 1.0  # how many times as long a step onto it takes as a step on open ground


# The one table of what every kind of ground does.
GROUND_RULES = {
    Ground.GRASS: GroundRule(walk=True, sight=True, shot=True),
    Ground.UNDERGROWTH: GroundRule(walk=True, sight=True, shot=True),
    Ground.TRUNK: GroundRule(walk=False, sight=False, shot=False),
    Ground.BUSH: GroundRule(walk=True, sight=True, shot=True),
    Ground.LOG: GroundRule(walk=False, sight=True, shot=True),  # a shot flies over a fallen tree
    Ground.BROOK: GroundRule(walk=True, sight=True, shot=True),
    Ground.FLAGSTONE: GroundRule(walk=True, sight=True, shot=True),
    Ground.WALL: GroundRule(walk=False, sight=False, shot=False),
    Ground.PILLAR: GroundRule(walk=False, sight=False, shot=False),
    Ground.RUBBLE: GroundRule(walk=True, sight=True, shot=True),
    Ground.CAMPFIRE: GroundRule(walk=False, sight=True, shot=True),
    Ground.BOULDER: GroundRule(walk=False, sight=True, shot=False),
    # The map is seen from above: you look over a drop, but a shot along the edge hits the rock.
    Ground.DROP: GroundRule(walk=False, sight=True, shot=False),
}

# Ground that nobody can walk through.
SOLID = frozenset(ground for ground, rule in GROUND_RULES.items() if not rule.walk)

GROUND_NAMES = {
    Ground.GRASS: "Grass",
    Ground.UNDERGROWTH: "Forest floor",
    Ground.TRUNK: "Tree",
    Ground.BUSH: "Bush",
    Ground.LOG: "Fallen tree",
    Ground.BROOK: "Brook",
    Ground.FLAGSTONE: "Old flagstones",
    Ground.WALL: "Ruined wall",
    Ground.PILLAR: "Stone pillar",
    Ground.RUBBLE: "Rubble",
    Ground.CAMPFIRE: "Campfire",
    Ground.BOULDER: "Rock",
    Ground.DROP: "Steep drop",
}


@dataclass
class LocalMap:
    """One region of the world map at full detail."""

    region_x: int  # which region of the world map this is
    region_y: int
    seed: int  # the seed this map was made from; also used for its look
    biome: int  # the biome of that region (a number of Biome)
    ground: np.ndarray  # what lies in every cell: a number of Ground, [x, y]
    # A number from 0.0 to 1.0 for every cell, so that no two trees or patches
    # of grass look exactly the same. It picks the character and shifts the colour.
    variety: np.ndarray
    arrival: tuple[int, int]  # where the player stands after entering the region
    ruin: tuple[int, int, int, int]  # the ruin as (x, y, width, height), walls included
    # Every tree, small ones first: where two crowns overlap, the bigger tree is on top.
    trees: list[Tree]
    # Which crown hangs over every cell: the place of that tree in ``trees``,
    # or -1 where the sky is open. Where crowns overlap it is the tree on top.
    canopy: np.ndarray
    # True for every cell the player has seen at least once on this visit.
    explored: np.ndarray = field(default=None, repr=False)
    # Where the campfire of the camp burns, on a map that has a camp.
    camp: tuple[int, int] | None = None
    # How high every cell lies, [x, y]. Only the differences matter: they make
    # the hills, slopes and drops. A map made without height is flat.
    elevation: np.ndarray = field(default=None, repr=False)
    # The character of the region: a number of Character in landscape.py.
    character: int = 0

    def __post_init__(self) -> None:
        if self.explored is None:
            self.explored = np.zeros(self.ground.shape, dtype=bool)
        if self.elevation is None:
            self.elevation = np.zeros(self.ground.shape, dtype=np.float32)

    @property
    def width(self) -> int:
        return self.ground.shape[0]

    @property
    def height(self) -> int:
        return self.ground.shape[1]

    @property
    def walkable(self) -> np.ndarray:
        """A grid that is True for every cell the player can stand on."""
        return ~np.isin(self.ground, [int(ground) for ground in SOLID])

    def inside(self, x: int, y: int) -> bool:
        """True when (x, y) is a cell of this map."""
        return 0 <= x < self.width and 0 <= y < self.height

    def can_stand(self, x: int, y: int) -> bool:
        """True when (x, y) is a cell of this map that the player can stand on."""
        return self.inside(x, y) and Ground(int(self.ground[x, y])) not in SOLID

    def ground_at(self, x: int, y: int) -> Ground:
        return Ground(int(self.ground[x, y]))

    def tree_at(self, x: int, y: int) -> Tree | None:
        """The tree whose trunk stands in the cell (x, y), if there is one."""
        for tree in self.trees:
            if (tree.x, tree.y) == (x, y):
                return tree
        return None

    def crown_over(self, x: int, y: int) -> Tree | None:
        """The tree whose crown hangs over the cell (x, y), if there is one."""
        number = int(self.canopy[x, y])
        return self.trees[number] if number >= 0 else None
