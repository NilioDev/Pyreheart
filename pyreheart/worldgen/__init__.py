"""Builds the world from a seed. Nothing in this package draws anything.

The world is built in layers that each use the layers before them:
height first, then climate, water, biomes, the great river with its delta, and
mountain passes (see DESIGN.md).

The most important promise of this package: the same seed always gives
exactly the same world, on every computer.
"""

from pyreheart.worldgen.generator import generate_world, sea_ice_beyond
from pyreheart.worldgen.world import World

__all__ = ["World", "generate_world", "sea_ice_beyond"]
