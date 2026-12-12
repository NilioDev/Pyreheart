"""How the seasons change the look of a local map.

The same year as on the world map, up close:

- **Spring**: fresh, light greens.
- **Summer**: the trees as they are drawn in local_view.py.
- **Autumn**: every broadleaved tree turns its own colour: oaks gold-brown,
  orange or russet, beeches copper, birches yellow. Needle trees stay green.
- **Winter**: the broadleaved trees stand bare. Their crowns become a fine
  web of twigs (░) through which the ground shows; the shape of the tree
  stays, so the forest still reads as a forest. Needle trees keep their
  needles and turn a little darker.
- **Snow** lies where the region freezes, as on the world map. The ground
  turns white and most of the grass disappears under it; needle trees get
  white flecks on their crowns, on the side of the light.
- **Ice**: a brook that freezes turns pale blue, with a few cracks.

What changes is only the look. A frozen brook is not yet a path, and snow
does not yet slow you down: rules for that come later.
"""

from dataclasses import dataclass

import numpy as np

from pyreheart.game.seasons import WATER_FREEZES_BELOW, season_weights, snow_cover, temperature_now
from pyreheart.local.trees import TreeKind
from pyreheart.render.season_look import SAME, SNOW, SNOW_TEXT
from pyreheart.worldgen.world import World


@dataclass(frozen=True)
class LocalSeason:
    """The time of year in one region, as far as its look is concerned."""

    spring: float  # how much each season counts now; the four add up to 1
    summer: float
    autumn: float
    winter: float
    snow: float  # 0.0 no snow to 1.0 fully white
    frozen: bool  # whether the water is frozen over


SUMMER = LocalSeason(0.0, 1.0, 0.0, 0.0, 0.0, False)


def season_of_region(world: World, region_x: int, region_y: int, year_phase: float) -> LocalSeason:
    """Return the season of one region at this time of year.

    The numbers are rounded, so that the look of a local map changes in a
    few clear steps through the year and not a little every day.
    """
    spring, summer, autumn, winter = season_weights(year_phase)
    snow = float(snow_cover(world, year_phase)[region_x, region_y])
    cold = float(temperature_now(world, year_phase)[region_x, region_y])
    return LocalSeason(
        round(spring, 1), round(summer, 1), round(autumn, 1), round(winter, 1),
        round(snow, 1), cold < WATER_FREEZES_BELOW,
    )  # fmt: skip


BROADLEAVED = (TreeKind.OAK, TreeKind.OLD_OAK, TreeKind.BEECH, TreeKind.BIRCH)

# The colours of autumn, per kind of tree: each tree picks one.
AUTUMN = {
    TreeKind.OAK: ((168, 120, 44), (186, 104, 40), (140, 78, 38)),
    TreeKind.OLD_OAK: ((168, 120, 44), (186, 104, 40), (140, 78, 38)),
    TreeKind.BEECH: ((190, 100, 42), (170, 78, 38)),
    TreeKind.BIRCH: ((220, 184, 64), (204, 170, 56)),
}
AUTUMN_DARK = 0.66  # the side of the shadow of an autumn crown
SPRING_GREEN = np.array((1.12, 1.16, 0.90))  # fresh leaves: lighter and more yellow
NEEDLES_IN_WINTER = np.array((0.88, 0.92, 1.0))  # needle trees darken a little
# A broadleaved tree has lost its leaves once winter counts this much.
BARE_FROM = 0.45
TWIGS = "░"
TWIG_COLOUR = np.array((156, 140, 124))

# How grass and forest floor change colour: for spring, summer, autumn and
# winter the amounts that (red, green, blue) of the character and the ground
# are multiplied by, as PLANT_YEAR on the world map. Up close it is calmer:
# yellower in autumn, dull and grey in winter.
GROUND_YEAR = (
    ((1.06, 1.10, 0.92), (1.04, 1.10, 0.92)),
    SAME,
    ((1.45, 1.0, 0.70), (1.38, 0.98, 0.78)),
    ((1.15, 0.86, 0.98), (1.12, 0.86, 1.0)),
)
# How many of the full cells of a needle crown carry snow, in full snow.
SNOW_ON_NEEDLES = 0.5
SNOW_FLECK = 0.62  # how white such a cell gets

