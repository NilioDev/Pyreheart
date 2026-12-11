"""The light on a local map follows the sun: shadows turn and stretch with the hours."""

import numpy as np
import pytest

from pyreheart.game.clock import Clock
from pyreheart.local import generate_forest
from pyreheart.local.forest import ENTERABLE_BIOMES
from pyreheart.render.local_season import SUMMER
from pyreheart.render.local_sun import FIXED_LIGHT, Sun, shade_of_crowns, sun_at
from pyreheart.render.local_view import local_cells
from pyreheart.ui import map_screen
from pyreheart.worldgen import generate_world
from test_whole_fight import screen_in_the_forest

SUMMER_DAY = 46 * 24 * 60  # a day in the middle of summer, in minutes


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


@pytest.fixture(scope="module")
def place(world):
    xs, ys = np.nonzero(np.isin(world.biome, [int(biome) for biome in ENTERABLE_BIOMES]))
    return int(xs[0]), int(ys[0])


def sun_of(world, place, hour, cloud=0.0):
    return sun_at(world, *place, Clock(int(SUMMER_DAY + hour * 60)), cloud)


def test_a_shadow_points_west_in_the_morning_and_east_in_the_evening(world, place):
    morning, evening = sun_of(world, place, 7.0), sun_of(world, place, 17.5)
    assert morning.away[0] < -0.5 and evening.away[0] > 0.5
    assert morning.strength > 0.0 and evening.strength > 0.0


def test_at_noon_the_shadow_is_short_and_points_to_the_pole(world, place):
    assert world.pole == "north"
    morning, noon = sun_of(world, place, 7.0), sun_of(world, place, 12.2)
    assert noon.away[1] < -0.9  # north is up on the map
    assert noon.length < morning.length
    assert noon.up > morning.up


def test_a_shadow_is_one_cell_long_on_the_map_however_the_sun_stands(world, place):
    for hour in (5.5, 7.0, 9.0, 12.2, 15.0, 18.0, 20.0):
        sun = sun_of(world, place, hour)
        if sun.strength > 0.0:
            assert sun.away[0] ** 2 + sun.away[1] ** 2 == pytest.approx(1.0)


def test_at_night_only_the_moon_throws_a_shadow(world, place):
    night = sun_of(world, place, 1.0)
    assert night.strength == 0.0 and night.moon == pytest.approx(1.0)
    # The light of the moon stays in the north-west.
    assert night.light[0] < 0.0 and night.light[1] < 0.0


def test_cloud_makes_the_shadow_faint(world, place):
    clear, closed = sun_of(world, place, 10.0), sun_of(world, place, 10.0, cloud=1.0)
    assert 0.0 < closed.strength < 0.3 * clear.strength


def test_the_shadow_of_a_crown_falls_away_from_the_sun():
    crown = np.zeros((21, 21))
    crown[9:12, 9:12] = 1.0
    to_the_west = Sun((-1.0, 0.0), 4.0, 1.0, 0.3, 0.0)
    shade = shade_of_crowns({(0.8, 7): crown}, to_the_west)
    assert shade[7, 10] < 1.0 and shade[6, 10] < 1.0  # west of the crown: in its shadow
    assert shade[13, 10] == 1.0 and shade[10, 13] == 1.0 and shade[10, 7] == 1.0  # east, south and north: none
    assert shade[5, 10] > shade[8, 10]  # the far end is lighter than the foot
    assert shade.min() >= 0.4  # the ground never turns black


def test_a_small_tree_throws_a_shorter_shadow_than_a_big_one():
    crown = np.zeros((21, 21))
    crown[10, 10] = 1.0
    sun = Sun((1.0, 0.0), 4.0, 1.0, 0.3, 0.0)
    small = shade_of_crowns({(0.8, 3): crown}, sun)
    big = shade_of_crowns({(0.8, 7): crown}, sun)
    assert small[14, 10] == 1.0 and big[14, 10] < 1.0


def test_the_look_of_a_forest_changes_with_the_sun(world, place):
    forest = generate_forest(world, *place)
    morning = local_cells(forest, SUMMER, sun_of(world, place, 7.0))
    evening = local_cells(forest, SUMMER, sun_of(world, place, 17.5))
    assert not np.array_equal(morning.ground, evening.ground)
    assert not np.array_equal(morning.bare_ground, evening.bare_ground)
    # Only the light changes: every tree and every character of the ground stays where it is.
    assert np.array_equal(morning.bare_characters, evening.bare_characters)
    # Without a sun the light is the fixed one, from the north-west.
    assert np.array_equal(local_cells(forest, SUMMER).ground, local_cells(forest, SUMMER, FIXED_LIGHT).ground)


def test_the_screen_works_the_look_out_again_only_when_the_sun_has_moved(monkeypatch):
    screen = screen_in_the_forest()
    game = screen.game
    game.clock = Clock(SUMMER_DAY + 9 * 60)
    made = []
    real = map_screen.local_cells
    monkeypatch.setattr(map_screen, "local_cells", lambda *given: made.append(given[2]) or real(*given))
    screen._local_cells()
    screen._local_cells()
    assert len(made) == 1
    # A few steps later the sun has hardly moved: the look stays.
    game.clock = Clock(SUMMER_DAY + 9 * 60 + 2)
    screen._local_cells()
    assert len(made) == 1
    # Hours later the shadows point another way.
    game.clock = Clock(SUMMER_DAY + 17 * 60)
    screen._local_cells()
    assert len(made) == 2 and made[0].away[0] < 0.0 < made[1].away[0]
