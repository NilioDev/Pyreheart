"""Makes the placeholder app icon: the "@" from the game font, enlarged.

Run from the repository root:  python tools/make_icon.py
The result is saved as packaging/pyreheart.png (256 x 256 pixels).
"""

from pathlib import Path

import numpy as np
from PIL import Image

from pyreheart.render.tileset import load_tileset

BACKGROUND = (10, 10, 16)
INK = (255, 150, 60)
SCALE = 32  # 8 pixels x 32 = 256 pixels

shape = load_tileset()[ord("@")][:, :, 3] > 0
pixels = np.where(shape[:, :, None], INK, BACKGROUND).astype(np.uint8)
pixels = pixels.repeat(SCALE, axis=0).repeat(SCALE, axis=1)
target = Path(__file__).resolve().parent.parent / "packaging" / "pyreheart.png"
Image.fromarray(pixels, mode="RGB").save(target)
print(f"Saved {target}")
