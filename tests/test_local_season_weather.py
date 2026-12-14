"""The season and the weather on a local map."""

import dataclasses

import numpy as np
import pytest

from pyreheart.local import Ground, generate_forest
from pyreheart.local.brief import characters_of_world
from pyreheart.local.landscape import Character
from pyreheart.local.trees import FULL_BLOCKS
from pyreheart.render.local_season import (
    BROADLEAVED, SUMMER, TWIGS, LocalSeason, season_of_region,
)
from pyreheart.render.local_view import local_cells
from pyreheart.render.local_weather import paint_local_weather, weather_over
from pyreheart.game.weather import weather_now
from pyreheart.game.clock import Clock
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world

WINTER = LocalSeason(0.0, 0.0, 0.0, 1.0, 0.0, False)
AUTUMN = LocalSeason(0.0, 0.0, 1.0, 0.0, 0.0, False)
SNOWED_IN = LocalSeason(0.0, 0.0, 0.0, 1.0, 1.0, True)


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


@pytest.fixture(scope="module")
def forest(world):
    """A mixed forest: it has broad-leaved trees as well as needle trees, and the first one with a brook."""
    xs, ys = np.nonzero(characters_of_world(world) == Character.MIXED)
    for x, y in zip(xs, ys):
        local = generate_forest(world, int(x), int(y))
        if (local.ground == Ground.BROOK).any():
            return local
    raise AssertionError("world 1 has no mixed forest with a brook")


def broadleaved_crown_cells(local):
    """Full crown cells on top that belong to a broadleaved tree."""
    cells = []
    for number, tree in enumerate(local.trees):
        if tree.kind in BROADLEAVED:
            for x, y, block in tree.crown_cells():
                if local.inside(x, y) and local.canopy[x, y] == number and block in FULL_BLOCKS:
                    if local.ground[x, y] not in (Ground.TRUNK, Ground.LOG):
                        cells.append((x, y))
    return cells


def test_the_season_of_a_region_follows_the_year(world):
    season = season_of_region(world, 33, 73, 0.375)  # midsummer
    assert season.summer == 1.0 and season.snow == 0.0
    cold = season_of_region(world, 33, 2, 0.875)  # deep winter near the pole
    assert cold.winter == 1.0


def test_broadleaved_trees_stand_bare_in_winter(forest):
    cells = broadleaved_crown_cells(forest)
    assert cells
    summer, winter = local_cells(forest, SUMMER), local_cells(forest, WINTER)
    # A bare crown is a haze of twigs with boughs running out from the trunk as lines.
    found = [chr(winter.characters[cell]) for cell in cells]
    assert set(found) <= {TWIGS, "─", "│", "/", "\\"}
    assert 0.3 < found.count(TWIGS) / len(found) < 0.95
    # Through the twigs you see what lies under them: nearly always the ground, now and then
    # a small spruce. A crown in leaf covers it all with its own green.
    # (The character alone does not tell: the dots of a crown in leaf use the same one.)
    at = tuple(np.array(cells).T)
    assert (winter.ground[at] == winter.bare_ground[at]).all(axis=1).mean() > 0.9
    assert (summer.ground[at] != summer.bare_ground[at]).any(axis=1).all()


def test_autumn_colours_the_leaves(forest):
    cells = tuple(np.array(broadleaved_crown_cells(forest)).T)
    summer, autumn = local_cells(forest, SUMMER), local_cells(forest, AUTUMN)
    # Summer crowns are green; autumn crowns are more red than green.
    green = summer.ground[cells].astype(int)
    red = autumn.ground[cells].astype(int)
    assert (green[:, 1] > green[:, 0]).mean() > 0.9
    assert (red[:, 0] > red[:, 1]).mean() > 0.9


def test_snow_whitens_the_ground_and_freezes_the_brook(forest):
    summer, snowed = local_cells(forest, SUMMER), local_cells(forest, SNOWED_IN)
    open_ground = (forest.ground == Ground.GRASS) & (forest.canopy < 0)
    assert snowed.ground[open_ground].mean() > summer.ground[open_ground].mean() + 80
    brook = forest.ground == Ground.BROOK
    assert brook.any()
    assert not np.isin(snowed.characters[brook], [ord("≈"), ord("~")]).any()


