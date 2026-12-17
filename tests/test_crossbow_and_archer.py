"""Shooting: the crossbow of the player, the archer, and cover."""

import numpy as np
import pytest
import tcod.event

from pyreheart.game import Game
from pyreheart.game.creatures import ARCHER, PLAYER, TROLL, WOLF, Creature, Mood, form_pack
from pyreheart.game.game import NO_CLEAR_SHOT, NOTHING_TO_AIM_AT, NOTHING_TO_SHOOT, YOU_RELOAD
from pyreheart.local import Ground, LocalMap
from pyreheart.local.sight import DAY_SIGHT, cells_between, line_of_fire
from pyreheart.ui.map_screen import TARGET_BACK, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world

NOON = 12 * 60
EAST, WEST = (1, 0), (-1, 0)
CROSSBOW, BOW = PLAYER.shot, ARCHER.shot


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


def field(width=100, height=21, arrival=(50, 10), **things: tuple[int, int]) -> LocalMap:
    """An open field of grass. ``things`` puts something on it: ``TRUNK=(53, 10)``."""
    ground = np.zeros((width, height), dtype=np.int8)
    for name, place in things.items():
        ground[place] = Ground[name]
    return LocalMap(
        region_x=33, region_y=73, seed=1, biome=0, ground=ground,
        variety=np.zeros(ground.shape, dtype=np.float32), arrival=arrival, ruin=(0, 0, 0, 0),
        trees=[], canopy=np.full(ground.shape, -1, dtype=np.int16),
    )  # fmt: skip


def game_on(world, local) -> Game:
    """A game in which the player stands on this local map at noon, with no monsters yet."""
    game = Game(world, local.region_x, local.region_y)
    game.weather_number = 1
    game.clock.advance(NOON - game.clock.minutes)
    game.arrive_on(local, monsters=[])
    return game


def resting(game, kind, x, y, **more) -> Creature:
    """A monster that does nothing for a long time."""
    monster = Creature(kind, x, y, **more)
    game.add_monster(monster, ticks_from_now=100_000)
    return monster


# ----- The crossbow -----


def test_the_crossbow_shoots_the_nearest_monster_and_is_empty_afterwards(world):
    game = game_on(world, field())
    far, near = resting(game, TROLL, 58, 10), resting(game, TROLL, 55, 12)
    assert game.hero.loaded
    game.fire()
    least, most = CROSSBOW.damage
    assert TROLL.life - most <= near.life <= TROLL.life - least and far.life == TROLL.life
    assert not game.hero.loaded and game.messages[-1] == "You shoot the troll."
    # A shot is quick: half a beat. The troll that was shot is the target now, and it comes for the player.
    assert game.timeline.now == CROSSBOW.shoot_ticks == 50
    assert game.target is near and near.mood is Mood.HUNTING and far.mood is Mood.WANDERING


def test_an_empty_crossbow_is_reloaded_and_that_takes_longer_than_the_shot(world):
    game = game_on(world, field())
    troll = resting(game, TROLL, 55, 10)
    game.fire()
    life = troll.life
    game.fire()
    assert game.hero.loaded and game.messages[-1] == YOU_RELOAD and troll.life == life
    assert game.timeline.now == CROSSBOW.shoot_ticks + CROSSBOW.reload_ticks == 200
    game.fire()
    assert troll.life < life and not game.hero.loaded


def test_aiming_picks_the_next_monster_and_the_shot_goes_there(world):
    game = game_on(world, field())
    near, far = resting(game, TROLL, 54, 10), resting(game, TROLL, 57, 13)
    # The nearest first, then the next, and around again. Aiming takes no time.
    assert [game.aim_next(), game.aim_next(), game.aim_next()] == [near, far, near]
    assert game.aim_next() is far and game.target is far and game.timeline.now == 0
    game.fire()
    assert far.life < TROLL.life and near.life == TROLL.life
    # With nothing in sight there is nothing to aim at.
    empty = game_on(world, field())
    assert empty.aim_next() is None and empty.messages[-1] == NOTHING_TO_AIM_AT


def test_a_line_of_fire_runs_the_same_way_back():
    local = field()
    for start, end in (((50, 10), (57, 13)), ((50, 10), (44, 7)), ((3, 3), (4, 12)), ((20, 5), (11, 5))):
        there, back = cells_between(start, end), cells_between(end, start)
        assert there[-1] == end and back[-1] == start and start not in there
        assert there[:-1] == back[:-1][::-1]  # the same cells in between
        assert line_of_fire(local, start, end) == there
    assert cells_between((5, 5), (5, 5)) == []


