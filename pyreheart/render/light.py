"""Day and night on the map: the light of the sun changes every colour.

The world itself keeps its daytime colours. Just before a frame is shown,
this module changes the colours of the map area to the light of the moment:

- At night the land loses part of its colour and turns blue, like a clear
  night under the moon. It stays readable: rivers, mountains and coasts can
  still be told apart.
- Around sunrise and sunset the low sun gives everything a warm orange glow.
- Every cell gets its own light, so the morning visibly travels over the map
  from east to west, and the far north has long summer days and long winter
  nights.

Only the map is lit. The player and the bar at the bottom always stay bright.
"""

import numpy as np
import tcod.console

from pyreheart.game.clock import Clock
from pyreheart.game.sun import sunlight, warmth_of_year
from pyreheart.worldgen.world import World

# Colours are multiplied by these (red, green, blue) amounts.
NIGHT_TINT = np.array((0.42, 0.49, 0.76))  # the deepest night: darker and blue
NIGHT_GREY = 0.25  # the share of its colour the land loses at night
GLOW_TINT = np.array((1.20, 0.90, 0.62))  # the low sun: more red, less blue
GREY_WEIGHTS = np.array((0.30, 0.59, 0.11))  # how bright the eye finds red, green and blue


def lit(colours: np.ndarray, daylight: np.ndarray, glow: np.ndarray) -> np.ndarray:
    """Return colours as they look in this light.

    ``colours`` has one (red, green, blue) per cell; ``daylight`` and
    ``glow`` have one number per cell (see ``sunlight`` in game/sun.py).
    """
    colours = colours.astype(float)
    dark = 1.0 - daylight[..., np.newaxis]
    # Moonlight has little colour: fade towards grey first, then towards blue.
    brightness = (colours * GREY_WEIGHTS).sum(axis=-1, keepdims=True)
    colours = colours + (brightness - colours) * NIGHT_GREY * dark
    colours = colours * (1.0 + (NIGHT_TINT - 1.0) * dark)
    # The low sun warms what it still reaches.
    warm = glow[..., np.newaxis] * (0.25 + 0.75 * daylight[..., np.newaxis])
    colours = colours * (1.0 + (GLOW_TINT - 1.0) * warm)
    return np.clip(colours, 0, 255).astype(np.uint8)


def light_of_cells(
    world: World, camera_x: int, camera_y: int, width: int, height: int, clock: Clock
) -> tuple[np.ndarray, np.ndarray]:
    """Return (daylight, glow) for every cell of a view on the world.

    The view may reach beyond the edge of the world: the open sea out there
    gets the light of its own place, so night does not stop at the map edge.
    """
    columns = (np.arange(width) + camera_x)[:, np.newaxis]
    rows = (np.arange(height) + camera_y)[np.newaxis, :]
    towards_south = (rows + 0.5) / world.height
    latitude = 1.0 - towards_south if world.pole == "north" else towards_south
    latitude = np.clip(latitude, 0.0, 1.0) + 0.0 * columns
    eastness = (columns + 0.5) / world.width + 0.0 * rows
    return sunlight(clock.hours, latitude, eastness, warmth_of_year(clock.year_phase))


def light_the_map(
    console: tcod.console.Console,
    world: World,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    clock: Clock,
) -> None:
    """Change the colours of a drawn piece of map to the light of the moment.

    The arguments are those of ``draw_world``: call this right after it.
    """
    daylight, glow = light_of_cells(world, camera_x, camera_y, width, height, clock)
    cells = console.rgb[x : x + width, y : y + height]
    cells["fg"][..., :3] = lit(cells["fg"][..., :3], daylight, glow)
    cells["bg"][..., :3] = lit(cells["bg"][..., :3], daylight, glow)
