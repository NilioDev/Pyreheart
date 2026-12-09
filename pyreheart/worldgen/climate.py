"""Layer 2 of the world: how warm and how wet every region is.

Temperature follows two simple facts of the real world: it gets colder
towards the pole, and it gets colder the higher you climb.

Rainfall follows the wind. Air picks up water over the sea and carries it
over land. Where the land rises, the air is pushed up, cools and drops its
water as rain. Behind the mountains the air is dry: that is a *rain shadow*,
and it is why deserts often lie behind mountain ranges.

The wind does not blow the same way everywhere. As on Earth, it comes from
the east in the warm part of the world, from the west in the middle, and from
the east again near the pole.
"""

import numpy as np

from pyreheart.worldgen.grid import distance_from
from pyreheart.worldgen.noise import derive_seed, fractal_noise, smoothstep

# --- Settings. Change these to change the climate of every world. ---

# The continent covers this stretch of a planet, in degrees of latitude
# (0 would be the equator, 90 the pole itself).
WARM_END_DEGREES = 15.0
POLE_END_DEGREES = 85.0

# The temperature at sea level along the continent, in degrees Celsius, as
# (latitude, temperature) with latitude 0.0 at the warm end and 1.0 at the
# pole end. It is 17 degrees or warmer in the south half, which is the warm
# zone of savanna, desert and jungle; the temperate zone lies between 0.505
# and about 0.82. It freezes from 0.89 on, so the frozen land stays one part
# of the world and does not take over. Move that point to grow or shrink it.
SEA_LEVEL_TEMPERATURES = [
    (0.0, 27.0), (0.4, 20.0), (0.505, 17.0), (0.633, 12.0), (0.78, 6.0),
    (0.89, 0.0), (0.95, -8.0), (1.0, -17.0),
]  # fmt: skip
COOLING_WITH_HEIGHT = 20.0  # degrees colder on the highest peak than at sea level

WETTEST_RAINFALL = 2800.0  # millimetres of rain per year, as a scale for the rest
LAND_MOISTURE = 0.6  # how moist air stays far inland (sea air is 1.0)
SEA_RECHARGE = 0.3  # how fast air soaks up water over sea, per region
LAND_SETTLE = 0.08  # how fast air drifts to the inland level, per region
PLAIN_RAIN = 0.55  # share of the air's moisture that falls as rain on flat land
MOUNTAIN_RAIN = 2.2  # extra rain where the land rises, per unit of height climbed
RAIN_SHADOW = 0.6  # how much less it rains where the land drops away
COAST_RAIN = 0.2  # extra rain right at any coast, whatever the wind
COAST_REACH = 5.0  # how many regions inland that extra rain reaches
STEADY_WIND = 0.85  # the main wind blows this share of the time, the opposite the rest

# How wet each belt of latitude is, as (degrees, wetness). In the tropics it
# rains more than anywhere else, also far from the sea, so the jungle runs
# inland. The wet belt reaches up to 30 degrees: the south edge of the map is
# mostly sea, and a jungle that ended sooner would only fit on the tip of the
# land. North of it lies the dry belt, dry enough for a real desert between
# the jungle and the temperate lands.
RAIN_BELTS = [
    (15.0, 1.25), (30.0, 1.125), (35.0, 0.4), (40.0, 0.3), (47.0, 0.75),
    (55.2, 1.0), (62.6, 0.9), (70.0, 0.7), (85.0, 0.45),
]  # fmt: skip


def degrees_of_latitude(latitude) -> np.ndarray:
    """Turn our latitude (0.0 warm end to 1.0 pole) into degrees on a planet."""
    return WARM_END_DEGREES + (POLE_END_DEGREES - WARM_END_DEGREES) * np.asarray(latitude)


def east_wind_share(latitude) -> np.ndarray:
    """Return how much of the wind comes from the east: 1.0 all, 0.0 none (west).

    East wind in the warm part, west wind in the middle, east wind again near
    the pole, with a gradual change in between.
    """
    degrees = degrees_of_latitude(latitude)
    share = 1.0 - smoothstep(28.0, 38.0, degrees) + smoothstep(60.0, 70.0, degrees)
    # The wind is never perfectly steady: some days it blows the other way.
    return np.clip(share, 1.0 - STEADY_WIND, STEADY_WIND)


def generate_temperature(seed: int, elevation: np.ndarray, latitude: np.ndarray) -> np.ndarray:
    """Return the average temperature of every region in degrees Celsius."""
    width, height = elevation.shape
    sea_level = _sea_level_temperature(latitude)
    # Only land above the sea cools with height; the sea surface is level.
    cooling = COOLING_WITH_HEIGHT * np.maximum(elevation, 0.0)
    xs = np.arange(width, dtype=np.float64)[:, np.newaxis] + 0.5
    ys = np.arange(height, dtype=np.float64)[np.newaxis, :] + 0.5
    variation = _temperature_variation(seed, xs, ys)
    return (sea_level - cooling + variation).astype(np.float32)


