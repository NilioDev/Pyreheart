"""Tests for the look of the weather on the map: cloud shadows, rain and snow."""

import numpy as np
import pytest
import tcod.console

from pyreheart.game.clock import MINUTES_PER_DAY
from pyreheart.game.weather import Weather
from pyreheart.render.weather_look import RAIN_STROKES_FROM, paint_weather
from pyreheart.render.world_view import draw_world
from pyreheart.ui.map_screen import MAP_AREA, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world

WIDTH, HEIGHT = 80, 35
CAMERA = (-8, 30)  # the piece of the world in view: the middle, with sea on both sides
STROKE = ord("/")
FLAKES = [ord(flake) for flake in "*∙·"]


@pytest.fixture(scope="module")
def world():
    return generate_world(4)


def weather_with(**changes) -> Weather:
    """A ``Weather`` for the piece of map in view with nothing going on, except ``changes``."""
    zero = np.zeros((WIDTH, HEIGHT))
    no = np.zeros((WIDTH, HEIGHT), dtype=bool)
    calm = dict(
        cloud=zero, rain=zero, snowing=no, thunder=no, hail=no, mist=zero, gale=zero,
        sandstorm=zero, blizzard=zero, whitecaps=zero, wind_east=no, wind_speed=zero,
        pressure=zero, temperature=zero + 10.0,
    )  # fmt: skip
    return Weather(**{**calm, **changes})


def painted(world, weather: Weather, frame: int = 0) -> np.ndarray:
    """Draw the piece of map and paint weather over it. Returns the cells."""
    console = tcod.console.Console(WIDTH, HEIGHT, order="F")
    draw_world(console, world, *CAMERA, 0, 0, WIDTH, HEIGHT)
    paint_weather(console, world, weather, *CAMERA, 0, 0, WIDTH, HEIGHT, frame)
    return console.rgb.copy()


def brightness(cells: np.ndarray, layer: str = "bg") -> np.ndarray:
    return cells[layer][..., :3].astype(float) @ np.array((0.30, 0.59, 0.11))


def test_fair_weather_leaves_the_map_as_it_is(world):
    plain = painted(world, weather_with())
    console = tcod.console.Console(WIDTH, HEIGHT, order="F")
    draw_world(console, world, *CAMERA, 0, 0, WIDTH, HEIGHT)
    assert (plain == console.rgb).all()


