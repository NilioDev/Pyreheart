"""Makes the preview pictures of generated worlds for docs/screenshots/.

Run from the repository root:  python tools/world_previews.py

It writes these pictures:
- Overviews: whole worlds for several seeds, in two map shapes.
- Layouts: one world in the game screen, inside two sketches of the future
  interface.
- Sizes: one seed in several world sizes, both as whole worlds side by side
  and as they sit in the game screen.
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
SIZE_CANDIDATES = [(48, 96), (64, 64), (64, 88), (80, 80)]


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
    for layout in ("bottom", "sidebar"):
        screens = []
        for width, height in SHAPES:
            world = generate_world(SCREEN_SEED, width, height)
            console = new_screen()
            draw_mockup(console, world, width // 2, height // 2, layout)
            screens.append(console_to_pixels(console))
        rows.append(np.concatenate(screens, axis=1))
    return np.concatenate(rows, axis=0)


def sizes_whole() -> np.ndarray:
    """Draw one seed in every candidate size, side by side at the same scale."""
    gap = 2
    tallest = max(height for _, height in SIZE_CANDIDATES)
    total_width = gap + sum(width + gap for width, _ in SIZE_CANDIDATES)
    console = tcod.console.Console(total_width, tallest + 6, order="F")
    console.clear(bg=BACKGROUND)
    x = gap
    for width, height in SIZE_CANDIDATES:
        world = generate_world(SCREEN_SEED, width, height)
        draw_world(console, world, 0, 0, x, 1, width, height)
        land_regions = int(world.land.sum())
        console.print(x, tallest + 2, f"{width} x {height}", fg=TEXT)
        console.print(x, tallest + 3, f"{width * height} regions", fg=DIM)
        console.print(x, tallest + 4, f"{land_regions} of them land", fg=DIM)
        x += width + gap
    return console_to_pixels(console)


def sizes_in_game_screen() -> np.ndarray:
    """Draw the candidate sizes in the game screen with the bar at the bottom."""
    screens = []
    for width, height in SIZE_CANDIDATES:
        world = generate_world(SCREEN_SEED, width, height)
        console = new_screen()
        draw_mockup(console, world, width // 2, height // 2, "bottom")
        screens.append(console_to_pixels(console))
    top = np.concatenate(screens[:2], axis=1)
    bottom = np.concatenate(screens[2:], axis=1)
    return np.concatenate([top, bottom], axis=0)


def main() -> None:
    for width, height in SHAPES:
        save(overview((width, height)), f"worlds-{width}x{height}.png")
    save(game_screens(), "world-in-game-screen.png")
    save(sizes_whole(), "world-sizes-whole.png")
    save(sizes_in_game_screen(), "world-sizes-in-game-screen.png")


if __name__ == "__main__":
    main()
