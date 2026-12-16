"""What only the swamp has on the screen: duckweed, swamp gas, wisps, papyrus in the wind, a mat that gives.

Everything here moves in real time and costs no game time (Niels chose a
swamp that moves, but calm: soft and slow, no busy glyphs).

- **Duckweed** lies as an even green carpet on still water and drifts
  slowly. From further off than a few cells the player cannot tell how deep
  the water under it is: shallow and deep look the same. Close by, deep
  water shows as a darker hole in the carpet, and that is remembered. Where
  someone waded, the carpet is torn open and closes again over a while: a
  track (``paint_duckweed``; the rules are in game.py).
- **Swamp gas** bubbles up at its vents: a dot, a ring, a bigger ring, gone
  (``paint_gas``). Fire sets it alight (game.py).
- **Wisps**: at night pale lights wander over the water. They back away from
  the player and gather over the dead (``paint_wisps``).
- **Papyrus** shimmers softly, and when the wind blows a narrow gust front
  passes now and then: the stems bow for a moment (``sway_papyrus``).
- **The mat gives**: on a floating mat and in a quaking bog a ring runs out
  from every step and dies away (``quake_mat``).
"""

import numpy as np
import tcod.console

from pyreheart.local.landscape import Character
from pyreheart.local.local_map import Ground, LocalMap
from pyreheart.render.local_jungle import FULL_NIGHT, GLOW_FROM, _part
from pyreheart.worldgen.noise import derive_seed, fractal_noise, hash01

# Duckweed: its green per kind of swamp, how slowly it drifts (cells a second), and how few dots show.
DUCKWEED_COLOUR = {
    Character.CYPRESS_SWAMP: np.array((44.0, 68.0, 30.0)),
    Character.PEAT_SWAMP: np.array((40.0, 54.0, 26.0)),
    Character.PALM_SWAMP: np.array((50.0, 68.0, 30.0)),
}
DEFAULT_DUCKWEED = np.array((44.0, 68.0, 30.0))
DUCKWEED_DRIFT = (0.12, 0.04)
DUCKWEED_DOTS = 0.035
DUCKWEED_TONE = 7.0  # how much lighter and darker the carpet is in soft broad patches
DUCKWEED_GRAIN = 3.0  # ... and from cell to cell, a little
TORN_FROM = 0.35  # a carpet torn open this much or more shows the water under it
DEEP_HOLE = 0.55  # deep water under the carpet, once known, is this much darker
# Swamp gas: how long one round of bubbling takes (seconds), and the colour of the bubbles.
GAS_ROUND = 3.3
GAS_COLOUR = np.array((206, 214, 170))
# Wisps: how many there are by kind of swamp, how near they come to the player, and their light.
WISPS = {
    Character.PEAT_SWAMP: 6, Character.QUAKING_BOG: 7, Character.CYPRESS_SWAMP: 5, Character.GHOST_FOREST: 5,
    Character.PALM_SWAMP: 3, Character.REED_SEA: 3, Character.FLOOD_PLAIN: 2,
}  # fmt: skip
WISPS_SHY_OF = 6.0
WISPS_WANDER = 3.0  # cells a wisp wanders from its place
WISPS_GATHER_FROM = 60.0  # the wisps nearest to a body, this near at most, gather over it
WISPS_OVER_A_BODY = 4
WISP_COLOUR = np.array((190, 255, 226))
WISP_GLOW = np.array((60, 110, 96))
WISP_REACH = 2.9
WISP_STRENGTH = 0.5
WISPS_SEEN_FROM = 30  # a wisp is a light in the dark: it is seen from this many cells, also over unknown ground
# Papyrus: a slow shimmer of light over it; in wind a gust front now and then, where the stems bow.
SHIMMER = 0.08
GUST_FROM_WIND = 0.15  # below this wind speed no gust passes
GUST_FRONT = 0.9  # the narrower the front, the closer to 1.0
# The mat that gives: a ring runs out from a step at this many cells a second, for this many seconds.
RING_SPEED = 0.9
RING_SECONDS = 9.0
RING_SWELL = 0.28
GIVES = (Ground.FLOATING_MAT,)
GIVES_IN_A_BOG = (Ground.MOSS, Ground.HEATHER, Ground.SUCKING_MUD, Ground.FLOATING_MAT)


