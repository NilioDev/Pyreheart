"""The weather: clouds, rain, snow, wind, mist, thunder and the northern lights at any moment.

The weather is built the way real weather works, kept simple:

1. **Lows.** About once a day a low (a depression) is born over the sea
   west of the map. It crosses the middle of the world on the west wind in
   five to seven days, deepens and fills again. Each low drags a ragged
   band of rain along, shaped like a comma, and the wind turns around it.
2. **Belts.** A high sits over the latitudes of the desert and keeps the
   sky clear there. Another one sits on the pole.
3. **Afternoon showers.** In the warm, wet lands every day builds its own
   showers: clouds from late morning, thunder in the afternoon, a clear night.
4. **Mountains.** More rain falls where the wind climbs a range, less
   behind it.
5. **Mist.** After a calm, clear night mist hangs over damp ground until
   the morning sun burns it off. A cold sea gives banks of fog in summer.
6. **Storms** are rare, as in the real world. Only the deepest lows bring
   one: a few days a year on land, where the wind is slowed down, and a few
   weeks a year on the open sea. A storm shows in what it blows over: snow
   on frozen ground (a blizzard), white crests on the sea. The dry sand of
   the desert is lifted by less than a storm, so a sandstorm comes a little
   more often. Thunder and hail only come from the most violent showers.
7. **The northern lights.** In the far north the sky can light up at night.
   Not every night: three in ten have none, most have some and the best
   are full of it. They are only seen in the dark and under an open sky.

Nothing is stored. The weather of any moment is worked out from three
things: the world, the clock and the *weather number*. The weather number
is picked at random when a new game starts. So the same world gets other
weather in every new game, while within one game the weather of a moment
is always the same, however often it is asked for.

This file only works out *what* the weather is. How it looks on the map is
another step.

A note on exactness: the world itself is generated with nothing but plus,
minus, times, divide and square root, so that every computer makes exactly
the same world. The weather also uses sines and powers. Two computers can
differ in the last decimal there, which no one can see.

A note on speed: while the hours pass on screen the weather is worked out
many times a second. That is why it uses the quick noise of quick_noise.py.
"""

import secrets
from dataclasses import dataclass

import numpy as np

from pyreheart.game.clock import HOURS_PER_DAY, MINUTES_PER_HOUR, Clock
from pyreheart.game.quick_noise import quick_fractal_noise
from pyreheart.game.seasons import SEA_SWING, sea_ice_now, season_swing
from pyreheart.game.sun import sunlight, warmth_of_year
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.climate import east_wind_share
from pyreheart.worldgen.generator import latitude_beyond, sea_temperature_beyond
from pyreheart.worldgen.noise import derive_seed, hash01, smoothstep
from pyreheart.worldgen.world import World

# ----- Lows -----
HOURS_BETWEEN_LOWS = 26.0  # a new low is born about once a day
LOWS_REMEMBERED = 8  # a low lives a week at most, so older ones are gone
LOW_STARTS_AT = -20.0  # the column where a low is born: over the sea, west of the map

# The shape of the rain around a low: a comma, as on a weather map. A ragged
# head of cloud with one tail, and every low a little different.
BAND_CURL = 1.15  # how tightly the band of rain winds around the centre
BAND_CURL_VARIES = 0.45  # ... and how much that differs from low to low
BAND_WIDTH = 0.62  # how wide the band of rain is
CLOUD_BAND_WIDTH = 1.15  # the cloud reaches further than the rain
HEAD_SIZE = 3.9  # the rain around the centre itself, in regions
RAGGED = 3.2  # how far, in regions, the clean shape is bent out of line
SHOWERS_IN_BAND = 0.75  # how much the rain in the band comes in showers, not as a solid stripe
TURN_PER_HOUR = 2.5  # degrees the showers turn round the centre, with the air

# ----- Belts -----
DESERT_HIGH_AT = 0.31  # the latitude (0.0 warm end, 1.0 pole) of the dry belt
DESERT_HIGH_WIDTH = 0.09

