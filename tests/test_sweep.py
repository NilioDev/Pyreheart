"""The sweep: a blow all the way round the player, and the bleeding it leaves."""

import numpy as np
import pytest
import tcod.event

from pyreheart.game import Game
from pyreheart.game.creatures import AROUND, BLEED_TAKES, PLAYER, TROLL, WOLF, Creature, Mood
from pyreheart.game.events import Bled, BlowLanded, SweepMade
from pyreheart.game.game import NOBODY_TO_SWEEP
from pyreheart.game.timeline import Rank
from pyreheart.local import Ground, LocalMap
from pyreheart.ui.map_screen import BLEEDS, ON_FIRE, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world

NOON = 12 * 60
SWEEP = PLAYER.sweep
LEAST, MOST = SWEEP.damage


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


def field(width=100, height=21, arrival=(50, 10), **things: tuple) -> LocalMap:
    """An open field of grass. ``things`` puts something on it: ``TRUNK=[(53, 10)]``."""
    ground = np.zeros((width, height), dtype=np.int8)
    for name, places in things.items():
        for place in places:
            ground[place] = Ground[name]
    return LocalMap(
        region_x=33, region_y=73, seed=1, biome=0, ground=ground,
        variety=np.zeros(ground.shape, dtype=np.float32), arrival=arrival, ruin=(0, 0, 0, 0),
        trees=[], canopy=np.full(ground.shape, -1, dtype=np.int16),
    )  # fmt: skip


def game_on(world, local, minutes=NOON) -> Game:
    """A game in which the player stands on this local map at this time of day, with no monsters yet."""
    game = Game(world, local.region_x, local.region_y)
    game.weather_number = 1
    game.clock.advance(minutes - game.clock.minutes)
    game.arrive_on(local, monsters=[])
    return game


def resting(game, kind, x, y, **more) -> Creature:
    """A monster that does nothing for a long time."""
    monster = Creature(kind, x, y, **more)
    game.add_monster(monster, ticks_from_now=100_000)
    return monster


def heard(game, kind) -> list:
    """Everything of this kind the game publishes from now on."""
    events = []
    game.events.subscribe(kind, events.append)
    return events


# ----- The sweep -----


def test_a_sweep_hits_everyone_next_to_the_player_and_nobody_else(world):
    game = game_on(world, field())
    north, south_east, west = resting(game, TROLL, 50, 9), resting(game, TROLL, 51, 11), resting(game, TROLL, 49, 10)
    apart = resting(game, TROLL, 52, 10)
    sweeps, blows = heard(game, SweepMade), heard(game, BlowLanded)
    game.sweep()
    assert [sweep.from_place for sweep in sweeps] == [(50, 10)]
    # The blade goes round with the clock from the north: that is the order it hits them in.
    assert [blow.target for blow in blows] == [north, south_east, west]
    assert all(blow.sweep and LEAST <= blow.damage <= MOST for blow in blows)
    # The sweep took a beat and a half: everyone it hit has bled once since, and is after the player.
    assert game.timeline.now == SWEEP.ticks == 150
    for troll, blow in zip((north, south_east, west), blows):
        assert troll.life == TROLL.life - blow.damage - BLEED_TAKES
        assert troll.bleeding == SWEEP.bleeds_for - 1 and troll.mood is Mood.HUNTING
    assert apart.life == TROLL.life and not apart.bleeding and apart.mood is Mood.WANDERING
    assert "Your sweep hits 3 monsters." in game.messages
    assert not any("You hit" in message for message in game.messages)
    assert game.target is north


def test_a_sweep_at_nobody_takes_no_time(world):
    game = game_on(world, field())
    troll = resting(game, TROLL, 52, 10)  # two cells away: out of reach
    step = game.sweep()
    assert step.message == NOBODY_TO_SWEEP and game.messages[-1] == NOBODY_TO_SWEEP
    assert game.timeline.now == 0 and troll.life == TROLL.life


def test_a_sweep_is_weaker_than_a_blow_on_one_monster_and_stronger_on_two(world):
    # What the numbers are meant to do: against one monster a plain blow is the better choice.
    blow_a_beat = sum(PLAYER.damage) / 2 / (PLAYER.blow_ticks / 100)
    sweep_a_beat = (sum(SWEEP.damage) / 2 + SWEEP.bleeds_for * BLEED_TAKES) / (SWEEP.ticks / 100)
    assert sweep_a_beat < blow_a_beat < 2 * sweep_a_beat


