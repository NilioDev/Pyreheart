"""Draws the world map onto a console.

This is a working version with three views of the same world:

- "height": sea, plains, hills and mountains.
- "temperature": the land coloured from cold (white, blue) to hot (red).
- "rainfall": the land coloured from dry (sand) to wet (deep green, teal).

Rivers and lakes are drawn on top in every view. A river is a line that runs
from region to region without a break.

The real look of the world map (biomes, shading, colour variation) comes in a
later step and will replace the colours chosen here.
"""

import numpy as np
import tcod.console

from pyreheart.worldgen.water import DIRECTIONS, NO_FLOW
from pyreheart.worldgen.world import HILL_LEVEL, MOUNTAIN_LEVEL, World

PEAK_LEVEL = 0.8  # mountains from here up are drawn as snowy peaks

# (character, text colour, background colour) for each kind of terrain.
DEEP_SEA = ("≈", (22, 42, 92), (12, 26, 66))
SEA = ("≈", (30, 56, 112), (18, 38, 86))
SHALLOWS = ("~", (44, 78, 138), (26, 52, 106))
PLAINS = (".", (58, 104, 54), (30, 66, 34))
HILLS = ("∩", (128, 126, 78), (46, 70, 36))
MOUNTAINS = ("▲", (150, 150, 156), (62, 60, 58))
PEAKS = ("▲", (240, 240, 245), (92, 90, 92))
LAKE = ("~", (120, 170, 225), (44, 92, 158))

RIVER_COLOUR = (96, 160, 232)
GREAT_RIVER_COLOUR = (170, 214, 250)
GREAT_RIVER_FLOW = 60.0  # rivers that carry at least this much water are drawn brighter

# The line character for a river, by the sides of the region it touches.
# The key adds up 1 for north, 2 for east, 4 for south and 8 for west.
RIVER_CHARACTERS = {
    1: "│", 4: "│", 5: "│",
    2: "─", 8: "─", 10: "─",
    3: "└", 9: "┘", 6: "┌", 12: "┐",
    7: "├", 13: "┤", 14: "┬", 11: "┴",
    15: "┼",
}  # fmt: skip

# What lies beyond the edge of the world map: open sea, as far as the eye
# can see. It looks the same as deep sea, so the edge of the world is invisible.
OUTSIDE_WORLD = DEEP_SEA


# Colour scales as (value, colour) pairs; colours in between are blended.
TEMPERATURE_COLOURS = [
    (-25.0, (235, 240, 250)),
    (-10.0, (150, 185, 235)),
    (0.0, (70, 130, 200)),
    (8.0, (60, 150, 110)),
    (15.0, (120, 170, 60)),
    (21.0, (215, 190, 60)),
    (27.0, (205, 80, 45)),
]
RAINFALL_COLOURS = [
    (0.0, (214, 190, 130)),
    (250.0, (190, 175, 100)),
    (500.0, (140, 160, 70)),
    (1000.0, (60, 130, 60)),
    (1700.0, (25, 105, 95)),
    (2600.0, (20, 70, 130)),
]

VIEWS = ("height", "temperature", "rainfall")


def colour_scale(stops: list[tuple[float, tuple[int, int, int]]], values: np.ndarray) -> np.ndarray:
    """Turn a grid of values into a grid of colours, blending between the stops."""
    values = np.asarray(values, dtype=np.float64)
    colours = np.empty((*values.shape, 3), dtype=np.float64)
    colours[...] = stops[0][1]
    for (low, low_colour), (high, high_colour) in zip(stops, stops[1:]):
        share = np.clip((values - low) / (high - low), 0.0, 1.0)[..., np.newaxis]
        blend = np.asarray(low_colour) + (np.asarray(high_colour) - np.asarray(low_colour)) * share
        colours = np.where((values >= low)[..., np.newaxis], blend, colours)
    return np.round(colours).astype(np.uint8)


