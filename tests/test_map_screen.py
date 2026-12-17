"""Tests for the world map screen: walking, scrolling, looking and the panels."""

import numpy as np
import pytest
import tcod.event

from pyreheart.local.brief import brief_of
from pyreheart.local.landscape import CHARACTER_NAMES
from pyreheart.render.world_view import VIEWS, describe_terrain, slope_shade, terrain_cells
from pyreheart.ui.map_screen import (
    JOURNEY_PANEL,
    LOCATION_PANEL,
    LOOK_BACK,
    MAP_AREA,
    MESSAGES_AREA,
    PLAYER_TEXT,
    PLAYER_TEXT_ON_LIGHT,
    SCROLL_MARGIN,
    MapScreen,
)
from pyreheart.ui.panels import Rect, new_console
from pyreheart.worldgen.biomes import Biome


@pytest.fixture
def screen():
    """A map screen with a new game in world 1."""
    return MapScreen(seed=1, weather_number=1)


def key(sym, repeat=False):
    """Make the event of one key press, as the window would hand it over."""
    return tcod.event.KeyDown(
        scancode=tcod.event.Scancode.UNKNOWN, sym=sym, mod=tcod.event.Modifier.NONE, repeat=repeat
    )


def text_in(console, rect):
    """Return the text of a panel as one string."""
    cells = console.rgb["ch"][rect.x : rect.x + rect.width, rect.y : rect.y + rect.height]
    return "\n".join("".join(chr(code) for code in cells[:, y]) for y in range(rect.height))


def player_cell(screen):
    """The cell of the screen where the player is drawn."""
    game = screen.game
    return (game.player_x - screen.camera_x, game.player_y - screen.camera_y)


def test_keys_walk_the_player(screen):
    game = screen.game
    x, y = game.player_x, game.player_y
    screen.handle_event(key(tcod.event.KeySym.UP))
    screen.handle_event(key(tcod.event.KeySym.KP_8, repeat=True))  # a held key keeps walking
    assert (game.player_x, game.player_y) == (x, y - 2)
    assert game.turn == 2
    screen.handle_event(key(tcod.event.KeySym.KP_9))  # the numpad also walks diagonally
    assert (game.player_x, game.player_y) == (x + 1, y - 3)
    screen.handle_event(key(tcod.event.KeySym.PERIOD))  # wait
    assert game.turn == 4 and (game.player_x, game.player_y) == (x + 1, y - 3)


def test_map_scrolls_along_with_the_player(screen):
    game, world = screen.game, screen.world
    # The journey starts in the south, so the view starts at the south edge.
    assert screen.camera_y == world.height - MAP_AREA.height
    for _ in range(40):
        screen.walk(0, -1)
        screen.walk(-1, 0)  # sidestep, in case something blocks the way north
        # The player always stays in view.
        assert 0 <= game.player_y - screen.camera_y < MAP_AREA.height
    assert screen.camera_y < world.height - MAP_AREA.height  # the view has followed
    # While walking north the player keeps a margin to the top edge of the view.
    assert game.player_y - screen.camera_y >= SCROLL_MARGIN or screen.camera_y == 0


def test_mouse_looks_without_walking_or_scrolling(screen):
    game = screen.game
    before = (game.player_x, game.player_y, game.turn, screen.camera_x, screen.camera_y)
    screen.handle_event(tcod.event.MouseMotion(position=tcod.event.Point(40.5, 3.2)))
    assert screen.look == (40 + screen.camera_x, 3 + screen.camera_y)
    assert (game.player_x, game.player_y, game.turn, screen.camera_x, screen.camera_y) == before
    console = new_console()
    screen.draw(console)
    assert tuple(console.rgb["bg"][40, 3]) == LOOK_BACK
    panel = text_in(console, LOCATION_PANEL)
    assert "LOOKING AT" in panel
    assert describe_terrain(screen.world, *screen.look) in panel
    # Pointing at the open sea beside the world looks at the nearest region.
    screen.point_at(0, 10)
    assert screen.look[0] == 0
    # Pointing at the bar, or walking on, stops the looking.
    screen.point_at(LOCATION_PANEL.x + 3, LOCATION_PANEL.y + 3)
    assert screen.look is None
    screen.point_at(40, 3)
    screen.walk(0, -1)
    assert screen.look is None