def test_a_cloud_shows_by_its_shadow(world):
    full, half = np.ones((WIDTH, HEIGHT)), np.full((WIDTH, HEIGHT), 0.5)
    clear = painted(world, weather_with())
    thin = painted(world, weather_with(cloud=half))
    thick = painted(world, weather_with(cloud=full))
    assert (thick["ch"] == clear["ch"]).all()  # a shadow changes no character
    for layer in ("fg", "bg"):
        assert (brightness(thick, layer) <= brightness(thin, layer)).all()
        assert (brightness(thin, layer) <= brightness(clear, layer)).all()
    assert brightness(thick).mean() < 0.65 * brightness(clear).mean()
    # A cloud that covers half the map shades only that half.
    west = np.zeros((WIDTH, HEIGHT))
    west[: WIDTH // 2] = 1.0
    partly = painted(world, weather_with(cloud=west))
    assert (partly[WIDTH // 2 :] == clear[WIDTH // 2 :]).all()
    assert (partly[: WIDTH // 2] == thick[: WIDTH // 2]).all()


def test_rain_is_a_veil_with_slanted_strokes(world):
    clear = painted(world, weather_with())
    steady = painted(world, weather_with(rain=np.full((WIDTH, HEIGHT), 0.6)))
    drizzle = painted(world, weather_with(rain=np.full((WIDTH, HEIGHT), RAIN_STROKES_FROM / 2)))
    downpour = painted(world, weather_with(rain=np.ones((WIDTH, HEIGHT))))
    strokes = (steady["ch"] == STROKE) & (clear["ch"] != STROKE)
    assert 0.05 < strokes.mean() < 0.35  # thin strokes, not a wall of them
    assert not np.isin(steady["ch"], FLAKES)[~np.isin(clear["ch"], FLAKES)].any()
    # Drizzle is only a veil; a downpour has more strokes than steady rain.
    assert (drizzle["ch"] == clear["ch"]).all()
    assert (drizzle["bg"] != clear["bg"]).any()
    assert (downpour["ch"] == STROKE).sum() > strokes.sum()
    # Under the veil the land turns blue-grey: the bright desert dims, the dark sea lifts.
    red, blue = steady["bg"][..., 0].astype(int), steady["bg"][..., 2].astype(int)
    assert (blue - red).mean() > (clear["bg"][..., 2].astype(int) - clear["bg"][..., 0]).mean()


def test_rain_falls_along_its_diagonal(world):
    weather = weather_with(rain=np.full((WIDTH, HEIGHT), 0.6))
    kept = painted(world, weather_with())["ch"] == STROKE  # none on a bare map
    assert not kept.any()
    now = painted(world, weather, frame=10)["ch"] == STROKE
    next_frame = painted(world, weather, frame=11)["ch"] == STROKE
    assert (now != next_frame).any()
    # Every stroke has moved one row down and one column to the left. Rivers
    # and passes are never covered, so only compare where no line runs.
    lines = line_cells(world)
    moved = now[1:, :-1] & ~lines[1:, :-1] & ~lines[:-1, 1:]
    assert moved.sum() > 100
    assert next_frame[:-1, 1:][moved].all()


def test_snow_greys_the_land_and_flakes_fall_slowly(world):
    yes = np.ones((WIDTH, HEIGHT), dtype=bool)
    clear = painted(world, weather_with())
    weather = weather_with(rain=np.full((WIDTH, HEIGHT), 0.6), snowing=yes)
    snow = painted(world, weather, frame=0)
    flakes = np.isin(snow["ch"], FLAKES) & ~np.isin(clear["ch"], FLAKES)
    assert 0.03 < flakes.mean() < 0.3
    assert (snow["ch"] == STROKE).sum() == 0  # snow has no strokes of rain
    assert (snow["fg"][flakes][:, :3] > 240).all()  # flakes are white
    sea = clear["bg"][..., 2] > 2 * clear["bg"][..., 0].astype(int)
    assert brightness(snow)[sea].mean() > brightness(clear)[sea].mean()  # the dark sea greys
    # Flakes fall four times slower than rain.
    assert (painted(world, weather, frame=3)["ch"] == snow["ch"]).all()
    assert (painted(world, weather, frame=4)["ch"] != snow["ch"]).any()


def line_cells(world) -> np.ndarray:
    """The cells of the piece of map in view that show a river or a pass."""
    lines = np.zeros((WIDTH, HEIGHT), dtype=bool)
    marked = world.river | world.mountain_pass
    first_x, first_y = CAMERA
    for x in range(WIDTH):
        for y in range(HEIGHT):
            world_x, world_y = first_x + x, first_y + y
            if 0 <= world_x < world.width and 0 <= world_y < world.height:
                lines[x, y] = marked[world_x, world_y]
    return lines


def test_rivers_and_passes_are_never_covered(world):
    lines = line_cells(world)
    assert lines.sum() > 30
    clear = painted(world, weather_with())
    yes = np.ones((WIDTH, HEIGHT), dtype=bool)
    for falling in (weather_with(rain=np.ones((WIDTH, HEIGHT))),
                    weather_with(rain=np.ones((WIDTH, HEIGHT)), snowing=yes)):  # fmt: skip
        for frame in range(12):
            assert (painted(world, falling, frame)["ch"][lines] == clear["ch"][lines]).all()


# ----- On the map screen -----

RAINY_DAY = 43 * MINUTES_PER_DAY + 14 * 60  # with weather number 1 it rains over seed 4 here


def rainy_screen(**options) -> MapScreen:
    screen = MapScreen(seed=4, weather_number=1, **options)
    screen.game.player_y = 40
    screen.walk(0, 0)  # no step; only lets the view follow the player
    screen.game.clock.minutes = RAINY_DAY
    screen._lit_minutes = float(RAINY_DAY)
    return screen


def map_cells(screen: MapScreen) -> np.ndarray:
    console = new_console()
    screen.draw(console)
    area = MAP_AREA
    return console.rgb[area.x : area.x + area.width, area.y : area.y + area.height].copy()


def test_the_map_screen_shows_the_weather_of_the_moment():
    screen = rainy_screen()
    cells = map_cells(screen)
    assert (cells["ch"] == STROKE).sum() > 20
    weather = screen._weather(screen.game.clock)
    assert weather.rain.shape == (MAP_AREA.width, MAP_AREA.height)
    assert screen._weather(screen.game.clock) is weather  # worked out once
    # A screenshot is one moment: drawn again it is the same picture.
    assert (map_cells(screen) == cells).all()
    # Another weather number, another picture.
    other = rainy_screen()
    other.game.weather_number = 2
    assert (map_cells(other) != cells).any()
    # The chart views show the world, not the weather.
    screen.view = other.view = "height"
    assert (map_cells(screen) == map_cells(other)).all()


def test_in_the_window_rain_falls_while_the_game_waits():
    seconds = [100.0]
    screen = rainy_screen(animate=True, real_time=lambda: seconds[0])
    first = map_cells(screen)
    turn, minutes = screen.game.turn, screen.game.clock.minutes
    seconds[0] += 0.2  # a moment later, without a key touched
    later = map_cells(screen)
    assert (first["ch"] == STROKE).sum() > 20
    assert ((first["ch"] == STROKE) != (later["ch"] == STROKE)).any()
    assert (screen.game.turn, screen.game.clock.minutes) == (turn, minutes)
    # Where the rain is has not changed: that only moves with the clock of the game.
    assert screen._weather(screen.game.clock) is screen._weather_painted


def test_at_night_the_rain_is_dark_too():
    by_day = map_cells(rainy_screen())
    night = rainy_screen()
    night.game.clock.minutes = RAINY_DAY - 14 * 60 + 1 * 60  # one o'clock that night
    night._lit_minutes = float(night.game.clock.minutes)
    at_night = map_cells(night)
    strokes = at_night["ch"] == STROKE
    assert strokes.sum() > 20
    assert brightness(at_night, "fg")[strokes].mean() < 0.6 * brightness(by_day, "fg")[by_day["ch"] == STROKE].mean()
