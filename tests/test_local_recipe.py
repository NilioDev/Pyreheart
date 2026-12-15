"""Tests for the recipe of a local map: the brief, the character, the height, rocks and drops."""

import numpy as np
import pytest

from pyreheart.local import Ground, generate_forest
from pyreheart.local.brief import brief_of, characters_of_world
from pyreheart.local.forest import reachable_from
from pyreheart.local.height import lay_height, open_the_way
from pyreheart.local.landscape import CHARACTER_NAMES, MANGROVE_CHARACTERS, SWAMP_CHARACTERS, Character, landscape_of
from pyreheart.local.local_map import GROUND_RULES, LOCAL_SIZE, SOLID, LocalMap
from pyreheart.local.sight import field_of_view, line_of_fire
from pyreheart.local.trees import TreeKind
from pyreheart.render.local_sun import Sun
from pyreheart.render.local_view import DROP_CHARACTERS, local_cells
from pyreheart.worldgen import generate_world


@pytest.fixture(scope="module")
def world():
    """Seed 6: a world with forests of every character, the rare ancient forest too."""
    return generate_world(6)


@pytest.fixture(scope="module")
def characters(world):
    return characters_of_world(world)


# The forests and the jungles. The swamp has a recipe of its own, with tests of its own (see test_swamp.py).
WOODS = [character for character in Character if character not in SWAMP_CHARACTERS | MANGROVE_CHARACTERS]


def region_of(characters, character, number=0):
    xs, ys = np.nonzero(characters == int(character))
    return int(xs[number]), int(ys[number])


def test_every_kind_of_ground_has_a_rule():
    assert set(GROUND_RULES) == set(Ground)
    assert Ground.BOULDER in SOLID and Ground.DROP in SOLID


def test_this_world_has_forests_of_every_character(characters):
    for character in WOODS:
        assert (characters == int(character)).sum() >= 5, f"too few {CHARACTER_NAMES[character]}"
    # The ordinary forest is common, the ancient forest is rare.
    assert (characters == Character.ANCIENT).sum() < (characters == Character.MIXED).sum()


def test_the_character_follows_from_the_world(world, characters):
    for character in WOODS:
        x, y = region_of(characters, character)
        brief = brief_of(world, x, y)
        assert brief.character is character
        if character is Character.ANCIENT:
            assert all(int(neighbour) in (15, 16) for neighbour in brief.neighbours)
        if character is Character.PINE_RIDGE:
            assert brief.elevation >= 0.30 or brief.above_around > 0.0


def test_a_map_remembers_its_character(world, characters):
    for character in (Character.PINE_RIDGE, Character.OPEN_WOOD):
        local = generate_forest(world, *region_of(characters, character))
        assert local.character == int(character)


def test_a_pine_ridge_grows_mostly_pines(world, characters):
    local = generate_forest(world, *region_of(characters, Character.PINE_RIDGE))
    needles = sum(tree.kind in (TreeKind.PINE, TreeKind.SPRUCE, TreeKind.TALL_SPRUCE) for tree in local.trees)
    assert needles > 0.6 * len(local.trees)


def test_an_open_wood_has_far_fewer_trees_than_an_ancient_forest(world, characters):
    open_wood = generate_forest(world, *region_of(characters, Character.OPEN_WOOD))
    ancient = generate_forest(world, *region_of(characters, Character.ANCIENT))
    assert len(open_wood.trees) * 2 < len(ancient.trees)
    assert (open_wood.canopy < 0).mean() > (ancient.canopy < 0).mean() + 0.2


def test_the_land_has_hills(world, characters):
    local = generate_forest(world, *region_of(characters, Character.MIXED))
    assert local.elevation.shape == (LOCAL_SIZE, LOCAL_SIZE)
    assert local.elevation.max() - local.elevation.min() > 0.3


def test_the_hills_run_on_over_the_border_of_a_region(world):
    landscape = landscape_of(Character.MIXED)
    west = lay_height(world, 20, 50, LOCAL_SIZE, landscape)
    east = lay_height(world, 21, 50, LOCAL_SIZE, landscape)
    step_over = np.abs(east[0, :] - west[-1, :]).mean()
    step_inside = np.abs(west[-1, :] - west[-2, :]).mean()
    assert step_over < 2.0 * step_inside


def test_the_same_region_always_has_the_same_hills(world, characters):
    place = region_of(characters, Character.PINE_RIDGE)
    first, second = generate_forest(world, *place), generate_forest(world, *place)
    assert np.array_equal(first.elevation, second.elevation)
    assert np.array_equal(first.ground, second.ground)


def test_a_pine_ridge_has_drops_and_rocks_and_a_wet_hollow_none(world, characters):
    ridge = generate_forest(world, *region_of(characters, Character.PINE_RIDGE))
    hollow = generate_forest(world, *region_of(characters, Character.WET_HOLLOW))
    assert (ridge.ground == Ground.DROP).sum() > 50
    assert (ridge.ground == Ground.BOULDER).sum() > 50
    assert (hollow.ground == Ground.DROP).sum() == 0
    assert (hollow.ground == Ground.BOULDER).sum() < (ridge.ground == Ground.BOULDER).sum()