def test_a_trunk_a_wall_and_a_pillar_give_cover_and_low_things_do_not(world):
    # A troll far behind a trunk is seen past it, but the trunk stops the bolt. A wall or a pillar hides it.
    for name, told in (("TRUNK", NO_CLEAR_SHOT), ("WALL", NOTHING_TO_SHOOT), ("PILLAR", NOTHING_TO_SHOOT)):
        game = game_on(world, field(**{name: (52, 10)}))
        troll = resting(game, TROLL, 58, 10)
        assert line_of_fire(game.local, game.hero.place, troll.place) is None
        game.fire()
        # No shot, no time lost, and the crossbow is still loaded.
        assert game.messages[-1] == told and troll.life == TROLL.life
        assert game.hero.loaded and game.timeline.now == 0
    # A bolt flies over a bush and over a fallen tree.
    for name in ("BUSH", "LOG"):
        game = game_on(world, field(**{name: (52, 10)}))
        troll = resting(game, TROLL, 58, 10)
        game.fire()
        assert troll.life < TROLL.life
    # One step aside of the trunk and the line is free.
    game = game_on(world, field(TRUNK=(52, 10)))
    troll = resting(game, TROLL, 58, 10)
    game.step(0, 1)
    game.step(0, 1)
    game.fire()
    assert troll.life < TROLL.life


def test_the_crossbow_carries_as_far_as_the_player_sees(world):
    assert CROSSBOW.reach == BOW.reach == DAY_SIGHT
    game = game_on(world, field())
    troll = resting(game, TROLL, 50 + DAY_SIGHT + 1, 10)  # just out of sight, and so out of reach
    game.fire()
    assert game.messages[-1] == NOTHING_TO_SHOOT and troll.life == TROLL.life
    game.step(*EAST)
    game.fire()
    assert troll.life < TROLL.life
    # And with nobody in sight the player is told so.
    empty = game_on(world, field())
    empty.fire()
    assert empty.messages[-1] == NOTHING_TO_SHOOT and empty.hero.loaded


def test_a_shot_hits_whoever_stands_in_its_way(world):
    game = game_on(world, field())
    behind, in_front = resting(game, TROLL, 56, 10), resting(game, WOLF, 53, 10)
    game.aim_next()
    game.aim_next()
    assert game.target is behind
    game.fire()
    assert behind.life == TROLL.life and in_front.life < WOLF.life


# ----- The archer -----


def hunting_archer(game, x, y, ticks_from_now=1) -> Creature:
    archer = Creature(ARCHER, x, y, mood=Mood.HUNTING, last_seen=game.hero.place)
    game.add_monster(archer, ticks_from_now=ticks_from_now)
    return archer


def test_an_archer_shoots_and_then_has_to_nock_an_arrow(world):
    game = game_on(world, field())
    archer = hunting_archer(game, 56, 10)
    game.wait()
    least, most = BOW.damage
    assert PLAYER.life - most <= game.hero.life <= PLAYER.life - least
    assert game.messages[-1] == "The archer shoots you." and not archer.loaded
    life = game.hero.life
    # A beat for the shot, a beat and a half for the next arrow: only then can it shoot again.
    game.wait()
    assert game.messages[-1] == "The archer nocks an arrow." and archer.loaded and game.hero.life == life
    game.wait()
    assert game.hero.life < life and game.timeline.now == 300  # its second shot came at tick 251: 1 + 100 + 150


def test_an_archer_out_of_reach_or_behind_cover_goes_where_it_can_shoot(world):
    # Too far: it comes closer until the player is in reach, and shoots from as far as it can.
    game = game_on(world, field())
    archer = hunting_archer(game, 50 + BOW.reach + 3, 10)
    for _ in range(6):
        game.wait()
    assert game.hero.life < PLAYER.life and archer.x == 50 + BOW.reach
    # It sees the player past a trunk, but the trunk is in its line: it steps aside to a cell
    # with a free line, and shoots from there.
    game = game_on(world, field(TRUNK=(55, 10)))
    archer = hunting_archer(game, 57, 10)
    game.wait()
    assert game.hero.life == PLAYER.life and archer.place != (57, 10)
    assert line_of_fire(game.local, archer.place, game.hero.place) is not None
    game.wait()
    assert game.hero.life < PLAYER.life


def test_an_archer_does_not_shoot_its_friends_in_the_back(world):
    game = game_on(world, field())
    troll = Creature(TROLL, 53, 10)
    game.add_monster(troll, ticks_from_now=100_000)
    archer = hunting_archer(game, 56, 10)
    game.wait()
    # The troll stands in its line: it does not shoot, it steps to a cell from which its line is free.
    assert troll.life == TROLL.life and game.hero.life == PLAYER.life and archer.loaded
    assert archer.place != (56, 10)
    way = line_of_fire(game.local, archer.place, game.hero.place)
    assert way is not None and troll.place not in way
    game.wait()
    assert game.hero.life < PLAYER.life and troll.life == TROLL.life


