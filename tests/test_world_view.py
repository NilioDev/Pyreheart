"""Tests for drawing the world map."""

import tcod.console

from pyreheart.render.world_view import DEEP_SEA, camera_for, draw_world
from pyreheart.worldgen import generate_world


def test_camera_follows_but_stays_inside_the_world():
    assert camera_for(world_size=100, view_size=20, focus=50) == 40  # centred on the focus
    assert camera_for(world_size=100, view_size=20, focus=3) == 0  # stops at the near edge
    assert camera_for(world_size=100, view_size=20, focus=99) == 80  # stops at the far edge


def test_small_world_is_centred_in_a_wide_view():
    # A world of 48 in a view of 80 leaves 16 cells of open sea on each side.
    assert camera_for(world_size=48, view_size=80, focus=10) == -16


def test_open_sea_is_drawn_beyond_the_world():
    world = generate_world(1, 48, 96)
    console = tcod.console.Console(80, 35, order="F")
    draw_world(console, world, camera_x=-16, camera_y=0, x=0, y=0, width=80, height=35)
    character, _, background = DEEP_SEA
    assert console.rgb["ch"][0, 0] == ord(character)  # left of the world: sea
    assert tuple(console.rgb["bg"][79, 34]) == background  # right of the world: sea
    # The world itself starts 16 cells in; its first column is sea as well.
    assert console.rgb["ch"][16, 10] in (ord("≈"), ord("~"))
