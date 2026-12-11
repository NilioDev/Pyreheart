"""The shaman: a chant that takes time and can be broken, and two spells that make faster and slower."""

import numpy as np
import pytest

from pyreheart.game import Game
from pyreheart.game.creatures import (
    CHANT_BROKEN_TICKS, HASTE, PLAYER, SHAMAN, SLOW, WOLF, Chant, Creature, Mood, Speed, form_pack,
)
from pyreheart.game.events import ChantBegan, ChantBroken, SpellWoreOff, SpellWorked
from pyreheart.game.game import YOU_ARE_LIGHT_AGAIN, YOU_GROW_HEAVY
from pyreheart.game.minds import sees
from pyreheart.local import Ground, LocalMap
from pyreheart.worldgen import generate_world

NOON = 12 * 60
EAST, SOUTH, WEST = (1, 0), (0, 1), (-1, 0)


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
    game.hero.life = 10_000  # nobody falls in the middle of a test
    return game


def resting(game, kind, x, y, **more) -> Creature:
    """A monster that does nothing for a long time."""
    monster = Creature(kind, x, y, **more)
    game.add_monster(monster, ticks_from_now=100_000)
    return monster


def shaman_at(game, x, y, *pack: Creature) -> Creature:
    """A shaman that hunts the player and acts at tick 1, with these creatures as its pack."""
    shaman = Creature(SHAMAN, x, y, mood=Mood.HUNTING)
    game.add_monster(shaman, ticks_from_now=1)
    if pack:
        form_pack([*pack, shaman])
    return shaman


def heard(game, kind) -> list:
    """Everything of this kind the game publishes from now on."""
    events = []
    game.events.subscribe(kind, events.append)
    return events


def wait(game, times: int) -> None:
    for _ in range(times):
        game.wait()


# ----- The chant -----


def test_a_shaman_chants_for_three_beats_and_then_its_wolves_are_half_as_fast_again(world):
    game = game_on(world, field())
    near = resting(game, WOLF, 57, 12, mood=Mood.HUNTING)
    far = resting(game, WOLF, 75, 10, mood=Mood.HUNTING)  # further from the shaman than its spell carries
    shaman = shaman_at(game, 58, 10, near, far)
    began, worked = heard(game, ChantBegan), heard(game, SpellWorked)
    game.wait()
    chant = game.chant_of(shaman)
    assert chant.spell is HASTE and game.messages[-1] == "The shaman chants to its pack."
    assert [(event.caster, event.spell, event.at_place) for event in began] == [(shaman, HASTE, (58, 10))]
    assert game.timeline.ticks_until(chant) == 201 and chant.part_done(game.timeline.now) == pytest.approx(0.33)
    # Until the chant is done, nothing has changed.
    wait(game, 2)
    assert near.step_ticks == WOLF.step_ticks and not worked
    game.wait()
    assert [(event.spell, event.targets) for event in worked][0] == (HASTE, (near,))
    assert near.step_ticks == 40 and near.blow_ticks == 53  # 60 and 80 ticks at 150 percent
    assert far.step_ticks == WOLF.step_ticks
    assert "The wolf quickens." in game.messages
    assert game.spell_left(near, HASTE) == HASTE.lasts_ticks - 99 and game.spell_left(far, HASTE) == 0


def test_with_its_wolves_under_its_spell_the_shaman_chants_at_the_player(world):
    game = game_on(world, field())
    shaman = shaman_at(game, 58, 10)
    game.wait()
    assert game.chant_of(shaman).spell is SLOW and game.messages[-1] == "The shaman chants at you."
    wait(game, 2)
    assert game.hero.step_ticks == 100
    game.wait()
    # Everything takes the player half as long again: a step, a blow, a shot, a wait.
    hero = game.hero
    assert hero.step_ticks == 149 and hero.blow_ticks == 149 and hero.ticks_for(100, Speed.CAST) == 149
    assert game.messages[-1] == YOU_GROW_HEAVY
    now = game.timeline.now
    game.wait()
    assert game.timeline.now - now == 149