# ----- Wind -----
WIND_FROM_PRESSURE = 12.0  # how hard the wind blows for a difference in pressure
BELTS_IN_WIND = 0.25  # how much of the pressure of the belts counts for the wind (see below)
# A storm is rare. Only the deepest lows bring one, a few times a year, and
# far more often at sea than on land, where hills and woods slow the wind down.
GALE_FROM = 0.95  # wind of this speed starts to count as a gale
GALE_FULL = 1.38  # ... and this is a full storm
LAND_SLOWS_WIND = 0.85  # over land the wind near the ground has this share of its speed
# Dry sand is lifted by less than a gale: a strong wind is enough.
SAND_LIFTS_FROM = 0.74  # wind of this speed starts to lift the sand of the desert
SAND_LIFTS_FULL = 1.07  # ... and this drives a full sandstorm
GUST_FROM_SHOWER = 0.95  # only the heaviest thunder showers send out a front of gusts
GUSTS_SPREAD = 1.6  # the bigger the cluster of showers, the harder its gusts
GUST_STRENGTH = 0.6  # ... and that is a short, hard wind, not a full storm
CALM_BELOW = 0.38  # mist only forms when the wind is weaker than this

# ----- Fronts -----
FRONT_RAINS_FROM = 0.5  # a front this strong starts to rain; 0.45 more and it pours
THUNDER_IN_FRONT = 0.8  # a front with showers this heavy brings thunder (ordinary rain is full at 0.95)
HAIL_IN_FRONT = 1.15  # ... and this heavy, hail: a few days a year

# ----- Temperatures, in degrees Celsius -----
SNOW_BELOW = 0.5  # colder than this, what falls is snow
THUNDER_ABOVE = 14.0  # showers only bring thunder when it is warmer than this
HAIL_BETWEEN = (8.0, 19.0)  # hail falls from the cool fronts of spring and summer

# ----- The northern lights -----
AURORA_FROM = 0.72  # the latitude (0.0 warm end, 1.0 pole) from which the lights can be seen
AURORA_FULL = 0.9  # ... and from here to the pole they are at their brightest
NIGHTS_WITHOUT_AURORA = 0.3  # the share of the nights on which nothing happens
NIGHTS_FULL_OF_AURORA = 0.3  # ... and of the nights on which the lights are at their strongest
AURORA_HIDDEN_BY_CLOUD = (0.4, 0.9)  # from thin cloud that lets them through to cloud that hides them

# Around the grid that is asked for, the weather is worked out a few regions
# further. Wind and gusts look at the regions next to them; this way a region
# gets the same weather whether it lies in the middle of the grid or on its edge.
EDGE = 6

# Damp ground, where mist forms after a clear night.
MIST_BIOMES = (
    Biome.MARSH, Biome.SWAMP, Biome.MANGROVE, Biome.BOG, Biome.FROZEN_BOG, Biome.JUNGLE, Biome.DEEP_FOREST,
)  # fmt: skip
DRY_BIOMES = (Biome.DESERT, Biome.SCRUBLAND)  # where a gale raises sand


def new_weather_number() -> int:
    """Pick the weather number for a new game, at random."""
    return secrets.randbits(32)


@dataclass(frozen=True)
class Low:
    """One low at one moment."""

    number: int  # the how-manieth low since the clock started; lows before that are negative
    x: float  # where its centre is, in regions; it may be off the map
    y: float
    depth: float  # 0.0 when it is born or has filled up, up to about 1.0 at its deepest
    radius: float  # how far its weather reaches, in regions
    age: float  # hours since it was born


@dataclass(frozen=True)
class Weather:
    """The weather of one moment, as grids indexed [x, y] like the world.

    The grids can cover the world or any other block of regions, also
    beyond the edge of the map (see ``weather_at``).
    """

    cloud: np.ndarray  # 0.0 clear sky to 1.0 overcast
    rain: np.ndarray  # 0.0 dry to 1.0 pouring; it falls as snow where ``snowing``
    snowing: np.ndarray  # True where it is cold enough for snow
    thunder: np.ndarray  # True where there is a thunderstorm
    hail: np.ndarray  # True where hail falls
    mist: np.ndarray  # 0.0 none to 1.0 thick: morning mist on land, fog at sea
    gale: np.ndarray  # 0.0 no more than a breeze to 1.0 a full storm
    sandstorm: np.ndarray  # 0.0 to 1.0: a gale over dry land
    blizzard: np.ndarray  # 0.0 to 1.0: a gale over frozen ground or through falling snow
    whitecaps: np.ndarray  # 0.0 to 1.0: a gale over open sea
    wind_east: np.ndarray  # True where the wind blows towards the east, False towards the west
    wind_speed: np.ndarray  # how hard the wind blows; GALE_FROM and up is a gale
    pressure: np.ndarray  # low where a low is, high in the belts
    temperature: np.ndarray  # degrees Celsius at this time of year
    aurora: np.ndarray  # 0.0 none to 1.0: how bright the northern lights are in the sky


