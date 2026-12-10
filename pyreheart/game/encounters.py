"""Which monsters live on a local map, and where they stand when the player arrives.

For now every forest has the same two: a wolf and a troll. They are there
to try out who is next (see timeline.py): the wolf is faster than the
player, the troll slower. The groups of the combat trial come later.

Each starts further from the place where the player arrives than it can
see, so nobody has noticed the player yet: the player sees the monsters
wander first, and chooses when to come closer.
"""

import numpy as np

from pyreheart.game.creatures import TROLL, WOLF, Creature, Kind
from pyreheart.local.local_map import LocalMap

FIRST_MONSTERS = (WOLF, TROLL)
# How far from the arrival of the player a monster starts: at least this
# many cells further than it sees by day, and at most SPREAD cells beyond that.
BEYOND_ITS_SIGHT = 4
SPREAD = 12


def monsters_of(local: LocalMap, dice: np.random.Generator) -> list[Creature]:
    """Return the monsters of a local map, each on a free cell of its own."""
    monsters: list[Creature] = []
    for kind in FIRST_MONSTERS:
        taken = {monster.place for monster in monsters}
        monsters.append(_placed(kind, local, dice, taken))
    return monsters


def _placed(kind: Kind, local: LocalMap, dice: np.random.Generator, taken: set) -> Creature:
    arrival_x, arrival_y = local.arrival
    xs, ys = np.nonzero(local.walkable)
    distance = np.hypot(xs - arrival_x, ys - arrival_y)
    nearest = kind.sight + BEYOND_ITS_SIGHT
    free = (distance >= nearest) & (distance <= nearest + SPREAD)
    spots = [spot for spot in zip(xs[free].tolist(), ys[free].tolist()) if spot not in taken]
    x, y = spots[int(dice.integers(len(spots)))]
    return Creature(kind, x, y)
