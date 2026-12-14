"""The jungle: its kinds, its trees, the twilight under its roof, limestone, and what lives there."""

import numpy as np
import pytest

from pyreheart.game.wildlife import MONKEYS_ROAR, VULTURE, wildlife_of
from pyreheart.local import Ground, generate_forest
from pyreheart.local.brief import characters_of_world
from pyreheart.local.descriptions import ground_name
from pyreheart.local.forest import can_be_entered, reachable_from
from pyreheart.local.landscape import JUNGLE_CHARACTERS, Character
from pyreheart.local.trees import JUNGLE_TREES, TreeKind
from pyreheart.render.local_view import DARK_ROOF, TWILIGHT_DIM, draw_local, local_cells
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


@pytest.fixture(scope="module")
def jungles(world):
    """One local map of every kind of jungle in world 1, nearest the start of the journey."""
    found = characters_of_world(world)
    maps = {}
    for character in sorted(JUNGLE_CHARACTERS):
        xs, ys = np.nonzero(found == character)
        assert len(xs), f"world 1 has no {Character(character).name}"
        nearest = int(((xs - 37) ** 2 + (ys - 93) ** 2).argmin())
        maps[Character(character)] = generate_forest(world, int(xs[nearest]), int(ys[nearest]))
    return maps


def test_the_jungle_can_be_entered_and_has_six_kinds(world, jungles):
    xs, ys = np.nonzero(world.biome == int(Biome.JUNGLE))
    assert can_be_entered(world, int(xs[0]), int(ys[0]))
    assert set(jungles) == {Character(character) for character in JUNGLE_CHARACTERS}
    assert len(JUNGLE_CHARACTERS) == 6


def test_a_jungle_grows_jungle_trees_and_every_open_cell_can_be_reached(jungles):
    for character, local in jungles.items():
        assert local.character == character
        assert local.trees and all(tree.kind in JUNGLE_TREES for tree in local.trees)
        walkable = ~np.isin(local.ground, [int(ground) for ground in (Ground.TRUNK,)]) & local.walkable
        assert reachable_from(local.ground, local.arrival)[walkable].all(), character.name


def test_a_kapok_stands_on_plank_roots(jungles):
    for local in jungles.values():
        for tree in local.trees:
            if tree.kind is TreeKind.KAPOK:
                corners = [local.ground[tree.x + dx, tree.y + dy] for dx, dy in ((-1, -1), (1, -1), (-1, 1), (1, 1))]
                if Ground.PLANK_ROOT in corners:
                    return
    raise AssertionError("no kapok with plank roots in any jungle")


def test_a_karst_jungle_has_pinnacles_and_sinkholes(jungles):
    karst = jungles[Character.KARST]
    assert (karst.ground == Ground.PINNACLE).sum() > 50
    assert (karst.ground == Ground.DEEP_WATER).any() and (karst.ground == Ground.DROP).any()
    for other, local in jungles.items():
        if other is not Character.KARST:
            assert not (local.ground == Ground.PINNACLE).any()


def test_under_the_roof_it_is_twilight_and_the_closed_roof_is_dark(jungles):
    local = jungles[Character.DEEP_JUNGLE]
    look = local_cells(local)
    # A cell deep under the roof, far from any gap.
    deep = np.argwhere((look.spill == 0.0) & (local.canopy >= 0) & (local.ground == Ground.UNDERGROWTH))
    x, y = (int(value) for value in deep[len(deep) // 2])
    camera_x, camera_y = max(x - 20, 0), max(y - 10, 0)

    def ground_at(**how):
        console = new_console()
        draw_local(console, local, look, camera_x, camera_y, 0, 0, 40, 20, **how)
        return console.rgb["bg"][x - camera_x, y - camera_y, :3].astype(float)

    bare = look.bare_ground[x, y].astype(float)
    assert np.allclose(ground_at(no_crowns=True)[1], bare[1] * TWILIGHT_DIM, atol=1.0)
    closed = ground_at(see_through_at=(x + 30, y))
    assert np.allclose(closed, look.ground[x, y] * DARK_ROOF, atol=1.0)


def test_the_floor_of_a_jungle_has_its_own_names(jungles):
    local = jungles[Character.DEEP_JUNGLE]
    assert ground_name(local, Ground.UNDERGROWTH) == "Leaf litter"
    assert ground_name(local, Ground.BRAMBLES) == "Lianas"
    assert ground_name(jungles[Character.RIVER_JUNGLE], Ground.STEPPING_STONES) == "Sandbank"


def test_in_the_jungle_the_vultures_come_and_the_monkeys_give_the_alarm(jungles):
    local = jungles[Character.DEEP_JUNGLE]
    wild = wildlife_of(local, [], 1, np.random.default_rng(1))
    assert wild.scavenger is VULTURE and wild.alarm == MONKEYS_ROAR
    names = {animal.kind.name for animal in wild.animals}
    assert names & {"Tapir", "Peccary", "Agouti", "Howler monkey", "Macaw"}
    assert not names & {"Deer", "Elk", "Fox", "Hare"}


def test_in_the_jungle_the_monsters_wear_another_skin(jungles):
    from pyreheart.game.creatures import JUNGLE_SKINS
    from pyreheart.game.encounters import monsters_of

    monsters = monsters_of(jungles[Character.DEEP_JUNGLE], np.random.default_rng(1))
    names = {monster.kind.name for monster in monsters}
    assert names == {"Shrike", "Knell", "Fevered", "Swollen"}
    # The same monsters underneath: only the look and the words differ.
    for forest_kind, jungle_kind in JUNGLE_SKINS.items():
        assert (jungle_kind.life, jungle_kind.step_ticks, jungle_kind.damage) == (
            forest_kind.life, forest_kind.step_ticks, forest_kind.damage,
        )
