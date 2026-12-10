"""How wet the ground is: it soaks up the rain and dries again afterwards.

Wetness runs from 0.0 (dry) to 1.0 (soaked). It rises while it rains, the
faster the harder it rains, and falls again once the rain stops. Sun,
warmth and wind dry the ground faster; at night, in the cold and under
heavy cloud it stays wet for longer. Snow and frost do not make it wet.

Like the weather, wetness is not stored. It follows from the weather of the
last hours, which can always be worked out again from the weather number
and the clock (see weather.py). So a saved game needs nothing extra.

On a local map wetness shows as darker ground and puddles (see
render/local_weather.py). For now it is only a look.
"""

import numpy as np

from pyreheart.game.clock import MINUTES_PER_HOUR, Clock
from pyreheart.game.sun import sunlight, warmth_of_year
from pyreheart.game.weather import GALE_FROM, weather_now
from pyreheart.worldgen.world import World

HOURS_LOOKED_BACK = 24  # rain longer ago than this has dried up in any weather
SOAKS_PER_HOUR = 0.6  # in an hour of pouring rain the ground gets this much of the way to soaked
# How much wetness dries away in an hour: always a little, more in the sun,
# in warmth and in the wind; under heavy cloud less.
DRIES_PER_HOUR = 0.03
DRIES_IN_SUN = 0.05
DRIES_IN_WARMTH = 0.002  # per degree above 0 °C
DRIES_IN_WIND = 0.04  # at the wind speed of a gale
CLOUD_KEEPS_WET = 0.5  # full cloud slows the drying by this share


def wetness_at(world: World, weather_number: int, clock: Clock, x: int, y: int) -> float:
    """Return how wet the ground of region (x, y) is at this moment, from 0.0 to 1.0."""
    latitude = float(world.latitude[x, y])
    eastness = (x + 0.5) / world.width
    wet = 0.0
    for hours_ago in range(HOURS_LOOKED_BACK, -1, -1):
        moment = Clock(max(0, clock.minutes - hours_ago * MINUTES_PER_HOUR))
        weather = weather_now(world, weather_number, moment, first_column=x, first_row=y, width=1, height=1)
        rain = float(weather.rain[0, 0])
        temperature = float(weather.temperature[0, 0])
        if rain > 0.0 and not bool(weather.snowing[0, 0]):
            wet += (1.0 - wet) * rain * SOAKS_PER_HOUR
        elif temperature > 0.0:
            daylight, _ = sunlight(moment.hours, latitude, eastness, warmth_of_year(moment.year_phase))
            drying = (
                DRIES_PER_HOUR
                + DRIES_IN_SUN * float(daylight)
                + DRIES_IN_WARMTH * temperature
                + DRIES_IN_WIND * min(float(weather.wind_speed[0, 0]) / GALE_FROM, 1.0)
            )
            drying *= 1.0 - CLOUD_KEEPS_WET * float(weather.cloud[0, 0])
            wet = max(0.0, wet - drying)
    return float(np.clip(wet, 0.0, 1.0))

