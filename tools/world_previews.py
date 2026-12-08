"""Makes the preview pictures of generated worlds for docs/screenshots/.

Run from the repository root:  python tools/world_previews.py

It writes two kinds of pictures:
- An overview: whole worlds for several seeds, in both map shapes.
- Game screens: one world as it sits in the screen, inside the outlines of
  the future interface, for both map shapes and both layouts.
"""

from pathlib import Path

import numpy as np
import tcod.console
from PIL import Image

from pyreheart.render.screenshot import console_to_pixels
from pyreheart.render.world_view import draw_world
from pyreheart.ui.mockup import BACKGROUND, DIM, TEXT, draw_mockup, new_screen
from pyreheart.worldgen import generate_world

OUTPUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
SHAPES = [(64, 64), (48, 96)]
OVERVIEW_SEEDS = [1, 2, 3, 4, 5, 6]
SCREEN_SEED = 4


def save(pixels: np.ndarray, name: str, scale: int = 2) -> None:
    """Save pixels as a PNG, enlarged by a whole number so it stays sharp."""
    pixels = pixels.repeat(scale, axis=0).repeat(scale, axis=1)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(pixels, mode="RGB").save(OUTPUT / name)
    print(f"Saved {OUTPUT / name}")


def overview(shape: tuple[int, int], columns: int = 3) -> np.ndarray:
    """Draw whole worlds in a grid, one per seed, with a caption each."""
    width, height = shape
    gap = 2
    cell_height = height + 4  # the world plus two caption lines and spacing
    rows = -(-len(OVERVIEW_SEEDS) // columns)  # divide, rounding up
    console = tcod.console.Console(
        gap + columns * (width + gap), 1 + rows * cell_height, order="F"
    )
    console.clear(bg=BACKGROUND)
    for index, seed in enumerate(OVERVIEW_SEEDS):
        world = generate_world(seed, width, height)
        x = gap + (index % columns) * (width + gap)
        y = 1 + (index // columns) * cell_height
        draw_world(console, world, 0, 0, x, y, width, height)
        land = round(100 * float(world.land.mean()))
        console.print(x, y + height + 1, f"seed {seed}  {width} x {height}", fg=TEXT)
        console.print(x, y + height + 2, f"land {land}%  pole: {world.pole}", fg=DIM)
    return console_to_pixels(console)


def game_screens() -> np.ndarray:
    """Draw the four game screens (2 shapes x 2 layouts) in one picture."""
    rows = []
    for layout in ("sidebar", "bottom"):
        screens = []
        for width, height in SHAPES:
            world = generate_world(SCREEN_SEED, width, height)
            console = new_screen()
            draw_mockup(console, world, width // 2, height // 2, layout)
            screens.append(console_to_pixels(console))
        rows.append(np.concatenate(screens, axis=1))
    return np.concatenate(rows, axis=0)


def main() -> None:
    for width, height in SHAPES:
        save(overview((width, height)), f"worlds-{width}x{height}.png")
    save(game_screens(), "world-in-game-screen.png")


if __name__ == "__main__":
    main()
