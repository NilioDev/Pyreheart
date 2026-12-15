"""Makes the local map of a swamp region.

A swamp is not a forest with water in it: it is water with land in it. So its
map is made from one field, the *height above the water* of every cell. Above
the water line the ground is firm; just above it, it is soft mud; below it
the water is knee deep; and below DEEP it is too deep to wade. Each of the
seven kinds of swamp (see Character in landscape.py) shapes that field in its
own way: a dome of peat with black pools, a sheet of shallows under cypresses,
a sea of papyrus with lagoons, flooded grass with round islands, a floating
mat with holes in it.

The recipe, in order:

1. The height above the water, from soft noise at the place of every cell in
   the whole world, so neighbouring swamps of a kind run on into each other.
2. Three islands of firm ground: where the player arrives, where the camp is,
   where the ruin stands.
3. The river of the world map, where one runs through the region: it cuts a
   deep channel through everything, with fords of stepping stones.
4. The ground, from the height and the kind.
5. The ruin and the camp, each on its island.
6. An old trackway of planks joins the arrival, the camp, the doors of the
   ruin and the edges where a trail runs on into the next region. Over firm
   ground it is a trail.
7. The trees, each kind where it likes to stand: cypresses in the water,
   palms on the wet edge, ramin on the peat. Cypresses get knees around their
   foot; the ghost forest gets dead trees; the flood plain termite mounds.
8. Last, every cell one can stand on is made reachable: a piece of land cut
   off by deep water gets a few planks over it (or, in a reed sea and a
   quaking bog, a floating mat).
9. On still water a carpet of duckweed (where the kind has it), and the
   vents where swamp gas bubbles up out of the mud.
"""

from dataclasses import replace

import numpy as np
import tcod.path

from pyreheart.local.brief import brief_of
from pyreheart.local.forest import (
    CAMP_FROM_ARRIVAL,
    CAMP_NO_TRUNK_WITHIN,
    CAMP_RADIUS,
    FOREST_CROWN_REACH,
    RUIN_HEIGHT,
    RUIN_WIDTH,
    _build_camp,
    _build_ruin,
    _canopy,
    _distance_to,
    reachable_from,
)
from pyreheart.local.landscape import Character, landscape_of
from pyreheart.local.local_map import LOCAL_SIZE, SOLID, Ground, LocalMap
from pyreheart.local.paths import trail_crossings
from pyreheart.local.trees import CROWNS, Tree, TreeKind, crown_reach
from pyreheart.local.water import lay_water
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.world import World

DEEP = -0.34  # lower than this the water is too deep to wade
BANK_BELOW = 0.09  # lower than this (and above the water) the ground is a muddy bank
SUCKING_MUD_BETWEEN = (0.0, 0.07)  # in this band, just above the water line, the mud may suck
FIRM = 0.24  # the height of the top of an island
ISLAND_SLOPE = 5.0  # cells: how wide the edge of an island is, from its top down into the water
ARRIVAL_ISLAND = 8  # how many cells the island where the player arrives reaches
CAMP_ISLAND = 10
RUIN_ISLAND = 13
RIVER_KEEPS_OFF = 4  # an island keeps at least this many cells more between itself and the river
ARRIVAL_KEEPS_OPEN = 3  # no trunk stands this close to where the player arrives
SMALLEST_ISLAND = 8  # a piece of land of fewer cells, cut off by deep water, sinks
FLOOD_PLAIN_MOUNDS = 20  # cells: the flood plain has about one island on a termite mound in a square this wide
KNEES = 0.55  # the share of the wet cells around a cypress that has knees
SNAGS = 0.05  # the share of the wet ground of a ghost forest that has a dead tree standing in it

# What a step costs the trackway, for the easy way. Ground not listed here stops it.
TRACK_COSTS = {
    Ground.GRASS: 4, Ground.UNDERGROWTH: 4, Ground.FERNS: 4, Ground.HEATHER: 5, Ground.MOSS: 5, Ground.BANK: 5,
    Ground.FLAGSTONE: 3, Ground.STEPPING_STONES: 3, Ground.RUBBLE: 8, Ground.PATH: 2, Ground.TRACKWAY: 2,
    Ground.SHALLOWS: 8, Ground.BROOK: 8, Ground.SUCKING_MUD: 9, Ground.PAPYRUS: 9, Ground.FLOATING_MAT: 8,
    Ground.CYPRESS_KNEES: 9, Ground.DEEP_WATER: 14,
}  # fmt: skip
TRACK_WANDERS = 10  # how much the trackway winds, by a soft noise
# Over this ground the trackway is a trail trodden into the earth; over the rest it is planks.
DRY = (Ground.GRASS, Ground.UNDERGROWTH, Ground.FERNS, Ground.HEATHER, Ground.MOSS, Ground.BANK)
WET = (
    Ground.SHALLOWS, Ground.BROOK, Ground.DEEP_WATER, Ground.SUCKING_MUD, Ground.PAPYRUS, Ground.FLOATING_MAT,
    Ground.CYPRESS_KNEES,
)  # fmt: skip
# A trunk stands only on this ground.
TREES_STAND_ON = (
    Ground.GRASS, Ground.UNDERGROWTH, Ground.FERNS, Ground.HEATHER, Ground.MOSS, Ground.BANK, Ground.SHALLOWS,
    Ground.SUCKING_MUD, Ground.PAPYRUS,
)  # fmt: skip

