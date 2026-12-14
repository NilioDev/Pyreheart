"""Looking closer with L: a mark on the map, and words about what lies there."""

import textwrap

import tcod.event
from test_aiming import alone_with
from test_local_map import key
from test_whole_fight import screen_in_the_forest

from pyreheart.local.descriptions import (
    ANIMAL_WORDS,
    CARCASS_WORDS,
    GROUND_WORDS,
    MONSTER_WORDS,
    PLACE_WORDS,
    TREE_WORDS,
    what_it_does,
)
from pyreheart.local.local_map import GROUND_NAMES, GROUND_RULES, Ground
from pyreheart.ui.map_screen import LOOK_ROWS, LOOK_START, LOOK_WIDTH
from pyreheart.ui.panels import new_console

KEY = tcod.event.KeySym


def test_every_ground_tree_place_and_monster_has_words_that_fit_the_panel():
    assert set(GROUND_WORDS) == set(GROUND_NAMES) == set(GROUND_RULES)
    for words in (
        *GROUND_WORDS.values(),
        *TREE_WORDS.values(),
        *PLACE_WORDS.values(),
        *MONSTER_WORDS.values(),
        *ANIMAL_WORDS.values(),
        CARCASS_WORDS.format(hunter="lynx", prey="ibex"),
    ):
        assert len(textwrap.wrap(words, LOOK_WIDTH)) <= LOOK_ROWS, words
    for ground in Ground:
        assert len(what_it_does(ground)) <= LOOK_WIDTH, ground
    from pyreheart.game.wildlife import ANIMALS, EATING, GRAZING, STALKING

    for kind in ANIMALS:
        assert kind.name in ANIMAL_WORDS
        for doing in (GRAZING, STALKING, EATING):
            assert len(f"{kind.name}, {doing}") <= LOOK_WIDTH


def test_what_it_does_follows_the_rules_of_the_ground():
    assert what_it_does(Ground.BOULDER) == "Blocks the way. Gives cover."
    assert what_it_does(Ground.BRAMBLES) == "Slow to cross. Thorns."
    assert what_it_does(Ground.PATH) == "Quick to walk."
    assert what_it_does(Ground.GRASS) == ""


def test_l_puts_a_mark_that_the_arrows_move_without_losing_time():
    screen = screen_in_the_forest()
    game = screen.game
    (wolf,) = alone_with(screen, (3, 0))
    stood, minutes = game.hero.place, game.clock.minutes
    screen.handle_event(key(KEY.L))
    assert screen.looking and screen.look == stood and game.messages[-1] == LOOK_START
    assert screen.is_written_in()  # Esc ends the look, it does not close the game
    for _ in range(3):
        screen.handle_event(key(KEY.RIGHT))
    assert screen.look == wolf.place and game.hero.place == stood and game.clock.minutes == minutes
    assert screen._look_words(*screen.look)[1] == MONSTER_WORDS["Wolf"]
    console = new_console()
    screen.draw(console)
    shown = "".join(chr(c) for c in console.rgb["ch"][20:58, 35:45].T.flatten())
    assert "LOOK" in shown and "Wolf" in shown
    screen.handle_event(key(KEY.ESCAPE))
    assert not screen.looking and screen.look is None


def test_open_ground_in_a_place_with_a_story_tells_its_story():
    screen = screen_in_the_forest()
    local = screen.game.local
    place = local.places[0]
    local.explored[:] = True
    screen.game.local_visible[:] = True  # the place may lie further off than the player sees
    for x in range(place.x - 2, place.x + 3):
        for y in range(place.y - 2, place.y + 3):
            if local.ground[x, y] in (Ground.GRASS, Ground.UNDERGROWTH) and local.crown_over(x, y) is None:
                name, words, _ = screen._look_words(x, y)
                assert name == place.kind.capitalize() and words.startswith(PLACE_WORDS[place.kind])
                return
    raise AssertionError("no open ground near the place")
