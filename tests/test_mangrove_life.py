"""Tests for the life of the mangrove: its crabs and animals, its monsters, the sea sparkle at night."""

import numpy as np

from pyreheart.game.clock import Clock
from pyreheart.game.creatures import DRUMMER, MANGROVE_SKINS, ROBBER_CRAB
from pyreheart.game.game import Game
from pyreheart.game.tide import TIDE_MINUTES, high_water_at
from pyreheart.game.wildlife import ANIMALS_OF, CRABS_SCUTTLE, CRABS_SHY_OF, birds_fly_up
from pyreheart.local.landscape import MANGROVE_CHARACTERS, Character
from pyreheart.local.local_map import WATER, Ground
from pyreheart.render.local_mangrove import SPARKLE, paint_sea_sparkle
from pyreheart.ui.panels import new_console

CREEK_MAZE = (55, 84)  # world 10


def game_at(minute, keep_monsters=False):
    game = Game.new(10, weather_number=1)
    game.clock = Clock(minute)
    game.player_x, game.player_y = CREEK_MAZE
    game.enter_region()
    if not keep_monsters:
        for monster in list(game.monsters):
            game.timeline.remove(monster)
        game.monsters.clear()
    return game


def test_the_monsters_of_the_mangrove_are_crabs():
    assert {ROBBER_CRAB, DRUMMER} <= set(MANGROVE_SKINS.values())
    game = game_at(high_water_at(10), keep_monsters=True)
    kinds = {monster.kind for monster in game.monsters}
    assert kinds and kinds <= set(MANGROVE_SKINS.values())


def test_the_mangrove_has_animals_of_its_own_and_fiddler_crabs_for_its_warning():
    names = {kind.name for character in MANGROVE_CHARACTERS for kind in ANIMALS_OF[Character(character)]}
    assert {"Scarlet ibis", "Proboscis monkey", "Flying fox", "Sea cow", "Heron", "Otter", "Crocodile"} <= names
    game = game_at(high_water_at(10) + TIDE_MINUTES // 2)  # low tide: the mud lies bare
    wild = game.wildlife
    assert wild.crabs and wild.alarm == CRABS_SCUTTLE and wild.roosts
    for place in wild.roosts:
        assert game.local.dry_ground[place] in (Ground.MUDFLAT, Ground.BREATHING_ROOTS)
    assert birds_fly_up("north-west", wild.alarm) == "Crabs scuttle away, north-west."
    # Anything that comes near sends the crabs down their holes, further off than birds fly up.
    patch = wild.roosts[0]
    game.hero.x, game.hero.y = patch[0] + CRABS_SHY_OF, patch[1]
    wild.pass_time(game.local, game._movers(), 100, game._moment, np.random.default_rng(1))
    assert patch not in wild.roosts


def test_whoever_wades_leaves_a_wake_that_glows_at_night():
    game = game_at(high_water_at(10) + 10 * TIDE_MINUTES)
    local = game.local
    water = np.isin(local.ground, [Ground.SHALLOWS])
    for x, y in np.argwhere(water):
        if 6 < x < 120 and 6 < y < 120 and local.can_stand(x - 1, y) and local.ground[x - 1, y] not in WATER:
            break
    game.hero.x, game.hero.y = int(x) - 1, int(y)
    assert game.step(1, 0).moved
    wakes = game.wakes()
    assert wakes[x, y] > 0.5
    console = new_console()
    visible = np.ones(local.ground.shape, dtype=bool)
    camera_x, camera_y = int(x) - 10, int(y) - 10
    paint_sea_sparkle(console, local, wakes, visible, 0.0, camera_x, camera_y, 0, 0, 20, 20, 0.0)
    assert console.rgb["ch"][10, 10] == ord(SPARKLE)
    by_day = new_console()
    paint_sea_sparkle(by_day, local, wakes, visible, 1.0, camera_x, camera_y, 0, 0, 20, 20, 0.0)
    assert by_day.rgb["ch"][10, 10] != ord(SPARKLE)
    for _ in range(20):
        game.wait()
    assert game.wakes()[x, y] == 0.0  # the wake has faded
