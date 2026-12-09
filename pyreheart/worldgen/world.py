"""The World: everything the generator knows about one generated world.

All maps of the world are grids of numbers (numpy arrays) that are indexed as
``[x, y]``: x counts regions from west to east, y from north to south. That is
the same order the screen uses.
"""

from dataclasses import dataclass

import numpy as np

# Heights are numbers from -1.0 (deepest sea) to 1.0 (highest peak).
SEA_LEVEL = 0.0
HILL_LEVEL = 0.30  # land from here up counts as hills
MOUNTAIN_LEVEL = 0.55  # land from here up counts as mountains

# The last part of the continent towards the pole is the polar region, where
# the final act of the game will take place. 0.2 means the last fifth.
POLAR_BAND = 0.2


@dataclass
class World:
    """One generated world."""

    seed: int
    width: int  # number of regions from west to east
    height: int  # number of regions from north to south
    pole: str  # the cold end of the continent; always "north" (see generator.POLE)
    elevation: np.ndarray  # height of every region, indexed [x, y]
    temperature: np.ndarray  # average temperature in degrees Celsius, [x, y]
    rainfall: np.ndarray  # rain in millimetres per year, [x, y]
    downstream: np.ndarray  # which way water flows on: see DIRECTIONS in water.py, [x, y]
    flow: np.ndarray  # how much water passes through every region, [x, y]
    river: np.ndarray  # True where a river runs, [x, y]
    lake: np.ndarray  # True where a lake lies, [x, y]
    biome: np.ndarray  # the kind of landscape: a number of Biome in biomes.py, [x, y]
    delta: np.ndarray  # True where the great jungle river meets the sea: its delta, [x, y]
    mountain_pass: np.ndarray  # True where a pass leads through the mountains, [x, y]
    # True where a river is frozen over, [x, y]. A newly generated world has
    # no river ice: it shows an average day. The ice comes with the season
    # (see ``world_in_season`` in game/seasons.py).
    frozen_river: np.ndarray

    @property
    def land(self) -> np.ndarray:
        """True for every region above sea level."""
        return self.elevation > SEA_LEVEL

    @property
    def latitude(self) -> np.ndarray:
        """How far every region lies towards the pole: 0.0 warm end, 1.0 pole."""
        return latitude_grid(self.width, self.height, self.pole)


def latitude_grid(width: int, height: int, pole: str) -> np.ndarray:
    """Return the latitude (0.0 warm end to 1.0 pole) for a grid of this size."""
    rows = (np.arange(height) + 0.5) / height  # 0 at the north edge, 1 at the south
    towards_pole = 1.0 - rows if pole == "north" else rows
    return np.broadcast_to(towards_pole[np.newaxis, :], (width, height))
