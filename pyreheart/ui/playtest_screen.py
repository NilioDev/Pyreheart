"""The test list in the game: mark every test, write what you found, copy it all.

F1 opens this screen over the game and closes it again. On the left stands
the list of tests of this build (see playtest.py), on the right what to do
for the chosen test and what the tester wrote about it.

- Up and Down choose a test; a list longer than the screen scrolls along,
  and so does the mouse wheel.
- Tab marks it: good, problem, or open again.
- Whatever is typed is written with the chosen test, where the cursor
  stands. Left, Right, Home and End move the cursor; Backspace and Delete
  take a character away.
- F2 copies the whole list as text, to paste it in the chat. It is also
  saved as a text file, in case the copy does not work.

Every change is kept at once (see ``save`` in playtest.py), so nothing is
lost when the game is closed.
"""

import textwrap
from collections.abc import Callable
from pathlib import Path

import tcod.console
import tcod.event

from pyreheart import config
from pyreheart.playtest import (
    FILE_NAME, GOOD, NOTES_AT_MOST, OPEN, PACKAGE, PROBLEM, STATUSES, TESTS, PlayTest,
    done, load, report, save, user_folder,
)  # fmt: skip
from pyreheart.render.tileset import font_codepoints
from pyreheart.ui.panels import BACKGROUND, DIM, TEXT, TITLE, Rect, draw_panel

_KEY = tcod.event.KeySym
SCREEN = Rect(0, 0, config.GRID_WIDTH, config.GRID_HEIGHT)
LIST = Rect(2, 5, 31, 30)  # the tests
LIST_STEP = 2  # every test has a row and an empty row below it, so the list reads easily
LIST_ROWS = LIST.height // LIST_STEP  # tests shown at once; a longer list scrolls
MORE_ABOVE, MORE_BELOW = "\u25b2 more", "\u25bc more"  # shown when tests lie above or below the shown part
DETAIL = Rect(35, 5, 43, 33)  # the chosen test: what to do, and what was found
STEPS_ROWS = 18  # rows for what to do
NOTES_ROWS = 11  # rows for what was found
COPY_BUTTON = "[ F2  Copy the whole list ]"
BACK_BUTTON = "[ F1  Back to the game ]"
BUTTONS_ROW = SCREEN.height - 6
TOLD_ROWS = 3  # rows under the buttons for what the screen tells
COPY_BUTTON_X = 2
BACK_BUTTON_X = SCREEN.width - 2 - len(BACK_BUTTON)
INTRODUCTION = "Try each test in the game. Then mark it here and write what you found."
KEY_HELP = "Up/Down choose  Tab good, problem, open  Type what you found  Left/Right"
STATUS_COLOURS = {OPEN: DIM, GOOD: (140, 220, 130), PROBLEM: (240, 120, 100)}
CHOSEN_BACK = (38, 38, 56)
BUTTON = (230, 210, 150)
COPIED = "Copied. Paste it in the chat with Ctrl+V."
NOT_COPIED = "Could not copy the list."
SAVED_AS = "The list is also saved as {path}"
NOT_SAVED = "Could not save what you wrote: {path}"
NOTES = (255, 255, 255)
UNKNOWN_CHARACTER = "?"  # shown for a typed character the font does not have


