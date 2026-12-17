"""Draws a local map: one region up close, in the calm colours of the world map.

The ground is drawn first: grass and forest floor in soft greens with a few
small characters, running water as ≈ and ~, and the grey stone of a ruin.

Then the trees. A tree is a trunk with a crown around it (see local/trees.py).
The crown is built from block characters of the font: full cells in the
green of the tree, and half blocks (▄ ▀ ▌ ▐) that round its corners. Each
crown is lighter on the side of the sun and throws a shadow on the ground
away from it, long in the morning and evening and short at noon (see
local_sun.py). Every kind of tree has its own shape, colours and leaves. The trunk is a brown dot: that is the
only cell that stops you.

A crown in leaf is not one flat green. Its leaves hang in soft balls, and
those are drawn by dithering: fine patterns of dots (░ ▒ ▓) that mix a
darker and a lighter green inside one cell. The two greens lie close
together, so the dots are a hint of leaves and not a pattern that shouts.
Here and there a leaf character sits in place of the dots.

When the player walks under the trees, the crowns near them turn see-through
in a circle that fades towards its edge, so that a fallen tree, a bush or a
monster under the leaves can still be seen. For this the map is drawn twice,
once with its crowns and once without, and the two are mixed around the player.

Every colour goes through ``calm_colours``, the same last step as the world
map, so the two always belong together.

For now the whole region has the daylight of the moment, as on the world
map. Light of its own, sight and shadow come in the next step.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from typing import NamedTuple

import numpy as np
import tcod.console

from pyreheart.game.clock import Clock
from pyreheart.local.height import above_around, levels, slopes
from pyreheart.local.landscape import MANGROVE_CHARACTERS, SWAMP_CHARACTERS, TROPICAL_CHARACTERS, Character
from pyreheart.local.forest import _distance_to
from pyreheart.local.local_map import Ground, LocalMap
from pyreheart.local.water import VALLEY_REACH
from pyreheart.local.sight import sight_radius
from pyreheart.local.trees import FULL_BLOCKS, STILT_TREES, TreeKind
from pyreheart.render.light import light_of_cells, lit
from pyreheart.render.local_sun import FIXED_LIGHT, Sun, shade_of_crowns
from pyreheart.render.local_places import paint_places
from pyreheart.render.local_season import (
    SUMMER, TWIGS, LocalSeason, bloom, crown_colours, season_the_ground, snow_on_crown,
)
from pyreheart.render.world_view import calm_colours
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01
from pyreheart.worldgen.world import World


def _rgb(*values: int) -> np.ndarray:
    return np.array(values, dtype=np.float64)


# For every kind of ground: the characters (picked by the variety of a cell,
# with the share of cells that gets each), the text colour, two background
# colours to mix between, and whether the character stays crisp.
# A space means: no character, only the colour of the ground.
_FOREST_FLOOR = (_rgb(36, 58, 33), _rgb(48, 72, 39))
LOOKS = {
    Ground.GRASS: (
        [('"', 0.14), (",", 0.12), ("'", 0.04)],
        _rgb(150, 174, 90), (_rgb(56, 78, 38), _rgb(70, 92, 44)), False,  # a sunny meadow: a little yellower than a crown
    ),
    Ground.UNDERGROWTH: (
        [(",", 0.10), ('"', 0.07), (".", 0.04), ("'", 0.03)],
        _rgb(104, 142, 74), _FOREST_FLOOR, False,
    ),
    Ground.TRUNK: ([], _rgb(0, 0, 0), _FOREST_FLOOR, False),  # the tree itself is drawn later
    Ground.BUSH: ([("♣", 1.0)], _rgb(104, 150, 70), _FOREST_FLOOR, True),
    Ground.LOG: ([("═", 1.0)], _rgb(150, 104, 62), _FOREST_FLOOR, True),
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
    # A campfire as it is remembered; while it is seen its flames move (see combat_look.py).
    Ground.CAMPFIRE: (
        [("▲", 1.0)], _rgb(255, 176, 72), (_rgb(96, 44, 24), _rgb(96, 44, 24)), True,
    ),
    Ground.BOULDER: ([("●", 0.3), ("•", 0.5), ("▪", 0.2)], _rgb(112, 108, 100), _FOREST_FLOOR, True),
    # The edge of a drop: its character and colours are worked out in _draw_drops.
    Ground.DROP: ([], _rgb(0, 0, 0), _FOREST_FLOOR, True),
    Ground.SHALLOWS: (
        [("~", 0.22), ("≈", 0.06)], _rgb(124, 172, 210), (_rgb(48, 86, 116), _rgb(56, 96, 126)), False,
    ),
    Ground.DEEP_WATER: (
        [("≈", 0.22), ("~", 0.10)], _rgb(84, 126, 182), (_rgb(18, 38, 74), _rgb(24, 46, 84)), True,
    ),
    Ground.STEPPING_STONES: (
        [("•", 0.6), ("●", 0.4)], _rgb(158, 150, 134), (_rgb(30, 58, 92), _rgb(38, 68, 102)), True,
    ),
    Ground.BANK: (
        [(".", 0.22), (",", 0.14), ("~", 0.04)], _rgb(128, 106, 72), (_rgb(50, 44, 30), _rgb(60, 52, 36)), False,
    ),
    Ground.FERNS: (
        [("τ", 0.30), ("'", 0.10), (",", 0.06)], _rgb(100, 156, 72), _FOREST_FLOOR, False,
    ),
    Ground.BRAMBLES: (
        [("%", 0.22), ("§", 0.06), (",", 0.12), ("'", 0.06)], _rgb(98, 108, 62),
        (_rgb(32, 50, 30), _rgb(42, 60, 34)), False,  # a thicket you notice, not one that shouts
    ),
    Ground.MOSS: (
        [(".", 0.08), ("·", 0.05)], _rgb(130, 176, 84), (_rgb(46, 78, 40), _rgb(54, 90, 46)), False,
    ),
    Ground.HEATHER: (
        [('"', 0.22), ("∙", 0.14), (",", 0.10)], _rgb(146, 112, 132), (_rgb(56, 58, 42), _rgb(66, 66, 48)), False,
    ),
    Ground.TALL_GRASS: (
        [('"', 0.34), ("'", 0.22), ("|", 0.08)], _rgb(166, 182, 96), (_rgb(62, 83, 40), _rgb(76, 97, 46)), False,
    ),
    Ground.PATH: (
        [("·", 0.26), (".", 0.18), (",", 0.04)], _rgb(146, 126, 90), (_rgb(66, 64, 42), _rgb(74, 70, 46)), False,
    ),
    Ground.DEAD_TREE: ([("¥", 1.0)], _rgb(150, 138, 120), _FOREST_FLOOR, True),
    Ground.NOOSE: ([("δ", 1.0)], _rgb(176, 150, 104), _FOREST_FLOOR, True),
    Ground.BONES: (
        [("≡", 0.2), ("¬", 0.25), ("⌐", 0.2), ("°", 0.25), ("Θ", 0.1)], _rgb(206, 198, 176), _FOREST_FLOOR, True,
    ),
    Ground.STANDING_STONE: (
        [("■", 1.0)], _rgb(150, 156, 140), (_rgb(70, 76, 64), _rgb(78, 84, 70)), True,
    ),
    Ground.ALTAR: ([("▬", 1.0)], _rgb(128, 70, 62), (_rgb(92, 90, 84), _rgb(100, 96, 90)), True),
    Ground.GRAVE: ([("┼", 0.6), ("╥", 0.4)], _rgb(166, 156, 140), (_rgb(44, 54, 34), _rgb(50, 58, 38)), True),
    Ground.OPEN_GRAVE: ([(" ", 1.0)], _rgb(0, 0, 0), (_rgb(18, 14, 10), _rgb(22, 18, 12)), True),
    Ground.ASH: (
        [(".", 0.25), ("·", 0.15), (",", 0.1)], _rgb(120, 116, 110), (_rgb(40, 38, 36), _rgb(48, 46, 42)), False,
    ),
    Ground.CHARRED_BEAM: (
        [("═", 0.6), ("─", 0.25), ("╧", 0.15)], _rgb(70, 60, 54), (_rgb(30, 28, 26), _rgb(36, 32, 30)), True,
    ),
    Ground.CAVE_MOUTH: ([("∩", 1.0)], _rgb(118, 112, 104), (_rgb(4, 4, 6), _rgb(8, 8, 10)), True),  # dark arches
    Ground.RUSTED_BLADE: ([("/", 0.4), ("\\", 0.3), ("○", 0.3)], _rgb(150, 92, 60), _FOREST_FLOOR, True),
    Ground.BANNER: ([("¶", 1.0)], _rgb(140, 40, 36), _FOREST_FLOOR, True),
    Ground.TOTEM: ([("╫", 1.0)], _rgb(206, 196, 170), _FOREST_FLOOR, True),
    Ground.CAULDRON: ([("Ω", 1.0)], _rgb(96, 100, 104), (_rgb(28, 28, 30), _rgb(28, 28, 30)), True),
    Ground.LIME: (
        [("·", 0.3), (".", 0.2), (",", 0.1)], _rgb(196, 196, 186), (_rgb(92, 96, 84), _rgb(104, 108, 96)), False,
    ),
    Ground.STATUE: ([("▬", 0.6), ("■", 0.4)], _rgb(196, 192, 180), (_rgb(96, 96, 90), _rgb(104, 104, 98)), True),
    Ground.WELL: ([("○", 1.0)], _rgb(150, 144, 132), (_rgb(6, 6, 8), _rgb(6, 6, 8)), True),
    Ground.CHARRED_TRUNK: ([("¥", 1.0)], _rgb(104, 92, 80), (_rgb(30, 28, 26), _rgb(30, 28, 26)), True),
    Ground.CAPSTONE: ([("▓", 1.0)], _rgb(132, 134, 124), (_rgb(84, 86, 78), _rgb(92, 94, 86)), True),
    Ground.PINNACLE: ([("▲", 0.45), ("■", 0.25), ("▪", 0.3)], _rgb(178, 172, 150), (_rgb(96, 92, 78), _rgb(110, 104, 88)), True),
    Ground.PLANK_ROOT: ([("/", 1.0)], _rgb(176, 160, 132), (_rgb(62, 54, 36), _rgb(76, 64, 40)), True),
    Ground.REEDS: (
        [("│", 0.4), ("|", 0.3), ("'", 0.2), (",", 0.1)], _rgb(160, 168, 86),
        (_rgb(40, 58, 38), _rgb(50, 68, 42)), False,
    ),
    # The ground of the swamp (see SWAMP_GROUND for the rest of its look).
    # Sucking mud: smooth and wet, with a sheen; you see it before you step in it.
    Ground.SUCKING_MUD: (
        [("~", 0.16), ("-", 0.10), ("°", 0.03)], _rgb(126, 132, 84), (_rgb(58, 62, 40), _rgb(66, 70, 44)), False,
    ),
    # Papyrus: calm, one stem in three cells shows, close in colour to its ground (Niels: not restless).
    Ground.PAPYRUS: ([("¥", 0.22), ("│", 0.10)], _rgb(120, 158, 74), (_rgb(52, 92, 42), _rgb(58, 100, 46)), False),
    Ground.FLOATING_MAT: (
        [('"', 0.22), ("≈", 0.10), (",", 0.12)], _rgb(140, 160, 80), (_rgb(62, 78, 46), _rgb(72, 88, 50)), False,
    ),
    Ground.CYPRESS_KNEES: (
        [("^", 0.5), ("▲", 0.12), (".", 0.1)], _rgb(160, 120, 88), (_rgb(46, 52, 38), _rgb(54, 60, 42)), False,
    ),
    Ground.TRACKWAY: (
        [("═", 0.55), ("╪", 0.15), ("─", 0.3)], _rgb(176, 148, 104), (_rgb(84, 66, 44), _rgb(96, 76, 50)), True,
    ),
    Ground.TERMITE_MOUND: ([("▲", 1.0)], _rgb(190, 120, 84), (_rgb(74, 92, 44), _rgb(88, 106, 50)), True),
    # The ground of the mangrove (see MANGROVE_GROUND for the rest of its look).
    Ground.MUDFLAT: ([("~", 0.05), (".", 0.10), ("-", 0.03)], _rgb(150, 138, 118), (_rgb(98, 88, 74), _rgb(110, 99, 83)), False),
    Ground.BREATHING_ROOTS: (
        [("'", 0.32), ("¦", 0.16), (",", 0.08)], _rgb(158, 136, 108), (_rgb(54, 48, 40), _rgb(64, 56, 46)), False,
    ),
    Ground.SHELL_RIDGE: (
        [('"', 0.10), ("∙", 0.07), (".", 0.10), (",", 0.05)], _rgb(112, 136, 78), (_rgb(170, 156, 118), _rgb(184, 170, 130)), False,
    ),
    Ground.SALT_CRUST: ([("·", 0.16), (".", 0.10), ("°", 0.03)], _rgb(236, 234, 224), (_rgb(176, 172, 158), _rgb(192, 188, 174)), False),
    Ground.GLASSWORT: ([('"', 0.20), ("∙", 0.14), (",", 0.10)], _rgb(178, 84, 70), (_rgb(128, 118, 98), _rgb(140, 128, 106)), False),
    Ground.OYSTER_BAR: ([(".", 0.3), ("∙", 0.2), (",", 0.1)], _rgb(226, 214, 176), (_rgb(176, 162, 122), _rgb(190, 176, 134)), False),
    Ground.STILT_ROOTS: ([("╬", 1.0)], _rgb(168, 112, 80), (_rgb(54, 48, 40), _rgb(64, 56, 46)), True),
}  # fmt: skip

# Hills: the slopes towards the light are lighter, the slopes away from it darker.
HILL_LIGHT = 0.30  # how much lighter or darker a slope gets at most
FULL_SLOPE = 0.018  # a slope this steep (height per cell) gets the full light or shadow
# A hilltop is lighter and a hollow darker than the land around it, by this much per unit of height.
# Only against the land close by: a region that slopes as a whole is not darker at its low end.
HIGH_AND_LOW = 1.2
SLOPES_AROUND = 20  # cells: the slope of the land over a wider stretch than this is not shaded
HIGH_AND_LOW_AROUND = 12  # cells: how far "the land around it" reaches
HIGH_AND_LOW_MOST = 0.15  # but never more than this
HILLS_AT_NIGHT = 0.35  # in the dark the hills keep this share of their light and shadow
# The edge of a drop: a dark half-cell on its low side, and the ground below it in shadow.
DROP_EDGE = _rgb(10, 14, 10)
DROP_TOP = 1.25  # the high ground right at the edge is this much lighter
UNDER_THE_DROP = (0.58, 0.8)  # how dark the ground one and two cells below the edge is
# The character of an edge that drops away to the north, east, south or west.
DROP_CHARACTERS = {(0, -1): "▀", (1, 0): "▐", (0, 1): "▄", (-1, 0): "▌"}
# Where an edge turns a corner or steps aslant, its dark part is made of quarters:
# top-left, top-right, bottom-left, bottom-right. The quarter blocks are not in
# the font; tileset.py makes them out of the font's own half blocks.
TOP_LEFT, TOP_RIGHT, BOTTOM_LEFT, BOTTOM_RIGHT = 1, 2, 4, 8
QUARTERS_OF_A_SIDE = {
    (0, -1): TOP_LEFT | TOP_RIGHT, (1, 0): TOP_RIGHT | BOTTOM_RIGHT,
    (0, 1): BOTTOM_LEFT | BOTTOM_RIGHT, (-1, 0): TOP_LEFT | BOTTOM_LEFT,
}  # fmt: skip
QUARTER_OF_A_CORNER = {(-1, -1): TOP_LEFT, (1, -1): TOP_RIGHT, (-1, 1): BOTTOM_LEFT, (1, 1): BOTTOM_RIGHT}
BLOCK_OF_QUARTERS = {
    1: "▘", 2: "▝", 3: "▀", 4: "▖", 5: "▌", 6: "▞", 7: "▛",
    8: "▗", 9: "▚", 10: "▐", 11: "▜", 12: "▄", 13: "▙", 14: "▟", 15: "█",
}  # fmt: skip
# The floor on which the inside corner of an edge may be drawn: the plant's colour stays, its character goes.
CORNER_FLOOR = (Ground.GRASS, Ground.UNDERGROWTH, Ground.MOSS, Ground.HEATHER, Ground.FERNS, Ground.TALL_GRASS)
# The valley of a river is shown by colour: the land gets darker towards the water, the most
# by this share at the bank, fading out over the width of the valley (see water.py).
VALLEY_SHADE = 0.38
RIVER_WATER = (Ground.SHALLOWS, Ground.DEEP_WATER, Ground.STEPPING_STONES)
ROCK_LIT = (1.1, 0.8)  # a rock on a slope towards the light, and away from it
LOG_NORTH_SOUTH = "║"  # a fallen tree that lies from north to south
# The ground that changes colour through the year (see local_season.py).
GROWS_WITH_THE_YEAR = (
    Ground.GRASS, Ground.UNDERGROWTH, Ground.BUSH, Ground.REEDS,
    Ground.FERNS, Ground.BRAMBLES, Ground.HEATHER, Ground.TALL_GRASS,
)  # fmt: skip
# Water that freezes in a hard winter. Deep water keeps flowing under the cold.
FREEZES = (Ground.BROOK, Ground.SHALLOWS)


# The jungle is drawn with its own ground: under the roof the floor is bare
# leaf litter, brown; where light reaches it, it bursts into green. The
# thicket is lianas (on the ground of brambles: as slow), red flowers (on
# heather) and cane (on tall grass). See ``looks_of``.
_LITTER = (_rgb(62, 54, 36), _rgb(76, 64, 40))
_LUSH = (_rgb(40, 84, 34), _rgb(54, 102, 40))
JUNGLE_GROUND = {
    Ground.UNDERGROWTH: ([(",", 0.10), (".", 0.08), ("'", 0.03), ("∙", 0.02)], _rgb(160, 126, 74), _LITTER, False),
    Ground.GRASS: ([('"', 0.20), ("τ", 0.08), (",", 0.10), ("♠", 0.02)], _rgb(140, 190, 84), _LUSH, False),
    Ground.TRUNK: ([], _rgb(0, 0, 0), _LITTER, False),
    Ground.BUSH: ([("♠", 1.0)], _rgb(96, 168, 76), _LITTER, True),
    Ground.LOG: ([("═", 1.0)], _rgb(122, 128, 70), _LITTER, True),  # a fallen giant, green with moss
    Ground.BOULDER: ([("●", 0.3), ("•", 0.5), ("▪", 0.2)], _rgb(98, 112, 86), _LITTER, True),
    Ground.DROP: ([], _rgb(0, 0, 0), _LITTER, True),
    Ground.FERNS: ([("τ", 0.42), ("'", 0.08), (",", 0.06)], _rgb(86, 170, 82), (_rgb(30, 50, 30), _rgb(40, 62, 34)), False),
    Ground.BRAMBLES: (
        [("⌠", 0.22), ("§", 0.10), ("⌡", 0.14), (",", 0.08)], _rgb(104, 142, 70),
        (_rgb(26, 50, 28), _rgb(34, 62, 32)), False,
    ),
    Ground.MOSS: ([(".", 0.08), ("·", 0.06)], _rgb(110, 150, 72), (_rgb(34, 56, 32), _rgb(42, 66, 36)), False),
    Ground.HEATHER: (
        [("*", 0.14), ('"', 0.16), ("∙", 0.10)], _rgb(226, 96, 60), (_rgb(36, 64, 32), _rgb(46, 76, 36)), False,
    ),
    Ground.TALL_GRASS: (
        [("║", 0.12), ("|", 0.16), ('"', 0.16)], _rgb(176, 190, 96), (_rgb(52, 84, 36), _rgb(64, 98, 42)), False,
    ),
    Ground.PATH: ([("·", 0.22), (".", 0.16), (",", 0.04)], _rgb(136, 112, 78), (_rgb(58, 52, 34), _rgb(66, 58, 38)), False),
    Ground.BANK: ([(".", 0.22), (",", 0.14), ("~", 0.04)], _rgb(140, 108, 70), (_rgb(64, 48, 30), _rgb(76, 56, 34)), False),
    Ground.REEDS: (
        [("│", 0.4), ("|", 0.3), ("'", 0.2), (",", 0.1)], _rgb(150, 178, 84), (_rgb(40, 62, 36), _rgb(50, 74, 40)), False,
    ),
}  # fmt: skip
# The water of the jungle. A river heavy with silt is brown; a ford is a sandbank.
BROWN_WATER = {
    Ground.BROOK: ([("≈", 0.5), ("~", 0.5)], _rgb(196, 168, 118), (_rgb(98, 76, 44), _rgb(112, 88, 52)), True),
    Ground.SHALLOWS: ([("~", 0.22), ("≈", 0.06)], _rgb(202, 176, 126), (_rgb(112, 90, 54), _rgb(124, 100, 60)), False),
    Ground.DEEP_WATER: ([("≈", 0.22), ("~", 0.10)], _rgb(170, 140, 96), (_rgb(78, 60, 36), _rgb(90, 70, 42)), True),
    Ground.STEPPING_STONES: (
        [(".", 0.3), ("·", 0.3), (",", 0.1)], _rgb(226, 204, 150), (_rgb(168, 146, 98), _rgb(182, 160, 108)), False,
    ),
}  # fmt: skip
# Still water under the roof, dark as tea.
BLACK_WATER = {
    Ground.BROOK: ([("≈", 0.3), ("~", 0.4)], _rgb(96, 110, 96), (_rgb(18, 22, 20), _rgb(24, 30, 24)), True),
    Ground.SHALLOWS: ([("~", 0.14), ("≈", 0.04)], _rgb(104, 118, 96), (_rgb(26, 30, 22), _rgb(34, 38, 26)), False),
    Ground.DEEP_WATER: ([("≈", 0.12), ("~", 0.06)], _rgb(70, 84, 80), (_rgb(8, 10, 12), _rgb(12, 16, 16)), True),
    Ground.STEPPING_STONES: ([("•", 0.6), ("●", 0.4)], _rgb(128, 132, 110), (_rgb(18, 22, 20), _rgb(24, 30, 24)), True),
}  # fmt: skip
# Which water each kind of jungle has; the cloud forest keeps clear mountain water.
JUNGLE_WATER = {
    Character.DEEP_JUNGLE: BROWN_WATER,
    Character.RIVER_JUNGLE: BROWN_WATER,
    Character.DROWNED_FOREST: BLACK_WATER,
    Character.CLOUD_FOREST: {},
    Character.BROKEN_JUNGLE: BROWN_WATER,
    Character.KARST: BLACK_WATER,
}


# The swamp. Its firm ground is peat, its banks are mud, its islands sedge.
_PEAT = (_rgb(52, 40, 30), _rgb(62, 48, 34))  # firm peat: dark, red-brown, springy
_MUD = (_rgb(82, 72, 54), _rgb(94, 82, 60))  # mud at the water line
_SEDGE = (_rgb(74, 92, 44), _rgb(88, 106, 50))  # an island of sedge and grass
_SALT = (_rgb(140, 138, 122), _rgb(154, 152, 136))  # grey silt with a crust of salt
SWAMP_GROUND = {
    Ground.UNDERGROWTH: ([(",", 0.08), (".", 0.08), ("'", 0.03)], _rgb(132, 100, 70), _PEAT, False),
    Ground.GRASS: ([('"', 0.20), (",", 0.10), ("'", 0.06)], _rgb(150, 176, 86), _SEDGE, False),
    Ground.TRUNK: ([], _rgb(0, 0, 0), _PEAT, False),
    Ground.BANK: ([(".", 0.16), (",", 0.10), ("-", 0.03)], _rgb(132, 116, 88), _MUD, False),
    Ground.HEATHER: ([("∩", 0.12), ("τ", 0.12), (",", 0.10)], _rgb(196, 84, 72), _PEAT, False),  # pitcher plants
    Ground.FERNS: ([("τ", 0.36), ("'", 0.08), (",", 0.06)], _rgb(92, 160, 84), _PEAT, False),
    Ground.DEAD_TREE: ([("¥", 1.0)], _rgb(206, 204, 190), _SALT, True),
    Ground.LOG: ([("═", 1.0)], _rgb(150, 140, 110), _MUD, True),
    Ground.PATH: ([("·", 0.22), (".", 0.16), (",", 0.04)], _rgb(150, 124, 90), (_rgb(70, 56, 38), _rgb(80, 64, 42)), False),
    # Bog moss: the floating mat of a quaking bog, rust and green.
    Ground.MOSS: ([('"', 0.12), (",", 0.10), ("∙", 0.04)], _rgb(170, 150, 84), (_rgb(86, 82, 44), _rgb(100, 90, 46)), False),
}  # fmt: skip


def _water(shallow: tuple, deep: tuple, text: tuple) -> dict:
    """The water of a kind of swamp: still, from its colour where it is shallow and where it is deep."""
    lighter = lambda colour, by: _rgb(*(min(255, value + by) for value in colour))  # noqa: E731
    return {
        Ground.BROOK: ([("~", 0.3), ("≈", 0.1)], _rgb(*text), (_rgb(*shallow), lighter(shallow, 8)), False),
        Ground.SHALLOWS: ([("~", 0.14), ("≈", 0.04)], _rgb(*text), (_rgb(*shallow), lighter(shallow, 8)), False),
        Ground.DEEP_WATER: ([("≈", 0.12), ("~", 0.06)], lighter(deep, 62), (_rgb(*deep), lighter(deep, 6)), True),
        Ground.STEPPING_STONES: ([("•", 0.6), ("●", 0.4)], _rgb(128, 132, 110), (_rgb(*shallow), lighter(shallow, 8)), True),
    }  # fmt: skip


# Every kind of swamp has its own water (Niels chose 5B): black in the peat, dark green under the
# cypresses, blue-grey in the reed sea, grey and brackish in the ghost forest, brown as tea under the palms.
_FLOOD = _water((66, 96, 78), (30, 54, 62), (150, 196, 120))  # a hand of clear water over grass
_FLOOD[Ground.SHALLOWS] = ([('"', 0.09), (",", 0.05), ("~", 0.02)], _rgb(140, 184, 96), (_rgb(60, 92, 70), _rgb(68, 102, 74)), False)  # fmt: skip
_BLACK = _water((30, 32, 24), (9, 11, 13), (104, 116, 96))
SWAMP_WATER = {
    Character.PEAT_SWAMP: _BLACK,
    Character.QUAKING_BOG: _BLACK,
    Character.CYPRESS_SWAMP: _water((44, 58, 36), (16, 28, 24), (120, 146, 96)),
    Character.REED_SEA: _water((70, 92, 84), (28, 50, 58), (160, 188, 168)),
    Character.GHOST_FOREST: _water((84, 100, 96), (40, 58, 64), (160, 180, 172)),
    Character.PALM_SWAMP: _water((58, 46, 30), (24, 18, 14), (150, 128, 92)),
    Character.FLOOD_PLAIN: _FLOOD,
}
# What only some kinds of swamp have: the salt crust of the ghost forest.
_GREY = (_rgb(84, 100, 96), _rgb(92, 108, 104))
SWAMP_KIND_GROUND = {
    Character.GHOST_FOREST: {
        Ground.DEAD_TREE: ([("¥", 1.0)], _rgb(222, 220, 206), _GREY, True),
        Ground.SUCKING_MUD: ([("~", 0.16), ("-", 0.10), ("°", 0.03)], _rgb(120, 124, 104), (_rgb(70, 74, 62), _rgb(78, 82, 68)), False),
        Ground.LOG: ([("═", 1.0)], _rgb(200, 196, 180), _SALT, True),
        Ground.UNDERGROWTH: ([("·", 0.14), (".", 0.10), ("°", 0.02)], _rgb(214, 212, 200), _SALT, False),
        Ground.BANK: ([(".", 0.16), ("~", 0.06), ("-", 0.03)], _rgb(140, 136, 120), (_rgb(96, 94, 82), _rgb(108, 104, 90)), False),
    },
    Character.QUAKING_BOG: {
        Ground.SUCKING_MUD: ([("~", 0.14), (",", 0.08)], _rgb(150, 120, 80), (_rgb(104, 70, 46), _rgb(114, 78, 48)), False),
    },
}  # fmt: skip


# The mangrove: its floor is dark mud full of roots, its ridges sand and shells; its leaves are all much
# the same green. The water is grey-green and brackish, between the brown river and the blue sea (3B).
_MANGROVE_FLOOR = (_rgb(54, 48, 40), _rgb(64, 56, 46))
MANGROVE_GROUND = {
    Ground.UNDERGROWTH: ([(",", 0.08), (".", 0.08), ("'", 0.03)], _rgb(126, 108, 84), _MANGROVE_FLOOR, False),
    Ground.TRUNK: ([], _rgb(0, 0, 0), _MANGROVE_FLOOR, False),
    Ground.TALL_GRASS: ([("|", 0.20), ('"', 0.26), ("'", 0.12)], _rgb(150, 170, 96), (_rgb(120, 122, 84), _rgb(132, 134, 92)), False),
    Ground.DEAD_TREE: ([("¥", 1.0)], _rgb(214, 210, 198), (_rgb(176, 172, 158), _rgb(192, 188, 174)), True),
    Ground.LOG: ([("═", 1.0)], _rgb(190, 180, 160), (_rgb(98, 88, 74), _rgb(110, 99, 83)), True),  # driftwood
    Ground.PATH: ([("·", 0.22), (".", 0.16)], _rgb(150, 132, 100), (_rgb(84, 74, 58), _rgb(94, 82, 64)), False),
}  # fmt: skip
_BRACKISH = _water((78, 112, 100), (34, 64, 68), (156, 190, 172))
# The river mouth: the brown of the river's silt runs into the grey-green of the tide.
_SILTY = _water((96, 100, 74), (56, 58, 44), (190, 180, 136))
MANGROVE_WATER = {
    Character.CREEK_MAZE: _BRACKISH,
    Character.TIDAL_FRINGE: _BRACKISH,
    Character.RIVER_MOUTH: _SILTY,
    Character.SALT_FLATS: _BRACKISH,
}


def looks_of(local: LocalMap) -> dict:
    """How every kind of ground of this map is drawn: as in a forest, or as in a jungle, swamp or mangrove of its kind."""
    if local.character in MANGROVE_CHARACTERS:
        return {**LOOKS, **MANGROVE_GROUND, **MANGROVE_WATER[Character(local.character)]}
    character = Character(local.character) if local.character in TROPICAL_CHARACTERS else None
    if character is None:
        return LOOKS
    if character in SWAMP_CHARACTERS:
        own = SWAMP_KIND_GROUND.get(character, {})
        return {**LOOKS, **JUNGLE_GROUND, **SWAMP_GROUND, **own, **SWAMP_WATER[character]}
    return {**LOOKS, **JUNGLE_GROUND, **JUNGLE_WATER[character]}


@dataclass(frozen=True)
class TreeLook:
    """How one kind of tree is drawn."""

    light: np.ndarray  # the colour of the crown on the side of the light
    dark: np.ndarray  # the colour of the crown on the side of the shadow
    leaves: str  # the leaf characters in the crown: the first is the most common
    leafy: float = 0.12  # the share of the full cells of the crown that shows a leaf character
    trunk: str = "●"
    trunk_colour: tuple = (150, 104, 62)
    shadow: float = 0.8  # how dark the ground is in the shadow of the crown; 1.0 is no shadow


_NEEDLES = 0.5  # a spruce is half needles: that is how it differs from a tree with leaves
TREE_LOOKS = {
    # Broadleaved crowns are a deeper green than the meadow and throw a dark shadow, so they stand out in the open.
    TreeKind.OAK: TreeLook(_rgb(54, 109, 54), _rgb(29, 67, 38), '♣"', trunk="•", shadow=0.62),
    TreeKind.OLD_OAK: TreeLook(_rgb(54, 109, 54), _rgb(29, 67, 38), '♣"', shadow=0.62),
    TreeKind.BEECH: TreeLook(_rgb(69, 120, 58), _rgb(34, 73, 41), "♣•", shadow=0.62),
    TreeKind.BIRCH: TreeLook(
        _rgb(130, 165, 86), _rgb(78, 112, 61), "'",
        trunk="○", trunk_colour=(226, 220, 206), shadow=0.62,
    ),
    TreeKind.PINE: TreeLook(_rgb(52, 104, 72), _rgb(30, 70, 52), "♠'"),
    TreeKind.SPRUCE: TreeLook(_rgb(36, 86, 68), _rgb(18, 52, 46), "▲", _NEEDLES, trunk="•"),
    TreeKind.TALL_SPRUCE: TreeLook(_rgb(36, 86, 68), _rgb(18, 52, 46), "▲", _NEEDLES),
    # The jungle. The trees of the roof throw no shadow of their own: under the closed roof the
    # twilight is the shade (see TWILIGHT), and stacked shadows would turn the floor black.
    TreeKind.IRONWOOD: TreeLook(_rgb(34, 104, 58), _rgb(12, 56, 38), "♣•", shadow=1.0),
    TreeKind.STRANGLER_FIG: TreeLook(
        _rgb(58, 108, 44), _rgb(26, 60, 30), '♣"', trunk="●", trunk_colour=(120, 104, 80), shadow=1.0,
    ),
    TreeKind.KAPOK: TreeLook(
        _rgb(84, 142, 62), _rgb(40, 88, 46), "♣∙", trunk="O", trunk_colour=(176, 160, 132), shadow=1.0,
    ),
    TreeKind.TREE_FERN: TreeLook(_rgb(74, 150, 86), _rgb(40, 96, 60), "τ", trunk="•", trunk_colour=(96, 78, 54)),
    TreeKind.PALM: TreeLook(
        _rgb(112, 160, 62), _rgb(58, 104, 44), "*", trunk="○", trunk_colour=(168, 140, 96), shadow=0.72,
    ),
    TreeKind.MORICHE_PALM: TreeLook(
        _rgb(96, 150, 70), _rgb(50, 96, 48), "*", trunk="○", trunk_colour=(150, 126, 92), shadow=0.72,
    ),
    TreeKind.TRUMPET_TREE: TreeLook(
        _rgb(132, 168, 112), _rgb(78, 112, 76), "+", trunk="•", trunk_colour=(196, 190, 172),
    ),
    # The swamp. No shadows of their own either: the water is dark enough.
    # A bald cypress is grey-green, with beards of moss hanging in it.
    TreeKind.BALD_CYPRESS: TreeLook(
        _rgb(96, 128, 92), _rgb(50, 80, 62), "≈'", leafy=0.2, trunk="▲", trunk_colour=(150, 112, 84), shadow=1.0,
    ),
    TreeKind.OLD_BALD_CYPRESS: TreeLook(
        _rgb(104, 132, 100), _rgb(52, 80, 66), "≈'", leafy=0.26, trunk="▲", trunk_colour=(164, 124, 92), shadow=1.0,
    ),
    TreeKind.WATER_TUPELO: TreeLook(
        _rgb(70, 130, 62), _rgb(34, 80, 44), "♣'", trunk="●", trunk_colour=(132, 110, 90), shadow=1.0,
    ),
    TreeKind.SCREW_PINE: TreeLook(
        _rgb(124, 168, 66), _rgb(70, 112, 48), "*", trunk="╪", trunk_colour=(170, 140, 96), shadow=1.0,
    ),
    TreeKind.SAGO_PALM: TreeLook(
        _rgb(92, 148, 70), _rgb(46, 94, 50), "*", trunk="○", trunk_colour=(140, 118, 88), shadow=1.0,
    ),
    TreeKind.RAFFIA_PALM: TreeLook(
        _rgb(118, 160, 64), _rgb(60, 104, 46), "*", trunk="○", trunk_colour=(168, 140, 96), shadow=1.0,
    ),
    TreeKind.RAMIN: TreeLook(
        _rgb(38, 102, 60), _rgb(14, 56, 40), "♣•", trunk="•", trunk_colour=(120, 100, 80), shadow=1.0,
    ),
    # The mangrove. Its roof is low and open: the trees throw their shadow on the mud.
    TreeKind.RED_MANGROVE: TreeLook(
        _rgb(44, 118, 64), _rgb(18, 68, 46), "♣", trunk="╬", trunk_colour=(168, 112, 80), shadow=0.8,
    ),
    TreeKind.OLD_RED_MANGROVE: TreeLook(
        _rgb(40, 110, 60), _rgb(16, 62, 44), "♣•", trunk="╬", trunk_colour=(168, 112, 80), shadow=0.75,
    ),
    TreeKind.GREY_MANGROVE: TreeLook(
        _rgb(96, 128, 88), _rgb(54, 84, 64), '"♣', trunk="•", trunk_colour=(96, 90, 84), shadow=0.8,
    ),
    TreeKind.BUTTONWOOD: TreeLook(
        _rgb(132, 158, 112), _rgb(82, 110, 82), "♣'", trunk="•", trunk_colour=(150, 140, 120), shadow=0.75,
    ),
    TreeKind.NIPA_PALM: TreeLook(
        _rgb(118, 160, 60), _rgb(64, 106, 44), "*", trunk="*", trunk_colour=(150, 176, 70), shadow=0.85,
    ),
    TreeKind.COCONUT_PALM: TreeLook(
        _rgb(122, 166, 66), _rgb(62, 108, 46), "*", trunk="○", trunk_colour=(176, 150, 104), shadow=0.75,
    ),
}  # fmt: skip
# No two trees of a kind have exactly the same green: each is this much lighter or darker,
# and somewhere between a cooler and a warmer green. So in a closed forest every crown is its own patch.
TREE_SHADES = 0.52
COOL_GREEN = np.array((0.776, 0.968, 1.192))  # the bluest a crown gets: (red, green, blue) times these
WARM_GREEN = np.array((1.192, 1.096, 0.648))  # the yellowest a crown gets

# The texture of a crown in leaf. Its light and shadow are in the colour of
# its cells, its balls of leaves are in the patterns of dots (see _leafy_cell).
CROWN_DEPTH = 0.26  # the side of the light is this much lighter, the side of the shadow this much darker
CROWN_FLECK = 0.04  # every cell is this much lighter or darker, by chance
CROWN_RIM = 0.14  # the last cells on the side of the shadow are this much darker
RIM_IN_THE_LIGHT = 0.6  # the first cells on the side of the light are lighter, by this share of CROWN_RIM
CROWN_STAYS = (0.6, 1.3)  # however these add up, a cell stays within these shares of its plain green
BALL_OF_LEAVES = 3.0  # how many cells one ball of leaves is wide
# Dithering: a cell mixes a darker and a lighter green with a pattern of dots.
# From a gap between the leaves (all dark) to the top of a ball (all light).
DITHER = " ░▒▓ "
DITHER_FROM = (0.2, 0.4, 0.6, 0.8)  # where one pattern changes into the next
DITHER_CONTRAST = 0.09  # how far the two greens lie apart: little, so the dots stay a hint
DITHER_CHANCE = 0.06  # how much chance stirs the patterns
MAIN_LEAF = 0.7  # this share of the leaf characters of a tree is its first one
LEAF_LIGHTER = 1.1  # a leaf character in a dark gap is this much lighter than the light green
LEAF_DARKER = 0.9  # a leaf character on a light ball is this much darker than the dark green


# The circle of see-through crowns around the player, in cells: inside the
# first radius the crowns are as see-through as they get, at the second they
# are whole again. In between they fade, so the circle has a soft edge. It
# is about as wide as the player sees (DAY_SIGHT in sight.py): what the
# player sees under the trees, they see through the crowns. Beyond it the
# crowns close again, also over what the player has seen there before.
SEE_THROUGH_INNER = 9.0
BARE_SHADOW = 0.3  # a bare tree throws this much of its summer shadow
# A bare crown: boughs as lines from the trunk in a haze of twigs (see _bare_cell).
BOUGH_LENGTH = (0.55, 0.6)  # a bough reaches this share of the crown, plus up to the second number by chance
BOUGH_WOOD = 0.5  # a bough is this much the colour of the trunk, the rest the colour of the twigs
TWIG_HAZE = 0.62  # the haze of twigs between the boughs is this dark
TWIG_EDGE = 0.7  # the loose twigs at the edge of the crown are this dark
TWIG_TONE = 0.2  # every cell of twigs is this much lighter or darker, by chance
TWIG_CLUMPS = 0.25  # and this much by the soft noise of its tree, so the haze is not even
SEE_THROUGH_OUTER = 13.0
# How see-through a crown gets: 1.0 would take it away completely. A haze of
# its green stays, so the player still knows where the crowns hang.
SEE_THROUGH_MOST = 0.7
# The edge of a crown (its half blocks) does not fade like the full cells: it
# keeps its character, so a tree keeps its shape, but in the circle it turns
# see-through: its green lies this strongly over the floor, the floor shows
# beside it. (A cell has one character, so the floor's own is not shown there.)
KEEP_CROWN_EDGE = True
EDGE_GREEN = 0.4
# What stops you never hides under the leaves: a fallen tree under a crown
# shows through it, a little darker, wherever the player stands.
SHOWS_THROUGH = (Ground.LOG,)
SHOW_THROUGH_STRENGTH = 0.7  # 1.0 is as clear as in the open; the rest is the green of the crown
# A trail under the crowns is hidden, but in the see-through circle it shows
# clearly, also under the edge of a crown, so the player can follow it.
TRAIL_CLEARS = 0.9  # how see-through a crown over a trail gets there; 1.0 would take it away completely


class LocalLook(NamedTuple):
    """The look of a whole local map, worked out once per map and kept.

    Every part is a grid [x, y]; the colours have a third axis for red,
    green and blue. There are two versions: with the crowns of the trees,
    and without them (``bare_``), for the see-through circle.
    """

    characters: np.ndarray
    text: np.ndarray
    ground: np.ndarray
    bare_characters: np.ndarray
    bare_text: np.ndarray
    bare_ground: np.ndarray
    # How see-through the crown over every cell gets in the see-through circle: 0 where there is none.
    crown: np.ndarray
    # True where a half block at the edge of a crown is drawn (see EDGE_GREEN).
    edge: np.ndarray
    # Under the roof of a jungle: how much light from the open sky spills in, from 0.0 (deep under
    # the roof) to 1.0 (at its edge). None for a map without a roof (see TWILIGHT).
    spill: np.ndarray | None = None


def local_cells(local: LocalMap, season: LocalSeason = SUMMER, sun: Sun = FIXED_LIGHT) -> LocalLook:
    """Return the look of a whole local map, with and without the crowns of its trees.

    ``season`` is the time of year in the region (see local_season.py), and
    ``sun`` is where the light comes from (see local_sun.py).
    """
    with_crowns = _cells(local, True, season, sun)
    bare = _cells(local, False, season, sun)
    crown = (local.canopy >= 0) & (local.ground != Ground.TRUNK)
    edge = np.zeros(crown.shape, dtype=bool)
    if KEEP_CROWN_EDGE:
        # Only the cells that are all crown fade; the half blocks at the edge keep their character.
        full = _full_crown_cells(local)
        edge = crown & ~full & np.isin(with_crowns[0], [ord(block) for block in HALF_BLOCKS])
        crown &= full
        crown |= (local.canopy >= 0) & np.isin(local.ground, SHOWS_THROUGH)
    clears = np.where(crown, SEE_THROUGH_MOST, 0.0)
    clears[(local.canopy >= 0) & (local.ground == Ground.PATH)] = TRAIL_CLEARS
    edge &= clears == 0.0
    spill = None
    if local.character in TROPICAL_CHARACTERS:
        open_sky = (local.canopy < 0) & (local.ground != Ground.TRUNK)
        from_sky = _distance_to(open_sky, TWILIGHT_SPILL + 2)
        spill = np.clip(1.0 - (from_sky - 1) / TWILIGHT_SPILL, 0.0, 1.0)
    return LocalLook(*with_crowns, *bare, clears, edge, spill)


HALF_BLOCKS = "▄▀▌▐▘▝▖▗▛▜▙▟"  # the blocks at the edge of a crown
# Under the closed roof of a jungle it is twilight. The floor in the see-through
# circle is this bright and a little green; light from the open sky spills in
# under the edge of the roof over TWILIGHT_SPILL cells and lifts the gloom by up
# to TWILIGHT_SPILL_LIFTS of it; the closed roof beyond the circle is DARK_ROOF bright.
TWILIGHT_DIM = 0.84
TWILIGHT_TINT = np.array((0.84, 1.0, 0.9))
TWILIGHT_SPILL = 3
TWILIGHT_SPILL_LIFTS = 0.75
DARK_ROOF = 0.74


def _full_crown_cells(local: LocalMap) -> np.ndarray:
    """True where the crown on top fills the whole cell (not a half block at its edge)."""
    full = np.zeros(local.ground.shape, dtype=bool)
    for number, tree in enumerate(local.trees):
        for x, y, block in tree.crown_cells():
            if local.inside(x, y) and local.canopy[x, y] == number and block in FULL_BLOCKS:
                full[x, y] = True
    return full


def _cells(
    local: LocalMap, crowns: bool, season: LocalSeason = SUMMER, sun: Sun = FIXED_LIGHT
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return the characters, text colours and ground colours of a whole local map.

    With ``crowns`` False the trees are only their trunks and their shadows.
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
    for kind, (choices, colour, (dark, light), sharp) in looks_of(local).items():
        here = local.ground == kind
        if not here.any():
            continue
        start = 0.0
        for character, share in choices:
            chosen = here & (variety >= start) & (variety < start + share)
            characters[chosen] = ord(character)
            start += share
        text[here] = colour
        ground_colour[here] = dark + (light - dark) * patch[here]
        crisp[here] = sharp
    _turn_plank_roots(local, characters)
    _turn_stilt_roots(local, characters)
    season_the_ground(
        season, local.biome, local.ground, variety, characters, text, ground_colour,
        GROWS_WITH_THE_YEAR, FREEZES, (Ground.DEEP_WATER,),
    )  # fmt: skip
    bloom(
        season, local.ground, variety, characters, text, local.canopy < 0,
        (Ground.GRASS, Ground.TALL_GRASS), (Ground.UNDERGROWTH, Ground.MOSS), Ground.HEATHER,
    )  # fmt: skip
    paint_places(local, characters, text, ground_colour, crisp)
    _turn_logs(local, characters)
    low_side = _draw_drops(local, characters, text, ground_colour)
    under_characters, under_text = characters.copy(), text.copy()
    _draw_trees(local, characters, text, ground_colour, crisp, crowns, season, sun)
    _light_the_hills(local, text, ground_colour, sun, low_side)
    _shade_the_valley(local, text, ground_colour)
    if crowns and SHOWS_THROUGH:
        through = (local.canopy >= 0) & np.isin(local.ground, SHOWS_THROUGH)
        characters[through] = under_characters[through]
        strength = SHOW_THROUGH_STRENGTH
        text[through] = under_text[through] * strength + ground_colour[through] * (1.0 - strength)
    text, ground_colour = calm_colours(text, ground_colour, crisp)
    return characters, text, ground_colour


def _low_side(local: LocalMap) -> tuple[np.ndarray, np.ndarray]:
    """For every cell, the step (east, south) towards the lower side of its slope: one of four ways."""
    east, south = slopes(local.elevation)
    north_south = np.abs(south) >= np.abs(east)
    step_x = np.where(north_south, 0, np.where(east < 0, 1, -1))
    step_y = np.where(north_south, np.where(south < 0, 1, -1), 0)
    return step_x, step_y


def _draw_drops(
    local: LocalMap, characters: np.ndarray, text: np.ndarray, ground_colour: np.ndarray
) -> tuple[np.ndarray, np.ndarray] | None:
    """Draw the edges of the drops: no stone, only a dark edge on the side where the ground falls away.

    Returns the low side of every cell, for the shadow below the edges (see _light_the_hills).
    """
    edge = local.ground == Ground.DROP
    if not edge.any():
        return None
    step_x, step_y = _low_side(local)
    for (way_x, way_y), character in DROP_CHARACTERS.items():
        here = edge & (step_x == way_x) & (step_y == way_y)
        characters[here] = ord(character)
    quarters, inside_corner = _quarters_of_the_edges(local, edge)
    for number, character in BLOCK_OF_QUARTERS.items():
        characters[quarters == number] = ord(character)
    text[edge | inside_corner] = DROP_EDGE
    ground_colour[edge] = np.clip(ground_colour[edge] * DROP_TOP, 0, 255)
    return step_x, step_y


def _neighbour(cells: np.ndarray, dx: int, dy: int, outside) -> np.ndarray:
    """For every cell, the value of its neighbour dx east and dy south; ``outside`` beyond the map."""
    padded = np.pad(cells, 1, constant_values=outside)
    width, height = cells.shape
    return padded[1 + dx : 1 + dx + width, 1 + dy : 1 + dy + height]


def _quarters_of_the_edges(local: LocalMap, edge: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Which quarters of every cell are dark, so the edge of a drop runs on as one line.

    A cell of the edge is dark on every side where the land lies a level lower,
    so at a corner it gets an L. Where the lower land lies only aslant, it gets
    one quarter in that corner. And a cell of open floor in the inside of a step,
    between two cells of the edge, gets a quarter that closes the gap.
    Returns the quarters (0 where the edge keeps its half block) and those inside corners.
    """
    level = levels(local.elevation)
    quarters = np.zeros(edge.shape, dtype=np.int16)
    for (dx, dy), part in QUARTERS_OF_A_SIDE.items():
        quarters[edge & (_neighbour(level, dx, dy, np.inf) < level)] |= part
    floor = np.isin(local.ground, CORNER_FLOOR)
    inside_corner = np.zeros(edge.shape, dtype=bool)
    for (dx, dy), part in QUARTER_OF_A_CORNER.items():
        lower = _neighbour(level, dx, dy, np.inf) < level
        both_sides_level = (_neighbour(level, dx, 0, -np.inf) >= level) & (_neighbour(level, 0, dy, -np.inf) >= level)
        quarters[edge & lower & both_sides_level] |= part
        between = _neighbour(edge, dx, 0, False) & _neighbour(edge, 0, dy, False)
        corner = ~edge & floor & lower & both_sides_level & between
        quarters[corner] |= part
        inside_corner |= corner
    return quarters, inside_corner


