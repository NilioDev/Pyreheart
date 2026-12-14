"""Tests for the look of the weather on the map: clouds, rain, snow, mist, hail, lightning and storms."""

import numpy as np
import pytest
import tcod.console

from pyreheart.game.clock import MINUTES_PER_DAY
from pyreheart.game.weather import Weather, aurora_tonight
from pyreheart.render import weather_look
from pyreheart.render.weather_look import (
    AFTERGLOW,
    BLIZZARD_FROM,
    BOLT,
    FRAMES_PER_SECOND,
    MIST,
    RAIN_STROKES_FROM,
    RAIN_VEIL,
    SAND,
    SAND_STREAMS_FROM,
    SNOW_VEIL,
    STORM_WIND_FROM,
    WAVES_BREAK_FROM,
    flash_of,
    paint_aurora,
    paint_lightning,
    paint_weather,
)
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
        pressure=zero, temperature=zero + 10.0, aurora=zero,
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

RAINY_DAY = 87 * MINUTES_PER_DAY + 14 * 60  # with weather number 1 it rains over seed 4 here


def rainy_screen(**options) -> MapScreen:
    screen = MapScreen(seed=4, weather_number=1, **options)
    screen.game.player_y = 24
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


# ----- Mist, hail and lightning -----


def test_the_land_fades_into_the_mist_but_lines_stay_in_sight(world):
    clear = painted(world, weather_with())
    misty = painted(world, weather_with(mist=np.ones((WIDTH, HEIGHT))))
    assert (misty["ch"] == clear["ch"]).all()  # mist changes no character

    def away_from_mist(cells: np.ndarray, layer: str) -> np.ndarray:
        return np.abs(cells[layer][..., :3].astype(float) - MIST).sum(axis=-1)

    # Everything has moved towards the grey of the mist, the ground most of all.
    assert (away_from_mist(misty, "bg") <= away_from_mist(clear, "bg") + 3).all()
    assert away_from_mist(misty, "bg").mean() < 0.6 * away_from_mist(clear, "bg").mean()
    # Rivers and passes are veiled half as much as the land around them.
    lines = line_cells(world)
    kept_on_lines = away_from_mist(misty, "fg")[lines].sum() / away_from_mist(clear, "fg")[lines].sum()
    kept_elsewhere = away_from_mist(misty, "fg")[~lines].sum() / away_from_mist(clear, "fg")[~lines].sum()
    assert kept_on_lines > 0.45 and kept_on_lines > 1.5 * kept_elsewhere
    # The mist drifts: a few seconds later it lies a little differently.
    later = painted(world, weather_with(mist=np.full((WIDTH, HEIGHT), 0.5)), frame=60)
    before = painted(world, weather_with(mist=np.full((WIDTH, HEIGHT), 0.5)), frame=0)
    assert (later["bg"] != before["bg"]).any()


def test_hailstones_fall_straight_down_where_it_hails(world):
    heart = np.zeros((WIDTH, HEIGHT), dtype=bool)
    heart[30:50, 8:28] = True  # a hailstorm in the middle of the view
    rain = np.ones((WIDTH, HEIGHT))
    stone = ord("∙")
    without = painted(world, weather_with(rain=rain), frame=20)["ch"] == stone
    now = (painted(world, weather_with(rain=rain, hail=heart), frame=20)["ch"] == stone) & ~without
    next_frame = (painted(world, weather_with(rain=rain, hail=heart), frame=21)["ch"] == stone) & ~without
    assert now.sum() > 15
    assert not now[:26].any() and not now[54:].any()  # only in and just around the storm
    lines = line_cells(world)
    assert not (now & lines).any()
    # Every stone has moved one row straight down (where no line is in the way).
    moved = now[:, :-1] & ~lines[:, 1:] & heart[:, 1:] & ~without[:, 1:]
    assert moved.sum() > 10 and next_frame[:, 1:][moved].all()
    # Hail without rain does not exist: nothing falls from a dry sky.
    dry = painted(world, weather_with(hail=heart), frame=20)
    assert (dry["ch"] == painted(world, weather_with())["ch"]).all()