def test_an_archer_that_has_shot_steps_back_once_when_the_player_is_close(world):
    game = game_on(world, field())
    archer = hunting_archer(game, 51, 10)
    game.hero.life = 10_000
    game.wait()  # it shoots from right beside the player
    assert not archer.loaded and archer.place == (51, 10)
    game.wait()  # its bow is empty and the player is close: one step back
    assert archer.place[0] == 52 and not archer.loaded
    game.step(*EAST)  # the player follows
    # It does not keep running: it stands and makes its bow ready.
    assert archer.place[0] == 52 and archer.loaded and game.messages[-1] == "The archer nocks an arrow."


def test_an_archer_far_from_the_player_stays_where_it_is(world):
    game = game_on(world, field())
    archer = hunting_archer(game, 56, 10)
    for _ in range(8):
        game.wait()
    assert archer.place == (56, 10)


def test_archers_call_each_other(world):
    game = game_on(world, field())
    scout, other = Creature(ARCHER, 58, 10), Creature(ARCHER, 85, 10)
    form_pack([scout, other])
    game.add_monster(scout, ticks_from_now=1)
    game.add_monster(other, ticks_from_now=100_000)
    game.wait()
    seen = game.messages.index("An archer has seen you.")
    assert game.messages[seen + 1] == "The archer shouts for help."
    assert other.mood is Mood.SEARCHING


# ----- On the screen -----


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def text_of(console, x, y, width, height) -> str:
    return "\n".join("".join(chr(code) for code in console.rgb["ch"][x : x + width, row]) for row in range(y, y + height))


def test_f_shoots_tab_aims_and_the_screen_shows_the_crossbow_and_the_target():
    now = [100.0]
    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: now[0])
    game = screen.game
    game.player_x, game.player_y = 53, 85  # the forest nearest to the start
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game.monsters.clear()
    hero = game.hero
    spots = [(hero.x + 3, hero.y), (hero.x, hero.y + 4)]
    assert all(line_of_fire(game.local, hero.place, spot) and game.local.can_stand(*spot) for spot in spots)
    near, far = [Creature(TROLL, *spot) for spot in spots]
    for troll in (near, far):
        game.add_monster(troll, ticks_from_now=100_000)

    def drawn():
        console = new_console()
        screen.draw(console)
        return console

    def ground_under(creature):
        cell = (creature.x - screen.local_camera_x, creature.y - screen.local_camera_y)
        return tuple(int(part) for part in drawn().rgb["bg"][cell][:3])

    console = drawn()
    # The crossbow has a tile of its own in the panel of the skills, on F; the keys are in the help.
    assert "F → Crossbow" in text_of(console, 20, 35, 38, 10)
    assert "? help" in text_of(console, 20, 35, 38, 10)
    # Tab aims: the last panel shows the monster, and it stands on a ground of its own.
    screen.handle_event(key(tcod.event.KeySym.TAB))
    assert game.target is near and ground_under(near) == TARGET_BACK and ground_under(far) != TARGET_BACK
    assert "TARGET" in text_of(drawn(), 58, 35, 22, 10)
    screen.handle_event(key(tcod.event.KeySym.TAB))
    assert game.target is far and ground_under(far) == TARGET_BACK
    # F raises the aim on it, F again shoots, and a third F reloads.
    screen.handle_event(key(tcod.event.KeySym.F))
    assert screen.crosshair == far.place and far.life == TROLL.life
    screen.handle_event(key(tcod.event.KeySym.F))
    assert far.life < TROLL.life and near.life == TROLL.life
    assert "F → Reload" in text_of(drawn(), 20, 35, 38, 10)  # empty: F now reloads
    screen.handle_event(key(tcod.event.KeySym.F))
    assert "F → Crossbow" in text_of(drawn(), 20, 35, 38, 10) and far.life + near.life > TROLL.life


def test_the_last_panel_tells_whether_an_archer_can_shoot():
    screen = MapScreen(seed=1, weather_number=1)
    game = screen.game
    game.player_x, game.player_y = 53, 85
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game.monsters.clear()
    archer = Creature(ARCHER, game.hero.x + 2, game.hero.y)
    game.add_monster(archer, ticks_from_now=100_000)
    assert screen._monster_lines(archer)[-1] == "Bow: ready"
    archer.loaded = False
    assert screen._monster_lines(archer)[-1] == "Bow: not ready"
