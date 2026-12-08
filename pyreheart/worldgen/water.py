"""Layer 3 of the world: rivers and lakes.

Rain that falls on the land has to go somewhere. Every region passes its
water on to a lower neighbour, and so on until the water reaches the sea.
Where enough water comes together there is a river.

Sometimes the land forms a bowl with no way down. The water gathers at the
bottom as a lake, and leaves the bowl through a gorge at the lowest point of
its rim, the way real rivers cut through hills.

Water only flows north, east, south or west, never diagonally. A river can
then be drawn as one unbroken line of characters.
"""

import heapq
from dataclasses import dataclass

import numpy as np

from pyreheart.worldgen.noise import fractal_noise, hash01

# --- Settings. Change these to change the water of every world. ---

RIVER_FLOW = 7.0  # a region has a river when at least this much water passes through
WANDER = 0.05  # small bumps in the ground that make rivers wind instead of run straight
HOLLOWS = 0.09  # wider, gentle dips in the ground: the bowls that lakes form in
HOLLOW_SIZE = 7.0  # how wide those dips are, in regions
LAKE_DEPTH = 0.015  # a region lies in a bowl when water would stand this deep there
MIN_LAKE_SIZE = 4  # regions; a smaller bowl only has a river running through it
MAX_LAKE_SIZE = 24  # regions; a larger bowl keeps dry land around its lake
# Every world gets between this few and this many lakes: its deepest bowls.
FEWEST_LAKES = 3
MOST_LAKES = 5
LAKE_SPACING = 12  # regions between two lakes at least, so they spread over the world
MIN_RIVER_LENGTH = 4  # regions; shorter trickles are left off the map
# Warm air dries the ground, so less of the rain reaches a river there.
DRYING_PER_DEGREE = 14.0  # millimetres of rain lost per year for every degree above zero
DRYING_ALWAYS = 80.0  # millimetres of rain lost per year everywhere
LEAST_RUNOFF = 0.08  # share of the rain that reaches a river whatever the heat

# The four ways water can flow, as steps in x and y. The position in this
# list is the number stored in ``Water.downstream``.
DIRECTIONS = ((0, -1), (1, 0), (0, 1), (-1, 0))  # north, east, south, west
NO_FLOW = -1  # stored for the sea, where the water has arrived

_TINY_HEIGHT = 1e-6  # land is never lower than this, so it stays above the sea


@dataclass
class Water:
    """The rivers and lakes of one world. All grids are indexed [x, y]."""

    # Which way water leaves each region: a position in DIRECTIONS, or NO_FLOW
    # for the sea. Following it from any region of land leads to the sea.
    downstream: np.ndarray
    flow: np.ndarray  # how much water passes through each region
    river: np.ndarray  # True where a river runs
    lake: np.ndarray  # True where a lake lies


def generate_water(
    seed: int, elevation: np.ndarray, temperature: np.ndarray, rainfall: np.ndarray
) -> Water:
    """Work out where the rain goes: rivers, lakes and the way to the sea."""
    width, height = elevation.shape
    is_sea = elevation <= 0.0

    xs = np.arange(width, dtype=np.float64)[:, np.newaxis] + 0.5
    ys = np.arange(height, dtype=np.float64)[np.newaxis, :] + 0.5
    bumps = fractal_noise(xs / 3.5, ys / 3.5, seed, 3)
    hollows = fractal_noise(xs / HOLLOW_SIZE, ys / HOLLOW_SIZE, seed + 1, 2)
    ground = elevation + WANDER * bumps + HOLLOWS * hollows
    ground = np.where(is_sea, 0.0, np.maximum(ground, _TINY_HEIGHT))

    downstream, level, order = _way_to_the_sea(ground, is_sea)
    lake_count = FEWEST_LAKES + int(hash01(seed, 7)[0] * (MOST_LAKES - FEWEST_LAKES + 1))
    lake = _lakes(ground, level, is_sea, lake_count)

    runoff = np.maximum(
        rainfall - DRYING_ALWAYS - DRYING_PER_DEGREE * np.maximum(temperature, 0.0),
        LEAST_RUNOFF * rainfall,
    )
    flow = np.where(is_sea, 0.0, runoff / 1000.0).astype(np.float64)
    # From the regions furthest from the sea back to the coast, so a region
    # has received all its water before it passes it on.
    for x, y in reversed(order):
        next_x, next_y = _next_region(x, y, int(downstream[x, y]))
        if 0 <= next_x < width and 0 <= next_y < height and downstream[x, y] != NO_FLOW:
            flow[next_x, next_y] += flow[x, y]

    river = ~is_sea & ~lake & (flow >= RIVER_FLOW)
    river = _without_short_rivers(river, downstream, order)
    return Water(downstream, flow.astype(np.float32), river, lake)


def _without_short_rivers(
    river: np.ndarray, downstream: np.ndarray, order: list[tuple[int, int]]
) -> np.ndarray:
    """Return the rivers without those that are only a few regions long.

    A river here means a mouth with everything that flows into it: the main
    stream and all its branches.
    """
    width, height = river.shape

    def next_river(x: int, y: int) -> tuple[int, int] | None:
        """Return the river region that x, y flows into, if there is one."""
        next_x, next_y = _next_region(x, y, int(downstream[x, y]))
        if 0 <= next_x < width and 0 <= next_y < height and river[next_x, next_y]:
            return next_x, next_y
        return None

    # Count from the sources down: every region knows how many river regions
    # lie upstream of it, itself included.
    length = river.astype(np.int64)
    for x, y in reversed(order):
        if river[x, y] and (onward := next_river(x, y)):
            length[onward] += length[x, y]
    # Then from the mouths up: every region learns the length of its whole river.
    keep = np.zeros(river.shape, dtype=bool)
    for x, y in order:
        if river[x, y]:
            onward = next_river(x, y)
            keep[x, y] = keep[onward] if onward else length[x, y] >= MIN_RIVER_LENGTH
    return keep