C = Character
OLD_CYPRESS, CYPRESS, TUPELO = TreeKind.OLD_BALD_CYPRESS, TreeKind.BALD_CYPRESS, TreeKind.WATER_TUPELO
SCREW, SAGO, RAFFIA, RAMIN = TreeKind.SCREW_PINE, TreeKind.SAGO_PALM, TreeKind.RAFFIA_PALM, TreeKind.RAMIN
FIG, MORICHE = TreeKind.STRANGLER_FIG, TreeKind.MORICHE_PALM


def generate_swamp(world: World, region_x: int, region_y: int) -> LocalMap:
    """Make the local map of the swamp region (region_x, region_y)."""
    brief = brief_of(world, region_x, region_y)
    character = brief.character
    seed = brief.seed
    size = LOCAL_SIZE
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    world_x, world_y = region_x * size + xs, region_y * size + ys

    # 1. The height above the water.
    height = height_above_water(character, world.seed, world_x, world_y, xs, ys, seed)

    # The river, laid on a flat land of its own first: its channel is cut into the swamp after the islands.
    river_ground = np.full((size, size), Ground.UNDERGROWTH, dtype=np.uint8)
    current = np.zeros((size, size, 2), dtype=np.int8)
    river = np.zeros((size, size), dtype=bool)
    if brief.river:
        flat = np.zeros((size, size), dtype=np.float32)
        no_pools = replace(landscape_of(character), pools=None)
        river, current = lay_water(world, brief, no_pools, flat, river_ground)
        river &= np.isin(river_ground, [Ground.SHALLOWS, Ground.DEEP_WATER, Ground.STEPPING_STONES, Ground.BROOK])
    from_river = _distance_to(river, RUIN_ISLAND + RIVER_KEEPS_OFF + 2)

    # 2. The islands: where the player arrives, the ruin, the camp.
    centre = size // 2
    arrival_centre = _away_from_river(
        (centre + int(hash01(seed, 1)[0] * 16) - 8, centre + int(hash01(seed, 2)[0] * 16) - 8),
        from_river, ARRIVAL_ISLAND, seed,
    )  # fmt: skip
    ruin = _place_ruin(seed, size, from_river, arrival_centre)
    ruin_x, ruin_y, _, _ = ruin
    ruin_centre = (ruin_x + RUIN_WIDTH // 2, ruin_y + RUIN_HEIGHT // 2)
    camp = _place_camp(seed, size, from_river, arrival_centre, ruin_centre, height)
    islands = ((arrival_centre, ARRIVAL_ISLAND), (ruin_centre, RUIN_ISLAND), (camp, CAMP_ISLAND))
    for number, (spot, reach) in enumerate(islands):
        _raise_island(height, xs, ys, spot, reach, derive_seed(seed, "island", number + 1))

    # 3. The river cuts its channel through all of it.
    if brief.river:
        height[river] = np.minimum(height[river], -0.2)
        height[river_ground == Ground.DEEP_WATER] = DEEP - 0.1

    # 4. The ground.
    ground = _ground(character, height, world.seed, world_x, world_y, xs, ys, seed)
    if brief.river:
        ground[river_ground == Ground.STEPPING_STONES] = Ground.STEPPING_STONES

    # 5. The ruin and the camp. Nothing grows on them, and no tree hangs over the fire.
    keep_open = np.zeros((size, size), dtype=bool)
    _build_ruin(ground, ruin, seed)
    keep_open[ruin_x - 2 : ruin_x + RUIN_WIDTH + 2, ruin_y - 2 : ruin_y + RUIN_HEIGHT + 2] = True
    plans = _tree_plans(character, height, _noise(world.seed, "thickness", world_x, world_y, 18), seed, xs, ys)
    widest = crown_reach(kind for kind, *_ in plans)
    wider = max(widest - FOREST_CROWN_REACH, 0)
    from_camp = np.maximum(np.abs(xs - camp[0]), np.abs(ys - camp[1]))
    keep_open |= from_camp <= CAMP_NO_TRUNK_WITHIN + wider
    camp_ground = (from_camp <= CAMP_RADIUS) & np.isin(ground, DRY + (Ground.SUCKING_MUD,))
    ground[camp_ground | (from_camp <= 3)] = Ground.GRASS
    _build_camp(ground, camp)
    keep_open |= np.hypot(xs - arrival_centre[0], ys - arrival_centre[1]) <= ARRIVAL_KEEPS_OPEN

    # 6. The trackway.
    door_x = ruin_x + RUIN_WIDTH // 2
    goals = [(camp[0], camp[1] + 2), (door_x, ruin_y - 1), (door_x, ruin_y + RUIN_HEIGHT)]
    goals += trail_crossings(world, region_x, region_y, size)
    arrival = _nearest_firm(ground, arrival_centre)
    track = _lay_trackway(ground, arrival, goals, world_x, world_y, world.seed)
    keep_open |= track

    # 7. The trees, and what grows at their foot.
    trees = _plant(ground, keep_open, plans, seed, xs, ys)
    canopy = _canopy(trees, size)
    _dress(character, ground, keep_open, height, trees, canopy, world.seed, world_x, world_y, seed, xs, ys)

    # 8. Every cell where one can stand can be reached.
    _join_up(ground, arrival, character)

    # 9. Duckweed and swamp gas.
    duckweed = _duckweed(character, ground, current, world.seed, world_x, world_y)
    vents = _vents(character, ground, arrival, camp, world.seed, world_x, world_y, seed, xs, ys)

    variety = hash01(derive_seed(seed, "variety"), xs, ys)
    return LocalMap(
        region_x, region_y, seed, int(Biome.SWAMP), ground, variety, arrival, ruin, trees, canopy, camp=camp,
        elevation=np.zeros((size, size), dtype=np.float32), character=int(character), current=current,
        duckweed=duckweed, vents=vents,
    )  # fmt: skip


# ----- 1. The height above the water -----


def _noise(world_seed: int, salt: str, world_x, world_y, scale: float, octaves: int = 3) -> np.ndarray:
    return fractal_noise(world_x / scale, world_y / scale, derive_seed(world_seed, "swamp " + salt), octaves)


def _smooth(value: np.ndarray) -> np.ndarray:
    value = np.clip(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def height_above_water(
    character: Character, world_seed: int, world_x: np.ndarray, world_y: np.ndarray, xs, ys, seed: int
) -> np.ndarray:
    """How high every cell lies above the still water: below 0 it is wet, below DEEP too deep to wade."""

    def noise(salt, scale, octaves=3):
        return _noise(world_seed, salt, world_x, world_y, scale, octaves)

    broad, fine = noise("broad", 30), noise("fine", 6, 2)
    channels = np.abs(noise("channels", 34, 2))  # a channel runs where this is close to zero
    if character == C.PEAT_SWAMP:
        # A low dome of peat: firm in the heart, wetter towards the rim, with round black pools in it.
        size = xs.shape[0]
        from_heart = np.hypot(xs - size / 2, ys - size / 2) / (size / 2)
        height = 0.26 - 0.30 * from_heart**2 + 0.30 * broad + 0.07 * fine
        height -= 0.85 * _smooth((noise("pools", 11, 2) - 0.12) / 0.2)
        height -= 0.5 * _smooth(1.0 - channels / 0.035)
    elif character == C.CYPRESS_SWAMP:
        # Mostly water: a wide sheet of shallows under the trees, deep channels through it, low islands.
        height = -0.16 + 0.42 * broad + 0.08 * fine
        height -= 0.55 * _smooth(1.0 - channels / 0.07)
    elif character == C.REED_SEA:
        # A sea of papyrus on knee-deep water, open lagoons, winding channels, a few islands.
        height = -0.20 + 0.30 * broad + 0.05 * fine
        height -= 0.6 * _smooth(1.0 - channels / 0.06)
        height -= 0.6 * _smooth((noise("lagoons", 22, 2) - 0.2) / 0.2)
        height += 0.55 * _smooth((noise("islands", 16, 2) - 0.34) / 0.14)
    elif character == C.GHOST_FOREST:
        # The sea came in: grey water between dead trunks, bars of silt, a deep creek to the sea.
        height = -0.10 + 0.40 * broad + 0.06 * fine
        height -= 0.6 * _smooth(1.0 - channels / 0.06)
    elif character == C.PALM_SWAMP:
        # A wide, even sheet of shallow water under palms; few channels, low rises.
        height = -0.13 + 0.26 * broad + 0.05 * fine
        height -= 0.4 * _smooth(1.0 - channels / 0.035)
    elif character == C.FLOOD_PLAIN:
        # Flooded grass as far as you see, and round islands that grew on termite mounds.
        height = -0.14 + 0.10 * broad + 0.03 * fine
        height -= 0.5 * _smooth(1.0 - channels / 0.04)
        for x, y, reach in mounds(seed, xs.shape[0]):
            height = np.maximum(height, 0.34 * _smooth(1.6 * (1.0 - np.hypot(xs - x, ys - y) / reach)) - 0.1)
    else:  # the quaking bog: a floating mat a hand above the water everywhere, with round holes in it
        height = 0.05 + 0.05 * broad + 0.02 * fine
        height -= 0.9 * _smooth((noise("holes", 9, 2) - 0.2) / 0.12)
        height -= 0.9 * _smooth(1.0 - channels / 0.03)
        height += 0.3 * _smooth((noise("firm", 20, 2) - 0.42) / 0.1)
    return height.astype(np.float32)


def mounds(seed: int, size: int = LOCAL_SIZE) -> list[tuple[int, int, float]]:
    """Where the islands of a flood plain lie: (x, y, how many cells it reaches)."""
    step = FLOOD_PLAIN_MOUNDS
    found = []
    for square_x in range(size // step + 1):
        for square_y in range(size // step + 1):
            if hash01(seed, 5, square_x, square_y)[0] > 0.8:
                continue
            x = int((square_x + 0.2 + 0.6 * hash01(seed, 6, square_x, square_y)[0]) * step)
            y = int((square_y + 0.2 + 0.6 * hash01(seed, 7, square_x, square_y)[0]) * step)
            if 6 <= x < size - 6 and 6 <= y < size - 6:
                found.append((x, y, 4.0 + 4.5 * float(hash01(seed, 8, square_x, square_y)[0])))
    return found


# ----- 2. The islands -----


def _raise_island(height: np.ndarray, xs, ys, spot: tuple[int, int], reach: int, seed: int) -> None:
    """Raise a round island of firm ground around ``spot``, with a ragged shore."""
    distance = np.hypot(xs - spot[0], ys - spot[1])
    shore = reach * (1.0 + 0.25 * fractal_noise(xs / 5.0, ys / 5.0, seed, 2))
    rise = _smooth((shore - distance) / ISLAND_SLOPE)
    island = (-0.1 + (FIRM + 0.1) * rise).astype(np.float32)
    np.maximum(height, island, out=height, where=rise > 0.0)


def _away_from_river(spot: tuple[int, int], from_river: np.ndarray, reach: int, seed: int) -> tuple[int, int]:
    """``spot``, or the nearest spot to it from where an island of ``reach`` stays out of the river."""
    keep = reach + RIVER_KEEPS_OFF
    if from_river[spot] >= keep:
        return spot
    xs, ys = np.nonzero(from_river >= keep)
    inside = (xs > 24) & (xs < from_river.shape[0] - 24) & (ys > 24) & (ys < from_river.shape[1] - 24)
    if not inside.any():
        return spot
    xs, ys = xs[inside], ys[inside]
    nearest = int(((xs - spot[0]) ** 2 + (ys - spot[1]) ** 2).argmin())
    return int(xs[nearest]), int(ys[nearest])


def _place_ruin(seed: int, size: int, from_river: np.ndarray, arrival: tuple[int, int]) -> tuple[int, int, int, int]:
    """Pick the place of the ruin: on its own island, away from the river and the arrival."""
    best, best_score = None, -1.0
    for attempt in range(60):
        x = 10 + int(hash01(seed, 30, attempt)[0] * (size - RUIN_WIDTH - 20))
        y = 10 + int(hash01(seed, 31, attempt)[0] * (size - RUIN_HEIGHT - 20))
        centre = (x + RUIN_WIDTH // 2, y + RUIN_HEIGHT // 2)
        clear = float(from_river[centre])
        from_arrival = float(np.hypot(centre[0] - arrival[0], centre[1] - arrival[1]))
        if clear >= RUIN_ISLAND + RIVER_KEEPS_OFF and 30 <= from_arrival <= 52:
            return (x, y, RUIN_WIDTH, RUIN_HEIGHT)
        score = min(clear, RUIN_ISLAND + RIVER_KEEPS_OFF) + min(from_arrival, 30) / 2
        if score > best_score:
            best, best_score = (x, y, RUIN_WIDTH, RUIN_HEIGHT), score
    return best


def _place_camp(
    seed: int, size: int, from_river: np.ndarray, arrival: tuple[int, int], ruin_centre: tuple[int, int],
    height: np.ndarray,
) -> tuple[int, int]:  # fmt: skip
    """Pick the place of the campfire: out of sight of the arrival, away from the ruin and the river.

    Of the spots that will do, the one on the highest ground: the camp would stand on a rise.
    """
    nearest, furthest = CAMP_FROM_ARRIVAL
    best, best_score = None, -1e9
    for attempt in range(80):
        x = 16 + int(hash01(seed, 50, attempt)[0] * (size - 32))
        y = 16 + int(hash01(seed, 51, attempt)[0] * (size - 32))
        from_arrival = float(np.hypot(x - arrival[0], y - arrival[1]))
        from_ruin = float(np.hypot(x - ruin_centre[0], y - ruin_centre[1]))
        clear = float(from_river[x, y])
        score = float(height[x - 4 : x + 5, y - 4 : y + 5].mean())
        score -= 3.0 * max(0.0, nearest + 1 - from_arrival) + max(0.0, from_arrival - furthest + 1)
        score -= max(0.0, RUIN_ISLAND + CAMP_ISLAND - from_ruin) + max(0.0, CAMP_ISLAND + RIVER_KEEPS_OFF - clear)
        if score > best_score:
            best, best_score = (x, y), score
    return best


# ----- 4. The ground -----


def _ground(character, height, world_seed, world_x, world_y, xs, ys, seed) -> np.ndarray:
    """The ground of every cell, from its height above the water and the kind of swamp."""

    def noise(salt, scale, octaves=2):
        return _noise(world_seed, salt, world_x, world_y, scale, octaves)

    ground = np.full(height.shape, Ground.UNDERGROWTH, dtype=np.uint8)
    ground[height < BANK_BELOW] = Ground.BANK
    low, high = SUCKING_MUD_BETWEEN
    ground[(height >= low) & (height < high) & (noise("sucking mud", 8) > -0.05)] = Ground.SUCKING_MUD
    ground[height < 0.0] = Ground.SHALLOWS
    ground[height < DEEP] = Ground.DEEP_WATER
    roll = hash01(derive_seed(seed, "swamp plants"), xs, ys)
    if character == C.PEAT_SWAMP:
        ground[(height > 0.1) & (noise("ferns", 6) > 0.25) & (ground == Ground.UNDERGROWTH)] = Ground.FERNS
    elif character == C.CYPRESS_SWAMP:
        ground[(height > 0.12) & (roll < 0.3)] = Ground.FERNS
    elif character == C.REED_SEA:
        ground[(height > -0.30) & (height < 0.04) & (noise("papyrus", 9) > -0.28)] = Ground.PAPYRUS
        water = np.isin(ground, [Ground.SHALLOWS, Ground.DEEP_WATER])
        near_the_reeds = _distance_to(~water, 4) <= 3
        mats = (height < -0.22) & (height > -0.62) & (noise("mats", 7) > 0.12) & near_the_reeds
        ground[mats] = Ground.FLOATING_MAT
        ground[height >= BANK_BELOW] = Ground.GRASS
    elif character == C.PALM_SWAMP:
        ground[height >= BANK_BELOW] = Ground.GRASS
        ground[(height >= BANK_BELOW) & (roll < 0.3)] = Ground.FERNS
    elif character == C.FLOOD_PLAIN:
        ground[height >= 0.02] = Ground.GRASS
    elif character == C.QUAKING_BOG:
        mat = (height >= 0.0) & (height < 0.16)
        ground[mat] = Ground.MOSS  # the mat of bog moss: it gives under you, but it holds
        ground[mat & (noise("thin places", 6) > 0.2)] = Ground.SUCKING_MUD  # thin places: they give way
        ground[height >= 0.16] = Ground.UNDERGROWTH
    return ground


# ----- 6. The trackway -----


def _lay_trackway(ground, start, goals, world_x, world_y, world_seed) -> np.ndarray:
    """Lay the old trackway from ``start`` to every one of ``goals``; return where it runs."""
    base = np.zeros(int(max(Ground)) + 1, dtype=np.int32)
    for kind, value in TRACK_COSTS.items():
        base[kind] = value
    cost = base[ground].astype(np.float64)
    wander = fractal_noise(world_x / 11.0, world_y / 11.0, derive_seed(world_seed, "trackway"), 2) + 1.0
    cost = np.where(cost > 0, np.round(cost + TRACK_WANDERS * wander / 2.0), 0).astype(np.int32)
    track = np.zeros(ground.shape, dtype=bool)
    track[start] = True
    for goal in goals:
        if cost[goal] == 0 or track[goal]:
            continue
        finder = tcod.path.Pathfinder(tcod.path.SimpleGraph(cost=cost, cardinal=2, diagonal=3))
        for root in zip(*np.nonzero(track)):
            finder.add_root((int(root[0]), int(root[1])))
        way = [tuple(cell) for cell in finder.path_to(goal).tolist()]
        if len(way) < 2 or not track[way[0]]:
            continue
        for (before_x, before_y), (x, y) in zip(way, way[1:]):
            if x != before_x and y != before_y:
                # Planks are laid end to end, never corner to corner: lay the cheaper corner too.
                one, other = (x, before_y), (before_x, y)
                corner = one if 0 < cost[one] and (cost[other] == 0 or cost[one] <= cost[other]) else other
                if cost[corner]:
                    track[corner] = True
            track[x, y] = True
    ground[track & np.isin(ground, DRY)] = Ground.PATH
    ground[track & np.isin(ground, WET)] = Ground.TRACKWAY
    return track


# ----- 7. The trees -----


def _tree_plans(character, height, thick, seed, xs, ys) -> list[tuple[TreeKind, np.ndarray, int, float]]:
    """Which trees grow where: (kind, where it may stand, how many cells apart, the share that has one)."""
    pick = hash01(derive_seed(seed, "swamp kinds"), xs, ys)
    if character == C.PEAT_SWAMP:
        return [(RAMIN, (height > 0.12) & (thick > -0.5), 4, 0.6),
                (FIG, (height > 0.2) & (pick < 0.12), 7, 0.4),
                (SCREW, (height > -0.12) & (height < 0.12), 3, 0.5),
                (SAGO, (height > -0.2) & (height < 0.05) & (pick < 0.5), 4, 0.4),
                (RAMIN, height > 0.0, 5, 0.5)]  # fmt: skip
    if character == C.CYPRESS_SWAMP:
        return [(OLD_CYPRESS, (height > -0.3) & (height < 0.0) & (pick < 0.12), 8, 0.5),
                (CYPRESS, (height > DEEP + 0.02) & (height < 0.08), 5, 0.6),
                (TUPELO, (height > -0.12) & (height < 0.2) & (pick < 0.5), 5, 0.5),
                (SAGO, (height > 0.1) & (pick > 0.6), 4, 0.4),
                (TUPELO, height >= 0.1, 5, 0.5)]  # fmt: skip
    if character == C.REED_SEA:
        return [(RAFFIA, (height > 0.12) & (pick < 0.5), 5, 0.5), (TUPELO, (height > 0.2) & (pick >= 0.6), 6, 0.3)]
    if character == C.PALM_SWAMP:
        return [(MORICHE, (height > DEEP + 0.04) & (height < 0.06), 4, 0.7),
                (SAGO, (height > -0.05) & (pick < 0.4), 4, 0.5),
                (TUPELO, (height > 0.08) & (pick > 0.7), 6, 0.4)]  # fmt: skip
    if character == C.FLOOD_PLAIN:
        return [(RAFFIA, (height > 0.08) & (pick < 0.45), 4, 0.5),
                (FIG, (height > 0.16) & (pick > 0.8), 7, 0.5),
                (TUPELO, (height > 0.1) & (pick >= 0.45), 5, 0.4)]  # fmt: skip
    if character == C.QUAKING_BOG:
        return [(SCREW, (height > 0.03) & (pick < 0.25) & (thick > 0.0), 6, 0.3), (RAMIN, height > 0.2, 5, 0.6)]
    # The ghost forest: only on the higher ground did a few trees live through the salt.
    return [(TUPELO, (height > 0.16) & (thick > 0.1), 6, 0.3), (SAGO, (height > 0.2) & (pick < 0.3), 5, 0.3)]


def _plant(ground, keep_open, plans, seed, xs, ys) -> list[Tree]:
    """Plant the trees of the plans, each kind in its turn, and return them, small ones first."""
    size = ground.shape[0]
    chance = hash01(derive_seed(seed, "swamp trees"), xs, ys)
    inside = (xs > 3) & (xs < size - 4) & (ys > 3) & (ys < size - 4)
    free = np.isin(ground, TREES_STAND_ON) & ~keep_open & inside
    taken = np.zeros(ground.shape, dtype=bool)
    planted = []
    for kind, where, apart, share in plans:
        cells = np.argwhere(where & free & (chance < share))
        order = np.argsort(hash01(derive_seed(seed, "order", int(kind)), cells[:, 0], cells[:, 1]))
        for x, y in cells[order]:
            if taken[max(x - apart + 1, 0) : x + apart, max(y - apart + 1, 0) : y + apart].any():
                continue
            # Two trunks never touch, so there is always a way between them.
            if (ground[x - 1 : x + 2, y - 1 : y + 2] == Ground.TRUNK).any():
                continue
            taken[x, y] = True
            crown = int(hash01(seed, int(x), int(y), 9)[0] * len(CROWNS[kind]))
            planted.append(Tree(int(x), int(y), kind, crown))
            ground[x, y] = Ground.TRUNK
    return sorted(planted, key=lambda tree: tree.reach)


def _dress(character, ground, keep_open, height, trees, canopy, world_seed, world_x, world_y, seed, xs, ys) -> None:
    """What grows at the foot of the trees and between them, by the kind of swamp."""
    roll = hash01(derive_seed(seed, "swamp dress"), xs, ys)
    free = ~keep_open & (ground != Ground.TRUNK)
    if character == C.CYPRESS_SWAMP:
        # The knees of the cypresses, sticking up out of the water around their foot.
        near = np.zeros(ground.shape, dtype=bool)
        for tree in trees:
            if tree.kind in (CYPRESS, OLD_CYPRESS):
                reach = 2 if tree.kind is OLD_CYPRESS else 1
                near[max(tree.x - reach, 0) : tree.x + reach + 1, max(tree.y - reach, 0) : tree.y + reach + 1] = True
        wet = np.isin(ground, [Ground.SHALLOWS, Ground.BANK, Ground.SUCKING_MUD])
        ground[near & wet & free & (roll < KNEES)] = Ground.CYPRESS_KNEES
    elif character == C.PEAT_SWAMP:
        # Pitcher plants, where light reaches the peat.
        pitchers = _noise(world_seed, "pitchers", world_x, world_y, 7, 2) > 0.3
        ground[(height > 0.14) & pitchers & (canopy < 0) & free & (ground == Ground.UNDERGROWTH)] = Ground.HEATHER
    elif character == C.QUAKING_BOG:
        ground[(ground == Ground.MOSS) & free & (roll < 0.03)] = Ground.HEATHER
    elif character == C.GHOST_FOREST:
        # The trees the salt killed: grey snags standing in the water, and some that fell.
        snags = (height > DEEP + 0.04) & (height < 0.16) & (roll < SNAGS) & free
        snags &= np.isin(ground, [Ground.SHALLOWS, Ground.BANK, Ground.SUCKING_MUD, Ground.UNDERGROWTH])
        for x, y in np.argwhere(snags):
            if not (ground[max(x - 1, 0) : x + 2, max(y - 1, 0) : y + 2] == Ground.TRUNK).any():
                ground[x, y] = Ground.DEAD_TREE
        logs = (height > -0.02) & (height < 0.1) & (roll > 0.985) & free
        ground[logs & np.isin(ground, [Ground.BANK, Ground.SUCKING_MUD])] = Ground.LOG
    elif character == C.FLOOD_PLAIN:
        for x, y, reach in mounds(seed, ground.shape[0]):
            if reach > 5.0 and height[x, y] > 0.1 and free[x, y] and ground[x, y] == Ground.GRASS:
                ground[x, y] = Ground.TERMITE_MOUND


# ----- 9. Duckweed and swamp gas -----

# How much of the still water has duckweed, by kind: it lies where this soft noise is above the number.
# The cypress swamp is carpeted, the peat swamp has patches, the palm swamp a few; the others have none
# (the reed sea is too open and stirred, the ghost forest too salt, the flood plain and the bog too clear).
DUCKWEED_FROM = {C.CYPRESS_SWAMP: -0.22, C.PEAT_SWAMP: 0.1, C.PALM_SWAMP: 0.3}
# Where swamp gas rises: how many vents a map of each kind has, about, and how far apart they lie at least.
VENTS = {
    C.PEAT_SWAMP: 14, C.QUAKING_BOG: 12, C.CYPRESS_SWAMP: 10, C.PALM_SWAMP: 6, C.GHOST_FOREST: 6, C.REED_SEA: 5,
}  # fmt: skip
VENTS_APART = 7
VENTS_FROM_ARRIVAL = 10  # no gas rises this close to where the player arrives, or to the campfire
VENT_GROUND = (Ground.SHALLOWS, Ground.SUCKING_MUD, Ground.BANK)


def _duckweed(character, ground, current, world_seed, world_x, world_y) -> np.ndarray:
    """Where a carpet of duckweed lies: on still water, in patches, by the kind of swamp."""
    still = np.isin(ground, [Ground.SHALLOWS, Ground.DEEP_WATER]) & (current == 0).all(axis=-1)
    if character not in DUCKWEED_FROM:
        return np.zeros(ground.shape, dtype=bool)
    patches = _noise(world_seed, "duckweed", world_x, world_y, 6.0, 2)
    return still & (patches > DUCKWEED_FROM[character])


def _vents(character, ground, arrival, camp, world_seed, world_x, world_y, seed, xs, ys) -> tuple:
    """Where swamp gas bubbles up: cells of mud and shallow water, in the rotten parts of the swamp."""
    wanted = VENTS.get(character, 0)
    if not wanted:
        return ()
    rotten = _noise(world_seed, "gas", world_x, world_y, 12.0, 2) > -0.1
    away = np.hypot(xs - arrival[0], ys - arrival[1]) > VENTS_FROM_ARRIVAL
    away &= np.hypot(xs - camp[0], ys - camp[1]) > VENTS_FROM_ARRIVAL
    inside = (xs >= 4) & (xs < ground.shape[0] - 4) & (ys >= 4) & (ys < ground.shape[1] - 4)
    cells = np.argwhere(np.isin(ground, VENT_GROUND) & rotten & away & inside)
    order = np.argsort(hash01(derive_seed(seed, "vents"), cells[:, 0], cells[:, 1]))
    found: list[tuple[int, int]] = []
    for x, y in cells[order]:
        if all(max(abs(int(x) - fx), abs(int(y) - fy)) >= VENTS_APART for fx, fy in found):
            found.append((int(x), int(y)))
            if len(found) == wanted:
                break
    return tuple(found)


# ----- 8. Every cell can be reached -----


def _join_up(ground: np.ndarray, arrival: tuple[int, int], character: Character) -> None:
    """Make every cell where one can stand reachable from ``arrival``.

    A small piece of land cut off by deep water sinks; a bigger one gets planks
    over the deep water to the nearest land that can be reached (in a reed sea
    and a quaking bog a floating mat instead).
    """
    bridge = Ground.FLOATING_MAT if character in (C.REED_SEA, C.QUAKING_BOG) else Ground.TRACKWAY
    solid = np.isin(ground, [int(kind) for kind in SOLID])
    reached = reachable_from(ground, arrival)
    while True:
        cut_off = ~solid & ~reached
        if not cut_off.any():
            return
        start = tuple(int(value) for value in np.argwhere(cut_off)[0])
        piece = reachable_from(ground, start)
        way = [] if piece.sum() < SMALLEST_ISLAND else _bridge_way(ground, solid, reached, start)
        if not way:
            ground[piece] = Ground.DEEP_WATER
            solid |= piece
            continue
        for (before_x, before_y), (x, y) in zip(way, way[1:]):
            if x != before_x and y != before_y and ground[x, before_y] == Ground.DEEP_WATER:
                ground[x, before_y] = bridge  # planks lie end to end, never corner to corner
                reached[x, before_y] = True
            if ground[x, y] == Ground.DEEP_WATER:
                ground[x, y] = bridge
            reached[x, y] = True
        solid = np.isin(ground, [int(kind) for kind in SOLID])
        reached |= piece


def _bridge_way(ground, solid, reached, start) -> list[tuple[int, int]]:
    """The cheapest way from ``start`` to a cell in ``reached``, over land and deep water; [] if there is none."""
    cost = np.where(solid, 0, 1).astype(np.int32)
    cost[ground == Ground.DEEP_WATER] = 6
    distance = tcod.path.maxarray(ground.shape, dtype=np.int32)
    distance[start] = 0
    tcod.path.dijkstra2d(distance, cost, 2, 3, out=distance)
    unreached = np.iinfo(np.int32).max
    goal = np.unravel_index(int(np.where(reached, distance, unreached).argmin()), distance.shape)
    if distance[goal] == unreached:
        return []
    way = tcod.path.hillclimb2d(distance, (int(goal[0]), int(goal[1])), True, True).tolist()
    return [tuple(cell) for cell in reversed(way)]


def _nearest_firm(ground: np.ndarray, spot: tuple[int, int]) -> tuple[int, int]:
    """The cell of firm open ground closest to ``spot``."""
    xs, ys = np.nonzero(np.isin(ground, [Ground.GRASS, Ground.UNDERGROWTH, Ground.FERNS, Ground.MOSS]))
    nearest = int(((xs - spot[0]) ** 2 + (ys - spot[1]) ** 2).argmin())
    return int(xs[nearest]), int(ys[nearest])