def test_a_sweep_can_kill(world):
    game = game_on(world, field())
    weak, strong = resting(game, WOLF, 50, 9, life=LEAST), resting(game, TROLL, 51, 10)
    game.sweep()
    assert weak not in game.monsters and game.corpse_at(50, 9).kind is WOLF
    assert strong in game.monsters
    told = game.messages
    assert told.index("Your sweep hits 2 monsters.") < told.index("You kill the wolf.")


# ----- Bleeding -----


def test_whoever_bleeds_loses_life_every_beat_for_four_beats(world):
    game = game_on(world, field())
    troll = resting(game, TROLL, 51, 10)
    blows, bled = heard(game, BlowLanded), heard(game, Bled)
    game.sweep()
    after_the_blow = TROLL.life - blows[0].damage
    for _ in range(6):
        game.wait()
    assert troll.bleeding == 0
    assert [(event.target, event.damage, event.killed) for event in bled] == [(troll, BLEED_TAKES, False)] * 4
    assert troll.life == after_the_blow - SWEEP.bleeds_for * BLEED_TAKES
    # The bleeding is over: nothing more is taken.
    life = troll.life
    game.wait()
    assert troll.life == life and len(bled) == 4


def test_bleeding_goes_along_wherever_the_monster_walks(world):
    game = game_on(world, field())
    troll = resting(game, TROLL, 51, 10)
    bled = heard(game, Bled)
    game.sweep()
    troll.x, troll.y = 60, 10  # it is somewhere else by the next beat
    game.timeline.remove(troll)
    game.timeline.put(troll, 100_000, Rank.MONSTER)
    game.wait()
    assert bled[-1].at_place == (60, 10)


def test_a_second_sweep_does_not_make_the_bleeding_worse(world):
    game = game_on(world, field())
    troll = resting(game, TROLL, 51, 10)
    game.blow(game.hero, troll, sweep=SWEEP)
    game.blow(game.hero, troll, sweep=SWEEP)
    assert troll.bleeding == SWEEP.bleeds_for  # as long as after one sweep, starting again


def test_a_monster_can_bleed_to_death(world):
    game = game_on(world, field())
    wolf = resting(game, WOLF, 51, 10, life=MOST + 1)  # the sweep leaves it alive, the bleeding does not
    bled = heard(game, Bled)
    game.sweep()
    for _ in range(4):
        game.wait()
    assert wolf not in game.monsters and not wolf.is_alive
    assert bled[-1].killed and bled[-1].target is wolf
    assert "The wolf bleeds to death." in game.messages
    assert game.corpse_at(*bled[-1].at_place).kind is WOLF and not game.corpse_at(*bled[-1].at_place).burnt
    assert not game.in_a_fight


def test_the_ring_of_a_sweep_is_the_eight_cells_around_from_the_north(world):
    assert len(set(AROUND)) == 8 and AROUND[0] == (0, -1) and AROUND[2] == (1, 0)
    assert all(max(abs(x), abs(y)) == 1 for x, y in AROUND)


# ----- The key and the screen -----


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def text_of(console, x, y, width, height) -> str:
    return "\n".join("".join(chr(code) for code in console.rgb["ch"][x : x + width, row]) for row in range(y, y + height))


def test_the_2_key_sweeps_and_the_screen_says_who_bleeds():
    now = [100.0]
    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: now[0])
    game = screen.game
    game.player_x, game.player_y = 53, 85  # the forest nearest to the start
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game.monsters.clear()
    hero = game.hero
    troll = Creature(TROLL, hero.x + 1, hero.y)
    game.add_monster(troll, ticks_from_now=100_000)
    game._look_around()

    def drawn():
        console = new_console()
        screen.draw(console)
        return console

    assert "2 Θ Sweep" in text_of(drawn(), 20, 35, 38, 10)
    screen.handle_event(key(tcod.event.KeySym.N2))
    assert troll.life < TROLL.life and troll.bleeding
    assert screen._monster_lines(troll)[-1] == "Bleeding"
    now[0] += 5.0  # the look of the sweep is over
    console = drawn()
    panel = text_of(console, 58, 35, 22, 10)
    assert "Troll" in panel and "Bleeding" in panel
    row = 35 + panel.split("\n").index(next(line for line in panel.split("\n") if "Bleeding" in line))
    assert tuple(int(part) for part in console.rgb["fg"][60, row][:3]) == BLEEDS
    # Alight and bleeding at once fit on one line, in the colour of fire.
    troll.burning = 2
    assert screen._monster_lines(troll)[-1] == "Burning, bleeding"  # it has to fit a panel 18 wide
    assert BLEEDS != ON_FIRE
