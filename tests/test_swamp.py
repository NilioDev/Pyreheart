"""Tests for the swamp: its seven kinds, its land of water and islands, and its new ground."""

import numpy as np
import pytest

from pyreheart.local import Ground, can_be_entered, generate_forest
from pyreheart.local.brief import _swamp_character, characters_of_world
from pyreheart.local.forest import CAMP_FROM_ARRIVAL, CAMP_SEATS, reachable_from
from pyreheart.local.landscape import SWAMP_CHARACTERS, TROPICAL_CHARACTERS, Character
from pyreheart.local.local_map import GROUND_NAMES, GROUND_RULES, WATER
from pyreheart.local.sight import OPAQUE
from pyreheart.local.trees import SWAMP_TREES, TreeKind
from pyreheart.render.local_view import LOOKS, SWAMP_WATER, TREE_LOOKS, looks_of
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome

# Besides its own trees, the swamp has the strangler fig of the jungle and the moriche palm.
TREES_OF_THE_SWAMP = SWAMP_TREES | {TreeKind.STRANGLER_FIG, TreeKind.MORICHE_PALM}
FIRM = (Ground.GRASS, Ground.UNDERGROWTH, Ground.FERNS, Ground.MOSS, Ground.HEATHER, Ground.PATH)
NEW_GROUND = (
    Ground.SUCKING_MUD, Ground.PAPYRUS, Ground.FLOATING_MAT, Ground.CYPRESS_KNEES, Ground.TRACKWAY,
    Ground.TERMITE_MOUND,
)  # fmt: skip


@pytest.fixture(scope="module")
def world():
    """Seed 10: a world with swamps of all seven kinds, the rare quaking bog too."""
    return generate_world(10)


@pytest.fixture(scope="module")
def swamps(world):
    """One local map of every kind of swamp."""
    found = characters_of_world(world)
    maps = {}
    for character in sorted(SWAMP_CHARACTERS):
        xs, ys = np.nonzero(found == character)
        assert len(xs), f"world 10 has no {Character(character).name}"
        maps[Character(character)] = generate_forest(world, int(xs[0]), int(ys[0]))
    return maps


def test_a_swamp_can_be_entered_and_has_seven_kinds(world, swamps):
    xs, ys = np.nonzero(world.biome == int(Biome.SWAMP))
    assert can_be_entered(world, int(xs[0]), int(ys[0]))
    assert len(SWAMP_CHARACTERS) == 7 and set(swamps) == {Character(c) for c in SWAMP_CHARACTERS}
    assert SWAMP_CHARACTERS <= TROPICAL_CHARACTERS
    for character, local in swamps.items():
        assert local.biome == Biome.SWAMP and local.character == character


def test_the_kind_follows_from_the_neighbours():
    j, s, g = Biome.JUNGLE, Biome.SWAMP, Biome.SAVANNA
    assert _swamp_character(True, [Biome.OCEAN, j, j], False) is Character.GHOST_FOREST
    assert _swamp_character(True, [Biome.LAKE, j], False) is Character.REED_SEA
    assert _swamp_character(False, [s] * 8, False) is Character.QUAKING_BOG
    assert _swamp_character(False, [s] * 5 + [j] * 3, False) is Character.PEAT_SWAMP
    assert _swamp_character(True, [j, j, s], True) is Character.PALM_SWAMP
    assert _swamp_character(True, [j, j, s], False) is Character.CYPRESS_SWAMP
    assert _swamp_character(True, [g, g, g, s], False) is Character.FLOOD_PLAIN
    assert _swamp_character(False, [Biome.DESERT, s], False) is Character.REED_SEA
    assert _swamp_character(False, [s, s], False) is Character.PEAT_SWAMP


def test_every_cell_of_every_swamp_can_be_reached(swamps):
    for character, local in swamps.items():
        reach = reachable_from(local.ground, local.arrival)
        assert not (local.walkable & ~reach).any(), f"a cut-off piece in the {character.name}"
        assert local.ground_at(*local.arrival) in FIRM


def test_a_swamp_is_mostly_water_with_islands(swamps):
    for character, local in swamps.items():
        on_water = [Ground.PAPYRUS, Ground.FLOATING_MAT, Ground.CYPRESS_KNEES, Ground.SUCKING_MUD]
        if character is Character.QUAKING_BOG:
            on_water.append(Ground.MOSS)  # the mat of bog moss floats on the water
        wet = np.isin(local.ground, list(WATER) + on_water)
        assert wet.mean() > 0.4, f"the {character.name} is too dry"
        # A quaking bog is a mat over the water, a flood plain a hand of water over grass.
        if character not in (Character.QUAKING_BOG, Character.FLOOD_PLAIN):
            assert (local.ground == Ground.DEEP_WATER).any()


