"""The height of a local map: hills, slopes, drops and loose rocks.

The land of a local map rises and falls. Its height is made of two parts:

- the height of the world map, smoothly spread over the region, so the land
  rises towards the higher neighbour and falls towards the lower one;
- hills of its own, as big as a few dozen cells, and how big they are
  depends on the character of the region (see landscape.py).

Both are worked out at the place of a cell in the whole world, not in its own
region. So the hills of two neighbouring regions run on over the border.

Where the land is steep it steps down in an edge: a drop. You cannot walk
over it; you go around. Loose rocks lie on steep slopes, and more of them at
the foot of a drop, where they fell. The rocks are what tell that it is rock.

Only + - * / and a square root are used, as in the world generator, so the
same seed makes the same land on every computer.
"""

import numpy as np

from pyreheart.local.landscape import Landscape
from pyreheart.local.local_map import SOLID, WATER, Ground
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.world import World

# How much the height of the world map counts against the hills of the region.
WORLD_TILT = 3.0
# The hills: three layers of noise, wide, middle and ridges, with their sizes in cells.
WIDE, MIDDLE, RIDGES = 40.0, 16.0, 26.0
WIDE_PART, MIDDLE_PART, RIDGE_PART = 0.30, 0.14, 0.22
# The land is cut in this many levels per unit of height; a drop runs along the edge of a level.
LEVELS = 7.0
# A drop shorter than this many cells is left out: a short one looks like a hole, not an edge.
SHORTEST_DROP = 5
# A gap of at most this many cells in the edge of a level, between two pieces of a drop, is closed.
LONGEST_GAP = 3
# From how steep a slope loose rocks lie on it.
ROCKS_FROM = 0.022
# How many times as many rocks lie within two cells of a drop.
ROCKS_AT_THE_FOOT = 2.5
# Rocks lie in groups of about this many cells across.
ROCK_GROUPS = 7.0


def lay_height(world: World, region_x: int, region_y: int, size: int, landscape: Landscape) -> np.ndarray:
    """Return the height of every cell of the region, [x, y]."""
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    world_x = region_x * size + xs
    world_y = region_y * size + ys
    seed = derive_seed(world.seed, "local height")
    wide = fractal_noise(world_x / WIDE, world_y / WIDE, derive_seed(seed, "wide"), octaves=3)
    middle = fractal_noise(world_x / MIDDLE, world_y / MIDDLE, derive_seed(seed, "middle"), octaves=2)
    ridges = 1.0 - np.abs(fractal_noise(world_x / RIDGES, world_y / RIDGES, derive_seed(seed, "ridges"), octaves=3))
    hills = WIDE_PART * wide + MIDDLE_PART * middle + RIDGE_PART * (ridges - 0.5)
    spread = _world_height(world, (world_x + 0.5) / size - 0.5, (world_y + 0.5) / size - 0.5)
    return (WORLD_TILT * spread + landscape.relief * hills).astype(np.float32)


def _world_height(world: World, x: np.ndarray, y: np.ndarray) -> np.ndarray:
    """The height of the world map between the middles of the regions, blended smoothly."""
    land = np.maximum(world.elevation, 0.0)
    x = np.clip(x, 0.0, world.width - 1.0)
    y = np.clip(y, 0.0, world.height - 1.0)
    x0 = np.minimum(np.floor(x).astype(int), world.width - 2)
    y0 = np.minimum(np.floor(y).astype(int), world.height - 2)
    fx, fy = x - x0, y - y0
    top = land[x0, y0] * (1.0 - fx) + land[x0 + 1, y0] * fx
    bottom = land[x0, y0 + 1] * (1.0 - fx) + land[x0 + 1, y0 + 1] * fx
    return top * (1.0 - fy) + bottom * fy