def paint_duckweed(
    console: tcod.console.Console, local: LocalMap, shows: np.ndarray, depth_shows: np.ndarray, torn: np.ndarray,
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int, seconds: float,
) -> np.ndarray:  # fmt: skip
    """Lay the carpet of duckweed over the drawn water. ``shows`` is where the ground shows (not a crown).

    Returns where the carpet now lies on the screen, the size of the piece drawn.
    """
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    weed = local.duckweed[source] & shows[: xs.shape[0], : xs.shape[1]] & (torn[source] < TORN_FROM)
    if not weed.any():
        return weed
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    seed = derive_seed(local.seed, "duckweed")
    colour = DUCKWEED_COLOUR.get(Character(local.character), DEFAULT_DUCKWEED)
    drift_x, drift_y = xs + seconds * DUCKWEED_DRIFT[0], ys + seconds * DUCKWEED_DRIFT[1]
    tone = fractal_noise(drift_x / 9.0, drift_y / 9.0, seed + 1, 1) * DUCKWEED_TONE
    grain = (hash01(seed + 2, np.floor(drift_x).astype(int), np.floor(drift_y).astype(int)) - 0.5) * 2 * DUCKWEED_GRAIN
    tone = (tone + grain)[..., np.newaxis]
    carpet = colour + tone
    hole = colour * DEEP_HOLE + tone * 0.5
    # Deep water shows only where the player knows it: from afar shallow and deep look the same.
    deep = weed & (local.ground[source] == Ground.DEEP_WATER) & depth_shows[source]
    back = cells["bg"][..., :3].astype(np.float64)
    back[weed] = carpet[weed]
    back[deep] = hole[deep]
    cells["bg"][..., :3] = np.clip(np.round(back), 0, 255).astype(np.uint8)
    dots = hash01(seed + 1, np.floor(drift_x).astype(int), np.floor(drift_y).astype(int))
    cells["ch"][weed] = np.where(dots[weed] < DUCKWEED_DOTS, ord("·"), ord(" "))
    cells["fg"][weed, :3] = np.clip(colour * 1.25, 0, 255).astype(np.uint8)
    cells["ch"][deep] = np.where(dots[deep] < 0.1, ord("≈"), ord(" "))
    cells["fg"][deep, :3] = np.clip(colour * 1.15, 0, 255).astype(np.uint8)
    return weed


def paint_gas(
    console: tcod.console.Console, local: LocalMap, vents, visible: np.ndarray,
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int, seconds: float,
) -> None:  # fmt: skip
    """Bubbles of swamp gas rise at the vents the player sees, each vent in its own time."""
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    seed = derive_seed(local.seed, "gas")
    for vent_x, vent_y in vents:
        column, row = vent_x - camera_x, vent_y - camera_y
        if not (0 <= column < xs.shape[0] and 0 <= row < xs.shape[1]) or not visible[vent_x, vent_y]:
            continue
        phase = (float(hash01(seed, vent_x, vent_y)[0]) * GAS_ROUND * 3 + seconds) % GAS_ROUND / GAS_ROUND
        letter = "·" if phase < 0.1 else "°" if phase < 0.22 else "o" if phase < 0.3 else None
        if letter is None:
            continue  # it rests
        cells["ch"][column, row] = ord(letter)
        cells["fg"][column, row, :3] = GAS_COLOUR


