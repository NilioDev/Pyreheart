"""Tests for drawing the world map."""

import numpy as np
import tcod.console

from pyreheart.render.world_view import (
    BIOME_LOOK,
    DEEP_SEA,
    LINE_CHARACTERS,
    ROAD_COLOUR,
    RIVER_COLOUR,
    VIEWS,
    calm_colours,
    camera_for,
    describe_terrain,
    pass_sides,
    draw_world,
    terrain_cells,
)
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
    character, text_colour, back_colour = DEEP_SEA
    _, background = calm_colours(text_colour, back_colour)  # as it is drawn on the map
    background = tuple(background)
    # Row 34 lies far enough from the pole for the sea to be free of ice.
    assert console.rgb["ch"][0, 34] == ord(character)  # left of the world: sea
    assert tuple(console.rgb["bg"][79, 34]) == background  # right of the world: sea
    # The world itself starts 16 cells in; its first column is sea as well.
    assert console.rgb["ch"][16, 10] in (ord("≈"), ord("~"))


def test_pack_ice_is_drawn_on_the_sea_beside_the_pole():
    world = generate_world(1, 64, 88)  # the pole of this world is in the north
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


def test_a_mountain_pass_is_drawn_as_a_road_and_named():
    world = generate_world(2)
    sides = pass_sides(world)
    x, y = (int(values[0]) for values in np.nonzero(world.mountain_pass & ~world.river))
    for view in VIEWS:
        characters, foreground, _ = terrain_cells(world, view)
        assert chr(characters[x, y]) == LINE_CHARACTERS[int(sides[x, y])]
        assert tuple(foreground[x, y]) == tuple(calm_colours(ROAD_COLOUR, ROAD_COLOUR)[0])
    assert describe_terrain(world, x, y) == "Mountain pass"


def test_the_road_through_a_pass_is_an_unbroken_line():
    opposite = {1: 4, 2: 8, 4: 1, 8: 2}
    step = {1: (0, -1), 2: (1, 0), 4: (0, 1), 8: (-1, 0)}
    for seed in range(1, 11):
        world = generate_world(seed)
        sides = pass_sides(world)
        for x, y in zip(*np.nonzero(world.mountain_pass)):
            touched = [side for side in step if sides[x, y] & side]
            assert len(touched) >= 2, f"seed {seed}: the road at {x}, {y} has a loose end"
            for side in touched:
                next_x, next_y = x + step[side][0], y + step[side][1]
                if world.mountain_pass[next_x, next_y]:
                    # The next region of the pass takes the road over on the facing side.
                    assert sides[next_x, next_y] & opposite[side]
                else:
                    # The road ends on land that can be walked, never against a wall.
                    assert world.biome[next_x, next_y] not in (Biome.MOUNTAINS, Biome.SNOW_PEAKS)


def test_colours_are_softened_and_characters_fade_into_their_ground():
    text, ground = (200, 40, 40), (20, 60, 20)
    calm_text, calm_ground = calm_colours(text, ground)
    # Softer: red, green and blue lie closer together than before.
    assert int(calm_ground.max()) - int(calm_ground.min()) < max(ground) - min(ground)
    # Faded: the character is closer to its ground than before.
    before = np.abs(np.array(text) - np.array(ground)).sum()
    after = np.abs(calm_text.astype(int) - calm_ground.astype(int)).sum()
    assert after < 0.7 * before
    # A crisp character keeps its distance from the ground; it is only softened.
    crisp_text, _ = calm_colours(np.array([text]), np.array([ground]), crisp=np.array([True]))
    crisp = np.abs(crisp_text[0].astype(int) - calm_ground.astype(int)).sum()
    assert crisp > after
    # Grey stays the same grey.
    assert tuple(calm_colours((90, 90, 90), (90, 90, 90))[1]) == (90, 90, 90)


def test_rivers_stay_crisp_on_the_calm_map():
    world = generate_world(1)
    _, foreground, _ = terrain_cells(world)
    small_river = world.river & (world.flow < 60.0)
    x, y = (int(values[0]) for values in np.nonzero(small_river))
    # Only softened, not faded into the ground.
    expected, _ = calm_colours(np.array([RIVER_COLOUR]), np.array([RIVER_COLOUR]), np.array([True]))
    assert tuple(foreground[x, y]) == tuple(expected[0])


def test_sea_beyond_the_map_has_the_colours_of_the_sea_on_the_map():
    world = generate_world(1)
    console = tcod.console.Console(80, 35, order="F")
    # Look at the warm south, where there is no ice: 8 cells of sea on each side.
    draw_world(console, world, camera_x=-8, camera_y=50, x=0, y=0, width=80, height=35)
    beyond, on_the_map = console.rgb[7, 20], console.rgb[8, 20]  # either side of the edge
    assert beyond["ch"] == on_the_map["ch"]
    assert tuple(beyond["fg"]) == tuple(on_the_map["fg"])
    assert tuple(beyond["bg"]) == tuple(on_the_map["bg"])
