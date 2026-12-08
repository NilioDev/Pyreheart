"""Fixed settings that the whole game shares.

Keeping these numbers in one place means there is a single spot to change them,
and every other file can simply import the names.
"""

from pathlib import Path

# The screen is a grid of character cells. 80 x 45 cells is a 16:9 shape and
# follows the classic 80 columns of DOS.
GRID_WIDTH = 80
GRID_HEIGHT = 45

# Every cell is one character of the font, exactly 8 x 8 pixels.
TILE_SIZE = 8

# The size of the whole screen in pixels at scale 1 (640 x 360).
BASE_PIXEL_WIDTH = GRID_WIDTH * TILE_SIZE
BASE_PIXEL_HEIGHT = GRID_HEIGHT * TILE_SIZE

# The window opens at this whole-number scale (2 gives 1280 x 720).
DEFAULT_WINDOW_SCALE = 2

WINDOW_TITLE = "Pyreheart"

# Where the font lives. The path is worked out from the location of this file,
# so the game finds its font no matter which folder it is started from.
ASSETS_DIR = Path(__file__).resolve().parent.parent / "assets"
FONT_PATH = ASSETS_DIR / "fonts" / "PxPlus_IBM_CGA.ttf"