def lows_at(weather_number: int, world_height: int, hours: float, warmth: float) -> list[Low]:
    """Return the lows that are alive at this hour.

    ``hours`` are the hours on the clock of the game. ``warmth`` is the
    season, from -1.0 at midwinter to 1.0 at midsummer (see
    ``warmth_of_year``): in winter the lows run further south and are deeper.
    """
    seed = derive_seed(weather_number, "lows")
    alive = []
    newest = int(hours // HOURS_BETWEEN_LOWS)
    for number in range(newest - LOWS_REMEMBERED, newest + 1):
        # Seven fixed random numbers decide the life of this low.
        late, long, north, fast, climbing, deep, wide = (
            float(dice) for dice in hash01(seed, number, np.arange(7))
        )
        born = number * HOURS_BETWEEN_LOWS + late * 12.0
        life = 120.0 + 50.0 * long  # five to seven days
        age = hours - born
        if not 0.0 < age < life:
            continue
        latitude = 0.47 + 0.33 * north + 0.05 * warmth
        speed = 0.6 + 0.35 * fast  # regions per hour
        x = LOW_STARTS_AT + speed * age
        # A low drifts towards the pole while it crosses.
        y = (1.0 - latitude) * world_height - (0.02 + 0.05 * climbing) * age
        # It deepens in its first day and fills up in its last day and a half.
        grown = float(smoothstep(0.0, 25.0, age) * (1.0 - smoothstep(life - 35.0, life, age)))
        depth = (0.62 + 0.38 * deep) * grown * (1.0 - 0.15 * warmth)
        alive.append(Low(number, x, y, depth, 10.0 + 6.0 * wide, age))
    return alive


def aurora_tonight(weather_number: int, hours: float) -> float:
    """Return how strong the northern lights are in the night around this hour.

    0.0 is a night without them, 1.0 a night full of them. A "night" runs
    from noon to noon here, so the strength never jumps in the dark.
    """
    night = int((hours - HOURS_PER_DAY / 2.0) // HOURS_PER_DAY)
    chance = float(hash01(derive_seed(weather_number, "aurora"), night, np.arange(1))[0])
    some = 1.0 - NIGHTS_WITHOUT_AURORA - NIGHTS_FULL_OF_AURORA
    return float(np.clip((chance - NIGHTS_WITHOUT_AURORA) / some, 0.0, 1.0))


def weather_at(
    world: World,
    weather_number: int,
    hours: float,
    year_phase: float,
    first_column: int = 0,
    first_row: int = 0,
    width: int | None = None,
    height: int | None = None,
) -> Weather:
    """Return the weather of one moment for a block of regions.

    ``hours`` are the hours on the clock of the game and ``year_phase`` is
    the time of year (see ``Clock``). Left as it is, the block is the whole
    world. ``first_column``, ``first_row``, ``width`` and ``height`` pick
    another block; it may reach beyond the edge of the map, where the
    weather simply goes on over the open sea.

    ``world`` should be the world of today (see ``world_in_season``), so the
    weather knows where the sea lies under ice.
    """
    width = world.width if width is None else width
    height = world.height if height is None else height
    columns = np.arange(first_column - EDGE, first_column + width + EDGE)[:, np.newaxis]
    rows = np.arange(first_row - EDGE, first_row + height + EDGE)[np.newaxis, :]
    fields = _weather_of(world, weather_number, hours, year_phase, columns, rows)
    return Weather(**{name: grid[EDGE:-EDGE, EDGE:-EDGE] for name, grid in fields.items()})


def weather_now(world: World, weather_number: int, clock: Clock, **block) -> Weather:
    """Return the weather at the time on a clock (see ``weather_at``)."""
    hours = clock.minutes / MINUTES_PER_HOUR
    return weather_at(world, weather_number, hours, clock.year_phase_today, **block)


def _weather_of(
    world: World, weather_number: int, hours: float, year_phase: float, columns, rows
) -> dict[str, np.ndarray]:
    """Work out all the weather for a grid of regions. Returns the fields of ``Weather``."""
    xs = columns + 0.0 * rows  # the column of every region of the grid, as decimals
    ys = rows + 0.0 * columns
    warmth = warmth_of_year(year_phase)
    hour = hours % HOURS_PER_DAY
    day = int(hours // HOURS_PER_DAY)

    ground = _ground_under(world, year_phase, columns, rows)
    latitude, land, wet = ground.latitude, ground.land, ground.wet
    # The sea warms and cools less than the land.
    temperature = ground.average + ground.swing * warmth

    # --- 1 and 2: pressure, from the belts and the lows ---
    desert_high = ground.desert_high
    belts = 0.35 * desert_high + 0.3 * ground.polar_high
    dips = np.zeros_like(xs)  # how far the lows pull the pressure down
    front_rain = np.zeros_like(xs)
    front_cloud = np.zeros_like(xs)
    for low in lows_at(weather_number, world.height, hours, warmth):
        dip, rain, cloud = _around_a_low(low, weather_number, xs, ys)
        dips += dip
        front_rain += rain
        front_cloud += cloud
    pressure = belts - dips

    # --- The wind runs along the lines of equal pressure, anticlockwise round a low ---
    towards_east = ground.towards_east  # the steady wind of each latitude
    # The belts lie still, and the steady wind already is the wind that belongs
    # to them. So they only count for a small part here; otherwise a storm
    # would blow along the edge of every belt all year.
    moving = BELTS_IN_WIND * belts - dips
    wind_x = WIND_FROM_PRESSURE * np.gradient(moving, axis=1) + 0.35 * towards_east
    wind_y = -WIND_FROM_PRESSURE * np.gradient(moving, axis=0)
    wind_speed = np.sqrt(wind_x**2 + wind_y**2)

    # --- 4: mountains wring rain out of the wind and leave the land behind them dry ---
    uphill = wind_x * ground.rise_east + wind_y * ground.rise_south
    climb = blur(np.clip(uphill * 6.0, -1.0, 1.0))
    front_rain = front_rain * np.clip(1.0 + 0.8 * climb, 0.2, 2.0)
    # A front brings more rain to wet lands and hardly any under the desert high.
    front_rain = front_rain * (0.45 + 0.9 * wet) * (1.0 - 0.6 * desert_high)
    rain_of_fronts = np.clip((front_rain - FRONT_RAINS_FROM) / 0.45, 0.0, 1.0)
    # Thunder and hail need more than a wet front: only its most violent showers bring them.
    violent_front = front_rain > THUNDER_IN_FRONT
    hail_front = front_rain > HAIL_IN_FRONT

    # --- 3: the warm wet lands build their own showers every afternoon ---
    warm = smoothstep(14.0, 20.0, temperature)
    wet_season = 0.6 + 0.2 * (warmth + 1.0)
    power = np.clip((wet - 0.35) / 0.35, 0.0, 1.0) * warm * wet_season * land
    carried = towards_east * 0.4 * hour  # the showers drift with the wind through the day
    showers_seed = derive_seed(weather_number, "afternoon showers", day)
    cells = 0.75 * (
        quick_fractal_noise((xs - carried) / 4.5, ys / 4.5, showers_seed, 3)
        + quick_fractal_noise((xs - carried) / 4.5 + hour / 12.0, ys / 4.5 + 20.0, showers_seed + 1, 3)
    )
    building = smoothstep(9.5, 14.0, hour) * (1.0 - smoothstep(19.5, 23.0, hour))
    bursting = smoothstep(12.0, 16.5, hour) * (1.0 - smoothstep(19.0, 22.5, hour))
    heap_cloud = np.clip((cells - (0.45 - 0.6 * power * building)) / 0.3, 0.0, 1.0)
    heap_cloud = heap_cloud * (power > 0.05)
    shower = np.clip((cells - (0.5 - 0.45 * power * bursting)) / 0.2, 0.0, 1.0)
    shower = shower * (power * bursting > 0.05)

    # --- Fair-weather clouds: small and drifting, mostly by day. They carry no rain. ---
    # Two layers drift at different speeds; where they meet, a cloud forms, grows and melts away.
    drift = towards_east * 0.8 * hours
    fair_seed = derive_seed(weather_number, "fair clouds")
    puffs = 0.75 * (
        quick_fractal_noise((xs - drift) / 7.0, ys / 5.0, fair_seed, 3)
        + quick_fractal_noise((xs - drift * 0.55) / 6.0, ys / 5.0 + hours / 40.0, fair_seed + 1, 3)
    )
    by_day = smoothstep(8.0, 13.0, hour) * (1.0 - smoothstep(17.0, 21.0, hour))
    fair = np.clip((puffs - 0.14) / 0.3, 0.0, 1.0) * (0.3 + 0.25 * by_day)
    fair = fair * (1.0 - 0.7 * desert_high)

    # --- What falls, and from what cloud ---
    rain = np.sqrt(np.maximum(rain_of_fronts, shower))
    cloud = np.clip(np.maximum.reduce([front_cloud * 1.7, heap_cloud * 0.9, fair, rain]), 0.0, 1.0)
    snowing = temperature < SNOW_BELOW
    thunder = ((shower > 0.7) & (temperature > THUNDER_ABOVE)) | (
        violent_front & (temperature > THUNDER_ABOVE + 1.0)
    )
    coolest, warmest = HAIL_BETWEEN
    hail = land & hail_front & (temperature > coolest) & (temperature < warmest)
    hail = hail & (warmth > -0.2)  # not in the heart of winter

    # --- 6: strong wind, and the gusts that run out from under a thunderstorm ---
    heavy_shower = (shower > GUST_FROM_SHOWER).astype(float)
    gust = np.clip(blur(heavy_shower, 3) * GUSTS_SPREAD, 0.0, 1.0) * GUST_STRENGTH
    near_the_ground = wind_speed * np.where(land, LAND_SLOWS_WIND, 1.0)
    gale = (near_the_ground - GALE_FROM) / (GALE_FULL - GALE_FROM)
    gale = np.clip(np.maximum(gale, gust), 0.0, 1.0)
    lifting = (near_the_ground - SAND_LIFTS_FROM) / (SAND_LIFTS_FULL - SAND_LIFTS_FROM)
    lifting = np.clip(np.maximum(lifting, gust), 0.0, 1.0)  # wind that is strong enough to lift sand
    frozen_ground = land & (temperature < 0.0)
    sand = np.clip(lifting * 1.6, 0.0, 1.0) * ground.dry_land * (rain == 0.0)
    sandstorm = np.clip(blur(sand, 2) * 2.0, 0.0, 1.0) * land
    blizzard = np.clip(gale * 1.5, 0.0, 1.0) * (frozen_ground | (snowing & (rain > 0.0)))

    # --- 5: mist after a calm, clear night over damp ground; fog on a cold summer sea ---
    calm = 1.0 - np.clip((wind_speed - CALM_BELOW) / 0.4, 0.0, 1.0)
    clear = 1.0 - np.clip(np.maximum(front_cloud, rain), 0.0, 1.0)
    morning = smoothstep(2.0, 5.0, hour) * (1.0 - smoothstep(8.0, 10.5, hour))
    patches = quick_fractal_noise(xs / 8.0, ys / 8.0, derive_seed(weather_number, "mist", day), 3)
    mist = ground.damp * np.clip(0.6 + patches * 1.2, 0.0, 1.0) * morning * calm * clear
    banks = quick_fractal_noise(xs / 8.0, ys / 5.0 + hours / 50.0, derive_seed(weather_number, "fog"), 3)
    cold_sea = ground.open_sea & (temperature < 9.0) & (temperature > -4.0)
    fog = np.clip((banks - 0.12) / 0.25, 0.0, 1.0) * calm * clear * cold_sea
    fog = fog * max(warmth, 0.0) * (0.5 + 0.5 * morning)
    mist = np.maximum(mist, blur(fog))

    # --- 7: the northern lights: in the far north, in the dark, under an open sky ---
    daylight, _ = sunlight(hours, latitude, (xs + 0.5) / world.width, warmth)
    dark = np.clip(1.0 - 2.0 * daylight, 0.0, 1.0)  # they fade in once the dusk is half over
    far_north = smoothstep(AURORA_FROM, AURORA_FULL, latitude)
    open_sky = (1.0 - smoothstep(*AURORA_HIDDEN_BY_CLOUD, cloud)) * (1.0 - blizzard) * (1.0 - mist)
    aurora = aurora_tonight(weather_number, hours) * dark * far_north * open_sky

    return dict(
        cloud=cloud, rain=rain, snowing=snowing, thunder=thunder, hail=hail, mist=mist,
        gale=gale, sandstorm=sandstorm, blizzard=blizzard, whitecaps=gale * ground.open_sea,
        wind_east=wind_x >= 0.0, wind_speed=wind_speed, pressure=pressure, temperature=temperature,
        aurora=aurora,
    )  # fmt: skip


@dataclass(frozen=True)
class _Ground:
    """What the weather needs to know about a grid of regions. It does not change within a day."""

    latitude: np.ndarray  # 0.0 at the warm end to 1.0 at the pole
    land: np.ndarray  # True on land, lakes included
    open_sea: np.ndarray  # True on sea that is not under ice
    dry_land: np.ndarray  # True where a gale raises sand
    damp: np.ndarray  # 0.0 to 1.0: how damp the ground is, for mist
    wet: np.ndarray  # how wet the climate is: 0.0 bone dry to 1.0 the wettest jungle
    average: np.ndarray  # the average temperature of the year
    swing: np.ndarray  # degrees warmer at midsummer than on average
    rise_east: np.ndarray  # how steeply the land rises towards the east
    rise_south: np.ndarray  # ... and towards the south
    desert_high: np.ndarray  # 1.0 in the middle of the dry belt, 0.0 far from it
    polar_high: np.ndarray  # 1.0 at the pole, 0.0 away from it
    towards_east: np.ndarray  # the steady wind of each latitude: 1.0 to the east, -1.0 to the west


# The ground that was worked out last, and what it was the ground of.
_last_ground: tuple[World, tuple, _Ground] | None = None


def _ground_under(world: World, year_phase: float, columns, rows) -> _Ground:
    """Return the ground under a grid of regions, which may reach beyond the map.

    The answer is kept: while the hours pass on screen the weather is asked
    for again and again over the same piece of the same world.
    """
    global _last_ground
    asked = (year_phase, int(columns[0, 0]), int(columns[-1, 0]), int(rows[0, 0]), int(rows[0, -1]))
    if _last_ground is not None and _last_ground[0] is world and _last_ground[1] == asked:
        return _last_ground[2]

    inside = (columns >= 0) & (columns < world.width) & (rows >= 0) & (rows < world.height)
    x_on_map = np.clip(columns, 0, world.width - 1)
    y_on_map = np.clip(rows, 0, world.height - 1)
    latitude = latitude_beyond(world, rows) + 0.0 * columns
    land = inside & world.land[x_on_map, y_on_map]
    lake = inside & world.lake[x_on_map, y_on_map]
    biome = world.biome[x_on_map, y_on_map]
    ice_at_sea = np.where(
        inside, biome == int(Biome.PACK_ICE), sea_ice_now(world, columns, rows, year_phase)
    )
    ground_height = np.where(land, world.elevation[x_on_map, y_on_map], 0.0)
    # The open sea is neither dry nor wet: somewhere in between.
    wet = np.sqrt(np.clip(world.rainfall[x_on_map, y_on_map] / 2800.0, 0.0, 1.0))
    ground = _Ground(
        latitude=latitude,
        land=land,
        open_sea=~land & ~lake & ~ice_at_sea,
        dry_land=land & np.isin(biome, [int(kind) for kind in DRY_BIOMES]),
        damp=_damp_ground(world)[x_on_map, y_on_map] * land,
        wet=np.where(inside, wet, 0.42),
        average=np.where(
            inside, world.temperature[x_on_map, y_on_map], sea_temperature_beyond(world, columns, rows)
        ),
        swing=season_swing(latitude) * np.where(land, 1.0, SEA_SWING),
        rise_east=np.gradient(ground_height, axis=0),
        rise_south=np.gradient(ground_height, axis=1),
        desert_high=np.exp(-(((latitude - DESERT_HIGH_AT) / DESERT_HIGH_WIDTH) ** 2)),
        polar_high=smoothstep(0.88, 1.0, latitude),
        towards_east=1.0 - 2.0 * east_wind_share(latitude),
    )
    _last_ground = (world, asked, ground)
    return ground


def _around_a_low(
    low: Low, weather_number: int, xs: np.ndarray, ys: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Return what one low adds to every region: its dip in pressure, its rain and its cloud."""
    east = xs - low.x  # how far every region lies east and north of the centre
    north = -(ys - low.y)
    distance = np.sqrt(east * east + north * north)
    dip = low.depth * np.exp(-(distance * distance) / (2.0 * (0.7 * low.radius) ** 2))

    # Nothing in the sky is a clean curve: bend the picture a little, differently
    # for every low. The bends travel with the low and change slowly as it ages.
    bend_seed = derive_seed(weather_number, "shape of a low", low.number)
    drift = low.age / 55.0
    east = east + RAGGED * quick_fractal_noise(east / 9.0 + drift, north / 9.0, bend_seed, 3)
    north = north + RAGGED * quick_fractal_noise(east / 9.0 + 40.0, north / 9.0 - drift, bend_seed + 1, 3)
    distance = np.sqrt(east * east + north * north)
    angle = np.arctan2(north, east)
    own = float(hash01(bend_seed, 0)[0])  # one fixed random number: the character of this low

    # The cold front: a band that leaves the centre towards the north and
    # winds outward, to trail away to the south. That is the tail of the comma.
    curl = BAND_CURL * (1.0 + BAND_CURL_VARIES * (2.0 * own - 1.0))
    band_angle = np.radians(75.0 + 40.0 * own) - curl * np.log(np.maximum(distance, 1.0) / 2.0)
    off_band = _wrapped(angle - band_angle)
    away_from_centre = smoothstep(1.0, 3.0, distance)
    reach = np.exp(-((distance / (1.25 * low.radius)) ** 2)) * away_from_centre
    cold_front = np.exp(-((off_band / BAND_WIDTH) ** 2)) * reach
    # The warm front runs ahead of it, wider and weaker.
    off_warm = _wrapped(angle - band_angle - 1.35)
    warm_reach = np.exp(-((distance / (0.8 * low.radius)) ** 2)) * away_from_centre
    warm_front = np.exp(-((off_warm / 0.6) ** 2)) * warm_reach
    head = np.exp(-((distance / HEAD_SIZE) ** 2))  # the head of the comma, at the centre
    rain = low.depth * (cold_front + 0.6 * warm_front + head)

    # Inside the band the rain comes in showers. They turn slowly round the
    # low, as the air does, and each one grows and dies.
    turn = np.radians(TURN_PER_HOUR * low.age)
    round_x = east * np.cos(turn) - north * np.sin(turn)
    round_y = east * np.sin(turn) + north * np.cos(turn)
    showers = 0.72 * (
        quick_fractal_noise(round_x / 3.5, round_y / 3.5, bend_seed + 2, 3)
        + quick_fractal_noise(round_x / 3.5 + low.age / 18.0, round_y / 3.5 + 30.0, bend_seed + 3, 3)
    )
    rain = rain * np.clip(1.0 + SHOWERS_IN_BAND * 2.2 * showers, 0.25, 1.9)

    cloud = low.depth * (
        np.exp(-((off_band / CLOUD_BAND_WIDTH) ** 2)) * np.exp(-((distance / (1.4 * low.radius)) ** 2))
        + 0.8 * np.exp(-((distance / (0.6 * low.radius)) ** 2))
    )
    return dip, rain, cloud


def _wrapped(angle: np.ndarray) -> np.ndarray:
    """Bring angles (in radians) back to between minus half a turn and half a turn."""
    return (angle + np.pi) % (2.0 * np.pi) - np.pi


def blur(field: np.ndarray, times: int = 1) -> np.ndarray:
    """Spread every value a little over the four regions next to it."""
    for _ in range(times):
        padded = np.pad(field, 1, mode="edge")
        field = (
            padded[1:-1, 1:-1] * 2.0
            + padded[:-2, 1:-1] + padded[2:, 1:-1] + padded[1:-1, :-2] + padded[1:-1, 2:]
        ) / 6.0  # fmt: skip
    return field


def _damp_ground(world: World) -> np.ndarray:
    """Return how damp the ground of every region is, 0.0 to 1.0: where mist can form.

    Wetlands, jungle, deep forest, rivers and lakes are damp, and the
    dampness spreads a little to the regions around them.
    """
    damp = np.isin(world.biome, [int(kind) for kind in MIST_BIOMES]) | world.river | world.lake
    return np.clip(blur(damp.astype(float), 2) * 1.6, 0.0, 1.0)


# ----- The weather in words -----

HEAVY = 0.7  # rain or snow from this strength up is called heavy
LIGHT = 0.2  # ... and below this light


def describe_weather(weather: Weather, x: int = 0, y: int = 0) -> str:
    """Return the weather of one region of a ``Weather`` in a word or two.

    ``x`` and ``y`` count from the first column and row of the block that the
    weather was worked out for. The most striking thing is named: a
    thunderstorm before the rain it comes with, rain before the clouds.
    """
    rain = float(weather.rain[x, y])
    if weather.thunder[x, y]:
        return "Thunderstorm"
    if weather.hail[x, y]:
        return "Hail"
    if weather.blizzard[x, y] > 0.3:
        return "Blizzard"
    if weather.sandstorm[x, y] > 0.45:
        return "Sandstorm"
    if rain > 0.0:
        falling = "snow" if weather.snowing[x, y] else "rain"
        if rain >= HEAVY:
            return f"Heavy {falling}"
        return f"Light {falling}" if rain < LIGHT else falling.capitalize()
    if weather.mist[x, y] > 0.35:
        return "Mist"
    if weather.gale[x, y] > 0.8:
        return "Storm wind"
    if weather.aurora[x, y] > 0.3:
        return "Northern lights"
    cloud = float(weather.cloud[x, y])
    if cloud > 0.7:
        return "Overcast"
    return "Cloudy" if cloud > 0.3 else "Clear sky"


HEARD_IN_STEPS_OF = 0.1  # the strength of the weather is told in tenths


def weather_strengths(weather: Weather, x: int = 0, y: int = 0) -> dict[str, float]:
    """Return how strong every kind of weather is in one region of a ``Weather``.

    The kinds are those of ``WEATHER_KINDS`` in events.py: rain, snow, hail,
    wind, mist, sandstorm and thunder. Each strength runs from 0.0 (not
    there) to 1.0 (as hard as it gets), in tenths, so that a small change
    is not worth telling. Whatever is there at all counts as at least 0.1.

    What falls is either rain or snow, never both. Wind is the gale: a
    breeze is 0.0. A blizzard has no kind of its own: it is the wind, and
    the snow if it falls.
    """
    falling = float(weather.rain[x, y])
    snowing = bool(weather.snowing[x, y])
    strengths = {
        "rain": 0.0 if snowing else falling,
        "snow": falling if snowing else 0.0,
        "hail": 1.0 if weather.hail[x, y] and falling > 0.0 and not snowing else 0.0,
        "wind": float(weather.gale[x, y]),
        "mist": float(weather.mist[x, y]),
        "sandstorm": float(weather.sandstorm[x, y]),
        "thunder": 1.0 if weather.thunder[x, y] else 0.0,
    }
    return {kind: _in_steps(strength) for kind, strength in strengths.items()}


def _in_steps(strength: float) -> float:
    """Round a strength to tenths, but never round something that is there down to nothing."""
    if strength <= 0.0:
        return 0.0
    steps = max(round(min(strength, 1.0) / HEARD_IN_STEPS_OF), 1)
    return round(steps * HEARD_IN_STEPS_OF, 1)