def storm(size: int) -> Weather:
    """Weather with a square thunderstorm of ``size`` by ``size`` regions in view."""
    thunder = np.zeros((WIDTH, HEIGHT), dtype=bool)
    thunder[40 : 40 + size, 10 : 10 + size] = True
    return weather_with(thunder=thunder, rain=thunder * 1.0)


def test_a_thunderstorm_flashes_now_and_then():
    minute = range(60 * FRAMES_PER_SECOND)
    assert all(flash_of(weather_with(), frame) == (0.0, None) for frame in minute)  # no storm, no flash
    small, big = storm(5), storm(14)
    flashes = {}
    for name, weather in (("small", small), ("big", big)):
        seen = [flash_of(weather, frame) for frame in minute]
        assert seen == [flash_of(weather, frame) for frame in minute]  # the same every time
        flashes[name] = [frame for frame, (flash, _) in enumerate(seen) if flash == 1.0]
        for frame in flashes[name]:
            x, y = seen[frame][1]
            assert weather.thunder[x, y]  # the bolt strikes inside the storm
            if frame + 1 < len(seen) and seen[frame + 1][0] != 1.0:
                assert seen[frame + 1] == (AFTERGLOW, None)  # the frame after still glows
        assert {flash for flash, _ in seen} <= {0.0, AFTERGLOW, 1.0}
    assert 8 <= len(flashes["small"]) <= 45  # in a minute: no stroboscope
    assert len(flashes["big"]) > len(flashes["small"])


def test_lightning_lights_up_the_storm_and_a_bolt_strikes(world):
    weather = storm(8)
    flash_frame = next(frame for frame in range(1000) if flash_of(weather, frame)[0] == 1.0)
    dark_frame = next(frame for frame in range(1000) if flash_of(weather, frame)[0] == 0.0)
    _, (bolt_x, bolt_y) = flash_of(weather, flash_frame)

    def lit(frame: int) -> np.ndarray:
        console = tcod.console.Console(WIDTH, HEIGHT, order="F")
        draw_world(console, world, *CAMERA, 0, 0, WIDTH, HEIGHT)
        paint_lightning(console, weather, 0, 0, WIDTH, HEIGHT, frame)
        return console.rgb.copy()

    plain = painted(world, weather_with())
    assert (lit(dark_frame) == plain).all()
    flashing = lit(flash_frame)
    near = (slice(bolt_x - 3, bolt_x + 4), slice(bolt_y, bolt_y + 4))
    assert brightness(flashing)[near].mean() > brightness(plain)[near].mean() + 20
    assert (flashing[:20] == plain[:20]).all()  # far from the storm nothing lights up
    # The bolt: a zigzag of four cells in the colour of lightning.
    bolt = (flashing["fg"][..., :3] == BOLT).all(axis=-1) & np.isin(flashing["ch"], [ord("/"), ord("\\")])
    assert bolt.sum() == 4 and bolt[bolt_x, bolt_y]
    assert set(np.nonzero(bolt)[1]) == {bolt_y, bolt_y + 1, bolt_y + 2, bolt_y + 3}


THUNDERY = 48 * MINUTES_PER_DAY + 17 * 60  # with weather number 1 a storm stands over the south of seed 4


def stormy_screen(minutes: int, **options) -> MapScreen:
    screen = MapScreen(seed=4, weather_number=1, **options)
    screen.game.player_y = 72
    screen.walk(0, 0)  # no step; only lets the view follow the player
    screen.game.clock.minutes = minutes
    screen._lit_minutes = float(minutes)
    return screen


def bolts(cells: np.ndarray) -> int:
    return int((cells["fg"][..., :3] == BOLT).all(axis=-1).sum())


def test_in_the_window_the_storm_flashes_by_day_and_by_night():
    for minutes in (THUNDERY, THUNDERY + 3 * 60 + 30):  # five in the afternoon, and after dark
        seconds = [0.0]
        screen = stormy_screen(minutes, animate=True, real_time=lambda: seconds[0])
        assert screen._weather(screen.game.clock).thunder.any()
        struck = 0
        for _ in range(20 * FRAMES_PER_SECOND):  # twenty seconds, without a key touched
            seconds[0] += 1.0 / FRAMES_PER_SECOND
            struck += bolts(map_cells(screen)) > 0
        assert 2 <= struck <= 20  # a bolt has its full colour, also at night
    # A screenshot is one moment: the storm is there, without a flash.
    still = stormy_screen(THUNDERY)
    assert bolts(map_cells(still)) == 0


