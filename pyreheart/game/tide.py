"""The tide: the sea rises and falls twice a day, and in a mangrove that is felt.

The water goes from low to high and back in TIDE_MINUTES (12 hours and 24
minutes, as on the real coasts), smoothly, as a wave. Low and high water come
at the same hour along the whole coast of a world; every world has its own
hour for it. A local turn is ten seconds, so in a fight the tide stands still.

The level is a number: 0.0 is low tide, 1.0 high tide. What the water covers
at a level is worked out by ``mangrove.at_tide``.
"""

import math

from pyreheart.game.clock import MINUTES_PER_DAY, MINUTES_PER_HOUR, describe_hour
from pyreheart.worldgen.noise import derive_seed

TIDE_MINUTES = 12 * MINUTES_PER_HOUR + 24  # from one high tide to the next
TIDE_MOVES = 0.02  # the map of a mangrove is laid again when the water rose or fell this much


def high_water_at(world_seed: int) -> int:
    """The minute of the first high tide of this world, within the first tide."""
    return derive_seed(world_seed, "tide") % TIDE_MINUTES


def tide_level(minutes: int, world_seed: int) -> float:
    """How high the water stands at this minute of the game: 0.0 at low tide, 1.0 at high tide."""
    phase = (minutes - high_water_at(world_seed)) / TIDE_MINUTES
    return 0.5 + 0.5 * math.cos(2.0 * math.pi * phase)


def tide_rising(minutes: int, world_seed: int) -> bool:
    """True while the water comes in."""
    return (minutes - high_water_at(world_seed)) % TIDE_MINUTES >= TIDE_MINUTES // 2


def next_turn(minutes: int, world_seed: int) -> int:
    """The minute of the next high tide while the water rises, or of the next low tide while it falls."""
    since_high = (minutes - high_water_at(world_seed)) % TIDE_MINUTES
    half = TIDE_MINUTES / 2
    return minutes + round((TIDE_MINUTES if since_high >= half else half) - since_high)


def tide_line(minutes: int, world_seed: int) -> str:
    """One line for the panel: "Tide high at 15:10" while it rises, "Tide low at 21:22" while it falls."""
    when = describe_hour((next_turn(minutes, world_seed) % MINUTES_PER_DAY) / MINUTES_PER_HOUR)
    return f"Tide {'high' if tide_rising(minutes, world_seed) else 'low'} at {when}"
