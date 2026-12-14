"""Places with a story on a local map.

Besides the ruin and the camp, a region has one or two places that tell
something happened here, in the dark tone of the world: a gallows tree, a
circle of standing stones, old graves, a burnt-down hut, the mouth of a cave.
Near the camp lie bones: whoever lives there leaves them, and they warn the
player that it is close. A place gives no reward (yet); it is there to see,
and to find your way by.

Which places a region can have comes with its character (see landscape.py).
A place wants flat, dry ground, away from the other places, the water and
the edge of the map. It keeps the ground around it open, and a trail leads
to it (see paths.py).

Every place remembers who made it (``builder``), so a people with its own
way of building can be added later without making the maps again.
"""

from dataclasses import dataclass

import numpy as np

from pyreheart.local.local_map import Ground
from pyreheart.worldgen.noise import derive_seed, hash01

GALLOWS = "gallows tree"
STONE_CIRCLE = "stone circle"
GRAVES = "old graves"
BURNT_HUT = "burnt hut"
CAVE = "cave mouth"
BONES = "bones"
BATTLEFIELD = "old battlefield"
DROWNED_CHAPEL = "drowned chapel"
TOTEMS = "witch's totems"
PLAGUE_PIT = "plague pit"
FALLEN_STATUE = "fallen statue"
OLD_WELL = "old well"
STRUCK_TREE = "struck tree"
DOLMEN = "dolmen"

# How much room every place takes: its clearing reaches this far from its middle.
ROOM = {
    GALLOWS: 4, STONE_CIRCLE: 7, GRAVES: 6, BURNT_HUT: 5, CAVE: 4, BONES: 3, BATTLEFIELD: 8, DROWNED_CHAPEL: 6,
    TOTEMS: 5, PLAGUE_PIT: 5, FALLEN_STATUE: 5, OLD_WELL: 4, STRUCK_TREE: 4, DOLMEN: 4,
}  # fmt: skip
EDGE = 16  # a place keeps this far from the edge of the map
FROM_WATER = 6  # and this far from the water
APART = 22  # two places lie at least this far apart (and from the ruin, the camp and the arrival)
FLAT = 0.03  # a place looks for land that rises and falls no more than this; elsewhere it levels it
LEVEL_FADE = 4  # cells: the levelled land fades into the land around it over this many cells
SECOND_PLACE = 0.55  # the chance that a region has a second place
THIRD_PLACE = 0.15  # and a third
# No trunk stands this much closer than the edge of a place's room plus the widest crown,
# so no crown hangs over the place itself.
CROWN_REACH = 3
BONES_FROM_CAMP = (9, 13)  # the bones lie this far from the campfire
UNKNOWN = "unknown"  # the builder of a place nobody knows the makers of (yet)


@dataclass(frozen=True)
class Place:
    """One place with a story on a local map."""

    kind: str
    x: int  # its middle
    y: int
    door: tuple[int, int]  # the open cell a trail leads to
    builder: str = UNKNOWN


def lay_places(
    ground: np.ndarray,
    height: np.ndarray,
    from_water: np.ndarray,
    taken: list[tuple[int, int]],
    camp: tuple[int, int],
    arrival: tuple[int, int],
    choices: tuple[tuple[str, int], ...],
    seed: int,
) -> list[Place]:
    """Lay the places of a region into ``ground`` and return them.

    ``taken`` are the middles of what lies on the map already (ruin, camp,
    arrival); ``choices`` the places its character can have, with how often each is picked.
    """
    seed = derive_seed(seed, "places")
    places = [_lay_bones(ground, camp, arrival, seed)]
    roll = hash01(seed, 1)[0]
    count = 1 + (roll < SECOND_PLACE) + (roll < THIRD_PLACE)
    kinds = []
    for number in range(count):
        left = tuple((kind, weight) for kind, weight in choices if kind not in kinds)
        if not left:
            break
        kinds.append(_pick(left, hash01(seed, 2, number)[0]))
    others = list(taken)
    for number, kind in enumerate(kinds):
        spot = _cave_spot(ground, others, seed) if kind == CAVE else _flat_spot(ground, height, from_water, others, kind, seed + number)
        if spot is None:
            continue
        if kind != CAVE:
            _level(ground, height, spot, ROOM[kind])
        place = _STAMPS[kind](ground, spot, seed + number)
        places.append(place)
        others.append(spot)
    return places