def _shade_the_valley(local: LocalMap, text: np.ndarray, ground_colour: np.ndarray) -> None:
    """Make the land darker towards a river, so you see that the river lies lowest.

    The valley the river dug (water.py) is low and wide; its banks slope gently, so
    there are hardly any drops to show it. Its colour does: the closer to the
    water, the darker, in the same curve as the valley itself.
    """
    if local.current is None or not local.elevation.any():
        return  # no river, or flat land (a swamp, a mangrove): no valley
    river = np.isin(local.ground, RIVER_WATER) & local.current.any(axis=2)
    if not river.any():
        return
    reach = VALLEY_REACH["river"]
    # Straight steps (four ways), as the river digs its valley.
    distance = np.full(river.shape, reach + 1, dtype=np.int32)
    ring = river.copy()
    for step in range(1, reach + 1):
        grown = ring.copy()
        grown[1:, :] |= ring[:-1, :]
        grown[:-1, :] |= ring[1:, :]
        grown[:, 1:] |= ring[:, :-1]
        grown[:, :-1] |= ring[:, 1:]
        distance[grown & ~ring] = step
        ring = grown
    share = np.clip(1.0 - distance / (reach + 1), 0.0, 1.0) ** 2
    shade = 1.0 - VALLEY_SHADE * np.where(river, 0.0, share)
    ground_colour *= shade[..., np.newaxis]
    text *= shade[..., np.newaxis]


