"""Makes the local map of a mangrove region.

A mangrove is land the sea takes back twice a day. So its map is made from one
field, the *tidal height* of every cell: 0.0 is the line the water falls back
to at low tide, 1.0 the line it reaches at high tide. Below 0.0 there is always
water; above 1.0 the ground is always dry (a ridge of sand and shells). In
between, the tide decides: where the water stands above a cell it is knee
deep, and where it stands more than DEEP above it nobody wades through.

So the map keeps two things that never change: the tidal height, and the
*dry ground*, what every cell is when the water has gone (mud, the floor
under the trees, a ridge, a crust of salt, the trees and their roots). What a
cell is at some hour is worked out from those two and the level of the water
(see ``at_tide``). The tide only moves the water; the trees, the roots, the
ruin and the camp stay where they are.

Each of the four kinds of mangrove (see Character in landscape.py) shapes the
field in its own way: a maze of creeks, a thin belt along the sea with bars
of sand, a river mouth with a deep brown stream, salt flats on the dry side.

The recipe, in order:

1. The tidal height, from soft noise at the place of every cell in the whole
   world, so neighbouring mangroves run on into each other. The sea lies on
   the side where the world has its ocean.
2. Three ridges that stay dry: where the player arrives, the camp, the ruin.
3. The river of the world map, where one runs through the region: an always
   deep bed, with a bar of oyster shells as its ford.
4. The dry ground, from the height and the kind.
5. The ruin and the camp, each on its ridge.
6. The trees, each kind at the height it likes: red mangroves low in the
   tide on a cage of stilt roots, grey mangroves higher among their
   breathing roots, buttonwood and coconut palms on the ridges, nipa palms
   in the soft mud of the creeks. The salt flats get dead trees.
7. Last, every cell one can stand on at half tide is made reachable: a piece
   of land cut off by a creek gets a bar of oyster shells across it.
"""

from dataclasses import replace

import numpy as np

from pyreheart.local.brief import AROUND, brief_of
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
)
from pyreheart.local.landscape import Character, landscape_of
from pyreheart.local.local_map import LOCAL_SIZE, Ground, LocalMap
from pyreheart.local.swamp import _join_up, _place_camp, _place_ruin
from pyreheart.local.trees import CROWNS, STILT_TREES, Tree, TreeKind, crown_reach
from pyreheart.local.water import lay_water
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.world import World

HALF_TIDE = 0.5  # the level of the water half way between low and high tide
DEEP = 0.6  # where the water stands more than this above a cell, nobody wades through it
RIDGE = 1.0  # from this height up the tide never comes: a ridge of sand and shells
LOW_MUD = 0.62  # below this the mud is bare; above it the floor under the trees begins
RIDGE_TOP = 1.2  # the height of the top of a ridge raised for the arrival, the camp or the ruin
RIDGE_SLOPE = 5.0  # cells: how wide the edge of such a ridge is, from its top down into the mud
ARRIVAL_RIDGE = 8  # how many cells the ridge where the player arrives reaches
CAMP_RIDGE = 10
RUIN_RIDGE = 13
RIVER_KEEPS_OFF = 4  # a ridge keeps at least this many cells more between itself and the river
ARRIVAL_KEEPS_OPEN = 3  # no trunk or root stands this close to where the player arrives
RIVER_BED = -1.0  # the bed of a river: deep at every tide
RIVER_EDGE = -0.4  # the edge of the river: wading at low tide, deep from half tide on
FORD = 0.15  # a bar of oyster shells across a creek or the river: dry at low tide, deep at high tide
SUNK = -0.7  # a piece of mud too small to keep is lowered to this: deep at every tide
SNAGS = 0.012  # the share of the high ground of the salt flats that has a dead tree standing on it
DRIFTWOOD = 0.02  # the share of the top of the flats of a tidal fringe where driftwood lies

# The dry ground that the tide covers: water stands over it where it is low enough.
FLOODS = (
    Ground.MUDFLAT, Ground.BREATHING_ROOTS, Ground.UNDERGROWTH, Ground.SHELL_RIDGE, Ground.SALT_CRUST,
    Ground.GLASSWORT, Ground.TALL_GRASS, Ground.GRASS,
)  # fmt: skip
# A trunk stands only on this dry ground.
TREES_STAND_ON = FLOODS
# The stilt roots of a red mangrove: (x, y) from its trunk, and the character each root is drawn with.
STILTS = ((-1, -1, "\\"), (1, -1, "/"), (-1, 1, "/"), (1, 1, "\\"), (0, -1, "╨"), (0, 1, "╥"), (-1, 0, "╡"), (1, 0, "╞"))
OLD_STILTS = STILTS + ((-2, -2, "\\"), (2, -2, "/"), (-2, 2, "/"), (2, 2, "\\"))

