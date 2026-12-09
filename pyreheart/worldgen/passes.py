"""Layer 6 of the world: mountain passes.

Mountains are a wall on the world map: they cannot be walked across. A pass
is a way through that wall. The generator opens two kinds:

- Where a range closes off a piece of land completely, a pass is opened at a
  low place in the range, so all land that matters can be reached on foot.
- Where a range can be walked around, but only by a long way, a pass is
  opened where the range is thin and low. It is a shortcut.
"""

import heapq
from collections import deque

import numpy as np

from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.grid import STEPS, can_step, walking_areas
from pyreheart.worldgen.world import MOUNTAIN_LEVEL

MOUNTAIN_BIOMES = (Biome.MOUNTAINS, Biome.SNOW_PEAKS)
WATER_BIOMES = (Biome.OCEAN, Biome.PACK_ICE, Biome.LAKE)

# Land closed in by mountains gets a pass when it is at least this many
# regions large. Smaller pockets stay hidden valleys.
MIN_AREA_FOR_PASS = 6
# A pass looks for the easiest way through a range. Every region of mountain
# it crosses costs 1, plus this much for every unit of height above the foot
# of the mountains: it prefers a short way over low ground.
HEIGHT_COST = 12.0

# A shortcut pass crosses a range in a straight line of at most this many regions.
MAX_SHORTCUT_LENGTH = 4
# A shortcut is only opened where walking around the mountains takes more
# than this many steps. A lower number gives more passes.
MIN_DETOUR = 16

_STRAIGHT = ((0, -1), (1, 0), (0, 1), (-1, 0))


def mountain_wall(biome: np.ndarray) -> np.ndarray:
    """Return a grid that is True where mountains stand in the way."""
    return np.isin(biome, [int(kind) for kind in MOUNTAIN_BIOMES])


def generate_passes(elevation: np.ndarray, biome: np.ndarray) -> np.ndarray:
    """Return a grid that is True where a pass runs through the mountains."""
    mountains = mountain_wall(biome)
    water = np.isin(biome, [int(kind) for kind in WATER_BIOMES])
    open_land = ~mountains & ~water
    passes = np.zeros(elevation.shape, dtype=bool)
    if not mountains.any() or not open_land.any():
        return passes
    _open_closed_off_land(elevation, mountains, open_land, passes)
    _open_shortcuts(elevation, mountains, open_land, passes)
    return passes


def _open_closed_off_land(elevation, mountains, open_land, passes) -> None:
    """Open a pass to every piece of land that mountains close off."""
    areas = walking_areas(open_land)
    sizes = np.bincount(areas.ravel())
    sizes[0] = 0  # number 0 is everything that cannot be walked
    main = int(sizes.argmax())  # the largest area; the journey starts in it

    cost, came_from = _ways_through_the_mountains(elevation, mountains, areas, main)
    for area in range(1, len(sizes)):
        if area == main or sizes[area] < MIN_AREA_FOR_PASS:
            continue
        # The region of this area that is cheapest to reach from the main area.
        cells = np.argwhere(areas == area)
        costs = cost[cells[:, 0], cells[:, 1]]
        if not np.isfinite(costs.min()):
            continue  # an island: no mountains lead there, only water
        x, y = (int(value) for value in cells[int(costs.argmin())])
        # Walk the way back to the main area; every mountain on it is a pass.
        while areas[x, y] != main:
            if mountains[x, y]:
                passes[x, y] = True
            x, y = came_from[x, y]


def _open_shortcuts(elevation, mountains, open_land, passes) -> None:
    """Open a pass wherever a thin part of a range saves a long way around."""
    width, height = elevation.shape
    # Every straight crossing of a range: from a region of open land east or
    # south over a few mountains to open land again.
    crossings = []
    for x, y in np.argwhere(open_land):
        x, y = int(x), int(y)
        for step_x, step_y in ((1, 0), (0, 1)):
            cells = []
            next_x, next_y = x + step_x, y + step_y
            while (
                next_x < width and next_y < height
                and mountains[next_x, next_y] and len(cells) < MAX_SHORTCUT_LENGTH
            ):  # fmt: skip
                cells.append((next_x, next_y))
                next_x, next_y = next_x + step_x, next_y + step_y
            if cells and next_x < width and next_y < height and open_land[next_x, next_y]:
                effort = sum(_effort(elevation, cell_x, cell_y) for cell_x, cell_y in cells)
                crossings.append((effort, x, y, next_x, next_y, cells))
    # The easiest crossings come first. A crossing becomes a pass when the
    # way around it is long; passes opened earlier count as ways around.
    crossings.sort(key=lambda crossing: crossing[:5])
    walk = open_land | passes
    areas = walking_areas(walk)
    for _effort_needed, from_x, from_y, to_x, to_y, cells in crossings:
        if areas[from_x, from_y] != areas[to_x, to_y]:
            continue  # there is no way around at all: a hidden valley stays hidden
        if _within_reach(walk, from_x, from_y, to_x, to_y, MIN_DETOUR):
            continue
        for cell_x, cell_y in cells:
            passes[cell_x, cell_y] = True
            walk[cell_x, cell_y] = True


def _effort(elevation, x: int, y: int) -> float:
    """How hard it is to take a pass through one region of mountains."""
    return 1.0 + HEIGHT_COST * max(float(elevation[x, y]) - MOUNTAIN_LEVEL, 0.0)


def _within_reach(walk, from_x: int, from_y: int, to_x: int, to_y: int, steps: int) -> bool:
    """True when one region can be walked to from another in at most ``steps`` steps."""
    seen = {(from_x, from_y)}
    queue = deque([(from_x, from_y, 0)])
    while queue:
        x, y, walked = queue.popleft()
        if (x, y) == (to_x, to_y):
            return True
        if walked == steps:
            continue
        for step_x, step_y in STEPS:
            neighbour = (x + step_x, y + step_y)
            if neighbour not in seen and can_step(walk, x, y, step_x, step_y):
                seen.add(neighbour)
                queue.append((*neighbour, walked + 1))
    return False


def _ways_through_the_mountains(elevation, mountains, areas, main):
    """Find the easiest way from the main area to every other region.

    Returns the cost of reaching every region and, for every region, the
    neighbour it is reached from. Walking open land costs nothing; crossing a
    region of mountains costs more the higher it lies. Water cannot be
    crossed. Steps are straight (not diagonal), so a pass is an unbroken row
    of regions.
    """
    width, height = elevation.shape
    cost = np.full((width, height), np.inf)
    came_from = np.zeros((width, height, 2), dtype=np.int32)
    queue = []
    for x, y in np.argwhere(areas == main):
        cost[x, y] = 0.0
        queue.append((0.0, int(x), int(y)))
    heapq.heapify(queue)
    while queue:
        so_far, x, y = heapq.heappop(queue)
        if so_far > cost[x, y]:
            continue  # a cheaper way to this region was found already
        for step_x, step_y in _STRAIGHT:
            next_x, next_y = x + step_x, y + step_y
            if not (0 <= next_x < width and 0 <= next_y < height):
                continue
            if mountains[next_x, next_y]:
                step = _effort(elevation, next_x, next_y)
            elif areas[next_x, next_y]:
                step = 0.0
            else:
                continue  # water
            if so_far + step < cost[next_x, next_y]:
                cost[next_x, next_y] = so_far + step
                came_from[next_x, next_y] = (x, y)
                heapq.heappush(queue, (so_far + step, next_x, next_y))
    return cost, came_from