def terrain_cells(world: World, view: str = "height") -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the character, text colour and background colour of every region.

    All three are grids indexed [x, y], just like the world itself.
    """
    height = world.elevation
    characters = np.zeros(height.shape, dtype=np.int32)
    foreground = np.zeros((*height.shape, 3), dtype=np.uint8)
    background = np.zeros((*height.shape, 3), dtype=np.uint8)

    # Each rule paints over the ones before it, from the deepest sea up.
    rules = [
        (height <= 0.0, DEEP_SEA),
        (height > -0.45, SEA),
        (height > -0.17, SHALLOWS),
        (height > 0.0, PLAINS),
        (height >= HILL_LEVEL, HILLS),
        (height >= MOUNTAIN_LEVEL, MOUNTAINS),
        (height >= PEAK_LEVEL, PEAKS),
    ]
    for where, (character, text_colour, back_colour) in rules:
        characters[where] = ord(character)
        foreground[where] = text_colour
        background[where] = back_colour

    if view != "height":
        # Keep the sea and the terrain characters, but colour the land by
        # the chosen measure. The characters become a darker shade of it.
        values = world.temperature if view == "temperature" else world.rainfall
        stops = TEMPERATURE_COLOURS if view == "temperature" else RAINFALL_COLOURS
        land = world.land
        colours = colour_scale(stops, values)
        background[land] = colours[land]
        foreground[land] = (colours[land] * 0.7).astype(np.uint8)

    # Water lies on top of the land in every view.
    lake_character, lake_text_colour, lake_back_colour = LAKE
    characters[world.lake] = ord(lake_character)
    foreground[world.lake] = lake_text_colour
    background[world.lake] = lake_back_colour
    sides = river_sides(world)
    for x, y in zip(*np.nonzero(world.river)):
        characters[x, y] = ord(RIVER_CHARACTERS[int(sides[x, y])])
        great = world.flow[x, y] >= GREAT_RIVER_FLOW
        foreground[x, y] = GREAT_RIVER_COLOUR if great else RIVER_COLOUR
    return characters, foreground, background


def river_sides(world: World) -> np.ndarray:
    """Return for every river region which of its sides the river touches.

    A river touches the side where its water leaves, and every side where a
    river or a lake flows in. The answer adds up 1 for north, 2 for east,
    4 for south and 8 for west, which is the key of RIVER_CHARACTERS.
    """
    sides = np.zeros(world.river.shape, dtype=np.int8)
    wet = world.river | world.lake
    for x, y in zip(*np.nonzero(wet)):
        direction = int(world.downstream[x, y])
        if direction == NO_FLOW:
            continue
        if world.river[x, y]:
            sides[x, y] |= 1 << direction
        # The region the water flows into is touched on the opposite side.
        step_x, step_y = DIRECTIONS[direction]
        next_x, next_y = x + step_x, y + step_y
        if 0 <= next_x < world.width and 0 <= next_y < world.height and world.river[next_x, next_y]:
            sides[next_x, next_y] |= 1 << ((direction + 2) % 4)
    return sides


def draw_world(
    console: tcod.console.Console,
    world: World,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    view: str = "height",
) -> None:
    """Draw a part of the world into a rectangle of the console.

    ``camera_x`` and ``camera_y`` say which region is shown in the top-left
    corner of the rectangle. ``x``, ``y``, ``width`` and ``height`` say where
    the rectangle is on the console. Beyond the world lies open sea.
    """
    character, text_colour, back_colour = OUTSIDE_WORLD
    console.draw_rect(x, y, width, height, ord(character), fg=text_colour, bg=back_colour)

    # Work out which regions are both inside the world and inside the rectangle.
    first_x = max(camera_x, 0)
    first_y = max(camera_y, 0)
    last_x = min(camera_x + width, world.width)
    last_y = min(camera_y + height, world.height)
    if first_x >= last_x or first_y >= last_y:
        return

    characters, foreground, background = terrain_cells(world, view)
    on_screen = console.rgb[
        x + first_x - camera_x : x + last_x - camera_x,
        y + first_y - camera_y : y + last_y - camera_y,
    ]
    on_screen["ch"] = characters[first_x:last_x, first_y:last_y]
    on_screen["fg"] = foreground[first_x:last_x, first_y:last_y]
    on_screen["bg"] = background[first_x:last_x, first_y:last_y]


def camera_for(world_size: int, view_size: int, focus: int) -> int:
    """Return where the view starts along one direction (x or y).

    The view is centred on ``focus``, but it never slides past the edge of
    the world. A world smaller than the view is centred in it.
    """
    if world_size <= view_size:
        return -((view_size - world_size) // 2)
    return min(max(focus - view_size // 2, 0), world_size - view_size)


def describe_terrain(world: World, x: int, y: int) -> str:
    """Return a short name for the terrain of one region, for the info panel."""
    height = float(world.elevation[x, y])
    if world.lake[x, y]:
        return "Lake"
    if world.river[x, y]:
        return f"{_land_name(height)}, river"
    return _land_name(height)


def _land_name(height: float) -> str:
    """Return the name of the terrain at a height."""
    if height <= -0.45:
        return "Deep sea"
    if height <= -0.17:
        return "Sea"
    if height <= 0.0:
        return "Shallows"
    if height < HILL_LEVEL:
        return "Plains"
    if height < MOUNTAIN_LEVEL:
        return "Hills"
    if height < PEAK_LEVEL:
        return "Mountains"
    return "High peaks"