def test_a_spell_wears_off(world):
    game = game_on(world, field())
    shaman_at(game, 58, 10)
    wore_off = heard(game, SpellWoreOff)
    wait(game, 4)
    hero = game.hero
    assert SLOW in hero.under
    # The spell came at tick 301 and lasts five beats.
    while game.timeline.now < 301 + SLOW.lasts_ticks:
        assert hero.step_ticks == 149
        game.wait()
    assert hero.step_ticks == 100 and SLOW not in hero.under
    assert [(event.target, event.spell) for event in wore_off] == [(hero, SLOW)]
    assert YOU_ARE_LIGHT_AGAIN in game.messages


def test_a_spell_cast_again_starts_again(world):
    game = game_on(world, field())
    wolf = resting(game, WOLF, 55, 10)
    game._comes_under(wolf, HASTE)
    wait(game, 3)
    game._comes_under(wolf, HASTE)
    wait(game, 4)  # the end of the first spell has passed
    assert wolf.step_ticks == 40 and game.spell_left(wolf, HASTE) == 200
    wait(game, 2)
    assert wolf.step_ticks == WOLF.step_ticks


# ----- Breaking a chant -----


def test_a_blow_breaks_the_chant_and_the_spell_is_lost(world):
    game = game_on(world, field())
    wolf = resting(game, WOLF, 57, 12, mood=Mood.HUNTING)
    shaman = shaman_at(game, 58, 10, wolf)
    broken, worked = heard(game, ChantBroken), heard(game, SpellWorked)
    game.wait()
    assert game.chant_of(shaman) is not None
    game.target = shaman  # the player aims at the shaman, not at the wolf that is nearer
    game.fire()  # a bolt of the crossbow, a beat into the chant
    assert game.chant_of(shaman) is None and game.chants == []
    assert [(event.caster, event.spell, event.at_place) for event in broken] == [(shaman, HASTE, (58, 10))]
    assert broken[0].part_done == pytest.approx(0.33)
    assert game.messages[-1] == "The shaman's chant breaks."
    # The shaman needs a beat to collect itself; the shot took half of that.
    assert game.timeline.ticks_until(shaman) == CHANT_BROKEN_TICKS - PLAYER.shot.shoot_ticks
    # Then it starts all over. Its first chant, that would have been done at tick 301, never works.
    game.fire()  # reloading: a beat and a half
    assert game.chant_of(shaman).began_at == 200
    game.wait()
    assert game.timeline.now == 400 and not worked and wolf.step_ticks == WOLF.step_ticks


def test_bleeding_and_fire_break_a_chant_too(world):
    for hurt in ("bleeds", "burns"):
        game = game_on(world, field())
        shaman = shaman_at(game, 58, 10)
        broken = heard(game, ChantBroken)
        game.wait()
        assert game.chant_of(shaman) is not None
        if hurt == "bleeds":
            shaman.bleeding = 1
            game._keep_the_blood_running()
        else:
            game._set_alight(shaman)
        game.wait()
        assert len(broken) == 1 and SLOW not in game.hero.under, hurt


def test_a_shaman_that_dies_never_finishes_its_chant(world):
    game = game_on(world, field())
    shaman = shaman_at(game, 58, 10)
    worked, broken = heard(game, SpellWorked), heard(game, ChantBroken)
    game.wait()
    shaman.life = 1
    game.fire()
    assert shaman not in game.monsters and game.chants == []
    wait(game, 4)
    assert not worked and not broken and SLOW not in game.hero.under


def test_whoever_steps_out_of_sight_in_time_is_not_found(world):
    game = game_on(world, field(TRUNK=[(51, 11)]))
    shaman = shaman_at(game, 58, 10)
    worked = heard(game, SpellWorked)
    game.wait()
    game.step(*SOUTH)  # behind the trunk
    assert not sees(game, shaman, game.hero)
    wait(game, 2)
    assert [(event.spell, event.targets) for event in worked] == [(SLOW, ())]
    assert SLOW not in game.hero.under


def test_whoever_walks_out_of_reach_in_time_is_not_found(world):
    game = game_on(world, field())
    shaman_at(game, 59, 10)
    worked = heard(game, SpellWorked)
    game.wait()
    game.step(*WEST)
    game.step(*WEST)  # eleven cells from the shaman: its spell carries ten
    game.wait()
    assert [event.targets for event in worked] == [()]
    assert "The shaman's chant finds nobody." in game.messages


# ----- What a chant shows -----


