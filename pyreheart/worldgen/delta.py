"""Layer 5 of the world: the great river of the jungle and its delta.

Every world has one river that matters more than the others: it runs through
the jungle and reaches the sea at a delta, a tongue of low, swampy land that
the river has built out into the sea. The world remembers where the delta
lies, so stories and settlements can refer to it.

On the world map the delta is only that: the river and the swamp at its
mouth. Its arms, channels and mud banks are far smaller than one region and
belong on the local map of the delta.

This layer does not invent a river. It picks the stream that fits best,
makes it longer upstream when it is short, and builds the delta at its mouth.
"""

from dataclasses import dataclass

import numpy as np

from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.grid import connected_to_edge
from pyreheart.worldgen.water import DIRECTIONS, NO_FLOW

# --- Settings. Change these to change the great river of every world. ---

SOUTH = 2  # the position of "south" in DIRECTIONS
SOUTH_COUNTS = 1.6  # a mouth on the south coast counts as this much more water
SMALLER_DELTA_COUNTS = 0.6  # ... and a place with room for only a small delta as this much less
SMALLEST_STREAM = 2.0  # a stream with less water than this cannot become the great river
MIN_JUNGLE_REACH = 4  # regions of jungle the river must run through, at least
MIN_LENGTH = 12  # regions; a shorter river is made longer upstream
SPRING_FLOW = 1.0  # ... but never past the point where it carries less water than this
FLAT_BELOW = 0.2  # a delta only forms on the sea and on land lower than this
DELTA_HEIGHT = 0.02  # how high the new land of the delta lies above the sea

# The shapes a delta can have, best first. A shape is a list of rows, from
# the old coast out to sea; each row says how far the land reaches to the
# left and to the right of the river, which runs straight down the middle.
#
#       │
#      ░│░      (-1, 1)
#     ░░│░░     (-2, 2)
#      ░│░      (-1, 1)
DELTA_SHAPES = (
    ((-1, 1), (-2, 2), (-1, 1)),
    ((-1, 1), (-2, 2)),
    ((-1, 1), (-1, 1)),
)
# The delta starts right at the mouth of the river, or one region further out.
STEPS_OUT = (1, 2)

JUNGLE_BIOMES = (int(Biome.JUNGLE), int(Biome.SWAMP))


@dataclass
class GreatRiver:
    """What this layer changes and adds. All grids are indexed [x, y]."""

    elevation: np.ndarray  # with the new land of the delta
    biome: np.ndarray  # with the swamp of the delta
    downstream: np.ndarray  # with the way the water runs through the delta
    flow: np.ndarray
    river: np.ndarray  # with the river made longer, and led through the delta
    delta: np.ndarray  # True where the delta lies


@dataclass
class _Site:
    """A place where a delta fits: a mouth and the shape that has room there."""

    mouth: tuple[int, int]
    direction: int  # the way the river runs into the sea, as a position in DIRECTIONS
    steps_out: int  # how many regions beyond the mouth the delta starts
    shape: tuple
    worth: float  # the higher, the better this place is


def generate_great_river(
    elevation: np.ndarray,
    biome: np.ndarray,
    downstream: np.ndarray,
    flow: np.ndarray,
    river: np.ndarray,
    lake: np.ndarray,
) -> GreatRiver:
    """Pick the great river of the jungle and build its delta.

    A world without a fitting place (no jungle at the sea, for example) is
    returned unchanged, with an empty delta.
    """
    result = GreatRiver(
        elevation=elevation.copy(),
        biome=biome.copy(),
        downstream=downstream.copy(),
        flow=flow.copy(),
        river=river.copy(),
        delta=np.zeros(elevation.shape, dtype=bool),
    )
    site = _best_site(elevation, biome, downstream, flow, river, lake)
    if site is not None:
        _make_longer(site.mouth, result, lake)
        _build_delta(site, result)
    return result