C = Character
RED, OLD_RED, GREY = TreeKind.RED_MANGROVE, TreeKind.OLD_RED_MANGROVE, TreeKind.GREY_MANGROVE
BUTTONWOOD, NIPA, COCONUT = TreeKind.BUTTONWOOD, TreeKind.NIPA_PALM, TreeKind.COCONUT_PALM


def generate_mangrove(world: World, region_x: int, region_y: int) -> LocalMap:
    """Make the local map of the mangrove region (region_x, region_y), at half tide."""
    brief = brief_of(world, region_x, region_y)
    character = brief.character
    seed = brief.seed
    size = LOCAL_SIZE
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    world_x, world_y = region_x * size + xs, region_y * size + ys

    # 1. The tidal height. The sea lies on the side where the world has its ocean.
    sea = _sea_side(brief.neighbours)
    seaward = ((xs - size / 2) * sea[0] + (ys - size / 2) * sea[1]) / (size / 2)
    height = tidal_height(character, world.seed, world_x, world_y, seaward)

    # The river, laid on a flat land of its own first: its bed is cut after the ridges.
    river_ground = np.full((size, size), Ground.UNDERGROWTH, dtype=np.uint8)
    current = np.zeros((size, size, 2), dtype=np.int8)
    river = np.zeros((size, size), dtype=bool)
    if brief.river:
        flat = np.zeros((size, size), dtype=np.float32)
        no_pools = replace(landscape_of(character), pools=None)
        river, current = lay_water(world, brief, no_pools, flat, river_ground)
        river &= np.isin(river_ground, [Ground.SHALLOWS, Ground.DEEP_WATER, Ground.STEPPING_STONES, Ground.BROOK])
    from_river = _distance_to(river, RUIN_RIDGE + RIVER_KEEPS_OFF + 2)

    # 2. The ridges: where the player arrives, the ruin, the camp. Away from the open sea.
    centre = size // 2
    landward = 18 if character == C.TIDAL_FRINGE else 8
    arrival_centre = _away_from_river(
        (
            int(np.clip(centre - sea[0] * landward + int(hash01(seed, 1)[0] * 16) - 8, 24, size - 24)),
            int(np.clip(centre - sea[1] * landward + int(hash01(seed, 2)[0] * 16) - 8, 24, size - 24)),
        ),
        from_river, ARRIVAL_RIDGE,
    )  # fmt: skip
    away_from_sea = from_river.copy()
    away_from_sea[seaward > 0.35] = 0  # no ridge out on the open flats
    ruin = _place_ruin(seed, size, away_from_sea, arrival_centre)
    ruin_x, ruin_y, _, _ = ruin
    ruin_centre = (ruin_x + RUIN_WIDTH // 2, ruin_y + RUIN_HEIGHT // 2)
    camp = _place_camp(seed, size, away_from_sea, arrival_centre, ruin_centre, height)
    ridges = ((arrival_centre, ARRIVAL_RIDGE), (ruin_centre, RUIN_RIDGE), (camp, CAMP_RIDGE))
    for number, (spot, reach) in enumerate(ridges):
        _raise_ridge(height, xs, ys, spot, reach, derive_seed(seed, "ridge", number + 1))

    # 3. The river cuts its bed through all of it, and a bar of oyster shells lies across it.
    fords = np.zeros((size, size), dtype=bool)
    if brief.river:
        height[river] = np.minimum(height[river], RIVER_EDGE)
        height[river_ground == Ground.DEEP_WATER] = RIVER_BED
        fords = river_ground == Ground.STEPPING_STONES
        height[fords] = FORD

    # 4. The dry ground.
    dry = _dry_ground(character, height, seaward, world.seed, world_x, world_y, seed, xs, ys)
    dry[fords] = Ground.OYSTER_BAR

    # 5. The ruin and the camp. Nothing grows on them, and no tree hangs over the fire.
    keep_open = np.zeros((size, size), dtype=bool)
    _build_ruin(dry, ruin, seed)
    keep_open[ruin_x - 2 : ruin_x + RUIN_WIDTH + 2, ruin_y - 2 : ruin_y + RUIN_HEIGHT + 2] = True
    plans = _tree_plans(character, height, _noise(world.seed, "thickness", world_x, world_y, 18), seed, xs, ys)
    wider = max(crown_reach(kind for kind, *_ in plans) - FOREST_CROWN_REACH, 0)
    from_camp = np.maximum(np.abs(xs - camp[0]), np.abs(ys - camp[1]))
    keep_open |= from_camp <= CAMP_NO_TRUNK_WITHIN + wider
    dry[(from_camp <= CAMP_RADIUS) & (height >= RIDGE)] = Ground.SHELL_RIDGE
    _build_camp(dry, camp)
    keep_open |= np.hypot(xs - arrival_centre[0], ys - arrival_centre[1]) <= ARRIVAL_KEEPS_OPEN + 2

    # 6. The trees, their roots, and the dead trees of the salt flats.
    trees = _plant(dry, height, keep_open, plans, seed, xs, ys)
    canopy = _canopy(trees, size)
    _dress(character, dry, keep_open, height, canopy, seed, xs, ys)

    # 7. Every cell where one can stand at half tide can be reached: a bar of shells over a creek.
    ground = at_tide(dry, height, HALF_TIDE)
    arrival = _nearest_dry(ground, arrival_centre)
    joined = ground.copy()
    _join_up(joined, arrival, character)
    bars = (joined == Ground.TRACKWAY) & (ground != Ground.TRACKWAY)
    sunk = (joined == Ground.DEEP_WATER) & (ground != Ground.DEEP_WATER)
    height[bars] = FORD
    dry[bars] = Ground.OYSTER_BAR
    height[sunk] = SUNK
    dry[sunk & np.isin(dry, FLOODS)] = Ground.MUDFLAT
    ground = at_tide(dry, height, HALF_TIDE)

    variety = hash01(derive_seed(seed, "variety"), xs, ys)
    return LocalMap(
        region_x, region_y, seed, int(Biome.MANGROVE), ground, variety, arrival, ruin, trees, canopy, camp=camp,
        elevation=np.zeros((size, size), dtype=np.float32), character=int(character), current=current,
        tide_height=height, dry_ground=dry,
    )  # fmt: skip


def at_tide(dry: np.ndarray, height: np.ndarray, level: float) -> np.ndarray:
    """What every cell is when the water stands at ``level`` (0.0 low tide, 1.0 high tide).

    Where the water stands above the dry ground of a cell it is shallow water,
    and deep water where it stands more than DEEP above it. A bar of oyster
    shells shows as long as it can be waded; the trees, their roots, the ruin
    and the camp stay what they are.
    """
    depth = level - height
    ground = dry.copy()
    floods = np.isin(dry, FLOODS)
    ground[floods & (depth > 0.0)] = Ground.SHALLOWS
    ground[(floods | (dry == Ground.OYSTER_BAR)) & (depth > DEEP)] = Ground.DEEP_WATER
    return ground


def _sea_side(neighbours: tuple[Biome, ...]) -> tuple[float, float]:
    """The way to the open sea, as a step (east, south) of length 1; towards the south when there is none."""
    east = sum(step_x for (step_x, _), biome in zip(AROUND, neighbours) if biome == Biome.OCEAN)
    south = sum(step_y for (_, step_y), biome in zip(AROUND, neighbours) if biome == Biome.OCEAN)
    length = float(np.hypot(east, south))
    return (0.0, 1.0) if length == 0.0 else (east / length, south / length)


# ----- 1. The tidal height -----


def _noise(world_seed: int, salt: str, world_x, world_y, scale: float, octaves: int = 3, squash: float = 1.0):
    return fractal_noise(
        world_x / scale, world_y / (scale * squash), derive_seed(world_seed, "mangrove " + salt), octaves
    )


def _smooth(value: np.ndarray) -> np.ndarray:
    value = np.clip(value, 0.0, 1.0)
    return value * value * (3.0 - 2.0 * value)


def tidal_height(character: Character, world_seed: int, world_x, world_y, seaward: np.ndarray) -> np.ndarray:
    """How high every cell lies between the tides: 0 is the low water line, 1 the high water line.

    ``seaward`` runs from -1 on the side of the land to 1 on the side of the sea.
    """

    def noise(salt, scale, octaves=3, squash=1.0):
        return _noise(world_seed, salt, world_x, world_y, scale, octaves, squash)

    broad, fine = noise("broad", 34), noise("fine", 6, 2)
    creeks = np.abs(noise("creeks", 30, 2))  # a creek runs where this is close to zero
    # On the side of the sea the land runs out into open water, in every kind.
    sea = _smooth((seaward - 0.72) / 0.28)
    if character == C.TIDAL_FRINGE:
        # The sea comes up to the middle of the map over a wide flat, with bars of sand on it.
        out = (seaward * 64 + 12 + 14 * noise("shore", 40, 2)) / 52.0
        bars = _smooth(1.0 - np.abs(noise("bars", 26, 2, squash=0.35)) / 0.12)
        height = 1.02 - 1.25 * np.clip(out, -0.3, 1.5) + 0.5 * broad + 0.05 * fine
        height += 0.5 * bars * _smooth(out * 2.0) * _smooth((1.35 - out) * 3.0)
        height -= 0.8 * _smooth(1.0 - creeks / 0.05) * _smooth(1.0 - out)
        sea = 0.0
    elif character == C.SALT_FLATS:
        # The back of the mangrove: only the highest tides come here, and the sun leaves salt behind.
        height = 1.06 + 0.45 * broad + 0.04 * fine
        height -= 1.2 * _smooth(1.0 - creeks / 0.035)
    elif character == C.RIVER_MOUTH:
        # Side creeks that run into the river (the river itself is laid by the world's water).
        height = 0.74 + 1.0 * broad + 0.07 * fine
        height -= 0.9 * _smooth(1.0 - creeks / 0.06)
    else:  # the creek maze
        height = 0.70 + 1.15 * broad + 0.07 * fine
        height -= 1.15 * _smooth(1.0 - creeks / 0.095)
    height = height - 1.6 * sea
    return np.asarray(height, dtype=np.float32)


# ----- 2. The ridges -----


def _raise_ridge(height: np.ndarray, xs, ys, spot: tuple[int, int], reach: int, seed: int) -> None:
    """Raise a round ridge of sand and shells around ``spot``, with a ragged edge."""
    distance = np.hypot(xs - spot[0], ys - spot[1])
    edge = reach * (1.0 + 0.25 * fractal_noise(xs / 5.0, ys / 5.0, seed, 2))
    rise = _smooth((edge - distance) / RIDGE_SLOPE)
    ridge = (0.2 + (RIDGE_TOP - 0.2) * rise).astype(np.float32)
    np.maximum(height, ridge, out=height, where=rise > 0.0)


def _away_from_river(spot: tuple[int, int], from_river: np.ndarray, reach: int) -> tuple[int, int]:
    """``spot``, or the nearest spot to it from where a ridge of ``reach`` stays out of the river."""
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


# ----- 4. The dry ground -----


def _dry_ground(character, height, seaward, world_seed, world_x, world_y, seed, xs, ys) -> np.ndarray:
    """What every cell is when the water has gone, from its height and the kind of mangrove."""

    def noise(salt, scale, octaves=2, squash=1.0):
        return _noise(world_seed, salt, world_x, world_y, scale, octaves, squash)

    dry = np.full(height.shape, Ground.UNDERGROWTH, dtype=np.uint8)  # the floor under the trees
    dry[height < LOW_MUD] = Ground.MUDFLAT
    dry[(height >= LOW_MUD) & (height < RIDGE) & (noise("pencils", 9) > 0.05)] = Ground.BREATHING_ROOTS
    dry[height >= RIDGE] = Ground.SHELL_RIDGE
    dry[(height >= 0.97) & (height < 1.04) & (noise("cordgrass", 7) > 0.0)] = Ground.TALL_GRASS
    if character == C.SALT_FLATS:
        crust = noise("crust", 14)
        dry[height >= 0.98] = Ground.GLASSWORT
        dry[(height >= RIDGE) & (crust > -0.12)] = Ground.SALT_CRUST
        dry[height >= 1.16] = Ground.SHELL_RIDGE
    elif character == C.TIDAL_FRINGE:
        out = (seaward * 64 + 12 + 14 * noise("shore", 40)) / 52.0
        bars = _smooth(1.0 - np.abs(noise("bars", 26, squash=0.35)) / 0.12)
        dry[(height >= 0.3) & (height < RIDGE) & (bars > 0.35) & (out > 0.15)] = Ground.SHELL_RIDGE
    return dry


# ----- 6. The trees -----


def _tree_plans(character, height, thick, seed, xs, ys) -> list[tuple[TreeKind, np.ndarray, int, float]]:
    """Which trees grow where: (kind, where it may stand, how many cells apart, the share that has one).

    Red mangroves stand four cells apart at least, so there is always a way between their cages of roots.
    """
    pick = hash01(derive_seed(seed, "mangrove kinds"), xs, ys)
    if character == C.SALT_FLATS:
        return [(GREY, (height > 0.7) & (height < RIDGE), 5, 0.5),
                (GREY, (height >= RIDGE) & (thick > 0.25), 7, 0.3),
                (BUTTONWOOD, (height > 1.12) & (thick > 0.0), 6, 0.3)]  # fmt: skip
    if character == C.TIDAL_FRINGE:
        landward = _smooth((height - 0.3) / 0.5)
        return [(RED, (height > 0.2) & (height < 0.72) & (pick < landward + 0.12), 4, 0.5),
                (GREY, (height >= 0.66) & (height < RIDGE), 4, 0.6),
                (COCONUT, (height >= 1.02) & (pick < 0.6), 4, 0.4),
                (BUTTONWOOD, height >= RIDGE, 5, 0.5)]  # fmt: skip
    plans = [(OLD_RED, (height > 0.3) & (height < 0.62) & (pick < 0.1), 7, 0.5),
             (RED, (height > 0.12) & (height < 0.72), 4, 0.3),
             (GREY, (height >= 0.66) & (height < RIDGE), 4, 0.7),
             (BUTTONWOOD, (height >= RIDGE) & (pick < 0.75) & (thick > -0.2), 5, 0.4),
             (COCONUT, (height >= 1.03) & (pick >= 0.6), 4, 0.25)]  # fmt: skip
    if character == C.RIVER_MOUTH:
        plans.insert(1, (NIPA, (height > 0.05) & (height < 0.45) & (pick < 0.5), 3, 0.7))
    return plans


def _plant(dry, height, keep_open, plans, seed, xs, ys) -> list[Tree]:
    """Plant the trees of the plans, each kind in its turn, with the stilt roots of the red mangroves.

    Returns the trees, small ones first.
    """
    size = dry.shape[0]
    chance = hash01(derive_seed(seed, "mangrove trees"), xs, ys)
    inside = (xs > 4) & (xs < size - 5) & (ys > 4) & (ys < size - 5)
    free = np.isin(dry, TREES_STAND_ON) & ~keep_open & inside
    taken = np.zeros(dry.shape, dtype=bool)
    planted = []
    for kind, where, apart, share in plans:
        cells = np.argwhere(where & free & (chance < share))
        order = np.argsort(hash01(derive_seed(seed, "order", int(kind)), cells[:, 0], cells[:, 1]))
        for x, y in cells[order]:
            if taken[max(x - apart + 1, 0) : x + apart, max(y - apart + 1, 0) : y + apart].any():
                continue
            roots = OLD_STILTS if kind is OLD_RED else STILTS if kind in STILT_TREES else ()
            reach = 3 if roots else 1
            # Nothing else stands where a trunk or its roots will be, and a cage never touches a trunk.
            around = dry[x - reach : x + reach + 1, y - reach : y + reach + 1]
            if np.isin(around, [Ground.TRUNK, Ground.STILT_ROOTS]).any():
                continue
            if roots and keep_open[x - 2 : x + 3, y - 2 : y + 3].any():
                continue
            taken[x, y] = True
            crown = int(hash01(seed, int(x), int(y), 9)[0] * len(CROWNS[kind]))
            planted.append(Tree(int(x), int(y), kind, crown))
            dry[x, y] = Ground.TRUNK
            for step_x, step_y, _ in roots:
                if np.isin(dry[x + step_x, y + step_y], TREES_STAND_ON):
                    dry[x + step_x, y + step_y] = Ground.STILT_ROOTS
    return sorted(planted, key=lambda tree: tree.reach)


def _dress(character, dry, keep_open, height, canopy, seed, xs, ys) -> None:
    """The dead trees of the salt flats, and the driftwood the sea left on the flats of the fringe."""
    roll = hash01(derive_seed(seed, "mangrove dress"), xs, ys)
    free = ~keep_open & np.isin(dry, TREES_STAND_ON) & (canopy < 0)
    if character == C.SALT_FLATS:
        for x, y in np.argwhere(free & (height > 0.9) & (roll < SNAGS)):
            if not np.isin(dry[x - 1 : x + 2, y - 1 : y + 2], [Ground.TRUNK, Ground.STILT_ROOTS]).any():
                dry[x, y] = Ground.DEAD_TREE
    elif character == C.TIDAL_FRINGE:
        dry[free & (height > 0.9) & (height < RIDGE) & (roll > 1.0 - DRIFTWOOD)] = Ground.LOG


def _nearest_dry(ground: np.ndarray, spot: tuple[int, int]) -> tuple[int, int]:
    """The cell of dry open ground closest to ``spot``."""
    xs, ys = np.nonzero(np.isin(ground, [Ground.SHELL_RIDGE, Ground.UNDERGROWTH, Ground.BREATHING_ROOTS]))
    nearest = int(((xs - spot[0]) ** 2 + (ys - spot[1]) ** 2).argmin())
    return int(xs[nearest]), int(ys[nearest])
