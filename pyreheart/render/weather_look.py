"""How the weather looks on the map.

- **Clouds** are seen by their shadow: the land under a cloud is darker and
  a little greyer. The thicker the cloud, the deeper the shadow.
- **Mist** is a pale grey veil that the land fades into. It drifts and
  breathes a little.
- **Rain** is a blue-grey veil over the land, with thin slanted strokes
  that all fall the same way. A downpour has more of both.
- **Hail** is hard white stones that fall straight down, fast.
- **Snow** greys the land a little, so the white flakes show, and the
  flakes come down slowly, swaying.
- **Lightning** lights up a thunderstorm for a moment, and a bolt strikes.
- **The northern lights** hang over the far north at night: curtains of
  green and violet light that sway slowly, and colour the snow and the ice
  under them.
- **A gale** shows in what it blows over. On frozen ground and in falling
  snow it is a blizzard: dim storm light, and gusts of white that hide the
  land and let it through again, with flakes driven sideways. Over dry
  land it is a sandstorm: an ochre wall with sand streaming through it. On
  the open sea the waves break white.
- **Storm wind** is the gale itself, over all other land and over the sea:
  the light turns dim and grey, gusts roll along with the wind (the land
  shows its pale side in them, the sea a grey-green swell) and streaks of
  wind race along the rows, as spray over the water. Rain no longer falls
  in such a storm: it hangs in curtains that roll with the gusts, and it
  rides along in the streaks of wind.

All of it keeps moving while the game waits for the player: the ``frame``
counts on in real time. Where the weather is and how strong it is only
changes with the clock of the game.

The lines of rivers and mountain passes are never covered by a stroke, a
stone or a flake, and mist and storms veil them only half, so they stay
easy to follow in any weather.

The weather is painted before the light of day and night (see light.py),
so that at night the rain is as dark as the land it falls on. Lightning and
the northern lights are the exceptions: they are lights of their own and
are painted after it (``paint_lightning``, ``paint_aurora``).
"""

import numpy as np
import tcod.console

from pyreheart.game.quick_noise import quick_fractal_noise
from pyreheart.game.weather import Weather, blur
from pyreheart.worldgen.noise import hash01
from pyreheart.worldgen.world import World

FRAMES_PER_SECOND = 15  # how fast the animation runs: rain falls one row per frame

GREY_WEIGHTS = np.array((0.30, 0.59, 0.11))  # how bright the eye finds red, green and blue

# ----- Clouds -----
CLOUD_SHADOW = 0.40  # how much darker the land is under the thickest cloud
CLOUD_GREY = 0.25  # ... and how much of its colour it loses

# ----- Rain -----
RAIN_VEIL = np.array((78, 98, 132))  # what the land fades to under rain
RAIN_STROKE = np.array((150, 184, 236))  # the colour of a falling drop
RAIN_STROKES_FROM = 0.2  # lighter rain than this is a veil only
RAIN_SHARE = 0.5  # the share of the diagonals that carry drops in steady rain
RAIN_GAP = 4  # rows between two drops on the same diagonal
DOWNPOUR_FROM = 0.8  # rain from this strength up counts as a downpour

# ----- Mist -----
MIST = np.array((168, 178, 186))  # what the land fades to in mist
MIST_THICKNESS = 0.7  # how far the ground goes towards MIST in the thickest mist
MIST_OVER_LINES = 0.5  # rivers and passes are veiled only this much of that

# ----- Hail -----
HAILSTONE = np.array((246, 248, 255))
HAIL_SHARE = 0.4  # the share of the columns that stones fall in
HAIL_GAP = 5  # rows between two stones in the same column

# ----- Lightning -----
LIGHTNING_PER_SECOND = 0.3  # how often a small thunderstorm in view flashes
LIGHTNING_PER_SECOND_MOST = 0.7  # ... and the biggest one
BIG_STORM = 150  # this many regions of thunder in view count as the biggest storm
SECOND_FLASH = 0.35  # the chance that a flash is followed by another, a moment later
SECOND_FLASH_AFTER = 4  # frames between the two
FLASH_TEXT = np.array((236, 240, 255))  # what the characters light up to
FLASH_GROUND = np.array((170, 184, 236))  # ... and the ground
BOLT = np.array((255, 255, 232))
BOLT_LENGTH = 4  # cells from the top of a bolt to where it strikes
BOLT_REACH = 9.0  # cells around a bolt that light up brightly
AFTERGLOW = 0.4  # how bright the frame after a flash still is

