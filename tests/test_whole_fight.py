"""The whole fight: potions, the three groups of a forest, falling and trying again."""

import numpy as np
import pytest
import tcod.event

from pyreheart.game import Game
from pyreheart.game.creatures import ARCHER, PLAYER, SLOW, TROLL, WOLF, Creature, Mood, form_pack
from pyreheart.game.events import PotionDrunk
from pyreheart.game.game import CAMPFIRE_LIGHTS, NO_MONSTER_LEFT, NO_POTIONS_LEFT, YOU_ARE_NOT_HURT
from pyreheart.game.minds import HOME_WANDERS_WITHIN
from pyreheart.game.timeline import Rank
from pyreheart.local import Ground, LocalMap, generate_forest
from pyreheart.local.forest import CAMP_FROM_ARRIVAL, CAMP_SEATS, ENTERABLE_BIOMES, reachable_from
from pyreheart.local.sight import NOTICE_SIGHT
from pyreheart.ui.help_screen import rows_of_help
from pyreheart.ui.hud import SKILLS_PANEL, YOU_PANEL
from pyreheart.ui.map_screen import MAP_AREA, POTION, POTION_FULL, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world

NOON = 12 * 60
MIDNIGHT = 24 * 60
EAST = (1, 0)
POTIONS = PLAYER.potions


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


# ----- Potions -----


def test_the_player_sets_out_with_three_potions(world):
    game = game_on(world, field())
    assert game.hero.potions == POTIONS.carried == 3


def test_a_potion_gives_life_back_at_once_and_drinking_it_takes_a_beat(world):
    game = game_on(world, field())
    drunk = heard(game, PotionDrunk)
    game.hero.life = 12
    step = game.drink()
    assert game.hero.life == 12 + POTIONS.heals and game.hero.potions == 2
    assert game.timeline.now == 100
    assert step.message == "You drink a potion. 2 left." == game.messages[-1]
    assert [(event.drinker, event.at_place, event.healed) for event in drunk] == [(game.hero, (50, 10), POTIONS.heals)]


def test_a_potion_never_gives_more_life_than_a_whole_one(world):
    game = game_on(world, field())
    drunk = heard(game, PotionDrunk)
    game.hero.life = PLAYER.life - 5
    game.drink()
    assert game.hero.life == PLAYER.life and drunk[0].healed == 5


def test_whoever_is_not_hurt_keeps_the_potion_and_loses_no_time(world):
    game = game_on(world, field())
    step = game.drink()
    assert step.message == YOU_ARE_NOT_HURT == game.messages[-1]
    assert game.hero.potions == 3 and game.timeline.now == 0


def test_after_three_potions_there_is_nothing_left_to_drink(world):
    game = game_on(world, field())
    told = []
    for _ in range(3):
        game.hero.life = 1
        told.append(game.drink().message)
    assert told == ["You drink a potion. 2 left.", "You drink a potion. 1 left.", "You drink a potion. None left."]
    game.hero.life, now = 1, game.timeline.now
    step = game.drink()
    assert step.message == NO_POTIONS_LEFT == game.messages[-1]
    assert game.hero.life == 1 and game.timeline.now == now


def test_the_monsters_go_on_while_the_player_drinks(world):
    game = game_on(world, field())
    wolf = Creature(WOLF, 51, 10, mood=Mood.HUNTING)
    game.add_monster(wolf, ticks_from_now=0)
    game.hero.life = 20
    game.drink()
    # A wolf bites every 0.8 beat: once at the start of the beat and once before its end, 1 to 3 each.
    assert 20 + POTIONS.heals - 6 <= game.hero.life <= 20 + POTIONS.heals - 2


def test_a_slowed_player_takes_longer_over_a_potion(world):
    game = game_on(world, field())
    game._comes_under(game.hero, SLOW)
    game.hero.life = 5
    game.drink()
    assert game.timeline.now == 149  # a beat at 67 percent of the normal speed


def test_a_potion_does_not_stop_the_bleeding(world):
    game = game_on(world, field())
    game.hero.life, game.hero.bleeding = 10, 3
    game._keep_the_blood_running()
    game.drink()
    assert game.hero.bleeding == 2 and game.hero.life == 10 + POTIONS.heals - 1


def test_whoever_has_fallen_drinks_nothing(world):
    game = game_on(world, field())
    game.hero.life, game.fallen = 0, True
    assert game.drink().message is None and game.hero.potions == 3


# ----- Falling, trying again, and winning -----


def test_trying_again_gives_all_the_potions_back(world):
    game = game_on(world, field())
    game.hero.life = 1
    game.drink()
    resting(game, TROLL, 60, 10)
    game.hero.life, game.fallen = 0, True
    game.try_again()
    assert game.hero.potions == 3 and game.hero.life == PLAYER.life and not game.fallen