def _light_the_hills(
    local: LocalMap, text: np.ndarray, ground_colour: np.ndarray, sun: Sun, low_side
) -> None:
    """Light the slopes from the side of the sun, make high ground lighter, and shade the foot of a drop."""
    height = local.elevation
    if not height.any():
        return
    # The slopes of the hills, not the slope of the region as a whole: that would make all of it darker.
    east, south = slopes(above_around(height, SLOPES_AROUND))
    # A slope that rises away from the sun faces it.
    towards = (east * sun.away[0] + south * sun.away[1]) / FULL_SLOPE
    strength = HILLS_AT_NIGHT + (1.0 - HILLS_AT_NIGHT) * sun.strength
    shade = 1.0 + HILL_LIGHT * strength * np.clip(towards, -1.0, 1.0)
    high = np.clip(HIGH_AND_LOW * above_around(height, HIGH_AND_LOW_AROUND), -HIGH_AND_LOW_MOST, HIGH_AND_LOW_MOST)
    shade = shade * (1.0 + high)
    # A crown is one thing: all of it takes the light of the ground at its trunk.
    under = local.canopy >= 0
    if under.any() and local.trees:
        trunk_x = np.array([tree.x for tree in local.trees])
        trunk_y = np.array([tree.y for tree in local.trees])
        number = local.canopy[under]
        shade[under] = shade[trunk_x[number], trunk_y[number]]
    rock = local.ground == Ground.BOULDER
    text[rock] *= np.where(towards[rock] > 0, ROCK_LIT[0], ROCK_LIT[1])[..., np.newaxis]
    if low_side is not None:
        step_x, step_y = low_side
        edge = local.ground == Ground.DROP
        for distance, darkness in enumerate(UNDER_THE_DROP, start=1):
            xs, ys = np.nonzero(edge)
            below_x = xs + step_x[xs, ys] * distance
            below_y = ys + step_y[xs, ys] * distance
            inside = (below_x >= 0) & (below_x < local.width) & (below_y >= 0) & (below_y < local.height)
            below_x, below_y = below_x[inside], below_y[inside]
            # The shadow lies on the ground: a crown above it stays in the light.
            keep = ~edge[below_x, below_y] & (local.canopy[below_x, below_y] < 0)
            shade[below_x[keep], below_y[keep]] *= darkness
    ground_colour *= shade[..., np.newaxis]
    text *= shade[..., np.newaxis]
    np.clip(ground_colour, 0, 255, out=ground_colour)
    np.clip(text, 0, 255, out=text)


