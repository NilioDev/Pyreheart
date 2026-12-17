"""The bar below a local map: who you are, your skills and your target, plus what stands loose over the map.

The bar has three framed panels next to each other:

    YOU      your life (and, later, a second bar such as mana) and what you suffer from
    SKILLS   ten tiles: the skills on the keys 1 to 9, and F, the weapon you shoot with
    TARGET   the monster you aim at, the cell you look at, or what a skill does

A tile names its skill. While a skill comes back after use, its tile fills
with orange from left to right and tells how many beats it still needs. This
file only draws; ``map_screen.py`` decides what goes in.
"""

import math
from dataclasses import dataclass, field

import numpy as np
import tcod.console

from pyreheart.ui.panels import BACKGROUND, DIM, TEXT, TITLE, Rect

YOU_PANEL = Rect(0, 36, 22, 9)
SKILLS_PANEL = Rect(22, 36, 36, 9)
TARGET_PANEL = Rect(58, 36, 22, 9)

# The tiles of the skills: two columns of five, keys 1 to 5 on the left, 6 to 9 and F on the right.
TILE_KEYS = ("1", "2", "3", "4", "5", "6", "7", "8", "9", "F")
TILE_WIDTH = 16
TILES_IN_A_COLUMN = 5
COLUMN_STEP = 17  # a tile and the gap after it
FIRST_TILE_ROW = SKILLS_PANEL.y + 2  # one empty row under the title

# The backgrounds of a tile.
TILE_READY = (40, 40, 56)
TILE_EMPTY = (18, 18, 26)
TILE_COMING_BACK = (74, 42, 22)  # the part of a tile that has come back already ...
TILE_WAITING = (14, 14, 20)  # ... and the part that has not
TILE_AIMING = (78, 60, 22)
TILE_POINTED_AT = (84, 84, 118)  # the mouse is on it
AIM_COLOUR = (255, 200, 90)
BEATS_COLOUR = (255, 170, 100)  # the beats a skill still needs
NOT_READY_TEXT = (140, 140, 155)
NOT_READY_WORD = (230, 120, 90)  # a weapon that must be made ready first: "Reload"

# A bar with its word and number in it: white letters on the bar.
BAR_TEXT = (240, 240, 240)
LOW_LIFE = 0.25  # below this part of their life the player is warned
LOW_LIFE_DARK, LOW_LIFE_LIGHT = (170, 40, 40), (255, 70, 60)
LOW_LIFE_FRAME = (200, 60, 60)
PULSES_PER_SECOND = 1.0

SHADE = 0.45  # the map behind loose words keeps this much of its colour


@dataclass(frozen=True)
class Tile:
    """What a tile of the skills shows. A tile without a name is an empty place for a later skill."""

    key: str
    name: str = ""
    sign: str = ""
    colour: tuple[int, int, int] = DIM
    left: float = 0.0  # beats until the skill can be used again; 0 when it is ready
    takes: float = 0.0  # beats it needs to come back after use
    word: str = ""  # said instead of the name while it must be made ready first, such as "Reload"
    about: str = ""  # what it does, in a sentence, for the panel on the right and the help
    facts: list[str] = field(default_factory=list)  # short lines under it: what it costs, how far it reaches

    @property
    def empty(self) -> bool:
        return not self.name


def tile_place(index: int) -> tuple[int, int]:
    """The screen cell where the tile with this index (0 is key 1, 9 is key F) begins."""
    column, row = divmod(index, TILES_IN_A_COLUMN)
    return SKILLS_PANEL.x + 1 + column * COLUMN_STEP, FIRST_TILE_ROW + row


def tile_at(screen_x: int, screen_y: int) -> int | None:
    """The index of the tile at a cell of the screen, or None."""
    for index in range(len(TILE_KEYS)):
        x, y = tile_place(index)
        if y == screen_y and x <= screen_x < x + TILE_WIDTH:
            return index
    return None


def beats_text(beats: float) -> str:
    """The beats a skill still needs, rounded up to whole ones so the name keeps its room: 6.5 is "7"."""
    return str(math.ceil(beats - 1e-9))