# A frozen brook.
ICE = np.array((150, 184, 208))
ICE_LIGHT = np.array((176, 206, 226))
ICE_CRACKS = (("─", 0.10), ("·", 0.06))
ICE_TEXT = np.array((226, 238, 248))


def crown_colours(kind: TreeKind, light, dark, pick: float, season: LocalSeason):
    """Return the light and dark colour of a crown in this season, and whether it is bare.

    ``pick`` is a fixed number from 0.0 to 1.0 per tree: it chooses its autumn colour.
    """
    light = np.asarray(light, dtype=float)
    dark = np.asarray(dark, dtype=float)
    if kind not in BROADLEAVED:
        tint = season.spring * SPRING_GREEN + season.summer + season.autumn + season.winter * NEEDLES_IN_WINTER
        return light * tint, dark * tint, False
    if season.winter >= BARE_FROM:
        return TWIG_COLOUR, TWIG_COLOUR * 0.8, True
    choices = AUTUMN[kind]
    autumn = np.array(choices[min(int(pick * len(choices)), len(choices) - 1)], dtype=float)
    green = season.spring + season.summer
    fresh = (season.spring * SPRING_GREEN + season.summer) / green if green else 1.0
    # Whatever is not spring or summer is the colour of autumn (also early winter).
    rest = 1.0 - green
    return (
        light * fresh * green + autumn * rest,
        dark * fresh * green + autumn * AUTUMN_DARK * rest,
        False,
    )


def season_the_ground(
    season: LocalSeason,
    biome: int,
    kinds: np.ndarray,
    variety: np.ndarray,
    characters: np.ndarray,
    text: np.ndarray,
    ground: np.ndarray,
    grass_kinds,
    water_kinds,
    open_water_kinds=(),
) -> None:
    """Change the colours of the ground for the season, in place: plants, snow and ice.

    ``water_kinds`` freeze in a hard winter; ``open_water_kinds`` never freeze. No snow lies on either.
    """
    weights = (season.spring, season.summer, season.autumn, season.winter)
    year = GROUND_YEAR
    text_now = sum(weight * np.array(look[0]) for weight, look in zip(weights, year))
    ground_now = sum(weight * np.array(look[1]) for weight, look in zip(weights, year))
    plants = np.isin(kinds, grass_kinds)
    text[plants] *= text_now
    ground[plants] *= ground_now

    water = np.isin(kinds, water_kinds)
    if season.frozen:
        ground[water] = ICE + (ICE_LIGHT - ICE) * variety[water][:, np.newaxis]
        text[water] = ICE_TEXT
        characters[water] = ord(" ")
        start = 0.0
        for crack, share in ICE_CRACKS:
            chosen = water & (variety >= start) & (variety < start + share)
            characters[chosen] = ord(crack)
            start += share

    if season.snow > 0.0:
        cover = season.snow
        shade = (0.94 + 0.08 * variety)[..., np.newaxis]
        white = ~water & ~np.isin(kinds, open_water_kinds)
        ground[white] += (SNOW * shade[white] - ground[white]) * cover * 0.9
        text[white] += (SNOW_TEXT - text[white]) * cover * 0.7
        # Most of the grass disappears under the snow.
        hidden = plants & (variety > 1.0 - cover * 0.85)
        characters[hidden] = ord(" ")


def snow_on_crown(green: np.ndarray, kind: TreeKind, variety: float, towards_light: float, season):
    """The colour of a full cell of a crown with the snow on it."""
    if season.snow <= 0.0 or kind in BROADLEAVED:
        return green
    # Snow stays on the side of the light first.
    if variety < season.snow * SNOW_ON_NEEDLES * (0.6 + 0.8 * towards_light):
        return green + (SNOW - green) * SNOW_FLECK
    return green
