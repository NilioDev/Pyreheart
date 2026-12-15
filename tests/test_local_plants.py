"""The plants on the forest floor: where they grow, what they cost, and how they look through the year."""

import numpy as np
import pytest

from pyreheart.local import Ground
from pyreheart.local.brief import characters_of_world
from pyreheart.local.forest import generate_forest, reachable_from
from pyreheart.local.landscape import MANGROVE_CHARACTERS, SWAMP_CHARACTERS, Character
from pyreheart.local.local_map import GROUND_RULES
from pyreheart.local.plants import shade_of
from pyreheart.render.local_season import LocalSeason
from pyreheart.render.local_view import local_cells
from pyreheart.worldgen import generate_world

PLANTS = (Ground.MOSS, Ground.FERNS, Ground.BRAMBLES, Ground.HEATHER, Ground.TALL_GRASS)
SPRING = LocalSeason(1.0, 0.0, 0.0, 0.0, 0.0, False)
AUTUMN = LocalSeason(0.0, 0.0, 1.0, 0.0, 0.0, False)


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


@pytest.fixture(scope="module")
def forests(world):
    characters = characters_of_world(world)
    found = {}
    for character in Character:
        if character in SWAMP_CHARACTERS | MANGROVE_CHARACTERS:
            continue  # the swamp has a recipe of its own (see test_swamp.py)
        xs, ys = np.nonzero(characters == int(character))
        found[character] = generate_forest(world, int(xs[0]), int(ys[0]))
    return found


def share(local, kind):
    return float((local.ground == kind).mean())


def test_brambles_are_slow_and_the_rest_is_not():
    assert GROUND_RULES[Ground.BRAMBLES].step == 2.0
    for kind in PLANTS:
        assert GROUND_RULES[kind].walk and GROUND_RULES[kind].sight
        if kind is not Ground.BRAMBLES:
            assert GROUND_RULES[kind].step == 1.0


def test_every_forest_has_plants_and_can_all_be_reached(forests):
    for local in forests.values():
        assert sum(share(local, kind) for kind in PLANTS) > 0.1
        reach = reachable_from(local.ground, local.arrival)
        assert not (local.walkable & ~reach).any()


def test_each_character_has_its_own_floor(forests):
    assert share(forests[Character.PINE_RIDGE], Ground.HEATHER) > 0.1
    assert share(forests[Character.MIXED], Ground.HEATHER) == 0.0
    assert share(forests[Character.ANCIENT], Ground.MOSS) > 3 * share(forests[Character.OPEN_WOOD], Ground.MOSS)
    open_wood, ancient = forests[Character.OPEN_WOOD], forests[Character.ANCIENT]
    assert share(open_wood, Ground.TALL_GRASS) > 3 * share(ancient, Ground.TALL_GRASS)


def test_moss_grows_in_the_shade_and_tall_grass_in_the_open(forests):
    local = forests[Character.WET_HOLLOW]
    shade = shade_of(local.canopy)
    assert shade[local.ground == Ground.MOSS].mean() > shade[local.ground == Ground.TALL_GRASS].mean() + 0.2


def test_no_brambles_in_a_place(forests):
    for local in forests.values():
        x, y, width, height = local.ruin
        assert not (local.ground[x - 2 : x + width + 2, y - 2 : y + height + 2] == Ground.BRAMBLES).any()
        assert local.ground_at(*local.arrival) is not Ground.BRAMBLES


def test_flowers_in_spring_and_mushrooms_in_autumn(forests):
    local = forests[Character.OPEN_WOOD]
    spring, autumn = local_cells(local, SPRING), local_cells(local, AUTUMN)
    assert (spring.characters == ord("*")).sum() > 20
    assert (autumn.characters == ord("*")).sum() < (spring.characters == ord("*")).sum() / 4
    shaded = forests[Character.ANCIENT]
    assert (local_cells(shaded, AUTUMN).bare_characters == ord("♠")).sum() > 20


def test_thorns_now_and_then_scratch_whoever_pushes_through_brambles():
    from pyreheart.game.game import THORNS_TAKE, THORNS_TEAR
    from test_local_map import game_in_a_forest

    game = game_in_a_forest()
    game.enter_region()
    local = game.local
    for monster in list(game.monsters):
        game.timeline.remove(monster)
    game.monsters.clear()
    x, y = game.local_x, game.local_y
    local.ground[x + 1, y] = Ground.BRAMBLES
    local.ground[x, y] = Ground.GRASS
    scratches = 0
    for _ in range(60):
        life = game.hero.life
        assert game.step(1, 0).moved
        scratches += life - game.hero.life
        game.hero.life = life
        game.local_x, game.local_y = x, y
    assert 0 < scratches < 30 and scratches % THORNS_TAKE == 0
    assert THORNS_TEAR in game.messages