# ----- The northern lights -----
AURORA_GREEN = np.array((70, 235, 150))
AURORA_VIOLET = np.array((150, 100, 235))
AURORA_DIMS_THE_NIGHT = 0.35  # the night is darker under the lights, so they stand out
AURORA_ON_GROUND = 0.72  # how far the ground takes the colour of the light in a bright curtain
AURORA_ON_TEXT = 0.8  # ... and the characters
AURORA_OVER_LINES = 0.5  # rivers and passes take only this much of it

# ----- Storms -----
STORM_OVER_LINES = 0.5  # rivers and passes are hidden only this much by a blizzard or a sandstorm
BLIZZARD_FROM = 0.3  # from this strength up the snow drives sideways
# The flakes of a blizzard, in three kinds. The small ones race, the big ones
# tumble behind. For each: (its own random number, cells sideways per frame,
# cells down per frame, how many there are, the character, how white it is,
# whether it leaves a faint streak behind).
BLIZZARD_FLAKES = (
    (54, 2.0, 1.0, 0.10, "∙", 0.85, True),
    (55, 1.0, 0.5, 0.13, "·", 1.00, False),
    (56, 0.5, 0.25, 0.004, "*", 1.00, False),
)
WHITE = np.array((255.0, 255.0, 255.0))
SAND = np.array((176, 122, 62))  # a wall of dust is darker and redder than the desert under it
SAND_LIGHT = np.array((246, 226, 170))  # the sand that streams through it
SAND_STREAMS_FROM = 0.45  # from this strength up sand is seen streaming
FOAM = np.array((214, 228, 242))  # the white of a breaking wave
WAVES_BREAK_FROM = 0.5  # from this strength of gale the sea breaks white

# ----- Storm wind -----
STORM_WIND_FROM = 0.45  # a gale of this strength starts to show over open land and sea
STORM_WIND_FULL = 0.85  # ... and from this strength it shows in full
STORM_GIVES_WAY = 0.3  # a blizzard or a sandstorm of this strength has taken its place
STORM_LIGHT = 0.30  # how much of its colour the land loses in the dim light of a storm
STORM_DIMS = 0.80  # ... and how bright what is left still is
GUST_ON_LAND = np.array((196, 206, 188))  # the pale side of leaves and bent grass
GUST_ON_SEA = np.array((122, 150, 162))  # a heaving grey-green swell
GUST_SHOWS_ON_LAND = 0.34  # how far the land goes towards that colour in a full gust
GUST_SHOWS_ON_SEA = 0.26  # ... and the sea
WIND_STREAK = np.array((226, 234, 226))  # a streak of wind over land; over the sea it is FOAM
WIND_STREAKS_FROM = 0.25  # from this strength of storm streaks of wind are seen
WIND_STREAKS = 0.045  # the share of the cells that carry a streak in a full storm
RAIN_DRIVES_FROM = 0.3  # in a storm of this strength rain no longer falls: it rides in the wind
RAIN_IN_STREAKS = 1.7  # so many times more streaks of wind where they carry rain
RAIN_CURTAIN = 0.38  # how much thicker the veil of the rain is in a full gust

# ----- Snow -----
SNOW_VEIL = np.array((206, 214, 228))  # what the characters fade to under snowfall
SNOW_SHADE = np.array((150, 162, 186))  # ... and the ground: grey, so white flakes show
SNOWFLAKE = np.array((246, 248, 255))
SNOWFLAKES_FROM = 0.15  # lighter snow than this is a veil only
SNOW_SHARE = 0.55  # the share of the columns that carry flakes
SNOW_GAP = 4  # rows between two flakes in the same column
SNOW_IS_SLOWER = 4  # a flake falls one row in this many frames