def test_the_player_is_told_when_the_last_monster_is_dead(world):
    game = game_on(world, field())
    first, second = resting(game, WOLF, 51, 10, life=1), resting(game, WOLF, 49, 10, life=1)
    game.step(*EAST)
    assert first not in game.monsters and NO_MONSTER_LEFT not in game.messages
    game.step(-1, 0)
    assert second not in game.monsters and game.messages[-1] == NO_MONSTER_LEFT


# ----- The camp -----


def camp_field(camp=(80, 10)) -> LocalMap:
    """An open field with a campfire on it."""
    local = field(CAMPFIRE=[camp])
    local.camp = camp
    return local


def test_every_forest_has_a_camp_out_of_sight_of_where_the_player_arrives(world):
    xs, ys = np.nonzero(np.isin(world.biome, [int(biome) for biome in ENTERABLE_BIOMES]))
    for number in range(0, len(xs), len(xs) // 5):
        local = generate_forest(world, int(xs[number]), int(ys[number]))
        x, y = local.camp
        assert local.ground_at(x, y) is Ground.CAMPFIRE
        assert CAMP_FROM_ARRIVAL[0] <= np.hypot(x - local.arrival[0], y - local.arrival[1]) <= CAMP_FROM_ARRIVAL[1]
        # Two logs to sit on, and for the rest open ground around the fire: no tree, no bush, no water.
        around = local.ground[x - 3 : x + 4, y - 3 : y + 4]
        assert (around == Ground.CAMPFIRE).sum() == 1 and (around == Ground.LOG).sum() == len(CAMP_SEATS)
        # The trail that leads to the camp may run into the open ground around the fire.
        assert np.isin(around, [Ground.GRASS, Ground.CAMPFIRE, Ground.LOG, Ground.PATH]).all()
        assert local.canopy[x - 2 : x + 3, y - 2 : y + 3].max() == -1  # the sky is open above the fire
        # And the player can walk there.
        assert reachable_from(local.ground, local.arrival)[x + 1, y]


def test_a_campfire_stops_a_step_but_not_a_look_or_a_shot(world):
    game = game_on(world, field(CAMPFIRE=[(51, 10)]))
    wolf = resting(game, WOLF, 53, 10)
    step = game.step(*EAST)
    assert step.message == "A campfire burns in the way." and game.hero.place == (50, 10) and game.timeline.now == 0
    assert wolf in game.monsters_in_sight
    game.fire()
    assert wolf.life < WOLF.life


def test_in_the_dark_a_campfire_and_whoever_stands_in_its_light_are_seen_from_afar(world):
    game = game_on(world, camp_field(), minutes=MIDNIGHT)
    troll = resting(game, TROLL, 78, 10)
    far_wolf = resting(game, WOLF, 80, 2)
    game.wait()
    # The camp is thirty cells off, far beyond what the lantern shows.
    assert not game.local_visible[65, 10]
    assert game.local_visible[80, 10] and game.local_visible[80 - int(CAMPFIRE_LIGHTS), 10]
    assert not game.local_visible[80 - int(CAMPFIRE_LIGHTS) - 2, 10]
    assert troll in game.monsters_in_sight and far_wolf not in game.monsters_in_sight
    # By day the fire makes no difference to what the player sees.
    by_day = game_on(world, camp_field())
    plain = game_on(world, field())
    assert (by_day.local_visible == plain.local_visible).all()


def test_those_of_a_camp_keep_to_their_camp(world):
    camp = (80, 10)
    game = game_on(world, camp_field(camp), minutes=MIDNIGHT)
    starts = ((TROLL, (79, 9)), (ARCHER, (81, 11)), (ARCHER, (82, 9)))
    members = [Creature(kind, *place, home=camp) for kind, place in starts]
    form_pack(members)
    for member in members:
        game.add_monster(member, ticks_from_now=10)
    strayed, moved = 0, set()
    for _ in range(300):
        game.wait()
        for member in members:
            strayed = max(strayed, abs(member.x - camp[0]), abs(member.y - camp[1]))
            moved.add(member.place)
    assert strayed <= HOME_WANDERS_WITHIN and len(moved) > 6  # they stroll, but never far from their fire
    assert all(member.mood is Mood.WANDERING for member in members)


def test_one_of_the_camp_that_sees_the_player_calls_the_others(world):
    camp = (80, 10)
    game = game_on(world, camp_field(camp))
    troll = Creature(TROLL, 79, 9, home=camp)
    archers = [Creature(ARCHER, 81, 11, home=camp), Creature(ARCHER, 82, 9, home=camp)]
    form_pack([troll, *archers])
    for member in (troll, *archers):
        game.add_monster(member, ticks_from_now=100_000)
    # The player walks up until the troll sees them. (The archers see further: they are kept asleep here.)
    while np.hypot(troll.x - game.hero.x, troll.y - game.hero.y) > NOTICE_SIGHT:
        game.step(*EAST)
    game.timeline.remove(troll)
    game.timeline.put(troll, 1, Rank.MONSTER)
    game.wait()
    assert troll.mood is Mood.HUNTING and all(archer.mood is not Mood.WANDERING for archer in archers)
    assert "The troll roars. Its camp stirs." in game.messages


def test_whoever_of_the_camp_loses_the_player_walks_back_to_the_camp(world):
    camp = (80, 10)
    game = game_on(world, camp_field(camp), minutes=MIDNIGHT)
    troll = Creature(TROLL, 60, 10, home=camp, mood=Mood.SEARCHING, last_seen=(58, 10))
    troll.path = [(59, 10), (58, 10)]
    game.add_monster(troll, ticks_from_now=1)
    for _ in range(200):
        game.wait()
        if troll.mood is Mood.WANDERING and max(abs(troll.x - camp[0]), abs(troll.y - camp[1])) <= HOME_WANDERS_WITHIN:
            break
    assert troll.mood is Mood.WANDERING
    assert max(abs(troll.x - camp[0]), abs(troll.y - camp[1])) <= HOME_WANDERS_WITHIN


# ----- On the screen -----


def key(sym):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def screen_in_the_forest(hour=12):
    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: 100.0)
    game = screen.game
    game.player_x, game.player_y = 53, 85
    game.clock.advance(hour * 60 - game.clock.minutes)
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    return screen


