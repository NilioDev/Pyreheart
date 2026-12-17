"""Trees on a local map: a trunk with a crown around it.

A tree takes up more than one cell. Its trunk is one cell and stops whoever
walks into it. Its crown spreads over the cells around the trunk, and
everybody can walk under it. So a forest is full of trees and still easy to
walk through, and a trunk is something to take cover behind.

The shape of a crown is drawn with characters, one row per line:

- ``T`` is the trunk, with crown above it.
- ``█`` is a cell that is all crown.
- ``▄ ▀ ▌ ▐`` are cells that are half crown, and the quarter blocks
  ``▘ ▝ ▖ ▗ ▛ ▜ ▙ ▟`` cells that are a quarter or three quarters crown.
  They round the edge. The shapes below are drawn with half blocks only;
  ``rounder`` smooths them on a grid of quarters (see there).
- ``▒`` is thin crown: the ground shows through.
- a space is no crown.

Every kind of tree has its own shapes, so it can be told apart at a glance:
an oak is round, a spruce is a star.
"""

from dataclasses import dataclass
from enum import IntEnum


class TreeKind(IntEnum):
    """Every kind of tree. The number is what a local map stores."""

    OAK = 0
    OLD_OAK = 1
    BEECH = 2
    BIRCH = 3
    PINE = 4
    SPRUCE = 5
    TALL_SPRUCE = 6
    # The trees of the jungle.
    IRONWOOD = 7  # the roof: a dark, closed crown
    STRANGLER_FIG = 8  # a fig that grew around a tree and took its place
    KAPOK = 9  # a giant above the roof, standing on plank roots
    TREE_FERN = 10  # a fern as high as a man, under the roof
    PALM = 11  # in groups, where it is wet
    MORICHE_PALM = 12  # a palm that stands in the water of a drowned forest
    TRUMPET_TREE = 13  # thin and quick, it fills a gap where an old tree fell
    # The trees of the swamp.
    BALD_CYPRESS = 14  # stands in the water, a thin crown hung with moss, knees around its foot
    OLD_BALD_CYPRESS = 15  # the same, centuries old and wide
    WATER_TUPELO = 16  # a swollen foot in shallow water, a round crown
    SCREW_PINE = 17  # a pandanus on stilt roots, a crown of long spiky leaves
    SAGO_PALM = 18  # a palm of wet ground, in clumps
    RAFFIA_PALM = 19  # a palm with the longest leaves there are, on the islands
    RAMIN = 20  # the roof of the peat swamp forest
    # The trees of the mangrove.
    RED_MANGROVE = 21  # stands in the tide on a cage of stilt roots
    OLD_RED_MANGROVE = 22  # the same, old and wide, on a wider cage
    GREY_MANGROVE = 23  # higher up the mud, among thousands of breathing roots that stick up like pencils
    BUTTONWOOD = 24  # on the ridges, where the tide hardly comes
    NIPA_PALM = 25  # a palm without a stem, in the soft mud of a creek or a river mouth
    COCONUT_PALM = 26  # on the sand towards the sea


TREE_NAMES = {
    TreeKind.OAK: "Oak",
    TreeKind.OLD_OAK: "Old oak",
    TreeKind.BEECH: "Beech",
    TreeKind.BIRCH: "Birch",
    TreeKind.PINE: "Pine",
    TreeKind.SPRUCE: "Spruce",
    TreeKind.TALL_SPRUCE: "Tall spruce",
    TreeKind.IRONWOOD: "Ironwood",
    TreeKind.STRANGLER_FIG: "Strangler fig",
    TreeKind.KAPOK: "Kapok",
    TreeKind.TREE_FERN: "Tree fern",
    TreeKind.PALM: "Palm",
    TreeKind.MORICHE_PALM: "Moriche palm",
    TreeKind.TRUMPET_TREE: "Trumpet tree",
    TreeKind.BALD_CYPRESS: "Bald cypress",
    TreeKind.OLD_BALD_CYPRESS: "Old cypress",  # "old bald cypress" does not fit in a message
    TreeKind.WATER_TUPELO: "Water tupelo",
    TreeKind.SCREW_PINE: "Screw pine",
    TreeKind.SAGO_PALM: "Sago palm",
    TreeKind.RAFFIA_PALM: "Raffia palm",
    TreeKind.RAMIN: "Ramin",
    TreeKind.RED_MANGROVE: "Red mangrove",
    TreeKind.OLD_RED_MANGROVE: "Old mangrove",  # "old red mangrove" does not fit in a message
    TreeKind.GREY_MANGROVE: "Grey mangrove",
    TreeKind.BUTTONWOOD: "Buttonwood",
    TreeKind.NIPA_PALM: "Nipa palm",
    TreeKind.COCONUT_PALM: "Coconut palm",
}
# The trees of the jungle (see JUNGLE in landscape.py): evergreen, so no bare branches in winter.
JUNGLE_TREES = frozenset(range(TreeKind.IRONWOOD, TreeKind.TRUMPET_TREE + 1))
# The trees of the swamp (see swamp.py): evergreen too. The swamp also has strangler figs and moriche palms.
SWAMP_TREES = frozenset(range(TreeKind.BALD_CYPRESS, TreeKind.RAMIN + 1))
# The trees of the mangrove (see mangrove.py). The red mangroves stand on a cage of stilt roots.
MANGROVE_TREES = frozenset(range(TreeKind.RED_MANGROVE, TreeKind.COCONUT_PALM + 1))
STILT_TREES = frozenset({TreeKind.RED_MANGROVE, TreeKind.OLD_RED_MANGROVE})

