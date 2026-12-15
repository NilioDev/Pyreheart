"""Tests for the life of the swamp: its monsters, its animals, the frogs that fall silent, the leeches."""

import numpy as np
import pytest

from pyreheart.game.creatures import KEPT, SWAMP_SKINS, WICK
from pyreheart.game.game import LEECH_GROUND, LEECHES_CLING, LEECHES_DRINK_EVERY, LEECHES_OFF, Game
from pyreheart.game.wildlife import ANIMALS_OF, FROGS_FALL_SILENT, birds_fly_up
from pyreheart.local.landscape import SWAMP_CHARACTERS, Character
from pyreheart.local.local_map import Ground
from pyreheart.worldgen.biomes import Biome

CYPRESS, PEAT = (24, 93), (28, 84)  # swamps of world 1


def game_in(region):
    game = Game.new(1, weather_number=1)
    game.player_x, game.player_y = region
    game.enter_region()
    for monster in list(game.monsters):
        game.timeline.remove(monster)
    game.monsters.clear()
    return game


def test_the_monsters_of_the_swamp_wear_the_swamp_skins():
    assert KEPT in SWAMP_SKINS.values() and WICK in SWAMP_SKINS.values()
    game = Game.new(1, weather_number=1)
    game.player_x, game.player_y = CYPRESS
    game.enter_region()
    kinds = {monster.kind for monster in game.monsters}
    assert kinds and kinds <= set(SWAMP_SKINS.values())


def test_the_swamp_has_animals_of_its_own_and_frogs_for_its_warning():
    for character in SWAMP_CHARACTERS:
        assert ANIMALS_OF[Character(character)], Character(character).name
    game = game_in(CYPRESS)
    wild = game.wildlife
    assert wild.frogs and wild.alarm == FROGS_FALL_SILENT and wild.roosts
    water = np.isin(game.local.ground, [Ground.SHALLOWS, Ground.DEEP_WATER, Ground.BROOK])
    for x, y in wild.roosts:
        assert not water[x, y] and water[x - 1 : x + 2, y - 1 : y + 2].any()  # at the water's edge
    assert birds_fly_up("north-west", wild.alarm) == "The frogs fall silent, north-west."


def wade_until_leeches_cling(game):
    """Walk back and forth between firm ground and a wet cell next to it until leeches cling."""
    local = game.local
    wet = np.isin(local.ground, list(LEECH_GROUND)) & local.walkable
    wet[:8, :] = wet[-8:, :] = wet[:, :8] = wet[:, -8:] = False  # away from the edges, where steps lead out
    for x, y in np.argwhere(wet):
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            firm = (x + dx, y + dy)
            if local.walkable[firm] and local.ground_at(*firm) not in LEECH_GROUND and not game.creature_at(*firm):
                game.hero.x, game.hero.y = firm
                for _ in range(200):
                    assert game.step(-dx, -dy).moved
                    if game.leeches:
                        return
                    game.step(dx, dy)
                raise AssertionError("no leeches in 200 steps")
    raise AssertionError("no wet cell next to firm ground")


def test_leeches_cling_in_the_wet_drink_but_never_the_last_life_and_come_off_on_firm_ground():
    game = game_in(PEAT)
    hero = game.hero
    wade_until_leeches_cling(game)
    assert LEECHES_CLING in game.messages
    hero.life = 3
    for _ in range(4 * LEECHES_DRINK_EVERY // hero.step_ticks):
        game._hero_acted(hero.step_ticks)  # time passes while they stay in the water
    assert hero.life == 1 and game.leeches and not game.fallen
    # Waiting in the water does not help; a turn on firm ground does.
    game.wait()
    assert game.leeches
    game.step(*_back(game))
    game.wait()
    assert not game.leeches and LEECHES_OFF in game.messages


def _back(game):
    x, y = game.hero.place
    for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        if game.local.walkable[x + dx, y + dy] and game.local.ground_at(x + dx, y + dy) not in LEECH_GROUND:
            return dx, dy
    pytest.fail("no firm ground next to the player")


def test_no_leeches_outside_the_swamp():
    game = Game.new(1, weather_number=1)
    for x, y in np.argwhere(game.world.biome == Biome.FOREST)[:1]:
        game.player_x, game.player_y = int(x), int(y)
    game.enter_region()
    assert Character(game.local.character) not in SWAMP_CHARACTERS
    game._leeches_may_cling(*game.hero.place)
    assert not game.leeches