def wisps_of(
    local: LocalMap, player: tuple[int, int], bodies: list[tuple[int, int]], seconds: float
) -> list[tuple[float, float, float]]:
    """Where the wisps of this map are now: (x, y, how brightly it burns, 0.75 to 1.0)."""
    count = WISPS.get(local.character, 0)
    if not count:
        return []
    seed = derive_seed(local.seed, "wisps")
    places = list(_wisp_places(local, count, seed))
    # The wisps nearest to a body leave their place and gather over it, circling close together.
    gathered: dict[int, tuple[int, int]] = {}
    for body in bodies:
        free = [number for number in range(len(places)) if number not in gathered]
        free.sort(key=lambda number: np.hypot(places[number][0] - body[0], places[number][1] - body[1]))
        for number in free[:WISPS_OVER_A_BODY]:
            if np.hypot(places[number][0] - body[0], places[number][1] - body[1]) <= WISPS_GATHER_FROM:
                gathered[number] = body
    lights = []
    for number, (home_x, home_y) in enumerate(places):
        a, b = float(hash01(seed, number, 1)[0]) * 6.28, float(hash01(seed, number, 2)[0]) * 6.28
        reach = WISPS_WANDER
        if number in gathered:
            (home_x, home_y), reach = gathered[number], 1.2
        wx = home_x + reach * np.sin(seconds * 0.11 + a) + 0.6 * np.sin(seconds * 0.3 + b)
        wy = home_y + reach * 0.7 * np.cos(seconds * 0.09 + b)
        # A wisp never comes close: it backs away from the player.
        away = float(np.hypot(wx - player[0], wy - player[1]))
        if away < WISPS_SHY_OF:
            wx = player[0] + (wx - player[0]) * WISPS_SHY_OF / max(away, 0.1)
            wy = player[1] + (wy - player[1]) * WISPS_SHY_OF / max(away, 0.1)
        lights.append((float(wx), float(wy), 0.75 + 0.25 * float(np.sin(seconds * 0.7 + a * 3))))
    return lights


def _wisp_places(local: LocalMap, count: int, seed: int) -> list[tuple[int, int]]:
    """Where the wisps of a map hang about: over the water, spread out. Worked out once and kept on the map."""
    kept = getattr(local, "_wisp_places", None)
    if kept is not None:
        return kept
    wet = np.isin(local.ground, [Ground.SHALLOWS, Ground.DEEP_WATER, Ground.SUCKING_MUD, Ground.FLOATING_MAT])
    wet[:8, :] = wet[-8:, :] = wet[:, :8] = wet[:, -8:] = False
    cells = np.argwhere(wet)
    order = np.argsort(hash01(seed, cells[:, 0], cells[:, 1]))
    places: list[tuple[int, int]] = []
    for cx, cy in cells[order]:
        if all(np.hypot(cx - px, cy - py) >= 20 for px, py in places):
            places.append((int(cx), int(cy)))
            if len(places) == count:
                break
    local._wisp_places = places
    return places


def paint_wisps(
    console: tcod.console.Console, local: LocalMap, lights: list[tuple[float, float, float]],
    player: tuple[int, int], daylight: float, camera_x: int, camera_y: int, x: int, y: int, width: int, height: int,
) -> None:  # fmt: skip
    """Paint the wisps at night. They are lights: seen from afar, over unknown ground too. Call it after the light."""
    night = float(np.clip((1.0 - daylight - GLOW_FROM) / (FULL_NIGHT - GLOW_FROM), 0.0, 1.0))
    if night <= 0.0 or not lights:
        return
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    known = np.hypot(xs - player[0], ys - player[1]) <= WISPS_SEEN_FROM
    for wx, wy, flicker in lights:
        amount = np.clip(1.0 - np.hypot(xs - wx, ys - wy) / WISP_REACH, 0.0, 1.0) * WISP_STRENGTH * flicker * night
        amount = (amount * known)[..., np.newaxis]
        for layer in ("bg", "fg"):
            colours = cells[layer][..., :3].astype(np.float64)
            cells[layer][..., :3] = np.clip(np.round(colours + WISP_GLOW * amount), 0, 255).astype(np.uint8)
    for wx, wy, flicker in lights:
        column, row = int(round(wx)) - camera_x, int(round(wy)) - camera_y
        if 0 <= column < xs.shape[0] and 0 <= row < xs.shape[1] and known[column, row]:
            cells["ch"][column, row] = ord("*" if flicker > 0.85 else "∙")
            colour = cells["bg"][column, row, :3] + (WISP_COLOUR - cells["bg"][column, row, :3]) * night
            cells["fg"][column, row, :3] = np.clip(colour, 0, 255).astype(np.uint8)