def _best_site(elevation, biome, downstream, flow, river, lake) -> _Site | None:
    """Return the best place for the delta, or None when there is none."""
    width, height = elevation.shape
    land = elevation > 0.0
    jungle = np.isin(biome, JUNGLE_BIOMES)
    sites: list[_Site] = []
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
            for site in _ways_to_fit((x, y), direction, set(stem), land, elevation, river, lake):
                site.worth = float(flow[x, y])
                if direction == SOUTH:
                    site.worth *= SOUTH_COUNTS
                if site.shape != DELTA_SHAPES[0]:
                    site.worth *= SMALLER_DELTA_COUNTS
                sites.append(site)
    # The best place first. A delta must not close off a bay: the sea stays
    # one piece. That check is slow, so it is only done from the best down.
    for site in sorted(sites, key=lambda site: -site.worth):
        sea = ~land
        for region in _delta_land(site):
            sea[region] = False
        if np.array_equal(connected_to_edge(sea), sea):
            return site
    return None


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


def _make_longer(mouth, result: GreatRiver, lake: np.ndarray) -> None:
    """Draw the great river on the map over its whole length."""
    land = result.elevation > 0.0
    stem = _upstream(mouth, result.downstream, result.flow, result.river, lake, land)
    for region in stem:
        if not lake[region]:
            result.river[region] = True


def _ways_to_fit(mouth, direction, stem, land, elevation, river, lake) -> list[_Site]:
    """Return every way a delta fits at this mouth, the largest shape first."""
    sites = []
    for shape in DELTA_SHAPES:
        for steps_out in STEPS_OUT:
            site = _Site(mouth, direction, steps_out, shape, 0.0)
            if _fits(site, stem, land, elevation, river, lake):
                sites.append(site)
                break  # one place per shape is enough
    return sites


def _fits(site: _Site, stem, land, elevation, river, lake) -> bool:
    """Check that the delta has room: flat ground or sea, and open sea beyond."""
    width, height = land.shape
    regions = set(_delta_land(site))
    onward_x, onward_y = DIRECTIONS[site.direction]
    for region in regions:
        x, y = region
        # The delta stays off the edge of the map, where there is only sea.
        if not (1 <= x < width - 1 and 1 <= y < height - 1):
            return False
        if land[region]:
            if elevation[region] >= FLAT_BELOW or lake[region]:
                return False
            if river[region] and region not in stem:
                return False  # another river already runs here
        # Straight on from every region lies more delta or the open sea, so
        # that all its water can run off.
        beyond = (x + onward_x, y + onward_y)
        if beyond in regions:
            continue
        if not (0 <= beyond[0] < width and 0 <= beyond[1] < height) or land[beyond]:
            return False
    return True


def _place(site: _Site, onward: int, sideways: int) -> tuple[int, int]:
    """Turn a place in the shape of the delta into a region of the map.

    ``onward`` counts regions out to sea from the mouth of the river,
    ``sideways`` regions to the side of the river.
    """
    onward_x, onward_y = DIRECTIONS[site.direction]
    side_x, side_y = DIRECTIONS[(site.direction + 3) % 4]
    x = site.mouth[0] + onward_x * onward + side_x * sideways
    y = site.mouth[1] + onward_y * onward + side_y * sideways
    return x, y


def _channel(site: _Site) -> list[tuple[int, int]]:
    """Return the way of the river from its old mouth through the delta to the sea."""
    last = site.steps_out + len(site.shape) - 1
    return [_place(site, onward, 0) for onward in range(0, last + 1)]


def _delta_land(site: _Site) -> list[tuple[int, int]]:
    """Return every region of the delta."""
    regions = [_place(site, onward, 0) for onward in range(1, site.steps_out)]
    for row, (left, right) in enumerate(site.shape):
        onward = site.steps_out + row
        regions += [_place(site, onward, sideways) for sideways in range(left, right + 1)]
    return regions


def _build_delta(site: _Site, result: GreatRiver) -> None:
    """Raise the land of the delta out of the sea and lead the river through it."""
    for region in _delta_land(site):
        if result.elevation[region] <= 0.0:
            result.elevation[region] = DELTA_HEIGHT
        result.biome[region] = int(Biome.SWAMP)
        result.delta[region] = True
        # All water in the delta runs on towards the open sea.
        result.downstream[region] = site.direction
    for region in _channel(site):
        result.river[region] = True
        result.downstream[region] = site.direction
        result.flow[region] = result.flow[site.mouth]
