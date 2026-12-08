"""Generates a whole world from a seed, layer by layer."""

import numpy as np

from pyreheart.worldgen.elevation import generate_elevation
from pyreheart.worldgen.grid import largest_area_size
from pyreheart.worldgen.noise import derive_seed, hash01
from pyreheart.worldgen.world import MOUNTAIN_LEVEL, POLAR_BAND, World

# The size of the world map in regions. Chosen from screenshots: long enough
# for a stretched-out continent, wide enough to fill the screen nicely. Both
# are easy to change here, and will be looked at again once the world gets
# villages and towns: the world must stay densely filled.
DEFAULT_WIDTH = 64
DEFAULT_HEIGHT = 88

# What every world must have. A candidate that fails is thrown away and the
# next one is tried, so the player never gets a broken world.
MIN_LAND_SHARE = 0.25  # at least this share of the map is land
MIN_POLAR_LAND_SHARE = 0.4  # at least this share of the polar band is land
MIN_MAIN_CONTINENT_SHARE = 0.8  # the continent holds this share of all land
MIN_MOUNTAIN_SHARE = 0.03  # share of the land that is mountains, at least
MAX_MOUNTAIN_SHARE = 0.2  # ... and at most
MAX_ATTEMPTS = 50


class WorldGenerationError(Exception):
    """Raised when no acceptable world could be made (should never happen)."""


def generate_world(seed: int, width: int = DEFAULT_WIDTH, height: int = DEFAULT_HEIGHT) -> World:
    """Build the world for this seed. The same seed always gives the same world."""
    # The cold end of the continent is north or south, decided by the seed.
    pole = "north" if hash01(derive_seed(seed, "pole"))[0] < 0.5 else "south"

    for attempt in range(MAX_ATTEMPTS):
        elevation = generate_elevation(derive_seed(seed, "elevation", attempt), width, height, pole)
        world = World(seed=seed, width=width, height=height, pole=pole, elevation=elevation)
        if not world_problems(world):
            return world
    raise WorldGenerationError(f"no acceptable world for seed {seed} at {width}x{height}")


def world_problems(world: World) -> list[str]:
    """Return what is wrong with a world. An empty list means it is fine."""
    problems = []
    land = world.land
    land_cells = int(land.sum())
    if land_cells < MIN_LAND_SHARE * land.size:
        problems.append("too little land")
        return problems

    polar = world.latitude >= 1.0 - POLAR_BAND
    if int((land & polar).sum()) < MIN_POLAR_LAND_SHARE * int(polar.sum()):
        problems.append("polar region too small")
    if largest_area_size(land) < MIN_MAIN_CONTINENT_SHARE * land_cells:
        problems.append("land is too scattered")
    mountain_cells = int((world.elevation >= MOUNTAIN_LEVEL).sum())
    if not MIN_MOUNTAIN_SHARE * land_cells <= mountain_cells <= MAX_MOUNTAIN_SHARE * land_cells:
        problems.append("too few or too many mountains")
    return problems