def test_the_player_can_count_the_actions_before_a_chant_is_done(world):
    game = game_on(world, field())
    shaman = shaman_at(game, 58, 10)
    game.wait()
    chant = game.chant_of(shaman)
    assert game.actions_before(chant) == 3  # the chant is done at tick 301; it is tick 100
    order = game.who_is_next(8)
    # You, you, you, the chant, and then the shaman is free again.
    assert order[:5] == [game.hero, game.hero, game.hero, chant, shaman]
    game.wait()
    assert game.actions_before(chant) == 2
    assert isinstance(game.who_is_next(8)[2], Chant)


def test_a_slowed_player_gets_fewer_turns_and_a_hasted_wolf_more(world):
    game = game_on(world, field())
    wolf = Creature(WOLF, 53, 10, mood=Mood.HUNTING)
    game.add_monster(wolf, ticks_from_now=60)
    hero = game.hero

    def turns_of(who) -> int:
        return game.who_is_next(12).count(who)

    plain = turns_of(wolf)
    game._comes_under(wolf, HASTE)
    hasted = turns_of(wolf)
    game._comes_under(hero, SLOW)
    assert plain < hasted < turns_of(wolf)


# ----- What the shaman does when it has nothing to chant -----


def test_a_shaman_steps_back_once_and_strikes_only_from_close_by(world):
    game = game_on(world, field())
    hero = game.hero
    hero.under[SLOW] = 1_000_000  # the player is under its spell already: nothing to chant
    shaman = shaman_at(game, 52, 10)
    game.wait()
    back = shaman.place
    assert back[0] == 53 and game.chants == []  # the player is close: one step back
    game.step(*EAST)
    assert shaman.place == back  # it does not keep running
    game.step(*EAST)
    life = hero.life
    game.wait()
    assert game.messages[-1] == "The shaman strikes you." and hero.life < life


def test_a_shaman_too_far_off_for_its_spells_comes_closer(world):
    game = game_on(world, field())
    shaman = shaman_at(game, 64, 10)  # it sees the player, but its spells carry ten cells
    wait(game, 5)
    assert shaman.x == 60 and game.chant_of(shaman).spell is SLOW


def test_a_shaman_does_not_chant_for_wolves_that_only_wander(world):
    game = game_on(world, field())
    wolf = resting(game, WOLF, 57, 12)  # it has not seen the player and nobody called it
    wolf.mood = Mood.WANDERING
    shaman = shaman_at(game, 58, 10, wolf)
    game.wait()
    assert game.chant_of(shaman).spell is SLOW


# ----- In the forest -----


def test_the_wolves_of_the_forest_have_a_shaman_and_the_others_stand_where_they_stood(world):
    from pyreheart.game.encounters import PACK_KEEPS_WITHIN, monsters_of
    from pyreheart.local import generate_forest
    from pyreheart.worldgen.noise import derive_seed

    local = generate_forest(world, 33, 73)
    monsters = monsters_of(local, np.random.default_rng(derive_seed(local.seed, "creatures")))
    assert [monster.kind.name for monster in monsters] == ["Wolf", "Wolf", "Wolf", "Troll", "Archer", "Archer", "Shaman"]
    # Where the wolves, the troll and the archers stood before there was a shaman.
    assert [monster.place for monster in monsters[:6]] == [(74, 83), (72, 83), (74, 82), (82, 70), (38, 85), (39, 85)]
    *wolves, shaman = monsters[0].pack
    assert shaman is monsters[-1] and wolves == monsters[:3]
    assert shaman.leader is wolves[0] and wolves[0].leader is wolves[0]
    leader = wolves[0]
    assert max(abs(shaman.x - leader.x), abs(shaman.y - leader.y)) <= PACK_KEEPS_WITHIN
    assert local.can_stand(*shaman.place) and shaman.place not in [monster.place for monster in monsters[:6]]


# ----- On the screen -----


def key(sym):
    import tcod.event

    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE)


def text_of(console, x, y, width, height) -> str:
    return "\n".join("".join(chr(code) for code in console.rgb["ch"][x : x + width, row]) for row in range(y, y + height))


