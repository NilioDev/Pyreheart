"""Tests for the weather: lows, rain, snow, wind and mist, and the weather number."""

import numpy as np
import pytest

from pyreheart.game import Game
from pyreheart.game.clock import DAYS_PER_YEAR, HOURS_PER_DAY, MINUTES_PER_DAY
from pyreheart.game.seasons import world_in_season
from pyreheart.game.events import WEATHER_KINDS, WeatherChanged
from pyreheart.game.weather import (
    AURORA_FROM,
    HOURS_BETWEEN_LOWS,
    LOW_STARTS_AT,
    SNOW_BELOW,
    THUNDER_ABOVE,
    Weather,
    _damp_ground,
    describe_weather,
    lows_at,
    aurora_tonight,
    new_weather_number,
    weather_at,
    weather_strengths,
)
from pyreheart.ui.map_screen import JOURNEY_PANEL, MapScreen
from pyreheart.ui.panels import new_console
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import Biome

SUMMER, WINTER = 0.375, 0.875  # the middle of summer and of winter
NUMBER = 7  # a weather number


@pytest.fixture(scope="module")
def world():
    return world_in_season(generate_world(4), SUMMER)


@pytest.fixture(scope="module")
def a_summer(world) -> list[Weather]:
    """The weather of the whole world at forty moments, spread over ten days and all hours."""
    return [weather_at(world, NUMBER, 1000.0 + 6.1 * moment, SUMMER) for moment in range(40)]


def fields(weather: Weather) -> dict[str, np.ndarray]:
    return {name: getattr(weather, name) for name in weather.__dataclass_fields__}


def test_the_same_weather_number_gives_the_same_weather(world):
    first = weather_at(world, NUMBER, 1234.5, SUMMER)
    again = weather_at(world, NUMBER, 1234.5, SUMMER)
    other = weather_at(world, NUMBER + 1, 1234.5, SUMMER)
    for name, grid in fields(first).items():
        assert grid.shape == (world.width, world.height)
        assert np.array_equal(grid, getattr(again, name))
    assert not np.array_equal(first.rain, other.rain)
    assert not np.array_equal(first.cloud, other.cloud)


def test_every_new_game_has_weather_of_its_own():
    assert new_weather_number() != new_weather_number()
    first, second = Game.new(1), Game.new(1)
    assert first.weather_number != second.weather_number
    assert (first.world.biome == second.world.biome).all()  # the same world
    # A number can be given, for tests and pictures.
    assert Game.new(1, weather_number=NUMBER).weather_number == NUMBER


def test_a_region_has_the_same_weather_in_every_block_that_holds_it(world):
    whole = weather_at(world, NUMBER, 1234.5, SUMMER)
    # A block that reaches 8 regions beyond the map on every side.
    wide = weather_at(world, NUMBER, 1234.5, SUMMER, -8, -8, world.width + 16, world.height + 16)
    for name, grid in fields(whole).items():
        beyond = getattr(wide, name)
        assert beyond.shape == (world.width + 16, world.height + 16)
        assert np.allclose(grid, beyond[8:-8, 8:-8])
    # ... and a block of one single region.
    one = weather_at(world, NUMBER, 1234.5, SUMMER, 30, 40, 1, 1)
    for name, grid in fields(whole).items():
        assert np.allclose(grid[30, 40], getattr(one, name)[0, 0])


def test_all_strengths_run_from_zero_to_one(a_summer):
    for weather in a_summer:
        for name in ("cloud", "rain", "mist", "gale", "sandstorm", "blizzard", "whitecaps"):
            grid = getattr(weather, name)
            assert np.isfinite(grid).all()
            assert grid.min() >= 0.0 and grid.max() <= 1.0


def test_lows_are_born_in_the_west_and_cross_to_the_east():
    numbers = set()
    for hours in np.arange(0.0, 400.0, 6.0):
        lows = lows_at(NUMBER, 88, float(hours), 0.0)
        assert 3 <= len(lows) <= 8  # a new one about every day, each for five to seven days
        numbers.update(low.number for low in lows)
        for low in lows:
            assert 0.0 <= low.depth <= 1.0
            later = [after for after in lows_at(NUMBER, 88, hours + 6.0, 0.0) if after.number == low.number]
            if later:
                assert later[0].x > low.x  # moving east
                assert later[0].y < low.y  # and drifting towards the pole
    assert len(numbers) >= 400.0 / HOURS_BETWEEN_LOWS
    young = [low for low in lows_at(NUMBER, 88, 300.0, 0.0) if low.age < 10.0]
    assert all(low.x < LOW_STARTS_AT + 10.0 and low.depth < 0.5 for low in young)


