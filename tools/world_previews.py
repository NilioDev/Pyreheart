"""Makes the preview pictures of generated worlds for docs/screenshots/.

Run from the repository root:  python tools/world_previews.py

It writes these pictures:
- Overview: whole worlds for several seeds.
- Layouts: one world in the game screen, inside two sketches of the future
  interface.
- Sizes: one seed in several world sizes, both as whole worlds side by side
  and as they sit in the game screen.
- Climate: height, temperature and rainfall of the same worlds side by side,
  as whole worlds and in the game screen.
"""

from pathlib import Path

import numpy as np
import tcod.console
from PIL import Image

from pyreheart.render.screenshot import console_to_pixels
from pyreheart.render.world_view import VIEWS, draw_world
from pyreheart.ui.mockup import BACKGROUND, DIM, TEXT, draw_mockup, new_screen
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.climate import east_wind_share
from pyreheart.worldgen.grid import area_sizes
from pyreheart.worldgen.generator import DEFAULT_HEIGHT, DEFAULT_WIDTH

OUTPUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
OVERVIEW_SEEDS = [1, 2, 3, 4, 5, 6]
SCREEN_SEED = 4
SIZE_CANDIDATES = [(48, 96), (64, 64), (64, 88), (80, 80)]
CLIMATE_SEEDS = [2, 4, 5]
WIND = (150, 200, 235)


def save(pixels: np.ndarray, name: str, scale: int = 2) -> None:
    """Save pixels as a PNG, enlarged by a whole number so it stays sharp."""
    pixels = pixels.repeat(scale, axis=0).repeat(scale, axis=1)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(pixels, mode="RGB").save(OUTPUT / name)
    print(f"Saved {OUTPUT / name}")


def overview(columns: int = 3) -> np.ndarray:
    """Draw whole worlds in a grid, one per seed, with a caption each."""
    width, height = DEFAULT_WIDTH, DEFAULT_HEIGHT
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
        rivers = round(100 * float(world.river.sum()) / float(world.land.sum()))
        console.print(
            x, y + height + 2, f"land {land}%  rivers on {rivers}% of it  pole: {world.pole}", fg=DIM
        )
    return console_to_pixels(console)


def game_screens() -> np.ndarray:
    """Draw one world in the game screen, in both interface sketches."""
    world = generate_world(SCREEN_SEED)
    screens = []
    for layout in ("bottom", "sidebar"):
        console = new_screen()
        draw_mockup(console, world, world.width // 2, world.height // 2, layout)
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=1)


def water_in_game_screen() -> np.ndarray:
    """Draw two parts of one world in the game screen: a lake and a large river."""
    world = generate_world(SCREEN_SEED)
    lake_sizes = area_sizes(world.lake)
    lake_x, lake_y = (int(v) for v in np.unravel_index(lake_sizes.argmax(), lake_sizes.shape))
    # The largest river in a different part of the world than that lake.
    rows = np.arange(world.height)[np.newaxis, :]
    elsewhere = world.river & (np.abs(rows - lake_y) >= 30)
    river_flow = np.where(elsewhere, world.flow, 0.0)
    river_x, river_y = (int(v) for v in np.unravel_index(river_flow.argmax(), river_flow.shape))
    screens = []
    for focus_x, focus_y in ((lake_x, lake_y), (river_x, river_y)):
        console = new_screen()
        draw_mockup(console, world, focus_x, focus_y, "bottom")
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=0)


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


def climate_overview() -> np.ndarray:
    """Draw height, temperature and rainfall side by side for a few seeds.

    Arrows beside the rainfall map show which way the wind blows there.
    """
    width, height = DEFAULT_WIDTH, DEFAULT_HEIGHT
    gap = 3
    cell_height = height + 4
    console = tcod.console.Console(
        gap + len(VIEWS) * (width + gap), 1 + len(CLIMATE_SEEDS) * cell_height, order="F"
    )
    console.clear(bg=BACKGROUND)
    for row, seed in enumerate(CLIMATE_SEEDS):
        world = generate_world(seed)
        y = 1 + row * cell_height
        for column, view in enumerate(VIEWS):
            x = gap + column * (width + gap)
            draw_world(console, world, 0, 0, x, y, width, height, view)
            console.print(x, y + height + 1, f"seed {seed}  {view}", fg=TEXT)
            if view == "rainfall":
                console.print(x, y + height + 2, f"pole: {world.pole}   arrows: wind", fg=DIM)
                east = east_wind_share(world.latitude[0, :])
                for world_y in range(1, height, 3):
                    arrow = "←" if east[world_y] > 0.6 else "→" if east[world_y] < 0.4 else "·"
                    console.print(x - 2, y + world_y, arrow, fg=WIND)
    return console_to_pixels(console)


def climate_in_game_screen() -> np.ndarray:
    """Draw one world in the game screen in each of the three views."""
    world = generate_world(SCREEN_SEED)
    screens = []
    for view in VIEWS:
        console = new_screen()
        draw_mockup(console, world, world.width // 2, world.height // 2, "bottom", view)
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=0)


def main() -> None:
    save(overview(), "worlds.png")
    save(game_screens(), "world-in-game-screen.png")
    save(sizes_whole(), "world-sizes-whole.png")
    save(sizes_in_game_screen(), "world-sizes-in-game-screen.png")
    save(climate_overview(), "climate.png")
    save(climate_in_game_screen(), "climate-in-game-screen.png")
    save(water_in_game_screen(), "water-in-game-screen.png")


if __name__ == "__main__":
    main()
