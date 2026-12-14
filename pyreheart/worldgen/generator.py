"""Generates a whole world from a seed, layer by layer."""

import numpy as np

from pyreheart.worldgen.biomes import generate_biomes, sea_is_frozen
from pyreheart.worldgen.climate import generate_rainfall, generate_temperature, sea_temperature
from pyreheart.worldgen.delta import generate_great_river
from pyreheart.worldgen.elevation import LAND_SHARE, generate_elevation
from pyreheart.worldgen.grid import largest_area_size
from pyreheart.worldgen.noise import derive_seed
from pyreheart.worldgen.passes import generate_passes
from pyreheart.worldgen.water import generate_water
from pyreheart.worldgen.world import MOUNTAIN_LEVEL, POLAR_BAND, World, latitude_grid

# The size of the world map in regions. Chosen from screenshots: long enough
# for a stretched-out continent, and as wide as the map on the screen, so the
# climate belts have room for all the landscapes without a patchwork. Both
# are easy to change here, and will be looked at again once the world gets
# villages and towns: the world must stay densely filled.
DEFAULT_WIDTH = 80
DEFAULT_HEIGHT = 110

# The cold end of the continent. It is always the north, at the top of the
# map: that is how people know maps, so a player sees at a glance that the
# journey runs from the warm south up to the pole. (The layers below still
# take the pole as a setting, but only the north is used and tested.)
POLE = "north"

# What every world must have. A candidate that fails is thrown away and the
# next one is tried, so the player never gets a broken world.
MAX_LAND_SHARE_ERROR = 0.015  # the land share may be this far off its target
MIN_POLAR_LAND_SHARE = 0.4  # at least this share of the polar band is land
MIN_MAIN_CONTINENT_SHARE = 0.8  # the continent holds this share of all land
MIN_MOUNTAIN_SHARE = 0.03  # share of the land that is mountains, at least
MAX_MOUNTAIN_SHARE = 0.2  # ... and at most
MAX_ATTEMPTS = 50


class WorldGenerationError(Exception):
    """Raised when no acceptable world could be made (should never happen)."""


def generate_world(seed: int, width: int = DEFAULT_WIDTH, height: int = DEFAULT_HEIGHT) -> World:
    """Build the world for this seed. The same seed always gives the same world."""
    pole = POLE

    # Layer 1: height. Try candidates until one passes all the checks.
    for attempt in range(MAX_ATTEMPTS):
        elevation = generate_elevation(derive_seed(seed, "elevation", attempt), width, height, pole)
        if not elevation_problems(elevation, pole):
            break
    else:
        raise WorldGenerationError(f"no acceptable world for seed {seed} at {width}x{height}")

    # Layer 2: climate, which follows from the height and the latitude.
    latitude = latitude_grid(width, height, pole)
    climate_seed = _climate_seed(seed)
    temperature = generate_temperature(climate_seed, elevation, latitude)
    rainfall = generate_rainfall(climate_seed, elevation, latitude)

    # Layer 3: water, which follows the rain down the slopes to the sea.
    water = generate_water(derive_seed(seed, "water"), elevation, temperature, rainfall)

    # Layer 4: biomes, the kind of landscape that all of the above adds up to.
    biome = generate_biomes(
        _biome_seed(seed), elevation, temperature, rainfall, water.flow, water.lake, latitude
    )

    # Layer 5: the great river of the jungle, and where it meets the sea.
    great = generate_great_river(
        elevation, biome, water.downstream, water.flow, water.river, water.lake
    )

    # Layer 6: passes, the ways through the mountains.
    mountain_pass = generate_passes(elevation, biome)
    return World(
        seed=seed,
        width=width,
        height=height,
        pole=pole,
        elevation=elevation,
        temperature=temperature,
        rainfall=rainfall,
        downstream=water.downstream,
        flow=water.flow,
        river=great.river,
        lake=water.lake,
        biome=biome,
        delta=great.delta,
        mountain_pass=mountain_pass,
        frozen_river=np.zeros(elevation.shape, dtype=bool),
    )


def world_problems(world: World) -> list[str]:
    """Return what is wrong with a world. An empty list means it is fine."""
    return elevation_problems(world.elevation, world.pole)


def _climate_seed(seed: int) -> int:
    """The seed of layer 2, worked out from the seed of the world."""
    return derive_seed(seed, "climate")


def _biome_seed(seed: int) -> int:
    """The seed of layer 4, worked out from the seed of the world."""
    return derive_seed(seed, "biomes")


def sea_ice_beyond(world: World, xs, ys, warmer_by=0.0) -> np.ndarray:
    """Return where the open sea is covered in pack ice, also beyond the map.

    The world map is a window on a bigger sea. ``xs`` and ``ys`` are region
    coordinates as whole numbers; they may lie outside the world. The answer
    follows the same rules as the pack ice on the map, with the same seeds,
    so the ice runs on past the edge of the map without a seam.

    ``warmer_by`` is how many degrees the sea is warmer than on an average
    day (colder when negative). The seasons use it: in summer the ice
    shrinks, in winter it grows (see ``sea_ice_now`` in game/seasons.py).
    """
    temperature = sea_temperature_beyond(world, xs, ys) + warmer_by
    xs = np.asarray(xs, dtype=np.float64) + 0.5  # the middle of each region
    ys = np.asarray(ys, dtype=np.float64) + 0.5
    return sea_is_frozen(_biome_seed(world.seed), temperature, xs, ys)


def sea_temperature_beyond(world: World, xs, ys) -> np.ndarray:
    """Return the average temperature of the sea surface, also beyond the map.

    ``xs`` and ``ys`` are region coordinates as whole numbers; they may lie
    outside the world. On the map this is the temperature the sea has there.
    """
    latitude = latitude_beyond(world, ys)
    xs = np.asarray(xs, dtype=np.float64) + 0.5  # the middle of each region
    ys = np.asarray(ys, dtype=np.float64) + 0.5
    return sea_temperature(_climate_seed(world.seed), xs, ys, latitude)


def latitude_beyond(world: World, ys) -> np.ndarray:
    """Return how far rows lie towards the pole, also for rows beyond the map.

    ``ys`` are row numbers as whole numbers. The answer runs from 0.0 at the
    warm end to 1.0 at the pole; beyond the map it stays what it is at the edge.
    """
    ys = np.asarray(ys, dtype=np.float64) + 0.5  # the middle of each region
    rows = np.clip(ys / world.height, 0.0, 1.0)  # 0 at the north edge, 1 at the south
    return 1.0 - rows if world.pole == "north" else rows


def elevation_problems(elevation: np.ndarray, pole: str) -> list[str]:
    """Return what is wrong with a height map. An empty list means it is fine."""
    problems = []
    land = elevation > 0.0
    land_cells = int(land.sum())
    if abs(land_cells / land.size - LAND_SHARE) > MAX_LAND_SHARE_ERROR:
        problems.append("too little or too much land")
        return problems

    polar = latitude_grid(*elevation.shape, pole) >= 1.0 - POLAR_BAND
    if int((land & polar).sum()) < MIN_POLAR_LAND_SHARE * int(polar.sum()):
        problems.append("polar region too small")
    if largest_area_size(land) < MIN_MAIN_CONTINENT_SHARE * land_cells:
        problems.append("land is too scattered")
    mountain_cells = int((elevation >= MOUNTAIN_LEVEL).sum())
    if not MIN_MOUNTAIN_SHARE * land_cells <= mountain_cells <= MAX_MOUNTAIN_SHARE * land_cells:
        problems.append("too few or too many mountains")
    return problems