def test_lows_are_deeper_and_run_further_south_in_winter():
    for hours in (100.0, 250.0, 400.0):
        summer = {low.number: low for low in lows_at(NUMBER, 88, hours, 1.0)}
        winter = {low.number: low for low in lows_at(NUMBER, 88, hours, -1.0)}
        assert summer.keys() == winter.keys()
        for number, low in summer.items():
            assert winter[number].depth > low.depth
            assert winter[number].y > low.y  # a higher row lies further south


def test_the_wind_turns_anticlockwise_around_a_low(world):
    hours = 1234.5
    low = max(lows_at(NUMBER, world.height, hours, 1.0), key=lambda low: low.depth)
    x, y = round(low.x), round(low.y)
    weather = weather_at(world, NUMBER, hours, SUMMER, x - 6, y - 6, 13, 13)
    assert weather.pressure[6, 6] < weather.pressure[0, 6]  # lowest in the middle
    assert weather.wind_east[6, 11]  # south of the centre the wind blows east
    assert not weather.wind_east[6, 1]  # north of it west


def test_the_desert_belt_is_dry_and_the_middle_of_the_world_is_wet(world, a_summer):
    rainy = np.mean([weather.rain > 0.0 for weather in a_summer], axis=0)
    desert = world.biome == int(Biome.DESERT)
    rows = np.broadcast_to(np.arange(world.height), rainy.shape)
    middle = world.land & (rows > 0.25 * world.height) & (rows < 0.5 * world.height)
    assert desert.any() and middle.any()
    assert rainy[desert].mean() < 0.05
    assert 0.08 < rainy[middle].mean() < 0.2  # it rains there often, but far from always


def test_the_jungle_gets_its_showers_in_the_afternoon(world):
    jungle = world.biome == int(Biome.JUNGLE)
    night, afternoon = [], []
    for day in range(40, 52):
        night.append(weather_at(world, NUMBER, day * 24.0 + 5.0, SUMMER).rain[jungle] > 0.0)
        afternoon.append(weather_at(world, NUMBER, day * 24.0 + 17.0, SUMMER).rain[jungle] > 0.0)
    assert np.mean(afternoon) > 0.08
    assert np.mean(night) < 0.25 * np.mean(afternoon)


def test_each_kind_of_weather_only_comes_where_it_can(world, a_summer):
    winter_world = world_in_season(generate_world(4), WINTER)
    a_winter = [weather_at(winter_world, NUMBER, 1000.0 + 6.1 * moment, WINTER) for moment in range(20)]
    seen = set()
    for today, moments in ((world, a_summer), (winter_world, a_winter)):
        sea = ~today.land
        pack_ice = today.biome == int(Biome.PACK_ICE)
        dry = np.isin(today.biome, (int(Biome.DESERT), int(Biome.SCRUBLAND)))
        for weather in moments:
            assert (weather.temperature[weather.snowing] < SNOW_BELOW).all()
            assert (weather.temperature[weather.thunder] > THUNDER_ABOVE).all()
            assert (weather.rain[weather.thunder] > 0.0).all()
            assert not (weather.hail & sea).any()
            assert not (weather.whitecaps[today.land | pack_ice] > 0.0).any()
            assert not (weather.sandstorm[sea] > 0.0).any()
            cold = weather.temperature < SNOW_BELOW
            assert not (weather.blizzard[~cold] > 0.0).any()
            assert not (weather.mist[pack_ice] > 0.5).any()
            for name in ("thunder", "hail", "snowing"):
                seen.update([name] if getattr(weather, name).any() else [])
            for name in ("mist", "sandstorm", "blizzard", "whitecaps"):
                seen.update([name] if (getattr(weather, name) > 0.5).any() else [])
            if (weather.sandstorm > 0.5).any():
                assert dry[weather.sandstorm > 0.5].mean() > 0.5  # sand rises over dry land
    # Over these moments every kind of weather turned up somewhere.
    assert seen == {"thunder", "hail", "snowing", "mist", "sandstorm", "blizzard", "whitecaps"}


