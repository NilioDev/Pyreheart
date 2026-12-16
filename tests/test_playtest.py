"""The test list of a build: marking tests, writing findings, copying the list, keeping it."""

import tcod.event

from pyreheart import config
from pyreheart.playtest import (
    GOOD, NOTES_AT_MOST, OPEN, PACKAGE, PROBLEM, TESTS, PlayTest, Progress, done, load, report, save,
)  # fmt: skip
from pyreheart.ui import playtest_screen
from pyreheart.ui.map_screen import KEY_HELP, PLAYTEST_HINT, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.ui.playtest_screen import (
    BACK_BUTTON_X, BUTTONS_ROW, COPIED, COPY_BUTTON_X, DETAIL, INTRODUCTION, LIST, LIST_ROWS, LIST_STEP, NOT_COPIED,
    NOTES_ROWS, STEPS_ROWS, PlaytestScreen, rows_of_steps, rows_of_text,
)  # fmt: skip
from pyreheart.ui.window import _wants_to_quit

KEY = tcod.event.KeySym
THREE = (
    PlayTest("Crossbow", ("Shoot a wolf.", "Is the bolt good?")),
    PlayTest("Fireball", ("Throw one.",)),
    PlayTest("Other findings", ("Anything else.",), counts=False),
)


def key(sym, mod=tcod.event.Modifier.NONE, repeat=False):
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=mod, repeat=repeat)


def typed(text):
    return tcod.event.TextInput(text=text)


def click(x, y):
    return tcod.event.MouseButtonDown(position=tcod.event.Point(float(x), float(y)), button=tcod.event.MouseButton.LEFT)


def text_on(console, row):
    return "".join(chr(character) for character in console.rgb["ch"][:, row])


def test_f1_opens_the_test_list_over_the_game_and_closes_it_again(tmp_path):
    screen = MapScreen(seed=1, weather_number=1, playtest_folder=tmp_path)
    assert not screen.is_written_in()
    screen.handle_event(key(KEY.F1))
    assert screen.playtest_open and screen.is_written_in()
    console = new_console()
    screen.draw(console)
    assert f"TEST LIST: {PACKAGE}" in text_on(console, 0)
    screen.handle_event(key(KEY.F1))
    assert not screen.playtest_open
    screen.draw(console)
    assert "KEYS" in "".join(text_on(console, row) for row in range(config.GRID_HEIGHT))


def test_esc_closes_the_list_and_not_the_game(tmp_path):
    screen = MapScreen(seed=1, weather_number=1, playtest_folder=tmp_path)
    screen.handle_event(key(KEY.F1))
    escape = key(KEY.ESCAPE)
    # The window leaves Esc to a screen that is written in, and quits on it otherwise.
    assert not _wants_to_quit(escape, is_written_in=True)
    assert _wants_to_quit(escape, is_written_in=False)
    screen.handle_event(escape)
    assert not screen.playtest_open


def test_the_game_stands_still_while_the_list_is_open(tmp_path):
    screen = MapScreen(seed=1, weather_number=1, playtest_folder=tmp_path)
    game = screen.game
    before = (game.player_x, game.player_y, game.clock.minutes, game.world.seed)
    screen.handle_event(key(KEY.F1))
    for sym in (KEY.UP, KEY.DOWN, KEY.LEFT, KEY.PERIOD, KEY.RETURN, KEY.N, KEY.TAB, KEY.BACKSPACE):
        screen.handle_event(key(sym))
    screen.handle_event(typed("n"))
    assert (game.player_x, game.player_y, game.clock.minutes, game.world.seed) == before
    assert screen.playtest_open


def test_the_game_tells_about_the_list(tmp_path):
    screen = MapScreen(seed=1, weather_number=1, playtest_folder=tmp_path)
    assert screen.game.messages[-1] == PLAYTEST_HINT
    assert any("F1 tests" in line for line in KEY_HELP)