def screen_with_a_shaman(*others):
    """The real screen in the forest nearest to the start, with only a hunting shaman six cells east of the player.

    ``others`` are kinds of monsters that rest next to the shaman, as its pack.
    """
    import tcod.event

    from pyreheart.local.sight import line_of_sight
    from pyreheart.ui.map_screen import MapScreen

    screen = MapScreen(seed=1, weather_number=1, real_time=lambda: 100.0)
    game = screen.game
    game.player_x, game.player_y = 33, 73
    screen.handle_event(key(tcod.event.KeySym.RETURN))
    for monster in list(game.monsters):
        game.timeline.remove(monster)
    game.monsters.clear()
    game.hero.life = 10_000
    hero = game.hero
    spot = (hero.x + 6, hero.y)
    assert game.local.can_stand(*spot) and line_of_sight(game.local, spot, hero.place)
    pack = []
    for number, kind in enumerate(others):
        place = (spot[0], spot[1] + 1 + number)
        assert game.local.can_stand(*place)
        pack.append(Creature(kind, *place, mood=Mood.HUNTING))
        game.add_monster(pack[-1], ticks_from_now=100_000)
    shaman = Creature(SHAMAN, *spot, mood=Mood.HUNTING)
    game.add_monster(shaman, ticks_from_now=1)
    if pack:
        form_pack([*pack, shaman])
    return screen, shaman, pack


def drawn(screen):
    from pyreheart.ui.panels import new_console

    console = new_console()
    screen.draw(console)
    return console


def test_the_screen_shows_a_chant_its_count_and_the_moment_it_is_done():
    from pyreheart.ui.map_screen import CHANT_IS_DONE

    screen, shaman, _ = screen_with_a_shaman()
    game = screen.game
    screen.wait()
    console = drawn(screen)
    # The panel of the monster the mouse points at tells what it chants and how long the player has.
    screen.look = shaman.place
    lines = screen._monster_lines(shaman)
    assert lines[:3] == ["Shaman", "Chants slow", "Done in 3 actions"]
    panel = text_of(drawn(screen), 58, 35, 22, 10)
    assert "Chants slow" in panel and "Done in 3 actions" in panel
    screen.look = None
    # The row of who is next: you, you, you, the chant is done, the shaman.
    who = text_of(console, 0, 35, 20, 10).splitlines()[-2]
    assert who.replace(" ", "").replace("│", "").startswith(f"@@@{CHANT_IS_DONE}s")
    # On the map the cell of the ring under the shaman counts the actions.
    cell = (shaman.x - screen.local_camera_x, shaman.y + 1 - screen.local_camera_y)
    assert chr(console.rgb["ch"][cell]) == "3"
    screen.wait()
    screen.wait()
    assert chr(drawn(screen).rgb["ch"][cell]) == "1"
    screen.wait()
    assert game.chant_of(shaman) is None and chr(drawn(screen).rgb["ch"][cell]) != "1"


def test_the_first_panel_tells_that_the_player_is_slowed_and_for_how_long():
    screen, _, _ = screen_with_a_shaman()
    game = screen.game
    weather = game.weather_in_words
    assert weather[:16] in text_of(drawn(screen), 0, 35, 20, 10)
    for _ in range(4):
        screen.wait()
    panel = text_of(drawn(screen), 0, 35, 20, 10)
    # The spell came at tick 301 and lasts five beats; it is tick 400.
    assert "Slowed 4.0" in panel and weather[:16] not in panel
    while SLOW in game.hero.under:
        screen.wait()
    panel = text_of(drawn(screen), 0, 35, 20, 10)
    assert "Slowed" not in panel and game.weather_in_words[:16] in panel


def test_the_last_panel_tells_that_a_wolf_is_hasted_and_everything_about_it_still_fits():
    from pyreheart.ui.map_screen import LOCATION_PANEL

    screen, _, (wolf,) = screen_with_a_shaman(WOLF)
    for _ in range(4):
        screen.wait()
    assert screen._monster_lines(wolf)[-1] == "Hasted 5.0" and "A step: 0.4 beats" in screen._monster_lines(wolf)
    wolf.burning, wolf.bleeding = 2, 2
    lines = screen._monster_lines(wolf)
    assert lines[-2:] == ["Hasted 5.0", "Burning, bleeding"]
    # (The wolf of this test rests for a thousand beats: only that line is longer than a real one.)
    assert all(len(line) <= LOCATION_PANEL.inner.width - 2 for line in lines if not line.startswith("Acts in"))
    # A name, a bar and six lines: the panel holds them all.
    assert len(lines) + 1 <= LOCATION_PANEL.inner.height
    screen.look = wolf.place
    panel = text_of(drawn(screen), 58, 35, 22, 10)
    assert "Hasted 5.0" in panel and "Burning, bleeding" in panel
