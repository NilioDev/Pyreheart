"""The message log: everything the game told, to read back.

The screen shows only the newest few messages. The log lies over the map
and holds all that the game has kept, the newest at the bottom. It opens on
its newest rows and scrolls back with the arrow keys, Page Up and Page Down,
Home and End, or the wheel of the mouse.

In a message the word that names a kind of harm can have the colour of that
kind: fire, blood, or a chant. The screen and the log colour them the same way.
"""

import re
import textwrap

import tcod.console
import tcod.event

from pyreheart.ui.panels import BACKGROUND, DIM, TEXT, TITLE, Rect, draw_panel

FRAME = Rect(10, 2, 60, 31)
ROWS = FRAME.height - 4  # rows of messages that fit
WIDTH = FRAME.width - 4
PAGE = ROWS - 2  # Page Up and Page Down keep two rows in view
WHEEL_ROWS = 3
KEY_HELP = "Up/Down  PgUp/PgDn  Home/End  wheel     M or Esc closes"
NEWEST = (236, 232, 206)
# The kinds of harm, the colour of each and the words that name it in a message.
FIRE, BLOOD, MAGIC = (255, 150, 60), (224, 72, 62), (190, 150, 255)
HARM_WORDS = {
    FIRE: ("fire", "fireball", "burn", "burns"),
    BLOOD: ("bleed", "bleeds", "blood", "thorns"),
    MAGIC: ("chant", "chants", "quickens", "slows", "heavy", "quick"),
}
_COLOUR_OF_WORD = {word: colour for colour, words in HARM_WORDS.items() for word in words}
_WORD = re.compile(r"[A-Za-z]+")
_KEY = tcod.event.KeySym
CLOSE_KEYS = (_KEY.M, _KEY.ESCAPE)


class MessageLog:
    """The log over the map, and how far the player has scrolled back in it."""

    def __init__(self) -> None:
        self.back = 0  # how many rows the view is scrolled back from the newest

    def open(self) -> None:
        """Start at the newest messages."""
        self.back = 0

    def scroll(self, rows: int, messages: list[str]) -> None:
        """Scroll back (a positive number) or forth, never past the oldest or the newest row."""
        furthest = max(0, len(rows_of_log(messages)) - ROWS)
        self.back = min(max(self.back + rows, 0), furthest)

    def handle_event(self, event: tcod.event.Event, messages: list[str]) -> bool:
        """React to a key or the mouse. Returns False when the log closes."""
        if isinstance(event, tcod.event.MouseWheel):
            self.scroll(event.y * WHEEL_ROWS, messages)
        if not isinstance(event, tcod.event.KeyDown):
            return True
        if event.sym in CLOSE_KEYS:
            return bool(event.repeat)
        steps = {
            _KEY.UP: 1, _KEY.DOWN: -1, _KEY.PAGEUP: PAGE, _KEY.PAGEDOWN: -PAGE,
            _KEY.HOME: len(messages) * 4, _KEY.END: -len(messages) * 4,
        }  # fmt: skip
        if event.sym in steps:
            self.scroll(steps[event.sym], messages)
        return True

    def draw(self, console: tcod.console.Console, messages: list[str], colours: bool = True) -> None:
        """Draw the log over what is on the console. ``colours``: the kinds of harm in their colour."""
        console.draw_rect(FRAME.x, FRAME.y, FRAME.width, FRAME.height, ord(" "), bg=BACKGROUND)
        draw_panel(console, FRAME, "MESSAGE LOG")
        rows = rows_of_log(messages)
        self.scroll(0, messages)
        last = len(rows) - self.back
        shown = rows[max(0, last - ROWS) : last]
        first_row = FRAME.y + 1 + ROWS - len(shown)
        for row, (text, is_newest) in enumerate(shown):
            print_message(console, FRAME.x + 2, first_row + row, text, NEWEST if is_newest else TEXT, colours)
        if not rows:
            console.print(FRAME.x + 2, FRAME.y + 1, "Nothing has been told yet.", fg=DIM)
        # Where the view is in the log: more above, more below.
        if last > ROWS:
            console.print(FRAME.x + FRAME.width - 12, FRAME.y, " ▲ older ", fg=TITLE, bg=BACKGROUND)
        if self.back > 0:
            console.print(FRAME.x + FRAME.width - 12, FRAME.y + FRAME.height - 1, " ▼ newer ", fg=TITLE, bg=BACKGROUND)
        console.print(FRAME.x + 2, FRAME.y + FRAME.height - 2, KEY_HELP, fg=DIM)


def rows_of_log(messages: list[str]) -> list[tuple[str, bool]]:
    """All messages as rows of text, the oldest first; for every row whether it is of the newest message."""
    rows: list[tuple[str, bool]] = []
    for number, message in enumerate(messages):
        lines = textwrap.wrap(message, WIDTH, subsequent_indent=" ") or [""]
        rows += [(line, number == len(messages) - 1) for line in lines]
    return rows


def harm_words(text: str) -> list[tuple[int, int, tuple[int, int, int]]]:
    """The words in a message that name a kind of harm: where each starts and ends, and its colour."""
    return [
        (found.start(), found.end(), _COLOUR_OF_WORD[found.group().lower()])
        for found in _WORD.finditer(text)
        if found.group().lower() in _COLOUR_OF_WORD
    ]


def print_message(
    console: tcod.console.Console, x: int, y: int, text: str, colour: tuple[int, int, int],
    colours: bool = True, strength: float = 1.0,
) -> None:  # fmt: skip
    """Print one row of a message. With ``colours`` a word of harm gets the colour of its kind.

    ``strength`` fades that colour along with an older message: 1.0 is the full colour.
    """
    console.print(x, y, text, fg=colour)
    if not colours:
        return
    for start, end, harm in harm_words(text):
        faded = tuple(round(part * strength) for part in harm)
        console.print(x + start, y, text[start:end], fg=faded)