def paint_weather(
    console: tcod.console.Console,
    world: World,
    weather: Weather,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    frame: int = 0,
) -> None:
    """Paint the weather over a drawn piece of map.

    The arguments are those of ``draw_world``: call this right after it and
    before ``light_the_map``. ``weather`` is the weather of exactly the
    regions in view: ``weather_at(..., camera_x, camera_y, width, height)``.
    ``frame`` counts the steps of the animation.
    """
    cells = console.rgb[x : x + width, y : y + height]
    columns = camera_x + np.arange(width)[:, np.newaxis] + np.zeros((1, height), dtype=int)
    rows = camera_y + np.arange(height)[np.newaxis, :] + np.zeros((width, 1), dtype=int)
    lines = _lines_to_keep(world, columns, rows)
    paint_weather_on(cells, weather, columns, rows, lines, _sea(world, columns, rows), frame)


def paint_weather_on(
    cells: np.ndarray,
    weather: Weather,
    columns: np.ndarray,
    rows: np.ndarray,
    lines: np.ndarray,
    sea: np.ndarray,
    frame: int = 0,
) -> None:
    """Paint the weather over drawn cells of any map: the world map or a local map.

    ``cells`` is a piece of ``console.rgb``. Every other grid has its shape:
    ``weather`` holds the weather over each cell, ``columns`` and ``rows``
    say where each cell lies (they pick the pattern of rain and snow),
    ``lines`` is True where a line must never be covered (a river, a pass)
    and ``sea`` is True over open water.
    """
    text = cells["fg"][..., :3].astype(float)
    ground = cells["bg"][..., :3].astype(float)
    characters = cells["ch"].copy()
    falling = weather.rain > 0.0
    rain = np.where(falling & ~weather.snowing, weather.rain, 0.0)
    snow = np.where(falling & weather.snowing, weather.rain, 0.0)

    text, ground = _cloud_shadow(text, ground, weather.cloud)
    text, ground = _mist(text, ground, weather.mist, lines, columns, rows, frame)
    # The wind streams along the rows: to the east or to the west.
    direction = np.where(weather.wind_east, 1, -1)
    gust = _gusts(columns, rows, direction, frame)
    storm = _storm_wind(weather)
    driven = (storm > RAIN_DRIVES_FROM) & (rain > RAIN_STROKES_FROM)  # rain that rides in the wind
    text, ground = _rain(text, ground, characters, rain, lines | driven, columns, rows, frame)
    text, ground = _rain_curtains(text, ground, rain, storm * gust, lines)
    _hail(text, characters, weather.hail & (rain > 0.0), lines, columns, rows, frame)
    calm = ~lines & (weather.blizzard < BLIZZARD_FROM)  # where flakes can fall quietly
    text, ground = _snow(text, ground, characters, snow, ~calm, columns, rows, frame)
    where = (characters, lines, columns, rows, direction, frame)
    text, ground = _blizzard(weather.blizzard, gust, text, ground, *where)
    text, ground = _sandstorm(weather.sandstorm, text, ground, *where)
    _whitecaps(text, characters, weather.whitecaps, columns, rows, direction, frame)
    text, ground = _storm_light(text, ground, storm, gust, sea, lines)
    _wind_streaks(text, ground, storm, gust, sea, driven, *where)

    cells["ch"] = characters
    cells["fg"][..., :3] = np.clip(text, 0, 255).astype(np.uint8)
    cells["bg"][..., :3] = np.clip(ground, 0, 255).astype(np.uint8)


def _fade(colours: np.ndarray, towards: np.ndarray, strength: np.ndarray) -> np.ndarray:
    """Move colours towards another colour: not at all at 0.0, all the way at 1.0."""
    return colours + (towards - colours) * strength


def _lines_to_keep(world: World, columns: np.ndarray, rows: np.ndarray) -> np.ndarray:
    """Return which cells show a river or a pass: their line is never covered."""
    inside = (columns >= 0) & (columns < world.width) & (rows >= 0) & (rows < world.height)
    x_on_map = np.clip(columns, 0, world.width - 1)
    y_on_map = np.clip(rows, 0, world.height - 1)
    return inside & (world.river | world.mountain_pass)[x_on_map, y_on_map]