def sea_temperature(seed: int, xs, ys, latitude) -> np.ndarray:
    """Return the temperature of the sea surface at any spot, also off the map.

    ``xs`` and ``ys`` are the middles of the regions (so 0.5 for the first
    one) and may lie outside the world. On the map itself this gives exactly
    the temperature that ``generate_temperature`` gives for the sea.
    """
    variation = _temperature_variation(seed, xs, ys)
    return (_sea_level_temperature(latitude) + variation).astype(np.float32)


def _temperature_variation(seed: int, xs, ys) -> np.ndarray:
    """A little variation, so the temperature bands are not ruler-straight."""
    return 2.0 * fractal_noise(xs / 14.0, ys / 14.0, derive_seed(seed, "temperature"), 2)


def generate_rainfall(seed: int, elevation: np.ndarray, latitude: np.ndarray) -> np.ndarray:
    """Return the rainfall of every region in millimetres per year."""
    width, height = elevation.shape
    ground = np.maximum(elevation, 0.0).astype(np.float64)
    is_sea = elevation <= 0.0

    from_east = _smooth_between_rows(_rain_from_wind(ground, is_sea, from_west=False))
    from_west = _smooth_between_rows(_rain_from_wind(ground, is_sea, from_west=True))
    east_share = east_wind_share(latitude)
    rain = east_share * from_east + (1.0 - east_share) * from_west
    # Storms and sea breezes bring some rain to every coast, also the sheltered ones.
    rain = rain + COAST_RAIN * (1.0 - smoothstep(0.0, COAST_REACH, distance_from(is_sea)))

    belts = _curve(RAIN_BELTS, degrees_of_latitude(latitude))
    # Cold air holds little water, so it rains and snows less where it is cold.
    cold = np.clip((_sea_level_temperature(latitude) + 35.0) / 40.0, 0.25, 1.0)

    xs = np.arange(width, dtype=np.float64)[:, np.newaxis] + 0.5
    ys = np.arange(height, dtype=np.float64)[np.newaxis, :] + 0.5
    variation = 1.0 + 0.15 * fractal_noise(xs / 9.0, ys / 9.0, derive_seed(seed, "rainfall"), 3)

    millimetres = WETTEST_RAINFALL * rain * belts * cold * variation
    return np.maximum(millimetres, 10.0).astype(np.float32)


def _sea_level_temperature(latitude) -> np.ndarray:
    """Temperature at sea level: warm at the warm end, freezing at the pole."""
    return _curve(SEA_LEVEL_TEMPERATURES, latitude)


def _rain_from_wind(ground: np.ndarray, is_sea: np.ndarray, from_west: bool) -> np.ndarray:
    """Follow the wind across the map and return how much rain falls where.

    The wind crosses the map one column of regions at a time. ``moisture`` is
    how much water the air holds in every row, from 0.0 (dry) to 1.0 (sea air).
    """
    width, height = ground.shape
    columns = range(width) if from_west else range(width - 1, -1, -1)
    moisture = np.ones(height)  # the wind arrives from the open sea
    previous_ground = np.zeros(height)
    rain = np.zeros_like(ground)

    for x in columns:
        # Over sea the air soaks up water; over land it drifts to a drier level.
        level = np.where(is_sea[x], 1.0, LAND_MOISTURE)
        speed = np.where(is_sea[x], SEA_RECHARGE, LAND_SETTLE)
        moisture = moisture + (level - moisture) * speed

        climb = np.maximum(ground[x] - previous_ground, 0.0)
        drop = np.maximum(previous_ground - ground[x], 0.0)
        # Rising land squeezes rain out of the air, at most most of what it holds.
        mountain_rain = np.minimum(moisture * MOUNTAIN_RAIN * climb, moisture * 0.8)
        shadow = 1.0 - RAIN_SHADOW * smoothstep(0.0, 0.08, drop)

        rain[x] = moisture * PLAIN_RAIN * shadow + mountain_rain
        moisture = moisture - mountain_rain
        previous_ground = ground[x]
    return rain


def _smooth_between_rows(values: np.ndarray) -> np.ndarray:
    """Blend every row with the rows just north and south of it.

    The wind is followed row by row, which would leave thin stripes. Real
    weather wanders a little, and this blending stands in for that.
    """
    padded = np.pad(values, ((0, 0), (2, 2)), mode="edge")
    return (
        padded[:, :-4] + 2.0 * padded[:, 1:-3] + 3.0 * padded[:, 2:-2]
        + 2.0 * padded[:, 3:-1] + padded[:, 4:]
    ) / 9.0  # fmt: skip


def _curve(points: list[tuple[float, float]], value) -> np.ndarray:
    """Read a value off a line drawn through ``points``, given as (x, y) pairs."""
    value = np.asarray(value, dtype=np.float64)
    result = np.full(value.shape, points[0][1])
    for (x0, y0), (x1, y1) in zip(points, points[1:]):
        share = np.clip((value - x0) / (x1 - x0), 0.0, 1.0)
        # Past each point, continue from its height along the next stretch.
        result = np.where(value >= x0, y0 + (y1 - y0) * share, result)
    return result
