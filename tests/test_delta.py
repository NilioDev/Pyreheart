"""Tests for layer 5 of the world: the great jungle river and its delta."""

import hashlib

import numpy as np

from pyreheart.render.world_view import describe_terrain
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.delta import JUNGLE_BIOMES, MIN_JUNGLE_REACH, generate_great_river
from pyreheart.worldgen.water import DIRECTIONS, NO_FLOW

SEEDS = range(1, 13)
SOUTH = (0, 1)  # one step south, as a step in x and y


def delta_of(world) -> tuple[int, int]:
    """Return the one region that is the delta."""
    regions = np.argwhere(world.delta)
    assert len(regions) == 1, f"seed {world.seed} has {len(regions)} delta regions"
    return int(regions[0][0]), int(regions[0][1])


def great_river(world) -> list[tuple[int, int]]:
    """Return the regions of the great river, from the delta up to its spring."""
    river = [delta_of(world)]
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


def test_every_world_has_a_delta_where_a_jungle_river_meets_the_sea():
    for seed in SEEDS:
        world = generate_world(seed)
        x, y = delta_of(world)
        assert world.river[x, y], "the delta lies on a river"
        assert int(world.biome[x, y]) in JUNGLE_BIOMES, "the delta lies in the jungle"
        step_x, step_y = DIRECTIONS[int(world.downstream[x, y])]
        assert not world.land[x + step_x, y + step_y], "from the delta the water runs into the sea"


def test_the_great_river_is_a_real_river_through_the_jungle():
    south = 0
    for seed in SEEDS:
        world = generate_world(seed)
        x, y = delta_of(world)
        south += DIRECTIONS[int(world.downstream[x, y])] == SOUTH
        river = great_river(world)
        assert len(river) >= 5, f"the great river of seed {seed} is only {len(river)} long"
        in_jungle = sum(int(world.biome[region]) in JUNGLE_BIOMES for region in river)
        assert in_jungle >= MIN_JUNGLE_REACH
    # Nearly every great river runs south into the sea; a few coasts do not allow it.
    assert south >= len(SEEDS) * 3 // 4


def test_the_delta_changes_nothing_else_on_the_map():
    world = generate_world(1)
    x, y = delta_of(world)
    # The delta is a river mouth like any other: no new land, no new biome.
    assert world.elevation[x, y] > 0.0
    assert int(world.biome[x, y]) in JUNGLE_BIOMES
    assert (world.downstream[world.land] != NO_FLOW).all()


def test_the_info_panel_names_the_delta():
    world = generate_world(1)
    assert describe_terrain(world, *delta_of(world)) == "River delta, river"


def island(biome, flows_to=2):
    """A square island of one biome whose water all runs one way (south by default)."""
    elevation = np.full((11, 12), -0.5)
    elevation[2:9, 2:9] = 0.1
    land = elevation > 0.0
    biomes = np.where(land, int(biome), int(Biome.OCEAN)).astype(np.int8)
    downstream = np.where(land, flows_to, NO_FLOW).astype(np.int8)
    flow = np.where(land, 1.0, 0.0).astype(np.float32)
    nothing = np.zeros(elevation.shape, dtype=bool)
    return elevation, biomes, downstream, flow, nothing, nothing.copy()


def test_a_world_without_jungle_at_the_sea_is_left_alone():
    layers = island(Biome.GRASSLAND)
    layers[3][5, 2:9] = np.arange(1, 8) * 2.0  # a stream, but through grassland
    result = generate_great_river(*layers)
    assert not result.delta.any() and not result.river.any()


def test_a_stream_through_the_jungle_becomes_the_great_river():
    layers = island(Biome.JUNGLE)
    layers[3][5, 2:9] = np.arange(1, 8) * 2.0  # the middle column gathers the water
    result = generate_great_river(*layers)
    assert np.argwhere(result.delta).tolist() == [[5, 8]]  # where that column meets the sea
    assert result.river[5, 2:9].all(), "the stream is drawn as a river over its whole length"
    assert result.river.sum() == 7


def test_a_south_coast_wins_from_more_water_elsewhere():
    elevation, biomes, downstream, flow, river, lake = island(Biome.JUNGLE)
    flow[5, 3:9] = np.arange(1, 7) * 2.0  # a stream that runs south into the sea
    downstream[2:9, 2] = 1  # the north row runs east
    flow[2:9, 2] = np.arange(1, 8) * 20.0  # ... and carries ten times as much
    result = generate_great_river(elevation, biomes, downstream, flow, river, lake)
    assert np.argwhere(result.delta).tolist() == [[5, 8]]


def test_a_real_river_wins_from_a_short_stream_on_the_south_coast():
    # A long island: a river of twelve regions runs east along it, and a
    # stream of three regions runs south. The great river must be a river.
    elevation = np.full((16, 9), -0.5)
    elevation[2:14, 2:6] = 0.1
    land = elevation > 0.0
    biomes = np.where(land, int(Biome.JUNGLE), int(Biome.OCEAN)).astype(np.int8)
    downstream = np.where(land, 2, NO_FLOW).astype(np.int8)
    flow = np.where(land, 1.0, 0.0).astype(np.float32)
    downstream[2:14, 2] = 1
    flow[2:14, 2] = np.arange(1, 13) * 2.0
    flow[7, 3:6] = (9.0, 10.0, 11.0)
    nothing = np.zeros(elevation.shape, dtype=bool)
    result = generate_great_river(elevation, biomes, downstream, flow, nothing, nothing.copy())
    assert np.argwhere(result.delta).tolist() == [[13, 2]]
    assert result.river[2:14, 2].all()


def test_without_a_south_coast_the_most_water_wins():
    layers = island(Biome.JUNGLE, flows_to=1)  # all water runs east
    layers[3][2:9, 3] = np.arange(1, 8) * 2.0
    layers[3][2:9, 6] = np.arange(1, 8) * 3.0
    result = generate_great_river(*layers)
    assert np.argwhere(result.delta).tolist() == [[8, 6]]


def test_known_deltas_do_not_change_by_accident():
    """Seed 2 must keep giving exactly this delta and river (see the note in test_worldgen)."""
    world = generate_world(2)
    code = hashlib.sha256(world.delta.tobytes() + world.river.tobytes()).hexdigest()[:16]
    assert code == "1fd230d29b42e3af"
