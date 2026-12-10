"""Makes the local map of a forest region.

A forest region becomes, step by step:

1. The forest: trees everywhere, thicker in some places than in others,
   broad-leaved trees mixed with patches of pines.
2. Clearings: a few open patches of grass. The player arrives in the one
   closest to the middle.
3. A brook that runs through the region from the north edge to the south edge.
4. A small ruin in a clearing of its own: broken walls, pillars and rubble.
5. Trails: narrow paths from the arrival clearing to the ruin and to every
   edge, so that the player can always reach them.

Everything follows from the seed of the world and the place of the region,
so the same region always looks the same, on every computer.

For the combat trial only forests can be entered. The other landscapes get
their own local maps later.
"""

import numpy as np

from pyreheart.local.local_map import LOCAL_SIZE, SOLID, Ground, LocalMap
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.world import World

ENTERABLE_BIOMES = frozenset({Biome.FOREST, Biome.DEEP_FOREST})

# How much of the forest is trees, before the noise makes it thicker or thinner.
TREE_SHARE = {Biome.FOREST: 0.34, Biome.DEEP_FOREST: 0.50}
CLEARINGS = {Biome.FOREST: 5, Biome.DEEP_FOREST: 4}
ARRIVAL_CLEARING_RADIUS = 9
RUIN_WIDTH, RUIN_HEIGHT = 15, 11
# The ruin keeps at least this many cells between itself and the brook.
RUIN_BROOK_DISTANCE = 16
# A wall piece of the ruin is still standing at this share; the rest is rubble.
WALL_STANDING = 0.72


def can_be_entered(world: World, x: int, y: int) -> bool:
    """True when the region (x, y) has a local map the player can walk into."""
    return Biome(int(world.biome[x, y])) in ENTERABLE_BIOMES