def _next_region(x: int, y: int, direction: int) -> tuple[int, int]:
    """Return the region one step from x, y in a direction (may be off the map)."""
    step_x, step_y = DIRECTIONS[direction]
    return x + step_x, y + step_y


def _way_to_the_sea(
    ground: np.ndarray, is_sea: np.ndarray
) -> tuple[np.ndarray, np.ndarray, list[tuple[int, int]]]:
    """Find for every region of land which way its water flows.

    We walk inland from the sea, always continuing from the lowest region
    reached so far, like a tide that slowly rises over the land. Each region
    drains towards the region it was reached from. On a slope that is simply
    downhill. A bowl is entered over the lowest point of its rim, so that is
    where its water leaves again.

    Returns the direction of flow, the level at which water can stand in
    every region (higher than the ground only inside a bowl), and the regions
    in the order they were reached.
    """
    width, height = ground.shape
    downstream = np.full(ground.shape, NO_FLOW, dtype=np.int8)
    level = ground.copy()
    reached = np.zeros(ground.shape, dtype=bool)
    order: list[tuple[int, int]] = []
    # The regions to continue from, lowest first: (height, x, y).
    waiting: list[tuple[float, int, int]] = []
    # Water leaves the land at the sea. A map without any sea (only in tests)
    # lets it run off the edge of the map instead.
    has_sea = bool(is_sea.any())
    for x in range(width):
        for y in range(height):
            on_edge = x in (0, width - 1) or y in (0, height - 1)
            if is_sea[x, y] or (on_edge and not has_sea):
                reached[x, y] = True
                if not is_sea[x, y]:
                    downstream[x, y] = _direction_off_map(x, y, width, height)
                heapq.heappush(waiting, (float(ground[x, y]), x, y))
    while waiting:
        _, x, y = heapq.heappop(waiting)
        if not is_sea[x, y]:
            order.append((x, y))
        for direction, next_x, next_y in _neighbours(x, y, width, height):
            if not reached[next_x, next_y]:
                reached[next_x, next_y] = True
                downstream[next_x, next_y] = (direction + 2) % 4  # back the way we came
                level[next_x, next_y] = max(ground[next_x, next_y], level[x, y])
                heapq.heappush(waiting, (float(ground[next_x, next_y]), next_x, next_y))
    return downstream, level, order


def _direction_off_map(x: int, y: int, width: int, height: int) -> int:
    """Return the direction in which a region at the edge leaves the map."""
    for direction, (step_x, step_y) in enumerate(DIRECTIONS):
        if not (0 <= x + step_x < width and 0 <= y + step_y < height):
            return direction
    raise ValueError(f"region {x}, {y} is not at the edge of the map")


def _lakes(ground: np.ndarray, level: np.ndarray, is_sea: np.ndarray, count: int) -> np.ndarray:
    """Return where the lakes lie: in the deepest bowls of the land."""
    width, height = ground.shape
    in_bowl = ~is_sea & (level - ground >= LAKE_DEPTH)
    done = np.zeros(ground.shape, dtype=bool)
    bowls = []  # (how deep, x and y of the bottom, regions from the bottom up)
    # Start at the lowest ground, so every bowl is found at its bottom.
    lowest_first = sorted(
        (float(ground[x, y]), int(x), int(y)) for x, y in zip(*np.nonzero(in_bowl))
    )
    for _, start_x, start_y in lowest_first:
        if done[start_x, start_y]:
            continue
        # Let the water rise from the bottom of the bowl, lowest region first.
        regions = []
        shore = [(float(ground[start_x, start_y]), start_x, start_y)]
        done[start_x, start_y] = True
        while shore:
            _, x, y = heapq.heappop(shore)
            regions.append((x, y))
            for _, next_x, next_y in _neighbours(x, y, width, height):
                if in_bowl[next_x, next_y] and not done[next_x, next_y]:
                    done[next_x, next_y] = True
                    heapq.heappush(shore, (float(ground[next_x, next_y]), next_x, next_y))
        if len(regions) >= MIN_LAKE_SIZE:
            depth = float(level[start_x, start_y] - ground[start_x, start_y])
            bowls.append((-depth, start_x, start_y, regions))

    # The deepest bowls hold the lakes, as long as they are not too close to
    # a lake that is already there. The others only have a river through them.
    lake = np.zeros(ground.shape, dtype=bool)
    bottoms: list[tuple[int, int]] = []
    for _, bottom_x, bottom_y, regions in sorted(bowls):
        if len(bottoms) == count:
            break
        if any(
            (bottom_x - x) ** 2 + (bottom_y - y) ** 2 < LAKE_SPACING**2 for x, y in bottoms
        ):
            continue
        bottoms.append((bottom_x, bottom_y))
        for x, y in regions[:MAX_LAKE_SIZE]:
            lake[x, y] = True
    return lake


def _neighbours(x: int, y: int, width: int, height: int):
    """Yield (direction, x, y) for the neighbours of a region that lie on the map."""
    for direction, (step_x, step_y) in enumerate(DIRECTIONS):
        next_x, next_y = x + step_x, y + step_y
        if 0 <= next_x < width and 0 <= next_y < height:
            yield direction, next_x, next_y
