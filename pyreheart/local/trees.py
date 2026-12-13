"""Trees on a local map: a trunk with a crown around it.

A tree takes up more than one cell. Its trunk is one cell and stops whoever
walks into it. Its crown spreads over the cells around the trunk, and
everybody can walk under it. So a forest is full of trees and still easy to
walk through, and a trunk is something to take cover behind.

The shape of a crown is drawn with characters, one row per line:

- ``T`` is the trunk, with crown above it.
- ``█`` is a cell that is all crown.
- ``▄ ▀ ▌ ▐`` are cells that are half crown. They round the corners.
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


TREE_NAMES = {
    TreeKind.OAK: "Oak",
    TreeKind.OLD_OAK: "Old oak",
    TreeKind.BEECH: "Beech",
    TreeKind.BIRCH: "Birch",
    TreeKind.PINE: "Pine",
    TreeKind.SPRUCE: "Spruce",
    TreeKind.TALL_SPRUCE: "Tall spruce",
}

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
}

FULL_BLOCKS = "█T"  # cells that are all crown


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
