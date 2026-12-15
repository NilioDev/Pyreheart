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
import tcod.path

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
    SHALLOWS = 13  # still or slow water, knee deep: you wade through it, slowly
    DEEP_WATER = 14  # water too deep to wade: nobody crosses it
    STEPPING_STONES = 15  # flat stones in a row across water: a ford
    BANK = 16  # wet mud along the water
    REEDS = 17  # tall reeds where the water stands still
    FERNS = 18  # ferns, knee high, in the half shade
    BRAMBLES = 19  # a thicket of brambles: slow to push through
    MOSS = 20  # a soft carpet of moss, in deep, damp shade
    HEATHER = 21  # low heather on high, dry, open ground
    TALL_GRASS = 22  # grass that grows waist high in the open
    PATH = 23  # a game trail: bare, trodden earth, quicker to walk than the forest floor
    DEAD_TREE = 24  # a dead, bare tree: the gallows tree
    NOOSE = 25  # a rope hanging from a bough, over the ground
    BONES = 26  # old bones in the grass
    STANDING_STONE = 27  # a tall stone set upright long ago
    ALTAR = 28  # a flat stone, dark with old stains
    GRAVE = 29  # a crooked marker over an old grave
    OPEN_GRAVE = 30  # a grave that was dug open: a pit
    ASH = 31  # ash and charcoal where something burned
    CHARRED_BEAM = 32  # a black beam of a hut that burned down
    CAVE_MOUTH = 33  # the dark mouth of a cave in the face of a drop
    RUSTED_BLADE = 34  # a rusted blade or a broken shield in the grass
    BANNER = 35  # the pole of a torn banner, still standing
    TOTEM = 36  # a pole hung with bones and antlers
    CAULDRON = 37  # an old iron cauldron, cold
    LIME = 38  # white lime strewn over the ground
    STATUE = 39  # a fallen statue of stone
    WELL = 40  # an old well: a deep, dark shaft
    CHARRED_TRUNK = 41  # the black, split trunk of a tree struck by lightning
    CAPSTONE = 42  # the great flat stone of a dolmen
    PINNACLE = 43  # a grey limestone pinnacle, higher than a man: nobody sees past it
    PLANK_ROOT = 44  # a plank root of a kapok, standing out from the trunk like a wall
    # The swamp.
    SUCKING_MUD = 45  # soft mud that holds on to every foot: slow, and you see it by its sheen
    PAPYRUS = 46  # papyrus, higher than a man: you push through it slowly and see nothing through it
    FLOATING_MAT = 47  # a mat of roots and grass that floats on deep water and carries you, swaying
    CYPRESS_KNEES = 48  # the knees of a bald cypress, sticking up out of the water: slow to climb through
    TRACKWAY = 49  # an old road of planks laid over water and mud
    TERMITE_MOUND = 50  # a termite mound, hard as stone and higher than a man
    # The mangrove.
    MUDFLAT = 51  # bare grey mud the tide has just left, shining
    BREATHING_ROOTS = 52  # mud full of the pencil roots of the grey mangrove
    SHELL_RIDGE = 53  # a ridge of sand and shells: the tide never comes up here
    SALT_CRUST = 54  # a crust of salt on a pan that dried in the sun
    GLASSWORT = 55  # a low, fleshy, red-green plant: the only thing that grows on salt
    OYSTER_BAR = 56  # a bar of oyster shells across a creek: the ford
    STILT_ROOTS = 57  # the cage of roots a red mangrove stands on: you see through it, you do not get through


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
    Ground.BROOK: GroundRule(walk=True, sight=True, shot=True, step=2.0),  # wading takes twice as long
    Ground.FLAGSTONE: GroundRule(walk=True, sight=True, shot=True),
    Ground.WALL: GroundRule(walk=False, sight=False, shot=False),
    Ground.PILLAR: GroundRule(walk=False, sight=False, shot=False),
    Ground.RUBBLE: GroundRule(walk=True, sight=True, shot=True),
    Ground.CAMPFIRE: GroundRule(walk=False, sight=True, shot=True),
    Ground.BOULDER: GroundRule(walk=False, sight=True, shot=False),
    # The map is seen from above: you look over a drop, but a shot along the edge hits the rock.
    Ground.DROP: GroundRule(walk=False, sight=True, shot=False),
    Ground.SHALLOWS: GroundRule(walk=True, sight=True, shot=True, step=2.0),
    Ground.DEEP_WATER: GroundRule(walk=False, sight=True, shot=True),
    Ground.STEPPING_STONES: GroundRule(walk=True, sight=True, shot=True),
    Ground.BANK: GroundRule(walk=True, sight=True, shot=True),
    Ground.REEDS: GroundRule(walk=True, sight=True, shot=True),
    Ground.FERNS: GroundRule(walk=True, sight=True, shot=True),
    Ground.BRAMBLES: GroundRule(walk=True, sight=True, shot=True, step=2.0),  # pushing through takes twice as long
    Ground.MOSS: GroundRule(walk=True, sight=True, shot=True),
    Ground.HEATHER: GroundRule(walk=True, sight=True, shot=True),
    Ground.TALL_GRASS: GroundRule(walk=True, sight=True, shot=True),
    Ground.PATH: GroundRule(walk=True, sight=True, shot=True, step=0.8),  # a trail walks quicker
    Ground.DEAD_TREE: GroundRule(walk=False, sight=True, shot=False),  # thin and bare: you see past it
    Ground.NOOSE: GroundRule(walk=True, sight=True, shot=True),
    Ground.BONES: GroundRule(walk=True, sight=True, shot=True),
    Ground.STANDING_STONE: GroundRule(walk=False, sight=False, shot=False),
    Ground.ALTAR: GroundRule(walk=False, sight=True, shot=True),
    Ground.GRAVE: GroundRule(walk=True, sight=True, shot=True),
    Ground.OPEN_GRAVE: GroundRule(walk=False, sight=True, shot=True),
    Ground.ASH: GroundRule(walk=True, sight=True, shot=True),
    Ground.CHARRED_BEAM: GroundRule(walk=False, sight=True, shot=True),  # a shot flies over it, like a log
    Ground.CAVE_MOUTH: GroundRule(walk=False, sight=True, shot=False),  # closed for now: a way in comes later
    Ground.RUSTED_BLADE: GroundRule(walk=True, sight=True, shot=True),
    Ground.BANNER: GroundRule(walk=False, sight=True, shot=True),
    Ground.TOTEM: GroundRule(walk=False, sight=True, shot=True),
    Ground.CAULDRON: GroundRule(walk=False, sight=True, shot=False),
    Ground.LIME: GroundRule(walk=True, sight=True, shot=True),
    Ground.STATUE: GroundRule(walk=False, sight=True, shot=False),  # lying down: you see over it
    Ground.WELL: GroundRule(walk=False, sight=True, shot=True),
    Ground.CHARRED_TRUNK: GroundRule(walk=False, sight=False, shot=False),
    Ground.CAPSTONE: GroundRule(walk=False, sight=False, shot=False),
    Ground.PINNACLE: GroundRule(walk=False, sight=False, shot=False),
    Ground.PLANK_ROOT: GroundRule(walk=False, sight=True, shot=False),  # knee high: you see over it, it gives cover
    Ground.SUCKING_MUD: GroundRule(walk=True, sight=True, shot=True, step=3.0),  # it holds every foot
    Ground.PAPYRUS: GroundRule(walk=True, sight=False, shot=False, step=2.0),  # the hiding place of the swamp
    Ground.FLOATING_MAT: GroundRule(walk=True, sight=True, shot=True, step=2.0),  # it sways under you
    Ground.CYPRESS_KNEES: GroundRule(walk=True, sight=True, shot=True, step=2.0),  # like brambles
    Ground.TRACKWAY: GroundRule(walk=True, sight=True, shot=True),  # quick, but out in the open
    Ground.TERMITE_MOUND: GroundRule(walk=False, sight=False, shot=False),
    Ground.MUDFLAT: GroundRule(walk=True, sight=True, shot=True),
    Ground.BREATHING_ROOTS: GroundRule(walk=True, sight=True, shot=True),
    Ground.SHELL_RIDGE: GroundRule(walk=True, sight=True, shot=True),
    Ground.SALT_CRUST: GroundRule(walk=True, sight=True, shot=True),
    Ground.GLASSWORT: GroundRule(walk=True, sight=True, shot=True),
    Ground.OYSTER_BAR: GroundRule(walk=True, sight=True, shot=True),
    Ground.STILT_ROOTS: GroundRule(walk=False, sight=True, shot=False),  # the rule of a boulder: cover, no wall
}

