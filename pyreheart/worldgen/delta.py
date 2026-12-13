"""Layer 5 of the world: the great river of the jungle and its delta.

Every world has one river that matters more than the others: it runs through
the jungle and reaches the sea in the south. The region where it meets the
sea is its delta. The world remembers where that is, so stories and
settlements can refer to it.

On the world map the delta looks like any other river mouth. Its arms,
channels and mud banks are far smaller than one region and belong on the
local map of the delta.

This layer does not invent a river and does not change the land. It picks
the stream that fits best and makes it longer upstream when it is short.
"""

from dataclasses import dataclass

import numpy as np

from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.water import DIRECTIONS, NO_FLOW

# --- Settings. Change these to change the great river of every world. ---

SOUTH = 2  # the position of "south" in DIRECTIONS
SMALLEST_STREAM = 2.0  # a stream with less water than this cannot become the great river
MIN_JUNGLE_REACH = 4  # regions of jungle the river must run through, at least
GOOD_LENGTH = 8  # regions; a river this long is always chosen before a shorter one
MIN_LENGTH = 12  # regions; a shorter river is made longer upstream
SPRING_FLOW = 1.0  # ... but never past the point where it carries less water than this

JUNGLE_BIOMES = (int(Biome.JUNGLE), int(Biome.SWAMP), int(Biome.MANGROVE))


@dataclass
class GreatRiver:
    """What this layer adds. Both grids are indexed [x, y]."""

    river: np.ndarray  # the rivers of the world, with the great river over its whole length
    delta: np.ndarray  # True in the region where the great river meets the sea


def generate_great_river(
    elevation: np.ndarray,
    biome: np.ndarray,
    downstream: np.ndarray,
    flow: np.ndarray,
    river: np.ndarray,
    lake: np.ndarray,
) -> GreatRiver:
    """Pick the great river of the jungle and mark its delta.

    A world without a stream that reaches the sea in the jungle is returned
    with its rivers unchanged and no delta.
    """
    result = GreatRiver(river=river.copy(), delta=np.zeros(elevation.shape, dtype=bool))
    land = elevation > 0.0
    mouth = _best_mouth(land, biome, downstream, flow, river, lake)
    if mouth is not None:
        for region in _upstream(mouth, downstream, flow, river, lake, land):
            if not lake[region]:
                result.river[region] = True
        result.delta[mouth] = True
    return result


def _best_mouth(land, biome, downstream, flow, river, lake) -> tuple[int, int] | None:
    """Return the region where the great river meets the sea, or None.

    It is the stream with the most water that reaches the sea in the jungle
    on a south coast. A stream that is too short to be called a river only
    wins when there is nothing longer, and a world without such a stream on
    a south coast gets a great river that reaches the sea to the west, east
    or north.
    """
    width, height = land.shape
    jungle = np.isin(biome, JUNGLE_BIOMES)
    best: tuple[int, int] | None = None
    best_worth = (False, False, 0.0)  # (long enough, runs south into the sea, how much water)
    for x in range(width):
        for y in range(height):
            direction = int(downstream[x, y])
            if not (land[x, y] and jungle[x, y]) or lake[x, y] or direction == NO_FLOW:
                continue
            if flow[x, y] < SMALLEST_STREAM:
                continue
            step_x, step_y = DIRECTIONS[direction]
            sea_x, sea_y = x + step_x, y + step_y
            if not (0 <= sea_x < width and 0 <= sea_y < height) or land[sea_x, sea_y]:
                continue  # this region does not empty into the sea
            stem = _upstream((x, y), downstream, flow, river, lake, land)
            if sum(bool(jungle[region]) for region in stem) < MIN_JUNGLE_REACH:
                continue
            worth = (len(stem) >= GOOD_LENGTH, direction == SOUTH, float(flow[x, y]))
            if worth > best_worth:
                best, best_worth = (x, y), worth
    return best


def _upstream(mouth, downstream, flow, river, lake, land) -> list[tuple[int, int]]:
    """Follow a stream up from its mouth, always along the most water.

    The walk goes on as long as there is a river or a lake to follow, and
    beyond that until the stream is MIN_LENGTH long or runs too thin.
    """
    width, height = flow.shape
    stem = [mouth]
    x, y = mouth
    while True:
        most: tuple[int, int] | None = None
        for direction, (step_x, step_y) in enumerate(DIRECTIONS):
            from_x, from_y = x - step_x, y - step_y
            if not (0 <= from_x < width and 0 <= from_y < height) or not land[from_x, from_y]:
                continue
            if int(downstream[from_x, from_y]) != direction:
                continue  # that region does not flow into this one
            if most is None or flow[from_x, from_y] > flow[most]:
                most = (from_x, from_y)
        if most is None:
            return stem
        is_water = bool(river[most] or lake[most])
        may_grow = len(stem) < MIN_LENGTH and flow[most] >= SPRING_FLOW and not lake[x, y]
        if not (is_water or may_grow):
            return stem
        stem.append(most)
        x, y = most
