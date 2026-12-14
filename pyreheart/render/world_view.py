"""Draws the world map onto a console.

This is a working version with four views of the same world:

- "biome": the map itself, every kind of landscape in its own colours.
- "height": sea, plains, hills and mountains.
- "temperature": the land coloured from cold (white, blue) to hot (red).
- "rainfall": the land coloured from dry (sand) to wet (deep green, teal).

Rivers and lakes are drawn on top in every view. A river is a line that runs
from region to region without a break. A mountain pass is drawn the same
way, as a piece of road through the mountains, also in every view.

Slopes are shaded: land that faces the light is a little lighter and land
that faces away from it a little darker, which gives mountains and valleys
their relief.

A last step keeps the map calm: the colours are softened a little and the
characters fade partly into their ground, so that forests, plains and the sea
read as quiet areas. Rivers and mountains stay crisp.
"""

import numpy as np
import tcod.console

from pyreheart.game.seasons import sea_ice_now, world_in_season
from pyreheart.render.season_look import paint_season
from pyreheart.worldgen.biomes import BIOME_NAMES, Biome
from pyreheart.worldgen.generator import sea_ice_beyond
from pyreheart.worldgen.noise import hash01
from pyreheart.worldgen.passes import WATER_BIOMES, mountain_wall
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
# A pass through the mountains is a piece of road: a line in the colour of a
# trodden path, on ground a little warmer than the grey rock beside it. The
# line itself comes from LINE_CHARACTERS, like a river.
ROAD_COLOUR = (226, 204, 150)
PASS_GROUND = (84, 74, 60)

RIVER_COLOUR = (96, 160, 232)
GREAT_RIVER_COLOUR = (170, 214, 250)
GREAT_RIVER_FLOW = 60.0  # rivers that carry at least this much water are drawn brighter

# The line character for a river or a road, by the sides of the region it
# touches. The key adds up 1 for north, 2 for east, 4 for south and 8 for west.
LINE_CHARACTERS = {
    1: "│", 4: "│", 5: "│",
    2: "─", 8: "─", 10: "─",
    3: "└", 9: "┘", 6: "┌", 12: "┐",
    7: "├", 13: "┤", 14: "┬", 11: "┴",
    15: "┼",
}  # fmt: skip

# What lies beyond the edge of the world map: open sea, as far as the eye
# can see. It looks the same as deep sea, and near the pole the pack ice runs
# on into it, so the edge of the world is invisible.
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

VIEWS = ("biome", "height", "temperature", "rainfall")

