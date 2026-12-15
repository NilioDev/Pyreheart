"""Which monsters live on a local map, and where they stand when the player arrives.

Every forest has three groups:

- **A pack of three wolves with a shaman.** The wolves are faster than the
  player and come from all sides; their shaman stays behind them and
  chants spells.
- **A camp** with a troll and two archers, around a campfire in a clearing
  of its own. The troll is slow and strikes with a blow that is seen
  coming; the archers keep their distance and shoot. They keep to their
  camp until one of them sees the player: then it calls the others.
- **Two loose wolves**, each on its own somewhere in the forest.

Each starts further from the place where the player arrives than it can
see, so nobody has noticed the player yet: the player sees the monsters
wander first, and chooses when to come closer. The groups start apart from
each other, so the player can take them on one at a time.
"""

import numpy as np

from pyreheart.game.creatures import (
    ARCHER, JUNGLE_SKINS, MANGROVE_SKINS, SHAMAN, SWAMP_SKINS, TROLL, WOLF, Creature, Kind, form_pack,
)  # fmt: skip
from pyreheart.local.landscape import JUNGLE_CHARACTERS, MANGROVE_CHARACTERS, SWAMP_CHARACTERS
from pyreheart.local.local_map import LocalMap

WOLVES_IN_A_PACK = 3
ARCHERS_AT_THE_CAMP = 2
LOOSE_WOLVES = 2
PACK_KEEPS_WITHIN = 3  # how many cells from its leader a wolf of the pack starts, at most
CAMP_KEEPS_WITHIN = 3  # how many cells from their campfire those of the camp start, at most
# How far from the arrival of the player a monster starts: at least this
# many cells further than it sees by day, and at most SPREAD cells beyond that.
BEYOND_ITS_SIGHT = 4
SPREAD = 12
GROUPS_APART = 20  # how many cells the groups start from each other, at least


def monsters_of(local: LocalMap, dice: np.random.Generator) -> list[Creature]:
    """Return the monsters of a local map, each on a free cell of its own."""
    monsters: list[Creature] = []

    # In the jungle and the swamp the same monsters wear another skin.
    skins = {}
    if local.character in JUNGLE_CHARACTERS:
        skins = JUNGLE_SKINS
    elif local.character in MANGROVE_CHARACTERS:
        skins = MANGROVE_SKINS
    elif local.character in SWAMP_CHARACTERS:
        skins = SWAMP_SKINS

    def place(kind: Kind, **where) -> Creature:
        kind = skins.get(kind, kind)
        monsters.append(_placed(kind, local, dice, {monster.place for monster in monsters}, **where))
        return monsters[-1]

    # The camp lies where the map has its campfire. On a map without one, the troll picks the spot.
    camp = local.camp
    troll = place(TROLL, near=camp, within=CAMP_KEEPS_WITHIN)
    home = camp or troll.place
    archers = [place(ARCHER, near=home, within=CAMP_KEEPS_WITHIN) for _ in range(ARCHERS_AT_THE_CAMP)]
    form_pack([troll, *archers])
    if camp is not None:
        for monster in (troll, *archers):
            monster.home = camp

    # The pack: the wolves lead, the shaman is the last of it and follows.
    leader = place(WOLF, apart_from=[home])
    pack = [leader] + [place(WOLF, near=leader.place) for _ in range(WOLVES_IN_A_PACK - 1)]
    pack.append(place(SHAMAN, near=leader.place))
    form_pack(pack)

    loose: list[Creature] = []
    for _ in range(LOOSE_WOLVES):
        loose.append(place(WOLF, apart_from=[home, leader.place, *(wolf.place for wolf in loose)]))
    return [*pack, troll, *archers, *loose]


def _placed(
    kind: Kind,
    local: LocalMap,
    dice: np.random.Generator,
    taken: set,
    near: tuple[int, int] | None = None,
    within: int = PACK_KEEPS_WITHIN,
    apart_from: list[tuple[int, int]] | None = None,
) -> Creature:
    """Put a monster on a free cell out of its own sight of the arrival.

    With ``near``, at most ``within`` cells from that place. With
    ``apart_from``, at least GROUPS_APART cells from each of those places,
    if the map has room for that.
    """
    arrival_x, arrival_y = local.arrival
    xs, ys = np.nonzero(local.walkable)
    distance = np.hypot(xs - arrival_x, ys - arrival_y)
    nearest = kind.sight + BEYOND_ITS_SIGHT
    free = (distance >= nearest) & (distance <= nearest + SPREAD)
    if near is not None:
        close = np.maximum(np.abs(xs - near[0]), np.abs(ys - near[1])) <= within
        free = close & (distance >= nearest) if (close & (distance >= nearest)).sum() > len(taken) else close
    apart = free.copy()
    for other_x, other_y in apart_from or []:
        apart &= np.hypot(xs - other_x, ys - other_y) >= GROUPS_APART
    if apart.sum() > len(taken):
        free = apart
    spots = [spot for spot in zip(xs[free].tolist(), ys[free].tolist()) if spot not in taken]
    x, y = spots[int(dice.integers(len(spots)))]
    return Creature(kind, x, y)
