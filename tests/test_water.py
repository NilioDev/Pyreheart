"""Tests for layer 3 of the world: rivers and lakes."""

import hashlib

import numpy as np
import pytest

from pyreheart.render.world_view import RIVER_CHARACTERS, river_sides, terrain_cells
from pyreheart.worldgen import generate_world, water
from pyreheart.worldgen.grid import area_sizes
from pyreheart.worldgen.water import DIRECTIONS, NO_FLOW, generate_water

SEEDS = range(1, 11)
RAIN = 1000.0  # millimetres a year on the hand-made worlds


@pytest.fixture
def smooth_ground(monkeypatch):
    """Switch off the random bumps, so hand-made worlds behave exactly as drawn."""
    monkeypatch.setattr(water, "WANDER", 0.0)
    monkeypatch.setattr(water, "HOLLOWS", 0.0)


def water_for(elevation: np.ndarray):
    """Make the water of a hand-made world: cold, with the same rain everywhere."""
    elevation = elevation.astype(np.float32)
    temperature = np.zeros(elevation.shape, dtype=np.float32)
    rainfall = np.full(elevation.shape, RAIN, dtype=np.float32)
    return generate_water(1, elevation, temperature, rainfall)


def follow_to_the_sea(downstream: np.ndarray, is_sea: np.ndarray, x: int, y: int) -> int:
    """Follow the water from a region and return the number of steps to the sea."""
    steps = 0
    while not is_sea[x, y]:
        step_x, step_y = DIRECTIONS[downstream[x, y]]
        x, y = x + step_x, y + step_y
        steps += 1
        assert steps <= downstream.size, "the water runs in a circle"
    return steps


def slope_to_the_east(width: int = 24, height: int = 7) -> np.ndarray:
    """A world that slopes down from the west to a sea in the east."""
    elevation = np.empty((width, height))
    for x in range(width):
        elevation[x, :] = 0.6 - 0.02 * x if x < width - 2 else -0.1
    return elevation


def test_water_runs_downhill_to_the_sea(smooth_ground):
    elevation = slope_to_the_east()
    made = water_for(elevation)
    is_sea = elevation <= 0.0
    for x, y in zip(*np.nonzero(~is_sea)):
        assert made.downstream[x, y] == 1  # east, straight down the slope
        assert follow_to_the_sea(made.downstream, is_sea, x, y) == 22 - x
    assert (made.downstream[is_sea] == NO_FLOW).all()
    # Water gathers on the way down: more at the coast than at the top.
    assert made.flow[21, 3] > made.flow[10, 3] > made.flow[0, 3]


def test_a_valley_gathers_a_river(smooth_ground):
    elevation = slope_to_the_east()
    middle = elevation.shape[1] // 2
    for y in range(elevation.shape[1]):
        elevation[:22, y] += 0.05 * abs(y - middle)  # higher away from the middle row
    made = water_for(elevation)
    # The river runs along the bottom of the valley and nowhere else.
    assert made.river[8:22, middle].all()
    assert not made.river[:, :middle].any() and not made.river[:, middle + 1 :].any()
    # No water is lost: all the rain that runs off the land arrives in the sea,
    # and nearly all of it through the mouth of the river.
    runoff = (RAIN - water.DRYING_ALWAYS) / 1000.0
    arriving = float(made.flow[21, :].sum())  # the last regions before the sea
    assert arriving == pytest.approx(22 * elevation.shape[1] * runoff)
    assert made.flow[21, middle] > 0.9 * arriving


def test_a_bowl_holds_a_lake_and_drains_over_its_rim(smooth_ground):
    elevation = slope_to_the_east(height=9)
    elevation[8:11, 3:6] = 0.1  # a pit of three by three regions in the slope
    made = water_for(elevation)
    assert made.lake[8:11, 3:6].all() and made.lake.sum() == 9
    assert not (made.lake & made.river).any()
    # The water of the pit still finds its way to the sea.
    is_sea = elevation <= 0.0
    assert follow_to_the_sea(made.downstream, is_sea, 9, 4) > 0
    # Below the lake, the river carries the water of everything above it.
    assert made.flow[20, 4] > made.flow[9, 4]


def test_small_pits_do_not_become_lakes(smooth_ground):
    elevation = slope_to_the_east()
    elevation[9, 3] = 0.1  # a pit of a single region
    made = water_for(elevation)
    assert not made.lake.any()


def test_every_world_has_sound_water():
    for seed in SEEDS:
        world = generate_world(seed)
        is_sea = ~world.land
        # All water reaches the sea, without running in circles.
        for x, y in zip(*np.nonzero(world.land)):
            follow_to_the_sea(world.downstream, is_sea, x, y)
        # Rivers and lakes lie on land and never on top of each other.
        assert not (world.river & is_sea).any() and not (world.lake & is_sea).any()
        assert not (world.river & world.lake).any()
        # A river never gets smaller on its way down.
        for x, y in zip(*np.nonzero(world.river)):
            step_x, step_y = DIRECTIONS[world.downstream[x, y]]
            if world.land[x + step_x, y + step_y]:
                assert world.flow[x + step_x, y + step_y] >= world.flow[x, y]
        # A few lakes of a sensible size, and rivers worth drawing.
        lake_sizes = area_sizes(world.lake)[world.lake]
        assert lake_sizes.size > 0, f"seed {seed} has no lake"
        assert lake_sizes.min() >= water.MIN_LAKE_SIZE
        assert world.lake.sum() <= water.MOST_LAKES * water.MAX_LAKE_SIZE
        assert 0.03 * world.land.sum() < world.river.sum() < 0.12 * world.land.sum()


def test_rivers_are_drawn_as_unbroken_lines():
    for seed in SEEDS:
        world = generate_world(seed)
        sides = river_sides(world)
        characters, _, _ = terrain_cells(world)
        for x, y in zip(*np.nonzero(world.river)):
            assert chr(characters[x, y]) == RIVER_CHARACTERS[int(sides[x, y])]
            # The line leaves the region on the side the water flows to ...
            direction = int(world.downstream[x, y])
            assert sides[x, y] & (1 << direction)
            # ... and enters the next river region on the matching side.
            step_x, step_y = DIRECTIONS[direction]
            if world.river[x + step_x, y + step_y]:
                assert sides[x + step_x, y + step_y] & (1 << ((direction + 2) % 4))


def test_known_water_does_not_change_by_accident():
    """Seed 1 must keep giving exactly this water (see the note in test_worldgen)."""
    world = generate_world(1)
    flow = np.round(world.flow.astype(np.float64) * 10).astype(np.int32)
    parts = world.downstream.tobytes() + world.river.tobytes() + world.lake.tobytes()
    code = hashlib.sha256(parts + flow.tobytes()).hexdigest()[:16]
    assert code == "d67b06bbd780e592"
