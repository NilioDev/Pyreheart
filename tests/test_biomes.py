"""Tests for layer 4 of the world: the biomes."""

import hashlib

import numpy as np

from pyreheart.render.world_view import BIOME_LOOK, describe_terrain
from pyreheart.worldgen import generate_world, sea_ice_beyond
from pyreheart.worldgen.biomes import BIOME_NAMES, Biome, generate_biomes

SEEDS = range(1, 11)


def biome_of(
    temperature: float,
    rainfall: float,
    elevation: float = 0.1,
    flow: float = 0.0,
    lake: bool = False,
    beside_lake: bool = False,
) -> Biome:
    """Return the biome of one region of a small hand-made world."""
    shape = (5, 5)
    is_lake = np.zeros(shape, dtype=bool)
    is_lake[2, 2] = lake
    is_lake[2, 3] = beside_lake
    biomes = generate_biomes(
        1,
        np.full(shape, elevation, dtype=np.float32),
        np.full(shape, temperature, dtype=np.float32),
        np.full(shape, rainfall, dtype=np.float32),
        np.full(shape, flow, dtype=np.float32),
        is_lake,
        open_patches=False,
    )
    return Biome(int(biomes[2, 2]))


def test_temperature_and_rain_decide_the_biome():
    assert biome_of(-15, 400) == Biome.ICE_SHEET
    assert biome_of(-5, 600) == Biome.TUNDRA
    assert biome_of(-5, 200) == Biome.POLAR_BARRENS
    assert biome_of(0, 700) == Biome.TAIGA
    assert biome_of(0, 300) == Biome.COLD_STEPPE
    assert biome_of(10, 500) == Biome.GRASSLAND
    assert biome_of(10, 200) == Biome.STEPPE
    assert biome_of(10, 800) == Biome.FOREST
    assert biome_of(10, 1500) == Biome.DEEP_FOREST
    assert biome_of(22, 300) == Biome.DESERT
    assert biome_of(22, 550) == Biome.SCRUBLAND
    assert biome_of(22, 800) == Biome.SAVANNA
    assert biome_of(22, 1200) == Biome.JUNGLE


def test_the_same_rain_is_drier_where_it_is_warm():
    """400 mm keeps cool land green but leaves warm land a desert."""
    assert biome_of(8, 400) == Biome.GRASSLAND
    assert biome_of(24, 400) == Biome.DESERT


def test_height_gives_mountains_glaciers_and_alpine_meadows():
    assert biome_of(5, 600, elevation=0.7) == Biome.MOUNTAINS
    assert biome_of(-5, 600, elevation=0.7) == Biome.SNOW_PEAKS
    assert biome_of(-12, 400, elevation=0.4) == Biome.GLACIER
    # Cold hills in mild country are alpine; cold hills near the pole are tundra.
    assert biome_of(0, 600, elevation=0.5) == Biome.ALPINE_MEADOW
    assert biome_of(-8, 600, elevation=0.4) == Biome.TUNDRA


def test_water_gives_ice_lakes_and_wetlands():
    assert biome_of(10, 600, elevation=-0.3) == Biome.OCEAN
    assert biome_of(-12, 300, elevation=-0.3) == Biome.PACK_ICE
    assert biome_of(5, 600, lake=True) == Biome.LAKE
    assert biome_of(-5, 600, lake=True) == Biome.FROZEN_LAKE
    assert biome_of(10, 600, beside_lake=True) == Biome.MARSH
    assert biome_of(0, 600, beside_lake=True) == Biome.BOG
    assert biome_of(-5, 600, beside_lake=True) == Biome.FROZEN_BOG
    assert biome_of(22, 800, flow=40.0) == Biome.SWAMP
    # A large river does not soak the hills it runs through.
    assert biome_of(10, 800, elevation=0.4, flow=40.0) == Biome.FOREST


def test_every_biome_has_a_name_and_a_look():
    for biome in Biome:
        assert BIOME_NAMES[biome]
        if biome not in (Biome.OCEAN, Biome.LAKE):  # these two use the sea and lake look
            characters, text_colour, back_colour = BIOME_LOOK[biome]
            assert characters and len(text_colour) == 3 and len(back_colour) == 3


