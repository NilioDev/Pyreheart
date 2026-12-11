"""The message log: read back what the game told."""

import tcod.event

from pyreheart.ui.map_screen import MapScreen
from pyreheart.ui.message_log import BLOOD, FIRE, FRAME, MAGIC, ROWS, MessageLog, harm_words, rows_of_log
from pyreheart.ui.panels import new_console
from test_local_map import key

KEY = tcod.event.KeySym


def text_on(console, row):
    return "".join(chr(code) for code in console.rgb["ch"][:, row])


def log_text(console):
    return "\\n".join(text_on(console, row) for row in range(FRAME.y, FRAME.y + FRAME.height))


def many(count):
    return [f"Message {number}." for number in range(1, count + 1)]


def test_m_opens_the_log_and_m_or_esc_closes_it_while_the_game_stays():
    screen = MapScreen(seed=1, weather_number=1)
    assert not screen.log_open and not screen.is_written_in()
    screen.handle_event(key(KEY.M))
    assert screen.log_open and screen.is_written_in()  # Esc closes the log now, not the game
    console = new_console()
    screen.draw(console)
    assert "MESSAGE LOG" in log_text(console) and "Your journey begins." in log_text(console)
    screen.handle_event(key(KEY.ESCAPE))
    assert not screen.log_open
    screen.handle_event(key(KEY.M))
    screen.handle_event(key(KEY.M))
    assert not screen.log_open


def test_no_step_is_taken_while_the_log_is_open():
    screen = MapScreen(seed=1, weather_number=1)
    before = (screen.game.player_x, screen.game.player_y, screen.game.turn)
    screen.handle_event(key(KEY.M))
    for sym in (KEY.UP, KEY.DOWN, KEY.LEFT, KEY.PERIOD, KEY.RETURN, KEY.N):
        screen.handle_event(key(sym))
    assert (screen.game.player_x, screen.game.player_y, screen.game.turn) == before and screen.log_open


def test_the_log_opens_on_the_newest_messages_and_scrolls_back_to_the_oldest():
    screen = MapScreen(seed=1, weather_number=1)
    screen.game.messages[:] = many(ROWS + 30)
    screen.handle_event(key(KEY.M))
    console = new_console()
    screen.draw(console)
    shown = log_text(console)
    assert f"Message {ROWS + 30}." in shown and "Message 1." not in shown and "older" in shown and "newer" not in shown
    screen.handle_event(key(KEY.UP))
    screen.draw(console)
    assert f"Message {ROWS + 30}." not in log_text(console) and f"Message {ROWS + 29}." in log_text(console)
    screen.handle_event(key(KEY.PAGEUP))
    screen.handle_event(key(KEY.HOME))
    screen.draw(console)
    shown = log_text(console)
    assert "Message 1." in shown and "newer" in shown and "older" not in shown
    screen.handle_event(key(KEY.END))
    screen.draw(console)
    assert f"Message {ROWS + 30}." in log_text(console)


def test_the_log_never_scrolls_past_its_ends():
    log, messages = MessageLog(), many(ROWS + 5)
    log.scroll(1000, messages)
    assert log.back == 5
    log.scroll(-1000, messages)
    assert log.back == 0
    few = many(3)
    log.scroll(10, few)
    assert log.back == 0  # everything fits: nothing to scroll


def test_a_long_message_goes_on_over_the_next_row_of_the_log():
    rows = rows_of_log(["Short.", "word " * 30])
    assert rows[0] == ("Short.", False) and len(rows) > 2 and all(newest for _, newest in rows[1:])


def test_a_word_of_harm_has_the_colour_of_its_kind():
    assert harm_words("Your fireball burns the wolf.") == [(5, 13, FIRE), (14, 19, FIRE)]
    assert harm_words("The wolf bleeds to death.") == [(9, 15, BLOOD)]
    assert harm_words("The shaman chants at you.") == [(11, 17, MAGIC)]
    assert harm_words("The wolf bites you.") == []
    assert harm_words("A firefly burnished the quickest.") == []  # whole words only


def test_the_c_key_turns_the_colours_in_the_messages_on_and_off():
    from test_whole_fight import screen_in_the_forest

    from pyreheart.ui.map_screen import COLOURS_OFF, MESSAGES_AREA

    screen = screen_in_the_forest()
    game = screen.game

    def colour_of_burns():
        game.messages[:] = ["Your fireball burns the wolf."]
        console = new_console()
        screen.draw(console)
        area = MESSAGES_AREA
        row = "".join(chr(code) for code in console.rgb["ch"][area.x : area.x + area.width, area.y])
        return tuple(int(part) for part in console.rgb["fg"][area.x + row.index("burns"), area.y][:3])

    assert colour_of_burns() == FIRE
    screen.handle_event(key(KEY.C))
    assert game.messages[-1] == COLOURS_OFF and colour_of_burns() != FIRE
    screen.handle_event(key(KEY.C))
    assert colour_of_burns() == FIRE
