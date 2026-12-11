"""Makes the local map of a forest region.

A forest region becomes, step by step:

1. The forest floor: undergrowth, and grass where the forest is thin.
2. Clearings: a few open patches of grass. The player arrives in the one
   closest to the middle.
3. A brook that runs through the region from the north edge to the south edge.
4. A small ruin in a clearing of its own: broken walls, pillars and rubble.
5. A camp in a clearing of its own: a campfire with two logs to sit on.
   It lies out of sight of the place where the player arrives.
6. The trees. Each one is a trunk with a crown around it (see trees.py).
   They stand a few cells apart, so there is always a way between the
   trunks. Oaks, beeches and birches grow together, and so do pines and
   spruces.
7. Fallen trees and bushes.

Everything follows from the seed of the world and the place of the region,
so the same region always looks the same, on every computer.

For the combat trial only forests can be entered. The other landscapes get
their own local maps later.
"""

import numpy as np

from pyreheart.local.local_map import LOCAL_SIZE, SOLID, Ground, LocalMap
from pyreheart.local.trees import CROWNS, Tree, TreeKind
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.world import World

ENTERABLE_BIOMES = frozenset({Biome.FOREST, Biome.DEEP_FOREST})

# Trees stand on a loose grid: one tree in most squares of this many cells,
# each a little off centre. A smaller square is a thicker forest.
TREE_SPACING = {Biome.FOREST: 5, Biome.DEEP_FOREST: 4}
TREE_SHARE = 0.78  # the share of squares that has a tree, before the forest gets thicker or thinner
# Which trees grow among the broad-leaved trees and among the needle trees,
# with how often each is picked.
BROADLEAVED = {
    Biome.FOREST: ((TreeKind.OAK, 45), (TreeKind.OLD_OAK, 25), (TreeKind.BIRCH, 22), (TreeKind.BEECH, 8)),
    Biome.DEEP_FOREST: ((TreeKind.OAK, 30), (TreeKind.OLD_OAK, 36), (TreeKind.BIRCH, 14), (TreeKind.BEECH, 20)),
}
NEEDLE_TREES = ((TreeKind.PINE, 50), (TreeKind.SPRUCE, 22), (TreeKind.TALL_SPRUCE, 28))
CLEARINGS = {Biome.FOREST: 5, Biome.DEEP_FOREST: 4}
ARRIVAL_CLEARING_RADIUS = 9
RUIN_WIDTH, RUIN_HEIGHT = 15, 11
# The ruin keeps at least this many cells between itself and the brook.
RUIN_BROOK_DISTANCE = 16
# A wall piece of the ruin is still standing at this share; the rest is rubble.
WALL_STANDING = 0.72
CAMP_RADIUS = 6  # how wide the clearing around the campfire is
# No trunk stands closer to the campfire than this. The widest crown reaches three cells
# from its trunk: so no crown hangs over the fire, or over those who stand around it.
CAMP_NO_TRUNK_WITHIN = 6
# The camp lies this far from where the player arrives: at least, at most.
# Whoever lives there does not see the player come.
CAMP_FROM_ARRIVAL = (30, 46)
CAMP_BROOK_DISTANCE = 10
CAMP_RUIN_DISTANCE = 22  # from the middle of the ruin
# The two logs to sit on, as steps from the campfire: one to the west, one to the east.
CAMP_SEATS = ((-2, -1), (-2, 0), (2, 0), (2, 1))
FALLEN_TREES = 12  # how many are tried; some find no room
BUSH_SHARE = 0.012  # the share of the forest floor that has a bush


def can_be_entered(world: World, x: int, y: int) -> bool:
    """True when the region (x, y) has a local map the player can walk into."""
    return Biome(int(world.biome[x, y])) in ENTERABLE_BIOMES


