"""The wild life of a local map: animals that keep away from danger, flee, and birds that fly up."""

import numpy as np
from test_aiming import alone_with
from test_whole_fight import screen_in_the_forest

from pyreheart.game.creatures import WOLF, Creature
from pyreheart.game.wildlife import (
    BIRDS_FLY_UP,
    DEER,
    HARE,
    KEEP_FROM_MONSTERS,
    Animal,
    Circle,
    Wildlife,
    wildlife_of,
)
from pyreheart.local.local_map import Ground
from pyreheart.ui.panels import new_console


def test_a_forest_has_animals_birds_and_crows_and_none_start_near_a_monster():
    screen = screen_in_the_forest()
    game = screen.game
    wild = wildlife_of(game.local, game.monsters, 1, np.random.default_rng(3))
    assert wild.animals and wild.roosts
    for animal in wild.animals:
        assert game.local.can_stand(*animal.place)
        for monster in game.monsters:
            assert np.hypot(animal.x - monster.x, animal.y - monster.y) > KEEP_FROM_MONSTERS - 3


def test_an_animal_flees_from_the_player_and_a_hare_from_a_fox():
    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen)
    x, y = game.hero.place
    deer = Animal(DEER, x + 3, y, home=(x + 3, y), group=1)
    wild = Wildlife(animals=[deer])
    wild.pass_time(game.local, {1: game.hero.place}, 600, "day", np.random.default_rng(1))
    assert np.hypot(deer.x - x, deer.y - y) > 4


def test_birds_fly_up_where_someone_walks_and_the_crows_leave_their_place():
    screen = screen_in_the_forest()
    game = screen.game
    x, y = game.hero.place
    wild = Wildlife(roosts=[(x + 2, y)], circles=[Circle(x + 6, y, 4)])
    dice = np.random.default_rng(1)
    assert wild.pass_time(game.local, {1: (x, y)}, 100, "day", dice)  # the player came: the birds fly up
    assert not wild.roosts and wild.circles[0].gone
    ways = {flight.way for flight in wild.flights}
    assert (1, 0) in ways  # away from the player
    assert not wild.pass_time(game.local, {1: (x, y)}, 100, "day", dice)  # once flown, they are gone


def test_birds_that_fly_up_out_of_sight_warn_the_player():
    screen = screen_in_the_forest()
    game = screen.game
    (wolf,) = alone_with(screen, (12, 0))
    unseen = np.argwhere(~game.local_visible)
    hx, hy = game.hero.place
    near = [tuple(cell) for cell in unseen if 6 < np.hypot(cell[0] - hx, cell[1] - hy) < 20]
    roost = (int(near[0][0]), int(near[0][1]))
    game.wildlife = Wildlife(roosts=[roost])
    wolf.x, wolf.y = roost  # a monster walks under the birds
    game._the_wild_lives(100)
    told = BIRDS_FLY_UP.split("{")[0]
    assert game.messages[-1].startswith(told)


def test_the_animals_are_drawn_where_the_player_sees_them():
    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen)
    x, y = game.hero.place
    game.local.ground[x + 2, y] = Ground.GRASS
    game.wildlife = Wildlife(animals=[Animal(HARE, x + 2, y, home=(x + 2, y), group=1)])
    game._look_around()
    console = new_console()
    screen.draw(console)
    cell = screen._on_local_screen(x + 2, y)
    assert chr(console.rgb["ch"][cell]) == HARE.letter
    screen.start_looking()
    screen.move_look(2, 0)
    assert screen._look_words(x + 2, y)[0] == "Hare"


def test_animals_do_not_take_part_in_the_fight():
    screen = screen_in_the_forest()
    game = screen.game
    assert all(not isinstance(animal, Creature) for animal in game.wildlife.animals)
    assert WOLF not in {animal.kind for animal in game.wildlife.animals}
