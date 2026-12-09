"""Tests for layer 5 of the world: mountains as a wall, and the passes through it."""

import hashlib

import numpy as np

from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.grid import can_step, walking_areas
from pyreheart.worldgen.passes import generate_passes, mountain_wall

SEEDS = range(1, 11)
GRASS, ROCK, SEA = int(Biome.GRASSLAND), int(Biome.MOUNTAINS), int(Biome.OCEAN)


def small_world(rows: list[str], low: str = ""):
    """Build a little world from a drawing: "." grass, "^" mountains, "~" sea.

    Mountains listed in ``low`` as "x,y" pairs are lower than the others.
    Returns the height and the biome of every region, indexed [x, y].
    """
    kinds = {".": GRASS, "^": ROCK, "~": SEA}
    biome = np.array([[kinds[character] for character in row] for row in rows]).T
    elevation = np.where(biome == ROCK, 0.8, np.where(biome == SEA, -0.5, 0.1))
    for pair in low.split():
        x, y = (int(number) for number in pair.split(","))
        elevation[x, y] = 0.56
    return elevation, biome


def test_a_diagonal_chain_of_mountains_is_a_wall():
    _, biome = small_world([
        "..^",
        ".^.",
        "^..",
    ])  # fmt: skip
    open_cells = ~mountain_wall(biome)
    assert not can_step(open_cells, 0, 1, 1, 1)  # squeezing between two mountains
    assert can_step(open_cells, 0, 0, 1, 0)
    assert walking_areas(open_cells).max() == 2  # the two sides do not connect


def test_land_closed_off_by_mountains_gets_a_pass_at_the_lowest_place():
    elevation, biome = small_world([
        "~~~~~~~~~",
        "~...^...~",
        "~...^...~",
        "~...^...~",
        "~...^...~",
        "~~~~~~~~~",
    ], low="4,3")  # fmt: skip
    passes = generate_passes(elevation, biome)
    assert np.argwhere(passes).tolist() == [[4, 3]]


def test_a_small_valley_stays_hidden():
    elevation, biome = small_world([
        "~~~~~~~~~",
        "~.....^^~",
        "~.....^.~",
        "~.....^^~",
        "~~~~~~~~~",
    ])  # fmt: skip
    assert not generate_passes(elevation, biome).any()


def test_a_long_range_gets_a_shortcut_but_a_short_one_does_not():
    # Walking around the long range takes more than twenty steps.
    long_range = ["." * 9] + ["....^...."] * 21 + ["." * 9]
    elevation, biome = small_world(long_range, low="4,11")
    passes = generate_passes(elevation, biome)
    assert np.argwhere(passes).tolist() == [[4, 11]]
    # Around the short range it is only a few steps: no pass is needed.
    short_range = ["." * 9] + ["....^...."] * 5 + ["." * 9]
    assert not generate_passes(*small_world(short_range, low="4,3")).any()


def test_passes_only_run_through_mountains_and_are_short():
    for seed in SEEDS:
        world = generate_world(seed)
        assert world.mountain_pass.any(), f"seed {seed} has no pass at all"
        assert mountain_wall(world.biome)[world.mountain_pass].all()
        # No pass is a long tunnel: passes stay a small part of the mountains.
        share = world.mountain_pass.sum() / mountain_wall(world.biome).sum()
        assert share < 0.15, f"seed {seed}: passes open up {share:.0%} of the mountains"


def test_known_passes_do_not_change_by_accident():
    """Seed 2 must keep giving exactly these passes (see the note in test_worldgen)."""
    world = generate_world(2)
    code = hashlib.sha256(world.mountain_pass.tobytes()).hexdigest()[:16]
    assert code == "54f5479cdaab0c62"
