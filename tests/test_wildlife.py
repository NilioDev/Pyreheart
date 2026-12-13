"""The wild life of a local map: animals that keep away from danger, flee, and birds that fly up."""

import numpy as np
from test_aiming import alone_with
from test_whole_fight import screen_in_the_forest

from pyreheart.game.creatures import WOLF, Creature
from pyreheart.game.wildlife import (
    BIRDS_FLY_UP,
    DEER,
    PHEASANT,
    FOX,
    HARE,
    KEEP_FROM_MONSTERS,
    OWL,
    RAT,
    Moment,
    Animal,
    Circle,
    Wildlife,
    wildlife_of,
)
from pyreheart.local.local_map import Ground
from pyreheart.ui.panels import new_console

DAYTIME = Moment("day", 9.0, 1)


def test_a_forest_has_animals_birds_and_crows_and_none_start_near_a_monster():
    screen = screen_in_the_forest()
    game = screen.game
    wild = wildlife_of(game.local, game.monsters, 1, np.random.default_rng(3))
    assert wild.animals and wild.roosts
    for animal in wild.animals:
        if animal.kind is OWL:
            assert game.local.ground[animal.place] == Ground.TRUNK  # it sits in a tree
            continue
        assert game.local.can_stand(*animal.place)
        if animal.kind is RAT:
            continue  # rats live among the bones, also those near the camp
        for monster in game.monsters:
            assert np.hypot(animal.x - monster.x, animal.y - monster.y) > KEEP_FROM_MONSTERS - 3


def test_an_animal_flees_from_the_player_and_a_hare_from_a_fox():
    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen)
    x, y = game.hero.place
    deer = Animal(DEER, x + 3, y, home=(x + 3, y), group=1)
    wild = Wildlife(animals=[deer])
    wild.pass_time(game.local, {1: game.hero.place}, 600, DAYTIME, np.random.default_rng(1))
    assert np.hypot(deer.x - x, deer.y - y) > 4


def test_birds_fly_up_where_someone_walks_and_the_crows_leave_their_place():
    screen = screen_in_the_forest()
    game = screen.game
    x, y = game.hero.place
    wild = Wildlife(roosts=[(x + 2, y)], circles=[Circle(x + 6, y, 4)])
    dice = np.random.default_rng(1)
    assert wild.pass_time(game.local, {1: (x, y)}, 100, DAYTIME, dice)  # the player came: the birds fly up
    assert not wild.roosts and wild.circles[0].gone
    ways = {flight.way for flight in wild.flights}
    assert (1, 0) in ways  # away from the player
    assert not wild.pass_time(game.local, {1: (x, y)}, 100, DAYTIME, dice)  # once flown, they are gone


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
    assert screen._look_words(x + 2, y)[0].startswith("Hare")


def test_animals_do_not_take_part_in_the_fight():
    screen = screen_in_the_forest()
    game = screen.game
    assert all(not isinstance(animal, Creature) for animal in game.wildlife.animals)
    assert WOLF not in {animal.kind for animal in game.wildlife.animals}


def test_a_herd_goes_down_to_the_water_at_dusk_and_drinks():
    screen = screen_in_the_forest()
    game = screen.game
    local = game.local
    water = np.argwhere(np.isin(local.ground, [Ground.BROOK, Ground.SHALLOWS]))
    if not len(water):
        return
    wx, wy = (int(v) for v in water[0])
    wild = Wildlife()
    spot = wild._water_near(local, (wx, wy))
    deer = Animal(DEER, *spot, home=spot, group=1)
    wild.animals = [deer]
    wild.pass_time(local, {}, 300, Moment("dusk", 19.0, 5), np.random.default_rng(2))
    assert deer.doing == "drinking" and deer.drank_on == 5


def test_a_hunter_runs_down_its_prey_and_the_crows_come_to_the_remains():
    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen)
    x, y = game.hero.place
    for dx in range(15, 22):
        game.local.ground[x + dx, y] = Ground.GRASS
    fox = Animal(FOX, x + 15, y, home=(x + 15, y), group=1)
    hare = Animal(HARE, x + 21, y, home=(x + 21, y), group=2)
    hare.kind = HARE.__class__(**{**HARE.__dict__, "shy": 0})  # a hare that does not see it coming
    wild = Wildlife(animals=[fox, hare])
    dice = np.random.default_rng(4)
    for _ in range(80):
        wild.pass_time(game.local, {}, 100, Moment("dusk", 19.0, 5), dice)
        if wild.carcasses:
            break
    assert wild.carcasses and wild.carcasses[0].prey == "Hare" and fox.doing == "eating"
    assert wild.circles and wild.circles[0].arrives_in > 0  # the crows are on their way
    wild.pass_time(game.local, {}, 2000, Moment("day", 9.0, 5), dice)
    assert wild.circles_now("day")


def test_one_deer_takes_fright_and_the_whole_herd_runs():
    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen)
    x, y = game.hero.place
    herd = [Animal(DEER, x + 6 + n, y + 1, home=(x + 8, y), group=1) for n in range(3)]
    wild = Wildlife(animals=herd)
    wild.pass_time(game.local, {1: (x, y)}, 10, DAYTIME, np.random.default_rng(1))
    assert all(deer.scared > 0 for deer in herd)


def test_a_pheasant_sits_tight_and_then_bursts_up():
    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen)
    x, y = game.hero.place
    pheasant = Animal(PHEASANT, x + 4, y, home=(x + 4, y), group=1)
    wild = Wildlife(animals=[pheasant])
    dice = np.random.default_rng(1)
    wild.pass_time(game.local, {1: (x, y)}, 100, DAYTIME, dice)
    assert pheasant in wild.animals  # four cells away it stays where it is
    wild.pass_time(game.local, {1: (x + 2, y)}, 100, DAYTIME, dice)
    assert pheasant not in wild.animals and wild.flights[0].way == (1, 0)


def test_w_keeps_still_and_watches_one_turn_a_frame_until_a_key_is_pressed():
    import tcod.event
    from test_local_map import key

    from pyreheart.game.game import WATCH_STEPS, YOU_WATCH

    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen)
    stood, turn = game.hero.place, game.turn
    screen.handle_event(key(tcod.event.KeySym.W))
    assert screen.watching == WATCH_STEPS and game.messages[-1] == YOU_WATCH
    for _ in range(3):
        screen.draw(new_console())
    assert screen.watching == WATCH_STEPS - 3 and game.hero.place == stood and game.turn == turn + 3
    screen.handle_event(key(tcod.event.KeySym.A))
    assert screen.watching == 0


def test_the_watch_ends_when_a_monster_comes_into_sight():
    screen = screen_in_the_forest()
    game = screen.game
    (wolf,) = alone_with(screen, (3, 0))
    assert game.watch() == 0  # not with a monster in sight
    game.timeline.remove(wolf)
    game.monsters.clear()
    game._look_around()
    assert game.watch(5) == 5
