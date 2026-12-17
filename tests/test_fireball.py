"""The ball of fire: its blast, the ground that burns, whoever is alight, and the light of a fire."""

import numpy as np
import pytest
import tcod.event

from pyreheart.game import Game
from pyreheart.game.creatures import ARCHER, BURN_TAKES, BURNS_FOR, PLAYER, TROLL, WOLF, Creature, Mood
from pyreheart.game.game import FIREBALL_NOT_READY, NO_CLEAR_THROW, NOTHING_TO_THROW_AT, YOU_CATCH_FIRE
from pyreheart.local import Ground, LocalMap
from pyreheart.local.sight import line_of_fire
from pyreheart.ui.map_screen import ON_FIRE, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world

NOON, MIDNIGHT = 12 * 60, 24 * 60
FIREBALL = PLAYER.fireball
LEAST, MOST = FIREBALL.damage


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


def hunting(game, kind, x, y) -> Creature:
    monster = Creature(kind, x, y, mood=Mood.HUNTING, last_seen=game.hero.place)
    game.add_monster(monster, ticks_from_now=1)
    return monster


# ----- The throw and the blast -----


def test_a_fireball_bursts_on_the_target_and_on_everyone_around_it(world):
    game = game_on(world, field())
    target, beside, apart = resting(game, TROLL, 55, 10), resting(game, TROLL, 56, 11), resting(game, TROLL, 58, 10)
    game.throw_fireball()
    # The blast took life from the two that stood together, and the fire took its first toll of them since.
    for troll in (target, beside):
        assert TROLL.life - MOST - BURN_TAKES <= troll.life <= TROLL.life - LEAST - BURN_TAKES
        assert troll.burning and troll.mood is Mood.HUNTING
    assert apart.life == TROLL.life and not apart.burning and apart.mood is Mood.WANDERING
    assert "Your fireball burns 2 monsters." in game.messages
    # Throwing takes a beat and a half. The ground burns where the ball burst: nine cells.
    assert game.timeline.now == FIREBALL.cast_ticks == 150
    assert game.burning_cells == {(x, y) for x in (54, 55, 56) for y in (9, 10, 11)}
    assert game.target is target


def test_the_next_fireball_takes_a_while(world):
    game = game_on(world, field())
    troll = resting(game, TROLL, 57, 10)
    assert game.fireball_ready_in == 0
    game.throw_fireball()
    assert game.fireball_ready_in == FIREBALL.recover_ticks - FIREBALL.cast_ticks == 650
    life, now = troll.life, game.timeline.now
    step = game.throw_fireball()
    assert step.message == FIREBALL_NOT_READY and game.timeline.now == now and len(game.fires) == 1
    assert troll.life == life
    for _ in range(7):
        game.step(-1, 0)  # away from the troll, for seven beats
    assert game.fireball_ready_in == 0
    game.throw_fireball()
    assert game.fireball_ready_in == 650


def test_a_fireball_carries_eight_cells_and_needs_a_clear_line(world):
    game = game_on(world, field())
    assert game.throw_fireball().message == NOTHING_TO_THROW_AT
    troll = resting(game, TROLL, 59, 10)  # nine cells off
    assert game.throw_fireball().message == NO_CLEAR_THROW
    assert troll.life == TROLL.life and not game.fires and game.fireball_ready_in == 0
    troll.x = 58
    game.throw_fireball()
    assert troll.life < TROLL.life
    # A trunk in the way stops it, as it stops a bolt.
    game = game_on(world, field(TRUNK=[(52, 10)]))
    resting(game, TROLL, 58, 10)
    assert game.throw_fireball().message == NO_CLEAR_THROW


def test_a_fireball_bursts_on_whoever_stands_in_its_way(world):
    game = game_on(world, field())
    first, target = resting(game, TROLL, 54, 10), resting(game, TROLL, 58, 10)
    game.target = target
    game.throw_fireball()
    assert first.life < TROLL.life and target.life == TROLL.life
    assert (54, 10) in game.burning_cells and (58, 10) not in game.burning_cells