# ----- Storms: blizzard, sandstorm and a rough sea -----

FULL = np.ones((WIDTH, HEIGHT))
EVERYWHERE = np.ones((WIDTH, HEIGHT), dtype=bool)


def away_from(cells: np.ndarray, colour: np.ndarray, layer: str = "bg") -> np.ndarray:
    return np.abs(cells[layer][..., :3].astype(float) - colour).sum(axis=-1)


def new_characters(cells: np.ndarray, clear: np.ndarray, characters: str) -> np.ndarray:
    """Return where one of ``characters`` stands that the clear map does not have there."""
    return np.isin(cells["ch"], [ord(one) for one in characters]) & (cells["ch"] != clear["ch"])


def moved_along(now: np.ndarray, later: np.ndarray, columns: int, rows: int) -> float:
    """Return the share of the cells of ``now`` that are found in ``later``, this far on."""
    moved = np.roll(now, (columns, rows), axis=(0, 1))
    inner = np.zeros(now.shape, dtype=bool)
    inner[4:-4, 4:-4] = True  # the roll wraps around the edges: leave them out
    return float((moved & later & inner).sum() / max((moved & inner).sum(), 1))


def test_a_blizzard_hides_the_land_in_gusts_of_white(world):
    clear = painted(world, weather_with())
    blizzard = weather_with(rain=FULL * 0.5, snowing=EVERYWHERE, blizzard=FULL)
    storm = painted(world, blizzard, frame=20)
    # The land goes towards the white of driven snow, but not evenly: in a
    # gust it is hidden, between two gusts it shows through the dim light.
    land = brightness(clear) > 0  # all of it; the sea under a blizzard is ice in the game
    assert away_from(storm, SNOW_VEIL).mean() < 0.6 * away_from(clear, SNOW_VEIL).mean()
    hidden = away_from(storm, SNOW_VEIL)[land]
    assert np.quantile(hidden, 0.9) > 2.0 * np.quantile(hidden, 0.1) + 20
    # Flakes in three sizes, and every one of them is whiter than what lies under it.
    flakes = new_characters(storm, clear, "*∙·")
    assert 0.08 < flakes.mean() < 0.5
    assert (brightness(storm, "fg")[flakes] > brightness(storm, "bg")[flakes] + 8).all()
    assert {chr(character) for character in storm["ch"][flakes]} == {"*", "∙", "·"}
    # The gusts roll on while the game waits.
    assert (painted(world, blizzard, frame=50)["bg"] != storm["bg"]).any()


def test_a_blizzard_drives_its_snow_with_the_wind(world):
    clear = painted(world, weather_with())
    for wind_east, sideways in ((False, -2), (True, 2)):
        blizzard = weather_with(rain=FULL * 0.5, snowing=EVERYWHERE, blizzard=FULL, wind_east=EVERYWHERE & wind_east)
        now = new_characters(painted(world, blizzard, frame=20), clear, "∙")
        later = new_characters(painted(world, blizzard, frame=21), clear, "∙")
        # The fastest flakes fly two columns with the wind and one row down in a frame.
        assert moved_along(now, later, sideways, 1) > 0.5
        assert moved_along(now, later, -sideways, 1) < 0.3


def test_snow_only_falls_quietly_outside_the_blizzard(world):
    west = np.zeros((WIDTH, HEIGHT))
    west[:40] = 1.0  # a blizzard over the west half of the view, quiet snowfall over the east
    weather = weather_with(rain=FULL * 0.5, snowing=EVERYWHERE, blizzard=west)
    clear = painted(world, weather_with())
    now = new_characters(painted(world, weather, frame=20), clear, "*∙·")
    a_frame_later = new_characters(painted(world, weather, frame=21), clear, "*∙·")
    in_the_storm = west > BLIZZARD_FROM
    # Quiet flakes take four frames for a row: a frame later they hang where they were.
    assert now[~in_the_storm].sum() > 50
    assert (now[~in_the_storm] == a_frame_later[~in_the_storm]).all()
    # In the blizzard nothing hangs still.
    assert (now[in_the_storm] != a_frame_later[in_the_storm]).mean() > 0.1


