"""The sun over a local map: where the light comes from, and the shadows the trees throw.

The light on a local map follows the sun of its region:

- The sun rises in the east, stands highest at noon on the side away from
  the pole of the world, and sets in the west. So a shadow points west in the
  morning, towards the pole at noon and east in the evening.
- A low sun throws a long shadow, a high sun a short one. A big tree throws a
  longer shadow than a small one.
- Around sunrise and sunset the shadow fades, and under a closed sky it is
  faint. At night the moon gives a faint shadow that stays in one place.
- A crown is lighter on the side of the sun (see local_view.py).

Like sun.py this uses only + - * / and a square root, so every computer
works out the same light.
"""

import math
from dataclasses import dataclass

import numpy as np

from pyreheart.game.clock import Clock
from pyreheart.game.sun import daylight_now, sunlight, warmth_of_year
from pyreheart.worldgen.world import World

# How long a shadow is, in cells, for the biggest tree: with the sun straight
# overhead it would be NOON_SHADOW, and it grows as the sun sinks, to LONGEST at most.
NOON_SHADOW = 1.3
LONGEST = 5.0
# A small tree is lower, so its shadow is shorter: the share of the length for a crown this many cells wide.
TALL = {3: 0.5, 5: 0.75, 7: 1.0}
SUN_IS_UP_FROM = 0.22  # below this height the shadow fades, to nothing on the horizon
TIP_FADES = 0.5  # the far end of a shadow is this much lighter than its foot
DARKEST = 0.6  # however many shadows fall on a cell, it keeps this much of its colour
DEEPER = 2.0  # every shadow is this many times as dark as the look of its tree says
CLOUD_DIMS = 0.8  # under a closed sky this share of a shadow is gone
# The moon: a faint light that stays in one place.
MOON_TOWARDS = (-0.7071, -0.7071)  # the north-west
MOON_SHADOW = 0.45  # the share of a shadow by day
MOON_SIDE = 0.5  # how much of the light side of a crown is left at night
MOON_REACH = 1.4142  # one cell to the south-east
# How strong the light side of a crown is with the sun high (little: the light falls on top) and low.
SIDE_HIGH, SIDE_LOW = 0.6, 1.0


@dataclass(frozen=True)
class Sun:
    """Where the light comes from on a local map at one moment."""

    away: tuple[float, float]  # the way a shadow of the sun points on the map, one cell long
    length: float  # how many cells long the shadow of the biggest tree is
    strength: float  # 1.0 a full shadow of the sun, 0.0 none
    up: float  # how high the sun stands: 0.0 on the horizon, 1.0 overhead
    moon: float  # 1.0 full night, 0.0 day

    @property
    def light(self) -> tuple[float, float]:
        """Where the light on a crown comes from, and how strong its light side is (the length)."""
        side = self.strength * (SIDE_HIGH + (SIDE_LOW - SIDE_HIGH) * (1.0 - self.up))
        night = self.moon * MOON_SIDE
        return (
            -self.away[0] * side + MOON_TOWARDS[0] * night,
            -self.away[1] * side + MOON_TOWARDS[1] * night,
        )


def sun_at(world: World, x: int, y: int, clock: Clock, cloud: float = 0.0) -> Sun:
    """Return the sun over one region at the moment of the clock. ``cloud`` is how closed the sky is, 0.0 to 1.0."""
    day = daylight_now(world, x, y, clock)
    latitude = float(world.latitude[x, y])
    warmth = warmth_of_year(clock.year_phase)
    daylight, _ = sunlight(clock.hours, latitude, (x + 0.5) / world.width, warmth)
    moon = 1.0 - float(daylight)
    # -1.0 at sunrise, 0.0 when the sun stands highest, +1.0 at sunset.
    along = 2.0 * (clock.hours - day.sunrise) / (day.sunset - day.sunrise) - 1.0
    if not -1.0 < along < 1.0:
        return Sun((1.0, 0.0), LONGEST, 0.0, 0.0, moon)
    arc = 1.0 - along * along
    # In the warm south the noon sun stands almost overhead, near the pole it stays low, lowest in winter.
    noon_height = min(max(0.95 - 0.55 * latitude + 0.2 * warmth * latitude, 0.25), 1.0)
    up = noon_height * arc
    # On the map east is +x and south is +y. The shadow points away from the sun.
    to_pole = -1.0 if world.pole == "north" else 1.0
    away_x, away_y = along, to_pole * arc
    size = math.sqrt(away_x * away_x + away_y * away_y)
    share = min(up / SUN_IS_UP_FROM, 1.0)
    strength = share * share * (3.0 - 2.0 * share) * (1.0 - CLOUD_DIMS * cloud)
    return Sun((away_x / size, away_y / size), min(LONGEST, NOON_SHADOW / max(up, 0.01)), strength, up, moon)


