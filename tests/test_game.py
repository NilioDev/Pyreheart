"""Tests for the rules of the game: the clock, travel and taking turns."""

from collections import deque

import numpy as np
import pytest

from pyreheart.game import Game
from pyreheart.game.clock import (
    DAYS_PER_YEAR,
    MINUTES_PER_DAY,
    Clock,
    describe_duration,
    describe_hour,
)
from pyreheart.game.events import DayBroke, NightFell
from pyreheart.game.game import NIGHT_FALLS, SUN_RISES
from pyreheart.game.sun import (
    DAWN,
    DAY,
    DUSK,
    NIGHT,
    Daylight,
    day_length,
    daylight_at,
    warmth_of_year,
)
from pyreheart.game.travel import (
    HOURS_TO_CROSS,
    BLOCKED_BECAUSE,
    MOUNTAINS_BLOCK,
    can_enter,
    is_mountain_wall,
    minutes_to_cross,
    starting_region,
    walkable,
)
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.grid import STEPS, can_step
from pyreheart.worldgen.world import HILL_LEVEL

SEEDS = range(1, 11)


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


def region_with(world, biome, hills=False, river=False):
    """Find a region of this biome on flat or hilly land, with or without a river."""
    is_hill = (world.elevation >= HILL_LEVEL) & (world.elevation < 0.55)
    found = (world.biome == int(biome)) & (is_hill == hills) & (world.river == river)
    xs, ys = np.nonzero(found)
    assert len(xs), f"world 1 has no such {biome.name}"
    return int(xs[0]), int(ys[0])


def test_clock_starts_in_the_morning_and_rolls_over_at_midnight():
    clock = Clock()
    assert clock.describe() == "Spring, day 1, 08:00"
    clock.advance(15 * 60 + 30)
    assert clock.describe() == "Spring, day 1, 23:30"
    assert clock.hours == 23.5
    clock.advance(45)
    assert (clock.day, clock.hour, clock.minute) == (2, 0, 15)
    assert describe_duration(240) == "4 h"
    assert describe_duration(250) == "4 h 10 min"
    assert describe_duration(50) == "50 min"
    assert describe_hour(6.5) == "06:30" and describe_hour(17.999) == "18:00"


def test_a_year_has_four_seasons_of_thirty_days():
    clock = Clock()
    seen = []
    for _ in range(DAYS_PER_YEAR):
        seen.append((clock.season, clock.day_of_season, clock.year))
        clock.advance(MINUTES_PER_DAY)
    assert seen[0] == ("Spring", 1, 1) and seen[29] == ("Spring", 30, 1)
    assert seen[30] == ("Summer", 1, 1) and seen[60] == ("Autumn", 1, 1)
    assert seen[119] == ("Winter", 30, 1)
    # After the last day of winter the next year begins, in spring again.
    assert (clock.season, clock.day_of_season, clock.year) == ("Spring", 1, 2)
    assert clock.describe_date() == "Spring, day 1" and clock.day == DAYS_PER_YEAR + 1
    assert 0.0 <= clock.year_phase < 0.01


def test_summer_is_warm_and_winter_is_cold():
    assert warmth_of_year(0.375) == 1.0  # halfway through summer
    assert warmth_of_year(0.875) == -1.0  # halfway through winter
    assert abs(warmth_of_year(0.125)) < 1e-9 and abs(warmth_of_year(0.625)) < 1e-9
    # The year is a smooth wave: no day differs much from the day before.
    days = [warmth_of_year(day / DAYS_PER_YEAR) for day in range(DAYS_PER_YEAR + 1)]
    assert max(abs(after - before) for before, after in zip(days, days[1:])) < 0.06


def test_days_are_long_in_the_polar_summer_and_short_in_the_polar_winter():
    # In the warm south the day hardly changes through the year.
    assert day_length(0.0, 1.0) == 13.0 and day_length(0.0, -1.0) == 11.0
    # At the pole it is light for 20 hours at midsummer and for 4 at midwinter.
    assert day_length(1.0, 1.0) == 20.0 and day_length(1.0, -1.0) == 4.0
    assert day_length(0.5, 0.0) == 12.0  # day and night are equal in spring and autumn