def _pick(choices, roll: float) -> str:
    total = sum(weight for _, weight in choices)
    for kind, weight in choices:
        roll -= weight / total
        if roll < 0:
            return kind
    return choices[-1][0]


def _flat_spot(ground, height, from_water, others, kind, seed) -> tuple[int, int] | None:
    """The best spot for a place: flat, dry, open, and away from everything else."""
    size = ground.shape[0]
    room = ROOM[kind]
    best, best_score = None, -1e9
    for attempt in range(160):
        x = EDGE + int(hash01(seed, 20, attempt)[0] * (size - 2 * EDGE))
        y = EDGE + int(hash01(seed, 21, attempt)[0] * (size - 2 * EDGE))
        area = (slice(x - room, x + room + 1), slice(y - room, y + room + 1))
        apart = min((float(np.hypot(x - ox, y - oy)) for ox, oy in others), default=99.0)
        rise = float(np.ptp(height[area]))
        dry = float(from_water[area].min())
        score = min(apart, APART) * 2 + min(dry, FROM_WATER) * 3 - 400 * max(rise - FLAT, 0.0)
        if apart >= APART and dry >= FROM_WATER and rise <= FLAT:
            return x, y
        if score > best_score:
            best, best_score = (x, y), score
    return best if best_score > 0 else None


def _cave_spot(ground, others, seed) -> tuple[int, int] | None:
    """A spot on a straight stretch of a drop, where the mouth of a cave can open."""
    size = ground.shape[0]
    drop = ground == Ground.DROP
    row = drop[:-2, :] & drop[1:-1, :] & drop[2:, :]  # three drop cells side by side, east to west
    xs, ys = np.nonzero(row)
    good = (xs > EDGE) & (xs < size - EDGE - 3) & (ys > EDGE) & (ys < size - EDGE)
    xs, ys = xs[good] + 1, ys[good]
    if not len(xs):
        return None
    apart = np.min([np.hypot(xs - ox, ys - oy) for ox, oy in others], axis=0) if others else np.full(len(xs), 99.0)
    far = np.nonzero(apart >= APART)[0]
    if not len(far):
        return None
    pick = far[int(hash01(seed, 30)[0] * len(far))]
    return int(xs[pick]), int(ys[pick])


def _level(ground, height, spot, room):
    """Make the land under a place level, fading into the land around it; drops in it go.

    People build, bury and gather on level ground. Changes ``height`` in place.
    """
    x, y = spot
    size = ground.shape[0]
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    distance = np.hypot(xs - x, ys - y)
    inside = distance <= room
    level = float(height[inside].mean())
    weight = np.clip((room + LEVEL_FADE - distance) / LEVEL_FADE, 0.0, 1.0)
    height[...] = height * (1.0 - weight) + level * weight
    ground[(distance <= room + 1) & (ground == Ground.DROP)] = Ground.GRASS


def _clear(ground, spot, room, keep=()):
    """Make the ground around a place open forest floor: no rocks, drops or water's edge stand in it."""
    x, y = spot
    size = ground.shape[0]
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    inside = np.hypot(xs - x, ys - y) <= room
    blocked = np.isin(ground, [Ground.BOULDER, Ground.DROP, Ground.BUSH, Ground.LOG]) & ~np.isin(ground, keep)
    ground[inside & blocked] = Ground.GRASS
    return inside


