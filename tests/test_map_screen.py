"""Tests for the world map screen: cursor, scrolling, views and the info panel."""

import numpy as np
import pytest
import tcod.event

from pyreheart.render.world_view import VIEWS, describe_terrain, slope_shade
from pyreheart.ui.map_screen import CURSOR_BACK, LOCATION_PANEL, MAP_AREA, SCROLL_MARGIN, MapScreen
from pyreheart.ui.panels import new_console


@pytest.fixture
def screen():
    """A map screen on world 1, looking at its middle in the biome view."""
    return MapScreen(seed=1)


def key(sym, shift=False, repeat=False):
    """Make the event of one key press, as the window would hand it over."""
    mod = tcod.event.Modifier.SHIFT if shift else tcod.event.Modifier.NONE
    return tcod.event.KeyDown(scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=mod, repeat=repeat)


def text_in(console, rect):
    """Return the text of a panel as one string per row."""
    rows = console.rgb["ch"][rect.x : rect.x + rect.width, rect.y : rect.y + rect.height]
    return ["".join(chr(code) for code in rows[:, y]) for y in range(rect.height)]


def test_cursor_never_leaves_the_world(screen):
    world = screen.world
    screen.move_cursor(-1000, -1000)
    assert (screen.cursor_x, screen.cursor_y) == (0, 0)
    screen.move_cursor(1000, 1000)
    assert (screen.cursor_x, screen.cursor_y) == (world.width - 1, world.height - 1)


def test_map_scrolls_along_with_the_cursor(screen):
    world = screen.world
    start = screen.camera_y
    screen.move_cursor(0, 1)
    assert screen.camera_y == start  # one step in the middle of the view: no scrolling
    for _ in range(MAP_AREA.height):
        screen.move_cursor(0, 1)
    # The view has followed, and the cursor kept its distance from the edge.
    assert screen.camera_y > start
    assert screen.cursor_y - screen.camera_y == MAP_AREA.height - 1 - SCROLL_MARGIN
    # At the far end the view stops at the edge of the world.
    screen.move_cursor(0, 1000)
    assert screen.camera_y == world.height - MAP_AREA.height
    screen.move_cursor(0, -1000)
    assert screen.camera_y == 0


def test_mouse_points_without_scrolling(screen):
    camera = (screen.camera_x, screen.camera_y)
    screen.point_at(MAP_AREA.width // 2, 0)  # the top row of the map area
    assert (screen.camera_x, screen.camera_y) == camera
    assert screen.cursor_y == screen.camera_y
    # Pointing at the bar below the map leaves the cursor where it is.
    before = (screen.cursor_x, screen.cursor_y)
    screen.point_at(LOCATION_PANEL.x + 3, LOCATION_PANEL.y + 3)
    assert (screen.cursor_x, screen.cursor_y) == before
    # Pointing at the open sea beside the world picks the nearest region.
    screen.point_at(0, 10)
    assert screen.cursor_x == 0


def test_mouse_wheel_scrolls_and_keeps_the_cursor_in_view(screen):
    screen.handle_event(tcod.event.MouseWheel(x=0, y=-100, flipped=False))  # far down
    assert screen.camera_y == screen.world.height - MAP_AREA.height
    assert screen.camera_y <= screen.cursor_y < screen.camera_y + MAP_AREA.height
    screen.handle_event(tcod.event.MouseWheel(x=0, y=100, flipped=False))  # far up
    assert screen.camera_y == 0
    assert screen.cursor_y < MAP_AREA.height


def test_keys_move_the_cursor_and_shift_moves_it_faster(screen):
    x, y = screen.cursor_x, screen.cursor_y
    screen.handle_event(key(tcod.event.KeySym.RIGHT))
    screen.handle_event(key(tcod.event.KeySym.DOWN, repeat=True))  # a held key keeps moving
    assert (screen.cursor_x, screen.cursor_y) == (x + 1, y + 1)
    screen.handle_event(key(tcod.event.KeySym.LEFT, shift=True))
    assert screen.cursor_x == x + 1 - 5
    screen.handle_event(key(tcod.event.KeySym.KP_7))  # the numpad also moves diagonally
    assert (screen.cursor_x, screen.cursor_y) == (x - 5, y)


def test_tab_goes_through_all_views_and_back(screen):
    seen = [screen.view]
    for _ in VIEWS:
        screen.handle_event(key(tcod.event.KeySym.TAB))
        seen.append(screen.view)
    assert seen[:-1] == list(VIEWS)
    assert seen[-1] == VIEWS[0]
    screen.handle_event(key(tcod.event.KeySym.TAB, repeat=True))  # holding Tab does nothing
    assert screen.view == VIEWS[0]


def test_n_makes_the_next_world():
    screen = MapScreen(seed=3)
    screen.move_cursor(5, 5)
    screen.handle_event(key(tcod.event.KeySym.N))
    world = screen.world
    assert world.seed == 4
    assert (screen.cursor_x, screen.cursor_y) == (world.width // 2, world.height // 2)


def test_screen_shows_the_cursor_and_what_lies_under_it(screen):
    console = new_console()
    screen.draw(console)
    cursor_cell = (screen.cursor_x - screen.camera_x, screen.cursor_y - screen.camera_y)
    assert tuple(console.rgb["bg"][cursor_cell]) == CURSOR_BACK
    panel = "\n".join(text_in(console, LOCATION_PANEL))
    assert describe_terrain(screen.world, screen.cursor_x, screen.cursor_y) in panel
    assert f"Region {screen.cursor_x}, {screen.cursor_y}" in panel
    # Every view can be drawn.
    for view in VIEWS:
        screen.view = view
        screen.draw(console)


def test_slopes_facing_the_light_are_lighter():
    # A ridge that runs from the top right to the bottom left: the land rises
    # towards the south-east up to the ridge, and falls again behind it.
    x, y = np.meshgrid(np.arange(9), np.arange(9), indexing="ij")
    ridge = 0.1 + 0.1 * (4 - np.abs(x + y - 8) / 2)
    shade = slope_shade(ridge)
    assert shade[2, 2] > 1.0  # north-west of the ridge: faces the light
    assert shade[6, 6] < 1.0  # south-east of the ridge: in the shade
    # Flat land and the sea keep their own colour.
    assert np.all(slope_shade(np.full((5, 5), 0.3)) == 1.0)
    assert np.all(slope_shade(-ridge) == 1.0)
