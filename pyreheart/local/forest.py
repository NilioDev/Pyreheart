"""Makes the local map of a forest region: the recipe, layer by layer.

A local map is made by one recipe, always in the same order. Each layer reads
what the world says about the region (its brief, see brief.py), the
ingredients of its landscape (see landscape.py), and what the layers before
it made:

1. Height: hills and slopes, with drops where the land is steep and loose
   rocks on steep slopes (see height.py). The drops and rocks follow the
   land after the water has dug into it.
2. Water: the river of the world map where one runs through the region,
   or a brook; pools in a wet hollow; fords, banks and reeds (see water.py).
   The water digs its valley before the drops and rocks are laid.
3. What people built: nothing yet. Villages and roads come here later.
4. Places: the clearing where the player arrives, a small ruin and a camp
   with a campfire, each in a clearing of its own, and a few more clearings;
   and one or two places with a story, with bones near the camp (see places.py).
   A place keeps its ground open: no drop or rock lies in its clearing.
5. Trails: narrow game trails join the places, cross the water at a ford
   and run on over the edge into the next regions (see paths.py).
6. The trees. Each one is a trunk with a crown around it (see trees.py).
   They stand a few cells apart, so there is always a way between the
   trunks. Which trees grow, and how close together, comes with the character.
7. Fallen trees and bushes.
8. Plants on the forest floor: moss, ferns, brambles, heather and tall
   grass, by the shade of the crowns, the damp and the height (see plants.py).

Last, every open cell is made reachable: where a drop closes off a pocket,
a way down is opened.

Everything follows from the seed of the world and the place of the region,
so the same region always looks the same, on every computer. The hills and
how thick the forest grows are worked out at the place of a cell in the whole
world, so neighbouring regions run on into each other.

Forests, jungles, swamps and mangroves can be entered so far. A swamp and a
mangrove are made by a recipe of their own (see swamp.py and mangrove.py). The other landscapes get their own
ingredients later.
"""

from dataclasses import replace

import numpy as np

from pyreheart.local.brief import brief_of
from pyreheart.local.karst import dig_sinkholes, grow_plank_roots, raise_pinnacles
from pyreheart.local.height import lay_drops_and_rocks, lay_height, open_the_way, without_small_pieces
from pyreheart.local.landscape import Landscape, landscape_of
from pyreheart.local.local_map import LOCAL_SIZE, SOLID, Ground, LocalMap
from pyreheart.local.paths import lay_trails, trail_crossings
from pyreheart.local.places import BONES, CROWN_REACH, ROOM, lay_places
from pyreheart.local.plants import lay_plants
from pyreheart.local.trees import CROWNS, Tree, TreeKind, crown_reach
from pyreheart.local.water import lay_water
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.world import World

ENTERABLE_BIOMES = frozenset({Biome.FOREST, Biome.DEEP_FOREST, Biome.JUNGLE, Biome.SWAMP, Biome.MANGROVE})

# A deep forest grows this many cells closer together than an ordinary forest of the same character.
DEEPER = 1
ARRIVAL_CLEARING_RADIUS = 9
RUIN_WIDTH, RUIN_HEIGHT = 15, 11
# The ruin keeps at least this many cells between itself and the water.
RUIN_BROOK_DISTANCE = 16
FAR_FROM_WATER = 20  # how far the distance to the water is counted
SHORTEST_STUMP = 3  # a piece of a drop shorter than this, left over at the end, goes
# A wall piece of the ruin is still standing at this share; the rest is rubble.
WALL_STANDING = 0.72
CAMP_RADIUS = 6  # how wide the clearing around the campfire is
TRODDEN_AT_ARRIVAL = 3  # no plants grow this close to where the player arrives
# No trunk stands closer to the campfire than this. The crowns of a forest reach no more
# than four cells from their trunk, most of them three: so no crown hangs over the fire,
# or over those who stand around it.
CAMP_NO_TRUNK_WITHIN = 6
# Where wider crowns grow (the giants of the jungle), the camp and the places with a story
# keep more room free of trunks: as many cells more as the widest crown reaches beyond this.
FOREST_CROWN_REACH = 3
# The camp lies this far from where the player arrives: at least, at most.
# Whoever lives there does not see the player come.
CAMP_FROM_ARRIVAL = (30, 46)
CAMP_BROOK_DISTANCE = 10
CAMP_RUIN_DISTANCE = 22  # from the middle of the ruin
# The two logs to sit on, as steps from the campfire: one to the west, one to the east.
CAMP_SEATS = ((-2, -1), (-2, 0), (2, 0), (2, 1))
FALLEN_TREES = 12  # how many are tried; some find no room
BUSH_SHARE = 0.012  # the share of the forest floor that has a bush
# Open forest floor, with nothing on it but plants.
SOFT_FLOOR = (Ground.GRASS, Ground.UNDERGROWTH, Ground.MOSS, Ground.FERNS, Ground.HEATHER, Ground.TALL_GRASS)