class PlaytestScreen:
    """Shows the test list and keeps what the tester marks and writes."""

    def __init__(
        self,
        tests: tuple[PlayTest, ...] = TESTS,
        package: str = PACKAGE,
        folder: Path | None = None,
        copy_text: Callable[[str], bool] | None = None,
    ) -> None:
        """``folder`` is where the progress is kept; left out, the folder of the user.

        ``copy_text`` puts a text on the clipboard and says whether that worked.
        Left out, the list is only saved as a file.
        """
        self.tests, self.package = tests, package
        folder = user_folder() if folder is None else folder
        self.path = folder / f"{FILE_NAME}.json"
        self.report_path = folder / f"{FILE_NAME}.txt"
        self.copy_text = copy_text
        self.progress = load(tests, self.path, package)
        self.chosen = 0
        self.top = 0  # the first test shown in the list; the list scrolls to keep the chosen test in view
        self.cursor = len(self.progress.notes[0]) if tests else 0  # where in the notes the next character comes
        self.told: list[str] = []  # the last thing the screen told the tester, a row each
        self._characters: frozenset[int] | None = None

    # ----- What the tester does -----

    def handle_event(self, event: tcod.event.Event) -> bool:
        """React to a key, typed text or a click. Returns False when the screen should close."""
        if isinstance(event, tcod.event.KeyDown):
            if event.sym in (_KEY.F1, _KEY.ESCAPE):
                return bool(event.repeat)
            if event.sym == _KEY.UP:
                self.choose(self.chosen - 1)
            elif event.sym in (_KEY.DOWN, _KEY.RETURN, _KEY.KP_ENTER):
                self.choose(self.chosen + 1)
            elif event.sym == _KEY.LEFT:
                self.cursor = max(self.cursor - 1, 0)
            elif event.sym == _KEY.RIGHT:
                self.cursor = min(self.cursor + 1, len(self.progress.notes[self.chosen]))
            elif event.sym == _KEY.HOME:
                self.cursor = 0
            elif event.sym == _KEY.END:
                self.cursor = len(self.progress.notes[self.chosen])
            elif event.sym == _KEY.BACKSPACE:
                self.take_away(self.cursor - 1)
            elif event.sym == _KEY.DELETE:
                self.take_away(self.cursor)
            elif event.repeat:
                return True  # the keys below act once, not while they are held down
            elif event.sym == _KEY.TAB:
                self.mark_next()
            elif event.sym == _KEY.F2 or (event.sym == _KEY.C and event.mod & tcod.event.Modifier.CTRL):
                self.copy()
        elif isinstance(event, tcod.event.TextInput):
            self.type(event.text)
        elif isinstance(event, tcod.event.MouseWheel):
            self.scroll(int(event.y) if event.flipped else -int(event.y))
        elif isinstance(event, tcod.event.MouseButtonDown) and event.button == tcod.event.MouseButton.LEFT:
            return self.click(int(event.position[0]), int(event.position[1]))
        return True

    def choose(self, number: int) -> None:
        """Choose a test of the list; past either end the first or the last stays chosen."""
        self.chosen = min(max(number, 0), len(self.tests) - 1)
        self.cursor = len(self.progress.notes[self.chosen])
        if self.chosen < self.top:
            self.top = self.chosen
        elif self.chosen >= self.top + LIST_ROWS:
            self.top = self.chosen - LIST_ROWS + 1

    def scroll(self, rows: int) -> None:
        """Scroll the list by this many tests (down when positive) without choosing another."""
        self.top = min(max(self.top + rows, 0), max(len(self.tests) - LIST_ROWS, 0))

    def mark_next(self) -> None:
        """Give the chosen test its next mark: open, good, problem, and open again."""
        if not self.tests[self.chosen].counts:
            return
        statuses = self.progress.statuses
        statuses[self.chosen] = STATUSES[(STATUSES.index(statuses[self.chosen]) + 1) % len(STATUSES)]
        self._keep()

    def type(self, text: str) -> None:
        """Put typed text in the notes of the chosen test, where the cursor stands."""
        notes = self.progress.notes[self.chosen]
        room = NOTES_AT_MOST - len(notes)
        text = text[: max(room, 0)]
        self.write(notes[: self.cursor] + text + notes[self.cursor :])
        self.cursor = min(self.cursor + len(text), len(self.progress.notes[self.chosen]))

    def take_away(self, at: int) -> None:
        """Take the character at this place out of the notes of the chosen test."""
        notes = self.progress.notes[self.chosen]
        if 0 <= at < len(notes):
            self.write(notes[:at] + notes[at + 1 :])
            self.cursor = at

    def write(self, notes: str) -> None:
        """Set what is written with the chosen test."""
        if self._characters is None:
            self._characters = frozenset(font_codepoints())
        notes = "".join(
            character if ord(character) in self._characters else UNKNOWN_CHARACTER
            for character in notes.replace("\n", " ").replace("\t", " ")
        )
        self.progress.notes[self.chosen] = notes[:NOTES_AT_MOST]
        self._keep()

    def copy(self) -> None:
        """Copy the whole list as text, and save it as a text file too."""
        text = report(self.tests, self.progress, self.package)
        copied = self.copy_text is not None and self.copy_text(text)
        self.told = [COPIED if copied else NOT_COPIED]
        try:
            self.report_path.parent.mkdir(parents=True, exist_ok=True)
            self.report_path.write_text(text + "\n", encoding="utf-8")
        except OSError:
            return
        self.told.append(SAVED_AS.format(path=_short(self.report_path)))

    def click(self, x: int, y: int) -> bool:
        """React to a click on a cell of the screen. Returns False when the screen should close."""
        row = self.top + (y - LIST.y) // LIST_STEP
        if LIST.contains(x, y) and row < len(self.tests):
            self.choose(row)
            if x >= LIST.x + LIST.width - len(PROBLEM):
                self.mark_next()  # a click on the mark itself changes it
        elif y == BUTTONS_ROW and COPY_BUTTON_X <= x < COPY_BUTTON_X + len(COPY_BUTTON):
            self.copy()
        elif y == BUTTONS_ROW and BACK_BUTTON_X <= x < BACK_BUTTON_X + len(BACK_BUTTON):
            return False
        return True

    def _keep(self) -> None:
        if save(self.progress, self.path, self.package):
            self.told = []
        else:
            self.told = [NOT_SAVED.format(path=_short(self.path))]

    # ----- Drawing -----

    def draw(self, console: tcod.console.Console) -> None:
        """Fill the console with the test list."""
        console.clear(bg=BACKGROUND)
        draw_panel(console, SCREEN, f"TEST LIST: {self.package}")
        marked, to_mark = done(self.tests, self.progress)
        console.print(2, 2, INTRODUCTION, fg=TEXT)
        count = f" {marked} of {to_mark} done "
        colour = STATUS_COLOURS[GOOD] if marked == to_mark else TITLE
        console.print(SCREEN.width - 2 - len(count), 0, count, fg=colour, bg=BACKGROUND)
        shown_tests = zip(self.tests, self.progress.statuses)
        for number, (test, status) in enumerate(shown_tests):
            if not self.top <= number < self.top + LIST_ROWS:
                continue
            row = LIST.y + (number - self.top) * LIST_STEP
            chosen = number == self.chosen
            back = CHOSEN_BACK if chosen else BACKGROUND
            if chosen:
                console.draw_rect(LIST.x, row, LIST.width, 1, ord(" "), bg=back)
            shown = f"{number + 1:>2}" if test.counts else "  "
            console.print(LIST.x, row, f"{shown} {test.title}", fg=TITLE if chosen else TEXT, bg=back)
            if test.counts:
                console.print(LIST.x + LIST.width - len(status), row, status, fg=STATUS_COLOURS[status], bg=back)
        if self.top > 0:
            console.print(LIST.x + LIST.width - len(MORE_ABOVE), LIST.y - 1, MORE_ABOVE, fg=DIM)
        if self.top + LIST_ROWS < len(self.tests):
            console.print(LIST.x + LIST.width - len(MORE_BELOW), LIST.y + LIST.height - 1, MORE_BELOW, fg=DIM)
        self._draw_chosen(console)
        console.print(COPY_BUTTON_X, BUTTONS_ROW, COPY_BUTTON, fg=BUTTON)
        console.print(BACK_BUTTON_X, BUTTONS_ROW, BACK_BUTTON, fg=BUTTON)
        told = [row for line in self.told for row in rows_of_text(line, SCREEN.width - 4)]
        for row, line in enumerate(told[:TOLD_ROWS]):
            console.print(2, BUTTONS_ROW + 1 + row, line, fg=TEXT)
        console.print(2, SCREEN.height - 2, KEY_HELP, fg=DIM)

    def _draw_chosen(self, console: tcod.console.Console) -> None:
        test = self.tests[self.chosen]
        x, y, width = DETAIL.x, DETAIL.y, DETAIL.width
        console.print(x, y, test.title, fg=TITLE)
        for row, line in enumerate(rows_of_steps(test.steps, width)[:STEPS_ROWS]):
            console.print(x, y + 2 + row, line, fg=TEXT)
        notes_y = y + 2 + STEPS_ROWS + 1
        console.print(x, notes_y, "What you found:", fg=DIM)
        # The notes with one more cell at their end, so the cursor can stand behind the last character.
        lines = rows_of_text(self.progress.notes[self.chosen] + " ", width, keep_spaces=True)[:NOTES_ROWS]
        before = 0
        for row, line in enumerate(lines):
            console.print(x, notes_y + 1 + row, line, fg=NOTES)
            if before <= self.cursor < before + len(line):
                cell = (x + self.cursor - before, notes_y + 1 + row)
                console.rgb["fg"][cell][:3], console.rgb["bg"][cell][:3] = BACKGROUND, NOTES
            before += len(line)


def rows_of_steps(steps: tuple[str, ...], width: int) -> list[str]:
    """The steps of a test as rows of text, with an empty row between two steps."""
    rows: list[str] = []
    for step in steps:
        if rows:
            rows.append("")
        rows.extend(rows_of_text(step, width))
    return rows


def rows_of_text(text: str, width: int, keep_spaces: bool = False) -> list[str]:
    """Cut a text into rows of at most ``width`` characters, at its spaces where it can.

    ``keep_spaces`` is for a text that is being typed: a space at the end of
    a row stays, so the cursor stands where the next character will come.
    """
    return textwrap.wrap(text, width, drop_whitespace=not keep_spaces) or [""]


def _short(path: Path) -> str:
    """A path as the tester knows it: with ~ for their own folder."""
    try:
        return "~/" + str(path.relative_to(Path.home()))
    except ValueError:
        return str(path)
