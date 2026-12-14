"""Every message fits on one row of the messages panel, and a longer one is never cut off."""

import pytest
from conftest import MESSAGE_FITS

from pyreheart.game import creatures, game, travel
from pyreheart.local.trees import TREE_NAMES
from pyreheart.ui import map_screen
from pyreheart.ui.map_screen import MESSAGE_WIDTH, MESSAGES_AREA, rows_of_messages
from pyreheart.worldgen.biomes import BIOME_NAMES


def sentences_of(module) -> list[str]:
    """The texts a module keeps under a name in capitals, also those in a table."""
    found = []
    for name, value in vars(module).items():
        if not name.isupper():
            continue
        values = value.values() if isinstance(value, dict) else [value]
        found += [text for text in values if isinstance(text, str) and text.endswith((".", "!"))]
    return found


def test_the_test_and_the_panel_agree_on_how_wide_a_message_may_be():
    assert MESSAGE_WIDTH == MESSAGE_FITS and MESSAGES_AREA.width >= MESSAGE_WIDTH + 4


@pytest.mark.parametrize("module", [game, travel, map_screen])
def test_every_message_with_a_name_of_its_own_fits(module):
    sentences = sentences_of(module)
    assert sentences
    assert [text for text in sentences if len(text.format(biome="forest")) > MESSAGE_FITS] == []


def test_the_longest_name_of_a_landscape_still_fits():
    for name in BIOME_NAMES.values():
        for message in (game.YOU_ENTER, game.YOU_WALK_INTO):
            assert len(message.format(biome=name.lower())) <= MESSAGE_FITS


def test_the_longest_name_of_a_tree_still_fits():
    assert TREE_NAMES
    for name in TREE_NAMES.values():
        article = "An" if name[0] in "AEIOU" else "A"
        assert len(f"{article} {name.lower()} stands in the way.") <= MESSAGE_FITS


def test_what_a_kind_of_creature_brings_into_a_message_fits():
    kinds = [kind for kind in vars(creatures).values() if isinstance(kind, creatures.Kind)]
    assert len(kinds) >= 5
    for kind in kinds:
        name = kind.name.lower()
        told = [f"The {name} {kind.call}"] if kind.call else []
        if kind.heavy_blow is not None:
            weapon = kind.heavy_blow.weapon
            told += [f"The {name} raises its {weapon}.", f"The {name}'s {weapon} hits the ground."]
        if kind.shot is not None:
            told.append(f"The {name} {kind.shot.reloads}.")
        told += [f"The {name}'s chant finds nobody.", f"The {name} moves freely again.", f"The {name} bleeds to death."]
        assert [message for message in told if len(message) > MESSAGE_FITS] == []


def test_messages_that_fit_get_a_row_each_and_only_the_newest_is_marked():
    rows = rows_of_messages(["One.", "Two.", "Three.", "Four.", "Five."], MESSAGE_FITS, 4)
    assert rows == [("Two.", False), ("Three.", False), ("Four.", False), ("Five.", True)]


def test_a_message_that_is_too_long_goes_on_over_the_next_row_and_nothing_is_cut_off():
    long = "The grandmother of all trolls raises her enormous club."
    rows = rows_of_messages(["One.", "Two.", "Three.", long], MESSAGE_FITS, 4)
    shown = [text for text, _ in rows]
    assert shown == ["Two.", "Three.", "The grandmother of all trolls", " raises her enormous club."]
    assert [newest for _, newest in rows] == [False, False, True, True]
    assert all(len(text) <= MESSAGE_FITS for text, _ in rows)


def test_an_older_message_is_shown_whole_or_not_at_all():
    long = "The grandmother of all trolls raises her enormous club."
    rows = rows_of_messages(["One.", long, "Two.", "Three."], MESSAGE_FITS, 3)
    assert [text for text, _ in rows] == ["Two.", "Three."]


def test_the_newest_message_is_always_shown_even_when_it_is_far_too_long():
    rows = rows_of_messages(["One.", "word " * 40], MESSAGE_FITS, 4)
    assert len(rows) == 4 and all(newest for _, newest in rows)


@pytest.mark.long_messages
def test_the_screen_shows_a_long_message_whole():
    import tcod.console

    from pyreheart.ui.map_screen import MapScreen

    screen = MapScreen(seed=1, weather_number=1)
    screen.game.tell("No sound: the engine fell silent and nobody knows why.")
    console = tcod.console.Console(80, 45, order="F")
    screen.draw(console)
    area = MESSAGES_AREA
    rows = [
        "".join(chr(console.ch[x, y]) for x in range(area.x + 3, area.x + 3 + MESSAGE_WIDTH))
        for y in range(area.y, area.y + area.height)
    ]
    shown = " ".join(" ".join(rows).split())
    assert "No sound: the engine fell silent and nobody knows why." in shown


def test_the_messages_stand_over_the_map_and_the_newest_is_marked_and_lightest():
    from pyreheart.ui.map_screen import KEYS_PANEL, MESSAGE_FADE, NEWEST_MARK, MapScreen
    from pyreheart.ui.panels import new_console

    screen = MapScreen(seed=1, weather_number=1)
    screen.game.messages[:] = ["One.", "Two.", "Three."]
    console = new_console()
    screen.draw(console)
    area = MESSAGES_AREA
    rows = ["".join(chr(console.rgb["ch"][x, y]) for x in range(area.x + 1, area.x + area.width - 3)) for y in range(3)]
    assert [row.split() for row in rows] == [["One."], ["Two."], [NEWEST_MARK, "Three."]]
    colours = [tuple(int(part) for part in console.rgb["fg"][area.x + 3, y][:3]) for y in range(3)]
    assert colours == [MESSAGE_FADE[2], MESSAGE_FADE[1], MESSAGE_FADE[0]]
    # The keys have a panel of their own, without messages.
    keys = "".join(chr(code) for code in console.rgb["ch"][KEYS_PANEL.x : KEYS_PANEL.x + KEYS_PANEL.width, KEYS_PANEL.y])
    assert "KEYS" in keys


def test_the_messages_move_aside_when_the_player_stands_under_them():
    from pyreheart.ui.map_screen import MAP_AREA, NEWEST_MARK, MapScreen
    from pyreheart.ui.panels import new_console

    screen = MapScreen(seed=1, weather_number=1)
    game = screen.game
    screen.camera_x, screen.camera_y = game.player_x - 40, game.player_y - 1  # the player at the top of the map
    game.messages[:] = ["Here."]
    console = new_console()
    screen.draw(console)
    top = "".join(chr(code) for code in console.rgb["ch"][:, 0])
    bottom = "".join(chr(code) for code in console.rgb["ch"][:, MAP_AREA.height - MESSAGES_AREA.height])
    assert "Here." not in top and f"{NEWEST_MARK} Here." in bottom
    assert chr(console.rgb["ch"][40, 1]) == "@"
