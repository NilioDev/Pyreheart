"""Draws a local map: one region up close, in the calm colours of the world map.

The look follows the films of the combat effects proposal: grass and forest
floor in soft greens with a few small characters, trees as crisp ♣ and ♠,
running water as ≈ and ~, and the grey stone of a ruin. Every colour goes
through ``calm_colours``, the same last step as the world map, so the two
always belong together.

For now the whole region has the daylight of the moment, as on the world
map. Light of its own, sight and shadow come in the next step.
"""

import numpy as np
import tcod.console

from pyreheart.game.clock import Clock
from pyreheart.local.local_map import Ground, LocalMap
from pyreheart.render.light import light_of_cells, lit
from pyreheart.render.world_view import calm_colours
from pyreheart.worldgen.noise import derive_seed, fractal_noise
from pyreheart.worldgen.world import World


def _rgb(*values: int) -> np.ndarray:
    return np.array(values, dtype=np.float64)


# For every kind of ground: the characters (picked by the variety of a cell,
# with the share of cells that gets each), the text colour, two background
# colours to mix between, and whether the character stays crisp.
# A space means: no character, only the colour of the ground.
LOOKS = {
    Ground.GRASS: (
        [('"', 0.14), (",", 0.12), ("'", 0.04)],
        _rgb(124, 168, 84), (_rgb(44, 72, 38), _rgb(60, 90, 46)), False,
    ),
    Ground.UNDERGROWTH: (
        [(",", 0.10), (".", 0.08), ('"', 0.05)],
        _rgb(96, 132, 70), (_rgb(30, 50, 30), _rgb(42, 64, 36)), False,
    ),
    Ground.TREE: (
        [("♣", 1.0)], _rgb(50, 104, 48), (_rgb(22, 40, 24), _rgb(26, 46, 27)), True,
    ),
    Ground.PINE: (
        [("♠", 1.0)], _rgb(36, 84, 56), (_rgb(17, 34, 24), _rgb(21, 40, 28)), True,
    ),
    Ground.BROOK: (
        [("≈", 0.5), ("~", 0.5)], _rgb(120, 170, 220), (_rgb(30, 58, 92), _rgb(38, 68, 102)), True,
    ),
    Ground.FLAGSTONE: (
        [(".", 0.16), (",", 0.04)], _rgb(150, 136, 118), (_rgb(58, 52, 47), _rgb(70, 63, 57)), False,
    ),
    Ground.WALL: (
        [("#", 1.0)], _rgb(214, 200, 182), (_rgb(112, 102, 92), _rgb(128, 116, 104)), True,
    ),
    Ground.PILLAR: (
        [("■", 1.0)], _rgb(226, 214, 198), (_rgb(146, 134, 122), _rgb(146, 134, 122)), True,
    ),
    Ground.RUBBLE: (
        [(",", 0.4), (".", 0.3), ("'", 0.3)], _rgb(176, 168, 150), (_rgb(62, 58, 52), _rgb(76, 70, 62)), False,
    ),
}  # fmt: skip

# Tree tops are not all the same green: some are lighter, some darker.
TREE_SHADES = 0.35


def local_cells(local: LocalMap) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the characters, text colours and ground colours of a whole local map.

    Each is a grid [x, y] (the colours have a third axis for red, green
    and blue). It is worked out once per map and kept.
    """
    xs, ys = np.meshgrid(np.arange(local.width), np.arange(local.height), indexing="ij")
    # Soft patches, so the grass is not one flat colour.
    patch = (fractal_noise(xs / 5.0, ys / 5.0, derive_seed(local.seed, "patches"), 2) + 1.0) / 2.0
    patch = np.clip(patch, 0.0, 1.0)[..., np.newaxis]
    variety = local.variety

    characters = np.full(local.ground.shape, ord(" "), dtype=np.int32)
    text = np.zeros(local.ground.shape + (3,))
    ground_colour = np.zeros(local.ground.shape + (3,))
    crisp = np.zeros(local.ground.shape, dtype=bool)
    for kind, (choices, colour, (dark, light), sharp) in LOOKS.items():
        here = local.ground == kind
        if not here.any():
            continue
        start = 0.0
        for character, share in choices:
            chosen = here & (variety >= start) & (variety < start + share)
            characters[chosen] = ord(character)
            start += share
        shade = 1.0 + TREE_SHADES * (variety[here] - 0.5) if sharp else np.ones(here.sum())
        text[here] = colour * shade[:, np.newaxis]
        ground_colour[here] = dark + (light - dark) * patch[here]
        crisp[here] = sharp
    text, ground_colour = calm_colours(text, ground_colour, crisp)
    return characters, text, ground_colour


def draw_local(
    console: tcod.console.Console,
    local: LocalMap,
    cells: tuple[np.ndarray, np.ndarray, np.ndarray],
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
) -> None:
    """Draw the part of a local map that starts at (camera_x, camera_y).

    It fills ``width`` x ``height`` cells of the console from (x, y). A map
    smaller than that area is drawn in the middle of it.
    """
    characters, text, ground = cells
    shown_width = min(width, local.width - camera_x)
    shown_height = min(height, local.height - camera_y)
    to_x = x + max(0, (width - local.width) // 2)
    to_y = y + max(0, (height - local.height) // 2)
    source = (slice(camera_x, camera_x + shown_width), slice(camera_y, camera_y + shown_height))
    target = console.rgb[to_x : to_x + shown_width, to_y : to_y + shown_height]
    target["ch"] = characters[source]
    target["fg"][..., :3] = text[source]
    target["bg"][..., :3] = ground[source]


def light_the_region(
    console: tcod.console.Console,
    world: World,
    local: LocalMap,
    x: int,
    y: int,
    width: int,
    height: int,
    clock: Clock,
) -> None:
    """Give a drawn piece of local map the daylight of its region at this moment.

    The whole region shares one light: it is small next to the world, and
    the morning does not visibly travel across it.
    """
    daylight, glow = light_of_cells(world, local.region_x, local.region_y, 1, 1, clock)
    cells = console.rgb[x : x + width, y : y + height]
    shape = cells.shape
    daylight = np.full(shape, float(daylight[0, 0]))
    glow = np.full(shape, float(glow[0, 0]))
    cells["fg"][..., :3] = lit(cells["fg"][..., :3], daylight, glow)
    cells["bg"][..., :3] = lit(cells["bg"][..., :3], daylight, glow)