def sway_papyrus(
    console: tcod.console.Console, local: LocalMap, shows: np.ndarray, wind_speed: float,
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int, seconds: float,
) -> None:  # fmt: skip
    """The papyrus shimmers softly; in wind a narrow gust front passes now and then, and the stems bow."""
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    reeds = (local.ground[source] == Ground.PAPYRUS) & shows[: xs.shape[0], : xs.shape[1]]
    if not reeds.any():
        return
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    wave = np.sin((xs * 0.22 + ys * 0.08) - seconds * 0.5 + 2.0 * fractal_noise(xs / 14.0, ys / 14.0, 5, 1))
    for layer, by in (("fg", SHIMMER), ("bg", SHIMMER * 0.7)):
        colours = cells[layer][..., :3].astype(np.float64)
        colours[reeds] *= (1.0 + by * wave[reeds])[:, np.newaxis]
        cells[layer][..., :3] = np.clip(np.round(colours), 0, 255).astype(np.uint8)
    if wind_speed < GUST_FROM_WIND:
        return
    gust = np.sin((xs * 0.16 + ys * 0.06) - seconds * 0.42 + 1.5 * fractal_noise(xs / 18.0, ys / 18.0, 7, 1))
    bowed = reeds & (gust > GUST_FRONT) & np.isin(cells["ch"], [ord("│"), ord("¥")])
    cells["ch"][bowed] = ord("/")


def quake_mat(
    console: tcod.console.Console, local: LocalMap, shows: np.ndarray, steps: list[tuple[int, int, float]],
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int, seconds: float,
) -> None:  # fmt: skip
    """A floating mat gives under a step: a ring runs out from every footfall and dies away.

    ``steps`` are (x, y, the real time of the step).
    """
    if not steps:
        return
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    gives = GIVES_IN_A_BOG if local.character == Character.QUAKING_BOG else GIVES
    mat = np.isin(local.ground[source], gives) & shows[: xs.shape[0], : xs.shape[1]]
    if not mat.any():
        return
    swell = np.zeros(mat.shape)
    for step_x, step_y, when in steps:
        age = seconds - when
        if 0.0 <= age < RING_SECONDS:
            ring = np.abs(np.hypot(xs - step_x, ys - step_y) - age * RING_SPEED)
            swell += np.clip(1.0 - ring / 1.2, 0.0, 1.0) * (1.0 - age / RING_SECONDS)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    for layer in ("fg", "bg"):
        colours = cells[layer][..., :3].astype(np.float64)
        colours[mat] *= (1.0 + RING_SWELL * np.clip(swell, 0.0, 1.0)[mat])[:, np.newaxis]
        cells[layer][..., :3] = np.clip(np.round(colours), 0, 255).astype(np.uint8)


# Frogs: the sign, the colour, and how much of the time each calls (it shows while it calls).
FROG = "♪"
FROG_COLOUR = np.array((176, 226, 110))
FROG_CALLS = 0.45
FROG_ROUND = 2.5  # seconds


def paint_frogs(
    console: tcod.console.Console, local: LocalMap, frogs: list[tuple[int, int]], visible: np.ndarray,
    camera_x: int, camera_y: int, x: int, y: int, width: int, height: int, seconds: float,
) -> None:  # fmt: skip
    """The frogs at the water's edge that still call, each now and then. Those that fell silent are gone."""
    source, xs, ys = _part(local, camera_x, camera_y, width, height)
    cells = console.rgb[x : x + xs.shape[0], y : y + xs.shape[1]]
    seed = derive_seed(local.seed, "frogs")
    for frog_x, frog_y in frogs:
        column, row = frog_x - camera_x, frog_y - camera_y
        if not (0 <= column < xs.shape[0] and 0 <= row < xs.shape[1]) or not visible[frog_x, frog_y]:
            continue
        phase = (float(hash01(seed, frog_x, frog_y)[0]) * FROG_ROUND * 5 + seconds) % FROG_ROUND / FROG_ROUND
        if phase < FROG_CALLS:
            cells["ch"][column, row] = ord(FROG)
            cells["fg"][column, row, :3] = FROG_COLOUR
