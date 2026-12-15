"""Tests for the tide: it rises and falls with the clock, and in a mangrove the water comes and goes."""

import numpy as np
import pytest

from pyreheart.game.clock import Clock
from pyreheart.game.creatures import WOLF, Creature
from pyreheart.game.game import Game
from pyreheart.game.tide import TIDE_MINUTES, high_water_at, next_turn, tide_level, tide_line, tide_rising
from pyreheart.local.local_map import Ground
from pyreheart.ui.map_screen import MapScreen

CREEK_MAZE = (55, 84)  # world 10


def test_the_tide_goes_from_low_to_high_and_back_twice_a_day():
    high = high_water_at(10)
    assert tide_level(high, 10) == pytest.approx(1.0)
    assert tide_level(high + TIDE_MINUTES // 2, 10) == pytest.approx(0.0)
    assert tide_level(high + TIDE_MINUTES, 10) == pytest.approx(1.0)
    assert TIDE_MINUTES == 744  # 12 hours 24 minutes
    assert not tide_rising(high + 60, 10) and tide_rising(high + TIDE_MINUTES // 2 + 60, 10)
    assert next_turn(high + 60, 10) == high + TIDE_MINUTES // 2  # falling: the next low tide
    assert next_turn(high - 60, 10) == high  # rising: the next high tide
    assert tide_line(high - 60, 10).startswith("Tide high at ") and tide_line(high + 60, 10).startswith("Tide low at ")
    assert len(tide_line(high - 60, 10)) <= 18  # it fits in the panel


def game_at(minute, monsters=()):
    game = Game.new(10, weather_number=1)
    game.clock = Clock(minute)
    game.player_x, game.player_y = CREEK_MAZE
    game.enter_region()
    for monster in list(game.monsters):
        game.timeline.remove(monster)
    game.monsters.clear()
    for monster in monsters:
        game.add_monster(monster)
    return game


def water_share(game):
    return float(np.isin(game.local.ground, [Ground.SHALLOWS, Ground.DEEP_WATER]).mean())


def test_in_a_mangrove_the_water_comes_in_with_the_tide_and_goes_out_again():
    high = high_water_at(10) + 10 * TIDE_MINUTES
    game = game_at(high - TIDE_MINUTES // 2)  # low tide
    at_low = water_share(game)
    while game.clock.minutes < high:
        game.wait()  # the tide moves while the player waits
    at_high = water_share(game)
    assert at_high > at_low + 0.15
    # Only the water moved: the trees and the ridges stayed.
    trunks = game.local.dry_ground == Ground.TRUNK
    assert (game.local.ground[trunks] == Ground.TRUNK).all()
    assert game.local.ground[game.local.arrival] == Ground.SHELL_RIDGE


def test_nobody_drowns_you_may_wade_out_of_water_the_tide_made_deep_but_not_further_in():
    high = high_water_at(10) + 10 * TIDE_MINUTES
    game = game_at(high)
    local, height = game.local, game.local.tide_height
    deep = np.argwhere((local.ground == Ground.DEEP_WATER) & (height > 0.1) & (height < 0.35))
    for x, y in deep:
        if not (4 < x < local.width - 5 and 4 < y < local.height - 5):
            continue
        out = [(dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)) if height[x + dx, y + dy] > height[x, y] + 0.05]
        deeper = [(dx, dy) for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1))
                  if height[x + dx, y + dy] < height[x, y] - 0.05 and local.ground[x + dx, y + dy] == Ground.DEEP_WATER]  # fmt: skip
        if out and deeper:
            break
    else:
        pytest.fail("no deep cell with a way out and a way further in")
    game.hero.x, game.hero.y = int(x), int(y)
    assert not game.step(*deeper[0]).moved  # further in: no
    assert game.step(*out[0]).moved  # out: yes


def test_a_monster_in_water_the_tide_made_deep_does_not_stop_the_game():
    high = high_water_at(10) + 10 * TIDE_MINUTES
    game = game_at(high - 200)
    local = game.local
    deep_later = np.argwhere(np.isin(local.ground, [Ground.SHALLOWS]) & (local.tide_height < 0.3))
    x, y = (int(value) for value in deep_later[0])
    wolf = Creature(WOLF, x, y)
    game.add_monster(wolf)
    for _ in range(80):
        game.wait()
    assert game.clock.minutes > high - 200


def test_the_panels_tell_the_tide_in_a_mangrove():
    screen = MapScreen(seed=10, weather_number=1)
    screen.game.player_x, screen.game.player_y = CREEK_MAZE
    assert screen._location_lines()[-1].startswith("Tide ")
    screen.game.enter_region()
    assert screen._location_lines()[-1].startswith("Tide ")