def generate_forest(world: World, region_x: int, region_y: int) -> LocalMap:
    """Make the local map of the forest region (region_x, region_y)."""
    biome = Biome(int(world.biome[region_x, region_y]))
    if biome not in ENTERABLE_BIOMES:
        biome = Biome.FOREST
    seed = derive_seed(world.seed, "local", region_y * world.width + region_x)
    size = LOCAL_SIZE
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")

    # How thick the forest is in every cell: from about -1 (thin) to 1 (thick).
    thickness = fractal_noise(xs / 22.0, ys / 22.0, derive_seed(seed, "thickness"), octaves=3)
    ground = np.where(thickness < -0.3, Ground.GRASS, Ground.UNDERGROWTH).astype(np.uint8)
    # No tree, bush or fallen tree stands where this is True.
    keep_open = np.zeros((size, size), dtype=bool)

    centre = size // 2
    arrival_centre = (
        centre + int(hash01(seed, 1)[0] * 16) - 8,
        centre + int(hash01(seed, 2)[0] * 16) - 8,
    )
    _clear(ground, keep_open, xs, ys, arrival_centre, ARRIVAL_CLEARING_RADIUS, seed)
    for number in range(CLEARINGS[biome] - 1):
        spot = (
            16 + int(hash01(seed, 10, number)[0] * (size - 32)),
            16 + int(hash01(seed, 11, number)[0] * (size - 32)),
        )
        radius = 5 + int(hash01(seed, 12, number)[0] * 5)
        _clear(ground, keep_open, xs, ys, spot, radius, seed + number + 1)

    brook_x = _brook_course(seed, size)
    for y in range(size):
        for x in _brook_cells(brook_x, y, seed):
            ground[x, y] = Ground.BROOK

    ruin = _place_ruin(seed, size, brook_x, arrival_centre)
    ruin_x, ruin_y, _, _ = ruin
    ruin_centre = (ruin_x + RUIN_WIDTH // 2, ruin_y + RUIN_HEIGHT // 2)
    _clear(ground, keep_open, xs, ys, ruin_centre, RUIN_WIDTH // 2 + 4, seed + 99)
    _build_ruin(ground, ruin, seed)
    keep_open[ruin_x - 2 : ruin_x + RUIN_WIDTH + 2, ruin_y - 2 : ruin_y + RUIN_HEIGHT + 2] = True

    camp = _place_camp(seed, size, brook_x, arrival_centre, ruin_centre)
    _clear(ground, keep_open, xs, ys, camp, CAMP_RADIUS, seed + 199)
    keep_open[np.maximum(np.abs(xs - camp[0]), np.abs(ys - camp[1])) <= CAMP_NO_TRUNK_WITHIN] = True
    _build_camp(ground, camp)

    trees = _plant_trees(ground, keep_open, thickness, biome, seed)
    _fell_trees(ground, keep_open, seed)
    _grow_bushes(ground, keep_open, xs, ys, seed)

    variety = hash01(derive_seed(seed, "variety"), xs, ys)
    arrival = _nearest_open(ground, arrival_centre)
    return LocalMap(
        region_x, region_y, seed, int(biome), ground, variety, arrival, ruin,
        trees, _canopy(trees, size), camp=camp,
    )  # fmt: skip


def _plant_trees(
    ground: np.ndarray, keep_open: np.ndarray, thickness: np.ndarray, biome: Biome, seed: int
) -> list[Tree]:
    """Plant the trees and return them, small ones first.

    The map is divided in squares. Most squares get one tree, somewhere in
    the square: that keeps the trunks apart without putting them in rows.
    Where the forest is thick more squares have a tree, where it is thin fewer.
    """
    size = ground.shape[0]
    spacing = TREE_SPACING[biome]
    tree_seed = derive_seed(seed, "trees")
    kind_seed = derive_seed(seed, "kinds")
    trees: list[Tree] = []
    for square_x in range(size // spacing + 1):
        for square_y in range(size // spacing + 1):
            x = square_x * spacing + int(hash01(tree_seed, 1, square_x, square_y)[0] * spacing)
            y = square_y * spacing + int(hash01(tree_seed, 2, square_x, square_y)[0] * spacing)
            if not (0 <= x < size and 0 <= y < size) or keep_open[x, y]:
                continue
            if ground[x, y] not in (Ground.GRASS, Ground.UNDERGROWTH):
                continue
            chance = TREE_SHARE * (1.0 + 0.45 * float(thickness[x, y]))
            if hash01(tree_seed, 3, square_x, square_y)[0] > chance:
                continue
            # Two trunks never touch, so there is always a way between them.
            nearby = ground[max(x - 1, 0) : x + 2, max(y - 1, 0) : y + 2]
            if (nearby == Ground.TRUNK).any():
                continue
            # Needle trees grow together in patches, not one here and one there.
            needles = fractal_noise(x / 30.0, y / 30.0, kind_seed, octaves=2) > 0.18
            kind = _pick(NEEDLE_TREES if needles else BROADLEAVED[biome], hash01(kind_seed, 1, x, y)[0])
            crown = int(hash01(kind_seed, 2, x, y)[0] * len(CROWNS[kind]))
            trees.append(Tree(x, y, kind, crown))
            ground[x, y] = Ground.TRUNK
    return sorted(trees, key=lambda tree: tree.reach)  # the sort keeps equal trees in order


def _pick(choices: tuple, roll: float) -> TreeKind:
    """Pick one of ``choices``, a row of (kind, how often), with a roll from 0.0 to 1.0."""
    roll *= sum(weight for _, weight in choices)
    for kind, weight in choices:
        if roll < weight:
            return kind
        roll -= weight
    return choices[-1][0]


def _canopy(trees: list[Tree], size: int) -> np.ndarray:
    """Return which tree's crown hangs over every cell (see ``LocalMap.canopy``)."""
    canopy = np.full((size, size), -1, dtype=np.int16)
    for number, tree in enumerate(trees):
        for x, y, _ in tree.crown_cells():
            if 0 <= x < size and 0 <= y < size:
                canopy[x, y] = number
    return canopy


def _fell_trees(ground: np.ndarray, keep_open: np.ndarray, seed: int) -> None:
    """Lay a few fallen trees on the forest floor: something to walk around, or to hide behind."""
    size = ground.shape[0]
    log_seed = derive_seed(seed, "fallen")
    for number in range(FALLEN_TREES):
        x = 4 + int(hash01(log_seed, 1, number)[0] * (size - 12))
        y = 4 + int(hash01(log_seed, 2, number)[0] * (size - 12))
        length = 3 + int(hash01(log_seed, 3, number)[0] * 3)
        east_west = hash01(log_seed, 4, number)[0] < 0.5
        cells = [(x + step, y) if east_west else (x, y + step) for step in range(length)]
        # It needs room: free forest floor under it and around it.
        around = ground[x - 1 : cells[-1][0] + 2, y - 1 : cells[-1][1] + 2]
        if not np.isin(around, [Ground.GRASS, Ground.UNDERGROWTH]).all():
            continue
        if any(keep_open[cell] for cell in cells):
            continue
        for cell in cells:
            ground[cell] = Ground.LOG


def _grow_bushes(
    ground: np.ndarray, keep_open: np.ndarray, xs: np.ndarray, ys: np.ndarray, seed: int
) -> None:
    """Scatter bushes over the forest floor. A bush stops nobody."""
    floor = np.isin(ground, [Ground.GRASS, Ground.UNDERGROWTH]) & ~keep_open
    bush = hash01(derive_seed(seed, "bushes"), xs, ys) < BUSH_SHARE
    ground[floor & bush] = Ground.BUSH


def _clear(
    ground: np.ndarray,
    keep_open: np.ndarray,
    xs: np.ndarray,
    ys: np.ndarray,
    spot: tuple[int, int],
    radius: int,
    seed: int,
) -> None:
    """Open a clearing of grass around ``spot``, with a ragged edge.

    The cells of the clearing are marked in ``keep_open``, so no tree is planted there.
    """
    distance = np.hypot(xs - spot[0], ys - spot[1])
    edge = radius * (1.0 + 0.3 * fractal_noise(xs / 6.0, ys / 6.0, derive_seed(seed, "edge"), 2))
    inside = distance < edge
    keep_open[inside] = True
    # Water stays water: a clearing only changes the forest floor.
    ground[inside & (ground == Ground.UNDERGROWTH)] = Ground.GRASS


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


def _place_camp(
    seed: int, size: int, brook_x: np.ndarray, arrival: tuple[int, int], ruin_centre: tuple[int, int]
) -> tuple[int, int]:
    """Pick the place of the campfire: out of sight of the arrival clearing, away from the brook and the ruin."""
    nearest, furthest = CAMP_FROM_ARRIVAL
    best, best_score = None, -1e9
    for attempt in range(60):
        x = 14 + int(hash01(seed, 50, attempt)[0] * (size - 28))
        y = 14 + int(hash01(seed, 51, attempt)[0] * (size - 28))
        from_brook = float(np.min(np.abs(brook_x[y - CAMP_RADIUS : y + CAMP_RADIUS + 1] - x)))
        from_ruin = float(np.hypot(x - ruin_centre[0], y - ruin_centre[1]))
        from_arrival = float(np.hypot(x - arrival[0], y - arrival[1]))
        far_enough = from_brook >= CAMP_BROOK_DISTANCE and from_ruin >= CAMP_RUIN_DISTANCE
        if far_enough and nearest <= from_arrival <= furthest:
            return x, y
        # No spot has it all: then being out of sight of the arrival counts most.
        score = (
            min(from_brook, CAMP_BROOK_DISTANCE) + min(from_ruin, CAMP_RUIN_DISTANCE)
            + 3 * min(from_arrival, nearest) - max(0.0, from_arrival - furthest)
        )  # fmt: skip
        if score > best_score:
            best, best_score = (x, y), score
    return best


def _build_camp(ground: np.ndarray, camp: tuple[int, int]) -> None:
    """Lay the camp: the campfire, and a log to sit on at either side of it."""
    x, y = camp
    ground[x, y] = Ground.CAMPFIRE
    for step_x, step_y in CAMP_SEATS:
        ground[x + step_x, y + step_y] = Ground.LOG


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
