"""Water that lives on a local map: it flows, foams, glints in the sun, and breathes mist at dawn.

The look of the water itself comes from local_view.py. This module paints
what moves over it, after the map is drawn and before the weather and the
light:

- In a river or a brook the waves drift with the current. Pools stand still.
- Around stepping stones and rocks in flowing water foam comes and goes.
- In sunshine, open water glints here and there.
- On a calm, dry morning mist rises from the water and lies in the low
  ground: thick over the water, thinner further away, gone by mid-morning.
  When the weather brings morning mist to the whole region, it lies
  thicker in the hollows and along the water too.

The mist is the only part that a still picture (a screenshot) shows: the
rest moves, and a still picture shows the water as it is drawn.

Everything is only a look: it does not change what anyone can see or do.
"""

import numpy as np
import tcod.console

from pyreheart.local.local_map import WATER, Ground, LocalMap
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01

# --- the current ---
# How many cells a second the waves drift, per kind of water.
DRIFT = {Ground.BROOK: 2.2, Ground.SHALLOWS: 1.0, Ground.DEEP_WATER: 1.6}
# The characters of the waves, with the share of cells that has one (the rest is open water).
WAVES = {
    Ground.BROOK: (("≈", 0.5), ("~", 0.5)),
    Ground.SHALLOWS: (("~", 0.22), ("≈", 0.06)),
    Ground.DEEP_WATER: (("≈", 0.22), ("~", 0.10)),
}
WAVE_CHARACTERS = {ord(" "), ord("~"), ord("≈")}

# --- foam around stones in the current ---
FOAM = (("·", 0.25), ("°", 0.1))  # the characters of foam, and the share of a moment that shows each
FOAM_COLOUR = np.array((208, 226, 240))
FOAM_STRENGTH = 0.75  # how far the foam goes from the colour of the water to FOAM_COLOUR
FOAM_MOMENT = 0.18  # seconds that one bit of foam lasts
FOAM_AROUND = (Ground.STEPPING_STONES, Ground.BOULDER)

# --- glints of the sun ---
GLINT = ("∙", "*")
GLINT_COLOUR = np.array((255, 248, 220))
GLINTS = 0.012  # the share of open water that glints at one moment, in full sun
GLINT_MOMENT = 0.22  # seconds that one glint lasts
GLINTS_FROM = 0.25  # the sun must be at least this strong (see local_sun.Sun.strength)

# --- mist at dawn ---
MIST_COLOUR = np.array((172, 182, 190))
MIST_THICKEST = 0.5  # how far the ground goes towards MIST_COLOUR in the thickest mist
MIST_TEXT = 0.5  # characters fade into the mist this much more than the ground
# The mist of the water: when it rises and fades, in hours after sunrise.
MIST_RISES, MIST_FULL, MIST_HOLDS, MIST_GONE = -1.5, 0.3, 1.8, 3.6
MIST_REACH = 7  # cells from the water that the mist of the water reaches
MIST_CALM_BELOW = 0.38  # wind speed: mist only lies when the wind is weaker (as in game/weather.py)
LOW_GROUND = 0.12  # this much lower than the middle of the map counts as fully low
MIST_DRIFT = 0.25  # cells a second the mist drifts with the wind
MIST_PATCHES = 9.0  # cells: how big the thicker and thinner patches of mist are


def dawn_mist(hours_after_sunrise: float) -> float:
    """How strong the mist of the water is at this time of the morning, 0.0 to 1.0."""
    hours = hours_after_sunrise
    if hours <= MIST_RISES or hours >= MIST_GONE:
        return 0.0
    if hours < MIST_FULL:
        return (hours - MIST_RISES) / (MIST_FULL - MIST_RISES)
    if hours < MIST_HOLDS:
        return 1.0
    return 1.0 - (hours - MIST_HOLDS) / (MIST_GONE - MIST_HOLDS)