def drawn(screen):
    console = new_console()
    screen.draw(console)
    return console


def potions_shown(console) -> list[bool]:
    """The potions next to the bar of the player's life: True for each that is still there."""
    inner = YOU_PANEL.inner
    row = inner.y + 1
    cells = [x for x in range(inner.x, inner.x + inner.width) if chr(console.rgb["ch"][x, row]) == POTION]
    return [tuple(int(part) for part in console.rgb["fg"][x, row, :3]) == POTION_FULL for x in cells]


def test_the_q_key_drinks_a_potion_and_the_panel_shows_how_many_are_left():
    screen = screen_in_the_forest()
    game = screen.game
    assert potions_shown(drawn(screen)) == [True, True, True]
    game.hero.life = 5
    screen.handle_event(key(tcod.event.KeySym.Q))
    assert game.hero.life == 5 + POTIONS.heals and game.hero.potions == 2
    assert potions_shown(drawn(screen)) == [True, True, False]
    game.hero.life = 5
    screen.handle_event(key(tcod.event.KeySym.Q))
    game.hero.life = 5
    screen.handle_event(key(tcod.event.KeySym.Q))
    assert potions_shown(drawn(screen)) == [False, False, False]


def test_the_bar_of_life_and_the_potions_share_a_row_and_the_help_names_the_key():
    screen = screen_in_the_forest()
    console = drawn(screen)
    inner = YOU_PANEL.inner
    row = "".join(chr(code) for code in console.rgb["ch"][inner.x : inner.x + inner.width, inner.y + 1])
    assert row.startswith(" Life") and row.endswith(" " + POTION * 3) and len(row) == 20
    # The keys are not on the screen but in the help, which opens with "?".
    assert "? help" in "".join(chr(code) for code in console.rgb["ch"][:, SKILLS_PANEL.y + SKILLS_PANEL.height - 1])
    screen.handle_event(key(tcod.event.KeySym.SLASH))
    rows = rows_of_help(on_local_map=True, skills=screen._skills_for_help())
    assert screen.help_open and ("Q", "drink a potion", "line") in rows and ("Backspace", "leave the region", "line") in rows
    text = "".join(chr(code) for code in drawn(screen).rgb["ch"].T.flatten())
    assert "HELP" in text and "drink a potion" in text
    screen.handle_event(key(tcod.event.KeySym.ESCAPE))
    assert not screen.help_open


def test_the_screen_shows_the_campfire_and_at_night_its_light():
    lit = {}
    for hour in (12, 24):
        screen = screen_in_the_forest(hour)
        game = screen.game
        for monster in list(game.monsters):
            game.timeline.remove(monster)
        game.monsters.clear()
        x, y = game.local.camp
        game.local_x, game.local_y = x - 5, y
        game._look_around()
        screen._follow_player()
        console = drawn(screen)
        cell = (MAP_AREA.x + x - screen.local_camera_x, MAP_AREA.y + y - screen.local_camera_y)
        assert chr(console.rgb["ch"][cell]) in "▲^"
        red, green, blue = (int(part) for part in console.rgb["fg"][cell][:3])
        assert red > 200 and red > blue + 80  # the colours of fire, also in the dark
        beside = (cell[0] + 1, cell[1] + 1)
        lit[hour] = tuple(int(part) for part in console.rgb["bg"][beside][:3])
    # At night the ground beside the fire is lit by it, warm: far redder than blue.
    assert lit[24][0] > lit[24][2] + 25 and sum(lit[24]) > 60