def test_morning_mist_hangs_over_damp_ground_and_is_gone_by_noon(world):
    damp = world.biome == int(Biome.SWAMP)
    # Desert without a river or a lake near it: nothing for mist to rise from.
    dry = (world.biome == int(Biome.DESERT)) & (_damp_ground(world) == 0.0)
    assert damp.any() and dry.any()
    morning = np.mean([weather_at(world, NUMBER, day * 24.0 + 6.0, SUMMER).mist for day in range(40, 50)], axis=0)
    noon = np.mean([weather_at(world, NUMBER, day * 24.0 + 12.0, SUMMER).mist for day in range(40, 50)], axis=0)
    assert morning[damp].mean() > 0.2
    assert morning[dry].max() == 0.0
    assert noon[damp].max() == 0.0  # only fog from a cold sea lasts the day


def test_no_storm_blows_all_year_along_the_edge_of_a_belt(world, a_summer):
    stormy = np.mean([weather.gale > 0.5 for weather in a_summer], axis=0)
    assert stormy[world.land].max() < 0.75  # nowhere a storm at nearly every moment
    sandy = np.mean([weather.sandstorm > 0.45 for weather in a_summer], axis=0)
    assert sandy.max() < 0.4


def test_a_storm_is_rare_and_hail_is_rarer(world, a_summer):
    winter_world = world_in_season(generate_world(4), WINTER)
    a_winter = [weather_at(winter_world, NUMBER, 1000.0 + 6.1 * moment, WINTER) for moment in range(40)]
    for today, moments in ((world, a_summer), (winter_world, a_winter)):
        storm = np.array([weather.gale > 0.45 for weather in moments])  # from here a storm shows on the map
        # At any moment a storm blows over a few regions in a hundred at most, in the stormiest season.
        assert storm[:, today.land].mean() < 0.04
        assert storm[:, ~today.land].mean() < 0.07
        # Even in ten stormy days no region on land has a storm for a third of the moments.
        assert storm.mean(axis=0)[today.land].max() < 0.33
        assert np.mean([weather.hail[today.land].mean() for weather in moments]) < 0.005
        assert np.mean([(weather.blizzard > 0.3)[today.land].mean() for weather in moments]) < 0.03
        assert np.mean([(weather.sandstorm > 0.3)[today.land].mean() for weather in moments]) < 0.03
    # Rare is not never: this winter has a full storm somewhere.
    assert max(weather.gale.max() for weather in a_winter) == 1.0
    # Over a whole year it is far stormier at sea than on land, where the lows run: the middle third.
    world_now = generate_world(4)
    middle = (world_now.latitude >= 1.0 / 3.0) & (world_now.latitude < 2.0 / 3.0)
    hours_a_year = DAYS_PER_YEAR * HOURS_PER_DAY
    year = []
    for moment in range(60):
        hours = moment * hours_a_year / 60 + 5.3
        phase = (hours / hours_a_year) % 1.0
        year.append(weather_at(world_in_season(world_now, phase), NUMBER, hours, phase).gale > 0.45)
    year = np.array(year)
    assert year[:, ~world_now.land & middle].mean() > 1.5 * year[:, world_now.land & middle].mean()


def blank(world) -> dict[str, np.ndarray]:
    """A ``Weather`` of one region with nothing going on, as loose fields."""
    zero = np.zeros((1, 1))
    no = np.zeros((1, 1), dtype=bool)
    return dict(
        cloud=zero, rain=zero, snowing=no, thunder=no, hail=no, mist=zero, gale=zero,
        sandstorm=zero, blizzard=zero, whitecaps=zero, wind_east=no, wind_speed=zero,
        pressure=zero, temperature=zero + 10.0, aurora=zero,
    )  # fmt: skip


