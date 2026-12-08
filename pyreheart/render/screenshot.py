"""Headless rendering: turn a console into a picture without opening a window.

"Headless" means running without a screen. Tests and bots use this to check
what the game would show, and to save screenshots as PNG files.
"""

from pathlib import Path

import numpy as np
import tcod.console
from PIL import Image

from pyreheart.render.tileset import load_tileset


def console_to_pixels(console: tcod.console.Console) -> np.ndarray:
    """Return the console as an array of pixels: (height, width, 3) with RGB values."""
    rgba = load_tileset().render(console)
    return np.ascontiguousarray(rgba[:, :, :3])


def save_screenshot(
    console: tcod.console.Console, path: str | Path, scale: int = 1
) -> Path:
    """Save the console as a PNG file and return the path of the file.

    ``scale`` enlarges the picture by a whole number (2 makes every pixel a
    2 x 2 block), exactly like the game window does, so it stays sharp.
    """
    if scale < 1:
        raise ValueError("scale must be a whole number of 1 or more")
    pixels = console_to_pixels(console)
    # np.repeat copies every pixel `scale` times, first down and then across.
    pixels = pixels.repeat(scale, axis=0).repeat(scale, axis=1)
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    Image.fromarray(pixels, mode="RGB").save(path)
    return path