# Water of every kind: it does not burn, and it freezes in a hard winter.
WATER = frozenset({Ground.BROOK, Ground.SHALLOWS, Ground.DEEP_WATER})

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
    Ground.SHALLOWS: "Shallow water",
    Ground.DEEP_WATER: "Deep water",
    Ground.STEPPING_STONES: "Stepping stones",
    Ground.BANK: "Muddy bank",
    Ground.REEDS: "Reeds",
    Ground.FERNS: "Ferns",
    Ground.BRAMBLES: "Brambles",
    Ground.MOSS: "Moss",
    Ground.HEATHER: "Heather",
    Ground.TALL_GRASS: "Tall grass",
    Ground.PATH: "Game trail",
    Ground.DEAD_TREE: "Dead tree",
    Ground.NOOSE: "A noose",
    Ground.BONES: "Bones",
    Ground.STANDING_STONE: "Standing stone",
    Ground.ALTAR: "Stained stone",
    Ground.GRAVE: "Old grave",
    Ground.OPEN_GRAVE: "Open grave",
    Ground.ASH: "Ash",
    Ground.CHARRED_BEAM: "Charred beam",
    Ground.CAVE_MOUTH: "Cave mouth",
    Ground.RUSTED_BLADE: "Rusted iron",
    Ground.BANNER: "Torn banner",
    Ground.TOTEM: "Bone totem",
    Ground.CAULDRON: "Cold cauldron",
    Ground.LIME: "Lime",
    Ground.STATUE: "Fallen statue",
    Ground.WELL: "Old well",
    Ground.CHARRED_TRUNK: "Struck tree",
    Ground.CAPSTONE: "Dolmen",
    Ground.PINNACLE: "Limestone pinnacle",
    Ground.PLANK_ROOT: "Plank root",
    Ground.SUCKING_MUD: "Sucking mud",
    Ground.PAPYRUS: "Papyrus",
    Ground.FLOATING_MAT: "Floating mat",
    Ground.CYPRESS_KNEES: "Cypress knees",
    Ground.TRACKWAY: "Old trackway",
    Ground.TERMITE_MOUND: "Termite mound",
    Ground.MUDFLAT: "Mudflat",
    Ground.BREATHING_ROOTS: "Breathing roots",
    Ground.SHELL_RIDGE: "Shell ridge",
    Ground.SALT_CRUST: "Salt crust",
    Ground.GLASSWORT: "Glasswort",
    Ground.OYSTER_BAR: "Oyster bar",
    Ground.STILT_ROOTS: "Stilt roots",
}