def test_the_weather_in_words(world):
    yes, full = np.ones((1, 1), dtype=bool), np.ones((1, 1))

    def words(**changes) -> str:
        return describe_weather(Weather(**{**blank(world), **changes}))

    assert words() == "Clear sky"
    assert words(cloud=full * 0.5) == "Cloudy"
    assert words(cloud=full) == "Overcast"
    assert words(rain=full * 0.1, cloud=full) == "Light rain"
    assert words(rain=full * 0.4, cloud=full) == "Rain"
    assert words(rain=full, cloud=full) == "Heavy rain"
    assert words(rain=full * 0.4, snowing=yes) == "Snow"
    assert words(rain=full, snowing=yes) == "Heavy snow"
    assert words(mist=full) == "Mist"
    assert words(gale=full) == "Storm wind"
    # The most striking thing is named.
    assert words(rain=full, thunder=yes, gale=full) == "Thunderstorm"
    assert words(rain=full, hail=yes) == "Hail"
    assert words(rain=full, snowing=yes, blizzard=full) == "Blizzard"
    assert words(sandstorm=full, gale=full) == "Sandstorm"
    # The northern lights are named when nothing falls or blows.
    assert words(aurora=full) == "Northern lights"
    assert words(aurora=full * 0.2) == "Clear sky"
    assert words(aurora=full, rain=full * 0.4, snowing=yes) == "Snow"


def test_how_strong_every_kind_of_weather_is(world):
    yes, full = np.ones((1, 1), dtype=bool), np.ones((1, 1))

    def strengths(**changes) -> dict[str, float]:
        return weather_strengths(Weather(**{**blank(world), **changes}))

    def there(**changes) -> dict[str, float]:
        return {kind: strength for kind, strength in strengths(**changes).items() if strength > 0.0}

    assert tuple(strengths()) == WEATHER_KINDS  # every kind is named, in the order of the events
    assert there() == {}
    assert there(cloud=full) == {}  # a cloud makes no sound
    # What falls is rain or snow, never both.
    assert there(rain=full * 0.5) == {"rain": 0.5}
    assert there(rain=full * 0.5, snowing=yes) == {"snow": 0.5}
    # A strength is told in tenths, and what is there at all is never rounded to nothing.
    assert there(rain=full * 0.537) == {"rain": 0.5}
    assert there(rain=full * 0.02) == {"rain": 0.1}
    assert there(mist=full * 0.96, gale=full * 0.26) == {"mist": 1.0, "wind": 0.3}
    # Thunder and hail are there or not.
    assert there(rain=full, thunder=yes, hail=yes) == {"rain": 1.0, "hail": 1.0, "thunder": 1.0}
    assert there(hail=yes) == {}  # no hail without something falling
    # A sandstorm is the sand and the wind; a blizzard is the wind and the snow.
    assert there(sandstorm=full * 0.8, gale=full) == {"sandstorm": 0.8, "wind": 1.0}
    assert there(rain=full * 0.3, snowing=yes, blizzard=full, gale=full) == {"snow": 0.3, "wind": 1.0}


def test_the_game_tells_every_change_of_the_weather():
    game = Game.new(4, weather_number=NUMBER)
    now = dict(game.weather_strengths)  # what a listener knows: the weather at the start ...
    heard = []
    game.events.subscribe(WeatherChanged, heard.append)
    for hour in range(10 * 24):  # ... and ten days of waiting, an hour at a time
        told = len(heard)
        game.wait()
        for event in heard[told:]:
            assert event.kind in WEATHER_KINDS
            assert event.strength != now[event.kind]  # only a change is told
            assert event.strength == round(event.strength, 1) and 0.0 <= event.strength <= 1.0
            now[event.kind] = event.strength
        assert len({event.kind for event in heard[told:]}) == len(heard[told:])  # once per kind
        assert now == game.weather_strengths  # whoever listened knows the weather of this hour
    # In ten days the weather of the jungle starts and stops more than once.
    assert {event.kind for event in heard} >= {"rain", "mist", "thunder"}
    assert sum(event.strength == 0.0 for event in heard) >= 5
    assert len(heard) < 10 * 24 * 2  # ... but it does not change all the time


def test_walking_into_other_weather_is_told_too():
    game = Game.new(4, weather_number=NUMBER)
    now = dict(game.weather_strengths)
    game.events.subscribe(WeatherChanged, lambda event: now.__setitem__(event.kind, event.strength))
    walked = 0
    for step in ((0, -1), (1, -1), (-1, -1), (1, 0), (-1, 0)) * 40:  # north, around what is in the way
        walked += game.step(*step).moved
        assert now == game.weather_strengths
    assert walked > 40


