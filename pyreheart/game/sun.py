"""The sun: when it rises and sets in every region of the world.

Nothing here is stored. Sunrise and sunset are worked out from three things:
the time of year, how far north a region lies, and how far east.

- The time of year sets the *warmth* of the moment: +1.0 at midsummer and
  -1.0 at midwinter.
- In the warm south the day lasts about 12 hours all year. Towards the pole
  the days get long in summer and short in winter: 20 hours of light at
  midsummer, 4 hours at midwinter.
- The sun comes up in the east first: the east edge of the map sees it an
  hour before the west edge.

Like the world generator, this module only uses + - * / (no sine or cosine),
so every computer works out exactly the same times.
"""

from dataclasses import dataclass

import numpy as np

from pyreheart.game.clock import HOURS_PER_DAY, Clock
from pyreheart.worldgen.world import World

NOON = 12.0
MIDSUMMER = 0.375  # the phase of the year halfway through summer (see Clock.year_phase)
SHORTEST_SWING = 1.0  # hours the day grows and shrinks at the warm end of the world
LONGEST_SWING = 8.0  # ... and at the pole
EAST_IS_EARLIER = 1.0  # hours between sunrise on the east edge and on the west edge
TWILIGHT_HOURS = 1.2  # how long dawn and dusk last, on each side of sunrise and sunset

DAWN, DAY, DUSK, NIGHT = "dawn", "day", "dusk", "night"


def warmth_of_year(year_phase: float) -> float:
    """Return +1.0 at midsummer, -1.0 at midwinter and a smooth wave in between."""
    since_midsummer = (year_phase - MIDSUMMER) % 1.0
    far = abs(since_midsummer - 0.5) * 2.0  # 1.0 at midsummer, 0.0 at midwinter
    smooth = far * far * (3.0 - 2.0 * far)  # eases in and out, like a real season
    return 2.0 * smooth - 1.0


def day_length(latitude, warmth: float):
    """Return the hours of daylight at a latitude (0.0 warm end, 1.0 pole).

    ``latitude`` may be one number or a whole grid of them.
    """
    swing = SHORTEST_SWING + (LONGEST_SWING - SHORTEST_SWING) * latitude * latitude
    return NOON + warmth * swing


def sunlight(hours: float, latitude, eastness, warmth: float) -> tuple[np.ndarray, np.ndarray]:
    """Return how light it is in many places at once, as (daylight, glow).

    ``daylight`` is 1.0 in full day and 0.0 in full night, with a smooth
    twilight in between. ``glow`` is 1.0 where the low sun colours the land
    warm, just after sunrise and just before sunset, and 0.0 elsewhere.
    ``latitude`` and ``eastness`` are grids: 0.0 warm end to 1.0 pole, and
    0.0 west edge to 1.0 east edge.
    """
    length = day_length(np.asarray(latitude, dtype=float), warmth)
    # The time by the sun in each place: the east is ahead of the west.
    local = (hours + (np.asarray(eastness, dtype=float) - 0.5) * EAST_IS_EARLIER) % HOURS_PER_DAY
    sunrise = NOON - length / 2.0
    sunset = NOON + length / 2.0
    rising = _smooth_step(sunrise - TWILIGHT_HOURS, sunrise + TWILIGHT_HOURS, local)
    setting = _smooth_step(sunset - TWILIGHT_HOURS, sunset + TWILIGHT_HOURS, local)
    daylight = rising * (1.0 - setting)
    morning = np.clip(1.0 - np.abs(local - (sunrise + 0.5)) / (TWILIGHT_HOURS * 1.5), 0.0, 1.0)
    evening = np.clip(1.0 - np.abs(local - (sunset - 0.5)) / (TWILIGHT_HOURS * 1.5), 0.0, 1.0)
    glow = np.maximum(morning, evening)
    return daylight, glow * glow * (3.0 - 2.0 * glow)


def _smooth_step(low, high, value) -> np.ndarray:
    """Return 0.0 below ``low``, 1.0 above ``high`` and a smooth rise in between."""
    share = np.clip((value - low) / (high - low), 0.0, 1.0)
    return share * share * (3.0 - 2.0 * share)


@dataclass(frozen=True)
class Daylight:
    """Sunrise and sunset of one region on one day, as hours on the clock."""

    sunrise: float
    sunset: float

    def sun_is_up(self, hours: float) -> bool:
        """True between sunrise and sunset. ``hours`` is the time of day (see Clock.hours)."""
        return self.sunrise <= hours % HOURS_PER_DAY < self.sunset

    def part_of_day(self, hours: float) -> str:
        """Return DAWN, DAY, DUSK or NIGHT for a time of day."""
        hours = hours % HOURS_PER_DAY
        if abs(hours - self.sunrise) < TWILIGHT_HOURS:
            return DAWN
        if abs(hours - self.sunset) < TWILIGHT_HOURS:
            return DUSK
        return DAY if self.sun_is_up(hours) else NIGHT


def daylight_at(world: World, x: int, y: int, year_phase: float) -> Daylight:
    """Return sunrise and sunset in one region at a time of year."""
    latitude = float(world.latitude[x, y])
    length = day_length(latitude, warmth_of_year(year_phase))
    eastness = (x + 0.5) / world.width  # 0.0 on the west edge, 1.0 on the east edge
    local_noon = NOON - (eastness - 0.5) * EAST_IS_EARLIER  # when the sun stands highest here
    return Daylight(local_noon - length / 2.0, local_noon + length / 2.0)


def daylight_now(world: World, x: int, y: int, clock: Clock) -> Daylight:
    """Return sunrise and sunset in one region on the day the clock shows."""
    return daylight_at(world, x, y, clock.year_phase)