def test_the_sun_rises_in_the_east_first(world):
    y = world.height // 2
    west = daylight_at(world, 0, y, year_phase=0.125)
    east = daylight_at(world, world.width - 1, y, year_phase=0.125)
    assert 0.9 < west.sunrise - east.sunrise < 1.0
    assert 0.9 < west.sunset - east.sunset < 1.0
    # Everywhere and all year, the sun rises and sets within the same day.
    for phase in (0.0, 0.375, 0.875):
        for x in (0, world.width - 1):
            for y in (0, world.height - 1):
                sun = daylight_at(world, x, y, phase)
                assert 0.0 < sun.sunrise < sun.sunset < 24.0


def test_a_day_has_dawn_day_dusk_and_night():
    sun = Daylight(sunrise=6.0, sunset=18.0)
    parts = [sun.part_of_day(hour) for hour in (0, 5.5, 6.5, 12, 17.5, 18.5, 23)]
    assert parts == [NIGHT, DAWN, DAWN, DAY, DUSK, DUSK, NIGHT]
    assert not sun.sun_is_up(5.9) and sun.sun_is_up(6.0)
    assert sun.sun_is_up(17.9) and not sun.sun_is_up(18.0)


def test_nightfall_and_sunrise_are_told_once_each():
    game = Game.new(1)
    heard = []
    game.events.subscribe(NightFell, heard.append)
    game.events.subscribe(DayBroke, heard.append)
    assert game.sun_is_up and game.part_of_day == DAY
    for _ in range(24):  # wait a whole day, an hour at a time
        game.wait()
    assert [type(event) for event in heard] == [NightFell, DayBroke]
    told = [message for message in game.messages if message in (NIGHT_FALLS, SUN_RISES)]
    assert told == [NIGHT_FALLS, SUN_RISES]
    assert game.sun_is_up


def test_every_biome_is_either_walkable_or_blocked():
    for biome in Biome:
        assert (biome in HOURS_TO_CROSS) != (biome in BLOCKED_BECAUSE)


def test_water_cannot_be_entered(world):
    sea_x, sea_y = 0, world.height // 2  # the west edge of the map is open sea
    assert not can_enter(world, sea_x, sea_y)
    lake_x, lake_y = (int(values[0]) for values in np.nonzero(world.biome == int(Biome.LAKE)))
    assert not can_enter(world, lake_x, lake_y)
    assert not can_enter(world, -1, 5)  # beyond the edge of the map
    assert can_enter(world, *region_with(world, Biome.FOREST))


def test_rough_country_takes_longer(world):
    grass = minutes_to_cross(world, *region_with(world, Biome.GRASSLAND))
    forest = minutes_to_cross(world, *region_with(world, Biome.FOREST))
    assert grass == 3 * 60 and forest == 4 * 60
    # A pass through the mountains is slow going.
    pass_x, pass_y = (int(values[0]) for values in np.nonzero(world.mountain_pass))
    assert minutes_to_cross(world, pass_x, pass_y) >= 9 * 60
    # Hills and rivers each add time.
    assert minutes_to_cross(world, *region_with(world, Biome.FOREST, hills=True)) == 6 * 60
    assert minutes_to_cross(world, *region_with(world, Biome.FOREST, river=True)) == 5 * 60
    # A diagonal step is a longer way: 1.4 times 3 hours, rounded to 10 minutes.
    assert minutes_to_cross(world, *region_with(world, Biome.GRASSLAND), diagonal=True) == 250


def test_journey_starts_in_the_warm_south_and_can_reach_the_pole():
    for seed in SEEDS:
        world = generate_world(seed)
        x, y = starting_region(world)
        assert can_enter(world, x, y)
        assert y >= world.height * 3 // 4  # in the last quarter, far from the pole
        # Walk the whole world from the start: the pole must be within reach.
        open_land = walkable(world)
        reached = np.zeros_like(open_land)
        reached[x, y] = True
        queue = deque([(x, y)])
        while queue:
            here_x, here_y = queue.popleft()
            for step_x, step_y in STEPS:
                next_x, next_y = here_x + step_x, here_y + step_y
                if can_step(open_land, here_x, here_y, step_x, step_y) and not reached[next_x, next_y]:
                    reached[next_x, next_y] = True
                    queue.append((next_x, next_y))
        assert reached[:, 0].any(), f"seed {seed}: the pole cannot be reached on foot"


