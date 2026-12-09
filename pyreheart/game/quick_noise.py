"""Noise for things that move: the kind the world generator uses, made for speed.

The world generator scrambles every corner of its noise grid with a careful
hash (see worldgen/noise.py). That gives exactly the same world on every
computer, but it is slow, and the world only has to be made once.

The weather is worked out again and again while the clouds move. So here
the scrambling is done once, when the game starts: a table of 256 by 256
corners, each with its slope. A seed slides the table to another spot. The
pattern repeats after 256 corners, much further apart than anything on
screen at the same time.

The noise itself is the same as the generator's: smooth, between about -1
and 1, and 0 exactly on the corners.
"""

import numpy as np

from pyreheart.worldgen.noise import hash_u64

TABLE_SIZE = 256  # corners along each side of the table; a power of two
_WRAP = TABLE_SIZE - 1  # "& _WRAP" keeps a number between 0 and 255

_DIAGONAL = 0.7071067811865476
_SLOPES = np.array(
    [
        (1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0),
        (_DIAGONAL, _DIAGONAL), (-_DIAGONAL, _DIAGONAL),
        (_DIAGONAL, -_DIAGONAL), (-_DIAGONAL, -_DIAGONAL),
    ]
)  # fmt: skip


def _make_table() -> tuple[np.ndarray, np.ndarray]:
    """Give every corner of the table one of the eight slopes, scrambled once.

    The table gets one extra row and column, copies of the first ones. So
    the corner to the right of the last one is simply the next one, without
    having to wrap around.
    """
    corners = np.arange(TABLE_SIZE + 1) % TABLE_SIZE
    choice = hash_u64(20261209, corners[:, np.newaxis], corners[np.newaxis, :]) >> np.uint64(61)
    slopes = _SLOPES[choice.astype(np.intp)]
    return slopes[..., 0].ravel().copy(), slopes[..., 1].ravel().copy()


_SLOPE_X, _SLOPE_Y = _make_table()
_ROW = TABLE_SIZE + 1  # the table is stored as one long row; this is the step to the next column


def quick_noise(x, y, seed: int) -> np.ndarray:
    """Smooth noise between about -1 and 1 for every (x, y) point."""
    x, y = np.broadcast_arrays(np.asarray(x, dtype=np.float64), np.asarray(y, dtype=np.float64))
    corner_x = np.floor(x)
    corner_y = np.floor(y)
    in_x = x - corner_x  # how far the point lies past its corner, 0.0 to 1.0
    in_y = y - corner_y
    # The seed decides which spot of the table this noise reads.
    slide = int(hash_u64(seed)[0])
    left = (corner_x.astype(np.int64) + (slide & _WRAP)) & _WRAP
    top = (corner_y.astype(np.int64) + ((slide >> 8) & _WRAP)) & _WRAP
    spot = left * _ROW + top  # where the top left corner is in the table

    def corner(spot, across, down):
        return _SLOPE_X.take(spot) * across + _SLOPE_Y.take(spot) * down

    top_left = corner(spot, in_x, in_y)
    top_right = corner(spot + _ROW, in_x - 1.0, in_y)
    bottom_left = corner(spot + 1, in_x, in_y - 1.0)
    bottom_right = corner(spot + _ROW + 1, in_x - 1.0, in_y - 1.0)
    blend_x = in_x * in_x * in_x * (in_x * (in_x * 6.0 - 15.0) + 10.0)  # a soft start and end
    blend_y = in_y * in_y * in_y * (in_y * (in_y * 6.0 - 15.0) + 10.0)
    upper = top_left + (top_right - top_left) * blend_x
    lower = bottom_left + (bottom_right - bottom_left) * blend_x
    return (upper + (lower - upper) * blend_y) * 1.4142135623730951


def quick_fractal_noise(x, y, seed: int, octaves: int = 3) -> np.ndarray:
    """Noise with detail: big shapes plus ever smaller, weaker wiggles on top.

    Each "octave" is the same noise at twice the detail and half the
    strength. The result stays between about -1 and 1.
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    total = 0.0
    strength = 1.0
    strength_sum = 0.0
    detail = 1.0
    for octave in range(octaves):
        total = total + quick_noise(x * detail, y * detail, seed + octave) * strength
        strength_sum += strength
        strength *= 0.5
        detail *= 2.0
    return total / strength_sum
