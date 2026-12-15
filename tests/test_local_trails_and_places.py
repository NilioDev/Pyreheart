"""Game trails and places with a story on a local map."""

import numpy as np
import pytest

from pyreheart.local import Ground
from pyreheart.local.brief import characters_of_world
from pyreheart.local.forest import generate_forest, reachable_from
from pyreheart.local.landscape import MANGROVE_CHARACTERS, SWAMP_CHARACTERS, Character
from pyreheart.local.local_map import GROUND_RULES, LOCAL_SIZE
from pyreheart.local.paths import trail_crossings
from pyreheart.local.places import _STAMPS, BONES, BONES_FROM_CAMP, ROOM, UNKNOWN
from pyreheart.render.local_view import LOOKS
from pyreheart.worldgen import generate_world


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


@pytest.fixture(scope="module")
def forests(world):
    characters = characters_of_world(world)
    found = {}
    for character in Character:
        if character in SWAMP_CHARACTERS | MANGROVE_CHARACTERS:
            continue  # the swamp has a recipe of its own (see test_swamp.py)
        xs, ys = np.nonzero(characters == int(character))
        found[character] = generate_forest(world, int(xs[0]), int(ys[0]))
    return found


def test_a_trail_walks_quicker_than_the_forest_floor():
    assert GROUND_RULES[Ground.PATH].step < GROUND_RULES[Ground.UNDERGROWTH].step


def test_every_forest_has_trails_that_can_be_walked_from_the_arrival(forests):
    for local in forests.values():
        trail = local.ground == Ground.PATH
        assert trail.sum() > 40
        reach = reachable_from(local.ground, local.arrival)
        assert reach[trail].all()
        # No tree stands on a trail.
        assert not any(trail[tree.x, tree.y] for tree in local.trees)


def test_every_place_can_be_walked_to(forests):
    for local in forests.values():
        reach = reachable_from(local.ground, local.arrival)
        for place in local.places:
            assert reach[place.door], place.kind


def test_both_sides_of_an_edge_agree_on_the_trail_over_it(world):
    characters = characters_of_world(world)
    xs, ys = np.nonzero(characters >= 0)
    agreed = 0
    for x, y in zip(xs[:300], ys[:300]):
        if x + 1 >= world.width or characters[x + 1, y] < 0:
            continue  # only where both sides are forest, with a map of their own
        mine = trail_crossings(world, int(x), int(y), LOCAL_SIZE)
        east = [cell for cell in mine if cell[0] == LOCAL_SIZE - 1]
        theirs = trail_crossings(world, int(x) + 1, int(y), LOCAL_SIZE)
        west = [cell for cell in theirs if cell[0] == 0]
        assert [cell[1] for cell in east] == [cell[1] for cell in west]
        agreed += len(east)
    assert agreed > 0


def test_bones_lie_near_every_camp_and_the_places_are_apart(forests):
    for local in forests.values():
        kinds = [place.kind for place in local.places]
        assert kinds.count(BONES) == 1
        bones = next(place for place in local.places if place.kind == BONES)
        far = np.hypot(bones.x - local.camp[0], bones.y - local.camp[1])
        assert BONES_FROM_CAMP[0] - 1 <= far <= BONES_FROM_CAMP[1] + 1
        assert all(place.builder == UNKNOWN for place in local.places)
        assert len(kinds) >= 2  # and at least one place with a story


def test_every_kind_of_place_can_be_laid_and_drawn():
    for kind, stamp in _STAMPS.items():
        ground = np.full((40, 40), Ground.UNDERGROWTH, dtype=np.uint8)
        place = stamp(ground, (20, 20), 7)
        assert place.kind == kind and kind in ROOM
        assert (ground != Ground.UNDERGROWTH).any()
        for found in np.unique(ground):
            assert Ground(int(found)) in LOOKS and Ground(int(found)) in GROUND_RULES


def test_a_place_has_a_mood_of_its_own_and_its_details(forests):
    import pyreheart.render.local_places as local_places
    from pyreheart.render.local_view import local_cells

    local = next(local for local in forests.values() if any(p.kind != BONES for p in local.places))
    place = next(p for p in local.places if p.kind != BONES)
    local_places.PLACE_MOOD = local_places.PLACE_DETAILS = False
    try:
        plain = local_cells(local).ground[place.door]
    finally:
        local_places.PLACE_MOOD = local_places.PLACE_DETAILS = True
    assert (local_cells(local).ground[place.door] != plain).any()


def test_the_world_map_hints_at_the_kind_of_forest(world):
    from pyreheart.render.world_view import FOREST_SIGNS, terrain_cells

    characters, _, _ = terrain_cells(world)
    kinds = characters_of_world(world)
    pine = kinds == 1
    assert pine.any()
    assert np.isin(characters[pine], [ord(sign) for sign in FOREST_SIGNS[1]] + [ord("∩")]).all()


def test_a_trail_under_the_crowns_shows_only_next_to_the_player(forests):
    import tcod.console

    from pyreheart.render.local_view import draw_local, local_cells

    for local in forests.values():
        look = local_cells(local)
        hidden = (local.ground == Ground.PATH) & (look.characters != look.bare_characters)
        under = np.argwhere(hidden & (local.canopy >= 0))
        if len(under):
            break
    x, y = (int(value) for value in under[len(under) // 2])
    console = tcod.console.Console(LOCAL_SIZE, LOCAL_SIZE, order="F")
    draw_local(console, local, look, 0, 0, 0, 0, LOCAL_SIZE, LOCAL_SIZE, see_through_at=(x, y))
    assert console.rgb["ch"][x, y] == look.bare_characters[x, y]  # next to the player: the trail
    far = (x + 20 if x < 64 else x - 20, y)
    draw_local(console, local, look, 0, 0, 0, 0, LOCAL_SIZE, LOCAL_SIZE, see_through_at=far)
    assert console.rgb["ch"][x, y] == look.characters[x, y]  # far away: the crown
