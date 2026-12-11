"""Aiming with a crosshair: the player chooses where a bolt or a ball of fire goes."""

import numpy as np
import tcod.event
from test_local_map import key
from test_whole_fight import screen_in_the_forest

from pyreheart.game.creatures import WOLF, Creature
from pyreheart.game.game import BOLT_HITS_NOTHING, NO_CLEAR_SHOT
from pyreheart.local.local_map import Ground
from pyreheart.ui.map_screen import (
    AIM_BLOCKED,
    AIM_CLEAR,
    AIM_CROSSBOW,
    CROSSBOW,
    CROSSHAIR,
    FIREBALL,
)
from pyreheart.ui.panels import new_console

KEY = tcod.event.KeySym


def alone_with(screen, *places):
    """Only these wolves are in the forest, asleep on open ground east of the player; returns them."""
    game = screen.game
    for monster in list(game.monsters):
        game.timeline.remove(monster)
    game.monsters.clear()
    x, y = game.hero.place
    for step_x in range(-12, 13):
        for step_y in range(-3, 4):
            game.local.ground[x + step_x, y + step_y] = Ground.GRASS
    wolves = [Creature(WOLF, x + step_x, y + step_y) for step_x, step_y in places]
    for wolf in wolves:
        game.add_monster(wolf, ticks_from_now=100000)
    game._look_around()
    return wolves


def test_the_first_press_raises_the_aim_on_the_nearest_monster_and_the_second_shoots(tmp_path):
    screen = screen_in_the_forest()
    game = screen.game
    far, near = alone_with(screen, (6, 0), (3, 1))
    screen.handle_event(key(KEY.F))
    assert screen.aiming == CROSSBOW and screen.crosshair == near.place and game.target is near
    assert game.messages[-1] == AIM_CROSSBOW and game.hero.loaded and near.life == WOLF.life
    assert screen.is_written_in()  # Esc lowers the aim now, it does not close the game
    screen.handle_event(key(KEY.F))
    assert screen.aiming is None and not game.hero.loaded and near.life < WOLF.life and far.life == WOLF.life


def test_the_arrows_and_tab_move_the_crosshair_and_the_player_stays(tmp_path):
    screen = screen_in_the_forest()
    game = screen.game
    far, near = alone_with(screen, (6, 0), (3, 1))
    stood, minutes = game.hero.place, game.clock.minutes
    screen.handle_event(key(KEY.F))
    screen.handle_event(key(KEY.TAB))
    assert screen.crosshair == far.place and game.target is far
    screen.handle_event(key(KEY.LEFT))
    screen.handle_event(key(KEY.UP))
    assert screen.crosshair == (far.x - 1, far.y - 1)
    assert game.hero.place == stood and game.clock.minutes == minutes
    console = new_console()
    screen.draw(console)
    cell = screen._on_local_screen(*screen.crosshair)
    assert chr(console.rgb["ch"][cell]) == CROSSHAIR and tuple(console.rgb["bg"][cell][:3]) == AIM_CLEAR
    # A bolt at empty ground hits nothing, and still empties the crossbow.
    screen.handle_event(key(KEY.RETURN))
    assert game.messages[-1] == BOLT_HITS_NOTHING and not game.hero.loaded
    assert far.life == near.life == WOLF.life


def test_a_bolt_hits_the_first_monster_on_its_way(tmp_path):
    screen = screen_in_the_forest()
    far, near = alone_with(screen, (6, 0), (3, 0))
    screen.handle_event(key(KEY.F))
    screen.put_crosshair(*far.place)
    screen.handle_event(key(KEY.F))
    assert near.life < WOLF.life and far.life == WOLF.life


def test_no_shot_behind_a_trunk_or_too_far_and_the_crosshair_shows_it(tmp_path):
    screen = screen_in_the_forest()
    game = screen.game
    (wolf,) = alone_with(screen, (5, 0))
    x, y = game.hero.place
    game.local.ground[x + 2, y] = Ground.TRUNK
    screen.handle_event(key(KEY.F))
    screen.put_crosshair(*wolf.place)
    console = new_console()
    screen.draw(console)
    assert tuple(console.rgb["bg"][screen._on_local_screen(*wolf.place)][:3]) == AIM_BLOCKED
    screen.handle_event(key(KEY.F))
    assert game.messages[-1] == NO_CLEAR_SHOT and game.hero.loaded and wolf.life == WOLF.life
    screen.handle_event(key(KEY.F))
    screen.put_crosshair(x + 11, y - 1)  # further than the crossbow reaches
    screen.handle_event(key(KEY.F))
    assert game.messages[-1] == NO_CLEAR_SHOT and game.hero.loaded