# How long a step onto every kind of ground takes, against a step on open ground: 0 where nobody walks.
_STEP_COSTS = np.zeros(max(GROUND_RULES) + 1, dtype=np.float32)
for _ground, _rule in GROUND_RULES.items():
    _STEP_COSTS[_ground] = _rule.step if _rule.walk else 0.0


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
    # Which way the water flows in every cell: a step (east, south), [x, y, 2]; (0, 0) where it stands still.
    current: np.ndarray = field(default=None, repr=False)
    # The places with a story (see places.py).
    places: tuple = ()
    # Where a carpet of duckweed lies on still water: True there, [x, y]. Only a swamp has it.
    # From further off than a few cells it hides how deep the water under it is.
    duckweed: np.ndarray = field(default=None, repr=False)
    # Where swamp gas bubbles up out of the mud: (x, y) cells. Fire sets it alight.
    vents: tuple = ()
    # The mangrove: how high every cell lies between the tides, [x, y]: 0.0 is the low water line,
    # 1.0 the high water line (see mangrove.py). None on every other map.
    tide_height: np.ndarray | None = field(default=None, repr=False)
    # The mangrove: what every cell is when the water has gone, [x, y] (see mangrove.at_tide).
    dry_ground: np.ndarray | None = field(default=None, repr=False)

    def __post_init__(self) -> None:
        if self.current is None:
            self.current = np.zeros(self.ground.shape + (2,), dtype=np.int8)
        if self.explored is None:
            self.explored = np.zeros(self.ground.shape, dtype=bool)
        if self.elevation is None:
            self.elevation = np.zeros(self.ground.shape, dtype=np.float32)
        if self.duckweed is None:
            self.duckweed = np.zeros(self.ground.shape, dtype=bool)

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

    @property
    def step_costs(self) -> np.ndarray:
        """How long a step onto every cell takes, against a step on open ground; 0 where nobody can stand.

        Whole numbers, so routes can be worked out with them: 1 on dry ground, 2 in water.
        """
        return np.round(_STEP_COSTS[self.ground]).astype(np.int8)

    def step_cost_at(self, x: int, y: int) -> float:
        """How long a step onto (x, y) takes, against a step on open ground."""
        return GROUND_RULES[Ground(int(self.ground[x, y]))].step

    def inside(self, x: int, y: int) -> bool:
        """True when (x, y) is a cell of this map."""
        return 0 <= x < self.width and 0 <= y < self.height

    def can_stand(self, x: int, y: int) -> bool:
        """True when (x, y) is a cell of this map that the player can stand on."""
        return self.inside(x, y) and Ground(int(self.ground[x, y])) not in SOLID

    def squeezes(self, x: int, y: int, to_x: int, to_y: int) -> bool:
        """True when the step from (x, y) to (to_x, to_y) goes aslant between two cells of a drop.

        Two cells of a drop that touch by a corner are one edge: nobody steps between them.
        """
        if x == to_x or y == to_y or not (self.inside(to_x, y) and self.inside(x, to_y)):
            return False
        return self.ground[to_x, y] == Ground.DROP and self.ground[x, to_y] == Ground.DROP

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