def test_the_blast_does_not_spare_whoever_threw_it(world):
    game = game_on(world, field())
    troll = resting(game, TROLL, 51, 10)  # right next to the player
    game.throw_fireball()
    hero = game.hero
    assert PLAYER.life - MOST - BURN_TAKES <= hero.life <= PLAYER.life - LEAST - BURN_TAKES
    assert hero.burning and troll.burning
    assert "You and the troll burn." in game.messages


def test_a_monster_that_dies_by_fire_leaves_a_burnt_corpse(world):
    game = game_on(world, field())
    wolf = resting(game, WOLF, 55, 10, life=3)
    game.throw_fireball()
    assert wolf not in game.monsters and game.target is None
    assert game.messages[-3:-1] == ["Your fireball burns the wolf.", "The wolf burns to death."]
    assert game.corpse_at(55, 10).burnt


# ----- The ground that burns, and whoever is alight -----


def test_whoever_walks_into_a_fire_burns_and_goes_on_burning_for_a_while_after(world):
    game = game_on(world, field(arrival=(57, 10)))
    hero = game.hero
    game.burst(hero, (60, 10))  # the fire lies from 59 to 61
    game.step(1, 0)
    assert not hero.burning and hero.life == PLAYER.life
    game.step(1, 0)  # into the fire
    assert hero.burning == BURNS_FOR and game.messages[-1] == YOU_CATCH_FIRE
    assert hero.life == PLAYER.life - BURN_TAKES
    # Out of the fire it takes its toll a few more times, and then no more.
    game.step(-1, 0)
    for beat in range(1, BURNS_FOR + 1):
        assert hero.life == PLAYER.life - BURN_TAKES * (1 + beat) and hero.burning == BURNS_FOR - beat
        game.wait()
    assert hero.life == PLAYER.life - BURN_TAKES * (1 + BURNS_FOR) and not hero.burning


def test_a_fire_burns_four_beats_and_not_on_water_or_stone(world):
    game = game_on(world, field(BROOK=[(60, 9)], WALL=[(61, 11)]))
    wet = resting(game, TROLL, 60, 9)
    game.burst(game.hero, (60, 10))
    # The blast reaches whoever stands in the water, but the water does not burn.
    assert wet.life < TROLL.life
    assert game.burning_cells == {(x, y) for x in (59, 60, 61) for y in (9, 10, 11)} - {(60, 9), (61, 11)}
    for beats in range(4):
        assert game.fires and game.burns_at((60, 10))
        game.wait()
    assert not game.fires and not game.burns_at((60, 10))


def test_a_hunter_walks_around_a_fire(world):
    game = game_on(world, field())
    game.burst(game.hero, (54, 10))
    wolf = hunting(game, WOLF, 58, 10)
    for _ in range(8):
        game.wait()
        assert not game.burns_at(wolf.place) and not wolf.burning
        if wolf.next_to(*game.hero.place):
            break
    assert wolf.next_to(*game.hero.place)


def test_a_hunter_waits_for_a_fire_when_there_is_no_way_around(world):
    # A corridor between two walls, with the player at one end of it and a fire in the middle.
    walls = [(x, y) for x in range(40, 71) for y in (9, 11)] + [(40, 10)]
    game = game_on(world, field(WALL=walls))
    game.burst(game.hero, (54, 10))
    assert game.burning_cells == {(53, 10), (54, 10), (55, 10)}
    wolf = hunting(game, WOLF, 58, 10)
    for _ in range(4):
        game.wait()
        assert wolf.x >= 56 and not wolf.burning
    assert not game.fires
    for _ in range(4):
        game.wait()
    assert wolf.next_to(*game.hero.place) and wolf.life == WOLF.life