def _scatter(ground, spot, reach, share, kind, seed, salt):
    """Lay ``kind`` on about ``share`` of the open cells within ``reach`` of ``spot``."""
    x, y = spot
    for dx in range(-reach, reach + 1):
        for dy in range(-reach, reach + 1):
            cx, cy = x + dx, y + dy
            if ground[cx, cy] in (Ground.GRASS, Ground.UNDERGROWTH) and hash01(seed, salt, cx, cy)[0] < share:
                ground[cx, cy] = kind


def _lay_bones(ground, camp, arrival, seed) -> Place:
    """Bones near the camp, on the side the player comes from: a warning."""
    away = np.array(arrival, dtype=float) - np.array(camp, dtype=float)
    length = float(np.hypot(*away)) or 1.0
    near, far = BONES_FROM_CAMP
    reach = near + int(hash01(seed, 40)[0] * (far - near + 1))
    bend = (hash01(seed, 41)[0] - 0.5) * 1.2  # not always right in the way
    ux, uy = away / length
    ux, uy = ux * np.cos(bend) - uy * np.sin(bend), ux * np.sin(bend) + uy * np.cos(bend)
    size = ground.shape[0]
    x = int(np.clip(round(camp[0] + ux * reach), 4, size - 5))
    y = int(np.clip(round(camp[1] + uy * reach), 4, size - 5))
    _clear(ground, (x, y), 2)
    ground[x, y] = Ground.BONES  # a ribcage
    _scatter(ground, (x, y), 2, 0.3, Ground.BONES, seed, 42)
    return Place(BONES, x, y, (x, y))


def _gallows(ground, spot, seed) -> Place:
    """A dead tree with a noose from its bough, and bones under it."""
    x, y = spot
    _clear(ground, spot, ROOM[GALLOWS])
    ground[x, y] = Ground.DEAD_TREE
    ground[x + 1, y] = Ground.NOOSE
    for dx, dy in ((1, 1), (2, 1), (0, 2), (2, 2)):
        if hash01(seed, 50, dx, dy)[0] < 0.6:
            ground[x + dx, y + dy] = Ground.BONES
    return Place(GALLOWS, x, y, (x, y + 3))


def _stone_circle(ground, spot, seed) -> Place:
    """A ring of standing stones, a few fallen, with a flat stone in the middle."""
    x, y = spot
    _clear(ground, spot, ROOM[STONE_CIRCLE])
    stones = 9
    turn = hash01(seed, 60)[0] * 6.2832
    for number in range(stones):
        angle = turn + number * 6.2832 / stones
        sx, sy = x + int(round(4.0 * np.cos(angle))), y + int(round(4.0 * np.sin(angle)))
        roll = hash01(seed, 61, number)[0]
        if roll < 0.12:
            continue  # this one is gone
        ground[sx, sy] = Ground.BOULDER if roll < 0.3 else Ground.STANDING_STONE  # fallen, or still standing
    ground[x, y] = Ground.ALTAR
    ground[x + 1, y] = Ground.ALTAR
    return Place(STONE_CIRCLE, x, y, (x, y + 2))


def _graves(ground, spot, seed) -> Place:
    """Two rows of old graves with crooked markers; one is dug open, its earth heaped beside it."""
    x, y = spot
    _clear(ground, spot, ROOM[GRAVES])
    cells = [(x + dx, y + dy) for dy in (-2, 1) for dx in (-3, -1, 1, 3)]
    opened = int(hash01(seed, 70)[0] * len(cells))
    for number, (gx, gy) in enumerate(cells):
        if number == opened:
            ground[gx, gy] = Ground.OPEN_GRAVE
            ground[gx, gy + 1] = Ground.OPEN_GRAVE
            ground[gx + 1, gy] = Ground.BANK  # the earth that was dug out
        elif hash01(seed, 71, number)[0] < 0.85:
            ground[gx, gy] = Ground.GRAVE
    return Place(GRAVES, x, y, (x, y + 4))