def _turn_plank_roots(local: LocalMap, characters: np.ndarray) -> None:
    """A plank root points away from its trunk: \\ to the north-west and south-east of it, / to the other corners."""
    root = local.ground == Ground.PLANK_ROOT
    if not root.any():
        return
    trunk = local.ground == Ground.TRUNK
    along = np.zeros(trunk.shape, dtype=bool)  # a trunk lies on the line from north-west to south-east
    along[1:, 1:] |= trunk[:-1, :-1]
    along[:-1, :-1] |= trunk[1:, 1:]
    characters[root & along] = ord("\\")


def _turn_stilt_roots(local: LocalMap, characters: np.ndarray) -> None:
    """The stilt roots of a red mangrove arch out from its trunk: each root is drawn pointing its own way."""
    if local.tide_height is None:
        return
    from pyreheart.local.mangrove import OLD_STILTS, STILTS  # the mangrove knows where it put the roots

    for tree in local.trees:
        if tree.kind in STILT_TREES:
            for step_x, step_y, root in OLD_STILTS if tree.kind == TreeKind.OLD_RED_MANGROVE else STILTS:
                x, y = tree.x + step_x, tree.y + step_y
                if 0 <= x < local.width and 0 <= y < local.height and local.ground[x, y] == Ground.STILT_ROOTS:
                    characters[x, y] = ord(root)