# The look of every biome: (characters, text colour, background colour).
# A region gets one of the characters, so a forest is not one flat block;
# a character that is listed twice is used twice as often.
BIOME_LOOK = {
    Biome.PACK_ICE: ("░░▒", (226, 238, 248), (84, 122, 168)),
    Biome.FROZEN_LAKE: ("──═", (228, 240, 250), (150, 186, 214)),
    Biome.ICE_SHEET: ("  ·", (196, 210, 230), (226, 232, 242)),
    Biome.GLACIER: ("∩", (250, 252, 255), (176, 200, 228)),
    Biome.POLAR_BARRENS: (":·.", (158, 158, 160), (100, 102, 108)),
    Biome.TUNDRA: ('"·,', (158, 168, 126), (98, 110, 94)),
    Biome.FROZEN_BOG: ('~"', (158, 184, 190), (72, 96, 106)),
    Biome.TAIGA: ("↑↑♠", (46, 104, 80), (24, 58, 50)),
    Biome.COLD_STEPPE: ('"·', (176, 170, 124), (106, 106, 78)),
    Biome.BOG: ('~"τ', (120, 128, 76), (58, 64, 46)),
    Biome.ALPINE_MEADOW: ("∩", (146, 174, 108), (72, 100, 66)),
    Biome.GRASSLAND: ('."', (98, 158, 66), (46, 96, 42)),
    Biome.STEPPE: ('"·', (190, 180, 96), (116, 112, 58)),
    Biome.FOREST: ("♣♠", (48, 134, 52), (24, 74, 32)),
    Biome.DEEP_FOREST: ("♣♠♣", (26, 100, 44), (12, 50, 26)),
    Biome.MARSH: ('"~', (98, 158, 118), (38, 78, 66)),
    Biome.DESERT: ("·∙.", (236, 212, 138), (194, 164, 96)),
    Biome.SCRUBLAND: ('τ"·', (186, 158, 90), (140, 106, 64)),
    Biome.SAVANNA: ('"τ"', (198, 188, 76), (122, 130, 50)),
    Biome.JUNGLE: ("♠♣¶", (36, 176, 66), (10, 84, 32)),
    Biome.SWAMP: ('♣~"', (66, 138, 86), (20, 62, 50)),
    Biome.MOUNTAINS: ("▲", (150, 150, 156), (62, 60, 58)),
    Biome.SNOW_PEAKS: ("▲", (240, 240, 245), (92, 90, 92)),
    Biome.MANGROVE: ("♣≈♣", (58, 132, 84), (22, 70, 70)),
    Biome.MAQUIS: ('♠τ"', (124, 140, 70), (92, 92, 50)),
    Biome.HEATH: ('"∙"', (150, 104, 140), (76, 62, 66)),
}
# The kinds of forest (Character in local/landscape.py, by number), each with its own signs and tint on the
# map: a light hint of what lies there. Signs "" keep the signs of the biome.
FOREST_SIGNS = {0: "", 1: "↑♠↑", 2: "♣τ♣", 3: '♣""', 4: "♣"}
FOREST_TINTS = {
    0: (1.0, 1.0, 1.0),  # mixed forest
    1: (0.78, 0.9, 1.05),  # pine ridge: cooler
    2: (0.74, 0.98, 1.22),  # wet hollow: bluer
    3: (1.3, 1.2, 0.74),  # open wood: lighter and yellower
    4: (0.6, 0.66, 0.7),  # ancient forest: dark
}
# Biomes that keep their own character on high ground.
OWN_RELIEF = (Biome.GLACIER, Biome.ALPINE_MEADOW, Biome.MOUNTAINS, Biome.SNOW_PEAKS)
COLOUR_VARIATION = 0.07  # how much lighter or darker one region can be than the next

# Keeping the map calm (see ``calm_colours``).
COLOUR_STRENGTH = 0.82  # 1.0 leaves the colours as they are, 0.0 makes them grey
CHARACTER_FADE = 0.45  # how far a character fades into its ground: 0.0 not, 1.0 gone
GREY_WEIGHTS = (0.30, 0.59, 0.11)  # how much red, green and blue add to brightness

# Slope shading. The light comes from the north-west, the usual choice on maps.
SHADE_PER_RISE = 1.6  # how much lighter a region gets for each step the land rises
STRONGEST_SHADE = 0.26  # a slope is never lightened or darkened by more than this share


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


def calm_colours(
    foreground: np.ndarray, background: np.ndarray, crisp: np.ndarray | None = None
) -> tuple[np.ndarray, np.ndarray]:
    """Return the text and background colours in their calm, final form.

    Two things happen. The colours lose a little of their strength, by moving
    each one a step towards the grey of the same brightness. And the
    characters fade partly into their ground, so thousands of small
    characters do not all shout at once. Where ``crisp`` is True (rivers and
    mountains) the characters keep their full contrast.

    This is the last step for everything on the map, also for the sea beyond
    its edge, so that the two always match.
    """
    text = np.asarray(foreground, dtype=np.float64)
    ground = np.asarray(background, dtype=np.float64)
    faded = text * (1.0 - CHARACTER_FADE) + ground * CHARACTER_FADE
    if crisp is not None:
        faded = np.where(crisp[..., np.newaxis], text, faded)
    return _softened(faded), _softened(ground)


def _softened(colours: np.ndarray) -> np.ndarray:
    """Move colours towards grey of the same brightness, by COLOUR_STRENGTH."""
    grey = (colours @ np.array(GREY_WEIGHTS))[..., np.newaxis]
    softened = grey + (colours - grey) * COLOUR_STRENGTH
    return np.clip(np.round(softened), 0, 255).astype(np.uint8)