def test_tab_marks_a_test_good_then_problem_then_open_again(tmp_path):
    screen = PlaytestScreen(THREE, "Test package 1", tmp_path)
    assert screen.progress.statuses == [OPEN, OPEN, OPEN]
    screen.handle_event(key(KEY.TAB))
    assert screen.progress.statuses[0] == GOOD
    screen.handle_event(key(KEY.TAB))
    assert screen.progress.statuses[0] == PROBLEM
    screen.handle_event(key(KEY.TAB))
    assert screen.progress.statuses[0] == OPEN
    # A key that is held down marks once.
    screen.handle_event(key(KEY.TAB, repeat=True))
    assert screen.progress.statuses[0] == OPEN


def test_up_and_down_choose_a_test_and_stop_at_the_ends(tmp_path):
    screen = PlaytestScreen(THREE, "Test package 1", tmp_path)
    screen.handle_event(key(KEY.UP))
    assert screen.chosen == 0
    screen.handle_event(key(KEY.DOWN))
    screen.handle_event(key(KEY.RETURN))  # Enter goes on to the next test
    assert screen.chosen == 2
    screen.handle_event(key(KEY.DOWN))
    assert screen.chosen == 2
    # The place for other findings has nothing to mark.
    screen.handle_event(key(KEY.TAB))
    assert screen.progress.statuses == [OPEN, OPEN, OPEN]


def test_what_is_typed_is_written_with_the_chosen_test(tmp_path):
    screen = PlaytestScreen(THREE, "Test package 1", tmp_path)
    screen.handle_event(key(KEY.DOWN))
    for text in ("D", "e", " ", "bal is té", " luid"):
        screen.handle_event(typed(text))
    assert screen.progress.notes == ["", "De bal is té luid", ""]
    screen.handle_event(key(KEY.BACKSPACE))
    screen.handle_event(key(KEY.BACKSPACE, repeat=True))  # held down: it keeps taking away
    assert screen.progress.notes[1] == "De bal is té lu"
    screen.handle_event(typed("x" * 1000))
    assert len(screen.progress.notes[1]) == NOTES_AT_MOST
    console = new_console()
    screen.draw(console)
    assert "De bal is té lu" in text_on(console, DETAIL.y + 2 + STEPS_ROWS + 2)


def test_a_character_the_font_does_not_have_becomes_a_question_mark(tmp_path):
    screen = PlaytestScreen(THREE, "Test package 1", tmp_path)
    screen.handle_event(typed("goed \U0001f600"))
    assert screen.progress.notes[0] == "goed ?"
    screen.draw(new_console())


def test_the_report_tells_every_test_with_its_mark_and_what_was_found():
    progress = Progress([GOOD, PROBLEM, OPEN], ["", "burns  too\nlong", "the troll stood still"])
    assert done(THREE, progress) == (2, 2)
    assert report(THREE, progress, "Test package 1").splitlines() == [
        "Pyreheart, Test package 1: 2 of 2 tests done",
        "1. Crossbow: good",
        "2. Fireball: problem. burns too long",
        "Other findings: the troll stood still",
    ]
    empty = Progress.new(THREE)
    assert done(THREE, empty) == (0, 2)
    assert report(THREE, empty, "Test package 1").splitlines()[-1] == "Other findings: -"


def test_f2_copies_the_whole_list_and_saves_it_as_a_file(tmp_path):
    copied = []
    screen = PlaytestScreen(THREE, "Test package 1", tmp_path, copy_text=lambda text: copied.append(text) or True)
    screen.handle_event(key(KEY.TAB))
    screen.handle_event(typed("fine"))
    screen.handle_event(key(KEY.F2))
    assert copied == [report(THREE, screen.progress, "Test package 1")]
    assert "1. Crossbow: good. fine" in copied[0]
    assert screen.told[0] == COPIED and screen.report_path.name in screen.told[1]
    assert screen.report_path.read_text(encoding="utf-8") == copied[0] + "\n"
    # Ctrl+C does the same.
    screen.handle_event(key(KEY.C, mod=tcod.event.Modifier.LCTRL))
    assert len(copied) == 2


