"""Tests for the seasons: the temperature of the moment, snow, and the look of the map."""

import numpy as np
import pytest

from pyreheart.game.clock import DAYS_PER_SEASON, MINUTES_PER_DAY
from pyreheart.game.seasons import (
    ALWAYS_ICE,
    LARGEST_SWING,
    SMALLEST_SWING,
    frozen_rivers,
    season_swing,
    season_weights,
    snow_cover,
    temperature_now,
)
from pyreheart.render.world_view import terrain_cells
from pyreheart.ui.map_screen import LOCATION_PANEL, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.world import MOUNTAIN_LEVEL

SPRING, SUMMER, AUTUMN, WINTER = 0.125, 0.375, 0.625, 0.875  # the middle of each season
SEEDS = range(1, 11)


@pytest.fixture(scope="module")
def world():
    return generate_world(4)


def test_halfway_a_season_only_that_season_counts():
    assert season_weights(SPRING) == (1.0, 0.0, 0.0, 0.0)
    assert season_weights(SUMMER) == (0.0, 1.0, 0.0, 0.0)
    assert season_weights(AUTUMN) == (0.0, 0.0, 1.0, 0.0)
    assert season_weights(WINTER) == (0.0, 0.0, 0.0, 1.0)
    # On the first day of spring, winter and spring count the same.
    assert season_weights(0.0) == (0.5, 0.0, 0.0, 0.5)
    for day in range(120):
        assert abs(sum(season_weights(day / 120)) - 1.0) < 1e-9


def test_the_pole_swings_much_more_than_the_south(world):
    assert season_swing(0.0) == SMALLEST_SWING and season_swing(1.0) == LARGEST_SWING
    summer = temperature_now(world, SUMMER) - world.temperature
    winter = temperature_now(world, WINTER) - world.temperature
    south, north = world.height - 1, 0
    assert 3.0 < summer[0, south] < 3.2 and 13.8 < summer[0, north] < 14.0
    assert np.allclose(winter, -summer)
    # Halfway through spring and autumn it is an average day everywhere.
    assert np.allclose(temperature_now(world, SPRING), world.temperature)
    assert np.allclose(temperature_now(world, AUTUMN), world.temperature)


def white_share(world, year_phase: float) -> float:
    """The share of the land that is white: under snow, or ice all year."""
    always_ice = np.isin(world.biome, [int(biome) for biome in ALWAYS_ICE])
    white = (snow_cover(world, year_phase) > 0.0) | (always_ice & world.land)
    return float(white.sum() / world.land.sum())


def test_about_a_tenth_of_the_land_is_white_in_summer_and_half_in_winter():
    shares = {
        phase: float(np.mean([white_share(generate_world(seed), phase) for seed in SEEDS]))
        for phase in (SPRING, SUMMER, AUTUMN, WINTER)
    }
    assert 0.06 < shares[SUMMER] < 0.14
    assert 0.18 < shares[SPRING] < 0.28 and shares[SPRING] == shares[AUTUMN]
    assert 0.42 < shares[WINTER] < 0.56


def test_snow_lies_only_on_land_that_is_not_ice_already(world):
    cover = snow_cover(world, WINTER)
    assert cover.min() == 0.0 and cover.max() == 1.0
    assert (cover[~world.land] == 0.0).all() and (cover[world.lake] == 0.0).all()
    assert (cover[world.biome == int(Biome.ICE_SHEET)] == 0.0).all()
    # The jungle never sees snow.
    assert (cover[world.biome == int(Biome.JUNGLE)] == 0.0).all()


def colours_of(world, year_phase, biome, extra=None):
    """The mean text and ground colour of a biome on flat land without water or road."""
    _, text, ground = terrain_cells(world, "biome", year_phase)
    where = (world.biome == int(biome)) & ~world.river & ~world.lake & ~world.mountain_pass
    where &= world.elevation < MOUNTAIN_LEVEL
    if extra is not None:
        where &= extra
    assert where.any()
    return text[where].astype(float).mean(axis=0), ground[where].astype(float).mean(axis=0)


