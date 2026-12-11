"""The pack of wolves and the heavy blow of the troll."""

import numpy as np
import pytest
import tcod.event

from pyreheart.game import Game
from pyreheart.game.creatures import PLAYER, TROLL, WOLF, Creature, Mood, cells_of_blow, form_pack
from pyreheart.game.events import CombatStarted, HeavyBlowLanded
from pyreheart.game.minds import NOTICE_TICKS
from pyreheart.local import LocalMap
from pyreheart.ui.map_screen import MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world

NOON = 12 * 60
EAST, WEST = (1, 0), (-1, 0)
HEAVY = TROLL.heavy_blow
# A troll east of the player at (50, 10) aims at the player: the cell itself and the two beside it.
CELLS = ((50, 10), (50, 11), (50, 9))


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


def with_a_troll(world) -> tuple[Game, Creature]:
    """A troll east of the player that hunts them; a tick from now it raises its club."""
    game = game_on(world, field())
    troll = Creature(TROLL, 51, 10, mood=Mood.HUNTING)
    game.add_monster(troll, ticks_from_now=1)
    return game, troll


def distance(first: Creature, second: Creature) -> int:
    return max(abs(first.x - second.x), abs(first.y - second.y))


# ----- The heavy blow -----


def test_a_heavy_blow_comes_down_on_the_cell_aimed_at_and_the_two_beside_it():
    assert cells_of_blow((51, 10), (50, 10)) == CELLS
    assert cells_of_blow((10, 10), (11, 11)) == ((11, 11), (11, 10), (10, 11))
    for step_x, step_y in ((0, -1), (1, -1), (1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1)):
        cells = cells_of_blow((10, 10), (10 + step_x, 10 + step_y))
        assert cells[0] == (10 + step_x, 10 + step_y) and len(set(cells)) == 3
        assert all(max(abs(x - 10), abs(y - 10)) == 1 for x, y in cells)  # an arc right in front of the striker


def test_a_troll_raises_its_club_and_it_lands_two_beats_later(world):
    game, troll = with_a_troll(world)
    game.wait()
    # The club is up: nothing has hit the player yet, and the ground knows where it will land.
    blow = game.raised_by(troll)
    assert blow is not None and blow.cells == CELLS and game.raised == [blow]
    assert game.messages[-1] == "The troll raises its club." and game.hero.life == PLAYER.life
    assert game.timeline.ticks_until(blow) == HEAVY.wind_up_ticks + 1 - 100
    # The number is how many actions the player has left: two, then one.
    assert game.actions_before(blow) == 2
    game.wait()
    assert game.actions_before(blow) == 1 and game.hero.life == PLAYER.life
    # The player stays where they are: it lands, and hard.
    game.wait()
    least, most = HEAVY.damage
    assert PLAYER.life - most <= game.hero.life <= PLAYER.life - least
    assert game.raised == [] and game.messages[-1] == "The troll smashes you."
    # After the blow the troll has to recover before it does anything.
    assert game.timeline.ticks_until(troll) == 1 + HEAVY.wind_up_ticks + HEAVY.recover_ticks - 300


def test_whoever_steps_off_the_cells_is_missed(world):
    for step in (WEST, (1, -1)):  # out of reach, or around the troll and still next to it
        game, troll = with_a_troll(world)
        landed = []
        game.events.subscribe(HeavyBlowLanded, landed.append)
        game.wait()
        game.wait()
        game.step(*step)  # the last action before it lands
        assert game.hero.life == PLAYER.life and game.raised == []
        assert game.messages[-1] == "The club of the troll slams into the ground."
        assert [event.cells for event in landed] == [CELLS] and landed[0].attacker is troll
    assert troll.next_to(*game.hero.place)


def test_the_blow_lands_where_it_was_aimed_also_when_the_player_comes_back(world):
    game, troll = with_a_troll(world)
    game.wait()
    game.step(*WEST)
    game.step(*EAST)  # back onto the cell: one action too many
    assert game.hero.life < PLAYER.life


def test_a_troll_that_dies_with_its_club_up_never_brings_it_down(world):
    game, troll = with_a_troll(world)
    game.wait()
    blow = game.raised_by(troll)
    troll.life = 1
    game.step(*EAST)
    assert game.monsters == [] and game.raised == [] and game.timeline.ticks_until(blow) is None
    for _ in range(4):
        game.wait()
    assert game.hero.life == PLAYER.life


def test_a_heavy_blow_hits_whoever_stands_on_its_cells_also_a_wolf(world):
    game, troll = with_a_troll(world)
    wolf = Creature(WOLF, 50, 11)  # it rests beside the player, on a cell of the blow
    game.add_monster(wolf, ticks_from_now=10_000)
    game.wait()
    game.wait()
    game.step(*WEST)
    assert game.hero.life == PLAYER.life and wolf not in game.monsters
    assert game.messages[-1] == "The troll kills the wolf." and game.corpse_at(50, 11).kind is WOLF
    # A troll never hits itself, and a blow that hit someone did not slam into the ground.
    assert troll.life == TROLL.life and "slams" not in " ".join(game.messages)


def test_who_is_next_shows_the_moment_the_blow_lands(world):
    game, troll = with_a_troll(world)
    game.wait()
    blow = game.raised_by(troll)
    # You, you, the blow lands, you, and then the troll is ready again.
    assert game.who_is_next(5) == [game.hero, game.hero, blow, game.hero, troll]
    game.wait()
    assert game.who_is_next(3) == [game.hero, blow, game.hero]


def test_the_same_fight_with_a_troll_goes_the_same_way(world):
    def fight():
        game, troll = with_a_troll(world)
        for _ in range(12):
            game.step(*EAST)
        return game.hero.life, troll.life, list(game.messages)

    assert fight() == fight()


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def text_of(console, x, y, width, height) -> str:
    return "\n".join("".join(chr(code) for code in console.rgb["ch"][x : x + width, row]) for row in range(y, y + height))


