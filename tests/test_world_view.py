"""Tests for drawing the world map."""

import tcod.console

from pyreheart.render.world_view import BIOME_LOOK, DEEP_SEA, camera_for, draw_world
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome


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
    # Row 34 lies far enough from the pole for the sea to be free of ice.
    assert console.rgb["ch"][0, 34] == ord(character)  # left of the world: sea
    assert tuple(console.rgb["bg"][79, 34]) == background  # right of the world: sea
    # The world itself starts 16 cells in; its first column is sea as well.
    assert console.rgb["ch"][16, 10] in (ord("≈"), ord("~"))


def test_pack_ice_is_drawn_on_the_sea_beside_the_pole():
    world = generate_world(1)  # the pole of this world is in the north
    ice_characters = {ord(character) for character in BIOME_LOOK[Biome.PACK_ICE][0]}
    console = tcod.console.Console(80, 35, order="F")
    # The world is 64 wide, so 8 cells of open sea are shown on each side.
    draw_world(console, world, camera_x=-8, camera_y=0, x=0, y=0, width=80, height=35)
    assert console.rgb["ch"][0, 0] in ice_characters  # beside the pole: ice
    assert console.rgb["ch"][79, 0] in ice_characters
    assert console.rgb["ch"][0, 34] == ord(DEEP_SEA[0])  # further south: open sea
    # The other views show plain sea, on the map and beyond it.
    draw_world(console, world, -8, 0, 0, 0, 80, 35, view="height")
    assert console.rgb["ch"][0, 0] == ord(DEEP_SEA[0])