def slopes(height: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """How fast the land rises towards the east and towards the south, per cell."""
    east = np.zeros_like(height)
    south = np.zeros_like(height)
    east[1:-1, :] = (height[2:, :] - height[:-2, :]) / 2.0
    south[:, 1:-1] = (height[:, 2:] - height[:, :-2]) / 2.0
    east[0, :], east[-1, :] = height[1, :] - height[0, :], height[-1, :] - height[-2, :]
    south[:, 0], south[:, -1] = height[:, 1] - height[:, 0], height[:, -1] - height[:, -2]
    return east, south


def steepness(height: np.ndarray) -> np.ndarray:
    east, south = slopes(height)
    return np.sqrt(east * east + south * south)


def drops(height: np.ndarray, landscape: Landscape) -> np.ndarray:
    """True for every cell at the edge of a drop: on the high side, where the land is steep.

    The land is cut in levels; a drop lies where a cell is on a higher level
    than a neighbour. So a drop is one cell wide and follows the slope.
    """
    if landscape.drops_from is None:
        return np.zeros(height.shape, dtype=bool)
    higher = level_edges(height)
    drop = without_small_pieces(higher & (steepness(height) > landscape.drops_from), SHORTEST_DROP)
    return _without_gaps(drop, higher & ~drop)


def levels(height: np.ndarray) -> np.ndarray:
    """The level of every cell: the land cut in steps, LEVELS of them per unit of height."""
    return np.floor(height * LEVELS)


def level_edges(height: np.ndarray) -> np.ndarray:
    """True for every cell on a higher level than one of its four neighbours."""
    level = levels(height)
    higher = np.zeros(height.shape, dtype=bool)
    higher[1:, :] |= level[1:, :] > level[:-1, :]
    higher[:-1, :] |= level[:-1, :] > level[1:, :]
    higher[:, 1:] |= level[:, 1:] > level[:, :-1]
    higher[:, :-1] |= level[:, :-1] > level[:, 1:]
    return higher


_AROUND = [(dx, dy) for dx in (-1, 0, 1) for dy in (-1, 0, 1) if dx or dy]


def _without_gaps(drop: np.ndarray, gap: np.ndarray) -> np.ndarray:
    """Close the gaps in a drop, so its edge runs on as one line.

    ``gap`` holds the cells on the edge of a level that are not quite steep
    enough to be a drop. The steepness changes a little from cell to cell, so a
    long edge could lose a cell here and there and fall apart in loose pieces.

    A stretch of ``gap`` of at most LONGEST_GAP cells between two different
    pieces of the drop becomes drop. A real end, where the slope gets gentle
    and the drop stops, is kept: there is no piece on the other side.
    """
    if not drop.any():
        return drop
    width, size = drop.shape
    # Number the pieces of the drop.
    piece_of = np.full(drop.shape, -1, dtype=np.int32)
    for number, (start_x, start_y) in enumerate(np.argwhere(drop).tolist()):
        if piece_of[start_x, start_y] >= 0:
            continue
        piece_of[start_x, start_y] = number
        todo = [(start_x, start_y)]
        for x, y in todo:
            for dx, dy in _AROUND:
                nx, ny = x + dx, y + dy
                if 0 <= nx < width and 0 <= ny < size and drop[nx, ny] and piece_of[nx, ny] < 0:
                    piece_of[nx, ny] = number
                    todo.append((nx, ny))

    def pieces_next_to(x: int, y: int) -> set[int]:
        around = piece_of[max(x - 1, 0) : x + 2, max(y - 1, 0) : y + 2]
        return set(around[around >= 0].tolist())

    closed = drop.copy()
    for start_x, start_y in np.argwhere(gap).tolist():
        start = (start_x, start_y)
        first = pieces_next_to(*start)
        if not first:
            continue
        # Walk along the edge of the level, at most LONGEST_GAP cells, to another piece of the drop.
        came_from = {start: None}
        front = [start]
        for _ in range(LONGEST_GAP):
            following = []
            for x, y in front:
                for dx, dy in _AROUND:
                    cell = (x + dx, y + dy)
                    if cell in came_from or not (0 <= cell[0] < width and 0 <= cell[1] < size) or not gap[cell]:
                        continue
                    came_from[cell] = (x, y)
                    following.append(cell)
            reached = next((cell for cell in [start] + following if pieces_next_to(*cell) - first), None)
            if reached is not None:
                while reached is not None:
                    closed[reached] = True
                    reached = came_from[reached]
                break
            front = following
    return closed


def above_around(height: np.ndarray, around: int) -> np.ndarray:
    """How much higher every cell lies than the mean of the land within ``around`` cells (negative in a hollow)."""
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


def without_small_pieces(cells: np.ndarray, shortest: int) -> np.ndarray:
    """Leave out every piece of touching True cells that has fewer than ``shortest`` cells."""
    kept = cells.copy()
    unvisited = cells.copy()
    width, height = cells.shape
    for start in np.argwhere(cells).tolist():
        if not unvisited[start[0], start[1]]:
            continue
        piece = [tuple(start)]
        unvisited[start[0], start[1]] = False
        for x, y in piece:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < width and 0 <= ny < height and unvisited[nx, ny]:
                        unvisited[nx, ny] = False
                        piece.append((nx, ny))
        if len(piece) < shortest:
            for x, y in piece:
                kept[x, y] = False
    return kept


def lay_drops_and_rocks(ground: np.ndarray, height: np.ndarray, landscape: Landscape, seed: int) -> None:
    """Put the drops and the loose rocks on the open forest floor."""
    floor = np.isin(ground, [Ground.GRASS, Ground.UNDERGROWTH])
    edge = drops(height, landscape) & floor
    ground[edge] = Ground.DROP
    size_x, size_y = ground.shape
    xs, ys = np.meshgrid(np.arange(size_x), np.arange(size_y), indexing="ij")
    rock_seed = derive_seed(seed, "rocks")
    groups = fractal_noise(xs / ROCK_GROUPS, ys / ROCK_GROUPS, derive_seed(rock_seed, "groups"), octaves=2)
    chance = landscape.rocks * (0.4 + 0.9 * np.maximum(groups, 0.0))
    chance = np.where(_near(edge, 2), chance * ROCKS_AT_THE_FOOT, chance)
    steep = steepness(height) > ROCKS_FROM
    rock = steep & floor & ~edge & (hash01(rock_seed, xs, ys) < chance)
    ground[rock] = Ground.BOULDER


def _near(cells: np.ndarray, reach: int) -> np.ndarray:
    """True for every cell within ``reach`` steps of a True cell (a square around it)."""
    near = cells.copy()
    for _ in range(reach):
        grown = near.copy()
        grown[1:, :] |= near[:-1, :]
        grown[:-1, :] |= near[1:, :]
        grown[:, 1:] |= near[:, :-1]
        grown[:, :-1] |= near[:, 1:]
        near = grown
    return near


def open_the_way(ground: np.ndarray, start: tuple[int, int]) -> None:
    """Make every open cell reachable from ``start``, by breaking through drops, rocks and deep water.

    Where a pocket of ground is closed in, the shortest way to it through
    drops, rocks and deep water is opened: a drop or a rock becomes forest
    floor, a way down; deep water gets stepping stones, a ford.
    """
    walkable = ~np.isin(ground, _SOLID_NUMBERS)
    breakable = np.isin(ground, [Ground.DROP, Ground.BOULDER, Ground.DEEP_WATER, Ground.PINNACLE, Ground.PLANK_ROOT])
    while True:
        reached = _flood(walkable, start, ground == Ground.DROP)
        closed_in = walkable & ~reached
        if not closed_in.any():
            return
        path = _shortest_way(reached, walkable | breakable, closed_in, ground == Ground.DROP)
        if not path:
            # Nothing to break through: the pocket is closed in by trees or walls. Fill it.
            wet = np.isin(ground, [*WATER, Ground.STEPPING_STONES])
            ground[closed_in & wet] = Ground.DEEP_WATER
            ground[closed_in & ~wet] = Ground.BOULDER
            walkable = ~np.isin(ground, _SOLID_NUMBERS)
            breakable &= ~closed_in
            continue
        for x, y in path:
            if breakable[x, y]:
                ground[x, y] = Ground.STEPPING_STONES if ground[x, y] == Ground.DEEP_WATER else Ground.UNDERGROWTH
                breakable[x, y] = False
                walkable[x, y] = True


def _flood(walkable: np.ndarray, start: tuple[int, int], drop: np.ndarray | None = None) -> np.ndarray:
    """Every cell that can be walked to from ``start``, in steps to all eight neighbours.

    With ``drop``, never aslant between two cells of a drop that touch by a corner.
    """
    reached = np.zeros(walkable.shape, dtype=bool)
    reached[start] = True
    while True:
        grown = (_step_out(reached) if drop is None else _step_out_around_drops(reached, drop)) & walkable
        if (grown == reached).all():
            return reached
        reached = grown


def _step_out(cells: np.ndarray) -> np.ndarray:
    """The cells, and every cell one step (of eight ways) from them."""
    out = cells.copy()
    out[1:, :] |= cells[:-1, :]
    out[:-1, :] |= cells[1:, :]
    rows = out.copy()
    out[:, 1:] |= rows[:, :-1]
    out[:, :-1] |= rows[:, 1:]
    return out


def squeezed_into_cells(drop: np.ndarray, step_x: int, step_y: int) -> np.ndarray:
    """See local_map.squeezed_into: where an aslant step lands between two cells of a drop."""
    from pyreheart.local.local_map import squeezed_into

    return squeezed_into(np.where(drop, Ground.DROP, Ground.GRASS), step_x, step_y)


def _step_out_around_drops(cells: np.ndarray, drop: np.ndarray) -> np.ndarray:
    """The cells, and every cell one step from them, but no aslant step between two cells of a drop."""
    out = cells.copy()
    out[1:, :] |= cells[:-1, :]
    out[:-1, :] |= cells[1:, :]
    out[:, 1:] |= cells[:, :-1]
    out[:, :-1] |= cells[:, 1:]
    for step_x in (1, -1):
        for step_y in (1, -1):
            moved = np.zeros_like(cells)
            xs_to = slice(1, None) if step_x > 0 else slice(None, -1)
            xs_from = slice(None, -1) if step_x > 0 else slice(1, None)
            ys_to = slice(1, None) if step_y > 0 else slice(None, -1)
            ys_from = slice(None, -1) if step_y > 0 else slice(1, None)
            moved[xs_to, ys_to] = cells[xs_from, ys_from]
            out |= moved & ~squeezed_into_cells(drop, step_x, step_y)
    return out


def _shortest_way(
    reached: np.ndarray, passable: np.ndarray, goal: np.ndarray, drop: np.ndarray
) -> list[tuple[int, int]]:
    """The cells of the shortest way from the reached cells to a goal cell, through passable cells.

    Never aslant between two cells of a drop: the way breaks through one of them instead.
    """
    distance = np.full(reached.shape, -1, dtype=np.int32)
    distance[reached] = 0
    front = reached.copy()
    step = 0
    while True:
        step += 1
        grown = _step_out_around_drops(front, drop) & passable & (distance < 0)
        if not grown.any():
            return []
        distance[grown] = step
        hits = grown & goal
        if hits.any():
            x, y = (int(value) for value in np.argwhere(hits)[0])
            break
        front = grown
    path = [(x, y)]
    width, height = reached.shape
    while distance[x, y] > 1:
        before = distance[x, y] - 1
        x, y = next(
            (x + dx, y + dy)
            for dx in (-1, 0, 1) for dy in (-1, 0, 1)
            if 0 <= x + dx < width and 0 <= y + dy < height and distance[x + dx, y + dy] == before
            and not (dx and dy and drop[x + dx, y] and drop[x, y + dy])
        )
        path.append((x, y))
    return path


_SOLID_NUMBERS = [int(ground) for ground in SOLID]