def generate_forest(world: World, region_x: int, region_y: int) -> LocalMap:
    """Make the local map of the forest region (region_x, region_y)."""
    biome = Biome(int(world.biome[region_x, region_y]))
    seed = derive_seed(world.seed, "local", region_y * world.width + region_x)
    size = LOCAL_SIZE
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")

    ground = _forest(xs, ys, seed, TREE_SHARE.get(biome, TREE_SHARE[Biome.FOREST]))
    brook_x = _brook_course(seed, size)

    centre = size // 2
    arrival_centre = (
        centre + int(hash01(seed, 1)[0] * 16) - 8,
        centre + int(hash01(seed, 2)[0] * 16) - 8,
    )
    _clear(ground, xs, ys, arrival_centre, ARRIVAL_CLEARING_RADIUS, seed)
    for number in range(CLEARINGS.get(biome, CLEARINGS[Biome.FOREST]) - 1):
        spot = (
            16 + int(hash01(seed, 10, number)[0] * (size - 32)),
            16 + int(hash01(seed, 11, number)[0] * (size - 32)),
        )
        radius = 5 + int(hash01(seed, 12, number)[0] * 5)
        _clear(ground, xs, ys, spot, radius, seed + number + 1)

    for y in range(size):
        for x in _brook_cells(brook_x, y, seed):
            ground[x, y] = Ground.BROOK

    ruin = _place_ruin(seed, size, brook_x, arrival_centre)
    ruin_x, ruin_y, _, _ = ruin
    ruin_centre = (ruin_x + RUIN_WIDTH // 2, ruin_y + RUIN_HEIGHT // 2)
    _clear(ground, xs, ys, ruin_centre, RUIN_WIDTH // 2 + 4, seed + 99)
    _build_ruin(ground, ruin, seed)

    # Trails from the arrival clearing to the ruin's doors and to every edge.
    targets = [
        (ruin_centre[0], ruin_y - 2),
        (ruin_centre[0], ruin_y + RUIN_HEIGHT + 1),
        (centre, 0),
        (centre, size - 1),
        (0, centre),
        (size - 1, centre),
    ]
    for number, target in enumerate(targets):
        _trail(ground, arrival_centre, target, seed + 1000 + number)

    variety = hash01(derive_seed(seed, "variety"), xs, ys)
    arrival = _nearest_open(ground, arrival_centre)
    return LocalMap(region_x, region_y, seed, int(biome), ground, variety, arrival, ruin)


def _forest(xs: np.ndarray, ys: np.ndarray, seed: int, tree_share: float) -> np.ndarray:
    """Trees on a forest floor, thicker where the noise is high."""
    thickness = fractal_noise(xs / 22.0, ys / 22.0, derive_seed(seed, "thickness"), octaves=3)
    chance = np.clip(tree_share * (1.0 + 0.9 * thickness), 0.04, 0.85)
    tree = hash01(derive_seed(seed, "trees"), xs, ys) < chance
    # Pines grow together in patches, not one here and one there.
    pines = fractal_noise(xs / 30.0, ys / 30.0, derive_seed(seed, "pines"), octaves=2) > 0.18
    # Where the forest is thin, the floor is grass instead of undergrowth.
    grassy = thickness < -0.35
    ground = np.where(grassy, Ground.GRASS, Ground.UNDERGROWTH).astype(np.uint8)
    ground[tree & ~pines] = Ground.TREE
    ground[tree & pines] = Ground.PINE
    return ground


def _clear(
    ground: np.ndarray,
    xs: np.ndarray,
    ys: np.ndarray,
    spot: tuple[int, int],
    radius: int,
    seed: int,
) -> None:
    """Open a clearing of grass around ``spot``, with a ragged edge."""
    distance = np.hypot(xs - spot[0], ys - spot[1])
    edge = radius * (1.0 + 0.3 * fractal_noise(xs / 6.0, ys / 6.0, derive_seed(seed, "edge"), 2))
    inside = distance < edge
    # Water stays water: a clearing only takes away trees and undergrowth.
    land = np.isin(ground, [Ground.TREE, Ground.PINE, Ground.UNDERGROWTH])
    ground[inside & land] = Ground.GRASS


def _brook_course(seed: int, size: int) -> np.ndarray:
    """Return, for every row, the column where the brook runs.

    It winds gently from the north edge to the south edge.
    """
    start = 20 + hash01(seed, 20)[0] * (size - 40)
    rows = np.arange(size)
    wander = fractal_noise(rows / 34.0, np.full(size, 0.5), derive_seed(seed, "brook"), octaves=3)
    return np.clip(np.round(start + 22.0 * wander), 2, size - 3).astype(int)


def _brook_cells(brook_x: np.ndarray, y: int, seed: int) -> range:
    """The columns of water in one row: the brook is one or two cells wide.

    Where the course jumps sideways from one row to the next, the water
    fills the cells in between, so the brook never breaks into pieces.
    """
    here = int(brook_x[y])
    before = int(brook_x[y - 1]) if y > 0 else here
    low, high = min(here, before), max(here, before)
    wide = hash01(seed, 21, y // 6)[0] < 0.5  # wider and narrower stretches
    return range(low, high + (2 if wide else 1))


def _place_ruin(
    seed: int, size: int, brook_x: np.ndarray, arrival: tuple[int, int]
) -> tuple[int, int, int, int]:
    """Pick the place of the ruin: away from the brook and the arrival clearing."""
    best, best_score = None, -1.0
    for attempt in range(40):
        x = 8 + int(hash01(seed, 30, attempt)[0] * (size - RUIN_WIDTH - 16))
        y = 8 + int(hash01(seed, 31, attempt)[0] * (size - RUIN_HEIGHT - 16))
        rows = brook_x[y : y + RUIN_HEIGHT]
        from_brook = float(min(np.min(np.abs(rows - x)), np.min(np.abs(rows - (x + RUIN_WIDTH)))))
        if np.any((rows >= x) & (rows <= x + RUIN_WIDTH)):
            from_brook = 0.0  # the brook would run through the ruin
        centre = (x + RUIN_WIDTH / 2, y + RUIN_HEIGHT / 2)
        from_arrival = float(np.hypot(centre[0] - arrival[0], centre[1] - arrival[1]))
        if from_brook >= RUIN_BROOK_DISTANCE and 26 <= from_arrival <= 52:
            return (x, y, RUIN_WIDTH, RUIN_HEIGHT)
        score = min(from_brook, RUIN_BROOK_DISTANCE) + min(from_arrival, 26) / 2
        if score > best_score:
            best, best_score = (x, y, RUIN_WIDTH, RUIN_HEIGHT), score
    return best


def _build_ruin(ground: np.ndarray, ruin: tuple[int, int, int, int], seed: int) -> None:
    """Lay the ruin: a stone floor, broken walls with two doors, and two rows of pillars."""
    x0, y0, width, height = ruin
    x1, y1 = x0 + width - 1, y0 + height - 1
    door_x = x0 + width // 2
    for x in range(x0, x1 + 1):
        for y in range(y0, y1 + 1):
            on_wall = x in (x0, x1) or y in (y0, y1)
            if not on_wall:
                broken = hash01(seed, 40, x, y)[0] < 0.06
                ground[x, y] = Ground.RUBBLE if broken else Ground.FLAGSTONE
            elif x in (door_x - 1, door_x, door_x + 1) and y in (y0, y1):
                ground[x, y] = Ground.FLAGSTONE  # the doors, north and south
            elif hash01(seed, 41, x, y)[0] < WALL_STANDING:
                ground[x, y] = Ground.WALL
            else:
                ground[x, y] = Ground.RUBBLE
    for row in (y0 + 3, y1 - 3):
        for column in (x0 + 4, door_x, x1 - 4):
            ground[column, row] = Ground.PILLAR


def _trail(ground: np.ndarray, start: tuple[int, int], target: tuple[int, int], seed: int) -> None:
    """Clear a narrow, winding path through the trees from ``start`` to ``target``.

    Mostly the path heads straight for its goal; now and then it wanders a
    step to the side, so it looks like a deer trail and not a ruler line.
    Only trees are taken away: water and the ruin stay as they are.
    """
    size = ground.shape[0]
    x, y = start
    for step in range(size * 4):
        if ground[x, y] in (Ground.TREE, Ground.PINE):
            ground[x, y] = Ground.UNDERGROWTH
        if (x, y) == target:
            return
        dx, dy = target[0] - x, target[1] - y
        roll = hash01(seed, step)[0]
        if roll < 0.2:  # a step to the side
            if abs(dx) >= abs(dy):
                y += 1 if roll < 0.1 else -1
            else:
                x += 1 if roll < 0.1 else -1
        elif abs(dx) >= abs(dy):
            x += 1 if dx > 0 else -1
        else:
            y += 1 if dy > 0 else -1
        x, y = min(max(x, 0), size - 1), min(max(y, 0), size - 1)


def _nearest_open(ground: np.ndarray, spot: tuple[int, int]) -> tuple[int, int]:
    """The open cell of grass or undergrowth closest to ``spot``."""
    good = np.isin(ground, [Ground.GRASS, Ground.UNDERGROWTH])
    xs, ys = np.nonzero(good)
    distance = (xs - spot[0]) ** 2 + (ys - spot[1]) ** 2
    nearest = int(distance.argmin())
    return int(xs[nearest]), int(ys[nearest])


def reachable_from(ground: np.ndarray, start: tuple[int, int]) -> np.ndarray:
    """Return a grid that is True for every cell that can be walked to from ``start``.

    Steps go to all eight neighbours, as the player walks.
    """
    solid = np.isin(ground, [int(kind) for kind in SOLID])
    width, height = ground.shape
    seen = np.zeros_like(solid)
    seen[start] = True
    frontier = [start]
    while frontier:
        next_frontier = []
        for x, y in frontier:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    nx, ny = x + dx, y + dy
                    if 0 <= nx < width and 0 <= ny < height and not seen[nx, ny] and not solid[nx, ny]:
                        seen[nx, ny] = True
                        next_frontier.append((nx, ny))
        frontier = next_frontier
    return seen
