"""The brief of a region: what the world says about it, for the making of its local map.

The world decides, the local map carries it out. Before a local map is made,
the world is asked what it knows about the region: its landscape, how high
and how wet it is, how cold, which way the land slopes, whether a river runs
through it, and what lies around it. From that follows the character of the
region (see landscape.py), so that two forests are never the same forest for
no reason: a forest on a ridge differs from one in a wet hollow because the
world says so.

Later the brief also tells about a village or a road in the region.
"""

from dataclasses import dataclass

import numpy as np

from pyreheart.local.landscape import Character
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.noise import derive_seed
from pyreheart.worldgen.world import HILL_LEVEL, World

# Landscapes without trees: a forest next to one of them is open at its edge.
OPEN_LAND = frozenset({
    Biome.GRASSLAND, Biome.STEPPE, Biome.COLD_STEPPE, Biome.SAVANNA, Biome.SCRUBLAND,
    Biome.ALPINE_MEADOW, Biome.TUNDRA, Biome.DESERT, Biome.HEATH,
})  # fmt: skip
FORESTS = frozenset({Biome.FOREST, Biome.DEEP_FOREST})
# A region at least this much higher than its neighbours lies on a ridge.
RIDGE_ABOVE = 0.03
# Rain in millimetres a year from which a low forest is a wet hollow.
WET_RAIN = 950.0
# The eight neighbours of a region, as steps on the world map.
AROUND = ((-1, -1), (0, -1), (1, -1), (-1, 0), (1, 0), (-1, 1), (0, 1), (1, 1))


@dataclass(frozen=True)
class RegionBrief:
    """What the world says about one region."""

    region_x: int
    region_y: int
    world_seed: int
    seed: int  # the seed of this region's local map
    biome: Biome
    elevation: float  # height of the region on the world map (see world.py)
    # How much higher the region lies than the land around it: above 0 a rise, below 0 a hollow.
    above_around: float
    temperature: float  # degrees Celsius, on average
    rainfall: float  # millimetres a year
    river: bool  # True when a river of the world map runs through the region
    neighbours: tuple[Biome, ...]  # the landscapes of the eight regions around it
    character: Character


def brief_of(world: World, region_x: int, region_y: int) -> RegionBrief:
    """Ask the world what it knows about the region (region_x, region_y)."""
    biome = Biome(int(world.biome[region_x, region_y]))
    elevation = float(world.elevation[region_x, region_y])
    neighbours, heights = [], []
    for step_x, step_y in AROUND:
        x, y = region_x + step_x, region_y + step_y
        if 0 <= x < world.width and 0 <= y < world.height:
            neighbours.append(Biome(int(world.biome[x, y])))
            heights.append(max(float(world.elevation[x, y]), 0.0))
        else:
            neighbours.append(Biome.OCEAN)
            heights.append(0.0)
    above_around = elevation - sum(heights) / len(heights)
    temperature = float(world.temperature[region_x, region_y])
    rainfall = float(world.rainfall[region_x, region_y])
    river = bool(world.river[region_x, region_y])
    character = _character(biome, elevation, above_around, rainfall, river, neighbours)
    return RegionBrief(
        region_x, region_y, world.seed,
        derive_seed(world.seed, "local", region_y * world.width + region_x),
        biome, elevation, above_around, temperature, rainfall, river, tuple(neighbours), character,
    )  # fmt: skip


def _character(
    biome: Biome, elevation: float, above_around: float, rainfall: float, river: bool, neighbours: list[Biome]
) -> Character:
    """The character of a forest region, from what the world says about it.

    The first rule that fits wins: deep inside a great forest it is ancient;
    high up or on a rise it is a pine ridge; low and wet it is a wet hollow;
    beside open land it is an open wood; else it is a mixed forest.
    """
    if biome is Biome.DEEP_FOREST and all(neighbour in FORESTS for neighbour in neighbours):
        return Character.ANCIENT
    if elevation >= HILL_LEVEL or above_around >= RIDGE_ABOVE:
        return Character.PINE_RIDGE
    if above_around <= 0.0 and (river or rainfall >= WET_RAIN):
        return Character.WET_HOLLOW
    if any(neighbour in OPEN_LAND for neighbour in neighbours):
        return Character.OPEN_WOOD
    return Character.MIXED


def characters_of_world(world: World) -> np.ndarray:
    """The character of every forest region of the world, -1 elsewhere. For tools and tests."""
    found = np.full((world.width, world.height), -1, dtype=np.int8)
    xs, ys = np.nonzero(np.isin(world.biome, [int(biome) for biome in FORESTS]))
    for x, y in zip(xs.tolist(), ys.tolist()):
        found[x, y] = int(brief_of(world, x, y).character)
    return found