def slope_shade(elevation: np.ndarray) -> np.ndarray:
    """Return how light every region is drawn: 1.0 is flat, above 1.0 is lit.

    The light comes from the north-west. Where the land rises towards the
    south-east, the slope faces the light and is drawn lighter; where it
    falls, the slope lies in the shade and is drawn darker. The sea is flat.
    """
    ground = np.maximum(elevation, 0.0)
    # Copy the border outwards so the regions on the edge have neighbours too.
    padded = np.pad(ground, 1, mode="edge")
    rise_east = padded[2:, 1:-1] - padded[:-2, 1:-1]
    rise_south = padded[1:-1, 2:] - padded[1:-1, :-2]
    rise = (rise_east + rise_south) / 2.0
    return 1.0 + np.clip(rise * SHADE_PER_RISE, -STRONGEST_SHADE, STRONGEST_SHADE)


def terrain_cells(
    world: World, view: str = "biome", year_phase: float | None = None
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the character, text colour and background colour of every region.

    All three are grids indexed [x, y], just like the world itself.

    ``year_phase`` is the time of year (see ``Clock.year_phase``). With it,
    the biome view shows the season: snow where it freezes, plants in the
    colours of the season, and ice on the water where it is cold enough.
    Without it, the world looks as on an average summer day. The chart views
    never change with the season.
    """
    if view == "biome" and year_phase is not None:
        world = world_in_season(world, year_phase)  # the water of this time of year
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

    if view == "biome":
        _paint_biomes(world, characters, foreground, background)
    elif view != "height":
        # Keep the sea and the terrain characters, but colour the land by
        # the chosen measure. The characters become a darker shade of it.
        values = world.temperature if view == "temperature" else world.rainfall
        stops = TEMPERATURE_COLOURS if view == "temperature" else RAINFALL_COLOURS
        land = world.land
        colours = colour_scale(stops, values)
        background[land] = colours[land]
        foreground[land] = (colours[land] * 0.7).astype(np.uint8)

    if view in ("biome", "height"):
        # Slopes that face the light are lighter, slopes in the shade darker.
        land = world.land
        shade = slope_shade(world.elevation)[land][:, np.newaxis]
        foreground[land] = np.clip(foreground[land] * shade, 0, 255)
        background[land] = np.clip(background[land] * shade, 0, 255)

    # A pass shows as a road through the mountains in every view.
    road = pass_sides(world)
    for x, y in zip(*np.nonzero(world.mountain_pass)):
        characters[x, y] = ord(LINE_CHARACTERS[int(road[x, y])])
    foreground[world.mountain_pass] = ROAD_COLOUR
    background[world.mountain_pass] = PASS_GROUND

    # Water lies on top of the land in every view.
    lake_character, lake_text_colour, lake_back_colour = LAKE
    open_lake = world.lake
    if view == "biome":
        open_lake = world.lake & (world.biome != int(Biome.FROZEN_LAKE))  # ice has its own look
    characters[open_lake] = ord(lake_character)
    foreground[open_lake] = lake_text_colour
    background[open_lake] = lake_back_colour
    sides = river_sides(world)
    for x, y in zip(*np.nonzero(world.river)):
        characters[x, y] = ord(LINE_CHARACTERS[int(sides[x, y])])
        great = world.flow[x, y] >= GREAT_RIVER_FLOW
        foreground[x, y] = GREAT_RIVER_COLOUR if great else RIVER_COLOUR

    if view == "biome" and year_phase is not None:
        foreground, background = paint_season(world, year_phase, foreground, background)

    # Rivers and mountains keep their full contrast; everything else is calmed.
    crisp = world.river | (height >= MOUNTAIN_LEVEL)
    foreground, background = calm_colours(foreground, background, crisp)
    return characters, foreground, background


def _paint_biomes(
    world: World, characters: np.ndarray, foreground: np.ndarray, background: np.ndarray
) -> None:
    """Give every region the look of its biome, in place."""
    xs = np.arange(world.width)[:, np.newaxis]
    ys = np.arange(world.height)[np.newaxis, :]
    # Two fixed random numbers per region: one picks the character, one the
    # shade. They only depend on the position, so the map never flickers.
    pick = hash01(101, xs, ys)
    shade = 1.0 + COLOUR_VARIATION * (2.0 * hash01(202, xs, ys) - 1.0)
    hills = (world.elevation >= HILL_LEVEL) & (world.elevation < MOUNTAIN_LEVEL)

    for biome, (choices, text_colour, back_colour) in BIOME_LOOK.items():
        where = world.biome == int(biome)
        if not where.any():
            continue
        codes = np.array([ord(choice) for choice in choices])
        characters[where] = codes[(pick[where] * len(codes)).astype(int)]
        if biome not in OWN_RELIEF:
            characters[where & hills] = ord("∩")
        foreground[where] = np.clip(np.array(text_colour) * shade[where][:, np.newaxis], 0, 255)
        background[where] = np.clip(np.array(back_colour) * shade[where][:, np.newaxis], 0, 255)
        # Hills stand out a little lighter than the flat land around them.
        lighter = where & hills
        foreground[lighter] = np.clip(foreground[lighter] * 1.1, 0, 255)
    _show_forest_kinds(world, characters, foreground, background, pick, hills)


def _show_forest_kinds(world, characters, foreground, background, pick, hills) -> None:
    """Give every kind of forest a sign and a tint of its own, as a light hint of what lies there."""
    from pyreheart.local.brief import characters_of_world  # here, so the world map does not need it to load

    found = characters_of_world(world)
    for kind, signs in FOREST_SIGNS.items():
        where = found == int(kind)
        if not where.any():
            continue
        if signs:
            codes = np.array([ord(sign) for sign in signs])
            chosen = codes[(pick[where] * len(codes)).astype(int)]
            characters[where] = np.where(hills[where], characters[where], chosen)
        tint = np.array(FOREST_TINTS[kind])
        foreground[where] = np.clip(foreground[where] * tint, 0, 255)
        background[where] = np.clip(background[where] * tint, 0, 255)


def river_sides(world: World) -> np.ndarray:
    """Return for every river region which of its sides the river touches.

    A river touches the side where its water leaves, and every side where a
    river or a lake flows in. The answer adds up 1 for north, 2 for east,
    4 for south and 8 for west, which is the key of LINE_CHARACTERS.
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


# The four sides of a region as (step east, step south), in the order of the
# keys of LINE_CHARACTERS: north is 1, east 2, south 4, west 8.
_SIDES = ((0, -1), (1, 0), (0, 1), (-1, 0))


def pass_sides(world: World) -> np.ndarray:
    """Return for every region of a pass which of its sides the road touches.

    The road runs on into the next region of the pass. At an end of the pass
    it runs out onto the open land, straight on where it can. The answer adds
    up 1 for north, 2 for east, 4 for south and 8 for west, which is the key
    of LINE_CHARACTERS.
    """
    passes = world.mountain_pass
    water = np.isin(world.biome, [int(kind) for kind in WATER_BIOMES])
    open_land = ~water & ~mountain_wall(world.biome)

    def is_true(grid: np.ndarray, x: int, y: int) -> bool:
        return 0 <= x < world.width and 0 <= y < world.height and bool(grid[x, y])

    sides = np.zeros(passes.shape, dtype=np.int8)
    for x, y in zip(*np.nonzero(passes)):
        along = [n for n, (dx, dy) in enumerate(_SIDES) if is_true(passes, x + dx, y + dy)]
        out = [n for n, (dx, dy) in enumerate(_SIDES) if is_true(open_land, x + dx, y + dy)]
        touched = set(along)
        if len(along) == 1:
            # An end of the pass: straight on if open land lies there, else any open side.
            straight_on = (along[0] + 2) % 4
            touched.add(straight_on if straight_on in out or not out else out[0])
        elif not along:
            # A pass of one region: from open land to the open land across from it.
            across = [n for n in out if (n + 2) % 4 in out]
            touched.update(across[:1] + [(n + 2) % 4 for n in across[:1]] or out or [0, 2])
        for n in touched:
            sides[x, y] |= 1 << n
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
    view: str = "biome",
    cells: tuple[np.ndarray, np.ndarray, np.ndarray] | None = None,
    year_phase: float | None = None,
) -> None:
    """Draw a part of the world into a rectangle of the console.

    ``camera_x`` and ``camera_y`` say which region is shown in the top-left
    corner of the rectangle. ``x``, ``y``, ``width`` and ``height`` say where
    the rectangle is on the console. Beyond the world lies open sea.

    ``cells`` is the answer of ``terrain_cells`` for this world and view. A
    screen that draws the same world many times a second passes it in, so
    the look of the world is worked out once and not again for every frame.

    ``year_phase`` is the time of year (see ``terrain_cells``). With it the
    biome view shows the season, also in the pack ice beyond the edge of the
    map, which grows and shrinks together with the ice on the map.
    """
    character, text_colour, back_colour = OUTSIDE_WORLD
    text_colour, back_colour = calm_colours(text_colour, back_colour)
    console.draw_rect(
        x, y, width, height, ord(character), fg=tuple(text_colour), bg=tuple(back_colour)
    )

    if view == "biome":
        _draw_ice_beyond(console, world, camera_x, camera_y, x, y, width, height, year_phase)

    # Work out which regions are both inside the world and inside the rectangle.
    first_x = max(camera_x, 0)
    first_y = max(camera_y, 0)
    last_x = min(camera_x + width, world.width)
    last_y = min(camera_y + height, world.height)
    if first_x >= last_x or first_y >= last_y:
        return

    characters, foreground, background = cells or terrain_cells(world, view, year_phase)
    on_screen = console.rgb[
        x + first_x - camera_x : x + last_x - camera_x,
        y + first_y - camera_y : y + last_y - camera_y,
    ]
    on_screen["ch"] = characters[first_x:last_x, first_y:last_y]
    on_screen["fg"] = foreground[first_x:last_x, first_y:last_y]
    on_screen["bg"] = background[first_x:last_x, first_y:last_y]


