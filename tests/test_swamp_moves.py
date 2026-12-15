"""Tests for what moves in the swamp: duckweed that hides the depth, swamp gas, wisps, papyrus, the mat."""

import numpy as np
import pytest

from pyreheart.game.creatures import TICKS_PER_BEAT, Creature
from pyreheart.game.game import (
    DUCKWEED_CLOSES_TICKS, DUCKWEED_HIDES_BEYOND, GAS_FLARES, Game,
)  # fmt: skip
from pyreheart.local.landscape import Character
from pyreheart.local.local_map import Ground
from pyreheart.local.swamp import VENT_GROUND, VENTS_APART
from pyreheart.render.local_swamp import WISPS_SHY_OF, paint_duckweed, wisps_of
from pyreheart.ui.panels import new_console

CYPRESS, PEAT, REED = (24, 93), (28, 84), (29, 84)  # swamps of world 1


@pytest.fixture(scope="module")
def game_of():
    made = {}

    def make(region):
        if region not in made:
            game = Game.new(1, weather_number=1)
            game.player_x, game.player_y = region
            game.enter_region()
            for monster in list(game.monsters):
                game.timeline.remove(monster)
            game.monsters.clear()
            made[region] = game
        return made[region]

    return make


def put(game, place):
    game.hero.x, game.hero.y = place
    game.depth_known[:] = False
    game._look_around()


def test_duckweed_lies_on_still_water_in_some_kinds_only(game_of):
    cypress, reed = game_of(CYPRESS).local, game_of(REED).local
    assert cypress.character == Character.CYPRESS_SWAMP and cypress.duckweed.mean() > 0.2
    assert not reed.duckweed.any()
    water = np.isin(cypress.ground[cypress.duckweed], [Ground.SHALLOWS, Ground.DEEP_WATER])
    assert water.all()
    assert not (cypress.current[cypress.duckweed] != 0).any()  # never on the flowing river


