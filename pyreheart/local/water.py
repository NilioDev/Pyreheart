"""The water of a local map: rivers, brooks, pools, fords, banks and reeds.

The world decides where the water goes. Where a river of the world map runs
through a region, it runs through its local map too: it comes in over the
edge where the river of the neighbour leaves, and it goes out over the edge
towards the region it flows on to. The place where it crosses an edge
follows from both regions, so the river of the neighbour leaves at the very
spot where this one comes in.

A region without a river of the world map often has a brook, if enough rain
falls there: it comes in over its highest edge and leaves over its lowest.

Water takes the lowest way across the land, and digs a little valley.
Shallow water can be waded through, slowly. Deep water cannot: a river
that is deep in its middle has fords, where a row of stepping stones leads
across. In a wet hollow water gathers in pools. Along the water lie muddy
banks, and reeds where the water stands still.
"""

import numpy as np
import tcod.path

from pyreheart.local.brief import RegionBrief
from pyreheart.local.height import without_small_pieces
from pyreheart.local.landscape import Landscape
from pyreheart.local.local_map import WATER, Ground
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.water import DIRECTIONS, NO_FLOW
from pyreheart.worldgen.world import World

# A river of the world map with this much flow is one cell wider on each side.
FLOW_PER_WIDTH = 7.0
WIDEST = 3  # cells of water on each side of the middle of a river, at most
# Below this much flow a region without a river has no brook, unless it is a wet hollow.
BROOK_FROM_FLOW = 1.6
# How strongly water seeks the low ground, against how much it wanders.
SEEKS_LOW = 24.0
WANDERS = 16.0
WANDER_SIZE = 7.0  # how many cells across a bend of the water is, about
# The valley the water digs: how deep at the water, and how many cells wide on each side.
VALLEY_DEPTH = {"brook": 0.10, "river": 0.22}
VALLEY_REACH = 6
# Where a river crosses an edge: never closer than this to a corner.
CROSSING_MARGIN = 20
# A deep river has a ford about every this many cells along its course.
FORD_EVERY = 26
FORD_WOBBLE = 5  # how much the way of the stones of a ford wanders
CURRENT_LOOKS = 3  # the way the water flows is taken over this many cells of its course, ahead and behind
# Pools: where the land lies this much lower than the land around it, water stands;
# lower still, it is deep. ``landscape.pools`` tells how deep a hollow must be in each character.
POOL_DEEP_BELOW = 0.035
POOL_AROUND = 9  # how many cells around count as "the land around it"
SMALLEST_POOL = 8  # a pool of fewer cells is left out: it looks like a puddle
# The share of the cells along water that is a muddy bank, and that has reeds by still water.
BANKS = 0.45
REEDS = 0.55


def crossing(world: World, region: tuple[int, int], neighbour: tuple[int, int], size: int) -> int:
    """Where along the shared edge of two regions water crosses it, counted along that edge.

    Both regions get the same answer, so water leaving one comes in at the same spot in the other.
    """
    first, second = sorted((region, neighbour))
    roll = hash01(derive_seed(world.seed, "crossing"), first[0], first[1], second[0], second[1])[0]
    return CROSSING_MARGIN + int(roll * (size - 2 * CROSSING_MARGIN))


def edge_cell(step: tuple[int, int], along: int, size: int) -> tuple[int, int]:
    """The cell on the edge towards the neighbour at ``step``, ``along`` cells along that edge."""
    step_x, step_y = step
    if step_y == -1:
        return along, 0
    if step_y == 1:
        return along, size - 1
    if step_x == 1:
        return size - 1, along
    return 0, along


