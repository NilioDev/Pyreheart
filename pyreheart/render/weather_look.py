"""How the weather looks on the map: cloud shadows, rain and snow.

- **Clouds** are seen by their shadow: the land under a cloud is darker and
  a little greyer. The thicker the cloud, the deeper the shadow.
- **Rain** is a blue-grey veil over the land, with thin slanted strokes
  that all fall the same way. A downpour has more of both.
- **Snow** greys the land a little, so the white flakes show, and the
  flakes come down slowly, swaying.

Rain and snow keep falling while the game waits for the player: the
``frame`` counts on in real time. Where the rain is and how hard it falls
only changes with the clock of the game.

The lines of rivers and mountain passes are never covered by a stroke or a
flake, so they stay easy to follow in any weather.

The weather is painted before the light of day and night (see light.py),
so that at night the rain is as dark as the land it falls on.
"""

import numpy as np
import tcod.console

from pyreheart.game.weather import Weather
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
    text = cells["fg"][..., :3].astype(float)
    ground = cells["bg"][..., :3].astype(float)
    characters = cells["ch"].copy()
    falling = weather.rain > 0.0
    rain = np.where(falling & ~weather.snowing, weather.rain, 0.0)
    snow = np.where(falling & weather.snowing, weather.rain, 0.0)
    lines = _lines_to_keep(world, columns, rows)

    text, ground = _cloud_shadow(text, ground, weather.cloud)
    text, ground = _rain(text, ground, characters, rain, lines, columns, rows, frame)
    text, ground = _snow(text, ground, characters, snow, lines, columns, rows, frame)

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


def _rain(text, ground, characters, rain, lines, columns, rows, frame: int):
    """Lay the veil of the rain over the land and let the drops fall."""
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
    # behind it. All drops fall the same way, each along its own diagonal.
    diagonal = columns + rows
    along = rows - frame + (hash01(32, diagonal) * RAIN_GAP).astype(int)
    share = (RAIN_SHARE + 0.35 * downpour) * np.clip(rain * 1.5, 0.0, 1.0)
    dropping = (hash01(31, diagonal) < share) & (rain > RAIN_STROKES_FROM) & ~lines
    tail = dropping & ((along + 1) % RAIN_GAP == 0)
    characters[tail] = ord("/")
    text[tail] = _fade(ground[tail], RAIN_STROKE, 0.38)
    head = dropping & (along % RAIN_GAP == 0)
    characters[head] = ord("/")
    text[head] = _fade(ground[head], RAIN_STROKE, 0.8)
    return text, ground


def _snow(text, ground, characters, snow, lines, columns, rows, frame: int):
    """Grey the land under the snowfall and let the flakes come down."""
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
    flakes = (hash01(42, column) < SNOW_SHARE) & lined_up & (snow > SNOWFLAKES_FROM) & ~lines
    # Three sizes of flake; the big ones are rare.
    size = hash01(44, column, rows - slow)[flakes]
    characters[flakes] = np.where(size < 0.12, ord("*"), np.where(size < 0.55, ord("∙"), ord("·")))
    text[flakes] = SNOWFLAKE
    return text, ground
