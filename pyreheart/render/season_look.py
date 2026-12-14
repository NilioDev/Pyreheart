"""How the seasons change the look of the map.

Two things change with the time of year:

- **The plants.** Broadleaf forest turns orange, red and gold in autumn and
  stands bare in winter. Grassland yellows. Taiga, jungle and desert stay as
  they are. The warm south has no winter: its savanna and scrubland are
  greener in the wet season and yellower in the dry season. Maquis is
  the other way round: green in its wet winter, dry in summer. Heath
  blooms purple late in summer.
- **Snow.** Where it freezes the ground turns white. Trees stay dark against
  the snow, so a snowy wood still reads as a wood.

- **Ice.** A river that is frozen over turns from blue to the colour of
  ice: pale on dark ground, a deeper ice blue on snow, so that it never
  disappears into the white. It stays the same unbroken line, as easy to
  follow as in summer. (Frozen lakes and the pack ice have looks of their
  own, see ``BIOME_LOOK`` in world_view.py.)

Rivers, lakes, mountain passes and mountains keep their own shape, so they
stay easy to find in every season.
"""

import numpy as np

from pyreheart.game.seasons import season_weights, snow_cover
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.noise import hash01
from pyreheart.worldgen.world import MOUNTAIN_LEVEL, World

SAME = ((1.0, 1.0, 1.0), (1.0, 1.0, 1.0))

# How the plants of a biome change colour. For spring, summer, autumn and
# winter: the (red, green, blue) amounts that the character and the ground
# are multiplied by. SAME leaves the colours of the biome as they are.
PLANT_YEAR = {
    Biome.FOREST: (
        ((1.25, 1.18, 0.95), (1.15, 1.15, 0.95)),
        SAME,
        ((4.2, 0.92, 0.45), (2.6, 0.95, 0.60)),
        ((2.3, 0.80, 1.25), (2.0, 0.78, 1.10)),
    ),
    Biome.DEEP_FOREST: (
        ((1.3, 1.2, 0.95), (1.2, 1.18, 0.95)),
        SAME,
        ((5.4, 0.98, 0.42), (3.4, 1.0, 0.60)),
        ((3.0, 0.85, 1.20), (2.6, 0.86, 1.10)),
    ),
    Biome.GRASSLAND: (
        ((1.05, 1.12, 0.90), (1.02, 1.12, 0.90)),
        SAME,
        ((1.75, 1.0, 0.75), (1.9, 1.0, 0.85)),
        ((1.55, 0.80, 1.05), (1.7, 0.78, 1.10)),
    ),
    Biome.ALPINE_MEADOW: (
        ((1.0, 1.08, 0.95), (1.0, 1.08, 0.95)),
        SAME,
        ((1.3, 0.98, 0.80), (1.35, 0.98, 0.85)),
        ((1.15, 0.90, 1.0), (1.2, 0.88, 1.0)),
    ),
    Biome.STEPPE: (
        ((0.82, 1.02, 0.95), (0.80, 1.04, 1.0)),
        SAME,
        ((1.05, 0.95, 0.85), (1.06, 0.94, 0.90)),
        ((0.95, 0.90, 1.0), (0.95, 0.88, 1.05)),
    ),
    Biome.COLD_STEPPE: (
        ((0.88, 1.02, 0.95), (0.86, 1.04, 1.0)),
        SAME,
        ((1.05, 0.95, 0.85), (1.05, 0.94, 0.9)),
        ((0.95, 0.92, 1.0), (0.95, 0.9, 1.05)),
    ),
    Biome.MARSH: (
        ((1.05, 1.08, 0.95), (1.05, 1.08, 0.95)),
        SAME,
        ((1.6, 0.95, 0.70), (1.7, 0.95, 0.75)),
        ((1.4, 0.85, 0.95), (1.5, 0.85, 0.95)),
    ),
    Biome.BOG: (
        SAME,
        SAME,
        ((1.25, 0.92, 0.75), (1.25, 0.92, 0.8)),
        ((1.1, 0.9, 1.0), (1.1, 0.9, 1.0)),
    ),
    Biome.TUNDRA: (
        ((0.95, 1.0, 0.95), (0.95, 1.0, 0.95)),
        ((0.92, 1.06, 0.80), (0.90, 1.08, 0.80)),
        ((1.2, 0.92, 0.70), (1.2, 0.92, 0.75)),
        SAME,
    ),
    # Heath is brown most of the year and turns purple when the heather blooms, late in summer.
    Biome.HEATH: (
        ((0.95, 1.08, 0.9), (0.95, 1.06, 0.9)),
        ((1.15, 0.82, 1.25), (1.12, 0.86, 1.18)),
        ((1.12, 0.9, 0.8), (1.1, 0.92, 0.82)),
        ((0.95, 0.9, 1.0), (0.95, 0.9, 1.0)),
    ),
    # Maquis is green in its wet winter and spring and dries out in the hot summer.
    Biome.MAQUIS: (
        ((0.86, 1.08, 0.9), (0.84, 1.08, 0.9)),
        ((1.16, 0.98, 0.84), (1.2, 0.97, 0.85)),
        SAME,
        ((0.9, 1.04, 0.95), (0.88, 1.05, 0.95)),
    ),
    # The warm lands have a wet season (their summer) and a dry season.
    Biome.SAVANNA: (
        SAME,
        ((0.72, 1.02, 0.95), (0.66, 1.04, 0.95)),
        SAME,
        ((1.12, 0.98, 0.9), (1.2, 0.96, 0.9)),
    ),
    Biome.SCRUBLAND: (
        SAME,
        ((0.86, 1.04, 0.9), (0.84, 1.06, 0.9)),
        SAME,
        ((1.05, 0.98, 0.95), (1.06, 0.97, 0.95)),
    ),
}
BROADLEAF = (Biome.FOREST, Biome.DEEP_FOREST)
# In autumn every wood turns its own colour: orange, red or gold.
AUTUMN_LEAVES = np.array([(1.0, 1.0, 1.0), (1.18, 0.82, 0.8), (0.92, 1.22, 0.9)])