def test_a_sandstorm_is_an_ochre_wall_with_sand_streaming_through(world):
    clear = painted(world, weather_with())
    lines = line_cells(world)
    for wind_east, step in ((False, -1), (True, 1)):
        sandstorm = weather_with(sandstorm=FULL, gale=FULL, wind_east=EVERYWHERE & wind_east)
        storm = painted(world, sandstorm, frame=20)
        # The land is swallowed by the colour of dust.
        assert away_from(storm, SAND * 0.9).mean() < 0.35 * away_from(clear, SAND * 0.9).mean()
        # Grains and dust stream through it, lighter than the wall.
        grains = new_characters(storm, clear, "~")
        dust = new_characters(storm, clear, "-")
        assert 0.15 < grains.mean() < 0.35 and 0.15 < dust.mean() < 0.35
        assert (brightness(storm, "fg")[grains] > brightness(storm, "bg")[grains] + 40).all()
        assert (brightness(storm, "fg")[dust] > brightness(storm, "bg")[dust]).all()
        # A frame later every grain is one column further with the wind.
        later = new_characters(painted(world, sandstorm, frame=21), clear, "~")
        sand_already = clear["ch"] == ord("~")  # the ripples of a desert look like grains
        free = ~(lines | sand_already) & ~np.roll(lines | sand_already, step, axis=0)
        free[:1] = free[-1:] = False  # the roll wraps around the edge of the view
        assert (np.roll(grains, step, axis=0)[free] == later[free]).all()
    # A light sandstorm is a haze only: nothing streams yet.
    haze = painted(world, weather_with(sandstorm=FULL * (SAND_STREAMS_FROM - 0.1)), frame=20)
    assert (haze["ch"] == clear["ch"]).all()
    assert away_from(haze, SAND * 0.9).mean() < away_from(clear, SAND * 0.9).mean()


def test_the_sea_breaks_white_in_a_gale(world):
    clear = painted(world, weather_with())
    rough = np.zeros((WIDTH, HEIGHT))
    rough[:8] = 1.0  # the sea west of the map
    rough[8:16] = WAVES_BREAK_FROM - 0.1  # ... and a stretch where the wind is not hard enough
    gale = weather_with(whitecaps=rough)  # the crests alone, without the storm wind over them

    def foam(cells: np.ndarray) -> np.ndarray:
        return (cells["ch"] == ord("≈")) & (brightness(cells, "fg") > brightness(clear, "fg") + 20)

    now = foam(painted(world, gale, frame=30))
    assert 0.04 < now[:8].mean() < 0.16  # a few crests, not a white sea
    assert not now[8:].any()
    assert (painted(world, gale, frame=30)["bg"] == clear["bg"]).all()  # only the crests change
    # The crests travel slowly: they stay a moment, and a second later they are elsewhere.
    assert (foam(painted(world, gale, frame=31)) == now).all()
    assert (foam(painted(world, gale, frame=45)) != now).any()


def test_rivers_and_passes_stay_in_sight_in_a_storm(world):
    lines = line_cells(world)
    clear = painted(world, weather_with())
    for storm in (weather_with(rain=FULL * 0.5, snowing=EVERYWHERE, blizzard=FULL),
                  weather_with(sandstorm=FULL, gale=FULL),
                  weather_with(gale=FULL, rain=FULL * 0.6)):  # fmt: skip
        for frame in range(12):
            cells = painted(world, storm, frame)
            assert (cells["ch"][lines] == clear["ch"][lines]).all()
        # The storm takes away less of a line than of the land around it.
        change_on_lines = np.abs(cells["fg"][..., :3].astype(float) - clear["fg"][..., :3])[lines].mean()
        change_elsewhere = np.abs(cells["fg"][..., :3].astype(float) - clear["fg"][..., :3])[~lines].mean()
        assert change_on_lines < 0.75 * change_elsewhere