_SMALL_ROUND = ("▄█▄", "█T█", "▀█▀")
_ROUND = (" ▄█▄ ", "▄███▄", "██T██", "▀███▀", " ▀█▀ ")
_FULL_ROUND = ("▄███▄", "█████", "██T██", "█████", "▀███▀")
_GIANT = (" ▄███▄ ", "▄█████▄", "███████", "███T███", "███████", "▀█████▀", " ▀███▀ ")
_SMALL_OVAL = ("▄██▄", "█T██", "▀██▀")
_LOBED = (" ▄▄ ▄ ", "▄██▄█▄", "███T██", "▀████▌", " ▀██▀ ")
_LOPSIDED = ("▄██▄  ", "████▄ ", "██T███", "▀████▀", " ▀▀   ")
_BROAD = (" ▄████▄ ", "▄██████▄", "███T████", "▀██████▀", "  ▀▀▀▀  ")
_GIANT_LOBED = (" ▄██▄▄ ", "▄██████", "███████", "██T████", "▀██████", " ▀████▀", "  ▀▀   ")
_PINE_FLAT = ("▄███▄▄", "██T██▀", " ▀▀   ")
_THIN = ("▄▒▄", "▒T▒", "▀▒▀")
_THIN_SMALL = (" ▒ ", "▒T▒", " ▒ ")
_UMBRELLA = ("▄██▄ ", "█T██▌", " ▀█▀ ")
_UMBRELLA_WEST = (" ▄██▄", "▐██T█", " ▀█▀ ")
_SMALL_STAR = (" ▄ ", "▐T▌", " ▀ ")
_STAR = ("  ▄  ", " ▄█▄ ", "▐█T█▌", " ▀█▀ ", "  ▀  ")

# The jungle: a giant that stands above the roof, palms with fronds, a fern, a thin umbrella.
_EMERGENT = (
    "   ▄███▄   ", " ▄███████▄ ", "▄█████████▄", "███████████", "█████T█████", "███████████",
    "▀█████████▀", " ▀███████▀ ", "   ▀███▀   ",
)  # fmt: skip
_EMERGENT_LOBED = (
    "  ▄██▄ ▄▄  ", " ▄████████▄", "▄█████████▀", "██████████ ", "████T█████▄", "▀██████████",
    " ▀████████▀", "  ▀██▀▀█▀  ",
)  # fmt: skip
_WIDE = ("  ▄███▄  ", "▄███████▄", "█████████", "████T████", "█████████", "▀███████▀", "  ▀███▀  ")
_PALM = ("▒ ▄ ▒", " ▀█▀ ", "▐█T█▌", " ▄█▄ ", "▒ ▀ ▒")
_PALM_SMALL = ("▒▄▒", "▐T▌", "▒▀▒")
_FERN = (" ▒ ", "▒T▒", " ▒ ")
_UMBRELLA_THIN = (" ▄▒▄ ", "▒█▒█▒", "▄▒T▒▄", "▒█▒█▒", " ▀▒▀ ")

