"""The seasons: how warm it is right now, and where snow lies.

The land of a region never changes: a forest stays a forest. What changes
through the year is the temperature of the moment. Every region swings
around its own average: a little in the warm south, a lot at the pole.

Water does change with it. Rivers and lakes freeze over where it gets cold
enough and thaw again, and the pack ice on the sea grows in winter and
shrinks in summer (see ``world_in_season``).

Like the sun, nothing here is stored. Everything is worked out from the
world and the time of year.
"""

import dataclasses

import numpy as np

from pyreheart.game.sun import warmth_of_year
from pyreheart.worldgen.biomes import FROZEN_LAKE_BELOW, Biome
from pyreheart.worldgen.generator import latitude_beyond, sea_ice_beyond
from pyreheart.worldgen.world import World

SMALLEST_SWING = 3.0  # degrees between an average day and midsummer at the warm end
LARGEST_SWING = 14.0  # ... and at the pole
SNOW_STARTS_AT = 0.0  # below this temperature snow starts to lie
SNOW_FULL_AT = -5.0  # at this temperature the ground is fully white
WATER_FREEZES_BELOW = FROZEN_LAKE_BELOW  # rivers and lakes freeze over below this temperature
SEA_SWING = 0.5  # the sea warms and cools half as much as the land beside it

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


def frozen_rivers(world: World, year_phase: float) -> np.ndarray:
    """Return a grid that is True where a river is frozen over at this time of year.

    A river freezes region by region: its cold upper reaches can lie under
    ice while it still flows further down.
    """
    return world.river & (temperature_now(world, year_phase) < WATER_FREEZES_BELOW)


def frozen_lakes(world: World, year_phase: float) -> np.ndarray:
    """Return a grid that is True where a lake is frozen over at this time of year.

    A lake freezes or thaws as a whole, by the average temperature over the
    whole lake. So a lake is never half ice and half open water.
    """
    now = temperature_now(world, year_phase)
    frozen = np.zeros(world.lake.shape, dtype=bool)
    for lake in lake_bodies(world.lake):
        frozen[lake] = now[lake].mean() < WATER_FREEZES_BELOW
    return frozen


def lake_bodies(lake: np.ndarray) -> list[np.ndarray]:
    """Return every lake as a grid of its own: True for the regions of that lake.

    Two lake regions belong to the same lake when they touch side to side.
    """
    left = lake.copy()  # the lake regions that are not in a lake of the answer yet
    bodies = []
    for start_x, start_y in zip(*np.nonzero(lake)):
        if not left[start_x, start_y]:
            continue
        body = np.zeros(lake.shape, dtype=bool)
        todo = [(int(start_x), int(start_y))]
        while todo:
            x, y = todo.pop()
            if 0 <= x < lake.shape[0] and 0 <= y < lake.shape[1] and left[x, y]:
                left[x, y] = False
                body[x, y] = True
                todo += [(x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)]
        bodies.append(body)
    return bodies


def sea_ice_now(world: World, xs, ys, year_phase: float) -> np.ndarray:
    """Return where the sea is covered in pack ice at this time of year.

    ``xs`` and ``ys`` are region coordinates as whole numbers and may lie
    outside the world, so the ice can be drawn past the edge of the map
    (see ``sea_ice_beyond``). Halfway through spring and autumn the ice lies
    exactly where the generator put it.
    """
    swing = SEA_SWING * season_swing(latitude_beyond(world, ys))
    return sea_ice_beyond(world, xs, ys, warmer_by=swing * warmth_of_year(year_phase))


def world_in_season(world: World, year_phase: float) -> World:
    """Return the world as it is at this time of year.

    It is the same world, with the same land. Only the water differs: the
    sea is pack ice or open, every lake is frozen or open, and
    ``frozen_river`` tells where the rivers lie under ice. ``world`` itself
    is not changed.
    """
    xs = np.arange(world.width)[:, np.newaxis]
    ys = np.arange(world.height)[np.newaxis, :]
    biome = world.biome.copy()
    sea = np.isin(world.biome, (int(Biome.OCEAN), int(Biome.PACK_ICE)))
    ice = np.broadcast_to(sea_ice_now(world, xs, ys, year_phase), sea.shape)
    biome[sea] = np.where(ice, int(Biome.PACK_ICE), int(Biome.OCEAN))[sea]
    under_ice = frozen_lakes(world, year_phase)
    biome[world.lake] = np.where(under_ice, int(Biome.FROZEN_LAKE), int(Biome.LAKE))[world.lake]
    return dataclasses.replace(
        world, biome=biome, frozen_river=frozen_rivers(world, year_phase)
    )
