"""The weather on a local map.

A local map is one region of the world, and the weather of a region is one
weather: the same rain, snow, mist or storm over every cell of it. It is
painted with the same painters as on the world map (see weather_look.py),
up close: the rain falls over the trees, mist hangs between them, and in a
storm the gusts sweep over the forest.

Up close the rain also reaches the ground. Drops splash where they land.
The ground soaks up the rain (see game/wetness.py): it turns darker, and in
heavy rain small puddles fill up in its low spots, with rings where drops
fall in. When the rain stops the ground dries slowly: it lightens, and the
puddles shrink from their edges until the last one is gone. Under the
crowns the leaves keep dripping for a while.

As on the world map the weather is only a look for now. It does not yet
change what the player can see or do.
"""

import dataclasses

import numpy as np
import tcod.console

from pyreheart.game.weather import Weather
from pyreheart.local.local_map import Ground, LocalMap
from pyreheart.render.weather_look import RAIN_STROKES_FROM, paint_aurora, paint_lightning, paint_weather_on
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.world import World


# Up close the northern lights are wider and softer than on the world map:
# a glow in the sky over the trees, not curtains that cover them.
AURORA_SIZE = 4.0
AURORA_STRENGTH = 0.45


# --- rain on the ground ---
# Where puddles can lie: open ground, not under a crown.
PUDDLE_GROUND = (Ground.GRASS, Ground.UNDERGROWTH, Ground.MOSS, Ground.FLAGSTONE, Ground.RUBBLE)
PUDDLES_FROM = 0.45  # puddles start to fill at this wetness
PUDDLES_FULL = 0.95  # ... and are as big as they get here
# Puddles lie in the low spots: the higher this number, the fewer there are.
PUDDLE_LOWEST = 0.55  # where the first, smallest puddles form
PUDDLE_SPREAD = 0.22  # how much further the full puddles reach (about 7 in 100 cells)
PUDDLE_SIZE = 2.0  # cells: the size of the low spots
PUDDLE = np.array((58, 76, 106))
PUDDLE_SHINE = np.array((96, 116, 146))  # the sky in the water
PUDDLE_SHINE_MOST = 0.45
WET_GROUND_DARKER = 0.28  # soaked ground is this much darker
WET_TEXT_DARKER = 0.17
SPLASH = (("∙", 1.0), ("·", 0.6))  # a drop lands, then fades: two frames
RING = (("o", 0.85), ("°", 0.5))  # the same in a puddle
SPLASH_COLOUR = np.array((214, 230, 255))
SPLASHES = 0.06  # the share of open cells where a drop lands each frame, in pouring rain
DRIPS = 0.012  # ... where a drop falls from the leaves, under soaked crowns
DRIPS_FROM = 0.3  # the leaves drip once the wetness is above this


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
    wetness: float = 0.0,
) -> Weather:
    """Paint the weather of the region over a drawn piece of its local map.

    The arguments are those of ``draw_local``: call this right after it and
    before ``light_local``. ``wetness`` is how wet the ground is (see
    game/wetness.py). Returns the weather it painted, cell by cell, for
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
    source = (slice(camera_x, camera_x + shown_width), slice(camera_y, camera_y + shown_height))
    rain = 0.0 if bool(weather_of_region.snowing[0, 0]) else float(weather_of_region.rain[0, 0])
    _rain_on_the_ground(cells, local, source, columns, rows, rain, wetness, frame)
    return weather


def _rain_on_the_ground(cells, local, source, columns, rows, rain: float, wetness: float, frame: int):
    """Wet ground, puddles, splashes and drips, painted over the cells in place."""
    if wetness <= 0.0 and rain <= RAIN_STROKES_FROM:
        return
    text = cells["fg"][..., :3].astype(float)
    ground = cells["bg"][..., :3].astype(float)
    characters = cells["ch"]
    under_crown = local.canopy[source] >= 0
    open_ground = np.isin(local.ground[source], PUDDLE_GROUND) & ~under_crown

    # The ground darkens as it soaks up the rain (the crowns stay as they are).
    soaked = (~under_crown | np.isin(local.ground[source], (Ground.TRUNK,)))[..., np.newaxis]
    ground = np.where(soaked, ground * (1.0 - WET_GROUND_DARKER * wetness), ground)
    text = np.where(soaked, text * (1.0 - WET_TEXT_DARKER * wetness), text)

    # Puddles: the lowest spots fill first and dry up last.
    fill = np.clip((wetness - PUDDLES_FROM) / (PUDDLES_FULL - PUDDLES_FROM), 0.0, 1.0)
    puddles = np.zeros(open_ground.shape, dtype=bool)
    if fill > 0.0:
        seed = derive_seed(local.seed, "puddles")
        low = fractal_noise(columns / PUDDLE_SIZE, rows / PUDDLE_SIZE, seed, 2)
        low = low + 0.25 * (hash01(seed, columns, rows) - 0.5)
        puddles = open_ground & (low > PUDDLE_LOWEST - PUDDLE_SPREAD * fill)
        shine = (hash01(seed + 1, columns, rows) * PUDDLE_SHINE_MOST)[..., np.newaxis]
        ground = np.where(puddles[..., np.newaxis], PUDDLE + (PUDDLE_SHINE - PUDDLE) * shine, ground)
        characters[puddles & (characters != ord("/"))] = ord(" ")

    # Drops land: they splash on the ground and make rings in the puddles.
    # Under soaked crowns the leaves drip, also after the rain has stopped.
    pouring = np.clip(rain / 0.85, 0.0, 1.0) if rain > RAIN_STROKES_FROM else 0.0
    dripping = np.clip((wetness - DRIPS_FROM) / (1.0 - DRIPS_FROM), 0.0, 1.0)
    chance = np.where(open_ground, SPLASHES * pouring, 0.0)
    chance = np.where(under_crown & (local.ground[source] != Ground.TRUNK), DRIPS * dripping, chance)
    free = characters != ord("/")
    for age in (1, 0):
        lands = free & (hash01(derive_seed(local.seed, "drops"), columns, rows, frame - age) < chance)
        for where, marks in ((lands & ~puddles, SPLASH), (lands & puddles, RING)):
            mark, strength = marks[age]
            characters[where] = ord(mark)
            text[where] = ground[where] + (SPLASH_COLOUR - ground[where]) * strength

    cells["fg"][..., :3] = np.clip(text, 0, 255).astype(np.uint8)
    cells["bg"][..., :3] = np.clip(ground, 0, 255).astype(np.uint8)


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
