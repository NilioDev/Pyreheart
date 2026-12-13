"""Count how often every kind of weather occurs, per climate zone, over a whole year.

Run it to judge whether the weather feels natural:

    python tools/weather_census.py            # seed 4, weather number 1
    python tools/weather_census.py 7 3        # seed 7, weather number 3
    python tools/weather_census.py 7 3 3      # the same, looking only every third hour (faster)

For every zone it prints two tables. The first gives the share of all hours
of the year on which a region of that zone has each kind of weather. The
second gives on how many days out of a year of 365 a region has it for at
least an hour, which is how the weather of the real world is usually counted
("thunderstorm days", "fog days").
"""

import sys

import numpy as np

from pyreheart.game.clock import DAYS_PER_YEAR, HOURS_PER_DAY
from pyreheart.game.seasons import world_in_season
from pyreheart.game.weather import weather_at
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.generator import latitude_beyond

# What counts as "having" a kind of weather: the strength from which it is clearly seen on the map.
KINDS = {
    "rain": lambda w: (w.rain > 0.2) & ~w.snowing,
    "snow": lambda w: (w.rain > 0.15) & w.snowing,
    "thunder": lambda w: w.thunder,
    "hail": lambda w: w.hail & (w.rain > 0.0) & ~w.snowing,
    "mist": lambda w: w.mist > 0.3,
    "storm": lambda w: w.gale > 0.45,
    "full storm": lambda w: w.gale > 0.8,
    "blizzard": lambda w: w.blizzard > 0.3,
    "sandstorm": lambda w: w.sandstorm > 0.3,
    "overcast": lambda w: w.cloud > 0.6,
    "lights": lambda w: w.aurora > 0.3,
}


def zones_of(world) -> dict[str, np.ndarray]:
    """Return the climate zones of a world: for each a grid that is True on its regions."""
    biome = world.biome
    latitude = latitude_beyond(world, np.arange(world.height)[np.newaxis, :]) + 0.0 * biome

    def of(*kinds: Biome) -> np.ndarray:
        return np.isin(biome, [int(kind) for kind in kinds])

    sea = of(Biome.OCEAN, Biome.PACK_ICE)
    polar = of(Biome.ICE_SHEET, Biome.GLACIER, Biome.POLAR_BARRENS, Biome.TUNDRA, Biome.FROZEN_BOG)
    cold = of(Biome.TAIGA, Biome.COLD_STEPPE, Biome.BOG, Biome.ALPINE_MEADOW)
    temperate = of(Biome.GRASSLAND, Biome.STEPPE, Biome.FOREST, Biome.DEEP_FOREST, Biome.MARSH,
                   Biome.HEATH, Biome.MAQUIS)
    dry = of(Biome.DESERT, Biome.SCRUBLAND)
    wet = of(Biome.JUNGLE, Biome.SWAMP, Biome.MANGROVE)
    return {
        "polar land": polar,
        "cold land": cold,
        "temperate land": temperate,
        "desert and scrub": dry,
        "savanna": of(Biome.SAVANNA),
        "jungle and swamp": wet,
        "all land": world.land,
        "sea, warm third": sea & (latitude < 1 / 3),
        "sea, middle third": sea & (latitude >= 1 / 3) & (latitude < 2 / 3),
        "sea, cold third": sea & (latitude >= 2 / 3),
    }


def census(seed: int, weather_number: int, every: int = 1) -> tuple[dict, dict, dict]:
    """Return per kind of weather the share of the hours and of the days on which every region has it.

    ``every`` is the number of hours between two looks at the weather: 1 is
    exact, 3 is three times as fast and close enough to compare two versions.
    """
    world = generate_world(seed)
    hours_with = {kind: np.zeros(world.land.shape) for kind in KINDS}
    days_with = {kind: np.zeros(world.land.shape) for kind in KINDS}
    for day in range(DAYS_PER_YEAR):
        year_phase = (day + 0.5) / DAYS_PER_YEAR
        today = world_in_season(world, year_phase)
        seen_today = {kind: np.zeros(world.land.shape, dtype=bool) for kind in KINDS}
        for hour in range(0, HOURS_PER_DAY, every):
            weather = weather_at(today, weather_number, day * HOURS_PER_DAY + hour, year_phase)
            for kind, has in KINDS.items():
                there = has(weather)
                hours_with[kind] += there
                seen_today[kind] |= there
        for kind in KINDS:
            days_with[kind] += seen_today[kind]
    hours_in_year = DAYS_PER_YEAR * len(range(0, HOURS_PER_DAY, every))
    return (
        {kind: grid / hours_in_year for kind, grid in hours_with.items()},
        {kind: grid / DAYS_PER_YEAR for kind, grid in days_with.items()},
        zones_of(world),
    )


def main() -> None:
    seed = int(sys.argv[1]) if len(sys.argv) > 1 else 4
    weather_number = int(sys.argv[2]) if len(sys.argv) > 2 else 1
    every = int(sys.argv[3]) if len(sys.argv) > 3 else 1
    share_of_hours, share_of_days, zones = census(seed, weather_number, every)
    print(f"Seed {seed}, weather number {weather_number}")
    for title, shares, scale, unit in (
        ("Share of all hours, in percent", share_of_hours, 100.0, "{:6.1f}"),
        ("Days with at least an hour of it, out of 365", share_of_days, 365.0, "{:6.0f}"),
    ):
        print(f"\n{title}")
        print(" " * 18 + "".join(f"{kind[:10]:>11}" for kind in KINDS))
        for zone, where in zones.items():
            if not where.any():
                continue
            numbers = "".join("     " + unit.format(scale * shares[kind][where].mean()) for kind in KINDS)
            print(f"{zone:<18}{numbers}")


if __name__ == "__main__":
    main()