# The swamp: a cypress has a thin, feathery crown; a screw pine a few spiky tufts.
_FEATHER = (" ▒▄▒ ", "▒███▒", "▄█T█▄", "▒███▒", " ▒▀▒ ")
_FEATHER_BIG = ("  ▒▄▒  ", " ▄███▄ ", "▒█████▒", "▄██T██▄", "▒█████▒", " ▀███▀ ", "  ▒▀▒  ")
_FEATHER_SMALL = ("▒▄▒", "█T█", "▒▀▒")
_SCREW = ("▒ ▒", " T ", "▒ ▒")

# The mangrove: a red mangrove is a small crown on a cage of roots; the corners stay open, so the roots show.
_STILT = (" ▄ ", "▐T▌", " ▀ ")
_OLD_STILT = (" ▄█▄ ", "▄███▄", "██T██", "▀███▀", " ▀█▀ ")
_NIPA = ("▒ ▒", " T ", "▒ ▒")

# A cell is cut in four quarters: top-left, top-right, bottom-left, bottom-right.
_QUARTERS = {
    " ": 0, "▘": 1, "▝": 2, "▀": 3, "▖": 4, "▌": 5, "▛": 7,
    "▗": 8, "▐": 10, "▜": 11, "▄": 12, "▙": 13, "▟": 14, "█": 15,
}  # fmt: skip
_BLOCK_OF = {quarters: block for block, quarters in _QUARTERS.items()}
# How far around a quarter is looked to smooth the edge, in quarters, and how much of it must be crown.
_SMOOTH_REACH = 2
_SMOOTH_FILL = 0.45


def rounder(shape: tuple[str, ...]) -> tuple[str, ...]:
    """Make the edge of a crown round, so its steps of half blocks become a smooth curve.

    The shape is blown up to a grid of quarters, two by two per cell. A quarter
    is crown when at least _SMOOTH_FILL of the quarters in a small round
    window around it are crown: sharp outer corners are cut off and inner
    corners filled, and the crown keeps its size. Then every cell becomes the
    block of its quarters again. The trunk and thin crown (``▒``) stay as they are.
    """
    width = max(len(line) for line in shape) + 2  # an empty cell all round, so the edge can grow a little
    rows = [" " * width] + [" " + line.ljust(width - 2) + " " for line in shape] + [" " * width]
    full = {"T", "▒"}
    grid = [[False] * (width * 2) for _ in range(len(rows) * 2)]
    for y, line in enumerate(rows):
        for x, block in enumerate(line):
            quarters = 15 if block in full else _QUARTERS[block]
            for bit, (dy, dx) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))):
                grid[2 * y + dy][2 * x + dx] = bool(quarters & (1 << bit))
    reach = _SMOOTH_REACH
    window = [(dy, dx) for dy in range(-reach, reach + 1) for dx in range(-reach, reach + 1) if dx * dx + dy * dy <= reach * reach + 1]
    height2, width2 = len(grid), len(grid[0])
    smooth = [
        [
            sum(grid[y + dy][x + dx] for dy, dx in window if 0 <= y + dy < height2 and 0 <= x + dx < width2)
            >= _SMOOTH_FILL * len(window)
            for x in range(width2)
        ]
        for y in range(height2)
    ]
    out = []
    for y, line in enumerate(rows):
        cells = ""
        for x, block in enumerate(line):
            if block in full:
                cells += block
                continue
            quarters = sum(1 << bit for bit, (dy, dx) in enumerate(((0, 0), (0, 1), (1, 0), (1, 1))) if smooth[2 * y + dy][2 * x + dx])
            cells += _BLOCK_OF.get(quarters, " ")  # two quarters aslant (▚ ▞) read as noise: left out
        out.append(cells)
    while not out[0].strip():
        out.pop(0)
    while not out[-1].strip():
        out.pop()
    left = min(len(line) - len(line.lstrip()) for line in out if line.strip())
    right = max(len(line.rstrip()) for line in out)
    return tuple(line[left:right].ljust(right - left) for line in out)


# Crowns that are meant to be pointed or thin keep their shape: the stars of spruces, palms, ferns.
_POINTED = {_STAR, _SMALL_STAR, _PALM, _PALM_SMALL, _FERN, _THIN, _THIN_SMALL, _SCREW, _NIPA, _STILT, _UMBRELLA_THIN}

