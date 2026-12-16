"""Tests for the mangrove: its four kinds, its land between the tides, the stilt roots of the red mangrove."""

import numpy as np
import pytest

from pyreheart.local import Ground, can_be_entered, generate_forest
from pyreheart.local.brief import _mangrove_character, characters_of_world
from pyreheart.local.forest import reachable_from
from pyreheart.local.landscape import MANGROVE_CHARACTERS, TROPICAL_CHARACTERS, Character
from pyreheart.local.local_map import GROUND_NAMES, GROUND_RULES, SOLID
from pyreheart.local.mangrove import DEEP, HALF_TIDE, OLD_STILTS, RIDGE, STILTS, at_tide
from pyreheart.local.trees import MANGROVE_TREES, STILT_TREES, TreeKind
from pyreheart.render.local_view import LOOKS, MANGROVE_WATER, TREE_LOOKS, looks_of
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome

NEW_GROUND = (
    Ground.MUDFLAT, Ground.BREATHING_ROOTS, Ground.SHELL_RIDGE, Ground.SALT_CRUST, Ground.GLASSWORT,
    Ground.OYSTER_BAR, Ground.STILT_ROOTS,
)  # fmt: skip


@pytest.fixture(scope="module")
def world():
    """Seed 10: a world with mangroves of all four kinds."""
    return generate_world(10)


@pytest.fixture(scope="module")
def mangroves(world):
    """One local map of every kind of mangrove."""
    found = characters_of_world(world)
    maps = {}
    for character in sorted(MANGROVE_CHARACTERS):
        xs, ys = np.nonzero(found == character)
        assert len(xs), f"world 10 has no {Character(character).name}"
        maps[Character(character)] = generate_forest(world, int(xs[0]), int(ys[0]))
    return maps


def test_a_mangrove_can_be_entered_and_has_four_kinds(world, mangroves):
    xs, ys = np.nonzero(world.biome == int(Biome.MANGROVE))
    assert can_be_entered(world, int(xs[0]), int(ys[0]))
    assert len(MANGROVE_CHARACTERS) == 4 and set(mangroves) == {Character(c) for c in MANGROVE_CHARACTERS}
    assert not MANGROVE_CHARACTERS & TROPICAL_CHARACTERS  # no twilight under its low, open roof
    for character, local in mangroves.items():
        assert local.biome == Biome.MANGROVE and local.character == character


def test_the_kind_follows_from_the_river_and_the_neighbours():
    sea, mangrove, desert = Biome.OCEAN, Biome.MANGROVE, Biome.DESERT
    assert _mangrove_character(True, [sea, sea, mangrove]) is Character.RIVER_MOUTH
    assert _mangrove_character(False, [sea, sea, mangrove, desert]) is Character.SALT_FLATS
    assert _mangrove_character(False, [sea, sea, Biome.JUNGLE]) is Character.TIDAL_FRINGE
    assert _mangrove_character(False, [sea, sea, sea, mangrove]) is Character.TIDAL_FRINGE
    assert _mangrove_character(False, [sea, sea, mangrove, Biome.JUNGLE]) is Character.CREEK_MAZE


def test_the_map_is_its_dry_ground_with_the_water_of_half_tide(mangroves):
    for local in mangroves.values():
        assert local.tide_height is not None and local.dry_ground is not None
        assert (local.ground == at_tide(local.dry_ground, local.tide_height, HALF_TIDE)).all()
        water = np.isin(local.ground, [Ground.SHALLOWS, Ground.DEEP_WATER])
        assert 0.05 < water.mean() < 0.7, Character(local.character).name


def test_the_tide_only_moves_the_water():
    dry = np.array([[Ground.MUDFLAT, Ground.SHELL_RIDGE, Ground.TRUNK, Ground.OYSTER_BAR, Ground.STILT_ROOTS]])
    height = np.array([[0.3, 1.1, 0.2, 0.15, 0.2]], dtype=np.float32)
    low, half, high = at_tide(dry, height, 0.0), at_tide(dry, height, 0.5), at_tide(dry, height, 1.0)
    assert list(low[0]) == list(dry[0])  # at low tide all of it lies dry
    assert half[0, 0] == Ground.SHALLOWS and half[0, 3] == Ground.OYSTER_BAR  # the bar can still be waded
    assert high[0, 0] == Ground.DEEP_WATER and high[0, 3] == Ground.DEEP_WATER
    # The ridge stays dry; the trunk and its roots stay what they are, whatever the tide.
    for at in (low, half, high):
        assert at[0, 1] == Ground.SHELL_RIDGE and at[0, 2] == Ground.TRUNK and at[0, 4] == Ground.STILT_ROOTS
    assert DEEP == 0.6


def test_every_cell_one_can_stand_on_at_half_tide_can_be_reached(mangroves):
    for local in mangroves.values():
        stand = ~np.isin(local.ground, [int(kind) for kind in SOLID])
        reached = reachable_from(local.ground, local.arrival)
        assert (reached == stand).all(), Character(local.character).name


def test_the_arrival_and_the_camp_lie_on_ridges_the_tide_never_reaches(mangroves):
    for local in mangroves.values():
        assert local.tide_height[local.arrival] >= RIDGE
        x, y = local.camp
        assert (local.tide_height[x - 2 : x + 3, y - 2 : y + 3] >= RIDGE).all()


def test_a_red_mangrove_stands_on_a_cage_of_roots_that_blocks_but_lets_you_see(mangroves):
    rule = GROUND_RULES[Ground.STILT_ROOTS]
    assert not rule.walk and rule.sight and not rule.shot
    caged = 0
    for local in mangroves.values():
        for tree in local.trees:
            if tree.kind in STILT_TREES:
                roots = OLD_STILTS if tree.kind == TreeKind.OLD_RED_MANGROVE else STILTS
                here = [local.ground[tree.x + x, tree.y + y] == Ground.STILT_ROOTS for x, y, _ in roots]
                assert sum(here) >= len(roots) // 2
                caged += 1
    assert caged > 50


def test_the_trees_ground_and_water_of_the_mangrove_have_names_and_looks(mangroves):
    for kind in MANGROVE_TREES:
        assert kind in TREE_LOOKS
    for ground in NEW_GROUND:
        assert ground in GROUND_NAMES and ground in LOOKS
    kinds = {tree.kind for local in mangroves.values() for tree in local.trees}
    assert kinds == set(MANGROVE_TREES)
    for character, local in mangroves.items():
        looks = looks_of(local)
        assert looks[Ground.SHALLOWS] is MANGROVE_WATER[character][Ground.SHALLOWS]
    seen = {Ground(int(g)) for local in mangroves.values() for g in np.unique(local.ground)}
    assert set(NEW_GROUND) <= seen | {Ground.OYSTER_BAR}
