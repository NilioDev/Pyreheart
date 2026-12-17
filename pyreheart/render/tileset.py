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


# The font has the half blocks ▀ ▄ ▌ ▐ but not the quarter blocks. We make
# those ourselves out of the font's own halves, so they sit on exactly the same
# pixels: the top-left quarter is where ▀ and ▌ overlap, and so on. With them a
# line of half blocks can turn a corner (see the drops in local_view.py).
TOP, BOTTOM, LEFT, RIGHT = "▀", "▄", "▌", "▐"
QUARTER_BLOCKS = {
    "▘": ((TOP, LEFT),),
    "▝": ((TOP, RIGHT),),
    "▖": ((BOTTOM, LEFT),),
    "▗": ((BOTTOM, RIGHT),),
    "▚": ((TOP, LEFT), (BOTTOM, RIGHT)),
    "▞": ((TOP, RIGHT), (BOTTOM, LEFT)),
    "▛": ((TOP, LEFT), (TOP, RIGHT), (BOTTOM, LEFT)),
    "▜": ((TOP, LEFT), (TOP, RIGHT), (BOTTOM, RIGHT)),
    "▙": ((TOP, LEFT), (BOTTOM, LEFT), (BOTTOM, RIGHT)),
    "▟": ((TOP, RIGHT), (BOTTOM, LEFT), (BOTTOM, RIGHT)),
}


def quarter_blocks(font: ImageFont.FreeTypeFont) -> dict[int, np.ndarray]:
    """The quarter blocks, each an 8 x 8 grid of 0 or 255, made from the font's own half blocks."""
    half = {character: render_glyph(font, ord(character)) > 0 for character in (TOP, BOTTOM, LEFT, RIGHT)}
    blocks = {}
    for character, quarters in QUARTER_BLOCKS.items():
        ink = np.zeros((config.TILE_SIZE, config.TILE_SIZE), dtype=bool)
        for across, down in quarters:
            ink |= half[across] & half[down]
        blocks[ord(character)] = np.where(ink, 255, 0).astype(np.uint8)
    return blocks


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
    own = font_codepoints(font_path)
    for codepoint in own:
        # A tile has four values per pixel: red, green, blue and alpha (how
        # solid the pixel is). The colour is white; tcod tints it later. The
        # shape of the character goes into alpha.
        tile = np.full((size, size, 4), 255, dtype=np.uint8)
        tile[:, :, 3] = render_glyph(font, codepoint)
        tileset[codepoint] = tile
    for codepoint, ink in quarter_blocks(font).items():
        if codepoint not in own:  # the font's own, if it ever has them
            tile = np.full((size, size, 4), 255, dtype=np.uint8)
            tile[:, :, 3] = ink
            tileset[codepoint] = tile
    return tileset