def test_the_screen_shows_the_blow_that_is_on_its_way():
    now = [100.0]
    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: now[0])
    game = screen.game
    game.player_x, game.player_y = 33, 73  # the forest nearest to the start
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game.monsters.clear()
    hero = game.hero
    east = (hero.x + 1, hero.y)
    assert all(game.local.can_stand(hero.x + x, hero.y + y) for x in (0, 1) for y in (-1, 0, 1))
    troll = Creature(TROLL, *east, mood=Mood.HUNTING)
    game.add_monster(troll, ticks_from_now=1)
    screen.wait()

    def drawn():
        console = new_console()
        screen.draw(console)
        return console

    def on_screen(x, y):
        return x - screen.local_camera_x, y - screen.local_camera_y

    before = drawn()
    # The cells of the blow glow red, and one of them shows the two actions the player has left.
    for step_y in (-1, 0, 1):
        red, green, _ = (int(part) for part in before.rgb["bg"][on_screen(hero.x, hero.y + step_y)][:3])
        assert red > green + 60
    assert chr(before.rgb["ch"][on_screen(hero.x, hero.y + 1)]) == "2"
    # The row of who is next shows when it lands, and the last panel what the troll is doing.
    assert "@ @ ! @ T" in text_of(before, 0, 35, 20, 10)
    screen.look = east
    panel = text_of(drawn(), 58, 35, 22, 10)
    assert "Raises its club" in panel and "Lands in 2 actions" in panel and "Club: 2.0 beats" in panel
    screen.wait()
    screen.look = east  # the player points at the troll again
    assert chr(drawn().rgb["ch"][on_screen(hero.x, hero.y + 1)]) == "1"
    assert "Lands in 1 action " in text_of(drawn(), 58, 35, 22, 10)
    # It lands: the glow is gone, dust hangs over the cells, and the troll is back to what it was doing.
    screen.wait()
    screen.look = east
    after = drawn()
    assert chr(after.rgb["ch"][on_screen(hero.x, hero.y + 1)]) in "▓▒░"
    assert "The troll smashes you." in text_of(after, 20, 35, 38, 10)
    assert "Hunts you" in text_of(after, 58, 35, 22, 10)


# ----- The pack -----


def pack_on(game, *places, awake=None) -> list[Creature]:
    """A pack of wolves on these places. They rest for a long time, except the one that is ``awake``."""
    wolves = [Creature(WOLF, *place) for place in places]
    form_pack(wolves)
    for number, wolf in enumerate(wolves):
        game.add_monster(wolf, ticks_from_now=1 if number == awake else 100_000)
    return wolves


def test_a_wolf_that_sees_the_player_calls_its_pack(world):
    game = game_on(world, field())
    started = []
    game.events.subscribe(CombatStarted, started.append)
    # One wolf close enough to see the player, two far out of sight.
    scout, second, third = pack_on(game, (60, 10), (85, 8), (86, 12), awake=0)
    game.wait()
    assert scout.mood is Mood.HUNTING and len(started) == 1
    assert game.messages[-2:] == ["A wolf has seen you.", "The wolf howls. Its pack comes for you."]
    # The others have not seen the player, but half a beat later they were on their way to where the player is.
    for wolf, started_at in ((second, 85), (third, 86)):
        assert wolf.mood is Mood.SEARCHING and wolf.last_seen == (50, 10)
        assert wolf.x == started_at - 1 and game.timeline.ticks_until(wolf) == 1 + NOTICE_TICKS + WOLF.step_ticks - 100
    game.hero.life = 10_000  # this is about where they go, not about how hard they bite
    for _ in range(30):
        game.wait()
    # All three stand around the player, each on a cell of its own.
    assert all(wolf.mood is Mood.HUNTING and wolf.next_to(*game.hero.place) for wolf in (scout, second, third))
    assert len(started) == 1


def test_a_wolf_that_is_struck_calls_its_pack_too(world):
    game = game_on(world, field())
    near, far = pack_on(game, (51, 10), (85, 10))
    game.step(*EAST)
    assert near.mood is Mood.HUNTING and far.mood is Mood.SEARCHING
    assert game.messages[-3:-1] == ["You hit the wolf.", "The wolf howls. Its pack comes for you."]


def test_a_lone_wolf_calls_nobody(world):
    game = game_on(world, field())
    wolf = Creature(WOLF, 60, 10)
    other = Creature(WOLF, 85, 10)  # another wolf, of no pack
    game.add_monster(wolf, ticks_from_now=1)
    game.add_monster(other, ticks_from_now=100_000)
    game.wait()
    assert wolf.mood is Mood.HUNTING and other.mood is Mood.WANDERING
    assert game.messages[-1] == "A wolf has seen you."


def test_a_pack_wanders_together_behind_its_leader(world):
    game = game_on(world, field(arrival=(5, 10)))
    leader, second, third = [Creature(WOLF, *place) for place in ((70, 10), (71, 10), (70, 11))]
    form_pack([leader, second, third])
    for wolf in (leader, second, third):
        game.add_monster(wolf)
    places, furthest = set(), 0
    for _ in range(300):
        game.wait()
        places.add(leader.place)
        furthest = max(furthest, distance(second, leader), distance(third, leader))
    assert all(wolf.mood is Mood.WANDERING for wolf in (leader, second, third))
    assert len(places) > 20  # the leader has been around ...
    assert furthest <= 12  # ... and the others never lost it
    # When the leader dies, the next wolf leads.
    leader.life = 0
    assert second.leader is second and third.leader is second and second.pack_mates == [third]
