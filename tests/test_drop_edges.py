"""The edges of drops run on as one line: quarter blocks at corners, and no gaps."""

from dataclasses import replace

import numpy as np

from pyreheart.local.height import LEVELS, drops
from pyreheart.local.landscape import Character, landscape_of
from pyreheart.local.local_map import Ground, LocalMap
from pyreheart.render.local_view import local_cells
from pyreheart.render.tileset import QUARTER_BLOCKS, font_codepoints, load_tileset


def ink(character):
    return load_tileset()[ord(character)][:, :, 3] > 0


def test_the_quarter_blocks_sit_on_the_pixels_of_the_fonts_own_half_blocks():
    known = font_codepoints()
    for character in QUARTER_BLOCKS:
        assert ord(character) not in known  # we make them because the font has none
    assert (ink("▘") == (ink("▀") & ink("▌"))).all()
    assert (ink("▟") == (ink("▄") | ink("▐"))).all()
    assert ink("▘").sum() * 4 == ink("█").sum()
    tile = load_tileset()[ord("▛")][:, :, 3]
    assert set(np.unique(tile)) <= {0, 255}


def test_a_short_gentle_stretch_between_two_pieces_of_a_drop_is_a_drop_too():
    high, low = 3.5 / LEVELS, 2.5 / LEVELS
    height = np.full((20, 20), low, dtype=np.float32)
    height[:, :10] = high  # a straight edge along y = 9, high in the north
    # The edge is gentle for two cells in the middle, and for the last four at the east end.
    for x in (9, 10, 16, 17, 18, 19):
        height[x, :10], height[x, 10:] = 3.02 / LEVELS, 2.98 / LEVELS
    landscape = replace(landscape_of(Character.PINE_RIDGE), drops_from=0.05)
    drop = drops(height, landscape)
    assert drop[2:9, 9].all() and drop[11:16, 9].all()
    assert drop[9:11, 9].all()  # the gap in the middle is closed
    assert not drop[17:, 9].any()  # the real end stays an end


def test_an_edge_that_steps_aslant_is_drawn_with_quarters_at_the_steps():
    size = 12
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    height = np.where(xs + ys < size, 3.5, 2.5).astype(np.float32) / LEVELS
    ground = np.full((size, size), Ground.UNDERGROWTH, dtype=np.uint8)
    # The cells of the high level next to a lower one, as the generator lays them.
    edge = (xs + ys == size - 1)
    ground[edge] = Ground.DROP
    local = LocalMap(
        0, 0, 7, 15, ground, height, (1, 1), (0, 0, 0, 0), [], np.full((size, size), -1, dtype=np.int16),
    )  # fmt: skip
    local.elevation = height
    look = local_cells(local)
    # A cell of the edge has lower land east and south: dark on both sides.
    assert chr(look.characters[5, 6]) == "▟"
    # The open cell inside the step, aslant above the low land, gets the quarter that closes the gap.
    assert chr(look.characters[5, 5]) == "▗"
