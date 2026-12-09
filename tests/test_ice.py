"""Tests for water that freezes and thaws with the season: rivers, lakes and the pack ice."""

import numpy as np
import pytest
import tcod.console

from pyreheart.game import Game
from pyreheart.game.clock import DAYS_PER_SEASON, MINUTES_PER_DAY
from pyreheart.game.game import ICE_BREAKS
from pyreheart.game.seasons import (
    frozen_lakes,
    frozen_rivers,
    lake_bodies,
    sea_ice_now,
    world_in_season,
)
from pyreheart.game.travel import BLOCKED_BECAUSE, RIVER_EXTRA_HOURS, can_enter, minutes_to_cross
from pyreheart.render.world_view import describe_terrain, draw_world, terrain_cells
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome

SPRING, SUMMER, AUTUMN, WINTER = 0.125, 0.375, 0.625, 0.875  # the middle of each season
SEEDS = range(1, 11)
HALF_A_YEAR = 2 * DAYS_PER_SEASON * MINUTES_PER_DAY


@pytest.fixture(scope="module")
def world():
    return generate_world(4)  # both of its lakes are open in summer and frozen in winter


def pack_ice(world) -> np.ndarray:
    return world.biome == int(Biome.PACK_ICE)


def test_only_the_water_changes_with_the_season(world):
    before = world.biome.copy()
    water = ~world.land | world.lake
    for season in (SPRING, SUMMER, AUTUMN, WINTER):
        today = world_in_season(world, season)
        assert (today.biome[~water] == world.biome[~water]).all()
        assert today.elevation is world.elevation and today.river is world.river
    # The world as it was generated is left alone.
    assert (world.biome == before).all() and not world.frozen_river.any()


def test_the_pack_ice_grows_in_winter_and_shrinks_in_summer():
    for seed in SEEDS:
        world = generate_world(seed)
        summer = pack_ice(world_in_season(world, SUMMER))
        average = pack_ice(world_in_season(world, SPRING))
        winter = pack_ice(world_in_season(world, WINTER))
        # Halfway through spring the ice lies exactly where the generator put it.
        assert (average == pack_ice(world)).all()
        # What is ice in summer is ice all year, and winter only adds to it.
        assert not (summer & ~average).any() and not (average & ~winter).any()
        assert summer.sum() < average.sum() < winter.sum()
        assert summer.any()  # the sea at the pole never opens completely


def test_the_ice_beyond_the_map_follows_the_season_without_a_seam(world):
    xs = np.arange(world.width)[:, np.newaxis]
    ys = np.arange(world.height)[np.newaxis, :]
    sea = ~world.land
    for season in (SUMMER, WINTER):
        today = world_in_season(world, season)
        assert np.array_equal(sea_ice_now(world, xs, ys, season)[sea], pack_ice(today)[sea])
    # On the screen: 8 columns of sea beyond the west edge of the map.
    ice = ord("░"), ord("▒")
    seen = {}
    for season in (SUMMER, WINTER):
        console = tcod.console.Console(80, 35, order="F")
        draw_world(console, world, -8, 0, 0, 0, 80, 35, year_phase=season)
        seen[season] = np.isin(console.rgb["ch"][:8], ice)
    assert seen[SUMMER].sum() < seen[WINTER].sum()
    assert not (seen[SUMMER] & ~seen[WINTER]).any()


def test_a_lake_freezes_and_thaws_as_a_whole():
    changed = 0
    for seed in SEEDS:
        world = generate_world(seed)
        lakes = lake_bodies(world.lake)
        assert sum(int(lake.sum()) for lake in lakes) == int(world.lake.sum())
        for season in (SPRING, SUMMER, AUTUMN, WINTER):
            today = world_in_season(world, season)
            for lake in lakes:
                kinds = set(today.biome[lake].tolist())
                assert kinds in ({int(Biome.LAKE)}, {int(Biome.FROZEN_LAKE)})
        summer, winter = frozen_lakes(world, SUMMER), frozen_lakes(world, WINTER)
        assert not (summer & ~winter).any()  # ice in summer is ice in winter
        changed += sum(1 for lake in lakes if winter[lake].all() and not summer[lake].any())
    assert changed >= 5  # plenty of lakes that are open in summer and frozen in winter


