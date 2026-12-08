"""Tests for the world generator: the same seed gives the same, sound world."""

import hashlib

import numpy as np
import pytest

from pyreheart.worldgen import generate_world
from pyreheart.worldgen.elevation import LAND_SHARE, MIN_ISLAND_SIZE
from pyreheart.worldgen.generator import world_problems
from pyreheart.worldgen.grid import (
    area_sizes,
    connected_to_edge,
    distance_from,
    largest_area_size,
)
from pyreheart.worldgen.noise import derive_seed, gradient_noise, hash01, hash_u64
from pyreheart.worldgen.world import MOUNTAIN_LEVEL, POLAR_BAND

SHAPES = [(64, 88), (64, 64), (48, 96)]  # the chosen size first, then two others
SEEDS = range(1, 31)


def fingerprint(world) -> str:
    """A short code that changes when any height in the world changes."""
    rounded = np.round(world.elevation.astype(np.float64) * 1000).astype(np.int16)
    return hashlib.sha256(rounded.tobytes()).hexdigest()[:16]


def test_hash_gives_fixed_numbers():
    """The scrambler must give these exact numbers on every computer, forever."""
    assert int(hash_u64(1, 2, 3)[0]) == 9940220427493152746
    assert float(hash01(1, 2, 3)[0]) == 0.5388604291236432
    assert derive_seed(7, "coast") == 11546243436046255611


def test_noise_is_smooth_and_fixed():
    """Noise is 0 on grid corners, stays in range and gives fixed values."""
    assert float(gradient_noise(3.0, 8.0, 5)) == 0.0
    assert float(gradient_noise(1.25, 2.75, 5)) == 0.33617462876308146
    values = gradient_noise(np.linspace(0, 50, 5000), np.linspace(3, 77, 5000), 9)
    assert values.min() >= -1.0 and values.max() <= 1.0


def test_same_seed_gives_same_world():
    first = generate_world(42)
    second = generate_world(42)
    assert first.pole == second.pole
    assert np.array_equal(first.elevation, second.elevation)


def test_different_seeds_give_different_worlds():
    assert not np.array_equal(generate_world(1).elevation, generate_world(2).elevation)


def test_known_worlds_do_not_change_by_accident():
    """Seed 1 must keep giving exactly this world.

    If this fails after a change to the generator that was meant to change
    worlds, update the codes below. If it fails for any other reason, worlds
    are no longer the same everywhere, and that must be fixed.
    """
    assert fingerprint(generate_world(1)) == "6b8b33bb058cf4fa"  # the default size
    assert fingerprint(generate_world(1, 64, 64)) == "f5c905b9446c1576"
    assert fingerprint(generate_world(1, 48, 96)) == "063a076419515132"


@pytest.mark.parametrize("width,height", SHAPES)
def test_every_world_is_sound(width, height):
    """Many seeds: each world passes the generator's own checks and more."""
    poles = set()
    for seed in SEEDS:
        world = generate_world(seed, width, height)
        poles.add(world.pole)
        assert world.elevation.shape == (width, height)
        assert world.elevation.min() >= -1.0 and world.elevation.max() <= 1.0
        assert world_problems(world) == []

        land = world.land
        # Open sea on the west, east and warm side of the map.
        assert not land[0, :].any() and not land[-1, :].any()
        warm_row = -1 if world.pole == "north" else 0
        assert not land[:, warm_row].any()
        # No water closed in by land (lakes come with the rivers).
        assert np.array_equal(connected_to_edge(~land), ~land)
        # The polar region has enough land for a whole act.
        polar = world.latitude >= 1.0 - POLAR_BAND
        assert (land & polar).sum() >= 0.4 * polar.sum()
        # Every world has the same share of land to play in.
        assert abs(float(land.mean()) - LAND_SHARE) <= 0.015
        # No specks of land: the continent and every island are worth a visit.
        assert area_sizes(land)[land].min() >= MIN_ISLAND_SIZE
        # There are mountains, and they stand on land.
        assert (world.elevation >= MOUNTAIN_LEVEL).any()
    assert poles == {"north", "south"}  # both kinds of world occur


def test_default_world_size():
    world = generate_world(1)
    assert (world.width, world.height) == (64, 88)


def test_latitude_points_to_the_pole():
    world = generate_world(1)
    cold_row = 0 if world.pole == "north" else -1
    assert world.latitude[0, cold_row] > 0.95
    assert world.latitude[0, -1 - cold_row] < 0.05


def test_grid_helpers():
    """Distances and connected areas on a tiny hand-made grid."""
    mask = np.zeros((5, 5), dtype=bool)
    mask[2, 2] = True
    distance = distance_from(mask)
    assert distance[2, 2] == 0.0 and distance[2, 4] == 2.0 and distance[3, 3] == 1.4

    ring = np.ones((5, 5), dtype=bool)
    ring[1:4, 1:4] = False
    ring[2, 2] = True  # one cell cut off from the edge by the gap around it
    reached = connected_to_edge(ring)
    assert reached[0, 0] and not reached[2, 2]
    assert largest_area_size(ring) == 16
    sizes = area_sizes(ring)
    assert sizes[0, 0] == 16 and sizes[2, 2] == 1 and sizes[1, 1] == 0
