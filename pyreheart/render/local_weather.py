"""The weather on a local map.

A local map is one region of the world, and the weather of a region is one
weather: the same rain, snow, mist or storm over every cell of it. It is
painted with the same painters as on the world map (see weather_look.py),
up close: the rain falls over the trees, mist hangs between them, and in a
storm the gusts sweep over the forest.

As on the world map the weather is only a look for now. It does not yet
change what the player can see or do.
"""

import dataclasses

import numpy as np
import tcod.console

from pyreheart.game.weather import Weather
from pyreheart.local.local_map import LocalMap
from pyreheart.render.weather_look import paint_aurora, paint_lightning, paint_weather_on
from pyreheart.worldgen.world import World


# Up close the northern lights are wider and softer than on the world map:
# a glow in the sky over the trees, not curtains that cover them.
AURORA_SIZE = 4.0
AURORA_STRENGTH = 0.45


def weather_over(weather_of_region: Weather, width: int, height: int) -> Weather:
    """Spread the weather of one region (grids of 1 x 1) over width x height cells."""
    spread = {
        field.name: np.broadcast_to(getattr(weather_of_region, field.name)[:1, :1], (width, height)).copy()
        for field in dataclasses.fields(Weather)
    }
    return Weather(**spread)


def paint_local_weather(
    console: tcod.console.Console,
    world: World,
    local: LocalMap,
    weather_of_region: Weather,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    frame: int = 0,
) -> Weather:
    """Paint the weather of the region over a drawn piece of its local map.

    The arguments are those of ``draw_local``: call this right after it and
    before ``light_local``. Returns the weather it painted, cell by cell, for
    ``paint_local_sky_lights``.
    """
    shown_width = min(width, local.width - camera_x)
    shown_height = min(height, local.height - camera_y)
    weather = weather_over(weather_of_region, shown_width, shown_height)
    cells = console.rgb[x : x + shown_width, y : y + shown_height]
    columns, rows = _places(camera_x, camera_y, shown_width, shown_height)
    # No line has to stay clear of the weather, and there is no sea: a brook
    # is too small for waves.
    nothing = np.zeros((shown_width, shown_height), dtype=bool)
    paint_weather_on(cells, weather, columns, rows, nothing, nothing, frame)
    return weather


def paint_local_sky_lights(
    console: tcod.console.Console,
    world: World,
    weather: Weather,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    frame: int,
    flashes: bool,
) -> None:
    """Paint the lights in the sky over a local map: the northern lights and lightning.

    Call this after ``light_local``: they are bright in the dark. ``weather``
    is what ``paint_local_weather`` returned. ``flashes`` is False for a
    screenshot, which shows a thunderstorm without a flash.
    """
    width, height = weather.cloud.shape
    paint_aurora(
        console, world, weather, camera_x, camera_y, x, y, width, height, frame,
        lines=np.zeros((width, height), dtype=bool), size=AURORA_SIZE, strength=AURORA_STRENGTH,
    )  # fmt: skip
    if flashes:
        paint_lightning(console, weather, x, y, width, height, frame)


def _places(camera_x: int, camera_y: int, width: int, height: int):
    columns = camera_x + np.arange(width)[:, np.newaxis] + np.zeros((1, height), dtype=int)
    rows = camera_y + np.arange(height)[np.newaxis, :] + np.zeros((width, 1), dtype=int)
    return columns, rows