def test_every_world_has_sound_biomes():
    water = {Biome.OCEAN, Biome.PACK_ICE}
    lakes = {Biome.LAKE, Biome.FROZEN_LAKE}
    always_there = [
        Biome.ICE_SHEET, Biome.TUNDRA, Biome.TAIGA, Biome.GRASSLAND, Biome.FOREST,
        Biome.DESERT, Biome.SAVANNA, Biome.JUNGLE, Biome.MOUNTAINS,
    ]  # fmt: skip
    for seed in SEEDS:
        world = generate_world(seed)
        assert world.biome.shape == world.elevation.shape
        assert set(np.unique(world.biome[~world.land]).tolist()) <= {int(b) for b in water}
        assert set(np.unique(world.biome[world.lake]).tolist()) <= {int(b) for b in lakes}
        dry_land = world.land & ~world.lake
        on_land = set(np.unique(world.biome[dry_land]).tolist())
        assert not on_land & {int(b) for b in water | lakes}
        for biome in always_there:
            assert int(biome) in on_land, f"seed {seed} has no {BIOME_NAMES[biome]}"
        # The info panel can name every region.
        assert describe_terrain(world, world.width // 2, world.height // 2)


def test_the_jungle_is_a_region_of_its_own_and_not_a_fringe():
    """The jungle is about a tenth of the land, and no world has almost none."""
    jungle, land = 0, 0
    for seed in range(1, 11):
        world = generate_world(seed)
        dry_land = world.land & ~world.lake
        here = int((world.biome[dry_land] == int(Biome.JUNGLE)).sum())
        assert here >= 0.04 * dry_land.sum(), f"seed {seed} has hardly any jungle"
        jungle, land = jungle + here, land + int(dry_land.sum())
    assert 0.08 <= jungle / land <= 0.14


def test_new_biomes_lie_where_they_do_in_the_real_world():
    """Mangroves on warm coasts, maquis on west coasts between 37 and 49 degrees, heath in cool lands."""
    from pyreheart.worldgen.biomes import MAQUIS_DEGREES, MAQUIS_REACH, MANGROVE_WARMER_THAN
    from pyreheart.worldgen.climate import degrees_of_latitude
    from pyreheart.worldgen.grid import distance_from

    shares = {Biome.MANGROVE: 0, Biome.MAQUIS: 0, Biome.HEATH: 0}
    woods, land = 0, 0
    for seed in range(1, 11):
        world = generate_world(seed)
        to_sea = distance_from(~world.land)
        degrees = degrees_of_latitude(world.latitude)
        mangrove = world.biome == int(Biome.MANGROVE)
        assert (to_sea[mangrove] <= 1.0).all()
        assert (world.temperature[mangrove] >= MANGROVE_WARMER_THAN).all()
        maquis = world.biome == int(Biome.MAQUIS)
        assert (to_sea[maquis] <= MAQUIS_REACH).all()
        assert ((degrees[maquis] >= MAQUIS_DEGREES[0]) & (degrees[maquis] <= MAQUIS_DEGREES[1])).all()
        heath = world.biome == int(Biome.HEATH)
        assert (world.temperature[heath] < 17.0).all()  # never in the warm lands
        dry_land = world.land & ~world.lake
        for biome in shares:
            shares[biome] += int((world.biome[dry_land] == int(biome)).sum())
        forest = np.isin(world.biome, [int(Biome.FOREST), int(Biome.DEEP_FOREST), int(Biome.TAIGA)])
        woods += int(forest[dry_land].sum())
        land += int(dry_land.sum())
    # Each is a real part of the world, none takes over.
    assert 0.005 <= shares[Biome.MANGROVE] / land <= 0.03
    assert 0.01 <= shares[Biome.MAQUIS] / land <= 0.05
    assert 0.04 <= shares[Biome.HEATH] / land <= 0.10
    # The belt of forest is broken up by open land, but stays the largest landscape.
    assert 0.13 <= woods / land <= 0.23


def test_the_great_river_mostly_meets_the_sea_among_mangroves():
    mouths = 0
    for seed in range(1, 11):
        world = generate_world(seed)
        mouths += int((world.biome[world.delta] == int(Biome.MANGROVE)).any())
    assert mouths >= 7


def test_known_biomes_do_not_change_by_accident():
    """Seed 1 must keep giving exactly these biomes (see the note in test_worldgen)."""
    world = generate_world(1)
    code = hashlib.sha256(world.biome.tobytes()).hexdigest()[:16]
    assert code == "5ad34b22bb4d77b8"


def test_pack_ice_runs_on_beyond_the_map_without_a_seam():
    for seed in (1, 2, 3):
        world = generate_world(seed)
        xs = np.arange(world.width)[:, np.newaxis]
        ys = np.arange(world.height)[np.newaxis, :]
        frozen = sea_ice_beyond(world, xs, ys)
        # On the map the rule for the sea beyond gives exactly the pack ice
        # that is there, so the ice continues across the edge unbroken.
        sea = ~world.land
        assert np.array_equal(frozen[sea], world.biome[sea] == int(Biome.PACK_ICE))
        # Beyond the edge there is ice next to the pole and none at the warm end.
        beside = np.arange(-8, 0)[:, np.newaxis]
        pole_row, warm_row = (0, world.height - 1) if world.pole == "north" else (world.height - 1, 0)
        assert sea_ice_beyond(world, beside, np.array([[pole_row]])).all()
        assert not sea_ice_beyond(world, beside, np.array([[warm_row]])).any()