def _cloud_shadow(text: np.ndarray, ground: np.ndarray, cloud: np.ndarray):
    """Darken and grey the land under the clouds."""
    cover = cloud[..., np.newaxis]
    shaded = []
    for colours in (text, ground):
        brightness = (colours * GREY_WEIGHTS).sum(axis=-1, keepdims=True)
        colours = colours + (brightness - colours) * CLOUD_GREY * cover
        shaded.append(colours * (1.0 - CLOUD_SHADOW * cover))
    return shaded[0], shaded[1]


def _rain(text, ground, characters, rain, no_strokes, columns, rows, frame: int):
    """Lay the veil of the rain over the land and let the drops fall.

    ``no_strokes`` is where no drop is drawn: on the lines of rivers and
    passes, and where a storm drives the rain along (see ``_wind_streaks``).
    """
    wet = rain > 0.0
    if not wet.any():
        return text, ground
    downpour = np.clip((rain - DOWNPOUR_FROM) / (1.0 - DOWNPOUR_FROM), 0.0, 1.0)
    veil = (rain * (0.40 + 0.16 * downpour))[..., np.newaxis]
    # The veil shimmers a little, a few times a second.
    shimmer = 1.0 + 0.09 * (2.0 * hash01(7, columns, rows, frame // 4) - 1.0) * wet
    text = _fade(text, RAIN_VEIL * 1.45, veil) * shimmer[..., np.newaxis]
    ground = _fade(ground, RAIN_VEIL, veil) * shimmer[..., np.newaxis]

    # Every drop is a short slanted stroke: a bright head and a faint tail
    # behind it. All drops fall the same way, along the diagonals. Whether a
    # drop falls is chosen per drop, not per diagonal, so the rain is spread
    # at random and does not fall in bands.
    diagonal = columns + rows
    along = rows - frame + (hash01(32, diagonal) * RAIN_GAP).astype(int)
    share = (RAIN_SHARE + 0.35 * downpour) * np.clip(rain * 1.5, 0.0, 1.0)
    falls = (rain > RAIN_STROKES_FROM) & ~no_strokes
    # A drop keeps its number as it falls: row and frame grow together.
    drop = np.floor_divide(along, RAIN_GAP)
    tail = falls & ((along + 1) % RAIN_GAP == 0)
    tail &= hash01(31, diagonal, np.floor_divide(along + 1, RAIN_GAP)) < share
    characters[tail] = ord("/")
    text[tail] = _fade(ground[tail], RAIN_STROKE, 0.38)
    head = falls & (along % RAIN_GAP == 0) & (hash01(31, diagonal, drop) < share)
    characters[head] = ord("/")
    text[head] = _fade(ground[head], RAIN_STROKE, 0.8)
    return text, ground


def _mist(text, ground, mist, lines, columns, rows, frame: int):
    """Let the land fade into the mist."""
    if not (mist > 0.0).any():
        return text, ground
    # The mist drifts slowly and is thicker in one place than in the next.
    breathe = quick_fractal_noise((columns + frame * 0.05) / 5.0, rows / 5.0, 99, 2)
    veil = np.clip(blur(mist) * (1.0 + 0.5 * breathe), 0.0, 1.0) * MIST_THICKNESS
    over_text = np.clip(veil * 1.2, 0.0, 1.0) * np.where(lines, MIST_OVER_LINES, 1.0)
    text = _fade(text, MIST, over_text[..., np.newaxis])
    ground = _fade(ground, MIST, veil[..., np.newaxis])
    return text, ground


def _hail(text, characters, hail, lines, columns, rows, frame: int) -> None:
    """Let hailstones fall where it hails: straight down and fast. Changes the arrays in place."""
    if not hail.any():
        return
    hailing = blur(hail.astype(float), 2) > 0.25  # a little beyond the heart of the storm
    lined_up = (rows - frame + (hash01(62, columns) * HAIL_GAP).astype(int)) % HAIL_GAP == 0
    stones = hailing & (hash01(61, columns) < HAIL_SHARE) & lined_up & ~lines
    characters[stones] = ord("∙")
    text[stones] = HAILSTONE


def _gusts(columns, rows, direction, frame: int) -> np.ndarray:
    """Return the gusts of the wind: waves from 0.0 to 1.0 that roll along the rows.

    Every storm uses the same waves, so that a blizzard, the storm over the
    land next to it and the storm over the sea heave as one.
    """
    wave = quick_fractal_noise(
        (columns - direction * frame * 0.45) / 6.0, rows / 3.5 + frame * 0.012, 91, 2
    )
    return np.clip(wave * 2.2 + 0.5, 0.0, 1.0)


def _sea(world: World, columns, rows) -> np.ndarray:
    """Return which cells of the world map are sea (beyond the edge of the map too)."""
    inside = (columns >= 0) & (columns < world.width) & (rows >= 0) & (rows < world.height)
    x_on_map = np.clip(columns, 0, world.width - 1)
    y_on_map = np.clip(rows, 0, world.height - 1)
    return ~(inside & world.land[x_on_map, y_on_map])


def _storm_wind(weather: Weather):
    """Return how hard the storm blows over open land and sea.

    The strength runs from 0.0 to 1.0. It is 0.0 where a blizzard or a
    sandstorm has taken the place of the storm: those have a look of their own.
    """
    storm = (weather.gale - STORM_WIND_FROM) / (STORM_WIND_FULL - STORM_WIND_FROM)
    for other in (weather.blizzard, weather.sandstorm):
        storm = storm * (1.0 - np.clip(other / STORM_GIVES_WAY, 0.0, 1.0))
    return np.clip(storm, 0.0, 1.0)


def _rain_curtains(text, ground, rain, gust_of_storm, lines):
    """Thicken the veil of the rain in every gust of a storm, so it hangs in rolling curtains."""
    curtain = gust_of_storm * np.clip(rain * 1.5, 0.0, 1.0) * RAIN_CURTAIN
    if not (curtain > 0.0).any():
        return text, ground
    curtain = curtain[..., np.newaxis]
    over_text = np.where(lines, STORM_OVER_LINES, 1.0)[..., np.newaxis]
    text = _fade(text, RAIN_VEIL * 1.45, curtain * over_text)
    ground = _fade(ground, RAIN_VEIL * 1.05, curtain)
    return text, ground


def _storm_light(text, ground, storm, gust, sea, lines):
    """Dim the land and the sea under a storm, and let the gusts roll over them."""
    if not (storm > 0.0).any():
        return text, ground
    strength = storm[..., np.newaxis]
    pale = np.where(sea[..., np.newaxis], GUST_ON_SEA, GUST_ON_LAND)
    shows = np.where(sea, GUST_SHOWS_ON_SEA, GUST_SHOWS_ON_LAND) * gust
    over_text = np.where(lines, STORM_OVER_LINES, 1.0)[..., np.newaxis]
    lit = []
    for colours, over in ((text, over_text), (ground, 1.0)):
        # Storm light: darker and greyer. In a gust the land shows its pale side.
        brightness = (colours * GREY_WEIGHTS).sum(axis=-1, keepdims=True)
        colours = _fade(colours, brightness * STORM_DIMS, strength * STORM_LIGHT * over)
        lit.append(_fade(colours, pale, strength * shows[..., np.newaxis] * over))
    return lit[0], lit[1]


def _wind_streaks(
    text, ground, storm, gust, sea, driven, characters, lines, columns, rows, direction, frame: int
) -> None:
    """Let streaks of wind race along the rows of a storm. Changes the arrays in place.

    Over the sea a streak is spray. Where the storm drives the rain along
    (``driven``) there are more of them, in the colour of the rain.
    """
    blowing = (storm > WIND_STREAKS_FROM) & ~lines
    if not blowing.any():
        return
    # More streaks in a gust, and each one is a bright head with a faint tail behind it.
    share = WIND_STREAKS * (0.35 + 1.3 * gust) * storm * np.where(driven, RAIN_IN_STREAKS, 1.0)
    colour = np.where(sea[..., np.newaxis], FOAM, WIND_STREAK).astype(float)
    colour[driven] = RAIN_STROKE
    across = columns - direction * 2 * frame
    tail = blowing & (hash01(57, across + direction, rows) < share)
    characters[tail] = ord("·")
    text[tail] = _fade(ground[tail], colour[tail], 0.35)
    head = blowing & (hash01(57, across, rows) < share)
    characters[head] = ord("-")
    text[head] = _fade(ground[head], colour[head], 0.7)


def _blizzard(
    blizzard, gust, text, ground, characters, lines, columns, rows, direction, frame: int
):
    """Let a blizzard hide the land in gusts of white, with snow driving sideways."""
    inside = blizzard > BLIZZARD_FROM
    if not inside.any():
        return text, ground
    over_text = np.where(lines, STORM_OVER_LINES, 1.0)[..., np.newaxis]
    # Under the storm the light is dim and blue-grey, so the white of the snow stands out.
    dim = (blizzard * 0.8)[..., np.newaxis]
    ground = _fade(ground, SNOW_SHADE * 0.70, dim)
    text = _fade(text, SNOW_SHADE * 0.92, dim * 0.8 * over_text)
    # Thick snow hides the land: its characters fade into the white.
    white_out = (blizzard * (0.30 + 0.70 * gust))[..., np.newaxis]
    ground = _fade(ground, SNOW_VEIL * 0.97, white_out * 0.80)
    text = _fade(text, SNOW_VEIL, white_out * 0.90 * over_text)

    for number, sideways, down, share, character, whiteness, streak in BLIZZARD_FLAKES:
        across = columns - direction * int(frame * sideways)
        fallen = rows - int(frame * down)
        share_here = share * (0.35 + 1.3 * gust) * np.clip(blizzard * 1.4, 0.0, 1.0)
        if streak:
            # A faint streak behind the fastest flakes shows which way the storm drives.
            behind = inside & ~lines & (hash01(number, across + direction, fallen) < share_here)
            characters[behind] = ord("·")
            text[behind] = _fade(ground[behind], WHITE, 0.45)
        flake = inside & ~lines & (hash01(number, across, fallen) < share_here)
        characters[flake] = ord(character)
        text[flake] = _fade(ground[flake], WHITE, whiteness)
    return text, ground


def _sandstorm(sandstorm, text, ground, characters, lines, columns, rows, direction, frame: int):
    """Let a sandstorm swallow the land in an ochre wall, with sand streaming through it."""
    if not (sandstorm > 0.0).any():
        return text, ground
    wall = np.clip(sandstorm * 1.3, 0.0, 1.0)[..., np.newaxis]
    # The wall billows: lighter and darker clouds of dust roll along with the wind.
    billow = 1.0 + 0.22 * quick_fractal_noise(
        (columns - direction * frame * 0.5) / 3.0, rows / 2.0, 88, 2
    )
    billow = billow[..., np.newaxis]
    over_text = np.where(lines, STORM_OVER_LINES, 1.0)[..., np.newaxis]
    text = _fade(text, SAND * 1.18 * billow, wall * 0.9 * over_text)
    ground = _fade(ground, SAND * 0.9 * billow, wall * 0.84)

    # Sand streams along most of the rows, in dashes that follow each other.
    streaming = (sandstorm > SAND_STREAMS_FROM) & ~lines & (hash01(51, rows) < 0.85)
    place = columns - direction * frame + (hash01(52, rows) * 3).astype(int)
    grains = streaming & (place % 3 == 0)
    characters[grains] = ord("~")
    text[grains] = SAND_LIGHT
    dust = streaming & ((place + direction) % 3 == 0)
    characters[dust] = ord("-")
    text[dust] = _fade(ground[dust], SAND_LIGHT, 0.55)
    return text, ground


def _whitecaps(text, characters, whitecaps, columns, rows, direction, frame: int) -> None:
    """Let the sea break white where a gale blows over it. Changes the arrays in place."""
    rough = whitecaps > WAVES_BREAK_FROM
    if not rough.any():
        return
    # The crests travel slowly with the wind; a harder gale breaks more waves.
    travelled = columns - direction * (frame // 3)
    breaking = rough & (hash01(71, travelled, rows) < 0.09 * whitecaps)
    characters[breaking] = ord("≈")
    text[breaking] = _fade(text[breaking], FOAM, 0.42)


def flash_of(weather: Weather, frame: int) -> tuple[float, tuple[int, int] | None]:
    """Return how bright the lightning is in this frame, and where the bolt strikes.

    The brightness is 1.0 in the frame of a flash, AFTERGLOW in the frame
    after it and 0.0 the rest of the time. The bolt is a cell of the piece
    of map in view, counted from its top left corner, or None when there is
    none in this frame. Which frames flash is fixed, so that a film of the
    game is the same every time; a bigger storm flashes more often.
    """
    storm_size = int(weather.thunder.sum())
    if storm_size == 0:
        return 0.0, None
    per_second = LIGHTNING_PER_SECOND + (LIGHTNING_PER_SECOND_MOST - LIGHTNING_PER_SECOND) * min(
        storm_size / BIG_STORM, 1.0
    )
    chance = per_second / FRAMES_PER_SECOND

    def flashes(frame: int) -> bool:
        first = float(hash01(81, frame)[0]) < chance
        earlier = float(hash01(81, frame - SECOND_FLASH_AFTER)[0]) < chance
        return first or (earlier and float(hash01(82, frame)[0]) < SECOND_FLASH)

    if flashes(frame):
        # The bolt strikes somewhere in the storm.
        strikes = np.argwhere(weather.thunder)
        x, y = strikes[int(float(hash01(83, frame)[0]) * len(strikes))]
        return 1.0, (int(x), int(y))
    return (AFTERGLOW, None) if flashes(frame - 1) else (0.0, None)


def paint_lightning(
    console: tcod.console.Console,
    weather: Weather,
    x: int,
    y: int,
    width: int,
    height: int,
    frame: int,
) -> None:
    """Let lightning light up the thunderstorms on a drawn piece of map.

    Call this after ``light_the_map``: lightning is as bright at night as by
    day. ``weather`` and ``frame`` are those of ``paint_weather``.
    """
    flash, bolt = flash_of(weather, frame)
    if flash == 0.0:
        return
    cells = console.rgb[x : x + width, y : y + height]
    # The whole storm glows faintly; around the bolt it is bright.
    storm = blur(weather.thunder.astype(float), 5)
    glow = 0.3 * storm / storm.max()
    if bolt is not None:
        columns = np.arange(width)[:, np.newaxis]
        rows = np.arange(height)[np.newaxis, :]
        # The light is centred a little below the top of the bolt.
        distance = np.sqrt((columns - bolt[0]) ** 2 + ((rows - bolt[1] - 1.5) * 1.3) ** 2)
        glow = np.maximum(glow, np.clip(1.0 - distance / BOLT_REACH, 0.0, 1.0) ** 1.6)
    lit_up = (glow * flash)[..., np.newaxis]
    text = _fade(cells["fg"][..., :3].astype(float), FLASH_TEXT, lit_up * 0.62)
    ground = _fade(cells["bg"][..., :3].astype(float), FLASH_GROUND, lit_up * 0.42)
    cells["fg"][..., :3] = np.clip(text, 0, 255).astype(np.uint8)
    cells["bg"][..., :3] = np.clip(ground, 0, 255).astype(np.uint8)
    if bolt is not None:
        # The bolt itself: a zigzag of four cells, down from where it starts.
        bolt_x, bolt_y = bolt
        for step in range(BOLT_LENGTH):
            leans_left = (step + bolt[0]) % 2 == 1
            if 0 <= bolt_x < width and 0 <= bolt_y < height:
                cells["ch"][bolt_x, bolt_y] = ord("/") if leans_left else ord("\\")
                cells["fg"][bolt_x, bolt_y, :3] = BOLT
            bolt_x += -1 if leans_left else 1
            bolt_y += 1


def _snow(text, ground, characters, snow, no_flakes, columns, rows, frame: int):
    """Grey the land under the snowfall and let the flakes come down.

    Where ``no_flakes`` is True none are drawn: on the lines of rivers and
    passes, and where a blizzard drives the snow sideways instead.
    """
    white = snow > 0.0
    if not white.any():
        return text, ground
    veil = (snow * 0.32)[..., np.newaxis]
    text = _fade(text, SNOW_VEIL, veil * 0.6)
    ground = _fade(ground, SNOW_SHADE, veil)

    # Flakes fall slowly, and every row sways a column to the side and back.
    slow = frame // SNOW_IS_SLOWER
    sway = ((slow + (hash01(41, rows) * 4).astype(int)) // 3) % 2
    column = columns + sway
    lined_up = (rows - slow + (hash01(43, column) * SNOW_GAP).astype(int)) % SNOW_GAP == 0
    flakes = (hash01(42, column) < SNOW_SHARE) & lined_up & (snow > SNOWFLAKES_FROM) & ~no_flakes
    # Three sizes of flake; the big ones are rare.
    size = hash01(44, column, rows - slow)[flakes]
    characters[flakes] = np.where(size < 0.12, ord("*"), np.where(size < 0.55, ord("∙"), ord("·")))
    text[flakes] = SNOWFLAKE
    return text, ground


def paint_aurora(
    console: tcod.console.Console,
    world: World,
    weather: Weather,
    camera_x: int,
    camera_y: int,
    x: int,
    y: int,
    width: int,
    height: int,
    frame: int = 0,
    lines: np.ndarray | None = None,
    size: float = 1.0,
    strength: float = 1.0,
) -> None:
    """Let the northern lights shine over a drawn piece of map.

    Call this after ``light_the_map``: the lights are brightest in the
    darkest night. The arguments are those of ``paint_weather``. On a local
    map, pass ``lines`` (see ``paint_weather_on``): there the world has no
    rivers or passes to keep. ``size`` makes the curtains that many times
    wider and ``strength`` dims them: up close a cell is much smaller than a
    region, and the sky should not drown the forest.
    """
    aurora = weather.aurora * strength
    if not (aurora > 0.0).any():
        return
    cells = console.rgb[x : x + width, y : y + height]
    columns = camera_x + np.arange(width)[:, np.newaxis] + np.zeros((1, height))
    rows = camera_y + np.arange(height)[np.newaxis, :] + np.zeros((width, 1))
    if lines is None:
        lines = _lines_to_keep(world, columns.astype(int), rows.astype(int))
    columns, rows = columns / size, rows / size
    text = cells["fg"][..., :3].astype(float)
    ground = cells["bg"][..., :3].astype(float)
    # Curtains: narrow rays that hang down the map and sway slowly ...
    sway = 5.0 * quick_fractal_noise(rows / 16.0, frame * 0.012 + 5.0 + 0.0 * rows, 80, 2)
    rays = quick_fractal_noise((columns + sway) / 2.2 + frame * 0.015, 7.7 + rows / 70.0, 77, 2)
    # ... gathered in broad folds that drift.
    fold = quick_fractal_noise((columns + sway) / 11.0, rows / 9.0 - frame * 0.01, 79, 2)
    curtain = (np.clip(rays * 3.0 + fold * 2.2 - 0.1, 0.0, 1.0) * aurora)[..., np.newaxis]
    # Green below, violet where the light is thin: the colour wanders too.
    violet = quick_fractal_noise(columns / 10.0 - frame * 0.01, rows / 5.0, 78, 2) * 2.4 + 0.2
    colour = AURORA_GREEN + (AURORA_VIOLET - AURORA_GREEN) * np.clip(violet, 0.0, 1.0)[..., np.newaxis]

    dim = (aurora * AURORA_DIMS_THE_NIGHT)[..., np.newaxis]

    over_text = np.where(lines, AURORA_OVER_LINES, 1.0)[..., np.newaxis]
    ground = _fade(ground * (1.0 - dim), colour * 0.7, curtain * AURORA_ON_GROUND)
    text = _fade(text * (1.0 - dim * 0.6 * over_text), colour * 1.05, curtain * AURORA_ON_TEXT * over_text)
    cells["fg"][..., :3] = np.clip(text, 0, 255).astype(np.uint8)
    cells["bg"][..., :3] = np.clip(ground, 0, 255).astype(np.uint8)