def _burnt_hut(ground, spot, seed) -> Place:
    """What is left of a hut that burned down: black beams around a floor of ash."""
    x, y = spot
    _clear(ground, spot, ROOM[BURNT_HUT])
    x0, y0, x1, y1 = x - 2, y - 2, x + 2, y + 1
    for cx in range(x0, x1 + 1):
        for cy in range(y0, y1 + 1):
            on_wall = cx in (x0, x1) or cy in (y0, y1)
            door = cy == y1 and cx == x
            if on_wall and not door and hash01(seed, 80, cx, cy)[0] < 0.6:
                ground[cx, cy] = Ground.CHARRED_BEAM
            else:
                ground[cx, cy] = Ground.ASH
    _scatter(ground, spot, 4, 0.25, Ground.ASH, seed, 81)
    return Place(BURNT_HUT, x, y, (x, y1 + 1))


def _cave(ground, spot, seed) -> Place:
    """The dark mouth of a cave in the face of a drop, with rocks fallen before it."""
    x, y = spot
    for dx in (-1, 0, 1):
        ground[x + dx, y] = Ground.CAVE_MOUTH
    # The low side of the drop is where you stand before the mouth.
    below = y + 1 if ground[x, y + 1] != Ground.DROP else y - 1
    for dx in (-2, 2):
        if ground[x + dx, below] in (Ground.GRASS, Ground.UNDERGROWTH) and hash01(seed, 90, dx)[0] < 0.7:
            ground[x + dx, below] = Ground.BOULDER
    door = (x, below + (1 if below > y else -1))
    # A rock laid earlier must not close the way to the mouth.
    for cell in ((x, below), door):
        if ground[cell] in (Ground.BOULDER, Ground.DROP):
            ground[cell] = Ground.UNDERGROWTH
    return Place(CAVE, x, y, door)


def _battlefield(ground, spot, seed) -> Place:
    """An old battlefield: bones, rusted blades and broken shields in the grass, and a torn banner."""
    x, y = spot
    _clear(ground, spot, ROOM[BATTLEFIELD])
    _scatter(ground, spot, 6, 0.08, Ground.BONES, seed, 100)
    _scatter(ground, spot, 6, 0.06, Ground.RUSTED_BLADE, seed, 101)
    ground[x, y] = Ground.BANNER
    return Place(BATTLEFIELD, x, y, (x, y + 2))


def _drowned_chapel(ground, spot, seed) -> Place:
    """A small chapel sunk into the wet ground: broken walls around a floor under water, reeds outside."""
    x, y = spot
    _clear(ground, spot, ROOM[DROWNED_CHAPEL])
    x0, y0, x1, y1 = x - 3, y - 2, x + 3, y + 2
    for cx in range(x0 - 1, x1 + 2):
        for cy in range(y0 - 1, y1 + 2):
            outside = not (x0 <= cx <= x1 and y0 <= cy <= y1)
            if outside:
                if hash01(seed, 110, cx, cy)[0] < 0.5:
                    ground[cx, cy] = Ground.REEDS
                continue
            on_wall = cx in (x0, x1) or cy in (y0, y1)
            door = cy == y1 and cx == x
            if on_wall and not door:
                ground[cx, cy] = Ground.WALL if hash01(seed, 111, cx, cy)[0] < 0.55 else Ground.RUBBLE
            else:
                ground[cx, cy] = Ground.SHALLOWS
    ground[x, y - 1] = Ground.ALTAR  # the altar, just above the water
    return Place(DROWNED_CHAPEL, x, y, (x, y1 + 2))


