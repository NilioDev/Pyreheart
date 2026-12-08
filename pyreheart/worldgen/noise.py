"""Random numbers and noise that are the same on every computer.

A normal random generator hands out numbers one after another, so the result
depends on the order in which you ask. Here we use a *hash* instead: a
function that scrambles its input into a number that looks random. The same
input always gives the same output, so "the random value of cell (12, 40) in
world 7" is always the same number, no matter when or where you ask.

"Noise" is smooth randomness: nearby points get similar values. It is what
makes coasts and hills look natural instead of like TV static.

Everything here only adds, subtracts, multiplies and divides. Those give the
exact same answer on every processor. We avoid functions like sine, whose
last digit can differ between computers; over a whole world such a tiny
difference could move a coastline.
"""

import zlib

import numpy as np

# Constants of the "SplitMix64" hash, a well-known and well-tested scrambler.
_GOLDEN = np.uint64(0x9E3779B97F4A7C15)
_MIX_1 = np.uint64(0xBF58476D1CE4E5B9)
_MIX_2 = np.uint64(0x94D049BB133111EB)

# The eight directions a noise "slope" can point in.
_DIAGONAL = 0.7071067811865476
_GRADIENTS = np.array(
    [
        (1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0),
        (_DIAGONAL, _DIAGONAL), (-_DIAGONAL, _DIAGONAL),
        (_DIAGONAL, -_DIAGONAL), (-_DIAGONAL, -_DIAGONAL),
    ]
)  # fmt: skip


def _mix(value: np.ndarray) -> np.ndarray:
    """Scramble 64-bit numbers. Overflow is intended: the numbers wrap around."""
    value = (value ^ (value >> np.uint64(30))) * _MIX_1
    value = (value ^ (value >> np.uint64(27))) * _MIX_2
    return value ^ (value >> np.uint64(31))


def hash_u64(seed: int, *coords) -> np.ndarray:
    """Scramble a seed and any number of whole-number coordinates into 64-bit numbers.

    The coordinates may be single numbers or arrays; the result has the shape
    of the arrays combined.
    """
    result = _mix(np.atleast_1d(np.asarray(seed % 2**64, dtype=np.uint64)) + _GOLDEN)
    for coord in coords:
        # Negative coordinates wrap around when seen as unsigned numbers. That
        # is fine: we only need different inputs to give different outputs.
        part = np.atleast_1d(np.asarray(coord, dtype=np.int64)).astype(np.uint64)
        result = _mix(result ^ _mix(part + _GOLDEN))
    return result


def hash01(seed: int, *coords) -> np.ndarray:
    """Like ``hash_u64`` but returns decimals from 0.0 up to (not including) 1.0."""
    # The top 53 bits fit exactly in a decimal number, so no rounding happens.
    return (hash_u64(seed, *coords) >> np.uint64(11)) * (1.0 / 2**53)


def derive_seed(seed: int, label: str, index: int = 0) -> int:
    """Make a new seed for one part of the generator, such as "coast".

    Every part gets its own seed, so changing how the mountains are made does
    not shift the random numbers of the coast.
    """
    label_number = zlib.crc32(label.encode("utf-8"))  # a fixed number per label
    return int(hash_u64(seed, label_number, index)[0])


def _fade(t: np.ndarray) -> np.ndarray:
    """Ease from 0 to 1 with a soft start and end (the classic noise curve)."""
    return t * t * t * (t * (t * 6.0 - 15.0) + 10.0)


def gradient_noise(x, y, seed: int) -> np.ndarray:
    """Smooth noise between about -1 and 1 for every (x, y) point.

    Picture a grid with a small slope pinned to every corner. The value at a
    point is a blend of the four slopes around it. The value is 0 exactly on
    the corners and changes smoothly in between. This is "Perlin noise".
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    x0 = np.floor(x)
    y0 = np.floor(y)
    fx = x - x0
    fy = y - y0
    ix = x0.astype(np.int64)
    iy = y0.astype(np.int64)

    def corner(cx, cy, dx, dy):
        # The top 3 bits of the hash pick one of the 8 slope directions.
        choice = (hash_u64(seed, cx, cy) >> np.uint64(61)).astype(np.intp)
        slope = _GRADIENTS[choice]
        return slope[..., 0] * dx + slope[..., 1] * dy

    top_left = corner(ix, iy, fx, fy)
    top_right = corner(ix + 1, iy, fx - 1.0, fy)
    bottom_left = corner(ix, iy + 1, fx, fy - 1.0)
    bottom_right = corner(ix + 1, iy + 1, fx - 1.0, fy - 1.0)

    u = _fade(fx)
    v = _fade(fy)
    top = top_left + (top_right - top_left) * u
    bottom = bottom_left + (bottom_right - bottom_left) * u
    result = (top + (bottom - top) * v) * 1.4142135623730951
    # Give the answer the same shape as the question (a single point stays single).
    return result.reshape(np.broadcast_shapes(x.shape, y.shape))


def fractal_noise(x, y, seed: int, octaves: int = 4) -> np.ndarray:
    """Noise with detail: big shapes plus ever smaller, weaker wiggles on top.

    Each "octave" is the same noise at twice the detail and half the strength.
    The result stays between about -1 and 1.
    """
    x = np.asarray(x, dtype=np.float64)
    y = np.asarray(y, dtype=np.float64)
    total = 0.0
    strength = 1.0
    strength_sum = 0.0
    detail = 1.0
    for octave in range(octaves):
        total = total + gradient_noise(x * detail, y * detail, seed + octave) * strength
        strength_sum += strength
        strength *= 0.5
        detail *= 2.0
    return total / strength_sum


def smoothstep(low: float, high: float, value) -> np.ndarray:
    """0 below ``low``, 1 above ``high``, and a smooth ramp in between."""
    t = np.clip((np.asarray(value, dtype=np.float64) - low) / (high - low), 0.0, 1.0)
    return t * t * (3.0 - 2.0 * t)