def test_rivers_freeze_where_it_is_cold():
    for seed in SEEDS:
        world = generate_world(seed)
        summer, winter = frozen_rivers(world, SUMMER), frozen_rivers(world, WINTER)
        assert not (winter & ~world.river).any()
        assert not (summer & ~winter).any()
        assert winter.sum() > 0.25 * world.river.sum()
        # The warm south never sees ice.
        south = np.zeros(world.river.shape, dtype=bool)
        south[:, world.height // 2 :] = True
        assert not (winter & south).any()


def test_a_frozen_river_is_drawn_as_ice_along_the_same_line():
    for seed in (1, 4, 7):
        world = generate_world(seed)
        frozen = frozen_rivers(world, WINTER) & ~frozen_rivers(world, SUMMER)
        assert frozen.any()
        summer_characters, summer_text, _ = terrain_cells(world, "biome", SUMMER)
        winter_characters, winter_text, winter_ground = terrain_cells(world, "biome", WINTER)
        assert (summer_characters[world.river] == winter_characters[world.river]).all()
        assert (winter_text[frozen] != summer_text[frozen]).any(axis=-1).all()  # ice, not water
        # The ice never disappears into the snow: the line stays clearly
        # darker or lighter than the ground it runs over.
        brightness = np.array((0.30, 0.59, 0.11))
        contrast = np.abs(winter_text[frozen] @ brightness - winter_ground[frozen] @ brightness)
        assert contrast.min() > 30


def test_a_frozen_river_is_no_obstacle(world):
    frozen = frozen_rivers(world, WINTER) & ~frozen_rivers(world, SUMMER)
    x, y = (int(values[0]) for values in np.nonzero(frozen))
    in_summer = minutes_to_cross(world_in_season(world, SUMMER), x, y)
    in_winter = minutes_to_cross(world_in_season(world, WINTER), x, y)
    assert in_summer - in_winter == RIVER_EXTRA_HOURS * 60
    assert describe_terrain(world_in_season(world, SUMMER), x, y).endswith(", river")
    assert describe_terrain(world_in_season(world, WINTER), x, y).endswith(", frozen river")


def beside_a_lake(world) -> tuple[int, int, int, int]:
    """Return a region of open land west of a lake region, and the step onto the lake."""
    for x, y in zip(*np.nonzero(world.lake)):
        if can_enter(world, int(x) - 1, int(y)) and not world.lake[x - 1, y]:
            return int(x) - 1, int(y), 1, 0
    raise AssertionError("no lake with open land to the west")


def test_a_lake_can_be_walked_in_winter_and_not_in_summer():
    game = Game.new(4)
    game.player_x, game.player_y, step_x, step_y = beside_a_lake(game.world)
    lake = game.player_x + step_x, game.player_y + step_y

    game.clock.minutes = int(SUMMER * 4 * DAYS_PER_SEASON * MINUTES_PER_DAY)
    assert describe_terrain(game.world_now, *lake) == "Lake"
    step = game.step(step_x, step_y)
    assert not step.moved and step.minutes == 0
    assert game.messages[-1] == BLOCKED_BECAUSE[Biome.LAKE]

    game.clock.advance(HALF_A_YEAR)  # to the middle of winter
    assert describe_terrain(game.world_now, *lake) == "Frozen lake"
    step = game.step(step_x, step_y)
    assert step.moved and (game.player_x, game.player_y) == lake
    assert "You step onto the frozen lake." in game.messages


def test_when_the_ice_breaks_the_player_swims_ashore():
    game = Game.new(4)
    game.player_x, game.player_y, step_x, step_y = beside_a_lake(game.world)
    game.clock.minutes = int(WINTER * 4 * DAYS_PER_SEASON * MINUTES_PER_DAY)
    assert game.step(step_x, step_y).moved
    assert game.world.lake[game.player_x, game.player_y]

    game.clock.advance(HALF_A_YEAR)  # the player slept on the ice until summer
    game.wait()
    assert ICE_BREAKS in game.messages
    assert not game.world.lake[game.player_x, game.player_y]
    assert can_enter(game.world_now, game.player_x, game.player_y)
    assert game.messages[-1].startswith("You enter the ")


def test_the_world_of_today_is_worked_out_once_a_day():
    game = Game.new(4)
    today = game.world_now
    game.wait()
    assert game.world_now is today  # still the same day
    game.clock.advance(MINUTES_PER_DAY)
    assert game.world_now is not today
    assert game.world_now.biome is not game.world.biome
