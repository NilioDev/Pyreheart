"""A temporary screen that shows the project base works.

It shows the font, a few colours and the size of the grid. It is not part of
the game and will be replaced by the world map.
"""

import tcod.console

from pyreheart import config
from pyreheart.render.tileset import font_codepoints

# Colours are (red, green, blue), each from 0 to 255.
BACKGROUND = (10, 10, 16)
FRAME = (90, 90, 110)
TITLE = (255, 150, 60)
TEXT = (200, 200, 210)
DIM = (120, 120, 140)

# Characters the world map plans to use, with a fitting colour for each.
SAMPLE_GLYPHS = [
    ("▲", (170, 170, 180), "mountain"),
    ("♣", (60, 160, 70), "forest"),
    ("♠", (40, 130, 60), "forest"),
    ("↑", (50, 120, 90), "pine"),
    ("τ", (130, 150, 70), "shrub"),
    ("≈", (70, 130, 220), "water"),
    ("@", (255, 255, 255), "you"),
]


def new_console() -> tcod.console.Console:
    """Create an empty console of the game's fixed grid size.

    ``order="F"`` lets us address cells as [x, y] (column first), which reads
    more naturally than [y, x].
    """
    return tcod.console.Console(config.GRID_WIDTH, config.GRID_HEIGHT, order="F")


def draw_test_screen(console: tcod.console.Console) -> None:
    """Fill the console with the test screen."""
    width, height = console.width, console.height
    console.clear(bg=BACKGROUND)
    console.draw_frame(0, 0, width, height, fg=FRAME, bg=BACKGROUND)

    console.print(width // 2, 2, "P Y R E H E A R T", fg=TITLE, alignment=tcod.constants.CENTER)
    console.print(width // 2, 4, "project base test screen", fg=DIM, alignment=tcod.constants.CENTER)

    info = (
        f"grid {config.GRID_WIDTH} x {config.GRID_HEIGHT} cells   "
        f"cell {config.TILE_SIZE} x {config.TILE_SIZE} pixels   "
        f"font PxPlus IBM CGA"
    )
    console.print(width // 2, 6, info, fg=TEXT, alignment=tcod.constants.CENTER)

    _draw_sample_glyphs(console, y=11)
    _draw_colour_bar(console, y=16)
    _draw_character_sheet(console, y=22)

    console.print(
        width // 2,
        height - 3,
        "F11 or Alt+Enter: fullscreen     Esc: quit",
        fg=DIM,
        alignment=tcod.constants.CENTER,
    )


def _draw_sample_glyphs(console: tcod.console.Console, y: int) -> None:
    """Show the characters planned for the world map, with their names below."""
    console.print(3, y - 2, "map characters", fg=DIM)
    x = 3
    for glyph, colour, name in SAMPLE_GLYPHS:
        console.print(x, y, glyph, fg=colour)
        console.print(x + 2, y, name, fg=DIM)
        x += len(name) + 4


def _draw_colour_bar(console: tcod.console.Console, y: int) -> None:
    """Show a smooth run of colours: night blue, to sunset orange, to daylight.

    Colour and light are free under the ASCII rule, so this is where the game
    will get most of its looks. Each cell gets its own background colour.
    """
    console.print(3, y - 2, "colour", fg=DIM)
    night, sunset, day = (20, 30, 80), (230, 120, 50), (240, 230, 190)
    first, last = 3, console.width - 4
    for x in range(first, last + 1):
        position = (x - first) / (last - first)  # 0.0 at the left, 1.0 at the right
        if position < 0.5:
            colour = _blend(night, sunset, position * 2)
        else:
            colour = _blend(sunset, day, (position - 0.5) * 2)
        console.print(x, y, " ", bg=colour)
        console.print(x, y + 1, "░▒▓█"[x % 4], fg=colour)


def _blend(a: tuple[int, int, int], b: tuple[int, int, int], amount: float) -> tuple[int, int, int]:
    """Mix two colours. ``amount`` 0 gives ``a``, 1 gives ``b``, 0.5 is halfway."""
    return tuple(round(a[i] + (b[i] - a[i]) * amount) for i in range(3))


def _draw_character_sheet(console: tcod.console.Console, y: int) -> None:
    """Show every character in the font, in rows."""
    codepoints = [c for c in font_codepoints() if c > 32]  # skip space and controls
    console.print(3, y - 2, f"all {len(font_codepoints())} characters in the font", fg=DIM)
    first, last = 3, console.width - 4
    x, row = first, y
    for codepoint in codepoints:
        console.print(x, row, chr(codepoint), fg=TEXT)
        x += 1
        if x > last:
            x, row = first, row + 1
