"""What only the jungle has on the screen: its night lights, its rain and the cloud in its hills.

- **At night it glows.** Fungi glow green on dead wood and at the foot of
  the trunks under the roof, and fireflies blink over open ground. They
  show in the dark of what the player sees, so they are painted after the
  light (see ``paint_night_life``).
- **Under the roof the rain drips.** It falls in sheets only where the sky
  is open; under the roof only a drop here and there comes through
  (``drips_only``).
- **A cloud forest lies in the cloud.** A veil hangs between its trees all
  day, thicker in low ground (``paint_cloud``). The game counts it as mist:
  it takes sight away (see ``Landscape.mist``).
"""

import numpy as np
import tcod.console

from pyreheart.local.forest import _distance_to
from pyreheart.local.landscape import Character, landscape_of
from pyreheart.local.local_map import Ground, LocalMap
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01

# The night lights show from this much darkness on (0.0 day to 1.0 night), fully at FULL_NIGHT.
GLOW_FROM = 0.35
FULL_NIGHT = 0.8
FUNGUS_COLOUR = np.array((96, 236, 188))
FUNGUS_GROUND = (Ground.UNDERGROWTH, Ground.MOSS, Ground.FERNS, Ground.LOG)
FUNGUS_SHARE = 0.22  # of the cells next to dead wood, in a patch, this share has fungi
FIREFLY_COLOUR = np.array((226, 240, 110))
FIREFLY_SHARE = 0.05  # this share of the open ground has a firefly ...
FIREFLY_BLINK = 0.6  # ... and it is lit this share of the time
FIREFLY_SECONDS = 0.7  # how long a firefly stays lit or dark, about
# Under the roof this share of the rain comes through, as drops.
DRIPS = 0.22
# The veil of cloud in a cloud forest: how thick, its colour, and how wide its patches.
CLOUD_STRENGTH = 0.42
CLOUD_COLOUR = np.array((196, 206, 200))
CLOUD_SCALE = 9.0


def _part(local: LocalMap, camera_x: int, camera_y: int, width: int, height: int):
    """The part of the map on the screen: its slice of the map, and the map cells as xs, ys grids."""
    shown_width = min(width, local.width - camera_x)
    shown_height = min(height, local.height - camera_y)
    source = (slice(camera_x, camera_x + shown_width), slice(camera_y, camera_y + shown_height))
    xs = np.arange(camera_x, camera_x + shown_width)[:, np.newaxis] + np.zeros((1, shown_height), dtype=int)
    ys = np.arange(camera_y, camera_y + shown_height)[np.newaxis, :] + np.zeros((shown_width, 1), dtype=int)
    return source, xs, ys


def paint_night_life(
    console: tcod.console.Console, local: LocalMap, visible: np.ndarray, daylight: float,
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int, seconds: float,
) -> None:
    """Let the fungi glow and the fireflies blink in what the player sees. Call it after the light is put on."""
    night = np.clip((1.0 - daylight - GLOW_FROM) / (FULL_NIGHT - GLOW_FROM), 0.0, 1.0)
    if night <= 0.0:
        return
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    seen = visible[source]
    ground = local.ground[source]
    seed = derive_seed(local.seed, "glow")
    chance = hash01(seed, xs, ys)
    wood = _distance_to(np.isin(local.ground, [Ground.LOG, Ground.TRUNK]), 3)[source] <= 1
    patch = fractal_noise(xs / 6.0, ys / 6.0, seed, 2) > 0.1
    fungi = seen & wood & patch & (local.canopy[source] >= 0) & (chance < FUNGUS_SHARE) & np.isin(ground, FUNGUS_GROUND)
    _glow(cells, fungi, np.where(chance < FUNGUS_SHARE / 2, ord("∙"), ord("·")), FUNGUS_COLOUR, night)
    # A firefly blinks on and off, each in its own time.
    blink = hash01(seed + 2, xs, ys, np.floor(seconds / FIREFLY_SECONDS + hash01(seed + 3, xs, ys) * 7)) < FIREFLY_BLINK
    open_sky = (local.canopy[source] < 0) & ~np.isin(ground, [Ground.TRUNK])
    flies = seen & open_sky & (hash01(seed + 1, xs, ys) < FIREFLY_SHARE) & blink
    _glow(cells, flies, np.full(flies.shape, ord("·")), FIREFLY_COLOUR, night)


def _glow(cells, where: np.ndarray, characters: np.ndarray, colour: np.ndarray, strength: float) -> None:
    if not where.any():
        return
    cells["ch"][where] = characters[where]
    text = cells["fg"][..., :3].astype(np.float64)
    text[where] = text[where] + (colour - text[where]) * strength
    cells["fg"][..., :3] = np.round(text).astype(np.uint8)


def drips_only(
    console: tcod.console.Console, before: np.ndarray, local: LocalMap,
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int,
) -> None:
    """Under the roof, take most of the rain the weather painted away again: only drops come through.

    ``before`` is ``console.rgb`` as it was before the rain was painted.
    """
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    was = before[x : x + xs.shape[0], y : y + xs.shape[1]]
    under = local.canopy[source] >= 0
    dry = under & (cells["ch"] != was["ch"]) & (hash01(derive_seed(local.seed, "drips"), xs, ys) > DRIPS)
    # The cell keeps what was there before the rain, in the grey light of the rain.
    cells["ch"][dry] = was["ch"][dry]
    cells["fg"][..., :3][dry] = was["fg"][..., :3][dry]


def paint_cloud(
    console: tcod.console.Console, local: LocalMap, camera_x: int, camera_y: int, x: int, y: int, width: int,
    height: int,
) -> None:
    """In a cloud forest, a veil of cloud hangs between the trees all day, thicker in low ground."""
    if not landscape_of(Character(local.character)).mist:
        return
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    seed = derive_seed(local.seed, "cloud in the trees")
    veil = np.clip(0.55 + 0.9 * fractal_noise(xs / CLOUD_SCALE, ys / (CLOUD_SCALE * 0.6), seed, 3), 0.0, 1.0)
    height_here = local.elevation[source]
    low = np.clip((np.percentile(local.elevation, 70) - height_here) / 0.06, 0.0, 1.0)
    amount = (CLOUD_STRENGTH * veil * (0.45 + 0.55 * low))[..., np.newaxis]
    for layer in ("fg", "bg"):
        colours = cells[layer][..., :3].astype(np.float64)
        cells[layer][..., :3] = np.round(colours + (CLOUD_COLOUR - colours) * amount).astype(np.uint8)
