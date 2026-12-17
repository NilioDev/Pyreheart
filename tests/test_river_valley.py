"""A river lies in a wide, low valley: few drops along it, and the land darker towards the water."""

import numpy as np

from pyreheart.local.local_map import Ground, LocalMap
from pyreheart.local.water import VALLEY_DEPTH, VALLEY_REACH, _dig
from pyreheart.render.local_view import local_cells


def test_a_river_digs_a_wider_and_lower_valley_than_before():
    height = np.ones((40, 40), dtype=np.float32)
    water = np.zeros((40, 40), dtype=bool)
    water[:, 20] = True
    _dig(height, water, VALLEY_DEPTH["river"], VALLEY_REACH["river"])
    assert abs(height[5, 20] - (1.0 - VALLEY_DEPTH["river"])) < 1e-6
    assert height[5, 20 + VALLEY_REACH["river"]] < 1.0 <= height[5, 20 + VALLEY_REACH["river"] + 1]
    # The steepest step along the bank is gentle: less than a gorge.
    assert np.abs(np.diff(height[5])).max() < 0.03


def test_the_land_is_darker_towards_a_river():
    size = 30
    ground = np.full((size, size), Ground.GRASS, dtype=np.uint8)
    ground[:, 15] = Ground.SHALLOWS
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    local = LocalMap(
        0, 0, 7, 15, ground, np.full((size, size), 0.5, dtype=np.float32), (1, 1), (0, 0, 0, 0), [],
        np.full((size, size), -1, dtype=np.int16),
    )  # fmt: skip
    local.elevation = np.full((size, size), 0.5, dtype=np.float32)
    local.elevation[0, 0] = 0.51  # not quite flat: a map with land that has height
    local.current = np.zeros((size, size, 2), dtype=np.int8)
    local.current[:, 15] = (1, 0)
    look = local_cells(local)
    by_the_water, further, far = (look.ground[10, y].mean() for y in (16, 20, 28))
    assert by_the_water < further < far
    local.current[:] = 0  # still water (a pool, a lake): no valley
    still = local_cells(local)
    assert abs(still.ground[10, 16].mean() - still.ground[10, 28].mean()) < 3
