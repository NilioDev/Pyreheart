"""Tests for day and night on the map: how light it is, and what it does to colours."""

import numpy as np
import pytest

from pyreheart.game.clock import MINUTES_PER_DAY, MINUTES_PER_HOUR, MINUTES_PER_YEAR, Clock
from pyreheart.game.sun import sunlight
from pyreheart.render.light import light_of_cells, lit
from pyreheart.ui.map_screen import JOURNEY_PANEL, MESSAGES_AREA, PLAYER_TEXT, MapScreen
from pyreheart.ui.map_screen import MAP_AREA as WHOLE_MAP
from pyreheart.ui.panels import Rect

# The light of the map is measured below the messages, which stand over its top rows.
MAP_AREA = Rect(WHOLE_MAP.x, MESSAGES_AREA.height, WHOLE_MAP.width, WHOLE_MAP.height - MESSAGES_AREA.height)
from pyreheart.ui.panels import new_console

MIDSUMMER, MIDWINTER = 0.375, 0.875


def clock_at(hour: float, year_phase: float = 0.125) -> Clock:
    """A clock at an hour of the day, in the day that starts at this phase of the year."""
    day = round(year_phase * MINUTES_PER_YEAR / MINUTES_PER_DAY)
    return Clock(day * MINUTES_PER_DAY + round(hour * MINUTES_PER_HOUR))


def one(value: float) -> np.ndarray:
    return np.array([value])


GREEN = np.array([[60, 140, 50]], dtype=np.uint8)


def test_full_daylight_leaves_colours_alone():
    assert (lit(GREEN, daylight=one(1.0), glow=one(0.0)) == GREEN).all()


def test_night_is_darker_bluer_and_greyer():
    red, green, blue = (int(value) for value in lit(GREEN, daylight=one(0.0), glow=one(0.0))[0])
    assert red < 60 and green < 140  # darker
    assert blue / green > 50 / 140  # the blue share went up
    assert green - red < 140 - 60  # less colour: red and green moved towards each other
    assert green > 55  # ... but not black: the night stays readable


def test_low_sun_makes_colours_warmer():
    red, green, blue = (int(value) for value in lit(GREEN, daylight=one(1.0), glow=one(1.0))[0])
    assert red > 60 and blue < 50


def test_noon_is_day_and_midnight_is_night_everywhere():
    latitude, eastness = np.meshgrid(np.linspace(0, 1, 9), np.linspace(0, 1, 9))
    for warmth in (-1.0, 0.0, 1.0):
        daylight, _ = sunlight(12.0, latitude, eastness, warmth)
        assert (daylight > 0.95).all()
        daylight, glow = sunlight(0.0, latitude, eastness, warmth)
        assert (daylight < 0.05).all() and (glow == 0.0).all()


def test_morning_comes_from_the_east():
    eastness = np.linspace(0.0, 1.0, 9)
    daylight, glow = sunlight(6.0, np.full(9, 0.3), eastness, warmth=0.0)
    assert (np.diff(daylight) > 0).all()  # every step east is lighter
    assert glow.max() > 0.5  # and the low sun glows


def test_the_polar_summer_evening_is_light_and_the_polar_winter_afternoon_dark():
    latitude = np.array([0.0, 1.0])  # the warm south and the pole
    middle = np.full(2, 0.5)
    summer, _ = sunlight(21.0, latitude, middle, warmth=1.0)
    assert summer[0] < 0.05 and summer[1] > 0.6
    winter, _ = sunlight(16.0, latitude, middle, warmth=-1.0)
    assert winter[0] > 0.9 and winter[1] < 0.1


def test_light_reaches_beyond_the_edge_of_the_world():
    screen = MapScreen(seed=1, weather_number=1)
    world = screen.world
    # A view that starts west of the world and ends east of it.
    daylight, _ = light_of_cells(world, -8, 0, world.width + 16, 10, clock_at(6.0))
    assert daylight.shape == (world.width + 16, 10)
    assert (np.diff(daylight[:, 5]) >= 0).all() and daylight[0, 5] < daylight[-1, 5]


