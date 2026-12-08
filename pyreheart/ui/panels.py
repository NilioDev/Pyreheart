"""Small building blocks that every screen shares: rectangles and framed panels."""

from dataclasses import dataclass

import tcod.console

from pyreheart import config

# Colours are (red, green, blue), each from 0 to 255.
BACKGROUND = (10, 10, 16)
FRAME = (90, 90, 110)
TITLE = (200, 170, 110)
TEXT = (170, 170, 185)
DIM = (95, 95, 115)


@dataclass(frozen=True)
class Rect:
    """A rectangle on the screen, in cells."""

    x: int
    y: int
    width: int
    height: int

    @property
    def inner(self) -> "Rect":
        """The space inside the frame of this rectangle."""
        return Rect(self.x + 1, self.y + 1, self.width - 2, self.height - 2)

    def contains(self, x: int, y: int) -> bool:
        """True when the cell (x, y) lies inside this rectangle."""
        return self.x <= x < self.x + self.width and self.y <= y < self.y + self.height


def draw_panel(console: tcod.console.Console, rect: Rect, title: str) -> None:
    """Draw an empty frame with a title in its top edge."""
    console.draw_frame(rect.x, rect.y, rect.width, rect.height, fg=FRAME, bg=BACKGROUND)
    console.print(rect.x + 2, rect.y, f" {title} ", fg=TITLE, bg=BACKGROUND)


def new_console() -> tcod.console.Console:
    """Create an empty console of the game's fixed grid size.

    ``order="F"`` lets us address cells as [x, y] (column first), which reads
    more naturally than [y, x].
    """
    return tcod.console.Console(config.GRID_WIDTH, config.GRID_HEIGHT, order="F")
