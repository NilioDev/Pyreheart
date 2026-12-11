"""Which monsters live on a local map, and where they stand when the player arrives.

For now every forest has the same: a pack of three wolves with a shaman, a
troll and two archers. The wolves are faster than the player and come
from all sides; their shaman stays behind them and chants spells; the
troll is slower and strikes with a blow that is seen coming; the archers
keep their distance and shoot. The groups of the combat trial come later.

Each starts further from the place where the player arrives than it can
see, so nobody has noticed the player yet: the player sees the monsters
wander first, and chooses when to come closer.
"""

import numpy as np

from pyreheart.game.creatures import ARCHER, SHAMAN, TROLL, WOLF, Creature, Kind, form_pack
from pyreheart.local.local_map import LocalMap

WOLVES_IN_A_PACK = 3
ARCHERS_TOGETHER = 2
PACK_KEEPS_WITHIN = 3  # how many cells from its leader a wolf of the pack starts, at most
# How far from the arrival of the player a monster starts: at least this
# many cells further than it sees by day, and at most SPREAD cells beyond that.
BEYOND_ITS_SIGHT = 4
SPREAD = 12


def monsters_of(local: LocalMap, dice: np.random.Generator) -> list[Creature]:
    """Return the monsters of a local map, each on a free cell of its own."""
    leader = _placed(WOLF, local, dice, set())
    troll = _placed(TROLL, local, dice, {leader.place})
    pack = [leader]
    for _ in range(WOLVES_IN_A_PACK - 1):
        taken = {monster.place for monster in (*pack, troll)}
        pack.append(_placed(WOLF, local, dice, taken, near=leader.place))
    form_pack(pack)
    # The archers come last, so that the wolves and the troll are where they were before there were archers.
    archers = [_placed(ARCHER, local, dice, {monster.place for monster in (*pack, troll)})]
    for _ in range(ARCHERS_TOGETHER - 1):
        taken = {monster.place for monster in (*pack, troll, *archers)}
        archers.append(_placed(ARCHER, local, dice, taken, near=archers[0].place))
    form_pack(archers)
    # The shaman of the wolves comes after everyone, for the same reason. It is the last of
    # its pack: the wolves lead, the shaman follows.
    others = [*pack, troll, *archers]
    shaman = _placed(SHAMAN, local, dice, {monster.place for monster in others}, near=leader.place)
    form_pack([*pack, shaman])
    return [*others, shaman]


def _placed(
    kind: Kind, local: LocalMap, dice: np.random.Generator, taken: set, near: tuple[int, int] | None = None
) -> Creature:
    """Put a monster on a free cell out of its own sight of the arrival; with ``near``, close to that place."""
    arrival_x, arrival_y = local.arrival
    xs, ys = np.nonzero(local.walkable)
    distance = np.hypot(xs - arrival_x, ys - arrival_y)
    nearest = kind.sight + BEYOND_ITS_SIGHT
    free = (distance >= nearest) & (distance <= nearest + SPREAD)
    if near is not None:
        close = np.maximum(np.abs(xs - near[0]), np.abs(ys - near[1])) <= PACK_KEEPS_WITHIN
        free = close & (distance >= nearest) if (close & (distance >= nearest)).sum() > len(taken) else close
    spots = [spot for spot in zip(xs[free].tolist(), ys[free].tolist()) if spot not in taken]
    x, y = spots[int(dice.integers(len(spots)))]
    return Creature(kind, x, y)
