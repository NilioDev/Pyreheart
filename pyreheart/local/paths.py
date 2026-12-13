"""Game trails on a local map: narrow paths that join the places of a region.

Animals and the odd wanderer have trodden trails between the places of a
region: the clearing where the player arrives, the camp, the ruin and the
places with a story. Some trails run on over the edge of the map into the
next region. A trail takes the easy way, as feet do: around rocks and drops,
along the slope rather than up it, and over the water at a ford.

A trail is laid in one go, as a network: the first trail starts at the
arrival clearing, and every next place is joined to the nearest bit of trail
there already is. So trails fork and meet, the way real ones do.

Where a trail leaves the map comes from both regions that share the edge,
like the water (see water.py), so the two sides will match when regions
join up. Whether an edge has a trail at all is decided the same way.
"""

import numpy as np
import tcod.path

from pyreheart.local.local_map import Ground
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.world import World

# The four neighbours a trail can lead to, as steps (east, south).
EDGES = ((0, -1), (1, 0), (0, 1), (-1, 0))
# Nobody walks into these: a trail never leads there.
NO_TRAIL_INTO = frozenset({
    Biome.OCEAN, Biome.PACK_ICE, Biome.LAKE, Biome.FROZEN_LAKE, Biome.ICE_SHEET, Biome.GLACIER,
})  # fmt: skip
TRAIL_CHANCE = 0.55  # the share of the edges between two regions that a trail crosses
TRAIL_MARGIN = 16  # a trail crosses an edge at least this far from a corner

# What a step costs a trail, for the easy way. Ground not listed here stops a trail.
TRAIL_COSTS = {
    Ground.GRASS: 4,
    Ground.UNDERGROWTH: 4,
    Ground.FLAGSTONE: 3,
    Ground.RUBBLE: 8,
    Ground.BANK: 6,
    Ground.STEPPING_STONES: 3,  # a ford: the easy way over the water
    Ground.REEDS: 12,
    Ground.BROOK: 24,
    Ground.SHALLOWS: 30,
}
STEEP = 900.0  # the extra cost of a step, per unit of height it climbs (so a trail follows the slope)
WANDERS = 12  # how much a trail winds, by a soft noise
WANDER_SIZE = 11.0  # cells: how wide the bends are
# The ground a trail is trodden into; elsewhere (stones, water, mud) the ground stays as it is.
TRODDEN = (Ground.GRASS, Ground.UNDERGROWTH)


def trail_crossings(world: World, region_x: int, region_y: int, size: int) -> list[tuple[int, int]]:
    """The cells on the edge of the map where a trail runs on into the next region."""
    found = []
    for step_x, step_y in EDGES:
        x, y = region_x + step_x, region_y + step_y
        if not (0 <= x < world.width and 0 <= y < world.height):
            continue
        if Biome(int(world.biome[x, y])) in NO_TRAIL_INTO:
            continue
        first, second = sorted(((region_x, region_y), (x, y)))
        seed = derive_seed(world.seed, "trail crossing")
        has_trail, along = hash01(seed, first[0], first[1], second[0], second[1], np.arange(2))
        if has_trail >= TRAIL_CHANCE:
            continue
        along = TRAIL_MARGIN + int(along * (size - 2 * TRAIL_MARGIN))
        if step_y:
            found.append((along, 0 if step_y < 0 else size - 1))
        else:
            found.append((0 if step_x < 0 else size - 1, along))
    return found


def lay_trails(
    ground: np.ndarray,
    height: np.ndarray,
    start: tuple[int, int],
    goals: list[tuple[int, int]],
    world_x: np.ndarray,
    world_y: np.ndarray,
    world_seed: int,
) -> np.ndarray:
    """Tread trails from ``start`` to every one of ``goals`` into ``ground``; return where they run.

    ``height`` is the height of the land, and ``world_x``, ``world_y`` the place of
    every cell in the whole world, for the bends.
    """
    cost = _trail_costs(ground, height, world_x, world_y, world_seed)
    trail = np.zeros(ground.shape, dtype=bool)
    trail[start] = True
    for goal in goals:
        if cost[goal] == 0 or trail[goal]:
            continue
        graph = tcod.path.SimpleGraph(cost=cost, cardinal=2, diagonal=3)
        finder = tcod.path.Pathfinder(graph)
        for root in zip(*np.nonzero(trail)):
            finder.add_root((int(root[0]), int(root[1])))
        way = [tuple(cell) for cell in finder.path_to(goal).tolist()]
        if len(way) < 2 or not trail[way[0]]:
            continue  # no way there
        for (before_x, before_y), (x, y) in zip(way, way[1:]):
            if x != before_x and y != before_y:
                # A trail never goes from one cell to the next only by a corner: tread the easier corner too.
                one, other = (x, before_y), (before_x, y)
                corner = one if 0 < cost[one] and (cost[other] == 0 or cost[one] <= cost[other]) else other
                if cost[corner]:
                    trail[corner] = True
            trail[x, y] = True
    ground[trail & np.isin(ground, TRODDEN)] = Ground.PATH
    return trail


def _trail_costs(
    ground: np.ndarray, height: np.ndarray, world_x: np.ndarray, world_y: np.ndarray, world_seed: int
) -> np.ndarray:
    """What a step onto every cell costs a trail; 0 where a trail cannot go."""
    base = np.zeros(int(ground.max()) + 1 if ground.size else 1, dtype=np.int32)
    for kind, value in TRAIL_COSTS.items():
        if kind < len(base):
            base[kind] = value
    cost = base[ground].astype(np.float64)
    climb = np.zeros(height.shape)
    climb[1:-1, :] = np.abs(height[2:, :] - height[:-2, :]) / 2.0
    climb[:, 1:-1] = np.maximum(climb[:, 1:-1], np.abs(height[:, 2:] - height[:, :-2]) / 2.0)
    wander = (fractal_noise(world_x / WANDER_SIZE, world_y / WANDER_SIZE, derive_seed(world_seed, "trails"), 2) + 1.0)
    walkable = cost > 0
    cost += STEEP * climb + WANDERS * wander / 2.0
    return np.where(walkable, np.round(cost), 0).astype(np.int32)
