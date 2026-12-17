"""Fighting from close by: blows, life, dying and trying again."""

import numpy as np
import pytest
import tcod.event

from pyreheart.game import Game
from pyreheart.game.creatures import PLAYER, TROLL, WOLF, Creature, Mood, Speed
from pyreheart.game.events import CombatEnded, CombatStarted
from pyreheart.game.game import BACK_WHERE_YOU_CAME_IN, NO_MONSTER_LEFT, YOU_FALL
from pyreheart.local import LocalMap
from pyreheart.ui.hud import TARGET_PANEL, YOU_PANEL
from pyreheart.ui.map_screen import LIFE, MAP_AREA, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world

NOON = 12 * 60
EAST = (1, 0)


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


def field(width=100, height=21, arrival=(50, 10)) -> LocalMap:
    """An open field of grass, to try the rules without trees in the way."""
    ground = np.zeros((width, height), dtype=np.int8)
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


def next_to_the_player(game, kind, ticks_from_now=1_000, **more) -> Creature:
    """Put a monster on the cell east of the player. By default it does nothing for ten beats."""
    monster = Creature(kind, game.hero.x + 1, game.hero.y, **more)
    game.add_monster(monster, ticks_from_now=ticks_from_now)
    return monster


def test_walking_into_a_monster_strikes_it(world):
    game = game_on(world, field())
    troll = next_to_the_player(game, TROLL, mood=Mood.HUNTING)
    step = game.step(*EAST)
    least, most = PLAYER.damage
    assert TROLL.life - most <= troll.life <= TROLL.life - least
    assert not step.moved and game.hero.place == (50, 10)  # the player stays where they are
    assert game.timeline.now == 100  # a blow of the sword takes one beat
    assert game.messages[-1] == "You hit the troll." and game.target is troll


def test_a_faster_arm_strikes_more_often(world):
    game = game_on(world, field())
    next_to_the_player(game, TROLL, mood=Mood.HUNTING)
    game.hero.speed[Speed.ATTACK] = 200
    game.step(*EAST)
    assert game.timeline.now == 50
    game.hero.speed[Speed.MOVE] = 200  # fast legs do not make the arm faster
    game.step(*EAST)
    assert game.timeline.now == 100


def test_a_monster_without_life_dies_and_its_corpse_stays(world):
    game = game_on(world, field())
    ended = []
    game.events.subscribe(CombatEnded, ended.append)
    wolf = next_to_the_player(game, WOLF, mood=Mood.HUNTING)
    blows = 0
    while wolf in game.monsters:
        game.step(*EAST)
        blows += 1
    assert blows == 2  # 12 life, 6 to 9 a blow
    assert game.messages[-2:] == ["You kill the wolf.", NO_MONSTER_LEFT]
    assert game.timeline.ticks_until(wolf) is None  # it will never act again
    assert [(corpse.kind, corpse.place) for corpse in game.corpses] == [(WOLF, (51, 10))]
    assert game.target is None and not game.in_a_fight and len(ended) == 1
    # Now the way is free: the player walks over the corpse.
    assert game.step(*EAST).moved and game.hero.place == (51, 10)


def test_a_monster_next_to_the_player_strikes_blow_after_blow(world):
    game = game_on(world, field())
    next_to_the_player(game, WOLF, ticks_from_now=1, mood=Mood.HUNTING)
    for _ in range(4):
        game.wait()
    # A bite takes 0.8 beat: at tick 1, 81, 161, 241 and 321.
    bites = [message for message in game.messages if message == "The wolf bites you."]
    least, most = WOLF.damage
    assert len(bites) == 5
    assert PLAYER.life - 5 * most <= game.hero.life <= PLAYER.life - 5 * least


def test_a_monster_struck_unawares_turns_on_the_player_after_half_a_beat(world):
    game = game_on(world, field())
    started = []
    game.events.subscribe(CombatStarted, started.append)
    wolf = next_to_the_player(game, WOLF)  # it rests, and will for ten beats more
    wolf.life = 1_000
    game.step(*EAST)
    assert wolf.mood is Mood.HUNTING and len(started) == 1
    # Half a beat after the blow it bit back, and it is next when that bite is over.
    assert game.messages[-1] == "The wolf bites you."
    assert game.timeline.ticks_until(wolf) == 50 + WOLF.blow_ticks - 100


def test_the_player_falls_and_tries_again(world):
    game = game_on(world, field())
    wolf = next_to_the_player(game, WOLF, ticks_from_now=1, mood=Mood.HUNTING)
    other = Creature(WOLF, 49, 10, mood=Mood.HUNTING)
    game.add_monster(other, ticks_from_now=2)
    game.hero.life = 1
    game.wait()
    assert game.fallen and game.hero.life <= 0
    # The first bite felled the player; the other wolf did not get to bite any more.
    assert game.messages[-2:] == ["The wolf bites you.", YOU_FALL]
    # Nothing the player does counts until they try again.
    now = game.timeline.now
    game.wait()
    assert not game.step(*EAST).moved and game.timeline.now == now and wolf.life == WOLF.life
    assert game.who_is_next(8) == []
    game.try_again()
    assert not game.fallen and game.hero.life == PLAYER.life and game.hero.place == (50, 10)
    assert game.messages[-1] == BACK_WHERE_YOU_CAME_IN
    # The map is as it was when the player first came: its own monsters, no corpses.
    names = sorted(monster.kind.name for monster in game.monsters)
    assert names == ["Archer", "Archer", "Shaman", "Troll", "Wolf", "Wolf", "Wolf", "Wolf", "Wolf"]
    assert all(monster.mood is Mood.WANDERING for monster in game.monsters) and game.corpses == []


