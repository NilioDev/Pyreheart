"""The seasons: how warm it is right now, and where snow lies.

The biome of a region never changes: a forest stays a forest. What changes
through the year is the temperature of the moment. Every region swings
around its own average: a little in the warm south, a lot at the pole.

Like the sun, nothing here is stored. Everything is worked out from the
world and the time of year.
"""

import numpy as np

from pyreheart.game.sun import warmth_of_year
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.world import World

SMALLEST_SWING = 3.0  # degrees between an average day and midsummer at the warm end
LARGEST_SWING = 14.0  # ... and at the pole
SNOW_STARTS_AT = 0.0  # below this temperature snow starts to lie
SNOW_FULL_AT = -5.0  # at this temperature the ground is fully white

# The middle of spring, summer, autumn and winter, as phases of the year.
SEASON_MIDDLES = (0.125, 0.375, 0.625, 0.875)

# Land that is ice all year gets no extra snow: it is white already.
ALWAYS_ICE = (Biome.ICE_SHEET, Biome.GLACIER, Biome.SNOW_PEAKS, Biome.FROZEN_LAKE)


def season_swing(latitude):
    """Return how many degrees a place is warmer at midsummer than on average.

    ``latitude`` runs from 0.0 at the warm end to 1.0 at the pole.
    """
    return SMALLEST_SWING + (LARGEST_SWING - SMALLEST_SWING) * latitude


def temperature_now(world: World, year_phase: float) -> np.ndarray:
    """Return the temperature of every region at this time of year, in degrees Celsius."""
    return world.temperature + season_swing(world.latitude) * warmth_of_year(year_phase)


def season_weights(year_phase: float) -> tuple[float, float, float, float]:
    """Return how much spring, summer, autumn and winter each count right now.

    Halfway through a season only that season counts. Between two seasons
    one fades into the next. The four numbers always add up to 1.
    """
    weights = []
    for middle in SEASON_MIDDLES:
        distance = abs((year_phase - middle + 0.5) % 1.0 - 0.5)  # in years, at most 0.5
        weights.append(max(0.0, 1.0 - distance / 0.25))
    total = sum(weights)
    spring, summer, autumn, winter = (weight / total for weight in weights)
    return spring, summer, autumn, winter


def snow_cover(world: World, year_phase: float) -> np.ndarray:
    """Return how much snow lies in every region: 0.0 none, 1.0 fully white.

    Snow lies on land where it freezes. The sea, lakes and the land that is
    ice all year have none.
    """
    cold = SNOW_STARTS_AT - temperature_now(world, year_phase)
    cover = np.clip(cold / (SNOW_STARTS_AT - SNOW_FULL_AT), 0.0, 1.0)
    always_ice = np.isin(world.biome, [int(biome) for biome in ALWAYS_ICE])
    cover[~world.land | world.lake | always_ice] = 0.0
    return cover
