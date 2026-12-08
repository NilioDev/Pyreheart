"""Loads the font and turns every character into an 8 x 8 pixel tile.

tcod draws the screen from a "tileset": a small picture for each character.
Our font file (a .ttf) stores outlines rather than pixels, so we draw each
character once at 8 pixels high and keep the result.

Why not use tcod's own font loader? It smooths and rescales the outlines, which
makes a pixel font blurry and slightly misshapen. We draw each character
ourselves in pure black and white, so every pixel is exactly as the font's
designer intended. This protects rule 2 of the ASCII rule in DESIGN.md:
glyphs are never scaled or distorted.
"""

from functools import lru_cache
from pathlib import Path

import numpy as np
import tcod.tileset
from fontTools.ttLib import TTFont
from PIL import Image, ImageDraw, ImageFont

from pyreheart import config


def font_codepoints(font_path: Path = config.FONT_PATH) -> list[int]:
    """Return the number (Unicode codepoint) of every character in the font."""
    with TTFont(font_path) as font:
        return sorted(font.getBestCmap())


def render_glyph(font: ImageFont.FreeTypeFont, codepoint: int) -> np.ndarray:
    """Draw one character and return it as an 8 x 8 grid of 0 (empty) or 255 (ink).

    A handful of accented capitals in this font (such as "À") are one pixel
    taller than the cell. Their top row is cut off; the game does not use them.
    """
    size = config.TILE_SIZE
    image = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(image)
    draw.fontmode = "1"  # "1" means 1-bit: pure on/off pixels, no smoothing.
    draw.text((0, 0), chr(codepoint), fill=255, font=font)
    return np.asarray(image, dtype=np.uint8)


@lru_cache(maxsize=None)
def load_tileset(font_path: Path = config.FONT_PATH) -> tcod.tileset.Tileset:
    """Build the tileset for the game font.

    ``lru_cache`` remembers the result, so the font is only processed the first
    time this function is called.
    """
    size = config.TILE_SIZE
    font = ImageFont.truetype(
        str(font_path), size, layout_engine=ImageFont.Layout.BASIC
    )
    tileset = tcod.tileset.Tileset(size, size)
    for codepoint in font_codepoints(font_path):
        # A tile has four values per pixel: red, green, blue and alpha (how
        # solid the pixel is). The colour is white; tcod tints it later. The
        # shape of the character goes into alpha.
        tile = np.full((size, size, 4), 255, dtype=np.uint8)
        tile[:, :, 3] = render_glyph(font, codepoint)
        tileset[codepoint] = tile
    return tileset