def draw_tile(
    console: tcod.console.Console, index: int, tile: Tile, aiming: bool = False, pointed_at: bool = False
) -> None:
    """Draw one tile: its key, its sign and its name, and how far it has come back."""
    x, y = tile_place(index)
    coming_back = tile.left > 0 and tile.takes > 0
    done = 1 - tile.left / tile.takes if coming_back else 1.0
    for cell in range(TILE_WIDTH):
        if tile.empty:
            back = TILE_EMPTY
        elif aiming:
            back = TILE_AIMING
        elif coming_back:
            back = TILE_COMING_BACK if (cell + 0.5) / TILE_WIDTH <= done else TILE_WAITING
        elif pointed_at:
            back = TILE_POINTED_AT
        else:
            back = TILE_READY
        console.print(x + cell, y, " ", bg=back)

    def put(cell: int, text: str, colour: tuple[int, int, int]) -> None:
        # Letters keep the background of their cell, so the orange fill runs on under them.
        for step, letter in enumerate(text):
            back = tuple(int(part) for part in console.rgb["bg"][x + cell + step, y][:3])
            console.print(x + cell + step, y, letter, fg=colour, bg=back)

    put(1, tile.key, AIM_COLOUR if aiming else DIM if tile.empty else TITLE)
    if tile.empty:
        put(3, "·", DIM)
        return
    ready = not coming_back
    put(3, tile.sign, tile.colour if ready else tuple(part // 2 for part in tile.colour))
    left = beats_text(tile.left) if coming_back else ""
    room = TILE_WIDTH - 5 - (len(left) + 1 if left else 0)
    if tile.word:
        put(5, tile.word[:room], NOT_READY_WORD)
    else:
        put(5, tile.name[:room], AIM_COLOUR if aiming else TEXT if ready else NOT_READY_TEXT)
    if left:
        put(TILE_WIDTH - len(left), left, BEATS_COLOUR)


def draw_bar_with_words(
    console: tcod.console.Console,
    x: int,
    y: int,
    width: int,
    part: float,
    full: tuple[int, int, int],
    lost: tuple[int, int, int],
    word: str,
    amount: str,
) -> None:
    """A bar with its word on the left and its number on the right, in the bar itself."""
    part = min(max(part, 0.0), 1.0)
    filled = round(part * width)
    if part > 0:
        filled = max(1, filled)  # whoever has anything left shows at least one cell
    for cell in range(width):
        console.print(x + cell, y, " ", bg=full if cell < filled else lost)
    for start, text in ((1, word), (width - 1 - len(amount), amount)):
        for step, letter in enumerate(text):
            cell = start + step
            console.print(x + cell, y, letter, fg=BAR_TEXT, bg=full if cell < filled else lost)


def pulse(seconds: float) -> float:
    """0 to 1 and back, once a second: how light the warning of low life is now."""
    return 0.5 + 0.5 * float(np.cos(2 * np.pi * PULSES_PER_SECOND * seconds))


def mix(dark: tuple[int, int, int], light: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    return tuple(round(a + (b - a) * amount) for a, b in zip(dark, light))


def shade(console: tcod.console.Console, rect: Rect, keep: float = SHADE) -> None:
    """Darken the map behind loose words and clear its characters, so the words can be read on any ground."""
    part = console.rgb[rect.x : rect.x + rect.width, rect.y : rect.y + rect.height]
    part["bg"][..., :3] = np.round(part["bg"][..., :3] * keep)
    part["fg"][..., :3] = np.round(part["fg"][..., :3] * keep)
    part["ch"][...] = ord(" ")


def draw_loose_lines(
    console: tcod.console.Console,
    right: int,
    y: int,
    lines: list[tuple[str, tuple[int, int, int]]],
    left_aligned: bool = False,
) -> Rect:
    """Words loose over the map, in a block that ends one cell before ``right``. Returns where they stand.

    The lines end together on the right, or with ``left_aligned`` begin together on the left.
    """
    width = max(len(text) for text, _ in lines) + 2
    rect = Rect(right - width, y, width, len(lines))
    shade(console, rect)
    for row, (text, colour) in enumerate(lines):
        x = rect.x + 1 if left_aligned else right - 1 - len(text)
        console.print(x, y + row, text, fg=colour)
    return rect


def print_in_edge(console: tcod.console.Console, rect: Rect, text: str) -> None:
    """Words in the bottom edge of a panel, at its right: such as which keys help."""
    console.print(rect.x + rect.width - 2 - len(text), rect.y + rect.height - 1, text, fg=DIM, bg=BACKGROUND)
