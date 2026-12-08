"""Layer 4 of the world: the biome of every region.

A biome is a kind of landscape: forest, desert, tundra, swamp. It follows
from the layers before it. Temperature decides the zone (polar, cold,
temperate, warm), rainfall decides how lush it is within that zone, and
height and water add mountains, glaciers and wetlands.
"""

from enum import IntEnum

import numpy as np

from pyreheart.worldgen.climate import COOLING_WITH_HEIGHT
from pyreheart.worldgen.grid import distance_from
from pyreheart.worldgen.noise import fractal_noise
from pyreheart.worldgen.world import HILL_LEVEL, MOUNTAIN_LEVEL


class Biome(IntEnum):
    """Every kind of landscape. The number is what is stored in the world."""

    OCEAN = 0
    PACK_ICE = 1
    LAKE = 2
    FROZEN_LAKE = 3
    # Polar: frozen all year.
    ICE_SHEET = 4
    GLACIER = 5
    POLAR_BARRENS = 6
    TUNDRA = 7
    FROZEN_BOG = 8
    # Cold: long winters, short summers.
    TAIGA = 9
    COLD_STEPPE = 10
    BOG = 11
    ALPINE_MEADOW = 12
    # Temperate.
    GRASSLAND = 13
    STEPPE = 14
    FOREST = 15
    DEEP_FOREST = 16
    MARSH = 17
    # Warm.
    DESERT = 18
    SCRUBLAND = 19
    SAVANNA = 20
    JUNGLE = 21
    SWAMP = 22
    # High ground, in any zone.
    MOUNTAINS = 23
    SNOW_PEAKS = 24


BIOME_NAMES = {
    Biome.OCEAN: "Ocean",
    Biome.PACK_ICE: "Pack ice",
    Biome.LAKE: "Lake",
    Biome.FROZEN_LAKE: "Frozen lake",
    Biome.ICE_SHEET: "Ice sheet",
    Biome.GLACIER: "Glacier",
    Biome.POLAR_BARRENS: "Polar barrens",
    Biome.TUNDRA: "Tundra",
    Biome.FROZEN_BOG: "Frozen bog",
    Biome.TAIGA: "Taiga",
    Biome.COLD_STEPPE: "Cold steppe",
    Biome.BOG: "Bog",
    Biome.ALPINE_MEADOW: "Alpine meadow",
    Biome.GRASSLAND: "Grassland",
    Biome.STEPPE: "Steppe",
    Biome.FOREST: "Forest",
    Biome.DEEP_FOREST: "Deep forest",
    Biome.MARSH: "Marsh",
    Biome.DESERT: "Desert",
    Biome.SCRUBLAND: "Scrubland",
    Biome.SAVANNA: "Savanna",
    Biome.JUNGLE: "Jungle",
    Biome.SWAMP: "Swamp",
    Biome.MOUNTAINS: "Mountains",
    Biome.SNOW_PEAKS: "Snow peaks",
}

# --- Settings. Change these to move the borders between the biomes. ---

# The temperature zones, by the average temperature of the year in degrees.
POLAR_BELOW = -9.0  # colder than this: ice
SUBPOLAR_BELOW = -2.0  # colder than this: tundra country
COLD_BELOW = 4.0  # colder than this: taiga country
TEMPERATE_BELOW = 17.0  # colder than this: temperate, warmer: warm

# How dry is dry depends on the heat: warm air dries the ground, so a warm
# region needs more rain than a cool one to stay green. ``moisture`` is the
# rain divided by what the heat takes; below 1.0 the land is short of water.
THIRST_PER_DEGREE = 20.0  # millimetres of rain a year that each degree takes
THIRST_ALWAYS = 140.0  # millimetres of rain a year that any land takes

BARRENS_RAIN = 400.0  # polar land with less rain than this is bare
COLD_STEPPE_RAIN = 420.0  # cold land with less rain than this has no forest
STEPPE_MOISTURE = 1.0  # temperate land below this is steppe
FOREST_RAIN = 650.0  # temperate land with at least this much rain is forest
DEEP_FOREST_RAIN = 1300.0  # ... and with this much it is deep forest
DESERT_MOISTURE = 0.75  # warm land below this is desert
SCRUB_MOISTURE = 1.1  # warm land below this is scrubland
JUNGLE_RAIN = 1000.0  # warm land with at least this much rain is jungle

SNOW_BELOW = -3.0  # mountains colder than this are snow peaks
PACK_ICE_BELOW = -7.0  # sea colder than this is covered in ice
PACK_ICE_RAGGED = 3.0  # degrees by which the edge of the ice wanders in and out
FROZEN_LAKE_BELOW = -2.0  # lakes colder than this are frozen over
ALPINE_ABOVE = 4.0  # high land counts as alpine where the lowland would be this warm

