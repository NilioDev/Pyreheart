"""Monsters on the local map: they take their turns, see the player, hunt and give up."""

import numpy as np
import pytest
import tcod.event

from pyreheart.game import Game
from pyreheart.game.creatures import TROLL, WOLF, Creature, Mood
from pyreheart.game.encounters import CAMP_KEEPS_WITHIN, GROUPS_APART
from pyreheart.game.events import CombatEnded, CombatStarted
from pyreheart.game.minds import NOTICE_TICKS
from pyreheart.local import Ground, LocalMap
from pyreheart.local.sight import line_of_sight
from pyreheart.ui.map_screen import MAP_AREA, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world

NOON = 12 * 60
MIDNIGHT = 24 * 60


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


def game_on(world, local, minutes=NOON) -> Game:
    """A game in which the player stands on this local map, with no monsters yet.

    These tests are about who walks where. The player gets life to spare,
    so that no bite ends a test early (fighting has tests of its own).
    """
    game = Game(world, local.region_x, local.region_y)
    game.weather_number = 1
    game.clock.advance(minutes - game.clock.minutes)
    game.arrive_on(local, monsters=[])
    game.hero.life = 10_000
    return game


def distance(game, monster) -> int:
    return max(abs(monster.x - game.hero.x), abs(monster.y - game.hero.y))


def test_a_wolf_catches_up_and_a_troll_falls_behind(world):
    game = game_on(world, field())
    # Both stay within sight (DAY_SIGHT, 12 cells) all along.
    wolf, troll = Creature(WOLF, 61, 10), Creature(TROLL, 55, 10)
    for monster in (wolf, troll):
        monster.mood = Mood.HUNTING  # they have seen the player already
        monster.last_seen = game.hero.place
        game.add_monster(monster, ticks_from_now=1)
    wolf_gap, troll_gap = distance(game, wolf), distance(game, troll)
    for _ in range(15):  # the player runs away to the west
        assert game.step(-1, 0).moved
    # In 15 beats the wolf takes 25 steps and the troll 10.
    assert distance(game, wolf) == wolf_gap - 10
    assert distance(game, troll) == troll_gap + 5


def test_a_monster_sees_the_player_is_startled_and_then_hunts(world):
    game = game_on(world, field())
    heard = []
    game.events.subscribe(CombatStarted, heard.append)
    wolf = Creature(WOLF, 58, 10)  # eight cells off: close enough to be noticed (NOTICE_SIGHT)
    game.add_monster(wolf, ticks_from_now=10)
    game.wait()
    assert wolf.mood is Mood.HUNTING and wolf.last_seen == game.hero.place
    assert game.messages[-1] == "A wolf has seen you."
    assert len(heard) == 1 and game.in_a_fight
    # It was startled first: after one beat it has had time for one step only.
    steps = (100 - 10 - NOTICE_TICKS) // wolf.step_ticks + 1
    assert distance(game, wolf) == 8 - steps
    for _ in range(12):
        game.wait()
    # It comes up to the player and stays next to them.
    assert distance(game, wolf) == 1


def test_far_away_or_behind_a_wall_the_player_is_not_seen(world):
    game = game_on(world, field())
    far = Creature(WOLF, 50 + WOLF.sight + 3, 10)
    game.add_monster(far)
    local = game.local
    local.ground[45, :] = Ground.WALL
    hidden = Creature(TROLL, 40, 10)
    game.add_monster(hidden)
    for _ in range(3):
        game.wait()
    assert far.mood is Mood.WANDERING and hidden.mood is Mood.WANDERING
    assert not game.in_a_fight


def test_at_night_a_troll_sees_less_far(world):
    by_day, by_night = game_on(world, field(), NOON), game_on(world, field(), MIDNIGHT)
    assert by_day.daylight_here == 1.0 and by_night.daylight_here == 0.0
    trolls = []
    for game in (by_day, by_night):
        # Eight cells off: by day it notices the player there, at night it does not.
        troll = Creature(TROLL, 58, 10)
        game.add_monster(troll, ticks_from_now=1)
        game.wait()
        trolls.append(troll)
    assert trolls[0].mood is Mood.HUNTING and trolls[1].mood is Mood.WANDERING


def test_a_tree_is_a_place_to_hide(world):
    local = field()
    local.ground[52, 10] = Ground.TRUNK
    # Close behind the trunk you are hidden; you yourself look past it.
    assert not line_of_sight(local, (60, 10), (51, 10))
    assert line_of_sight(local, (51, 10), (60, 10))
    # Far behind the trunk it hides nothing, and a wall hides everything.
    assert line_of_sight(local, (60, 10), (40, 10))
    local.ground[52, 10] = Ground.WALL
    assert not line_of_sight(local, (60, 10), (40, 10))