def test_no_drop_is_shorter_than_the_shortest(world, characters):
    local = generate_forest(world, *region_of(characters, Character.PINE_RIDGE))
    drop = local.ground == Ground.DROP
    seen = np.zeros_like(drop)
    for start in np.argwhere(drop).tolist():
        if seen[tuple(start)]:
            continue
        piece, seen[tuple(start)] = [tuple(start)], True
        for x, y in piece:
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    spot = (x + dx, y + dy)
                    if local.inside(*spot) and drop[spot] and not seen[spot]:
                        seen[spot] = True
                        piece.append(spot)
        # The arrival clearing or a later layer may have taken a bite out of a drop; a stump stays short.
        assert len(piece) >= 2


@pytest.mark.parametrize("character", WOODS)
def test_every_open_cell_of_every_character_can_be_reached(world, characters, character):
    local = generate_forest(world, *region_of(characters, character, 3))
    reach = reachable_from(local.ground, local.arrival)
    assert not (local.walkable & ~reach).any()
    # Nothing stands in the arrival clearing, the ruin or the camp.
    floor = (Ground.GRASS, Ground.UNDERGROWTH, Ground.MOSS, Ground.FERNS, Ground.HEATHER, Ground.TALL_GRASS, Ground.PATH)
    assert local.ground_at(*local.arrival) in floor
    x, y, width, height = local.ruin
    assert not np.isin(local.ground[x : x + width, y : y + height], [Ground.DROP, Ground.BOULDER]).any()


def test_a_way_down_is_opened_where_a_drop_closes_off_ground():
    ground = np.full((20, 20), Ground.UNDERGROWTH, dtype=np.uint8)
    ground[5:15, 5] = ground[5:15, 14] = ground[5, 5:15] = ground[14, 5:15] = Ground.DROP
    open_the_way(ground, (1, 1))
    reach = reachable_from(ground, (1, 1))
    assert reach[10, 10]
    # Only a small gap is opened: most of the drop stands.
    assert (ground == Ground.DROP).sum() >= 34


def flat_map(ground=Ground.UNDERGROWTH, size=16):
    grid = np.full((size, size), ground, dtype=np.uint8)
    xs, ys = np.meshgrid(np.arange(size), np.arange(size), indexing="ij")
    return LocalMap(
        0, 0, 7, 15, grid, ((xs * 7 + ys * 3) % 10) / 10.0, (1, 1), (0, 0, 0, 0), [],
        np.full((size, size), -1, dtype=np.int16),
    )  # fmt: skip


def test_a_rock_gives_cover_but_does_not_hide():
    local = flat_map()
    local.ground[5, 5] = Ground.BOULDER
    assert line_of_fire(local, (2, 5), (8, 5)) is None
    assert field_of_view(local, 2, 5, 10)[8, 5]


def test_you_look_over_a_drop():
    local = flat_map()
    local.ground[5, :] = Ground.DROP
    assert field_of_view(local, 2, 5, 10)[9, 5]
    assert not local.can_stand(5, 5)


def test_a_slope_towards_the_sun_is_lighter_than_a_slope_away_from_it():
    local = flat_map()
    xs, ys = np.meshgrid(np.arange(16), np.arange(16), indexing="ij")
    # A ridge from north to south in the middle: the land rises to x = 8 and falls after it.
    local.elevation = (0.5 - np.abs(xs - 8) * 0.02).astype(np.float32)
    sun_in_the_west = Sun(away=(1.0, 0.0), length=2.0, strength=1.0, up=0.5, moon=0.0)
    look = local_cells(local, sun=sun_in_the_west)
    west_slope = look.ground[3:6, 4:12].mean()
    east_slope = look.ground[11:14, 4:12].mean()
    assert west_slope > east_slope * 1.2


def test_a_drop_is_a_dark_edge_with_shadow_below():
    local = flat_map()
    xs, ys = np.meshgrid(np.arange(16), np.arange(16), indexing="ij")
    # The land falls to the south; a drop runs along y = 6.
    local.elevation = (1.0 - ys * 0.03).astype(np.float32)
    local.ground[:, 6] = Ground.DROP
    look = local_cells(local)
    assert chr(look.characters[8, 6]) == DROP_CHARACTERS[(0, 1)]
    above, below = look.ground[8, 5].mean(), look.ground[8, 7].mean()
    assert below < above * 0.7



def test_no_one_steps_aslant_between_two_cells_of_a_drop():
    """Two cells of a drop that touch by a corner are one edge: no step and no route goes between them."""
    from pyreheart.local.local_map import walking_graph
    import tcod.path

    ground = np.full((6, 6), Ground.GRASS, dtype=np.uint8)
    ground[3, 2] = ground[2, 3] = Ground.DROP
    local = LocalMap(0, 0, 1, 0, ground, np.zeros((6, 6)), (0, 0), (0, 0, 0, 0), [], np.full((6, 6), -1))
    assert local.squeezes(2, 2, 3, 3) and local.squeezes(3, 3, 2, 2)
    assert not local.squeezes(2, 2, 3, 2) and not local.squeezes(1, 1, 2, 2)
    finder = tcod.path.Pathfinder(walking_graph(ground, np.ones((6, 6), dtype=np.int8)))
    finder.add_root((2, 2))
    way = [tuple(cell) for cell in finder.path_to((3, 3)).tolist()]
    assert len(way) > 2  # around, not straight through the corner
