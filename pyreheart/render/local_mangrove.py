"""What only the mangrove has on the screen: its crabs, its sea sparkle and its fireflies.

- **Fiddler crabs on the mud.** Thousands sit on the mud the tide leaves bare,
  each patch a scatter of small red dots. Around anything that moves they go
  down their holes, and the mud lies empty (see the crabs in wildlife.py):
  the empty patches are the warning of the mangrove (``paint_crabs``).
- **Sea sparkle at night.** The water glows where it is stirred: a pale
  blue-green wake behind whoever wades, the player and the monsters alike,
  that fades over a few beats (``paint_sea_sparkle``).
- **Fireflies in the crowns along the creeks** blink at night
  (``paint_fireflies``). Calm and slow, as Niels likes moving things.

All of it is painted after the light, so it shows in the dark of what the player sees.
"""

import numpy as np
import tcod.console

from pyreheart.local.forest import _distance_to
from pyreheart.local.local_map import WATER, Ground, LocalMap
from pyreheart.render.local_jungle import FIREFLY_COLOUR, FIREFLY_SECONDS, FULL_NIGHT, GLOW_FROM, _glow, _part
from pyreheart.worldgen.noise import derive_seed, hash01

CRAB = "∙"
CRAB_COLOUR = np.array((206, 96, 66))
CRAB_REACH = 2  # a patch of crabs covers the cells this far around its place
CRAB_SHARE = 0.35  # of the bare mud in a patch, this share shows a crab
CRAB_GROUND = (Ground.MUDFLAT, Ground.BREATHING_ROOTS)
SPARKLE = "·"
SPARKLE_COLOUR = np.array((120, 236, 226))
SPARKLE_STILL = 0.006  # even where nobody waded, this share of the water gives a spark now and then
FIREFLY_SHARE = 0.08  # this share of the crown cells along a creek has a firefly
FIREFLY_BLINK = 0.5
CREEK_REACH = 3  # cells: crowns this close to water count as along a creek


def _night(daylight: float) -> float:
    return float(np.clip((1.0 - daylight - GLOW_FROM) / (FULL_NIGHT - GLOW_FROM), 0.0, 1.0))


def paint_crabs(
    console: tcod.console.Console, local: LocalMap, patches: list[tuple[int, int]], visible: np.ndarray,
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int,
) -> None:  # fmt: skip
    """The fiddler crabs that are still out: a scatter of red dots on the bare mud of each patch."""
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    out = np.zeros(local.ground.shape, dtype=bool)
    for patch_x, patch_y in patches:
        out[
            max(patch_x - CRAB_REACH, 0) : patch_x + CRAB_REACH + 1,
            max(patch_y - CRAB_REACH, 0) : patch_y + CRAB_REACH + 1,
        ] = True
    chance = hash01(derive_seed(local.seed, "crabs"), xs, ys)
    shown = out[source] & visible[source] & np.isin(local.ground[source], CRAB_GROUND) & (chance < CRAB_SHARE)
    if shown.any():
        cells["ch"][shown] = ord(CRAB)
        cells["fg"][shown, :3] = CRAB_COLOUR


def paint_sea_sparkle(
    console: tcod.console.Console, local: LocalMap, wakes: np.ndarray, visible: np.ndarray, daylight: float,
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int, seconds: float,
) -> None:  # fmt: skip
    """At night the water glows where it is stirred: the wakes, and now and then a spark on still water."""
    night = _night(daylight)
    if night <= 0.0:
        return
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    water = np.isin(local.ground[source], list(WATER)) & visible[source]
    seed = derive_seed(local.seed, "sparkle")
    spark = hash01(seed, xs, ys, np.floor(seconds / 1.3 + hash01(seed + 1, xs, ys) * 5)) < SPARKLE_STILL
    wake = wakes[source]
    glows = water & ((wake > 0.0) | spark)
    if not glows.any():
        return
    strength = np.where(wake > 0.0, 0.35 + 0.65 * wake, 0.5) * night
    cells["ch"][glows] = ord(SPARKLE)
    for layer, share in (("fg", 1.0), ("bg", 0.5)):
        colour = cells[layer][..., :3].astype(np.float64)
        lift = (SPARKLE_COLOUR - colour) * (strength * share)[..., np.newaxis]
        colour[glows] += lift[glows]
        cells[layer][..., :3] = np.clip(np.round(colour), 0, 255).astype(np.uint8)


def paint_fireflies(
    console: tcod.console.Console, local: LocalMap, visible: np.ndarray, daylight: float,
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int, seconds: float,
) -> None:  # fmt: skip
    """Fireflies blink in the crowns along the creeks at night, each in its own time."""
    night = _night(daylight)
    if night <= 0.0:
        return
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    seed = derive_seed(local.seed, "mangrove fireflies")
    creek = _distance_to(np.isin(local.ground, list(WATER)), CREEK_REACH + 1)[source] <= CREEK_REACH
    crowns = (local.canopy[source] >= 0) & (local.ground[source] != Ground.TRUNK)
    blink = hash01(seed + 2, xs, ys, np.floor(seconds / FIREFLY_SECONDS + hash01(seed + 3, xs, ys) * 7)) < FIREFLY_BLINK
    flies = visible[source] & crowns & creek & (hash01(seed + 1, xs, ys) < FIREFLY_SHARE) & blink
    _glow(cells, flies, np.full(flies.shape, ord("·")), FIREFLY_COLOUR, night)