def test_every_swamp_has_its_camp_and_its_ruin_on_firm_ground(swamps):
    for character, local in swamps.items():
        x, y = local.camp
        assert local.ground_at(x, y) is Ground.CAMPFIRE
        assert CAMP_FROM_ARRIVAL[0] - 1 <= np.hypot(x - local.arrival[0], y - local.arrival[1])
        around = local.ground[x - 3 : x + 4, y - 3 : y + 4]
        assert (around == Ground.LOG).sum() == len(CAMP_SEATS)
        assert np.isin(around, [Ground.GRASS, Ground.CAMPFIRE, Ground.LOG, Ground.PATH]).all(), character.name
        assert local.canopy[x - 2 : x + 3, y - 2 : y + 3].max() == -1
        rx, ry, width, height = local.ruin
        assert not np.isin(local.ground[rx : rx + width, ry : ry + height], list(WATER)).any(), character.name
        assert (local.ground[rx : rx + width, ry : ry + height] == Ground.WALL).any()


def test_an_old_trackway_leads_from_the_arrival_to_the_camp(swamps):
    for character, local in swamps.items():
        planks = np.isin(local.ground, [Ground.TRACKWAY, Ground.PATH])
        x, y = local.camp
        assert planks[x - 3 : x + 4, y - 1 : y + 4].any(), character.name
        # Without the trackway and the trail the camp is harder to reach, or cannot be reached at all.
        assert (local.ground == Ground.TRACKWAY).any()


def test_each_kind_has_its_own_trees_and_ground(swamps):
    for local in swamps.values():
        assert all(tree.kind in TREES_OF_THE_SWAMP for tree in local.trees)
        trunks = {(int(x), int(y)) for x, y in zip(*np.nonzero(local.ground == Ground.TRUNK))}
        assert trunks == {(tree.x, tree.y) for tree in local.trees}
    kinds = {character: {tree.kind for tree in local.trees} for character, local in swamps.items()}
    assert TreeKind.BALD_CYPRESS in kinds[Character.CYPRESS_SWAMP]
    assert TreeKind.RAMIN in kinds[Character.PEAT_SWAMP]
    assert TreeKind.MORICHE_PALM in kinds[Character.PALM_SWAMP]
    assert (swamps[Character.CYPRESS_SWAMP].ground == Ground.CYPRESS_KNEES).any()
    assert (swamps[Character.REED_SEA].ground == Ground.PAPYRUS).mean() > 0.2
    assert (swamps[Character.REED_SEA].ground == Ground.FLOATING_MAT).any()
    assert (swamps[Character.GHOST_FOREST].ground == Ground.DEAD_TREE).mean() > 0.01
    assert (swamps[Character.QUAKING_BOG].ground == Ground.MOSS).mean() > 0.2
    assert (swamps[Character.PEAT_SWAMP].ground == Ground.SUCKING_MUD).any()


def test_the_new_ground_has_its_rules():
    rules = {ground: GROUND_RULES[ground] for ground in NEW_GROUND}
    assert rules[Ground.SUCKING_MUD].step == 3.0 and rules[Ground.SUCKING_MUD].walk
    assert rules[Ground.PAPYRUS].step == 2.0 and not rules[Ground.PAPYRUS].sight and not rules[Ground.PAPYRUS].shot
    assert Ground.PAPYRUS in OPAQUE
    assert rules[Ground.FLOATING_MAT].step == 2.0 and rules[Ground.CYPRESS_KNEES].step == 2.0
    assert rules[Ground.TRACKWAY].step == 1.0
    assert not rules[Ground.TERMITE_MOUND].walk and Ground.TERMITE_MOUND in OPAQUE
    for ground in NEW_GROUND:
        assert ground in LOOKS and ground in GROUND_NAMES


def test_every_kind_of_swamp_has_its_own_water(swamps):
    for character, local in swamps.items():
        looks = looks_of(local)
        assert looks[Ground.DEEP_WATER] is SWAMP_WATER[character][Ground.DEEP_WATER]
    for kind in TREES_OF_THE_SWAMP:
        assert kind in TREE_LOOKS


def test_the_same_swamp_is_always_the_same(world):
    xs, ys = np.nonzero(world.biome == int(Biome.SWAMP))
    first, second = generate_forest(world, int(xs[3]), int(ys[3])), generate_forest(world, int(xs[3]), int(ys[3]))
    assert np.array_equal(first.ground, second.ground) and first.trees == second.trees