def lay_water(
    world: World, brief: RegionBrief, landscape: Landscape, height: np.ndarray, ground: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Put the water on the map and dig its valleys into ``height``.

    Returns a grid of where water is, and the current: for every cell the
    step (east, south) the water flows in, [x, y, 2]; (0, 0) where it stands still.
    """
    size = ground.shape[0]
    seed = derive_seed(brief.seed, "water")
    region = (brief.region_x, brief.region_y)
    courses: list[list[tuple[int, int]]] = []
    half = 0
    kind = None
    if brief.river:
        ins, out = _river_ends(world, region, size)
        flow = float(world.flow[region])
        half = int(min(max(round(flow / FLOW_PER_WIDTH), 1), WIDEST))
        kind = "river"
        goal = out if out is not None else _lowest(height)
        starts = ins or [_spring(height, seed)]
        courses = [_course(height, start, goal, seed + number) for number, start in enumerate(starts)]
    elif brief.rainfall > 0 and (float(world.flow[region]) >= BROOK_FROM_FLOW or landscape.pools is not None):
        start, goal = _brook_ends(height, seed)
        courses = [_course(height, start, goal, seed)]
        kind = "brook"

    middle = np.zeros(ground.shape, dtype=bool)
    for course in courses:
        for cell in course:
            middle[cell] = True
    water = _grow(middle, half) if kind == "river" else _brook_width(middle, seed)
    deep = _grow(middle, half - 1) if half >= 2 else np.zeros_like(water)
    if kind is not None:
        _dig(height, water, VALLEY_DEPTH[kind])
    # A brook runs ankle deep; a river is knee deep at its sides and deep in its middle.
    ground[water] = Ground.BROOK if kind == "brook" else Ground.SHALLOWS
    ground[deep] = Ground.DEEP_WATER
    if half >= 2:
        for course in courses:
            _lay_fords(ground, course, half, seed)

    still = _pools(height, landscape) & ~water
    ground[still] = Ground.SHALLOWS
    if landscape.pools is not None:
        ground[still & (_sunk(height) < landscape.pools - POOL_DEEP_BELOW)] = Ground.DEEP_WATER
    all_water = water | still
    _lay_banks(ground, all_water, still, seed)
    current = _current(courses, water & np.isin(ground, list(WATER)))
    return all_water, current


def _current(courses: list[list[tuple[int, int]]], flowing: np.ndarray) -> np.ndarray:
    """Which way the water flows in every cell of ``flowing``: the way of the nearest cell of its course."""
    current = np.zeros(flowing.shape + (2,), dtype=np.int8)
    known = np.zeros(flowing.shape, dtype=bool)
    for course in courses:
        for index, cell in enumerate(course):
            ahead = course[min(index + CURRENT_LOOKS, len(course) - 1)]
            behind = course[max(index - CURRENT_LOOKS, 0)]
            current[cell] = (np.sign(ahead[0] - behind[0]), np.sign(ahead[1] - behind[1]))
            known[cell] = True
    # Spread the way of the middle to the sides, one ring of cells at a time.
    for _ in range(WIDEST + 2):
        for step_x, step_y in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            source = np.roll(known, (step_x, step_y), axis=(0, 1))
            taken = np.roll(current, (step_x, step_y), axis=(0, 1))
            new = flowing & ~known & source
            current[new] = taken[new]
            known |= new
    current[~flowing] = 0
    return current


def _river_ends(world: World, region: tuple[int, int], size: int):
    """Where the river comes in over the edges, and where it goes out (None into a lake or the sea)."""
    x, y = region
    ins = []
    for direction, (step_x, step_y) in enumerate(DIRECTIONS):
        nx, ny = x + step_x, y + step_y
        if not (0 <= nx < world.width and 0 <= ny < world.height) or not world.river[nx, ny]:
            continue
        flows_to = int(world.downstream[nx, ny])
        if flows_to != NO_FLOW and DIRECTIONS[flows_to] == (-step_x, -step_y):
            ins.append(edge_cell((step_x, step_y), crossing(world, region, (nx, ny), size), size))
    out = None
    flows_to = int(world.downstream[x, y])
    if flows_to != NO_FLOW:
        step = DIRECTIONS[flows_to]
        neighbour = (x + step[0], y + step[1])
        out = edge_cell(step, crossing(world, region, neighbour, size), size)
    return ins, out


def _brook_ends(height: np.ndarray, seed: int) -> tuple[tuple[int, int], tuple[int, int]]:
    """A brook comes in over the highest edge and leaves over the lowest."""
    size = height.shape[0]
    edges = {
        (0, -1): height[:, 0].mean(), (0, 1): height[:, -1].mean(),
        (-1, 0): height[0, :].mean(), (1, 0): height[-1, :].mean(),
    }  # fmt: skip
    high = max(edges, key=edges.get)
    low = (-high[0], -high[1])
    along_in = CROSSING_MARGIN + int(hash01(seed, 1)[0] * (size - 2 * CROSSING_MARGIN))
    along_out = CROSSING_MARGIN + int(hash01(seed, 2)[0] * (size - 2 * CROSSING_MARGIN))
    return edge_cell(high, along_in, size), edge_cell(low, along_out, size)


def _lowest(height: np.ndarray) -> tuple[int, int]:
    """The lowest cell away from the edges: where a river that ends in the region gathers."""
    inner = height[16:-16, 16:-16]
    x, y = np.unravel_index(int(inner.argmin()), inner.shape)
    return int(x) + 16, int(y) + 16


def _spring(height: np.ndarray, seed: int) -> tuple[int, int]:
    """Where a river that rises in this region springs: a high spot away from the edges."""
    inner = height[20:-20, 20:-20]
    x, y = np.unravel_index(int(inner.argmax()), inner.shape)
    return int(x) + 20, int(y) + 20


def _course(height: np.ndarray, start: tuple[int, int], goal: tuple[int, int], seed: int) -> list[tuple[int, int]]:
    """The cells of the way the water takes from ``start`` to ``goal``: low and winding.

    The way may go aslant; where it does, the cell beside the corner is water
    too, so the water never runs from one cell to the next only by a corner.
    """
    size_x, size_y = height.shape
    xs, ys = np.meshgrid(np.arange(size_x), np.arange(size_y), indexing="ij")
    low = (height - height.min()) / max(float(np.ptp(height)), 1e-6)
    wander = (fractal_noise(xs / WANDER_SIZE, ys / WANDER_SIZE, derive_seed(seed, "wander"), octaves=3) + 1.0) / 2.0
    cost = (1 + np.round(SEEKS_LOW * low + WANDERS * wander)).astype(np.int32)
    graph = tcod.path.SimpleGraph(cost=cost, cardinal=2, diagonal=3)
    finder = tcod.path.Pathfinder(graph)
    finder.add_root(start)
    way = [tuple(cell) for cell in finder.path_to(goal).tolist()]
    course = way[:1]
    for x, y in way[1:]:
        before_x, before_y = course[-1]
        if x != before_x and y != before_y:
            # Fill the corner on the lower side.
            one, other = (x, before_y), (before_x, y)
            course.append(one if height[one] <= height[other] else other)
        course.append((x, y))
    return course


def _grow(cells: np.ndarray, reach: int) -> np.ndarray:
    """The cells, and every cell within ``reach`` straight steps of them."""
    grown = cells.copy()
    for _ in range(max(reach, 0)):
        before = grown.copy()
        grown[1:, :] |= before[:-1, :]
        grown[:-1, :] |= before[1:, :]
        grown[:, 1:] |= before[:, :-1]
        grown[:, :-1] |= before[:, 1:]
    return grown


def _brook_width(middle: np.ndarray, seed: int) -> np.ndarray:
    """A brook is one cell wide, with wider stretches here and there."""
    xs, ys = np.meshgrid(np.arange(middle.shape[0]), np.arange(middle.shape[1]), indexing="ij")
    wide = fractal_noise(xs / 9.0, ys / 9.0, derive_seed(seed, "wide"), octaves=1) > 0.1
    grown = middle.copy()
    grown[1:, :] |= middle[:-1, :] & wide[1:, :]
    return grown


def _dig(height: np.ndarray, water: np.ndarray, depth: float) -> None:
    """Lower the land along the water: the water lies in a valley, deepest at the water."""
    ring = water.copy()
    height[water] -= depth
    for distance in range(1, VALLEY_REACH + 1):
        grown = _grow(ring, 1)
        new = grown & ~ring
        share = 1.0 - distance / (VALLEY_REACH + 1)
        height[new] -= depth * share * share
        ring = grown


def _lay_fords(ground: np.ndarray, course: list[tuple[int, int]], half: int, seed: int) -> None:
    """Lay stepping stones across a deep river, about every FORD_EVERY cells.

    The stones do not lie in a straight row: each ford finds its own
    wandering way from bank to bank, as stones that lay there by chance.
    """
    size_x, size_y = ground.shape
    first = 10 + int(hash01(seed, 7)[0] * FORD_EVERY)
    reach = half + 2
    for number, index in enumerate(range(first, len(course) - 10, FORD_EVERY)):
        (before_x, before_y), (after_x, after_y) = course[index - 3], course[min(index + 3, len(course) - 1)]
        across = (after_y - before_y, before_x - after_x)  # at a right angle to the flow
        if across == (0, 0):
            continue
        across = (int(np.sign(across[0])), int(np.sign(across[1])))
        x, y = course[index]
        low_x, low_y = max(x - reach, 0), max(y - reach, 0)
        high_x, high_y = min(x + reach + 1, size_x), min(y + reach + 1, size_y)
        window = ground[low_x:high_x, low_y:high_y]
        # The stones go where it is cheap; the dice make every cell a little dearer or cheaper.
        xs, ys = np.meshgrid(np.arange(low_x, high_x), np.arange(low_y, high_y), indexing="ij")
        dice = hash01(derive_seed(seed, "ford", number), xs, ys)
        cost = (1 + np.round(FORD_WOBBLE * dice)).astype(np.int32)
        start = (x - across[0] * reach - low_x, y - across[1] * reach - low_y)
        goal = (x + across[0] * reach - low_x, y + across[1] * reach - low_y)
        if not all(0 <= a < b for a, b in zip(start + goal, window.shape * 2)):
            continue
        graph = tcod.path.SimpleGraph(cost=cost, cardinal=2, diagonal=3)
        finder = tcod.path.Pathfinder(graph)
        finder.add_root(start)
        for cell_x, cell_y in finder.path_to(goal).tolist():
            if window[cell_x, cell_y] in WATER:
                window[cell_x, cell_y] = Ground.STEPPING_STONES


def _sunk(height: np.ndarray) -> np.ndarray:
    """How much lower every cell lies than the land around it (negative in a hollow)."""
    around = POOL_AROUND
    padded = np.pad(height, around, mode="edge")
    total = padded.cumsum(axis=0).cumsum(axis=1)
    total = np.pad(total, ((1, 0), (1, 0)))
    width = 2 * around + 1
    size_x, size_y = height.shape
    box = (
        total[width : width + size_x, width : width + size_y] - total[:size_x, width : width + size_y]
        - total[width : width + size_x, :size_y] + total[:size_x, :size_y]
    ) / (width * width)  # fmt: skip
    return height - box


def _pools(height: np.ndarray, landscape: Landscape) -> np.ndarray:
    """Where water stands in a hollow, for a landscape that has pools."""
    if landscape.pools is None:
        return np.zeros(height.shape, dtype=bool)
    pools = _sunk(height) < landscape.pools
    pools[:2, :] = pools[-2:, :] = pools[:, :2] = pools[:, -2:] = False
    return without_small_pieces(pools, SMALLEST_POOL)


def _lay_banks(ground: np.ndarray, water: np.ndarray, still: np.ndarray, seed: int) -> None:
    """Muddy banks along the water, and reeds where the water stands still."""
    floor = np.isin(ground, [Ground.GRASS, Ground.UNDERGROWTH])
    along = _grow(water, 1) & ~water & floor
    along_still = _grow(still, 1) & ~water & floor
    xs, ys = np.meshgrid(np.arange(ground.shape[0]), np.arange(ground.shape[1]), indexing="ij")
    roll = hash01(derive_seed(seed, "banks"), xs, ys)
    patches = fractal_noise(xs / 4.0, ys / 4.0, derive_seed(seed, "bank patches"), octaves=1)
    bank = along & (roll < BANKS * (1.0 + patches))
    ground[bank] = Ground.BANK
    reeds = along_still & (roll < REEDS)
    reeds |= _grow(reeds, 1) & floor & (hash01(derive_seed(seed, "reeds"), xs, ys) < 0.3) & ~water
    ground[reeds] = Ground.REEDS
