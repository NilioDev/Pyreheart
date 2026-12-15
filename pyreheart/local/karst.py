"""What limestone and the giants of the jungle add to a local map.

A karst jungle stands on limestone. The rain has eaten into it for ages:
grey pinnacles stand up between the trees, in clumps, higher than a man, so
that nobody sees past them; and here and there the ground has fallen in, into
a round sinkhole of deep, black water, with a sheer edge all around it.

A kapok, the giant of the jungle, stands on plank roots: they stand out from
the trunk like low walls, to the four corners. You see over them, but a shot
does not pass them: they give cover.
"""

import numpy as np

from pyreheart.local.landscape import Landscape
from pyreheart.local.local_map import Ground
from pyreheart.local.trees import Tree, TreeKind
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01

# Pinnacles stand in clumps about this many cells wide ...
PINNACLE_CLUMPS = 5.0
# ... and inside a clump this share of the cells has one.
PINNACLE_SHARE = 0.75
# How wide a sinkhole is, from the middle to the edge: at least, at most.
SINKHOLE_RADIUS = (2.6, 3.8)
# A sinkhole keeps at least this many cells from anything that must stay open.
SINKHOLE_ROOM = 5
SINKHOLE_TRIES = 40  # how many spots are tried, for all of them together
# The corners of a kapok where its plank roots stand, as steps from the trunk.
PLANK_ROOTS = ((-1, -1), (1, -1), (-1, 1), (1, 1))
# Ground a pinnacle or a plank root may stand on: open floor with only plants on it.
OPEN_FLOOR = (
    Ground.UNDERGROWTH, Ground.MOSS, Ground.FERNS, Ground.GRASS, Ground.BRAMBLES, Ground.HEATHER, Ground.TALL_GRASS,
)  # fmt: skip


def dig_sinkholes(
    ground: np.ndarray, keep_open: np.ndarray, landscape: Landscape, xs: np.ndarray, ys: np.ndarray, seed: int
) -> np.ndarray:
    """Dig the sinkholes of a karst jungle. Returns where they lie, their edge included.

    Call it before the trees are planted: no tree stands in a sinkhole.
    A sinkhole is not dug where the map must stay open (``keep_open``).
    """
    holes = np.zeros(ground.shape, dtype=bool)
    if not landscape.sinkholes:
        return holes
    size = ground.shape[0]
    seed = derive_seed(seed, "sinkholes")
    dug = 0
    for attempt in range(SINKHOLE_TRIES):
        if dug == landscape.sinkholes:
            break
        low, high = SINKHOLE_RADIUS
        radius = low + (high - low) * float(hash01(seed, 3, attempt)[0])
        margin = int(radius) + SINKHOLE_ROOM
        x = margin + int(float(hash01(seed, 1, attempt)[0]) * (size - 2 * margin))
        y = margin + int(float(hash01(seed, 2, attempt)[0]) * (size - 2 * margin))
        distance = np.hypot(xs - x, ys - y)
        room = distance < radius + SINKHOLE_ROOM
        if (keep_open & room).any() or (holes & room).any():
            continue
        if not np.isin(ground[distance < radius + 1.0], OPEN_FLOOR).all():
            continue
        ground[distance < radius] = Ground.DEEP_WATER
        ground[(distance >= radius) & (distance < radius + 1.0)] = Ground.DROP
        holes |= distance < radius + 1.0
        dug += 1
    return holes


def raise_pinnacles(
    ground: np.ndarray, keep_open: np.ndarray, landscape: Landscape, world_x: np.ndarray, world_y: np.ndarray,
    world_seed: int,
) -> None:
    """Let limestone pinnacles stand up from the open floor, in clumps. Call it after the trees are planted."""
    if landscape.pinnacles is None:
        return
    seed = derive_seed(world_seed, "pinnacles")
    clumps = fractal_noise(world_x / PINNACLE_CLUMPS, world_y / PINNACLE_CLUMPS, seed, 2) > landscape.pinnacles
    chosen = clumps & (hash01(seed, world_x, world_y) < PINNACLE_SHARE)
    ground[chosen & ~keep_open & np.isin(ground, OPEN_FLOOR)] = Ground.PINNACLE


def grow_plank_roots(ground: np.ndarray, keep_open: np.ndarray, trees: list[Tree]) -> None:
    """Stand the plank roots of every kapok at the four corners of its trunk, where the floor is open."""
    size_x, size_y = ground.shape
    for tree in trees:
        if tree.kind is not TreeKind.KAPOK:
            continue
        for step_x, step_y in PLANK_ROOTS:
            x, y = tree.x + step_x, tree.y + step_y
            if 0 <= x < size_x and 0 <= y < size_y and not keep_open[x, y] and ground[x, y] in OPEN_FLOOR:
                ground[x, y] = Ground.PLANK_ROOT