def test_rain_falls_on_the_local_map_and_a_clear_sky_leaves_it(world, forest):
    clear = weather_now(
        world, 1, Clock(600), first_column=forest.region_x, first_row=forest.region_y, width=1, height=1
    )
    clear = dataclasses.replace(
        clear, cloud=np.zeros((1, 1)), rain=np.zeros((1, 1)), mist=np.zeros((1, 1)),
        gale=np.zeros((1, 1)), sandstorm=np.zeros((1, 1)), blizzard=np.zeros((1, 1)),
    )  # fmt: skip
    rainy = dataclasses.replace(clear, cloud=np.full((1, 1), 0.9), rain=np.full((1, 1), 0.8))
    assert weather_over(rainy, 7, 5).rain.shape == (7, 5)
    look = local_cells(forest)
    pictures = []
    for weather in (clear, rainy):
        console = new_console()
        from pyreheart.render.local_view import draw_local

        draw_local(console, forest, look, 0, 0, 0, 0, 80, 35)
        before = console.rgb.copy()
        paint_local_weather(console, world, forest, weather, 0, 0, 0, 0, 80, 35)
        pictures.append((before, console.rgb.copy()))
    (before, after), (rain_before, rain_after) = pictures
    assert np.array_equal(before["ch"], after["ch"])
    assert (rain_after["ch"] == ord("/")).sum() > 50 or (rain_after["ch"] != rain_before["ch"]).sum() > 50


def test_the_ground_soaks_up_the_rain_and_dries_afterwards():
    from pyreheart.game import Game
    from pyreheart.game.wetness import wetness_at

    game = Game.new(4, weather_number=1)  # a long shower over this forest on day 47
    world = game.world
    day = 46 * 1440
    before = wetness_at(world, 1, Clock(day - 36 * 60), 18, 34)
    during = wetness_at(world, 1, Clock(day + 7 * 60), 18, 34)
    after = [wetness_at(world, 1, Clock(day + hour * 60), 18, 34) for hour in (10, 12, 14)]
    assert during > 0.9 > before
    assert during > after[0] > after[1] > after[2] > 0.0  # it dries slowly, not at once


def test_puddles_lie_in_open_ground_only_when_it_is_wet(world, forest):
    from pyreheart.render.local_view import draw_local
    from pyreheart.render.local_weather import PUDDLE

    look = local_cells(forest)
    dry = weather_now(world, 1, Clock(600), first_column=forest.region_x, first_row=forest.region_y, width=1, height=1)
    dry = dataclasses.replace(dry, rain=np.zeros((1, 1)), cloud=np.zeros((1, 1)), mist=np.zeros((1, 1)))

    def puddles(wetness):
        console = new_console()
        draw_local(console, forest, look, 0, 0, 0, 0, 80, 35)
        paint_local_weather(console, world, forest, dry, 0, 0, 0, 0, 80, 35, wetness=wetness)
        ground = console.rgb["bg"][:80, :35, :3].astype(int)
        return np.abs(ground - PUDDLE).sum(axis=-1) < 70

    wet = puddles(1.0) & ~puddles(0.0)
    assert 0 < wet.sum() < 0.2 * 80 * 35
    # Never under a crown. A trunk soaks up the rain too, and darkens to almost the colour of a puddle.
    trunks = forest.ground[:80, :35] == Ground.TRUNK
    assert not (wet & (forest.canopy[:80, :35] >= 0) & ~trunks).any()


def test_raindrops_do_not_fall_in_bands():
    from pyreheart.render.weather_look import _rain

    width, height = 60, 30
    columns = np.arange(width)[:, None] + np.zeros((1, height), dtype=int)
    rows = np.arange(height)[None, :] + np.zeros((width, 1), dtype=int)
    rain = np.full((width, height), 0.5)
    seen = np.zeros(width + height, dtype=int)
    for frame in range(40):
        characters = np.zeros((width, height), dtype=np.int32)
        text, ground = np.zeros((width, height, 3)), np.zeros((width, height, 3))
        _rain(text, ground, characters, rain, np.zeros((width, height), bool), columns, rows, frame)
        np.add.at(seen, (columns + rows)[characters == ord("/")], 1)
    # Over a few seconds, rain falls on nearly every diagonal: none stays dry.
    inner = seen[10 : width + height - 10]
    assert (inner > 0).mean() > 0.95
