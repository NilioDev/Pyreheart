"""Travel on the world map: where the player can walk and how long it takes.

A region of the world map is a large piece of land; crossing one on foot
takes hours. How many depends on the landscape: open grassland is quick,
a swamp is slow. Open water cannot be crossed at all, and mountains are a
wall: the only way through them is a mountain pass.

Ice makes a difference. A frozen lake can be walked, an open lake cannot,
and a frozen river is no obstacle. Which water is frozen depends on the
season, so the game asks these rules about the world of today
(see ``world_in_season`` in seasons.py).
"""

import numpy as np

from pyreheart.game.clock import MINUTES_PER_HOUR
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.grid import walking_areas
from pyreheart.worldgen.passes import mountain_wall
from pyreheart.worldgen.world import HILL_LEVEL, MOUNTAIN_LEVEL, World

# Hours it takes to cross one region on foot, for every biome that can be
# walked. These are first guesses, to be tuned by playing. Mountains and snow
# peaks can only be crossed where a pass runs; their hours are for the pass.
HOURS_TO_CROSS = {
    Biome.GRASSLAND: 3, Biome.STEPPE: 3, Biome.SAVANNA: 3, Biome.COLD_STEPPE: 3,
    Biome.HEATH: 3,
    Biome.FOREST: 4, Biome.SCRUBLAND: 4, Biome.MAQUIS: 4, Biome.TUNDRA: 4, Biome.POLAR_BARRENS: 4,
    Biome.FROZEN_LAKE: 4,
    Biome.TAIGA: 5, Biome.DESERT: 5, Biome.ALPINE_MEADOW: 5,
    Biome.DEEP_FOREST: 6, Biome.ICE_SHEET: 6, Biome.FROZEN_BOG: 6,
    Biome.JUNGLE: 7, Biome.MARSH: 7, Biome.BOG: 7,
    Biome.SWAMP: 8, Biome.MANGROVE: 8,
    Biome.MOUNTAINS: 9, Biome.GLACIER: 10, Biome.SNOW_PEAKS: 12,
}  # fmt: skip
HILLS_EXTRA_HOURS = 2  # hills slow you down, whatever grows on them
RIVER_EXTRA_HOURS = 1  # a river has to be waded or swum across, unless it is frozen
DIAGONAL_FACTOR = 1.4  # a diagonal step is a longer way than a straight one
ROUND_TO_MINUTES = 10  # travel times are rounded to neat numbers

# Why a region cannot be entered, for the biomes that are missing above.
BLOCKED_BECAUSE = {
    Biome.OCEAN: "The sea blocks the way.",
    Biome.PACK_ICE: "Broken pack ice blocks the way.",
    Biome.LAKE: "The lake blocks the way.",
}
OFF_THE_MAP = "Only open sea lies that way."
MOUNTAINS_BLOCK = "Too steep to climb. Find a pass."


def in_world(world: World, x: int, y: int) -> bool:
    """True when (x, y) is a region of the world map."""
    return 0 <= x < world.width and 0 <= y < world.height


def blocked_because(world: World, x: int, y: int) -> str | None:
    """Return why a region cannot be entered, or None when it can."""
    if not in_world(world, x, y):
        return OFF_THE_MAP
    if is_mountain_wall(world, x, y):
        return MOUNTAINS_BLOCK
    return BLOCKED_BECAUSE.get(Biome(int(world.biome[x, y])))


def is_mountain_wall(world: World, x: int, y: int) -> bool:
    """True when this region is mountains without a pass."""
    return bool(mountain_wall(world.biome[x, y]) and not world.mountain_pass[x, y])


def step_blocked_because(world: World, x: int, y: int, step_x: int, step_y: int) -> str | None:
    """Return why a step from the region (x, y) cannot be taken, or None when it can.

    ``step_x`` and ``step_y`` are -1, 0 or 1. The region stepped into must be
    open. A diagonal step also needs room: it cannot squeeze between two
    closed regions that touch corner to corner, or a range of mountains
    drawn diagonally would not be a wall.
    """
    reason = blocked_because(world, x + step_x, y + step_y)
    if reason is not None or step_x == 0 or step_y == 0:
        return reason
    beside = blocked_because(world, x + step_x, y)
    above = blocked_because(world, x, y + step_y)
    if beside is None or above is None:
        return None
    # Mountains are the reason worth telling when they are one of the two.
    return MOUNTAINS_BLOCK if MOUNTAINS_BLOCK in (beside, above) else beside


def can_enter(world: World, x: int, y: int) -> bool:
    """True when the player can walk into this region."""
    return blocked_because(world, x, y) is None


def minutes_to_cross(world: World, x: int, y: int, diagonal: bool = False) -> int:
    """Return how many minutes it takes to walk into and across a region."""
    biome = Biome(int(world.biome[x, y]))
    hours = HOURS_TO_CROSS[biome]
    if HILL_LEVEL <= float(world.elevation[x, y]) < MOUNTAIN_LEVEL:
        hours += HILLS_EXTRA_HOURS
    if world.river[x, y] and not world.frozen_river[x, y]:
        hours += RIVER_EXTRA_HOURS
    minutes = hours * MINUTES_PER_HOUR * (DIAGONAL_FACTOR if diagonal else 1.0)
    return int(round(minutes / ROUND_TO_MINUTES)) * ROUND_TO_MINUTES


def walkable(world: World) -> np.ndarray:
    """Return a grid that is True for every region the player can enter."""
    blocked = [int(biome) for biome in BLOCKED_BECAUSE]
    wall = mountain_wall(world.biome) & ~world.mountain_pass
    return ~np.isin(world.biome, blocked) & ~wall


def nearest_open_region(world: World, x: int, y: int) -> tuple[int, int]:
    """Return the region closest to (x, y) that the player can enter."""
    open_xs, open_ys = np.nonzero(walkable(world))
    distance = (open_xs - x) ** 2 + (open_ys - y) ** 2
    nearest = int(distance.argmin())
    return int(open_xs[nearest]), int(open_ys[nearest])


def starting_region(world: World) -> tuple[int, int]:
    """Return the region where a new journey begins.

    The journey runs from the warm end of the continent to the pole, so it
    begins as far from the pole as possible: in the largest piece of the
    world that can be walked, on easy lowland, in the row closest to the warm
    end, in the middle of the land that lies in that row.
    """
    areas = walking_areas(walkable(world))
    sizes = np.bincount(areas.ravel())
    sizes[0] = 0  # number 0 is everything that cannot be walked
    mainland = areas == int(sizes.argmax())
    easy = mainland & (world.elevation < HILL_LEVEL) & ~world.river
    rows = np.nonzero(easy.any(axis=0))[0]
    # The pole is in the north (row 0), so the warm end is the last row.
    row = int(rows.max() if world.pole == "north" else rows.min())
    columns = np.nonzero(easy[:, row])[0]
    return int(columns[len(columns) // 2]), row