def _draw_ice_beyond(
    console: tcod.console.Console,
    world: World,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    year_phase: float | None = None,
) -> None:
    """Draw the pack ice on the open sea around the world map.

    Without this the ice would stop in a straight line at the edge of the map.
    With ``year_phase`` it is the ice of that time of year.
    """
    # The region coordinates of every cell of the rectangle; those beyond the
    # map are negative or larger than the world.
    xs = camera_x + np.arange(width)[:, np.newaxis]
    ys = camera_y + np.arange(height)[np.newaxis, :]
    beyond = (xs < 0) | (xs >= world.width) | (ys < 0) | (ys >= world.height)
    if not beyond.any():
        return
    if year_phase is None:
        ice = beyond & sea_ice_beyond(world, xs, ys)
    else:
        ice = beyond & sea_ice_now(world, xs, ys, year_phase)
    # The same look as pack ice on the map, with the same choice of
    # character and shade per region (see ``_paint_biomes``).
    choices, text_colour, back_colour = BIOME_LOOK[Biome.PACK_ICE]
    codes = np.array([ord(choice) for choice in choices])
    pick = np.broadcast_to(hash01(101, xs, ys), ice.shape)[ice]
    shade = 1.0 + COLOUR_VARIATION * (2.0 * np.broadcast_to(hash01(202, xs, ys), ice.shape)[ice] - 1.0)
    # Shaded exactly as on the map: first as whole numbers, then calmed.
    text = np.clip(np.array(text_colour) * shade[:, np.newaxis], 0, 255).astype(np.uint8)
    ground = np.clip(np.array(back_colour) * shade[:, np.newaxis], 0, 255).astype(np.uint8)
    text, ground = calm_colours(text, ground)
    on_screen = console.rgb[x : x + width, y : y + height]
    on_screen["ch"][ice] = codes[(pick * len(codes)).astype(int)]
    on_screen["fg"][ice] = text
    on_screen["bg"][ice] = ground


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
    if height <= 0.0 and world.biome[x, y] == Biome.OCEAN:
        return _land_name(height)  # deep sea, sea or shallows
    name = BIOME_NAMES[Biome(int(world.biome[x, y]))]
    if world.mountain_pass[x, y]:
        name = "Mountain pass"
    if world.delta[x, y]:
        return "River delta"  # where the great river meets the sea
    if HILL_LEVEL <= height < MOUNTAIN_LEVEL and world.biome[x, y] not in OWN_RELIEF:
        name = f"{name} hills"
    if world.frozen_river[x, y]:
        return f"{name}, frozen river"
    return f"{name}, river" if world.river[x, y] else name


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