# ----- Storm wind: a gale over open land and over the sea -----

SEA_WEST = slice(0, 6)  # the columns of open sea west of the map
STREAKS = "-·"


def colourfulness(cells: np.ndarray) -> np.ndarray:
    """How far the ground is from grey: the most minus the least of red, green and blue."""
    ground = cells["bg"][..., :3].astype(int)
    return ground.max(axis=-1) - ground.min(axis=-1)


def test_a_storm_dims_the_land_and_the_sea_and_gusts_roll_over_them(world):
    clear = painted(world, weather_with())
    storm = painted(world, weather_with(gale=FULL), frame=20)
    # The light of a storm: everything loses colour, the land as well as the sea.
    assert colourfulness(storm)[SEA_WEST].mean() < 0.9 * colourfulness(clear)[SEA_WEST].mean()
    assert colourfulness(storm)[30:50].mean() < 0.9 * colourfulness(clear)[30:50].mean()
    # No character changes, except where a streak of wind passes.
    changed = storm["ch"] != clear["ch"]
    assert (changed == new_characters(storm, clear, STREAKS)).all()
    # Gusts: here the land shows pale, there it does not, and a second later that has moved on.
    lift = brightness(storm) - brightness(clear)
    assert lift.max() > 15 and lift.min() < -3
    later = brightness(painted(world, weather_with(gale=FULL), frame=35)) - brightness(clear)
    assert np.abs(later - lift).mean() > 3
    # A wind that is no storm yet shows nothing.
    breeze = painted(world, weather_with(gale=FULL * (STORM_WIND_FROM - 0.05)), frame=20)
    assert (breeze == clear).all()


def test_streaks_of_wind_race_along_with_the_storm(world):
    clear = painted(world, weather_with())
    lines = line_cells(world)
    for wind_east, step in ((EVERYWHERE, 2), (~EVERYWHERE, -2)):
        storm = weather_with(gale=FULL, wind_east=wind_east)
        now = painted(world, storm, frame=20)
        heads = new_characters(now, clear, "-")
        assert 0.01 < heads.mean() < 0.08  # a few streaks, not a screen full of them
        assert heads[SEA_WEST].any() and heads[30:50].any()  # over the sea and over the land
        assert not (heads & lines).any()
        assert (brightness(now, "fg")[heads] > brightness(now, "bg")[heads] + 20).all()
        # A frame later a streak is two columns further with the wind, unless its gust has passed.
        later = new_characters(painted(world, storm, frame=21), clear, "-")
        assert moved_along(heads, later, step, 0) > 0.6
    # Over the sea a streak is spray: bluer than a streak of wind over the land.
    blue_over_red = now["fg"][..., 2].astype(int) - now["fg"][..., 0]
    assert blue_over_red[SEA_WEST][heads[SEA_WEST]].mean() > blue_over_red[30:50][heads[30:50]].mean()


def test_in_a_storm_the_rain_rides_in_the_wind(world, monkeypatch):
    clear = painted(world, weather_with())
    gale = np.zeros((WIDTH, HEIGHT))
    gale[:40] = 1.0  # a storm over the west half of the view, quiet rain over the east half
    rain = FULL * 0.6
    wet_storm = painted(world, weather_with(rain=rain, gale=gale), frame=20)
    calm_rain = painted(world, weather_with(rain=rain), frame=20)
    dry_storm = painted(world, weather_with(gale=gale), frame=20)
    strokes = new_characters(wet_storm, clear, "/")
    # No drop falls in the storm; outside it the rain falls as always.
    assert not strokes[:40].any()
    assert (strokes[40:] == new_characters(calm_rain, clear, "/")[40:]).all() and strokes[40:].sum() > 50
    # The rain is in the streaks of wind: more of them than in a dry storm, in the colour of rain.
    wet_streaks, dry_streaks = (new_characters(cells, clear, "-") for cells in (wet_storm, dry_storm))
    assert wet_streaks[:40].sum() > 1.3 * dry_streaks[:40].sum()
    assert not wet_streaks[40:].any()
    # And it hangs in curtains: the gusts thicken the veil of the rain.
    monkeypatch.setattr(weather_look, "RAIN_CURTAIN", 0.0)
    no_curtains = painted(world, weather_with(rain=rain, gale=gale), frame=20)
    assert (no_curtains["ch"] == wet_storm["ch"]).all()
    to_veil = [away_from(cells, RAIN_VEIL)[:40].mean() for cells in (wet_storm, no_curtains)]
    assert to_veil[0] < 0.9 * to_veil[1]
    assert (no_curtains[40:] == wet_storm[40:]).all()  # outside the storm there are none


