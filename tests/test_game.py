"""Tests for the rules of the game: the clock, travel and taking turns."""

from collections import deque

import numpy as np
import pytest

from pyreheart.game import Game
from pyreheart.game.clock import Clock, describe_duration
from pyreheart.game.travel import (
    HOURS_TO_CROSS,
    BLOCKED_BECAUSE,
    can_enter,
    minutes_to_cross,
    starting_region,
    walkable,
)
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome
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
    assert clock.describe() == "Day 1, 08:00"
    clock.advance(15 * 60 + 30)
    assert clock.describe() == "Day 1, 23:30"
    clock.advance(45)
    assert (clock.day, clock.hour, clock.minute) == (2, 0, 15)
    assert describe_duration(240) == "4 h"
    assert describe_duration(250) == "4 h 10 min"
    assert describe_duration(50) == "50 min"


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
    mountains = minutes_to_cross(world, *region_with(world, Biome.MOUNTAINS))
    assert grass == 3 * 60 and forest == 4 * 60 and mountains == 9 * 60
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
            for step_x in (-1, 0, 1):
                for step_y in (-1, 0, 1):
                    next_x, next_y = here_x + step_x, here_y + step_y
                    inside = 0 <= next_x < world.width and 0 <= next_y < world.height
                    if inside and open_land[next_x, next_y] and not reached[next_x, next_y]:
                        reached[next_x, next_y] = True
                        queue.append((next_x, next_y))
        assert reached[:, 0].any(), f"seed {seed}: the pole cannot be reached on foot"


def test_a_step_is_one_turn_and_costs_time():
    game = Game.new(1)
    assert game.turn == 0 and game.clock.describe() == "Day 1, 08:00"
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


def test_waiting_is_a_turn_of_one_hour():
    game = Game.new(1)
    place = (game.player_x, game.player_y)
    step = game.wait()
    assert not step.moved and step.minutes == 60
    assert game.turn == 1 and game.clock.describe() == "Day 1, 09:00"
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
    assert len(game.messages) - seen == changes  # nothing is said while the land stays the same