CARDINAL_STEP, DIAGONAL_STEP = 2, 3  # what a straight and an aslant step cost a route


def squeezed_into(ground: np.ndarray, step_x: int, step_y: int) -> np.ndarray:
    """For an aslant step (step_x, step_y): True at every cell that cannot be entered by that step.

    That is where the two cells beside the corner are both a drop (see ``LocalMap.squeezes``).
    """
    drop = ground == Ground.DROP
    beside_x = np.zeros_like(drop)  # the cell (x, y - step_y): passed on the way in
    beside_y = np.zeros_like(drop)  # the cell (x - step_x, y)
    if step_y > 0:
        beside_x[:, 1:] = drop[:, :-1]
    else:
        beside_x[:, :-1] = drop[:, 1:]
    if step_x > 0:
        beside_y[1:, :] = drop[:-1, :]
    else:
        beside_y[:-1, :] = drop[1:, :]
    return beside_x & beside_y


def walking_graph(ground: np.ndarray, cost: np.ndarray) -> tcod.path.CustomGraph:
    """A graph for routes over the map with this cost per cell (0 stops): eight ways, never aslant between drops."""
    graph = tcod.path.CustomGraph(cost.shape)
    for step in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        graph.add_edge(step, CARDINAL_STEP, cost=cost)
    for step_x in (1, -1):
        for step_y in (1, -1):
            aslant = np.where(squeezed_into(ground, step_x, step_y), 0, cost)
            graph.add_edge((step_x, step_y), DIAGONAL_STEP, cost=aslant)
    return graph