def _turn_logs(local: LocalMap, characters: np.ndarray) -> None:
    """Give a fallen tree that lies from north to south its upright character."""
    log = local.ground == Ground.LOG
    north_south = np.zeros_like(log)
    north_south[:, 1:] |= log[:, 1:] & log[:, :-1]
    north_south[:, :-1] |= log[:, :-1] & log[:, 1:]
    characters[north_south] = ord(LOG_NORTH_SOUTH)


def _draw_trees(
    local: LocalMap,
    characters: np.ndarray,
    text: np.ndarray,
    ground_colour: np.ndarray,
    crisp: np.ndarray,
    crowns: bool = True,
    season: LocalSeason = SUMMER,
    sun: Sun = FIXED_LIGHT,
) -> None:
    """Draw every tree over the ground: first all shadows, then all crowns, then all trunks.

    With ``crowns`` False only the shadows and the trunks are drawn. The
    shadows point away from ``sun`` and the crowns are lighter on its side.

    The trees of a local map are in order from small to big, so where two
    crowns overlap the bigger tree is on top. The trunks come last: a small
    tree under the crown of a big one still shows where it stands.
    """
    trees = local.trees
    if not trees:
        return
    shade_seed = derive_seed(local.seed, "tree shades")
    trunk_xs = np.array([tree.x for tree in trees])
    trunk_ys = np.array([tree.y for tree in trees])
    own_shade = 1.0 + TREE_SHADES * (hash01(shade_seed, trunk_xs, trunk_ys) - 0.5)
    picks = hash01(derive_seed(local.seed, "autumn"), trunk_xs, trunk_ys)
    warmths = hash01(derive_seed(local.seed, "warmth of crowns"), trunk_xs, trunk_ys)
    seasoned = [
        _own_green(
            crown_colours(tree.kind, TREE_LOOKS[tree.kind].light, TREE_LOOKS[tree.kind].dark, pick, season), warmth
        )
        for tree, pick, warmth in zip(trees, picks, warmths)
    ]
    # A fixed number from 0.0 to 1.0 for every cell, one for each thing that is left to chance.
    xs, ys = np.meshgrid(np.arange(local.width), np.arange(local.height), indexing="ij")
    snow_chance = hash01(derive_seed(local.seed, "snow on crowns"), xs, ys)
    fleck_chance = hash01(derive_seed(local.seed, "flecks in crowns"), xs, ys)
    leaf_chance = hash01(derive_seed(local.seed, "leaves in crowns"), xs, ys)
    ball_seed = derive_seed(local.seed, "clumps in crowns")
    bough_seed = derive_seed(local.seed, "boughs")

    # Where the crowns hang, for every kind of shadow: how dark it is and how wide its tree.
    hanging: dict[tuple[float, int], np.ndarray] = {}
    for tree, (_, _, bare) in zip(trees, seasoned):
        shadow = TREE_LOOKS[tree.kind].shadow
        if bare:
            shadow = 1.0 - (1.0 - shadow) * BARE_SHADOW
        mask = hanging.setdefault((shadow, tree.reach), np.zeros(local.ground.shape))
        for x, y, block in tree.crown_cells():
            if block in FULL_BLOCKS and local.inside(x, y):
                mask[x, y] = 1.0
    ground_colour *= shade_of_crowns(hanging, sun)[..., np.newaxis]
    light_x, light_y = sun.light

    # The balls of leaves of every tree: soft noise from 0.0 (a gap) to 1.0 (the top of a ball).
    # Every tree has its own piece of the noise, so two trees side by side do not share one pattern.
    # All trees are worked out in one go: that is many times faster than tree by tree.
    crowns_of = [tree.crown_cells() for tree in (trees if crowns else [])]
    noise_xs = [x / BALL_OF_LEAVES + number * 7.3 for number, cells in enumerate(crowns_of) for x, _, _ in cells]
    noise_ys = [y / BALL_OF_LEAVES - number * 3.1 for number, cells in enumerate(crowns_of) for _, y, _ in cells]
    all_balls = np.clip(0.5 + 1.1 * fractal_noise(np.array(noise_xs), np.array(noise_ys), ball_seed, 2), 0.0, 1.0)
    first = 0

    for tree, cells, shade, (light, dark, bare) in zip(trees, crowns_of, own_shade, seasoned):
        look = TREE_LOOKS[tree.kind]
        half_reach = tree.reach / 2.0
        whole = {(x, y) for x, y, _ in cells}
        balls = all_balls[first : first + len(cells)]
        first += len(cells)
        for (x, y, block), ball in zip(cells, balls):
            if not local.inside(x, y):
                continue
            # From 1.0 on the side of the light to 0.0 on the side of the shadow.
            lit = light_x * (x - tree.x) + light_y * (y - tree.y)
            towards_light = min(max(0.5 + 0.25 * 1.4142 * lit / half_reach, 0.0), 1.0)
            plain = (dark + (light - dark) * towards_light) * shade
            crisp[x, y] = True
            if bare:
                # Only boughs and twigs are left: the ground shows through them.
                characters[x, y], text[x, y] = _bare_cell(
                    tree, x, y, block, plain, float(ball), float(fleck_chance[x, y]), float(leaf_chance[x, y]),
                    bough_seed, look,
                )
                continue
            green = plain * (1.0 + CROWN_DEPTH * (towards_light - 0.5) * 2.0)
            if block not in FULL_BLOCKS:
                # A half block or thin crown: the green is the ink, the ground shows beside it.
                characters[x, y] = ord(block)
                text[x, y] = green
                continue
            green *= 1.0 + CROWN_FLECK * (fleck_chance[x, y] - 0.5) * 2.0
            # The edge of the crown: darker where it faces away from the light, lighter where it faces it.
            faces = [
                (step_x * light_x + step_y * light_y) * 1.4142
                for step_x, step_y in ((1, 0), (0, 1), (-1, 0), (0, -1))
                if (x + step_x, y + step_y) not in whole
            ]
            away = min(max(-min(faces, default=0.0), 0.0), 1.0)
            facing = min(max(max(faces, default=0.0), 0.0), 1.0)
            if away > 0.0:
                green *= 1.0 - CROWN_RIM * away
            elif facing > 0.0:
                green *= 1.0 + CROWN_RIM * RIM_IN_THE_LIGHT * facing
            green = np.clip(green, plain * CROWN_STAYS[0], plain * CROWN_STAYS[1])
            green = snow_on_crown(green, tree.kind, float(snow_chance[x, y]), towards_light, season)
            stir = float(fleck_chance[x, y])
            characters[x, y], text[x, y], ground_colour[x, y] = _leafy_cell(
                green, float(ball), stir, look, float(leaf_chance[x, y])
            )

    for tree in trees:
        look = TREE_LOOKS[tree.kind]
        characters[tree.x, tree.y] = ord(look.trunk)
        text[tree.x, tree.y] = look.trunk_colour
        crisp[tree.x, tree.y] = True