def mist_of_the_land(local: LocalMap) -> tuple[np.ndarray, np.ndarray]:
    """For every cell, how near the water is (1.0 on it, 0.0 from MIST_REACH on) and how low it lies (0.0 to 1.0).

    Worked out once per map and kept on it.
    """
    kept = getattr(local, "_mist_of_the_land", None)
    if kept is not None:
        return kept
    water = np.isin(local.ground, [int(kind) for kind in WATER])
    near = np.zeros(local.ground.shape, dtype=np.float32)
    reached = water.copy()
    near[reached] = 1.0
    for distance in range(1, MIST_REACH):
        grown = reached.copy()
        grown[1:, :] |= reached[:-1, :]
        grown[:-1, :] |= reached[1:, :]
        grown[:, 1:] |= reached[:, :-1]
        grown[:, :-1] |= reached[:, 1:]
        near[grown & ~reached] = 1.0 - distance / MIST_REACH
        reached = grown
    height = local.elevation
    low = np.clip((float(np.median(height)) - height) / LOW_GROUND, 0.0, 1.0).astype(np.float32)
    local._mist_of_the_land = (near, low)
    return near, low


def paint_water(
    console: tcod.console.Console,
    local: LocalMap,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    seconds: float,
    moving: bool,
    frozen: bool,
    sun_strength: float,
    hours_after_sunrise: float,
    weather_mist: float,
    wind_speed: float,
    raining: bool,
    wind_east: bool = True,
    visible: np.ndarray | None = None,
    covered: np.ndarray | None = None,
) -> None:
    """Paint the life of the water over a drawn piece of a local map.

    The place arguments are those of ``draw_local``. ``seconds`` is the real
    time, for what moves; ``moving`` is False for a still picture, which
    shows only the mist. ``frozen`` is True when the brooks and pools are
    frozen over: then only the deep water still flows. ``visible`` tells which
    cells the player sees now: only there the water moves. Mist lies only
    on ground the player has explored. ``covered`` (the size of the piece drawn) is True where
    something lies on the water, as duckweed: there it does not ripple or glint.
    """
    shown_width = min(width, local.width - camera_x)
    shown_height = min(height, local.height - camera_y)
    if shown_width <= 0 or shown_height <= 0:
        return
    source = (slice(camera_x, camera_x + shown_width), slice(camera_y, camera_y + shown_height))
    cells = console.rgb[x : x + shown_width, y : y + shown_height]
    columns = camera_x + np.arange(shown_width)[:, np.newaxis] + np.zeros((1, shown_height), dtype=int)
    rows = camera_y + np.arange(shown_height)[np.newaxis, :] + np.zeros((shown_width, 1), dtype=int)
    ground = local.ground[source].copy()
    seen = np.ones(ground.shape, dtype=bool) if visible is None else visible[source]
    # What is not seen now does not move: it is shown as it was remembered.
    ground[~seen] = Ground.GRASS
    if covered is not None:
        ground[covered] = Ground.GRASS
    if moving:
        _flow(cells, local, ground, local.current[source], columns, rows, seconds, frozen)
        _foam(cells, local, source, ground, columns, rows, seconds, frozen)
        if sun_strength > GLINTS_FROM:
            _glint(cells, local, source, ground, columns, rows, seconds, sun_strength, frozen)
    _mist(
        cells, local, source, local.explored[source], columns, rows, seconds if moving else 0.0,
        hours_after_sunrise, weather_mist, wind_speed, raining, wind_east,
    )  # fmt: skip


def _flow(cells, local, ground, current, columns, rows, seconds: float, frozen: bool) -> None:
    """Let the waves drift with the current: each wave moves on along the way the water flows."""
    east, south = current[..., 0].astype(int), current[..., 1].astype(int)
    flowing = (east != 0) | (south != 0)
    if frozen:
        flowing &= ground == Ground.DEEP_WATER
    flowing &= np.isin(cells["ch"], list(WAVE_CHARACTERS))
    if not flowing.any():
        return
    along = columns * east + rows * south
    across = columns * south - rows * east
    seed = derive_seed(local.seed, "waves")
    for kind, waves in WAVES.items():
        here = flowing & (ground == kind)
        if not here.any():
            continue
        moved = np.floor(along[here] - seconds * DRIFT[kind]).astype(int)
        roll = hash01(seed, moved, across[here])
        shown = np.full(roll.shape, ord(" "), dtype=cells["ch"].dtype)
        start = 0.0
        for character, share in waves:
            shown[(roll >= start) & (roll < start + share)] = ord(character)
            start += share
        cells["ch"][here] = shown


