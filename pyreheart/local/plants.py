"""The plants on the floor of a local map: ferns, brambles, moss, heather and tall grass.

What grows where follows from the land, as in a real forest:

- **Moss** in deep shade where it is damp: near water, in low ground, and
  all over an ancient forest or a wet hollow.
- **Ferns** in half shade, in patches.
- **Brambles** at the edges of the light: along clearings and where the
  crowns open up. A bramble thicket takes twice as long to push through.
- **Heather** in the open on high, dry ground: on a pine ridge.
- **Tall grass** in the open, most of all near water and in the meadows of
  an open wood.

How much of each grows comes with the character of the region (see
landscape.py). The patches are worked out at the place of a cell in the
whole world, so they run on over the border into the neighbouring region.

Flowers in spring and summer and mushrooms in autumn are only a look: they
are drawn on grass and moss by the season (see render/local_view.py).
"""

import numpy as np

from pyreheart.local.height import steepness
from pyreheart.local.landscape import Landscape
from pyreheart.local.local_map import Ground
from pyreheart.worldgen.noise import derive_seed, fractal_noise

PATCHES = 7.0  # cells: how big a patch of one kind of plant is, about
SHADE_AROUND = 2  # the shade of a cell is the share of crowns within this many cells
WET_WITHIN = 5  # cells from water that count as damp
STEEP = 0.02  # a slope this steep counts as steep (heather likes it, ferns do not)
PATCH_SPREAD = 0.3  # how far the noise of the patches usually strays from 0
LIKING = 2.0  # how much more a plant grows where it likes it, against its patches


def shade_of(canopy: np.ndarray) -> np.ndarray:
    """For every cell, the share of crowns over it and around it: 0.0 open sky to 1.0 closed."""
    crowns = (canopy >= 0).astype(np.float32)
    reach = SHADE_AROUND
    padded = np.pad(crowns, reach, mode="edge")
    total = np.zeros_like(crowns)
    size_x, size_y = crowns.shape
    for step_x in range(2 * reach + 1):
        for step_y in range(2 * reach + 1):
            total += padded[step_x : step_x + size_x, step_y : step_y + size_y]
    return total / (2 * reach + 1) ** 2


def lay_plants(
    ground: np.ndarray,
    keep_open: np.ndarray,
    trodden: np.ndarray,
    canopy: np.ndarray,
    height: np.ndarray,
    from_water: np.ndarray,
    landscape: Landscape,
    world_x: np.ndarray,
    world_y: np.ndarray,
    world_seed: int,
) -> None:
    """Grow the plants on the open forest floor of ``ground``, in place.

    No brambles grow where ``keep_open`` is True (clearings and places); nothing grows where ``trodden`` is.
    """
    floor = np.isin(ground, [Ground.GRASS, Ground.UNDERGROWTH]) & ~trodden
    shade = shade_of(canopy)
    light = 1.0 - shade
    damp = np.clip(1.0 - from_water / WET_WITHIN, 0.0, 1.0)
    low = np.clip((float(np.median(height)) - height) / 0.1, 0.0, 1.0)
    wet = np.maximum(damp, low)
    steep = steepness(height) > STEEP
    seed = derive_seed(world_seed, "plants")

    def patches(name: str) -> np.ndarray:
        """Soft noise in patches of the size PATCHES, the same over the border: mostly between -1.0 and 1.0."""
        return fractal_noise(world_x / PATCHES, world_y / PATCHES, derive_seed(seed, name), 2) / PATCH_SPREAD

    def grows(share: float, name: str, liking: np.ndarray) -> np.ndarray:
        """Where a plant grows: in its patches, more where it likes it; ``share`` says how much of it there is."""
        if share <= 0.0:
            return np.zeros(ground.shape, dtype=bool)
        return patches(name) + LIKING * (liking - 0.5) > (0.5 - share) * 4.0

    moss = grows(landscape.moss, "moss", shade * (0.4 + 0.6 * wet))
    ferns = grows(landscape.ferns, "ferns", np.clip(1.0 - 2.0 * np.abs(shade - 0.55), 0.0, 1.0) * (0.6 + 0.4 * wet))
    ferns &= ~steep
    edge = np.clip(1.0 - 2.5 * np.abs(shade - 0.35), 0.0, 1.0)
    brambles = grows(landscape.brambles, "brambles", edge) & ~keep_open
    heather = grows(landscape.heather, "heather", light * (1.0 - damp) * (0.5 + 0.5 * steep))
    tall_grass = grows(landscape.tall_grass, "tall grass", light * (0.5 + 0.5 * wet))

    # Later kinds win where two would grow: the thicket over the ferns, the ferns over the moss.
    for kind, where in (
        (Ground.MOSS, moss),
        (Ground.HEATHER, heather),
        (Ground.TALL_GRASS, tall_grass),
        (Ground.FERNS, ferns),
        (Ground.BRAMBLES, brambles),
    ):
        ground[floor & where] = kind