def test_the_game_knows_the_weather_where_the_player_stands():
    game = Game.new(4, weather_number=NUMBER)
    here = game.weather_here
    assert here.rain.shape == (1, 1)
    assert game.weather_here is here  # kept while nothing moves
    whole = weather_at(
        game.world_now, NUMBER, game.clock.minutes / 60.0, game.clock.year_phase_today
    )
    assert np.isclose(here.cloud[0, 0], whole.cloud[game.player_x, game.player_y])
    game.wait()
    assert game.weather_here is not here  # an hour later it is worked out again
    # The same game, started again with the same number, has the same weather.
    again = Game.new(4, weather_number=NUMBER)
    again.wait()
    assert again.weather_in_words == game.weather_in_words
    # Over a month the weather changes.
    seen = set()
    for _ in range(30):
        game.clock.advance(MINUTES_PER_DAY + 7 * 60)
        seen.add(game.weather_in_words)
    assert len(seen) >= 3


def test_the_journey_panel_tells_the_weather():
    screen = MapScreen(seed=4, weather_number=NUMBER)
    console = new_console()
    screen.draw(console)
    cells = console.rgb[
        JOURNEY_PANEL.x : JOURNEY_PANEL.x + JOURNEY_PANEL.width,
        JOURNEY_PANEL.y : JOURNEY_PANEL.y + JOURNEY_PANEL.height,
    ]
    text = "\n".join("".join(chr(code) for code in row) for row in cells["ch"].T)
    assert screen.game.weather_in_words in text
    assert "Turn" not in text and "Seed" not in text  # those are behind F3
    # A new game from the screen gets weather of its own again.
    screen.new_game(5)
    assert screen.game.weather_number != NUMBER


# ----- The northern lights -----


def test_not_every_night_has_northern_lights():
    nights = np.array([aurora_tonight(NUMBER, day * 24 + 22.0) for day in range(240)])
    assert ((nights >= 0.0) & (nights <= 1.0)).all()
    assert 0.2 < (nights == 0.0).mean() < 0.4  # about three nights in ten have none
    assert 0.2 < (nights == 1.0).mean() < 0.4  # ... and about three in ten are full of them
    assert ((nights > 0.0) & (nights < 1.0)).any()
    # A night is one night: from noon to noon the strength stays what it is.
    for day in range(10):
        through_the_night = {aurora_tonight(NUMBER, day * 24 + hour) for hour in (12.0, 18.0, 23.9, 24.0, 30.0, 35.9)}
        assert len(through_the_night) == 1
    # Another game has its lights on other nights.
    other = np.array([aurora_tonight(NUMBER + 1, day * 24 + 22.0) for day in range(240)])
    assert (other != nights).mean() > 0.4


def test_the_northern_lights_shine_in_the_dark_of_the_far_north(world):
    phase = 0.875  # midwinter
    today = world_in_season(world, phase)
    day = next(day for day in range(90, 120) if aurora_tonight(NUMBER, day * 24 + 22.0) == 1.0)
    night = weather_at(today, NUMBER, day * 24 + 22.0, phase)
    latitude = 1.0 - (np.arange(world.height) + 0.5) / world.height
    north = latitude > AURORA_FROM
    assert night.aurora[:, north].max() > 0.8
    assert (night.aurora[:, ~north] == 0.0).all()  # never over the forests or the desert
    assert ((night.aurora >= 0.0) & (night.aurora <= 1.0)).all()
    # Closer to the pole they are brighter.
    by_row = night.aurora.max(axis=0)
    assert by_row[2] >= by_row[14] >= by_row[22]
    # Cloud hides them.
    assert (night.aurora[night.cloud >= 0.9] == 0.0).all()
    assert (night.aurora[:, :8][night.cloud[:, :8] < 0.3] > 0.5).any()
    # By day there is nothing to see, on the very same day.
    noon = weather_at(today, NUMBER, day * 24 + 12.0, phase)
    assert (noon.aurora == 0.0).all()
    # A night without lights has none anywhere.
    quiet = next(day for day in range(90, 120) if aurora_tonight(NUMBER, day * 24 + 22.0) == 0.0)
    assert (weather_at(today, NUMBER, quiet * 24 + 22.0, phase).aurora == 0.0).all()