WETLAND_HEIGHT = 0.2  # wetlands only form on low, flat land
WETLAND_FLOW = 25.0  # ... along rivers that carry at least this much water
WETLAND_LAKE_REACH = 2.5  # ... and this close to a lake, in regions


def generate_biomes(
    seed: int,
    elevation: np.ndarray,
    temperature: np.ndarray,
    rainfall: np.ndarray,
    flow: np.ndarray,
    lake: np.ndarray,
) -> np.ndarray:
    """Return the biome of every region, as the numbers of ``Biome``."""
    is_sea = elevation <= 0.0
    moisture = rainfall / (THIRST_PER_DEGREE * np.maximum(temperature, 0.0) + THIRST_ALWAYS)

    polar = temperature < POLAR_BELOW
    subpolar = ~polar & (temperature < SUBPOLAR_BELOW)
    cold = ~polar & ~subpolar & (temperature < COLD_BELOW)
    temperate = (temperature >= COLD_BELOW) & (temperature < TEMPERATE_BELOW)
    warm = temperature >= TEMPERATE_BELOW

    # Each rule paints over the ones before it, so the order matters: first
    # the common biome of a zone, then the drier and wetter ones.
    rules = [
        (polar, Biome.ICE_SHEET),
        (subpolar, Biome.TUNDRA),
        (subpolar & (rainfall < BARRENS_RAIN), Biome.POLAR_BARRENS),
        (cold, Biome.TAIGA),
        (cold & (rainfall < COLD_STEPPE_RAIN), Biome.COLD_STEPPE),
        (temperate, Biome.GRASSLAND),
        (temperate & (moisture < STEPPE_MOISTURE), Biome.STEPPE),
        (temperate & (rainfall >= FOREST_RAIN), Biome.FOREST),
        (temperate & (rainfall >= DEEP_FOREST_RAIN), Biome.DEEP_FOREST),
        (warm, Biome.SAVANNA),
        (warm & (moisture < SCRUB_MOISTURE), Biome.SCRUBLAND),
        (warm & (moisture < DESERT_MOISTURE), Biome.DESERT),
        (warm & (rainfall >= JUNGLE_RAIN), Biome.JUNGLE),
    ]

    # Wetlands: low land that a large river or a lake keeps soaked.
    low = ~is_sea & (elevation < WETLAND_HEIGHT)
    soaked = low & ((flow >= WETLAND_FLOW) | (distance_from(lake) <= WETLAND_LAKE_REACH))
    rules += [
        (soaked & subpolar, Biome.FROZEN_BOG),
        (soaked & cold, Biome.BOG),
        (soaked & temperate, Biome.MARSH),
        (soaked & warm, Biome.SWAMP),
    ]

    # High ground. Alpine meadows are cold because they lie high, not because
    # they lie near the pole: down in the lowland below them it is mild.
    high = elevation >= HILL_LEVEL
    lowland_temperature = temperature + COOLING_WITH_HEIGHT * np.maximum(elevation, 0.0)
    alpine = high & (subpolar | cold) & (lowland_temperature >= ALPINE_ABOVE)
    mountains = elevation >= MOUNTAIN_LEVEL
    rules += [
        (alpine, Biome.ALPINE_MEADOW),
        (mountains, Biome.MOUNTAINS),
        (mountains & (temperature < SNOW_BELOW), Biome.SNOW_PEAKS),
        (high & polar, Biome.GLACIER),
    ]

    # Water comes last, so nothing paints over it.
    width, height = elevation.shape
    xs = np.arange(width, dtype=np.float64)[:, np.newaxis] + 0.5
    ys = np.arange(height, dtype=np.float64)[np.newaxis, :] + 0.5
    rules += [
        (lake, Biome.LAKE),
        (lake & (temperature < FROZEN_LAKE_BELOW), Biome.FROZEN_LAKE),
        (is_sea, Biome.OCEAN),
        (is_sea & sea_is_frozen(seed, temperature, xs, ys), Biome.PACK_ICE),
    ]

    biome = np.zeros(elevation.shape, dtype=np.int8)
    for where, kind in rules:
        biome[where] = int(kind)
    return biome


def sea_is_frozen(seed: int, temperature, xs, ys) -> np.ndarray:
    """Return where sea of this temperature is covered in pack ice.

    The edge of the ice is ragged, not a straight line across the map.
    ``xs`` and ``ys`` are the middles of the regions and may lie outside the
    world, so the ice can be continued beyond the edge of the map.
    """
    ragged = fractal_noise(xs / 6.0, ys / 6.0, seed, 3)
    return temperature + PACK_ICE_RAGGED * ragged < PACK_ICE_BELOW
