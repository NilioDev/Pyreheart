"""The texture of a crown in leaf: light and shadow in its colour, balls of leaves in fine dots."""

import numpy as np
import pytest

from pyreheart.local import Ground, generate_forest
from pyreheart.local.brief import characters_of_world
from pyreheart.local.landscape import Character
from pyreheart.local.trees import FULL_BLOCKS
from pyreheart.render.local_season import BROADLEAVED, SUMMER, LocalSeason
from pyreheart.render.local_view import (
    DITHER, DITHER_CONTRAST, TREE_LOOKS, TreeLook, _leafy_cell, local_cells,
)
from pyreheart.worldgen import generate_world

SNOWED_IN = LocalSeason(0.0, 0.0, 0.0, 1.0, 1.0, True)
GREEN = np.array((60.0, 120.0, 50.0))
OAK = TreeLook(GREEN, GREEN, '♣"', leafy=0.12)


@pytest.fixture(scope="module")
def forest():
    """A mixed forest: it has oaks, beeches and birches as well as needle trees.

    The first one with enough spruces in it to judge their look.
    """
    world = generate_world(1)
    xs, ys = np.nonzero(characters_of_world(world) == Character.MIXED)
    spruces = [kind for kind, look in TREE_LOOKS.items() if look.leaves == "▲"]
    for x, y in zip(xs, ys):
        local = generate_forest(world, int(x), int(y))
        if len(full_cells(local, spruces)) > 100:
            return local
    raise AssertionError("world 1 has no mixed forest with enough spruces")


@pytest.fixture(scope="module")
def summer(forest):
    return local_cells(forest, SUMMER)


def full_cells(local, kinds=None):
    """The full crown cells on top, with their tree: (x, y, tree). Trunks are left out."""
    cells = []
    for number, tree in enumerate(local.trees):
        if kinds is not None and tree.kind not in kinds:
            continue
        for x, y, block in tree.crown_cells():
            if local.inside(x, y) and local.canopy[x, y] == number and block in FULL_BLOCKS:
                # A trunk and a fallen tree show through the crown: those cells are not its leaves.
                if local.ground[x, y] not in (Ground.TRUNK, Ground.LOG):
                    cells.append((x, y, tree))
    return cells


def brightness(colours):
    return np.asarray(colours, dtype=float).sum(axis=-1)


def test_a_gap_between_the_leaves_is_dark_and_the_top_of_a_ball_is_light():
    patterns = [_leafy_cell(GREEN, ball, 0.5, OAK, leaf=0.99) for ball in (0.0, 0.3, 0.5, 0.7, 1.0)]
    assert [chr(character) for character, _, _ in patterns] == list(DITHER)
    _, _, gap = patterns[0]
    _, _, top = patterns[-1]
    assert brightness(gap) < brightness(GREEN) < brightness(top)
    # In between the cell mixes the same two greens: dark ground, light dots.
    for _, dots, ground in patterns[1:-1]:
        assert np.allclose(ground, gap) and np.allclose(dots, top)


def test_the_dots_are_only_a_hint():
    _, dots, ground = _leafy_cell(GREEN, 0.5, 0.5, OAK, leaf=0.99)
    apart = brightness(dots) / brightness(ground)
    assert 1.0 < apart < 1.0 + 2.5 * DITHER_CONTRAST


def test_a_leaf_is_light_in_a_gap_and_dark_on_a_ball():
    character, leaf, ground = _leafy_cell(GREEN, 0.0, 0.5, OAK, leaf=0.0)
    assert chr(character) == "♣" and brightness(leaf) > brightness(ground)
    character, leaf, ground = _leafy_cell(GREEN, 1.0, 0.5, OAK, leaf=0.1)
    assert chr(character) == '"' and brightness(leaf) < brightness(ground)


def test_a_crown_in_leaf_shows_dots_and_a_few_leaves(forest, summer):
    cells = full_cells(forest, BROADLEAVED)
    assert len(cells) > 500
    shown = [chr(summer.characters[x, y]) for x, y, _ in cells]
    for (x, y, tree), character in zip(cells, shown):
        assert character in DITHER + TREE_LOOKS[tree.kind].leaves
    # Every pattern of dots is there, and none of them takes over the crowns.
    for pattern in "░▒▓":
        assert 0.08 < shown.count(pattern) / len(shown) < 0.5
    leaves = sum(character not in DITHER for character in shown) / len(shown)
    assert 0.07 < leaves < 0.17


def test_a_spruce_is_half_needles(forest, summer):
    spruces = [kind for kind, look in TREE_LOOKS.items() if look.leaves == "▲"]
    cells = full_cells(forest, spruces)
    assert len(cells) > 100
    needles = sum(chr(summer.characters[x, y]) == "▲" for x, y, _ in cells) / len(cells)
    assert 0.4 < needles < 0.6


def test_a_crown_is_lighter_on_the_side_of_the_light(forest, summer):
    in_the_light, in_the_shadow = [], []
    for x, y, tree in full_cells(forest):
        side = (x - tree.x) + (y - tree.y)  # the light comes from the north-west
        if side <= -2:
            in_the_light.append(brightness(summer.ground[x, y]))
        elif side >= 2:
            in_the_shadow.append(brightness(summer.ground[x, y]))
    assert np.mean(in_the_light) > 1.25 * np.mean(in_the_shadow)


def test_no_cell_jumps_out_of_its_crown(forest, summer):
    # Neighbours in the same crown never differ by much: the texture is soft.
    steps = []
    on_top = {(x, y): tree for x, y, tree in full_cells(forest)}
    for (x, y), tree in on_top.items():
        if on_top.get((x + 1, y)) is tree:
            steps.append(brightness(summer.ground[x + 1, y]) / max(brightness(summer.ground[x, y]), 1.0))
    steps = np.array(steps)
    assert len(steps) > 500
    assert 0.6 < steps.min() and steps.max() < 1.6
    # The deeper greens of broadleaved crowns (Niels chose them so trees stand out from the meadow)
    # lie a little further apart from light to dark side.
    assert np.abs(steps - 1.0).mean() < 0.14


def test_the_crowns_look_the_same_every_time(forest, summer):
    again = local_cells(forest, SUMMER)
    assert (again.characters == summer.characters).all()
    assert (again.text == summer.text).all() and (again.ground == summer.ground).all()


def test_snow_still_lies_on_the_needle_trees(forest, summer):
    needle_trees = [kind for kind in TREE_LOOKS if kind not in BROADLEAVED]
    cells = tuple(np.array([(x, y) for x, y, _ in full_cells(forest, needle_trees)]).T)
    snowed = local_cells(forest, SNOWED_IN)
    whiter = brightness(snowed.ground[cells]) > brightness(summer.ground[cells]) + 150
    assert 0.2 < whiter.mean() < 0.8