def _foam(cells, local, source, ground, columns, rows, seconds: float, frozen: bool) -> None:
    """Foam comes and goes in the flowing water around stepping stones and rocks."""
    stones = np.isin(local.ground, FOAM_AROUND)
    around = np.zeros_like(stones)
    around[1:, :] |= stones[:-1, :]
    around[:-1, :] |= stones[1:, :]
    rows_too = around.copy()
    around[:, 1:] |= rows_too[:, :-1]
    around[:, :-1] |= rows_too[:, 1:]
    flowing = (local.current[..., 0] != 0) | (local.current[..., 1] != 0)
    water = ground == Ground.DEEP_WATER if frozen else np.isin(ground, [int(kind) for kind in WATER])
    foaming = around[source] & flowing[source] & water
    if not foaming.any():
        return
    moment = int(seconds / FOAM_MOMENT)
    roll = hash01(derive_seed(local.seed, "foam"), columns, rows, moment)
    start = 0.0
    for character, share in FOAM:
        chosen = foaming & (roll >= start) & (roll < start + share)
        cells["ch"][chosen] = ord(character)
        colour = cells["bg"][chosen][:, :3].astype(float)
        cells["fg"][chosen, :3] = (colour + (FOAM_COLOUR - colour) * FOAM_STRENGTH).astype(np.uint8)
        start += share


def _glint(cells, local, source, ground, columns, rows, seconds: float, sun_strength: float, frozen: bool) -> None:
    """In sunshine, open water glints here and there for a moment."""
    kinds = (Ground.DEEP_WATER,) if frozen else (Ground.BROOK, Ground.SHALLOWS, Ground.DEEP_WATER)
    open_water = np.isin(ground, kinds) & (local.canopy[source] < 0)
    if not open_water.any():
        return
    moment = int(seconds / GLINT_MOMENT)
    roll = hash01(derive_seed(local.seed, "glints"), columns, rows, moment)
    chance = GLINTS * min((sun_strength - GLINTS_FROM) / (1.0 - GLINTS_FROM), 1.0)
    glinting = open_water & (roll < chance)
    bright = glinting & (roll < chance * 0.3)
    cells["ch"][glinting] = ord(GLINT[0])
    cells["ch"][bright] = ord(GLINT[1])
    cells["fg"][glinting, :3] = GLINT_COLOUR


def _mist(cells, local, source, explored, columns, rows, seconds, hours_after_sunrise, weather_mist, wind_speed, raining, wind_east):
    """Mist rises from the water at dawn and lies in the low ground; weather mist lies thicker there too."""
    calm = wind_speed < MIST_CALM_BELOW and not raining
    of_the_water = dawn_mist(hours_after_sunrise) if calm else 0.0
    if of_the_water <= 0.0 and weather_mist <= 0.0:
        return
    near, low = mist_of_the_land(local)
    near, low = near[source], low[source]
    # The mist of the water: over the water and close to it, and further in low ground.
    thickness = of_the_water * np.maximum(near, 0.6 * near + 0.4 * low * (near > 0))
    # The mist of the weather is painted over everything already (local_weather.py): here it sinks into the low ground.
    thickness = np.maximum(thickness, weather_mist * 0.6 * np.maximum(low, near))
    drift = seconds * MIST_DRIFT * (1.0 if wind_east else -1.0)
    patches = fractal_noise(
        (columns - drift) / MIST_PATCHES, rows / MIST_PATCHES, derive_seed(local.seed, "mist"), 2
    )
    veil = np.clip(thickness * (0.75 + 0.5 * patches), 0.0, 1.0) * MIST_THICKEST * explored
    if not (veil > 0.01).any():
        return
    veil = veil[..., np.newaxis]
    ground = cells["bg"][..., :3].astype(float)
    text = cells["fg"][..., :3].astype(float)
    cells["bg"][..., :3] = np.clip(ground + (MIST_COLOUR - ground) * veil, 0, 255).astype(np.uint8)
    text_veil = np.clip(veil * (1.0 + MIST_TEXT), 0.0, 1.0)
    cells["fg"][..., :3] = np.clip(text + (MIST_COLOUR - text) * text_veil, 0, 255).astype(np.uint8)