def test_the_same_fight_fought_the_same_way_goes_the_same_way(world):
    def fight():
        game = game_on(world, field())
        troll = next_to_the_player(game, TROLL, ticks_from_now=1, mood=Mood.HUNTING)
        for _ in range(4):
            game.step(*EAST)
        return game.hero.life, troll.life, list(game.messages)

    assert fight() == fight()


def test_who_is_next_counts_on_blows_from_a_monster_next_to_the_player(world):
    game = game_on(world, field())
    next_to_the_player(game, WOLF, ticks_from_now=30, mood=Mood.HUNTING)
    letters = "".join(creature.kind.letter for creature in game.who_is_next(6))
    # The wolf bites at 30, 110 and 190 (a bite takes 0.8 beat), the player acts at 0, 100 and 200.
    assert letters == "@w@ww@"


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def text_of(console, x, y, width, height) -> str:
    return "\n".join("".join(chr(code) for code in console.rgb["ch"][x : x + width, row]) for row in range(y, y + height))


def filled(console, panel, row=0) -> int:
    """How many cells of the bar of life in a panel are full: they have the colour of life behind them.

    The bar is on the first row under the empty row below the title (``row`` 0), or the next one.
    """
    inner = panel.inner
    y = inner.y + 1 + row
    return sum(tuple(console.rgb["bg"][x, y][:3]) == LIFE for x in range(inner.x, inner.x + inner.width))


def test_the_screen_shows_life_the_target_a_corpse_and_the_fall():
    now = [100.0]  # the seconds of the real world; the look of a blow takes a moment of them
    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: now[0])
    game = screen.game
    game.player_x, game.player_y = 53, 85  # the forest nearest to the start
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game.monsters.clear()
    east = (game.hero.x + 1, game.hero.y)
    assert game.local.can_stand(*east)

    def drawn():
        console = new_console()
        screen.draw(console)
        return console

    console = drawn()
    you = text_of(console, 0, 35, 20, 10)
    assert "YOU" in you and f"{PLAYER.life}/{PLAYER.life}" in you
    full_bar = filled(console, YOU_PANEL)

    # A blow on a wolf: the last panel is about the monster the player struck.
    wolf = Creature(WOLF, *east, mood=Mood.HUNTING)
    game.add_monster(wolf, ticks_from_now=1)
    screen.walk(*EAST)
    console = drawn()
    target = text_of(console, 58, 35, 22, 10)
    assert "TARGET" in target and "Wolf" in target and "Hunts you" in target and "A blow: 0.8 beats" in target
    assert 0 < filled(console, TARGET_PANEL, row=1) < TARGET_PANEL.inner.width  # its bar is no longer full
    assert filled(console, YOU_PANEL) < full_bar  # and neither is the player's: it bit back
    assert "The wolf bites you." in text_of(console, 0, 0, 80, 4)

    # A dead monster leaves a "%" where it fell.
    wolf.life = 1
    screen.walk(*EAST)
    now[0] += 3.0  # when the look of its death has played
    console = drawn()
    cell = (east[0] - screen.local_camera_x, east[1] - screen.local_camera_y)
    assert MAP_AREA.contains(*cell) and console.rgb["ch"][cell] == ord("%")
    assert "TARGET" not in text_of(console, 58, 35, 22, 10)
    screen.look = east
    assert screen._location_lines()[0] == "Dead wolf"

    # The player falls: the screen says so, and only Enter does something.
    wolf = Creature(WOLF, game.hero.x - 1, game.hero.y, mood=Mood.HUNTING)
    game.add_monster(wolf, ticks_from_now=1)
    game.hero.life = 1
    screen.wait()
    assert game.fallen and "You have fallen" in text_of(drawn(), 0, 0, 80, 35)
    screen.handle_event(key(tcod.event.KeySym.RIGHT))
    assert game.fallen
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    assert not game.fallen and game.hero.life == PLAYER.life
    assert "You have fallen" not in text_of(drawn(), 0, 0, 80, 35)


def test_the_number_pad_is_not_needed_to_strike_diagonally():
    screen = MapScreen(seed=1, weather_number=1)
    game = screen.game
    game.player_x, game.player_y = 53, 85
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game.monsters.clear()
    place = (game.hero.x + 1, game.hero.y + 1)
    troll = Creature(TROLL, *place, mood=Mood.HUNTING)
    game.add_monster(troll, ticks_from_now=1_000)
    screen.handle_event(key(tcod.event.KeySym.PAGEDOWN))
    assert troll.life < TROLL.life