def test_mouse_wheel_scrolls_and_the_next_step_comes_back(screen):
    screen.handle_event(tcod.event.MouseWheel(x=0, y=100, flipped=False))  # far up
    assert screen.camera_y == 0
    screen.walk(0, -1)
    assert 0 <= screen.game.player_y - screen.camera_y < MAP_AREA.height


def test_tab_goes_through_all_views_and_back(screen):
    seen = [screen.view]
    for _ in VIEWS:
        screen.handle_event(key(tcod.event.KeySym.TAB))
        seen.append(screen.view)
    assert seen[:-1] == list(VIEWS)
    assert seen[-1] == VIEWS[0]
    screen.handle_event(key(tcod.event.KeySym.TAB, repeat=True))  # holding Tab does nothing
    assert screen.view == VIEWS[0]


def test_n_starts_a_new_game_in_the_next_world(screen):
    screen.walk(0, -1)
    screen.handle_event(key(tcod.event.KeySym.N))
    assert screen.world.seed == 2
    assert screen.game.turn == 0


def test_screen_shows_the_player_the_time_and_the_messages(screen):
    console = new_console()
    screen.draw(console)
    cell = player_cell(screen)
    assert console.rgb["ch"][cell] == ord("@")
    assert tuple(console.rgb["fg"][cell]) == PLAYER_TEXT
    assert "Spring, day 1" in text_in(console, JOURNEY_PANEL)
    assert "08:00  day" in text_in(console, JOURNEY_PANEL)
    assert "Your journey begins" in text_in(console, MESSAGES_AREA)
    location = text_in(console, LOCATION_PANEL)
    game = screen.game
    assert "LOCATION" in location
    # The journey begins in the jungle, which says what kind of jungle it is.
    kind = CHARACTER_NAMES[brief_of(screen.world, game.player_x, game.player_y).character]
    assert kind in location and describe_terrain(screen.world, game.player_x, game.player_y) == "Jungle"
    assert "Cross" in location
    assert "Sun    06:" in location  # sunrise and sunset of the region
    # After a step the clock on the screen has moved on.
    screen.walk(0, -1)
    screen.draw(console)
    assert game.clock.describe_time() in text_in(console, JOURNEY_PANEL)
    # The turn, the seed and where exactly the player is are for developers: F3 shows them over the map.
    assert "Turn" not in text_in(console, JOURNEY_PANEL) and "Region" not in text_in(console, LOCATION_PANEL)
    screen.handle_event(key(tcod.event.KeySym.F3))
    screen.draw(console)
    top_left = text_in(console, Rect(0, 0, 24, 6))
    assert "Turn 1" in top_left and "Seed 1" in top_left and f"Region {game.player_x}, {game.player_y}" in top_left
    screen.handle_event(key(tcod.event.KeySym.F3))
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


def test_player_stands_on_the_ground_of_the_region(screen):
    game, world = screen.game, screen.world
    noon = 12 * 60  # in full daylight the map shows its own colours
    game.clock.minutes = noon
    without_player = new_console()
    screen.draw(without_player)
    cell = player_cell(screen)
    # The ground under the "@" is the ground of the map, not a black box:
    # the same as when the map is drawn without the player on it.
    draw_player, screen._draw_player = screen._draw_player, lambda console: None
    screen.draw(bare_map := new_console())
    screen._draw_player = draw_player
    ground = tuple(bare_map.rgb["bg"][cell])
    assert tuple(without_player.rgb["bg"][cell]) == ground
    assert sum(int(value) for value in ground[:3]) > 60  # the green of the jungle, not black
    # On the ice sheet a white "@" would vanish, so it turns dark there.
    ice_x, ice_y = (int(v[0]) for v in np.nonzero(world.biome == int(Biome.ICE_SHEET)))
    game.player_x, game.player_y = ice_x, ice_y
    screen.walk(0, 0)  # no step; only lets the view follow the player
    game.clock.minutes = noon
    console = new_console()
    screen.draw(console)
    cell = player_cell(screen)
    assert console.rgb["ch"][cell] == ord("@")
    assert tuple(console.rgb["fg"][cell]) == PLAYER_TEXT_ON_LIGHT
