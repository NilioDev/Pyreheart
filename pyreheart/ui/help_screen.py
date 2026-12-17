"""The help screen: which key does what, and what every skill does. It opens over the map with "?".

The screen itself shows no list of keys any more: it would grow with every
new skill. Here there is room for all of them.
"""

import textwrap

import tcod.console
import tcod.event

from pyreheart.ui.panels import BACKGROUND, DIM, TEXT, TITLE, Rect, draw_panel

FRAME = Rect(6, 2, 68, 41)
KEY_WIDTH = 16  # the column of the keys
_KEY = tcod.event.KeySym
# "?" is Shift and the key of "/" on most keyboards; some send the question mark itself.
OPEN_KEYS = (_KEY.SLASH, _KEY.QUESTION)
CLOSE_KEYS = (*OPEN_KEYS, _KEY.ESCAPE)

LOCAL_KEYS = [
    ("Arrows, numpad", "walk; walk into a monster to strike it"),
    (".", "wait"),
    ("F", "shoot: once to aim, again to shoot"),
    ("1 - 9", "use a skill; one you aim with: twice"),
    ("Tab", "aim at the next monster"),
    ("Q", "drink a potion"),
    ("L", "look closer at what lies around"),
    ("W", "watch: let time pass until something comes"),
    ("V (hold)", "look under the trees"),
    ("Backspace", "leave the region"),
    ("M", "message log"),
    ("G / H / C", "red glow / numbers at blows / colours"),
]
WORLD_KEYS = [
    ("Arrows, numpad", "walk"),
    (".", "wait"),
    ("Enter", "walk into the region you stand in"),
    ("Tab", "next view of the map"),
    ("N", "a new world"),
    ("M", "message log"),
]
ALWAYS_KEYS = [
    ("? / F1 / F3", "this help / the test list / developer info"),
    ("F11", "full screen"),
    ("Esc", "quit"),
]
CLOSES = "? or Esc closes"
Skill = tuple[str, str, str, list[str]]  # key, name, what it does, and short facts: "Costs 1.5  Reach 8"
HEADING, LINE, FACT = "heading", "line", "fact"


def is_help_key(event: tcod.event.Event) -> bool:
    """True for a press of "?" (not while it is held down)."""
    return isinstance(event, tcod.event.KeyDown) and event.sym in OPEN_KEYS and not event.repeat


def handle_event(event: tcod.event.Event) -> bool:
    """React to a key while the help is open. Returns False when it closes."""
    return not (isinstance(event, tcod.event.KeyDown) and event.sym in CLOSE_KEYS and not event.repeat)


def rows_of_help(on_local_map: bool, skills: list[Skill]) -> list[tuple[str, str, str]]:
    """The rows of the help: (left column, right column, kind of row)."""
    rows: list[tuple[str, str, str]] = [("KEYS", "", HEADING), ("", "", LINE)]
    width = FRAME.width - 4 - KEY_WIDTH
    for key, does in (LOCAL_KEYS if on_local_map else WORLD_KEYS) + ALWAYS_KEYS:
        lines = textwrap.wrap(does, width) or [""]
        rows += [(key if number == 0 else "", line, LINE) for number, line in enumerate(lines)]
    if on_local_map and skills:
        rows += [("", "", LINE), ("SKILLS", "", HEADING)]
        for key, name, about, facts in skills:
            lines = textwrap.wrap(about, width) or [""]
            rows.append(("", "", LINE))
            rows.append((f"{key}  {name}", lines[0], LINE))
            rows += [("", line, LINE) for line in lines[1:]]
            rows += [("", "   ".join(facts), FACT)] if facts else []
    return rows


def draw(console: tcod.console.Console, on_local_map: bool, skills: list[Skill]) -> None:
    """Draw the help over what is on the console."""
    console.draw_rect(FRAME.x, FRAME.y, FRAME.width, FRAME.height, ord(" "), bg=BACKGROUND)
    draw_panel(console, FRAME, "HELP")
    x, y = FRAME.x + 2, FRAME.y + 2
    for row, (left, right, kind) in enumerate(rows_of_help(on_local_map, skills)[: FRAME.height - 5]):
        if kind == HEADING:
            console.print(x, y + row, left, fg=TITLE)
            continue
        console.print(x, y + row, left, fg=TITLE)
        console.print(x + KEY_WIDTH, y + row, right, fg=DIM if kind == FACT else TEXT)
    console.print(FRAME.x + FRAME.width - 2 - len(CLOSES), FRAME.y + FRAME.height - 2, CLOSES, fg=DIM)