def test_a_monster_in_a_fire_gets_out_of_it(world):
    game = game_on(world, field())
    wolf, archer = resting(game, WOLF, 55, 10), resting(game, ARCHER, 56, 14)
    game.throw_fireball()
    assert wolf.burning and not game.burns_at(wolf.place)
    # An archer in the middle of a fire walks out of it, away from the player, before it does anything else.
    game = game_on(world, field())
    archer = resting(game, ARCHER, 56, 10)
    game.throw_fireball()
    game.wait()
    assert archer.is_alive and not game.burns_at(archer.place) and archer.x > 57
    assert game.hero.life == PLAYER.life  # it has not shot yet


# ----- The light of a fire -----


def test_at_night_a_fire_is_seen_from_afar_with_what_stands_in_its_light(world):
    game = game_on(world, field(), minutes=MIDNIGHT)
    lurking, unseen = resting(game, TROLL, 66, 12), resting(game, TROLL, 75, 10)
    assert not game.local_visible[65, 10] and not game.monsters_in_sight
    game.burst(game.hero, (65, 10))
    game.wait()
    assert game.local_visible[65, 10] and game.local_visible[69, 10] and not game.local_visible[72, 10]
    assert game.monsters_in_sight == [lurking] and unseen.life == TROLL.life
    # When the fire is out, the dark is back.
    for _ in range(4):
        game.wait()
    assert not game.fires and not game.local_visible[65, 10] and not game.monsters_in_sight


# ----- On the screen -----


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def text_of(console, x, y, width, height) -> str:
    return "\n".join("".join(chr(code) for code in console.rgb["ch"][x : x + width, row]) for row in range(y, y + height))


def test_the_1_key_throws_and_the_screen_shows_the_fireball_and_who_burns():
    now = [100.0]
    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: now[0])
    game = screen.game
    game.player_x, game.player_y = 53, 85  # the forest nearest to the start
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    game.monsters.clear()
    hero = game.hero
    spot = (hero.x + 3, hero.y)
    assert line_of_fire(game.local, hero.place, spot) and game.local.can_stand(*spot)
    troll = Creature(TROLL, *spot)
    game.add_monster(troll, ticks_from_now=100_000)

    def drawn():
        console = new_console()
        screen.draw(console)
        return console

    assert "Life" in text_of(drawn(), 0, 35, 20, 10)
    skills = text_of(drawn(), 20, 35, 38, 10)
    assert "1 ☼ Fireball" in skills and "F → Crossbow" in skills
    screen.handle_event(key(tcod.event.KeySym.N1))  # the aim goes up, on the troll
    screen.handle_event(key(tcod.event.KeySym.N1))
    assert troll.life < TROLL.life and troll.burning
    # The tile of the ball tells how many beats (6.5, rounded up) it needs before it can be thrown again.
    assert "1 ☼ Fireball  7" in text_of(drawn(), 20, 35, 38, 10)
    assert screen._monster_lines(troll)[-1] == "Burning"
    # While the ball is in flight the troll is shown where it stood; once the ball has landed, where it is.
    assert screen.combat_look.held() == {troll: spot}
    now[0] += 1.0
    assert not screen.combat_look.held()
    # A burning cell says so when the player looks at it, and the ground there is the colour of fire.
    burning = next(cell for cell in game.burning_cells if game.creature_at(*cell) is None and game.local_visible[cell])
    screen.look = burning
    assert screen._location_lines()[1] == "On fire"
    cell = (burning[0] - screen.local_camera_x, burning[1] - screen.local_camera_y)
    red, green, blue = (int(part) for part in drawn().rgb["bg"][cell][:3])
    assert red > 150 and red > green > blue
    # When the player burns, the panel says so in the colour of fire.
    game._set_alight(hero)
    console = drawn()
    assert "Burning" in text_of(console, 0, 35, 20, 10)
    assert tuple(int(part) for part in console.rgb["fg"][2, 41][:3]) == ON_FIRE  # the first line under the bars