def _moved(mask: np.ndarray, by_x: int, by_y: int) -> np.ndarray:
    """The grid moved a whole number of cells; what comes in over the edge is empty."""
    out = np.zeros_like(mask)
    width, height = mask.shape
    if abs(by_x) >= width or abs(by_y) >= height:
        return out
    to_x = slice(max(by_x, 0), width + min(by_x, 0))
    to_y = slice(max(by_y, 0), height + min(by_y, 0))
    from_x = slice(max(-by_x, 0), width + min(-by_x, 0))
    from_y = slice(max(-by_y, 0), height + min(-by_y, 0))
    out[to_x, to_y] = mask[from_x, from_y]
    return out


def _shifted(mask: np.ndarray, by_x: float, by_y: float) -> np.ndarray:
    """The grid moved by a part of a cell: every cell gets its share of the four it falls on."""
    whole_x, whole_y = math.floor(by_x), math.floor(by_y)
    part_x, part_y = by_x - whole_x, by_y - whole_y
    out = np.zeros_like(mask)
    for step_x, share_x in ((whole_x, 1.0 - part_x), (whole_x + 1, part_x)):
        for step_y, share_y in ((whole_y, 1.0 - part_y), (whole_y + 1, part_y)):
            if share_x * share_y > 0.0:
                out += share_x * share_y * _moved(mask, step_x, step_y)
    return out


def _thrown(mask: np.ndarray, reach_x: float, reach_y: float) -> np.ndarray:
    """How much of every cell lies in the shadow of the crowns in ``mask``, thrown this far.

    The shadow runs from under the crown to its far end, where it is lighter.
    """
    steps = max(1, math.ceil(math.hypot(reach_x, reach_y) * 2.0))
    cover = np.zeros_like(mask)
    for step in range(steps + 1):
        share = step / steps
        cover = np.maximum(cover, (1.0 - TIP_FADES * share) * _shifted(mask, reach_x * share, reach_y * share))
    return cover


def shade_of_crowns(crowns: dict[tuple[float, int], np.ndarray], sun: Sun) -> np.ndarray:
    """What every cell of the ground keeps of its colour in the shadows of the trees: 1.0 is no shadow.

    ``crowns`` has, for every (share of its colour the ground keeps under
    such a tree, width of its crown), a grid that is 1.0 where such a crown
    hangs.
    """
    shade = None
    for (shadow, reach), mask in crowns.items():
        if shade is None:
            shade = np.ones(mask.shape)
        tall = TALL.get(reach, 1.0)
        shadow = 1.0 - min((1.0 - shadow) * DEEPER, 0.9)
        if sun.strength > 0.0:
            cover = _thrown(mask, sun.away[0] * sun.length * tall, sun.away[1] * sun.length * tall)
            shade *= 1.0 - (1.0 - shadow) * sun.strength * cover
        if sun.moon > 0.0:
            cover = _thrown(mask, -MOON_TOWARDS[0] * MOON_REACH, -MOON_TOWARDS[1] * MOON_REACH)
            shade *= 1.0 - (1.0 - shadow) * sun.moon * MOON_SHADOW * cover
    return np.maximum(shade, DARKEST / DEEPER**0.5)


# The light the look of a map has when nobody says where the sun stands:
# from the north-west, with a shadow one cell to the south-east.
FIXED_LIGHT = Sun((0.7071, 0.7071), MOON_REACH, 0.0, 0.0, 1.0 / MOON_SIDE)