def _own_green(colours, warmth: float):
    """Give a crown in leaf its own green, between COOL_GREEN (``warmth`` 0.0) and WARM_GREEN (1.0)."""
    light, dark, bare = colours
    if bare:
        return colours
    tint = COOL_GREEN + (WARM_GREEN - COOL_GREEN) * warmth
    return light * tint, dark * tint, bare


def _bare_cell(
    tree, x: int, y: int, block: str, plain: np.ndarray, ball: float, stir: float, which: float,
    bough_seed: int, look: TreeLook,
) -> tuple[int, np.ndarray]:
    """Return the character and text colour of one cell of a bare crown: boughs in a haze of twigs.

    The boughs run out from the trunk as lines, in the eight directions, each
    as long as chance makes it, so a tree is not a neat star. Between them
    lies a haze of fine twigs; at the edge of the crown it thins out.
    """
    dx, dy = x - tree.x, y - tree.y
    far = (dx * dx + dy * dy) ** 0.5 / (tree.reach / 2.0)
    if abs(dx) >= 2 * abs(dy):
        line = "─"
    elif abs(dy) >= 2 * abs(dx):
        line = "│"
    else:
        line = "\\" if (dx > 0) == (dy > 0) else "/"
    tone = (1.0 + TWIG_TONE * (stir - 0.5) * 2.0) * (1.0 + TWIG_CLUMPS * (ball - 0.5) * 2.0)
    on_a_bough = dx == 0 or dy == 0 or abs(dx) == abs(dy)
    way = (int(np.sign(dx)) + 1) * 3 + int(np.sign(dy)) + 1
    long = BOUGH_LENGTH[0] + BOUGH_LENGTH[1] * float(hash01(bough_seed, tree.x, tree.y, way)[0])
    if on_a_bough and far <= long:
        wood = np.asarray(look.trunk_colour, dtype=float)
        return ord(line), (wood * BOUGH_WOOD + plain * (1.0 - BOUGH_WOOD)) * (0.95 if far < 0.6 else 0.8)
    full = block in FULL_BLOCKS
    if full:
        return ord(TWIGS), plain * TWIG_HAZE * tone
    if which < 0.35:
        return ord(line), plain * TWIG_EDGE * tone
    if which < 0.75:
        return ord("'"), plain * TWIG_EDGE
    return ord(" "), plain