def _totems(ground, spot, seed) -> Place:
    """Poles hung with bones and antlers in a ring around a cold cauldron, ash on the ground."""
    x, y = spot
    _clear(ground, spot, ROOM[TOTEMS])
    _scatter(ground, spot, 2, 0.4, Ground.ASH, seed, 120)
    poles = 5
    turn = hash01(seed, 121)[0] * 6.2832
    for number in range(poles):
        angle = turn + number * 6.2832 / poles
        ground[x + int(round(3.0 * np.cos(angle))), y + int(round(3.0 * np.sin(angle)))] = Ground.TOTEM
    ground[x, y] = Ground.CAULDRON
    return Place(TOTEMS, x, y, (x, y + 4))


def _plague_pit(ground, spot, seed) -> Place:
    """A pit where the dead of a plague were thrown, white with lime, bones around its edge."""
    x, y = spot
    _clear(ground, spot, ROOM[PLAGUE_PIT])
    _scatter(ground, spot, 3, 0.45, Ground.LIME, seed, 130)
    _scatter(ground, spot, 3, 0.12, Ground.BONES, seed, 131)
    for dx in (-1, 0, 1):
        for dy in (0, 1):
            ground[x + dx, y + dy] = Ground.OPEN_GRAVE
    return Place(PLAGUE_PIT, x, y, (x, y + 4))


def _fallen_statue(ground, spot, seed) -> Place:
    """The statue of a forgotten lord or god, fallen from its plinth, face down in the grass."""
    x, y = spot
    _clear(ground, spot, ROOM[FALLEN_STATUE])
    ground[x - 2, y] = Ground.ALTAR  # the plinth it stood on
    for dx in (0, 1, 2, 3):
        ground[x + dx, y] = Ground.STATUE
    _scatter(ground, (x + 1, y), 2, 0.25, Ground.RUBBLE, seed, 140)
    return Place(FALLEN_STATUE, x, y, (x, y + 2))


def _old_well(ground, spot, seed) -> Place:
    """An old well, overgrown, with the stones of its edge around it."""
    x, y = spot
    _clear(ground, spot, ROOM[OLD_WELL])
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            ground[x + dx, y + dy] = Ground.FLAGSTONE if hash01(seed, 150, dx, dy)[0] < 0.7 else Ground.RUBBLE
    ground[x, y] = Ground.WELL
    return Place(OLD_WELL, x, y, (x, y + 2))


def _struck_tree(ground, spot, seed) -> Place:
    """A tree struck by lightning: a black, split trunk in a ring of ash, half of it fallen."""
    x, y = spot
    _clear(ground, spot, ROOM[STRUCK_TREE])
    _scatter(ground, spot, 2, 0.5, Ground.ASH, seed, 160)
    ground[x, y] = Ground.CHARRED_TRUNK
    way = 1 if hash01(seed, 161)[0] < 0.5 else -1
    for step in (1, 2, 3):
        ground[x + way * step, y + 1] = Ground.CHARRED_BEAM
    return Place(STRUCK_TREE, x, y, (x, y - 2))


def _dolmen(ground, spot, seed) -> Place:
    """A dolmen: a great flat stone on standing stones, a grave of the first people."""
    x, y = spot
    _clear(ground, spot, ROOM[DOLMEN])
    for dx in (-1, 0, 1):
        for dy in (0, 1):
            ground[x + dx, y + dy] = Ground.CAPSTONE
    ground[x - 2, y + 1] = Ground.STANDING_STONE
    ground[x + 2, y] = Ground.STANDING_STONE
    return Place(DOLMEN, x, y, (x, y + 3))


_STAMPS = {
    GALLOWS: _gallows, STONE_CIRCLE: _stone_circle, GRAVES: _graves, BURNT_HUT: _burnt_hut, CAVE: _cave,
    BATTLEFIELD: _battlefield, DROWNED_CHAPEL: _drowned_chapel, TOTEMS: _totems, PLAGUE_PIT: _plague_pit,
    FALLEN_STATUE: _fallen_statue, OLD_WELL: _old_well, STRUCK_TREE: _struck_tree, DOLMEN: _dolmen,
}  # fmt: skip