def can_be_entered(world: World, x: int, y: int) -> bool:
    """True when the region (x, y) has a local map the player can walk into."""
    return Biome(int(world.biome[x, y])) in ENTERABLE_BIOMES


def generate_forest(world: World, region_x: int, region_y: int) -> LocalMap:
    """Make the local map of the forest region (region_x, region_y). A swamp has a recipe of its own."""
    if Biome(int(world.biome[region_x, region_y])) is Biome.SWAMP:
        from pyreheart.local.swamp import generate_swamp  # swamp.py uses the pieces of this recipe

        return generate_swamp(world, region_x, region_y)
    if Biome(int(world.biome[region_x, region_y])) is Biome.MANGROVE:
        from pyreheart.local.mangrove import generate_mangrove  # mangrove.py uses the pieces of this recipe

        return generate_mangrove(world, region_x, region_y)
    brief = brief_of(world, region_x, region_y)
    biome = brief.biome if brief.biome in ENTERABLE_BIOMES else Biome.FOREST
    landscape = landscape_of(brief.character)
    if biome is Biome.DEEP_FOREST:
        landscape = replace(landscape, spacing=max(landscape.spacing - DEEPER, 4))
    seed = brief.seed
    size = LOCAL_SIZE
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    world_x, world_y = region_x * size + xs, region_y * size + ys

    # How thick the forest is in every cell: from about -1 (thin) to 1 (thick).
    thickness_seed = derive_seed(world.seed, "local thickness")
    thickness = fractal_noise(world_x / 22.0, world_y / 22.0, thickness_seed, octaves=3)
    ground = np.where(thickness < -0.3, Ground.GRASS, Ground.UNDERGROWTH).astype(np.uint8)
    if landscape.grass:
        meadow = fractal_noise(world_x / 9.0, world_y / 9.0, derive_seed(thickness_seed, "meadows"), 2)
        ground[meadow < landscape.grass * 2.0 - 1.0] = Ground.GRASS
    # No tree, bush or fallen tree stands where this is True.
    keep_open = np.zeros((size, size), dtype=bool)

    # 1. Height, and 2. water. The water digs its valley into the land before
    # the drops and rocks are laid, so they follow the land as the water left it.
    height = lay_height(world, region_x, region_y, size, landscape)
    water, current = lay_water(world, brief, landscape, height, ground)
    lay_drops_and_rocks(ground, height, landscape, seed)
    from_water = _distance_to(water, FAR_FROM_WATER)

    # 3. What people built: nothing yet.

    # 4. Places.
    centre = size // 2
    arrival_centre = (
        centre + int(hash01(seed, 1)[0] * 16) - 8,
        centre + int(hash01(seed, 2)[0] * 16) - 8,
    )
    _clear(ground, keep_open, xs, ys, arrival_centre, ARRIVAL_CLEARING_RADIUS, seed)
    for number in range(landscape.clearings - 1):
        spot = (
            16 + int(hash01(seed, 10, number)[0] * (size - 32)),
            16 + int(hash01(seed, 11, number)[0] * (size - 32)),
        )
        radius = 5 + int(hash01(seed, 12, number)[0] * 5)
        _clear(ground, keep_open, xs, ys, spot, radius, seed + number + 1, keep_rocks=True)

    ruin = _place_ruin(seed, size, from_water, arrival_centre)
    ruin_x, ruin_y, _, _ = ruin
    ruin_centre = (ruin_x + RUIN_WIDTH // 2, ruin_y + RUIN_HEIGHT // 2)
    _clear(ground, keep_open, xs, ys, ruin_centre, RUIN_WIDTH // 2 + 4, seed + 99)
    _build_ruin(ground, ruin, seed)
    keep_open[ruin_x - 2 : ruin_x + RUIN_WIDTH + 2, ruin_y - 2 : ruin_y + RUIN_HEIGHT + 2] = True

    camp = _place_camp(seed, size, from_water, arrival_centre, ruin_centre)
    _clear(ground, keep_open, xs, ys, camp, CAMP_RADIUS, seed + 199)
    widest = crown_reach(kind for kind, _ in landscape.broadleaved + landscape.needles)
    wider = 0 if widest <= FOREST_CROWN_REACH + 1 else widest - FOREST_CROWN_REACH
    keep_open[np.maximum(np.abs(xs - camp[0]), np.abs(ys - camp[1])) <= CAMP_NO_TRUNK_WITHIN + wider] = True
    _build_camp(ground, camp)

    # The places with a story; bones near the camp warn that it is close.
    places = lay_places(
        ground, height, from_water, [arrival_centre, ruin_centre, camp], camp, arrival_centre, landscape.places, seed
    )
    near_a_place = np.zeros((size, size), dtype=bool)
    for place in places:
        from_place = np.hypot(xs - place.x, ys - place.y)
        near_a_place |= from_place <= ROOM[place.kind]
        if place.kind != BONES:  # bones may lie under the trees
            keep_open |= from_place <= ROOM[place.kind] + CROWN_REACH + wider
    keep_open |= near_a_place

    # 5. Trails: from the arrival clearing to the camp, both doors of the ruin, and over the edge.
    door_x = ruin_x + RUIN_WIDTH // 2
    goals = [(camp[0], camp[1] + 2), (door_x, ruin_y - 1), (door_x, ruin_y + RUIN_HEIGHT)]
    goals += [place.door for place in places if place.kind != BONES]
    goals += trail_crossings(world, region_x, region_y, size)
    trails = lay_trails(ground, height, arrival_centre, goals, world_x, world_y, world.seed)
    keep_open |= trails
    # On limestone the ground has fallen in here and there: round sinkholes. No tree grows in one.
    keep_open |= dig_sinkholes(ground, keep_open, landscape, xs, ys, seed)

    # 6. Trees.
    trees = _plant_trees(ground, keep_open, thickness, landscape, world_x, world_y, seed, thickness_seed)
    grow_plank_roots(ground, keep_open, trees)

    # 7. Fallen trees and bushes.
    _fell_trees(ground, keep_open, seed)
    _grow_bushes(ground, keep_open, xs, ys, seed)

    # 8. Plants on the forest floor, by the shade of the crowns, the damp and the height.
    # Where people walk, the ground is trodden bare: around the camp, in and around the ruin, where the player arrives.
    trodden = np.maximum(np.abs(xs - camp[0]), np.abs(ys - camp[1])) <= CAMP_RADIUS
    trodden[ruin_x - 2 : ruin_x + RUIN_WIDTH + 2, ruin_y - 2 : ruin_y + RUIN_HEIGHT + 2] = True
    trodden |= np.hypot(xs - arrival_centre[0], ys - arrival_centre[1]) <= TRODDEN_AT_ARRIVAL
    trodden |= trails | near_a_place
    canopy = _canopy(trees, size)
    lay_plants(
        ground, keep_open | trodden, trodden, canopy, height, from_water, landscape, world_x, world_y, world.seed
    )
    # On limestone, grey pinnacles stand up between the trees.
    raise_pinnacles(ground, keep_open | trodden, landscape, world_x, world_y, world.seed)

    variety = hash01(derive_seed(seed, "variety"), xs, ys)
    arrival = _nearest_open(ground, arrival_centre)
    open_the_way(ground, arrival)
    # Where a way was broken through a drop, or a clearing took a bite out of it, a stump may be left: it goes.
    drop = ground == Ground.DROP
    ground[drop & ~without_small_pieces(drop, SHORTEST_STUMP)] = Ground.UNDERGROWTH
    return LocalMap(
        region_x, region_y, seed, int(biome), ground, variety, arrival, ruin,
        trees, canopy, camp=camp, elevation=height, character=int(brief.character), current=current,
        places=tuple(places),
    )  # fmt: skip


def _plant_trees(
    ground: np.ndarray,
    keep_open: np.ndarray,
    thickness: np.ndarray,
    landscape: Landscape,
    world_x: np.ndarray,
    world_y: np.ndarray,
    seed: int,
    world_seed: int,
) -> list[Tree]:
    """Plant the trees and return them, small ones first.

    The map is divided in squares. Most squares get one tree, somewhere in
    the square: that keeps the trunks apart without putting them in rows.
    Where the forest is thick more squares have a tree, where it is thin fewer.
    """
    size = ground.shape[0]
    spacing = landscape.spacing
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
            chance = landscape.tree_share * (1.0 + 0.45 * float(thickness[x, y]))
            if hash01(tree_seed, 3, square_x, square_y)[0] > chance:
                continue
            # Two trunks never touch, so there is always a way between them.
            nearby = ground[max(x - 1, 0) : x + 2, max(y - 1, 0) : y + 2]
            if (nearby == Ground.TRUNK).any():
                continue
            # Needle trees grow together in patches, not one here and one there.
            patches = fractal_noise(world_x[x, y] / 30.0, world_y[x, y] / 30.0, world_seed, octaves=2)
            needles = patches > landscape.needle_patches
            kind = _pick(landscape.needles if needles else landscape.broadleaved, hash01(kind_seed, 1, x, y)[0])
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
    keep_rocks: bool = False,
) -> None:
    """Open a clearing of grass around ``spot``, with a ragged edge.

    The cells of the clearing are marked in ``keep_open``, so no tree is planted there.
    A drop or a rock in it becomes grass too, unless ``keep_rocks``: a plain
    clearing may have rocks, a place where something stands may not.
    """
    distance = np.hypot(xs - spot[0], ys - spot[1])
    edge = radius * (1.0 + 0.3 * fractal_noise(xs / 6.0, ys / 6.0, derive_seed(seed, "edge"), 2))
    inside = distance < edge
    keep_open[inside] = True
    # Water stays water: a clearing only changes the forest floor.
    ground[inside & (ground == Ground.UNDERGROWTH)] = Ground.GRASS
    if not keep_rocks:
        ground[inside & np.isin(ground, [Ground.DROP, Ground.BOULDER])] = Ground.GRASS


def _distance_to(cells: np.ndarray, furthest: int) -> np.ndarray:
    """For every cell, how many steps (of eight ways) it lies from a True cell; ``furthest`` at most."""
    distance = np.full(cells.shape, furthest, dtype=np.int32)
    reached = cells.copy()
    distance[reached] = 0
    for step in range(1, furthest):
        grown = reached.copy()
        grown[1:, :] |= reached[:-1, :]
        grown[:-1, :] |= reached[1:, :]
        rows = grown.copy()
        grown[:, 1:] |= rows[:, :-1]
        grown[:, :-1] |= rows[:, 1:]
        distance[grown & ~reached] = step
        reached = grown
    return distance


def _place_ruin(
    seed: int, size: int, from_water: np.ndarray, arrival: tuple[int, int]
) -> tuple[int, int, int, int]:
    """Pick the place of the ruin: away from the water and the arrival clearing."""
    best, best_score = None, -1.0
    for attempt in range(40):
        x = 8 + int(hash01(seed, 30, attempt)[0] * (size - RUIN_WIDTH - 16))
        y = 8 + int(hash01(seed, 31, attempt)[0] * (size - RUIN_HEIGHT - 16))
        from_brook = float(from_water[x : x + RUIN_WIDTH + 1, y : y + RUIN_HEIGHT].min())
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
    seed: int, size: int, from_water: np.ndarray, arrival: tuple[int, int], ruin_centre: tuple[int, int]
) -> tuple[int, int]:
    """Pick the place of the campfire: out of sight of the arrival clearing, away from the water and the ruin."""
    nearest, furthest = CAMP_FROM_ARRIVAL
    best, best_score = None, -1e9
    for attempt in range(60):
        x = 14 + int(hash01(seed, 50, attempt)[0] * (size - 28))
        y = 14 + int(hash01(seed, 51, attempt)[0] * (size - 28))
        from_brook = float(from_water[x, y - CAMP_RADIUS : y + CAMP_RADIUS + 1].min())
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
    """The open cell of the forest floor closest to ``spot`` (not in water, brambles or a ruin)."""
    good = np.isin(ground, SOFT_FLOOR + (Ground.PATH,))
    xs, ys = np.nonzero(good)
    distance = (xs - spot[0]) ** 2 + (ys - spot[1]) ** 2
    nearest = int(distance.argmin())
    return int(xs[nearest]), int(ys[nearest])


def reachable_from(ground: np.ndarray, start: tuple[int, int]) -> np.ndarray:
    """Return a grid that is True for every cell that can be walked to from ``start``.

    Steps go to all eight neighbours, as the player walks, but never aslant between two cells of a drop.
    """
    solid = np.isin(ground, [int(kind) for kind in SOLID])
    drop = ground == Ground.DROP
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
                        if dx and dy and drop[nx, y] and drop[x, ny]:
                            continue  # nobody steps aslant between two cells of a drop
                        seen[nx, ny] = True
                        next_frontier.append((nx, ny))
        frontier = next_frontier
    return seen