def test_without_a_clipboard_the_screen_tells_where_the_list_is_saved(tmp_path):
    for copy_text in (None, lambda text: False):
        screen = PlaytestScreen(THREE, "Test package 1", tmp_path, copy_text=copy_text)
        screen.handle_event(key(KEY.F2))
        assert screen.told[0] == NOT_COPIED and screen.report_path.name in screen.told[1]
        assert screen.report_path.exists()
        console = new_console()
        screen.draw(console)
        assert NOT_COPIED in text_on(console, BUTTONS_ROW + 1)
        # The whole path is told, over more than one row when it is long.
        rows = "".join(text_on(console, BUTTONS_ROW + row)[2:-2] for row in (2, 3)).replace(" ", "")
        assert str(screen.report_path) in rows


def test_what_was_marked_and_written_is_still_there_the_next_time(tmp_path):
    screen = PlaytestScreen(THREE, "Test package 1", tmp_path)
    screen.handle_event(key(KEY.TAB))
    screen.handle_event(key(KEY.DOWN))
    screen.handle_event(typed("too loud"))
    again = PlaytestScreen(THREE, "Test package 1", tmp_path)
    assert again.progress.statuses == [GOOD, OPEN, OPEN]
    assert again.progress.notes == ["", "too loud", ""]
    # The list of another package starts empty, and so does one whose file is broken.
    assert PlaytestScreen(THREE, "Test package 2", tmp_path).progress == Progress.new(THREE)
    screen.path.write_text("not a list", encoding="utf-8")
    assert PlaytestScreen(THREE, "Test package 1", tmp_path).progress == Progress.new(THREE)


def test_progress_that_cannot_be_kept_is_told(tmp_path):
    blocked = tmp_path / "a file"
    blocked.write_text("in the way")
    screen = PlaytestScreen(THREE, "Test package 1", blocked)
    screen.handle_event(key(KEY.TAB))
    assert screen.progress.statuses[0] == GOOD
    assert "Could not save" in screen.told[0]
    assert not save(screen.progress, blocked / "x.json")
    assert load(THREE, blocked / "x.json") == Progress.new(THREE)


def test_a_click_chooses_a_test_marks_it_copies_and_goes_back(tmp_path):
    copied = []
    screen = PlaytestScreen(THREE, "Test package 1", tmp_path, copy_text=lambda text: copied.append(text) or True)
    assert screen.handle_event(click(LIST.x + 4, LIST.y + LIST_STEP))
    assert screen.chosen == 1 and screen.progress.statuses[1] == OPEN
    assert screen.handle_event(click(LIST.x + LIST.width - 2, LIST.y + LIST_STEP))  # on the mark itself
    assert screen.progress.statuses[1] == GOOD
    assert screen.handle_event(click(LIST.x + 4, LIST.y + 20))  # below the list: nothing
    assert screen.chosen == 1
    assert screen.handle_event(click(COPY_BUTTON_X + 3, BUTTONS_ROW))
    assert len(copied) == 1
    assert not screen.handle_event(click(BACK_BUTTON_X + 3, BUTTONS_ROW))


def test_the_list_of_this_build_fits_the_screen(tmp_path):
    # A list longer than the screen scrolls (see test_a_long_list_scrolls_to_keep_the_chosen_test_in_view).
    for line in (playtest_screen.KEY_HELP, INTRODUCTION):
        assert len(line) <= config.GRID_WIDTH - 4
    assert LIST.x + LIST.width < DETAIL.x and DETAIL.x + DETAIL.width <= config.GRID_WIDTH - 2
    assert DETAIL.y + 2 + STEPS_ROWS + 2 + NOTES_ROWS <= BUTTONS_ROW - 1
    for test in TESTS:
        assert len(f"12 {test.title}") + 1 + len(PROBLEM) <= LIST.width, test.title
        assert len(rows_of_steps(test.steps, DETAIL.width)) <= STEPS_ROWS, test.title
    assert len(rows_of_text("w" * NOTES_AT_MOST + " ", DETAIL.width, keep_spaces=True)) <= NOTES_ROWS
    assert sum(test.counts for test in TESTS) == len(TESTS) - 1 and not TESTS[-1].counts
    # Every test of the list can be drawn.
    screen = PlaytestScreen(folder=tmp_path)
    console = new_console()
    for number, test in enumerate(TESTS):
        screen.choose(number)
        screen.draw(console)
        assert test.title in text_on(console, DETAIL.y)
        assert test.title in text_on(console, LIST.y + (number - screen.top) * LIST_STEP)