def test_a_ball_of_fire_goes_where_the_crosshair_is(tmp_path):
    screen = screen_in_the_forest()
    game = screen.game
    left, right = alone_with(screen, (4, -1), (6, 1))
    x, y = game.hero.place
    screen.handle_event(key(KEY.N1))
    assert screen.aiming == FIREBALL
    screen.put_crosshair(x + 5, y)  # the empty cell between the two: the blast catches both
    screen.handle_event(key(KEY.N1))
    assert screen.aiming is None
    assert left.burning and right.burning and game.burns_at((x + 5, y))
    assert not game.hero.burning


def test_esc_backspace_and_another_act_lower_the_aim(tmp_path):
    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen, (5, 0))
    for sym in (KEY.ESCAPE, KEY.BACKSPACE):
        screen.handle_event(key(KEY.F))
        screen.handle_event(key(sym))
        assert screen.aiming is None and game.hero.loaded and game.on_local_map
    assert not screen.is_written_in()
    screen.handle_event(key(KEY.F))
    screen.handle_event(key(KEY.N1))  # the other weapon takes over the aim, on the same cell
    assert screen.aiming == FIREBALL
    minutes = game.timeline.now
    screen.handle_event(key(KEY.PERIOD))  # waiting ends the aim and is done
    assert screen.aiming is None and game.timeline.now > minutes


def test_an_empty_crossbow_reloads_without_aiming(tmp_path):
    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen, (5, 0))
    game.hero.loaded = False
    screen.handle_event(key(KEY.F))
    assert screen.aiming is None and game.hero.loaded


def test_the_mouse_moves_the_crosshair_and_a_click_shoots(tmp_path):
    screen = screen_in_the_forest()
    (wolf,) = alone_with(screen, (5, 0))
    screen.handle_event(key(KEY.F))
    cell = screen._on_local_screen(wolf.x, wolf.y - 1)
    screen.handle_event(tcod.event.MouseMotion(position=tcod.event.Point(float(cell[0]), float(cell[1]))))
    assert screen.crosshair == (wolf.x, wolf.y - 1)
    cell = screen._on_local_screen(*wolf.place)
    screen.handle_event(tcod.event.MouseMotion(position=tcod.event.Point(float(cell[0]), float(cell[1]))))
    screen.handle_event(
        tcod.event.MouseButtonDown(position=tcod.event.Point(float(cell[0]), float(cell[1])), button=tcod.event.MouseButton.LEFT)
    )
    assert screen.aiming is None and wolf.life < WOLF.life


def test_a_chant_shows_how_far_it_carries(tmp_path):
    from pyreheart.game.creatures import SHAMAN, SLOW

    screen = screen_in_the_forest()
    game = screen.game
    alone_with(screen)
    x, y = game.hero.place
    shaman = Creature(SHAMAN, x + 6, y)
    game.add_monster(shaman, ticks_from_now=100000)
    game._look_around()
    before = new_console()
    screen.draw(before)
    game.chant(shaman, SLOW)
    after = new_console()
    screen.draw(after)
    def changed(cell_x, cell_y):
        """How much the ground of a cell of the map differs from before the chant."""
        cell = screen._on_local_screen(cell_x, cell_y)
        return float(np.abs(after.rgb["bg"][cell][:3].astype(float) - before.rgb["bg"][cell][:3]).sum())

    # A haze lies over all ground within reach, stronger at its edge than near the caster, and nothing beyond.
    at_the_edge, near_the_caster = changed(shaman.x - SLOW.reach, y), changed(shaman.x - 2, y - 1)
    assert at_the_edge > near_the_caster > 0.0
    assert changed(shaman.x - SLOW.reach - 2, y) == 0.0