# The crowns each kind of tree can have. A tree picks one of them. Many
# shapes and sizes, lobed and lopsided too, so that in a closed forest one
# crown can be told from the next.
CROWNS = {
    TreeKind.OAK: (_SMALL_ROUND, _ROUND, _SMALL_OVAL, _LOBED, _LOPSIDED),
    TreeKind.OLD_OAK: (_ROUND, _FULL_ROUND, _LOBED, _BROAD),
    TreeKind.BEECH: (_GIANT, _GIANT_LOBED, _BROAD),
    TreeKind.BIRCH: (_THIN, _THIN_SMALL),
    TreeKind.PINE: (_UMBRELLA, _UMBRELLA_WEST, _SMALL_ROUND, _PINE_FLAT),
    TreeKind.SPRUCE: (_SMALL_STAR,),
    TreeKind.TALL_SPRUCE: (_STAR,),
    TreeKind.IRONWOOD: (_ROUND, _FULL_ROUND, _LOBED, _BROAD, _GIANT_LOBED, _GIANT),
    TreeKind.STRANGLER_FIG: (_BROAD, _GIANT, _WIDE, _GIANT_LOBED),
    TreeKind.KAPOK: (_EMERGENT, _EMERGENT_LOBED),
    TreeKind.TREE_FERN: (_FERN, _THIN),
    TreeKind.PALM: (_PALM, _PALM_SMALL, _PALM),
    TreeKind.MORICHE_PALM: (_PALM, _PALM_SMALL),
    TreeKind.TRUMPET_TREE: (_UMBRELLA_THIN,),
    TreeKind.BALD_CYPRESS: (_FEATHER, _FEATHER_SMALL, _FEATHER),
    TreeKind.OLD_BALD_CYPRESS: (_FEATHER_BIG,),
    TreeKind.WATER_TUPELO: (_ROUND, _SMALL_ROUND, _LOBED),
    TreeKind.SCREW_PINE: (_SCREW, _THIN_SMALL),
    TreeKind.SAGO_PALM: (_PALM, _PALM_SMALL),
    TreeKind.RAFFIA_PALM: (_PALM,),
    TreeKind.RAMIN: (_ROUND, _FULL_ROUND, _LOBED, _BROAD, _GIANT_LOBED),
    TreeKind.RED_MANGROVE: (_STILT,),
    TreeKind.OLD_RED_MANGROVE: (_OLD_STILT,),
    TreeKind.GREY_MANGROVE: (_SMALL_ROUND, _SMALL_OVAL, _ROUND, _LOPSIDED),
    TreeKind.BUTTONWOOD: (_ROUND, _LOBED, _SMALL_ROUND),
    TreeKind.NIPA_PALM: (_PALM_SMALL, _NIPA),
    TreeKind.COCONUT_PALM: (_PALM, _PALM_SMALL),
}
CROWNS = {
    kind: tuple(shape if shape in _POINTED else rounder(shape) for shape in shapes) for kind, shapes in CROWNS.items()
}

FULL_BLOCKS = "█T"  # cells that are all crown


def crown_reach(kinds) -> int:
    """How many cells the widest crown of these kinds of tree reaches from its trunk, in any direction."""
    reach = 0
    for kind in kinds:
        for shape in CROWNS[kind]:
            trunk_row = next(row for row, line in enumerate(shape) if "T" in line)
            trunk_column = shape[trunk_row].index("T")
            for row, line in enumerate(shape):
                for column, block in enumerate(line):
                    if block != " ":
                        reach = max(reach, abs(row - trunk_row), abs(column - trunk_column))
    return reach


@dataclass(frozen=True)
class Tree:
    """One tree on a local map."""

    x: int  # the cell of the trunk
    y: int
    kind: TreeKind
    crown: int  # which of the crowns of its kind this tree has

    @property
    def name(self) -> str:
        return TREE_NAMES[self.kind]

    @property
    def shape(self) -> tuple[str, ...]:
        return CROWNS[self.kind][self.crown]

    @property
    def reach(self) -> int:
        """How many cells the crown is wide: a measure for how big the tree is."""
        return len(self.shape[0])

    def crown_cells(self) -> list[tuple[int, int, str]]:
        """Every cell of the crown as (x, y, block), in cells of the local map.

        ``block`` is one of the characters explained at the top of this file.
        """
        shape = self.shape
        trunk_row = next(row for row, line in enumerate(shape) if "T" in line)
        trunk_column = shape[trunk_row].index("T")
        return [
            (self.x + column - trunk_column, self.y + row - trunk_row, block)
            for row, line in enumerate(shape)
            for column, block in enumerate(line)
            if block != " "
        ]