def test_a_blizzard_or_a_sandstorm_takes_the_place_of_the_storm_wind(world):
    for own_look in (dict(rain=FULL * 0.5, snowing=EVERYWHERE, blizzard=FULL), dict(sandstorm=FULL)):
        for frame in (0, 20):
            with_gale = painted(world, weather_with(gale=FULL, **own_look), frame)
            assert (with_gale == painted(world, weather_with(**own_look), frame)).all()


SEA_STORM = 109 * MINUTES_PER_DAY + 15 * 60  # with weather number 5 a storm blows over land and sea here


def test_in_the_window_a_storm_blows_over_land_and_sea():
    seconds = [0.0]
    screen = MapScreen(seed=4, weather_number=5, animate=True, real_time=lambda: seconds[0])
    screen.game.player_x, screen.game.player_y = 40, 47
    screen.camera_y = 30  # the storm lies in this piece of the map
    screen.game.clock.minutes = SEA_STORM
    screen._lit_minutes = float(SEA_STORM)
    gale = screen._weather(screen.game.clock).gale
    assert 0.02 < (gale > 0.5).mean() < 0.2  # a storm is in view, and it is no bigger than a storm is
    # In a second of real time, without a key touched, streaks pass over the land and over the sea.
    passed = np.zeros(gale.shape, dtype=bool)
    for _ in range(FRAMES_PER_SECOND):
        seconds[0] += 1.0 / FRAMES_PER_SECOND
        passed |= map_cells(screen)["ch"] == ord("-")
    land = np.zeros(passed.shape, dtype=bool)
    land[:] = screen.world.land[:, screen.camera_y : screen.camera_y + MAP_AREA.height]  # the world fills the width
    assert (passed & land).sum() > 10 and (passed & ~land).sum() > 10
    assert not passed[gale < 0.3].any()  # and nowhere outside the storm


WINTER_STORM = 98 * MINUTES_PER_DAY + 10 * 60  # with weather number 1 a blizzard blows over the north of seed 4


def test_in_the_window_a_blizzard_blows_while_the_game_waits():
    seconds = [0.0]
    screen = MapScreen(seed=4, weather_number=1, animate=True, real_time=lambda: seconds[0])
    screen.game.player_x, screen.game.player_y = 30, 17
    screen.walk(0, 0)  # no step; only lets the view follow the player
    screen.game.clock.minutes = WINTER_STORM
    screen._lit_minutes = float(WINTER_STORM)
    blizzard = screen._weather(screen.game.clock).blizzard > BLIZZARD_FROM
    assert blizzard.mean() > 0.1
    assert screen.game.weather_in_words == "Blizzard"
    first = map_cells(screen)
    seconds[0] += 1.0 / FRAMES_PER_SECOND
    second = map_cells(screen)
    assert (first["ch"] != second["ch"])[blizzard].mean() > 0.1
    assert (first["ch"] == second["ch"])[~blizzard].mean() > 0.9


# ----- The northern lights -----


def under_the_lights(world, weather: Weather, frame: int = 0) -> np.ndarray:
    """Draw the piece of map and let the northern lights of ``weather`` shine over it."""
    console = tcod.console.Console(WIDTH, HEIGHT, order="F")
    draw_world(console, world, *CAMERA, 0, 0, WIDTH, HEIGHT)
    paint_aurora(console, world, weather, *CAMERA, 0, 0, WIDTH, HEIGHT, frame)
    return console.rgb.copy()


def green(cells: np.ndarray) -> np.ndarray:
    """How much more green than red or blue the ground of every cell is."""
    colours = cells["bg"][..., :3].astype(float)
    return colours[..., 1] - np.maximum(colours[..., 0], colours[..., 2])


