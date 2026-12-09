"""Tests for layer 5 of the world: the great jungle river and its delta."""

import hashlib

import numpy as np

from pyreheart.render.world_view import describe_terrain
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.delta import (
    DELTA_HEIGHT,
    JUNGLE_BIOMES,
    MIN_JUNGLE_REACH,
    generate_great_river,
)
from pyreheart.worldgen.water import DIRECTIONS, NO_FLOW

SEEDS = range(1, 13)


def follow_to_the_sea(world, x, y):
    """Follow the water from a region; return the regions passed, the sea last."""
    way = [(x, y)]
    while world.land[x, y]:
        step_x, step_y = DIRECTIONS[int(world.downstream[x, y])]
        x, y = x + step_x, y + step_y
        way.append((x, y))
        assert len(way) < world.width * world.height, "the water runs in a circle"
    return way


def great_river(world):
    """Return the river regions upstream of the delta, the mouth first."""
    delta_river = world.delta & world.river
    river = []
    # The river enters the delta from the one river region that flows into it.
    for x, y in zip(*np.nonzero(world.river & ~world.delta)):
        step_x, step_y = DIRECTIONS[int(world.downstream[x, y])]
        if delta_river[x + step_x, y + step_y]:
            river.append((int(x), int(y)))
    assert len(river) == 1, "exactly one river runs into the delta"
    while True:
        x, y = river[-1]
        upstream = [
            (x - step_x, y - step_y)
            for direction, (step_x, step_y) in enumerate(DIRECTIONS)
            if 0 <= x - step_x < world.width
            and 0 <= y - step_y < world.height
            and world.river[x - step_x, y - step_y]
            and int(world.downstream[x - step_x, y - step_y]) == direction
        ]
        if not upstream:
            return river
        river.append(max(upstream, key=lambda region: world.flow[region]))


def test_every_world_has_a_delta_of_swamp_at_the_sea():
    for seed in SEEDS:
        world = generate_world(seed)
        size = int(world.delta.sum())
        assert 6 <= size <= 12, f"seed {seed} has a delta of {size} regions"
        assert world.land[world.delta].all()
        assert (world.biome[world.delta] == int(Biome.SWAMP)).all()
        assert not (world.delta & world.lake).any()
        # The delta is low land: nobody has to climb in it.
        assert world.elevation[world.delta].max() < 0.2


def test_the_great_river_runs_through_the_jungle_and_the_delta_into_the_sea():
    for seed in SEEDS:
        world = generate_world(seed)
        river = great_river(world)
        assert len(river) >= 5, f"the great river of seed {seed} is only {len(river)} long"
        in_jungle = sum(int(world.biome[region]) in JUNGLE_BIOMES for region in river)
        assert in_jungle >= MIN_JUNGLE_REACH
        # From the mouth the water runs through the delta, as a river, into the sea.
        way = follow_to_the_sea(world, *river[0])
        assert all(world.delta[region] and world.river[region] for region in way[1:-1])
        assert len(way) >= 4


def test_all_water_still_reaches_the_sea():
    for seed in (1, 2, 3):
        world = generate_world(seed)
        assert (world.downstream[world.land] != NO_FLOW).all()
        for x, y in zip(*np.nonzero(world.land)):
            follow_to_the_sea(world, int(x), int(y))


def test_most_deltas_lie_on_the_south_coast():
    south = 0
    for seed in SEEDS:
        world = generate_world(seed)
        xs, ys = np.nonzero(world.delta & world.river)
        furthest = int(np.argmax(ys))
        way = follow_to_the_sea(world, int(xs[furthest]), int(ys[furthest]))
        south += way[-1][1] > way[-2][1]  # the last step into the sea goes south
    assert south >= len(SEEDS) * 2 // 3


def test_the_info_panel_names_the_delta():
    world = generate_world(1)
    names = {describe_terrain(world, int(x), int(y)) for x, y in zip(*np.nonzero(world.delta))}
    assert names == {"River delta", "River delta, river"}


def test_a_world_without_jungle_at_the_sea_is_left_alone():
    # A small island of grassland in the sea: no jungle, so no great river.
    elevation = np.full((9, 9), -0.5)
    elevation[3:6, 3:6] = 0.1
    biome = np.where(elevation > 0.0, int(Biome.GRASSLAND), int(Biome.OCEAN)).astype(np.int8)
    downstream = np.where(elevation > 0.0, 2, NO_FLOW).astype(np.int8)
    flow = np.where(elevation > 0.0, 5.0, 0.0).astype(np.float32)
    nothing = np.zeros(elevation.shape, dtype=bool)
    result = generate_great_river(elevation, biome, downstream, flow, nothing, nothing)
    assert not result.delta.any()
    assert (result.elevation == elevation).all() and (result.biome == biome).all()


def test_a_stream_through_the_jungle_becomes_the_great_river():
    # A strip of jungle whose water runs south into the sea. No river is
    # drawn yet; the layer picks the middle column, which carries the most.
    elevation = np.full((11, 16), -0.5)
    elevation[2:9, 1:9] = 0.1
    land = elevation > 0.0
    biome = np.where(land, int(Biome.JUNGLE), int(Biome.OCEAN)).astype(np.int8)
    downstream = np.where(land, 2, NO_FLOW).astype(np.int8)
    flow = np.zeros(elevation.shape, dtype=np.float32)
    flow[land] = 1.0
    flow[5, 1:9] = np.arange(1, 9) * 2.0  # the middle column gathers the water
    nothing = np.zeros(elevation.shape, dtype=bool)
    result = generate_great_river(elevation, biome, downstream, flow, nothing, nothing)
    assert result.river[5, 1:9].all(), "the stream is drawn as a river over its whole length"
    assert result.delta.sum() == 11  # the full shape: rows of 3, 5 and 3 regions
    assert (result.elevation[result.delta] == DELTA_HEIGHT).all()  # new land, raised from the sea
    assert result.river[5, 9:12].all() and not result.delta[5, 12]


def test_known_deltas_do_not_change_by_accident():
    """Seed 2 must keep giving exactly this delta and river (see the note in test_worldgen)."""
    world = generate_world(2)
    code = hashlib.sha256(world.delta.tobytes() + world.river.tobytes()).hexdigest()[:16]
    assert code == "476a7f0f74f88412"