def test_a_step_is_one_turn_and_costs_time():
    game = Game.new(1)
    assert game.turn == 0 and game.clock.describe() == "Spring, day 1, 08:00"
    assert game.messages == ["Your journey begins in the jungle."]
    x, y = game.player_x, game.player_y
    step = game.step(0, -1)  # north
    assert step.moved and (game.player_x, game.player_y) == (x, y - 1)
    assert step.minutes == minutes_to_cross(game.world, x, y - 1)
    assert game.turn == 1
    assert game.clock.minutes == 8 * 60 + step.minutes


def test_walking_into_the_sea_costs_nothing():
    game = Game.new(1)
    while game.step(0, 1).moved:  # south, until the coast
        pass
    turn, minutes, place = game.turn, game.clock.minutes, (game.player_x, game.player_y)
    step = game.step(0, 1)
    assert not step.moved and step.minutes == 0
    assert step.message == "The sea blocks the way." == game.messages[-1]
    assert (game.turn, game.clock.minutes) == (turn, minutes)
    assert (game.player_x, game.player_y) == place
    # Bumping into the sea again does not repeat the message.
    count = len(game.messages)
    game.step(0, 1)
    assert len(game.messages) == count


def game_at(world, x, y):
    """A game in which the player stands in the region (x, y)."""
    return Game(world, int(x), int(y))


def test_mountains_are_a_wall(world):
    # Find open land with mountains without a pass straight to the east of it.
    wall = np.zeros_like(walkable(world))
    for x, y in zip(*np.nonzero(world.biome == int(Biome.MOUNTAINS))):
        wall[x, y] = is_mountain_wall(world, x, y)
    before_wall = walkable(world)[:-1, :] & wall[1:, :]
    x, y = (int(values[0]) for values in np.nonzero(before_wall))
    game = game_at(world, x, y)
    step = game.step(1, 0)
    assert not step.moved and step.minutes == 0 and game.turn == 0
    assert step.message == MOUNTAINS_BLOCK == game.messages[-1]
    assert not can_enter(world, x + 1, y)


def test_a_pass_leads_through_the_mountains(world):
    pass_x, pass_y = (int(values[0]) for values in np.nonzero(world.mountain_pass))
    assert can_enter(world, pass_x, pass_y)
    # Step into the pass from a neighbour that can be walked.
    for step_x, step_y in STEPS[:4]:
        x, y = pass_x - step_x, pass_y - step_y
        if can_enter(world, x, y) and not world.mountain_pass[x, y]:
            break
    game = game_at(world, x, y)
    step = game.step(step_x, step_y)
    assert step.moved and (game.player_x, game.player_y) == (pass_x, pass_y)
    assert step.message == "You climb into a mountain pass."


def test_no_squeezing_between_two_mountains():
    # Look in several worlds for a diagonal step with a wall on both sides.
    for seed in SEEDS:
        world = generate_world(seed)
        open_land = walkable(world)
        for x, y in zip(*np.nonzero(open_land[:-1, :-1] & open_land[1:, 1:])):
            if is_mountain_wall(world, x + 1, y) and is_mountain_wall(world, x, y + 1):
                game = game_at(world, x, y)
                step = game.step(1, 1)
                assert not step.moved and step.message == MOUNTAINS_BLOCK
                return
    raise AssertionError("no such corner in these worlds; pick other seeds")


def test_waiting_is_a_turn_of_one_hour():
    game = Game.new(1)
    place = (game.player_x, game.player_y)
    step = game.wait()
    assert not step.moved and step.minutes == 60
    assert game.turn == 1 and game.clock.describe() == "Spring, day 1, 09:00"
    assert (game.player_x, game.player_y) == place


def test_a_new_landscape_is_announced_once():
    game = Game.new(1)
    seen = len(game.messages)
    biomes = [int(game.world.biome[game.player_x, game.player_y])]
    for _ in range(20):
        if game.step(0, -1).moved:
            biomes.append(int(game.world.biome[game.player_x, game.player_y]))
    changes = sum(1 for before, after in zip(biomes, biomes[1:]) if before != after)
    assert changes > 0
    # Nothing is said while the land stays the same, apart from sunrise and nightfall.
    about_land = [message for message in game.messages[seen:] if message not in (NIGHT_FALLS, SUN_RISES)]
    assert len(about_land) == changes