def _leafy_cell(
    green: np.ndarray, ball: float, stir: float, look: TreeLook, leaf: float
) -> tuple[int, np.ndarray, np.ndarray]:
    """Return the character, the text colour and the ground colour of one full cell of a crown in leaf.

    ``green`` is the colour of the cell with the light and shadow of its tree
    in it. ``ball`` says where the cell lies in a ball of leaves: 0.0 in a gap,
    1.0 on top. ``stir`` and ``leaf`` are the fixed numbers of chance of the cell.

    The cell is drawn in two greens, one a little darker and one a little
    lighter than ``green``. The pattern of dots says how much of each: all
    dark in a gap, ever more light dots towards the top of a ball.
    """
    low = green * (1.0 - DITHER_CONTRAST)
    high = green * (1.0 + DITHER_CONTRAST * 0.9)
    value = 0.5 + 1.15 * (ball - 0.5) + DITHER_CHANCE * (stir - 0.5)
    level = sum(value >= start for start in DITHER_FROM)  # 0 all dark ... 4 all light
    lightest = len(DITHER) - 1
    if leaf >= look.leafy:
        return ord(DITHER[level]), high, (high if level == lightest else low)
    # A leaf in place of the dots, on the green the dots would have mixed:
    # a light leaf in a dark gap, a dark leaf on a light ball.
    character = look.leaves[0] if leaf < look.leafy * MAIN_LEAF else look.leaves[-1]
    ground = low + (high - low) * level / lightest
    return ord(character), (high * LEAF_LIGHTER if level < 2 else low * LEAF_DARKER), ground