SNOW = np.array((232, 238, 246))  # the ground under snow
SNOW_TEXT = np.array((250, 252, 255)) * 0.72  # grass and bare ground under snow
SNOW_ON_FLAT_LAND = 0.92  # how far fully snowed-in flat land goes towards SNOW
SNOW_ON_MOUNTAINS = 0.55  # mountains keep more of their rock, so they stay mountains
TREES_IN_SNOW = 0.55  # how much darker trees get against full snow
TREES = (Biome.TAIGA, Biome.FOREST, Biome.DEEP_FOREST)

# A river that is frozen over is pale on dark ground. On white ground (snow,
# the ice sheet) pale ice would be invisible, so there it is a deeper blue.
RIVER_ICE = np.array((206, 226, 244))
RIVER_ICE_ON_WHITE = np.array((118, 164, 212))
WHITE_GROUND = 188.0  # ground of this brightness (0 to 255) or more counts as white
GREY_WEIGHTS = np.array((0.30, 0.59, 0.11))  # how much red, green and blue add to brightness


def paint_season(
    world: World, year_phase: float, foreground: np.ndarray, background: np.ndarray
) -> tuple[np.ndarray, np.ndarray]:
    """Return the text and background colours of the world at this time of year.

    ``foreground`` and ``background`` are the colours of the biome view
    before they are calmed (see ``terrain_cells``); they are not changed.
    ``world`` is the world of this time of year (see ``world_in_season``),
    so it knows which rivers are frozen.
    """
    text = foreground.astype(float)
    ground = background.astype(float)
    xs = np.arange(world.width)[:, np.newaxis]
    ys = np.arange(world.height)[np.newaxis, :]
    marked = world.river | world.lake | world.mountain_pass  # these keep their own look

    # --- the plants ---
    weights = season_weights(year_phase)
    autumn = weights[2]
    leaves = AUTUMN_LEAVES[(hash01(303, xs, ys) * len(AUTUMN_LEAVES)).astype(int) + 0 * xs]
    for biome, year in PLANT_YEAR.items():
        where = (world.biome == int(biome)) & ~marked
        if not where.any():
            continue
        text_now = sum(weight * np.array(look[0]) for weight, look in zip(weights, year))
        ground_now = sum(weight * np.array(look[1]) for weight, look in zip(weights, year))
        text[where] *= text_now
        ground[where] *= ground_now
        if biome in BROADLEAF:
            text[where] *= 1.0 + (leaves[where] - 1.0) * autumn

    # --- snow ---
    cover = snow_cover(world, year_phase)
    cover[world.mountain_pass] = 0.0  # the road through a pass stays in sight
    cover = cover[..., np.newaxis]
    # A fixed shade per region, so a field of snow is not one flat white.
    shade = (0.93 + 0.14 * hash01(404, xs, ys))[..., np.newaxis]
    high = world.elevation >= MOUNTAIN_LEVEL
    trees = np.isin(world.biome, [int(biome) for biome in TREES])
    depth = np.where(high, SNOW_ON_MOUNTAINS, SNOW_ON_FLAT_LAND)[..., np.newaxis]
    ground = ground + (SNOW * shade - ground) * cover * depth
    # Grass and bare ground go white with the snow; trees and mountains do not.
    whitens = (~trees & ~high & ~world.river)[..., np.newaxis]
    text = np.where(whitens, text + (SNOW_TEXT - text) * cover * 0.8, text)
    # Trees even get darker, so a snowy wood reads as trees and not as mist.
    dark = (trees & ~high & ~world.river)[..., np.newaxis]
    text = np.where(dark, text * (1.0 - TREES_IN_SNOW * cover), text)

    # --- ice on the rivers ---
    brightness = ground @ GREY_WEIGHTS
    on_white = world.frozen_river & (brightness >= WHITE_GROUND)
    text[world.frozen_river] = RIVER_ICE
    text[on_white] = RIVER_ICE_ON_WHITE

    return (
        np.clip(text, 0, 255).astype(np.uint8),
        np.clip(ground, 0, 255).astype(np.uint8),
    )