def test_broadleaf_forest_turns_red_in_autumn_and_jungle_stays_green(world):
    snow_free = snow_cover(world, AUTUMN) == 0.0
    summer_text, _ = colours_of(world, SUMMER, Biome.FOREST, snow_free)
    autumn_text, _ = colours_of(world, AUTUMN, Biome.FOREST, snow_free)
    assert autumn_text[0] > 2.0 * summer_text[0]  # much more red
    assert autumn_text[0] > autumn_text[1]  # redder than green
    for biome in (Biome.JUNGLE, Biome.DESERT):
        for season in (SPRING, AUTUMN, WINTER):
            before, after = colours_of(world, SUMMER, biome), colours_of(world, season, biome)
            assert np.allclose(before[0], after[0]) and np.allclose(before[1], after[1])


def test_savanna_is_greener_in_the_wet_season_than_in_the_dry_season(world):
    _, wet = colours_of(world, SUMMER, Biome.SAVANNA)
    _, dry = colours_of(world, WINTER, Biome.SAVANNA)
    assert wet[1] / wet[0] > dry[1] / dry[0]  # more green for every bit of red


def test_snow_whitens_the_ground_and_trees_stay_dark(world):
    deep_snow = snow_cover(world, WINTER) > 0.9
    summer_text, summer_ground = colours_of(world, SUMMER, Biome.TAIGA, deep_snow)
    winter_text, winter_ground = colours_of(world, WINTER, Biome.TAIGA, deep_snow)
    assert winter_ground.mean() > 2.0 * summer_ground.mean()  # white ground
    assert winter_text.mean() < winter_ground.mean() - 60  # dark trees against it


def test_open_rivers_and_passes_look_the_same_in_every_season():
    world = generate_world(15)  # a world with passes
    _, summer_text, _ = terrain_cells(world, "biome", SUMMER)
    _, winter_text, winter_ground = terrain_cells(world, "biome", WINTER)
    _, _, summer_ground = terrain_cells(world, "biome", SUMMER)
    # A river that does not freeze keeps its colour (the ice is in test_ice.py).
    flowing = world.river & ~frozen_rivers(world, WINTER)
    assert flowing.any()
    assert (summer_text[flowing] == winter_text[flowing]).all()
    assert (summer_text[world.mountain_pass] == winter_text[world.mountain_pass]).all()
    assert (summer_ground[world.mountain_pass] == winter_ground[world.mountain_pass]).all()


def test_on_land_the_season_changes_nothing_but_colours(world):
    plain = terrain_cells(world, "biome")
    dry_land = world.land & ~world.lake  # water is another story: it freezes and thaws
    for season in (SPRING, SUMMER, AUTUMN, WINTER):
        characters = terrain_cells(world, "biome", season)[0]
        assert (characters[dry_land] == plain[0][dry_land]).all()  # the same characters
    # The chart views do not know seasons at all.
    for view in ("height", "temperature", "rainfall"):
        for before, after in zip(terrain_cells(world, view), terrain_cells(world, view, WINTER)):
            assert (before == after).all()


def test_the_map_screen_follows_the_season_and_tells_the_temperature_of_the_moment():
    screen = MapScreen(seed=4, weather_number=1)
    game, world = screen.game, screen.world
    console = new_console()
    screen.draw(console)
    spring = screen._cells()
    assert screen._cells() is spring  # worked out once for the day
    game.clock.advance(2 * DAYS_PER_SEASON * MINUTES_PER_DAY)  # to the first day of autumn
    autumn = screen._cells()
    assert (autumn[1] != spring[1]).any()
    # The location panel shows how warm it is now, not on average.
    x, y = game.player_x, game.player_y
    now = round(float(temperature_now(world, game.clock.year_phase)[x, y]))
    screen.draw(console)
    cells = console.rgb[
        LOCATION_PANEL.x : LOCATION_PANEL.x + LOCATION_PANEL.width,
        LOCATION_PANEL.y : LOCATION_PANEL.y + LOCATION_PANEL.height,
    ]
    text = "\n".join("".join(chr(code) for code in row) for row in cells["ch"].T)
    assert f"Temp   {now}°C" in text