def draw_local(
    console: tcod.console.Console,
    local: LocalMap,
    cells: LocalLook,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    see_through_at: tuple[int, int] | None = None,
    no_crowns: bool = False,
) -> None:
    """Draw the part of a local map that starts at (camera_x, camera_y).

    It fills ``width`` x ``height`` cells of the console from (x, y). A map
    smaller than that area is drawn in the middle of it.

    ``see_through_at`` is a cell of the map, normally where the player
    stands: the crowns around it turn see-through (see SEE_THROUGH_INNER).
    With ``no_crowns`` no crown is drawn at all, only the trunks: for the
    player who holds the key to look under the trees. What they have never
    seen stays dark all the same (see ``light_local``).
    """
    shown_width = min(width, local.width - camera_x)
    shown_height = min(height, local.height - camera_y)
    to_x = x + max(0, (width - local.width) // 2)
    to_y = y + max(0, (height - local.height) // 2)
    source = (slice(camera_x, camera_x + shown_width), slice(camera_y, camera_y + shown_height))
    characters = cells.characters[source]
    text = cells.text[source].astype(np.float64)
    ground = cells.ground[source].astype(np.float64)
    if no_crowns:
        characters = cells.bare_characters[source]
        text = cells.bare_text[source].astype(np.float64)
        ground = cells.bare_ground[source].astype(np.float64)
    elif see_through_at is not None:
        xs = np.arange(camera_x, camera_x + shown_width)[:, np.newaxis]
        ys = np.arange(camera_y, camera_y + shown_height)[np.newaxis, :]
        distance = np.hypot(xs - see_through_at[0], ys - see_through_at[1])
        fade = (SEE_THROUGH_OUTER - distance) / (SEE_THROUGH_OUTER - SEE_THROUGH_INNER)
        clear = np.clip(fade, 0.0, 1.0) * cells.crown[source]
        amount = clear[..., np.newaxis]
        text = text + (cells.bare_text[source] - text) * amount
        ground = ground + (cells.bare_ground[source] - ground) * amount
        # A cell shows one character: the one of the ground once the crown is more than half gone.
        characters = np.where(clear > 0.5, cells.bare_characters[source], characters)
        # The half blocks at a crown's edge keep their character, but see-through: floor beside and under them.
        edge = (np.clip(fade, 0.0, 1.0) * cells.edge[source])[..., np.newaxis]
        floor = cells.bare_ground[source].astype(np.float64)
        green = text + (floor - text) * (1.0 - EDGE_GREEN)
        text = text + (green - text) * edge
        ground = ground + (floor - ground) * edge
    if cells.spill is not None:
        # Under the roof of a jungle it is twilight: dim and green where the roof has opened up
        # around the player, light spilling in from the gaps; beyond, the closed roof is dark.
        under = local.canopy[source] >= 0
        if no_crowns:
            opened = under.astype(np.float64)
        elif see_through_at is None:
            opened = np.zeros(under.shape)
        else:
            opened = np.clip(fade, 0.0, 1.0) * under
        spilled = cells.spill[source]
        dim = 1.0 - (1.0 - TWILIGHT_DIM) * opened * (1.0 - TWILIGHT_SPILL_LIFTS * spilled)
        shade = dim[..., np.newaxis] * (1.0 + (TWILIGHT_TINT - 1.0) * (opened * (1.0 - spilled))[..., np.newaxis])
        shade = np.where((under & (opened <= 0.0))[..., np.newaxis], DARK_ROOF, shade)
        text = text * shade
        ground = ground * shade
    target = console.rgb[to_x : to_x + shown_width, to_y : to_y + shown_height]
    target["ch"] = characters
    target["fg"][..., :3] = np.round(text).astype(np.uint8)
    target["bg"][..., :3] = np.round(ground).astype(np.uint8)


def ground_shows(
    local: LocalMap, cells: LocalLook, camera_x: int, camera_y: int, width: int, height: int,
    see_through_at: tuple[int, int] | None = None, no_crowns: bool = False,
) -> np.ndarray:  # fmt: skip
    """Where ``draw_local`` shows the ground and not a crown, for the same arguments: True there.

    For what is painted over the ground afterwards (the duckweed of a swamp), so it stays under the crowns.
    """
    shown_width = min(width, local.width - camera_x)
    shown_height = min(height, local.height - camera_y)
    source = (slice(camera_x, camera_x + shown_width), slice(camera_y, camera_y + shown_height))
    open_sky = local.canopy[source] < 0
    if no_crowns:
        return np.ones(open_sky.shape, dtype=bool)
    if see_through_at is None:
        return open_sky
    xs = np.arange(camera_x, camera_x + shown_width)[:, np.newaxis]
    ys = np.arange(camera_y, camera_y + shown_height)[np.newaxis, :]
    distance = np.hypot(xs - see_through_at[0], ys - see_through_at[1])
    fade = (SEE_THROUGH_OUTER - distance) / (SEE_THROUGH_OUTER - SEE_THROUGH_INNER)
    return open_sky | (np.clip(fade, 0.0, 1.0) * cells.crown[source] > 0.5)


# The player carries a lantern. At night it lights this many cells around
# them, brightest close by. By day it adds nothing.
LANTERN_REACH = 6.5
LANTERN_STRENGTH = 0.85  # the light right next to the player: 1.0 would be full day
LANTERN_WARMTH = 0.55  # how warm (orange) the lantern light is
# What the player remembers but does not see now: its colour fades towards
# grey and it is this bright.
MEMORY_GREY = 0.65
MEMORY_BRIGHTNESS = 0.42
# Over how many cells the edge of sight fades into memory.
SIGHT_EDGE = 2.5
UNSEEN = (6, 6, 10)  # what the player has never seen: almost black
# A fire lights the dark like the lantern does, and colours what it lights:
# more red, less blue. By day its light is lost in the daylight, but for a
# little of that colour on the ground around it.
FIRE_TINT = np.array((1.6, 1.0, 0.45))
FIRE_WARMS_THE_DAY = 0.3
# What a fire lights is seen sharply, also beyond the edge of sight: from this much light on.
FIRE_SHOWS_FROM = 0.25


def light_local(
    console: tcod.console.Console,
    world: World,
    local: LocalMap,
    visible: np.ndarray,
    player: tuple[int, int],
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    clock: Clock,
    lights: Sequence[tuple[float, float, float, float]] = (),
    sight: float | None = None,
) -> None:
    """Give a drawn piece of local map its light and its darkness.

    - What the player sees now has the daylight of its region, plus the
      warm light of the lantern around the player when it is dark.
    - What the player saw before, but not now, is remembered: dim and grey.
    - What the player has never seen stays black.

    The arguments are those of ``draw_local``, plus what the player sees
    (``visible``, see local/sight.py) and where the player stands.
    ``lights`` are the fires that burn: for each where it is, how many
    cells far it shines and how strong it is (1.0 is as light as day).
    ``sight`` is how many cells far the player sees (see sight.py); left
    out, it is worked out from the daylight alone.
    """
    shown_width = min(width, local.width - camera_x)
    shown_height = min(height, local.height - camera_y)
    source = (slice(camera_x, camera_x + shown_width), slice(camera_y, camera_y + shown_height))
    cells = console.rgb[x : x + shown_width, y : y + shown_height]
    seen_now = visible[source]
    remembered = local.explored[source] & ~seen_now

    region_daylight, region_glow = light_of_cells(world, local.region_x, local.region_y, 1, 1, clock)
    daylight = float(region_daylight[0, 0])
    glow = float(region_glow[0, 0])
    xs = np.arange(camera_x, camera_x + shown_width)[:, np.newaxis]
    ys = np.arange(camera_y, camera_y + shown_height)[np.newaxis, :]
    lantern = np.clip(1.0 - np.hypot(xs - player[0], ys - player[1]) / LANTERN_REACH, 0.0, 1.0)
    lantern = lantern * lantern * (3.0 - 2.0 * lantern)  # a soft edge
    # Sight fades out over its last cells, so its edge is soft and not a hard ring.
    distance = np.hypot(xs - player[0], ys - player[1])
    if sight is None:
        sight = sight_radius(daylight)
    sharp = np.clip((sight + 0.5 - distance) / SIGHT_EDGE, 0.0, 1.0)[..., np.newaxis]
    light = np.maximum(daylight, LANTERN_STRENGTH * lantern)
    warm = np.maximum(glow, LANTERN_WARMTH * lantern * (1.0 - daylight))
    firelight = None
    if lights:
        fire = np.zeros(light.shape)
        for light_x, light_y, reach, strength in lights:
            near = np.clip(1.0 - np.hypot(xs - light_x, ys - light_y) / reach, 0.0, 1.0)
            fire = np.maximum(fire, strength * near * near * (3.0 - 2.0 * near))
        light = np.maximum(light, fire)
        sharp = np.maximum(sharp, np.clip(fire / FIRE_SHOWS_FROM, 0.0, 1.0)[..., np.newaxis])
        firelight = 1.0 + (FIRE_TINT - 1.0) * (fire * (1.0 - (1.0 - FIRE_WARMS_THE_DAY) * daylight))[..., np.newaxis]

    for layer in ("fg", "bg"):
        colours = cells[layer][..., :3]
        lit_now = lit(colours, light, warm)
        if firelight is not None:
            lit_now = np.clip(lit_now * firelight, 0, 255)
        dim = lit(colours, np.full(light.shape, daylight), np.full(light.shape, glow)).astype(np.float64)
        grey = (dim * np.array((0.30, 0.59, 0.11))).sum(axis=-1, keepdims=True)
        memory = (dim + (grey - dim) * MEMORY_GREY) * MEMORY_BRIGHTNESS
        fading = memory + (lit_now - memory) * sharp
        result = np.where(seen_now[..., np.newaxis], np.round(fading), np.round(memory)).astype(np.uint8)
        result[~(seen_now | remembered)] = UNSEEN
        cells[layer][..., :3] = result
    cells["ch"][~(seen_now | remembered)] = ord(" ")


# A monster the player sees always shows, also under the crown of a tree and
# in the dark: its letter keeps at least this much of its own colour. On
# light ground such as snow it is drawn dark instead, like the player.
CREATURE_SHOWS = 0.78
CREATURE_ON_LIGHT = 0.28
LIGHT_GROUND = 140  # ground brighter than this (0 to 255) counts as light
FULLY_LIT_GROUND = 56  # on ground at least this bright a creature has its full colour


def draw_creatures(
    console: tcod.console.Console,
    creatures: list,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
) -> None:
    """Put the letter of every creature in the list on a drawn and lit piece of local map.

    The arguments are those of ``draw_local``; call this after ``light_local``.
    Give it only the creatures the player sees (see ``Game.monsters_in_sight``).
    """
    for creature in creatures:
        cell_x, cell_y = x + creature.x - camera_x, y + creature.y - camera_y
        if not (x <= cell_x < x + width and y <= cell_y < y + height):
            continue
        colour = np.array(creature.kind.colour, dtype=np.float64)
        ground = console.rgb["bg"][cell_x, cell_y, :3].astype(np.float64)
        if ground @ np.array((0.30, 0.59, 0.11)) > LIGHT_GROUND:
            shown = colour * CREATURE_ON_LIGHT
        else:
            # As bright as the ground around it is lit, but never fainter than CREATURE_SHOWS.
            lit_as_ground = colour * min(1.0, float(ground.max()) / FULLY_LIT_GROUND)
            shown = np.maximum(lit_as_ground, colour * CREATURE_SHOWS)
        console.rgb["ch"][cell_x, cell_y] = ord(creature.kind.letter)
        console.rgb["fg"][cell_x, cell_y, :3] = np.round(shown).astype(np.uint8)


# What is left of a dead monster. Out of sight it is remembered, like the ground it lies on.
CORPSE = (150, 110, 100)
CORPSE_REMEMBERED = (58, 52, 54)
ASH = (124, 116, 110)  # what is left of a monster that died by fire: a heap of ash
CORPSE_SHOWS = 0.5  # in the dark a corpse in sight keeps at least this much of its colour


def draw_corpses(
    console: tcod.console.Console,
    corpses: list,
    explored: np.ndarray,
    visible: np.ndarray,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
) -> None:
    """Put a "%" for every corpse the player knows of on a drawn and lit piece of local map.

    Of a monster that died by fire a heap of ash is left: a ",".

    The arguments are those of ``draw_local``; call this after ``light_local``
    and before ``draw_creatures``, so that whoever stands on a corpse shows.
    """
    for corpse in corpses:
        cell_x, cell_y = x + corpse.x - camera_x, y + corpse.y - camera_y
        if not (x <= cell_x < x + width and y <= cell_y < y + height) or not explored[corpse.x, corpse.y]:
            continue
        if visible[corpse.x, corpse.y]:
            ground = float(console.rgb["bg"][cell_x, cell_y, :3].max())
            lit = min(1.0, max(CORPSE_SHOWS, ground / FULLY_LIT_GROUND))
            colour = tuple(round(part * lit) for part in (ASH if corpse.burnt else CORPSE))
        else:
            colour = CORPSE_REMEMBERED
        console.rgb["ch"][cell_x, cell_y] = ord("," if corpse.burnt else "%")
        console.rgb["fg"][cell_x, cell_y, :3] = colour
