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
from pyreheart.worldgen.noise import derive_seed, fractal_noise
from pyreheart.worldgen.world import HILL_LEVEL, World

# Landscapes without trees: a forest next to one of them is open at its edge.
OPEN_LAND = frozenset({
    Biome.GRASSLAND, Biome.STEPPE, Biome.COLD_STEPPE, Biome.SAVANNA, Biome.SCRUBLAND,
    Biome.ALPINE_MEADOW, Biome.TUNDRA, Biome.DESERT, Biome.HEATH,
})  # fmt: skip
FORESTS = frozenset({Biome.FOREST, Biome.DEEP_FOREST})
JUNGLES = frozenset({Biome.JUNGLE})
SWAMPS = frozenset({Biome.SWAMP})
MANGROVES = frozenset({Biome.MANGROVE})
# A mangrove beside these lies on the dry side of the coast: salt flats.
SALT_FLAT_LANDS = frozenset({Biome.DESERT, Biome.SCRUBLAND, Biome.SAVANNA, Biome.GRASSLAND})
OPEN_SEA = 3  # a mangrove with at least this many neighbours of open sea is a thin belt along it
# A swamp next to these lies where the sea came in: its trees died of the salt.
SALT_WATER = frozenset({Biome.OCEAN, Biome.MANGROVE})
GRASSLANDS = frozenset({Biome.SAVANNA, Biome.GRASSLAND})  # a swamp beside them is a flooded plain
DRY_LANDS = frozenset({Biome.DESERT, Biome.SCRUBLAND})  # a swamp beside them is a sea of papyrus
# A swamp without a river with at least this many swamp neighbours lies deep inside a great swamp ...
SWAMP_HEART = 7
# ... and with at least this many it is still and far from all.
SWAMP_INSIDE = 4
GRASS_AROUND = 3  # a swamp with at least this many grassland neighbours is a flooded plain
# Palms take the swamps along a river in the jungle in patches: where a soft noise lies above this.
PALMS_FROM = 0.15
PALMS_SCALE = 5.0  # how many regions wide such a patch is, about
# Land that is wet: a jungle next to it, and low, is a drowned forest.
WET_LAND = frozenset({Biome.SWAMP, Biome.MANGROVE, Biome.MARSH})
# Rain in millimetres a year from which a low jungle is a drowned forest.
DROWNED_RAIN = 2400.0
# Limestone lies in broad patches over the land: where a soft noise over the world lies above this.
LIMESTONE_FROM = 0.15
LIMESTONE_SCALE = 5.0  # how many regions wide such a patch is, about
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
    if biome in JUNGLES:
        limestone = _limestone(world.seed, region_x, region_y)
        character = _jungle_character(elevation, above_around, rainfall, river, neighbours, limestone)
    elif biome in SWAMPS:
        character = _swamp_character(river, neighbours, _palms(world.seed, region_x, region_y))
    elif biome in MANGROVES:
        character = _mangrove_character(river, neighbours)
    else:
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


def _limestone(world_seed: int, region_x: int, region_y: int) -> bool:
    """True where the land of the region is limestone: it lies in broad patches, the same in every world size."""
    seed = derive_seed(world_seed, "limestone")
    patch = fractal_noise(np.array(region_x / LIMESTONE_SCALE), np.array(region_y / LIMESTONE_SCALE), seed, 2)
    return bool(patch > LIMESTONE_FROM)


def _palms(world_seed: int, region_x: int, region_y: int) -> bool:
    """True where palms take the swamp: they grow in broad patches, the same in every world size."""
    seed = derive_seed(world_seed, "palm swamps")
    patch = fractal_noise(np.array(region_x / PALMS_SCALE), np.array(region_y / PALMS_SCALE), seed, 2)
    return bool(patch > PALMS_FROM)


def _swamp_character(river: bool, neighbours: list[Biome], palms: bool) -> Character:
    """The character of a swamp region, from what the world says about it.

    The first rule that fits wins: next to the sea or a mangrove it is a ghost
    forest; by a lake a reed sea; deep inside a great swamp, without a river,
    a quaking bog; further in, without a river, a peat swamp; where the jungle
    is its main neighbour a palm swamp or a cypress swamp (palms grow in
    patches); beside grassland a flood plain; beside dry land a reed sea;
    along a river a cypress swamp; else a peat swamp.
    """
    around = set(neighbours)
    swamps = sum(neighbour in SWAMPS for neighbour in neighbours)
    jungles = sum(neighbour in JUNGLES for neighbour in neighbours)
    grass = sum(neighbour in GRASSLANDS for neighbour in neighbours)
    if around & SALT_WATER:
        return Character.GHOST_FOREST
    if Biome.LAKE in around:
        return Character.REED_SEA
    if not river and swamps >= SWAMP_HEART:
        return Character.QUAKING_BOG
    if not river and swamps >= SWAMP_INSIDE:
        return Character.PEAT_SWAMP
    if jungles and jungles >= grass:
        return Character.PALM_SWAMP if palms else Character.CYPRESS_SWAMP
    if grass >= GRASS_AROUND:
        return Character.FLOOD_PLAIN
    if around & DRY_LANDS:
        return Character.REED_SEA
    return Character.CYPRESS_SWAMP if river else Character.PEAT_SWAMP


def _mangrove_character(river: bool, neighbours: list[Biome]) -> Character:
    """The character of a mangrove region, from what the world says about it.

    Nearly every mangrove lies on the coast. The first rule that fits wins:
    with a river through it, a river mouth; beside dry land, salt flats; with
    no other mangrove beside it, or much open sea, a thin tidal fringe; else
    a wide mangrove, a maze of creeks.
    """
    if river:
        return Character.RIVER_MOUTH
    if set(neighbours) & SALT_FLAT_LANDS:
        return Character.SALT_FLATS
    mangroves = sum(neighbour in MANGROVES for neighbour in neighbours)
    if not mangroves or sum(neighbour == Biome.OCEAN for neighbour in neighbours) >= OPEN_SEA:
        return Character.TIDAL_FRINGE
    return Character.CREEK_MAZE


def _jungle_character(
    elevation: float, above_around: float, rainfall: float, river: bool, neighbours: list[Biome], limestone: bool
) -> Character:
    """The character of a jungle region, from what the world says about it.

    The first rule that fits wins: high up it is a cloud forest; with a river
    through it a river jungle; low and very wet, or next to a swamp, a drowned
    forest; on limestone a karst jungle; beside open land a broken jungle (the
    sea does not count: the roof closes right up to the beach); else deep jungle.
    """
    if elevation >= HILL_LEVEL or above_around >= RIDGE_ABOVE:
        return Character.CLOUD_FOREST
    if river:
        return Character.RIVER_JUNGLE
    if above_around <= 0.0 and (rainfall >= DROWNED_RAIN or any(neighbour in WET_LAND for neighbour in neighbours)):
        return Character.DROWNED_FOREST
    if limestone:
        return Character.KARST
    if any(neighbour in OPEN_LAND for neighbour in neighbours):
        return Character.BROKEN_JUNGLE
    return Character.DEEP_JUNGLE


def characters_of_world(world: World) -> np.ndarray:
    """The character of every forest, jungle, swamp and mangrove region of the world, -1 elsewhere. For tools and tests."""
    found = np.full((world.width, world.height), -1, dtype=np.int8)
    kinds = FORESTS | JUNGLES | SWAMPS | MANGROVES
    xs, ys = np.nonzero(np.isin(world.biome, [int(biome) for biome in kinds]))
    for x, y in zip(xs.tolist(), ys.tolist()):
        found[x, y] = int(brief_of(world, x, y).character)
    return found