def test_the_cursor_goes_back_into_the_text_to_change_it(tmp_path):
    screen = PlaytestScreen(THREE, "Test package 1", tmp_path)
    screen.handle_event(typed("de bal is luid"))
    for _ in range(4):
        screen.handle_event(key(KEY.LEFT))
    screen.handle_event(typed("te "))
    assert screen.progress.notes[0] == "de bal is te luid"
    screen.handle_event(key(KEY.HOME))
    screen.handle_event(key(KEY.LEFT))  # not past the start
    screen.handle_event(key(KEY.DELETE))
    screen.handle_event(typed("D"))
    assert screen.progress.notes[0] == "De bal is te luid"
    screen.handle_event(key(KEY.RIGHT))
    screen.handle_event(key(KEY.BACKSPACE))
    assert screen.progress.notes[0] == "D bal is te luid"
    screen.handle_event(key(KEY.END))
    screen.handle_event(key(KEY.RIGHT))  # not past the end
    screen.handle_event(typed("!"))
    assert screen.progress.notes[0] == "D bal is te luid!"
    # The cursor shows as a light cell, and stands at the end of the notes of a test that is chosen.
    screen.handle_event(key(KEY.HOME))
    console = new_console()
    screen.draw(console)
    cell = (DETAIL.x, DETAIL.y + 2 + STEPS_ROWS + 2)
    assert tuple(console.rgb["bg"][cell][:3]) == (255, 255, 255) and chr(console.rgb["ch"][cell]) == "D"
    screen.handle_event(key(KEY.DOWN))
    screen.handle_event(key(KEY.UP))
    assert screen.cursor == len(screen.progress.notes[0])
    # A full field takes no more.
    screen.handle_event(typed("x" * 1000))
    screen.handle_event(key(KEY.HOME))
    screen.handle_event(typed("y"))
    assert len(screen.progress.notes[0]) == NOTES_AT_MOST and not screen.progress.notes[0].startswith("y")


def test_a_long_list_scrolls_to_keep_the_chosen_test_in_view(tmp_path):
    many = tuple(PlayTest(f"Test {number}", ("Do it.",)) for number in range(1, 26))
    screen = PlaytestScreen(many, "Test package 1", tmp_path)
    console = new_console()
    screen.draw(console)
    assert "Test 1 " in text_on(console, LIST.y)
    assert "more" in text_on(console, LIST.y + LIST.height - 1)  # more tests below
    for _ in range(LIST_ROWS):
        screen.handle_event(key(KEY.DOWN))
    assert screen.chosen == LIST_ROWS and screen.top == 1
    screen.draw(console)
    assert f"Test {LIST_ROWS + 1} " in text_on(console, LIST.y + (LIST_ROWS - 1) * LIST_STEP)
    assert "more" in text_on(console, LIST.y - 1)  # and now above too
    # A click picks the test that is shown there, not the one that stood there before scrolling.
    screen.handle_event(click(LIST.x + 1, LIST.y))
    assert screen.chosen == 1
    # The wheel scrolls without choosing, and stops at the ends.
    screen.handle_event(tcod.event.MouseWheel(x=0, y=-100, flipped=False))
    assert screen.top == len(many) - LIST_ROWS and screen.chosen == 1
    screen.handle_event(tcod.event.MouseWheel(x=0, y=100, flipped=False))
    assert screen.top == 0