def test_nobody_walks_through_anybody(world):
    local = field()
    local.ground[:, :10] = Ground.WALL  # a corridor of one cell wide ...
    local.ground[:, 11:] = Ground.WALL
    game = game_on(world, local)
    first, second = Creature(WOLF, 56, 10), Creature(WOLF, 58, 10)
    for wolf in (first, second):
        game.add_monster(wolf, ticks_from_now=1)
    for _ in range(10):
        game.wait()
    # ... so the wolves stand in a row: the first next to the player, the second behind it.
    assert (first.place, second.place) == ((51, 10), (52, 10))
    # The player cannot walk through the first wolf either: that step is a blow (see test_close_combat.py).
    assert not game.step(1, 0).moved and game.hero.place == (50, 10)


def test_a_pack_flows_around_whoever_is_in_front(world):
    game = game_on(world, field())
    wolves = [Creature(WOLF, 54 + number, 10) for number in range(4)]
    for wolf in wolves:
        game.add_monster(wolf, ticks_from_now=1)
    for _ in range(25):
        game.wait()
    places = {wolf.place for wolf in wolves}
    assert len(places) == 4  # each on a cell of its own
    assert all(distance(game, wolf) == 1 for wolf in wolves)  # all four around the player


def test_a_monster_that_loses_the_player_searches_and_then_gives_up(world):
    local = field()
    local.ground[40, 3:18] = Ground.WALL  # a wall to hide behind
    game = game_on(world, local, MIDNIGHT)
    heard = []
    game.events.subscribe(CombatEnded, heard.append)
    troll = Creature(TROLL, 55, 10)
    game.add_monster(troll, ticks_from_now=1)
    game.wait()
    assert troll.mood is Mood.HUNTING
    # The player runs around the wall, out of the troll's sight, and waits there.
    moods = []
    for step in [(-1, -1)] * 8 + [(-1, 0)] * 4 + [(-1, 1)] * 8 + [None] * 40:
        if step is None:
            game.wait()
        else:
            assert game.step(*step).moved
        if troll.mood is not (moods or [None])[-1]:
            moods.append(troll.mood)
    # The troll goes to look where it last saw the player, then gives up.
    assert moods == [Mood.HUNTING, Mood.SEARCHING, Mood.WANDERING]
    assert not game.in_a_fight and len(heard) == 1


def test_a_searching_monster_that_finds_the_player_again_is_not_startled_twice(world):
    game = game_on(world, field())
    started = []
    game.events.subscribe(CombatStarted, started.append)
    wolf = Creature(WOLF, 60, 10, mood=Mood.SEARCHING, last_seen=(55, 10))
    game.add_monster(wolf, ticks_from_now=1)
    game.wait()
    # It hunts at once: two steps in this beat, where a startled wolf takes one.
    assert wolf.mood is Mood.HUNTING and distance(game, wolf) == 8
    # It was after the player already, so no new fight starts and nothing is told.
    assert started == [] and "A wolf has seen you." not in game.messages


def test_the_same_game_played_the_same_way_goes_the_same_way(world):
    def play():
        game = Game(world, 53, 85)
        game.weather_number = 1
        game.enter_region()
        for step in [(1, 0)] * 12 + [(0, 1)] * 6 + [(-1, -1)] * 9:
            game.step(*step)
        return [(monster.kind.name, monster.place, monster.mood) for monster in game.monsters]

    assert play() == play()


def test_every_forest_has_three_groups_that_have_not_seen_the_player(world):
    game = Game(world, 53, 85)
    game.enter_region()
    names = [monster.kind.name for monster in game.monsters]
    assert names == ["Wolf", "Wolf", "Wolf", "Shaman", "Troll", "Archer", "Archer", "Wolf", "Wolf"]
    assert len({monster.place for monster in game.monsters}) == 9  # each on a cell of its own
    for monster in game.monsters:
        assert game.local.can_stand(*monster.place)
        assert np.hypot(monster.x - game.hero.x, monster.y - game.hero.y) > monster.kind.sight
        assert monster.mood is Mood.WANDERING
    *pack, troll, first, second, loose, other = game.monsters
    # The wolves and their shaman are one pack and start close together: the wolves lead, the shaman follows.
    leader = pack[0]
    assert all(member.pack == pack and member.leader is leader for member in pack)
    assert all(max(abs(member.x - leader.x), abs(member.y - leader.y)) <= 3 for member in pack)
    # The troll and the two archers are of one camp: they stand around its fire, and keep to it.
    camp = game.local.camp
    for member in (troll, first, second):
        assert member.pack == [troll, first, second] and member.home == camp
        assert max(abs(member.x - camp[0]), abs(member.y - camp[1])) <= CAMP_KEEPS_WITHIN
    # The two loose wolves are each on their own.
    assert loose.pack is None and other.pack is None and loose.home is None
    # The groups start apart, so the player can take them on one at a time.
    starts = [leader.place, camp, loose.place, other.place]
    for number, start in enumerate(starts):
        for further in starts[number + 1 :]:
            assert np.hypot(start[0] - further[0], start[1] - further[1]) >= GROUPS_APART
    game.leave_region()
    assert game.monsters == [] and game.hero is None