@pytest.fixture
def screen():
    return MapScreen(seed=1, weather_number=1)


def drawn(screen, hour: float, year_phase: float = 0.125):
    screen.game.clock = clock_at(hour, year_phase)
    console = new_console()
    screen.draw(console)
    return console


def brightness(console, rect) -> float:
    cells = console.rgb[rect.x : rect.x + rect.width, rect.y : rect.y + rect.height]
    return float(cells["bg"].astype(float).mean())


def test_the_map_is_dark_at_night_and_the_bar_is_not(screen):
    day, night = drawn(screen, 12.0), drawn(screen, 0.0)
    assert brightness(night, MAP_AREA) < 0.6 * brightness(day, MAP_AREA)
    assert brightness(night, JOURNEY_PANEL) == brightness(day, JOURNEY_PANEL)
    # The player stays as bright as by day.
    cell = (
        WHOLE_MAP.x + screen.game.player_x - screen.camera_x,
        WHOLE_MAP.y + screen.game.player_y - screen.camera_y,
    )
    assert tuple(night.rgb["fg"][cell]) == PLAYER_TEXT


def test_the_chart_views_keep_their_colours_at_night(screen):
    for view in ("height", "temperature", "rainfall"):
        screen.view = view
        assert brightness(drawn(screen, 0.0), MAP_AREA) == brightness(drawn(screen, 12.0), MAP_AREA)


def test_in_the_window_the_light_glides_to_the_new_hour():
    seconds = [0.0]
    screen = MapScreen(seed=1, weather_number=1, animate=True, real_time=lambda: seconds[0])
    game = screen.game
    game.clock.minutes = 12 * 60
    console = new_console()
    screen.draw(console)  # the light has arrived at noon
    noon = brightness(console, MAP_AREA)
    for _ in range(10):
        screen.wait()  # ten hours later it is night
    screen.draw(console)
    assert brightness(console, MAP_AREA) == noon  # no time to glide yet: still the light of noon
    seen = []
    for _ in range(120):
        seconds[0] += 1 / 30  # the window draws thirty times a second
        screen.draw(console)
        seen.append(brightness(console, MAP_AREA))
    # After a tenth of a second the light is on its way: no longer noon, not yet night.
    assert seen[3] != noon and seen[3] > seen[-1]
    assert seen[-1] < 0.7 * noon
    # After four seconds the light is that of the game clock: the same as without gliding.
    still = MapScreen(seed=1, weather_number=1)
    still.game.clock.minutes = game.clock.minutes
    still.draw(arrived := new_console())
    assert seen[-1] == brightness(arrived, MAP_AREA)


def test_running_over_the_map_does_not_make_the_light_flash():
    seconds = [0.0]
    screen = MapScreen(seed=1, weather_number=1, animate=True, real_time=lambda: seconds[0])
    screen.game.clock.minutes = 12 * 60
    console = new_console()
    screen.draw(console)
    seen = []
    for frame in range(30 * 6):  # six seconds at thirty frames a second
        if frame % 5 == 0:
            for _ in range(5):
                screen.wait()  # five hours go by, six times a second: more than a day a second
        seconds[0] += 1 / 30
        screen.draw(console)
        seen.append(brightness(console, MAP_AREA))
    assert screen.game.clock.day >= 8  # a week went by in those six seconds
    # ... but on the map night fell only twice, not seven times.
    dark = [value < 0.75 * seen[0] for value in seen]
    nightfalls = sum(1 for before, after in zip(dark, dark[1:]) if after and not before)
    assert 1 <= nightfalls <= 2
    # And the light never jumps: from frame to frame it changes only a little.
    assert max(abs(after - before) for before, after in zip(seen, seen[1:])) < 0.08 * seen[0]


def test_a_screenshot_shows_the_light_of_the_moment_at_once(screen):
    night = drawn(screen, 0.0)
    screen.game.clock.minutes = 12 * 60
    screen.draw(day := new_console())
    assert brightness(day, MAP_AREA) > 1.5 * brightness(night, MAP_AREA)