def violet(cells: np.ndarray) -> np.ndarray:
    """How much more blue than green the ground of every cell is."""
    colours = cells["bg"][..., :3].astype(float)
    return colours[..., 2] - colours[..., 1]


def test_the_northern_lights_hang_in_curtains_of_green_and_violet(world):
    clear = painted(world, weather_with())
    assert (under_the_lights(world, weather_with()) == clear).all()  # no lights: nothing changes
    north = np.zeros((WIDTH, HEIGHT))
    north[:, :14] = 1.0  # the lights over the top of the view
    lit_up = under_the_lights(world, weather_with(aurora=north))
    assert (lit_up["ch"] == clear["ch"]).all()  # light changes no character
    assert (lit_up[:, 14:] == clear[:, 14:]).all()  # ... and nothing outside itself
    # Where a curtain hangs the land takes its colour: green in most, violet in some.
    greener = (green(lit_up) - green(clear))[:, :14]
    more_violet = (violet(lit_up) - violet(clear))[:, :14]
    assert 0.08 < (greener > 25).mean() < 0.4
    assert 0.01 < (more_violet > 25).mean() < 0.2
    # Between two curtains the night is only a little darker, so the lights stand out.
    between = (greener < 12) & (more_violet < 12)
    assert between.mean() > 0.3
    assert brightness(lit_up)[:, :14][between].mean() < brightness(clear)[:, :14][between].mean()
    # Faint lights colour less than bright ones.
    faint = under_the_lights(world, weather_with(aurora=north * 0.3))
    assert ((green(faint) - green(clear))[:, :14] > 25).mean() < 0.3 * (greener > 25).mean()
    # The curtains sway while the game waits.
    assert (under_the_lights(world, weather_with(aurora=north), frame=45)["bg"] != lit_up["bg"]).any()


def test_rivers_and_passes_stay_in_sight_under_the_northern_lights(world):
    lines = line_cells(world)
    clear = painted(world, weather_with())
    lit_up = under_the_lights(world, weather_with(aurora=FULL), frame=10)
    change = np.abs(lit_up["fg"][..., :3].astype(float) - clear["fg"][..., :3]).sum(axis=-1)
    assert change[lines].mean() < 0.75 * change[~lines].mean()


def northern_screen(day: int, **options) -> MapScreen:
    """The map screen in the far north of seed 4, at ten in the evening of a winter day."""
    screen = MapScreen(seed=4, weather_number=1, **options)
    screen.game.player_x, screen.game.player_y = 26, 10
    screen.walk(0, 0)  # no step; only lets the view follow the player
    screen.game.clock.minutes = day * MINUTES_PER_DAY + 22 * 60
    screen._lit_minutes = float(screen.game.clock.minutes)
    return screen


def test_the_map_screen_shows_the_northern_lights_on_the_nights_that_have_them():
    winter = range(90, 120)
    bright = next(day for day in winter if aurora_tonight(1, day * 24 + 22.0) == 1.0)
    quiet = next(day for day in winter if aurora_tonight(1, day * 24 + 22.0) == 0.0)
    with_lights = northern_screen(bright)  # a screenshot shows them too, not only the window
    assert with_lights._weather(with_lights.game.clock).aurora.max() > 0.8
    assert with_lights.game.weather_in_words == "Northern lights"
    night = map_cells(with_lights)["bg"][..., :3].astype(float)
    assert (night[..., 1] > night[..., 2] + 5).sum() > 30  # green in a night that is blue everywhere
    without = northern_screen(quiet)
    assert without.game.weather_in_words != "Northern lights"
    night = map_cells(without)["bg"][..., :3].astype(float)
    # Without the lights a dark forest by a river may stay a hair green, but no more than a cell or two.
    assert (night[..., 1] > night[..., 2] + 5).sum() <= 2
    # In the window the curtains sway while the game waits.
    seconds = [0.0]
    window = northern_screen(bright, animate=True, real_time=lambda: seconds[0])
    first = map_cells(window)
    seconds[0] = 3.0
    assert (map_cells(window)["bg"] != first["bg"]).any()