def test_time_on_the_clock_follows_the_beats(world):
    game = game_on(world, field())
    game.add_monster(Creature(WOLF, 60, 10))
    minutes = game.clock.minutes
    for _ in range(6):  # six beats of ten seconds
        game.wait()
    assert game.clock.minutes == minutes + 1 and game.timeline.now == 600


def test_who_is_next_shows_the_player_first_and_only_hunters_in_sight(world):
    game = game_on(world, field())
    assert game.who_is_next(8) == [game.hero] * 8
    wolf, troll = Creature(WOLF, 56, 10), Creature(TROLL, 58, 10)
    wolf.mood = troll.mood = Mood.HUNTING
    game.add_monster(wolf, ticks_from_now=30)
    game.add_monster(troll, ticks_from_now=150)
    letters = "".join(creature.kind.letter for creature in game.who_is_next(8))
    # The wolf acts at 30, 90, 150, 210 ..., the player at 0, 100, 200, the troll at 150.
    assert letters == "@ww@wT@w"
    # A hunter the player does not see is left out of the forecast.
    game.local_visible[wolf.x, wolf.y] = False
    assert "w" not in "".join(creature.kind.letter for creature in game.who_is_next(8))
    # The forecast changed nothing.
    assert game.timeline.ticks_until(wolf) == 30 and game.timeline.ticks_until(game.hero) is None


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def test_the_screen_shows_a_monster_in_sight_and_who_is_next():
    screen = MapScreen(seed=1, weather_number=1)
    game = screen.game
    game.player_x, game.player_y = 53, 85  # the forest nearest to the start
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    wolf = next(monster for monster in game.monsters if monster.kind is WOLF)

    def shown():
        console = new_console()
        screen.draw(console)
        letters = console.rgb["ch"]
        cell = (wolf.x - screen.local_camera_x, wolf.y - screen.local_camera_y)
        text = "".join(chr(code) for code in letters[:, 35])  # the bottom row of the local map
        return MAP_AREA.contains(*cell) and letters[cell] == ord("w"), "Next @" in text

    # Out of sight the wolf is not drawn.
    wolf.x, wolf.y = game.hero.x + 5, game.hero.y
    game.local_visible[wolf.x, wolf.y] = False
    assert shown() == (False, False)
    # In sight it is; and once it hunts the player, the bar shows who is next.
    game.local_visible[wolf.x, wolf.y] = True
    assert shown() == (True, False)
    wolf.mood = Mood.HUNTING
    assert shown() == (True, True)
    # Looking at it tells what it is and when it acts.
    screen.look = wolf.place
    lines = screen._location_lines()
    assert lines[0] == "Wolf" and lines[1] == "Hunts you" and lines[2].startswith("Acts in ")
    assert screen._monster_shown() is wolf


def test_the_player_sees_a_calm_monster_before_it_notices_them(world):
    from pyreheart.local.sight import DAY_SIGHT, NOTICE_SIGHT

    game = game_on(world, field())
    assert game.sight_here == DAY_SIGHT == 12
    wolf = Creature(WOLF, 50 + NOTICE_SIGHT + 1, 10)  # ten cells off: in sight, but too far to notice the player
    game.add_monster(wolf, ticks_from_now=1)
    game.wait()
    assert wolf.mood is Mood.WANDERING and wolf in game.monsters_in_sight
    # One that hunts the player sees as far as the player does.
    hunter = Creature(WOLF, 50 + DAY_SIGHT, 10, mood=Mood.SEARCHING, last_seen=(56, 10))
    game.add_monster(hunter, ticks_from_now=1)
    game.wait()
    assert hunter.mood is Mood.HUNTING


def test_mist_and_rain_take_up_to_half_of_sight():
    from pyreheart.local.sight import DAY_SIGHT, sight_radius, weather_sight

    assert weather_sight(0.0, 0.0, 0.0) == 1.0
    assert weather_sight(0.0, 0.4, 0.0) == 1.0  # a shower takes nothing
    assert weather_sight(1.0, 0.0, 0.0) == weather_sight(0.0, 1.0, 0.0) == weather_sight(0.0, 0.0, 1.0) == 0.5
    assert sight_radius(1.0, weather_sight(1.0, 0.0, 0.0)) == DAY_SIGHT // 2
