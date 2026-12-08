"""Tests for the climate: temperature and rainfall."""

import hashlib

import numpy as np

from pyreheart.render.world_view import TEMPERATURE_COLOURS, colour_scale
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.climate import (
    POLE_END_DEGREES,
    WARM_END_DEGREES,
    east_wind_share,
    generate_rainfall,
    generate_temperature,
)
from pyreheart.worldgen.world import POLAR_BAND

SEEDS = range(1, 21)


def latitude_for_degrees(degrees: float) -> float:
    """Turn degrees on a planet into our latitude (0.0 warm end to 1.0 pole)."""
    return (degrees - WARM_END_DEGREES) / (POLE_END_DEGREES - WARM_END_DEGREES)


def ridge_world(degrees: float) -> tuple[np.ndarray, np.ndarray]:
    """A hand-made test world: flat land with one mountain ridge down the middle.

    The whole world lies at the same latitude, so the wind is the same everywhere.
    """
    elevation = np.full((40, 30), -0.5)  # sea everywhere ...
    elevation[5:35, :] = 0.1  # ... with flat land in the middle ...
    elevation[19:22, :] = np.array([0.45, 0.8, 0.45])[:, np.newaxis]  # ... and a ridge
    latitude = np.full(elevation.shape, latitude_for_degrees(degrees))
    return elevation, latitude


def test_it_gets_colder_towards_the_pole():
    for seed in SEEDS:
        world = generate_world(seed)
        fifths = []
        for step in range(5):
            band = world.land & (world.latitude >= step / 5) & (world.latitude < (step + 1) / 5)
            fifths.append(float(world.temperature[band].mean()))
        assert fifths == sorted(fifths, reverse=True), f"seed {seed}: {fifths}"
        assert fifths[0] > 15.0  # the warm end is warm
        polar = world.land & (world.latitude >= 1.0 - POLAR_BAND)
        assert float(world.temperature[polar].mean()) < 0.0  # the polar region is frozen
        far_end = world.land & (world.latitude >= 0.9)
        assert float(world.temperature[far_end].mean()) < -8.0  # and bitterly cold at its end


def test_mountains_are_colder_than_the_land_below():
    elevation, latitude = ridge_world(degrees=45.0)
    temperature = generate_temperature(1, elevation, latitude)
    assert float(temperature[20, 15]) < float(temperature[12, 15]) - 10.0


def test_west_wind_leaves_a_rain_shadow_in_the_east():
    elevation, latitude = ridge_world(degrees=50.0)  # the belt of west winds
    assert float(east_wind_share(latitude)[0, 0]) < 0.5
    rain = generate_rainfall(1, elevation, latitude)
    west_side = float(rain[12:18, :].mean())
    east_side = float(rain[23:29, :].mean())
    assert west_side > east_side * 1.3


def test_east_wind_leaves_a_rain_shadow_in_the_west():
    elevation, latitude = ridge_world(degrees=20.0)  # the belt of east winds
    assert float(east_wind_share(latitude)[0, 0]) > 0.5
    rain = generate_rainfall(1, elevation, latitude)
    west_side = float(rain[12:18, :].mean())
    east_side = float(rain[23:29, :].mean())
    assert east_side > west_side * 1.3


def test_rain_falls_hardest_on_the_side_the_wind_hits():
    elevation, latitude = ridge_world(degrees=50.0)
    rain = generate_rainfall(1, elevation, latitude)
    # The slope facing the wind (west) is wetter than the plain before it.
    assert float(rain[19, :].mean()) > float(rain[14, :].mean())


def test_climate_stays_within_sensible_limits():
    for seed in SEEDS:
        world = generate_world(seed)
        assert world.temperature.shape == world.rainfall.shape == world.elevation.shape
        assert np.isfinite(world.temperature).all() and np.isfinite(world.rainfall).all()
        assert world.temperature.min() > -45.0 and world.temperature.max() < 35.0
        assert world.rainfall.min() >= 10.0 and world.rainfall.max() < 4500.0
        # A believable mix: not mostly desert, and not without dry land either.
        land_rain = world.rainfall[world.land]
        assert 0.02 < float((land_rain < 250.0).mean()) < 0.35
        assert float((land_rain > 500.0).mean()) > 0.35


def test_known_climate_does_not_change_by_accident():
    """Seed 1 must keep giving exactly this climate (see the note in test_worldgen)."""
    world = generate_world(1)
    tenths = np.round(world.temperature.astype(np.float64) * 10).astype(np.int16)
    millimetres = np.round(world.rainfall.astype(np.float64)).astype(np.int16)
    code = hashlib.sha256(tenths.tobytes() + millimetres.tobytes()).hexdigest()[:16]
    assert code == "c397ba2fb24ece24"


def test_colour_scale_blends_between_its_stops():
    coldest, hottest = TEMPERATURE_COLOURS[0], TEMPERATURE_COLOURS[-1]
    colours = colour_scale(TEMPERATURE_COLOURS, np.array([-99.0, coldest[0], hottest[0], 99.0]))
    assert tuple(colours[0]) == tuple(colours[1]) == coldest[1]  # below the scale: the first colour
    assert tuple(colours[2]) == tuple(colours[3]) == hottest[1]  # above the scale: the last colour
    halfway = colour_scale([(0.0, (0, 0, 0)), (10.0, (100, 200, 50))], np.array([5.0]))
    assert tuple(halfway[0]) == (50, 100, 25)