def test_close_by_the_player_sees_how_deep_the_water_under_the_duckweed_is(game_of):
    game = game_of(CYPRESS)
    local = game.local
    xs, ys = np.nonzero(local.duckweed & (local.ground == Ground.SHALLOWS))
    put(game, (int(xs[len(xs) // 2]), int(ys[len(ys) // 2])))
    x, y = game.hero.place
    known = np.argwhere(game.depth_known)
    assert len(known) and (np.abs(known - (x, y)).max(axis=1) <= DUCKWEED_HIDES_BEYOND).all()
    shows = game.depth_shows()
    assert shows[x, y] and not shows[local.duckweed & ~game.depth_known].any()
    # What was seen close by stays known when the player walks on.
    before = game.depth_known.copy()
    game._look_around()
    assert (game.depth_known >= before).all()


def test_from_afar_deep_and_shallow_duckweed_look_the_same(game_of):
    game = game_of(CYPRESS)
    local = game.local
    console = new_console()
    shows = np.ones((60, 40), dtype=bool)
    hidden = np.zeros(local.ground.shape, dtype=bool)  # the player knows nothing
    whole = np.zeros(local.ground.shape)
    paint_duckweed(console, local, shows, hidden, whole, 0, 0, 0, 0, 60, 40, 0.0)
    unknown = console.rgb["bg"][:60, :40, :3].astype(int).copy()
    paint_duckweed(console, local, shows, np.ones_like(hidden), whole, 0, 0, 0, 0, 60, 40, 0.0)
    known = console.rgb["bg"][:60, :40, :3].astype(int)
    weed = local.duckweed[:60, :40]
    deep = weed & (local.ground[:60, :40] == Ground.DEEP_WATER)
    shallow = weed & (local.ground[:60, :40] == Ground.SHALLOWS)
    assert deep.any() and shallow.any()
    # Unknown: deep is as light as shallow. Known: deep is a darker hole.
    assert abs(unknown[deep].sum(axis=-1).mean() - unknown[shallow].sum(axis=-1).mean()) < 15
    assert known[deep].sum(axis=-1).mean() < known[shallow].sum(axis=-1).mean() - 40


def test_whoever_wades_tears_the_duckweed_open_and_it_closes_again(game_of):
    game = game_of(CYPRESS)
    local = game.local
    xs, ys = np.nonzero(local.duckweed & (local.ground == Ground.SHALLOWS))
    place = (int(xs[0]), int(ys[0]))
    game._wades(place)
    assert game.torn_open()[place] == 1.0
    game.timeline.now += DUCKWEED_CLOSES_TICKS // 2
    assert 0.4 < game.torn_open()[place] < 0.6
    game.timeline.now += DUCKWEED_CLOSES_TICKS
    assert game.torn_open()[place] == 0.0


def test_swamp_gas_rises_at_vents_apart_from_each_other(game_of):
    local = game_of(PEAT).local
    assert len(local.vents) >= 5
    for x, y in local.vents:
        assert local.ground[x, y] in VENT_GROUND
    for number, (x, y) in enumerate(local.vents):
        for other_x, other_y in local.vents[number + 1 :]:
            assert max(abs(x - other_x), abs(y - other_y)) >= VENTS_APART


def test_a_fireball_sets_the_gas_alight_and_it_bursts(game_of):
    game = game_of(PEAT)
    local = game.local
    game.vents_left = set(local.vents)
    vent = local.vents[0]
    put(game, (vent[0] - 5, vent[1]))
    fires = len(game.fires)
    game.burst(game.hero, (vent[0] - 1, vent[1]))
    assert vent not in game.vents_left
    assert game.messages[-1] == GAS_FLARES
    assert any(fire.centre == vent for fire in game.fires[fires:])


def test_burning_ground_next_to_a_vent_sets_it_alight_and_a_flare_hurts(game_of):
    game = game_of(PEAT)
    local = game.local
    game.vents_left = set(local.vents)
    vent = local.vents[1]
    put(game, (vent[0] - 6, vent[1]))
    from pyreheart.game.creatures import WOLF, Fire

    wolf = Creature(WOLF, vent[0] + 1, vent[1])
    game.add_monster(wolf)
    life = wolf.life
    game.fires.append(Fire((vent[0] - 2, vent[1]), ((vent[0] - 1, vent[1]),), game.timeline.now + 10 * TICKS_PER_BEAT))
    game.fire_burns()
    assert vent not in game.vents_left
    assert wolf.life < life and wolf.burning
    game.monsters.remove(wolf)
    game.timeline.remove(wolf)


def test_wisps_keep_away_from_the_player_and_gather_over_the_dead(game_of):
    local = game_of(PEAT).local
    for seconds in (0.0, 13.0, 40.0):
        lights = wisps_of(local, (64, 64), [], seconds)
        assert lights
        for x, y, _ in lights:
            assert np.hypot(x - 64, y - 64) >= WISPS_SHY_OF - 0.01
    body = (int(lights[0][0]) + 3, int(lights[0][1]))
    gathered = wisps_of(local, (5, 5), [body], 10.0)
    assert sum(np.hypot(x - body[0], y - body[1]) < 3 for x, y, _ in gathered) >= 2


def test_the_look_does_not_tell_the_depth_under_duckweed_from_afar(game_of):
    from pyreheart.ui.map_screen import MapScreen

    game = game_of(CYPRESS)
    local = game.local
    screen = MapScreen(seed=1, weather_number=1)
    screen.game = game
    far = np.argwhere(local.duckweed & ~game.depth_known & (local.ground == Ground.DEEP_WATER))
    x, y = (int(value) for value in far[0])
    local.explored[x, y] = True
    assert screen._ground_name(x, y) == "Duckweed"
    game.depth_known[x, y] = True
    assert screen._ground_name(x, y) == "Duckweed, deep"


def test_a_swamp_draws_with_all_that_moves(game_of):
    from pyreheart.ui.map_screen import MapScreen

    for region in (CYPRESS, PEAT, REED):
        screen = MapScreen(seed=1, weather_number=1, animate=True, real_time=lambda: 12.5)
        screen.game = game_of(region)
        screen.draw(new_console())
