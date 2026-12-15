"""The water of a local map: rivers from the world map, brooks, pools, fords, and wading."""

import numpy as np
import pytest
from test_monsters import game_on

from pyreheart.game.creatures import WOLF, Creature, Mood
from pyreheart.local import Ground, LocalMap
from pyreheart.local.brief import brief_of, characters_of_world
from pyreheart.local.forest import can_be_entered, generate_forest, reachable_from
from pyreheart.local.landscape import Character
from pyreheart.local.local_map import GROUND_RULES, WATER
from pyreheart.local.water import crossing, edge_cell
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.water import DIRECTIONS, NO_FLOW
from pyreheart.worldgen.biomes import Biome


@pytest.fixture(scope="module")
def world():
    return generate_world(1)


def field(water_from=55, water_to=61, kind=Ground.SHALLOWS) -> LocalMap:
    """An open field of grass with a strip of water across it, from north to south."""
    ground = np.zeros((100, 21), dtype=np.int8)
    ground[water_from : water_to + 1, :] = kind
    return LocalMap(
        region_x=33, region_y=73, seed=1, biome=0, ground=ground,
        variety=np.zeros(ground.shape, dtype=np.float32), arrival=(50, 10), ruin=(0, 0, 0, 0),
        trees=[], canopy=np.full(ground.shape, -1, dtype=np.int16),
    )  # fmt: skip


def river_regions(world):
    """Forest regions with a river whose water flows on into another forest region.

    A mangrove is left out: there the tide lays the water (see test_mangrove.py).
    """
    pairs = []
    mangrove = world.biome == int(Biome.MANGROVE)
    for x in range(world.width):
        for y in range(world.height):
            if not (can_be_entered(world, x, y) and world.river[x, y]) or world.downstream[x, y] == NO_FLOW or mangrove[x, y]:
                continue
            step = DIRECTIONS[int(world.downstream[x, y])]
            nx, ny = x + step[0], y + step[1]
            if can_be_entered(world, nx, ny) and world.river[nx, ny] and not mangrove[nx, ny]:
                pairs.append(((x, y), (nx, ny), step))
    return pairs


def test_the_rules_of_water():
    assert GROUND_RULES[Ground.SHALLOWS].walk and GROUND_RULES[Ground.SHALLOWS].step == 2.0
    assert GROUND_RULES[Ground.BROOK].step == 2.0
    deep = GROUND_RULES[Ground.DEEP_WATER]
    assert not deep.walk and deep.sight and deep.shot  # you look and shoot over it, but cannot cross it
    assert GROUND_RULES[Ground.STEPPING_STONES].walk and GROUND_RULES[Ground.STEPPING_STONES].step == 1.0


def test_a_step_into_water_costs_twice_as_long_on_the_route_map():
    local = field()
    costs = local.step_costs
    assert costs[50, 10] == 1 and costs[56, 10] == 2
    assert field(kind=Ground.DEEP_WATER).step_costs[56, 10] == 0


def test_wading_takes_the_player_twice_as_long(world):
    game = game_on(world, field(water_from=48, water_to=49))
    before = game.timeline.now
    assert game.step(-1, 0).moved  # into the water
    wading = game.timeline.now - before
    game = game_on(world, field())
    before = game.timeline.now
    assert game.step(-1, 0).moved  # onto grass
    assert wading == 2 * (game.timeline.now - before)


def test_deep_water_stops_the_player(world):
    game = game_on(world, field(water_from=49, water_to=49, kind=Ground.DEEP_WATER))
    assert not game.step(-1, 0).moved


def test_a_wolf_wades_slowly_too(world):
    def where_the_wolf_is(local):
        game = game_on(world, local)
        wolf = Creature(WOLF, 62, 10)
        wolf.mood = Mood.HUNTING
        game.add_monster(wolf, ticks_from_now=1)
        for _ in range(3):
            game.wait()
        return wolf.x

    dry, wet = where_the_wolf_is(field(water_from=0, water_to=-1)), where_the_wolf_is(field())
    assert wet > dry


def test_a_river_leaves_where_the_next_region_takes_it_in(world):
    pairs = river_regions(world)
    assert pairs, "world 1 has no river running from one forest into another"
    size = 128
    for here, there, step in pairs[:3]:
        along = crossing(world, here, there, size)
        assert along == crossing(world, there, here, size)
        out = edge_cell(step, along, size)
        into = edge_cell((-step[0], -step[1]), along, size)
        wet = [*WATER, Ground.STEPPING_STONES]
        assert generate_forest(world, *here).ground[out] in wet
        assert generate_forest(world, *there).ground[into] in wet


def test_a_deep_river_has_fords_and_everything_can_be_reached(world):
    deep = [
        (x, y) for x in range(world.width) for y in range(world.height)
        if can_be_entered(world, x, y) and world.river[x, y] and world.flow[x, y] >= 14
        and world.biome[x, y] != Biome.MANGROVE  # in a mangrove the tide lays the water
    ]  # fmt: skip
    local = generate_forest(world, *deep[0])
    assert (local.ground == Ground.DEEP_WATER).sum() > 100
    assert (local.ground == Ground.STEPPING_STONES).sum() > 5
    reach = reachable_from(local.ground, local.arrival)
    assert not (local.walkable & ~reach).any()


def test_a_wet_hollow_has_pools_and_reeds(world):
    xs, ys = np.nonzero(characters_of_world(world) == Character.WET_HOLLOW)
    region = next((int(x), int(y)) for x, y in zip(xs, ys) if not brief_of(world, int(x), int(y)).river)
    local = generate_forest(world, *region)
    assert (local.ground == Ground.SHALLOWS).sum() > 200
    assert (local.ground == Ground.REEDS).sum() > 50
    reach = reachable_from(local.ground, local.arrival)
    assert not (local.walkable & ~reach).any()


def test_the_water_digs_a_valley(world):
    pairs = river_regions(world)
    local = generate_forest(world, *pairs[0][0])
    water = np.isin(local.ground, list(WATER))
    assert local.elevation[water].mean() < local.elevation[~water].mean()


def test_the_stones_of_a_ford_do_not_lie_in_a_straight_row(world):
    deep = [
        (x, y) for x in range(world.width) for y in range(world.height)
        if can_be_entered(world, x, y) and world.river[x, y] and world.flow[x, y] >= 14
        and world.biome[x, y] != Biome.MANGROVE  # in a mangrove the tide lays the water
    ]  # fmt: skip
    local = generate_forest(world, *deep[0])
    stones = np.argwhere(local.ground == Ground.STEPPING_STONES)
    rows, columns = len(set(stones[:, 1].tolist())), len(set(stones[:, 0].tolist()))
    # A straight row across a river running east to west would use one column per ford.
    assert min(rows, columns) > 4


def test_the_water_flows_along_its_course(world):
    # A wet hollow has still pools besides the river, so take a forest without them.
    characters = characters_of_world(world)
    pairs = [pair for pair in river_regions(world) if characters[pair[0]] != Character.WET_HOLLOW]
    here, there, step = pairs[0]
    local = generate_forest(world, *here)
    flowing = (local.current[..., 0] != 0) | (local.current[..., 1] != 0)
    water = np.isin(local.ground, list(WATER))
    assert flowing[water].mean() > 0.9
    assert not flowing[~water].any()
    # At the edge where it leaves, it flows out of the map.
    out = edge_cell(step, crossing(world, here, there, 128), 128)
    assert tuple(local.current[out]) != (-step[0], -step[1])


def painted(local, seconds, moving=True, **weather):
    from pyreheart.render.local_view import draw_local, local_cells
    from pyreheart.render.local_water import paint_water
    from pyreheart.ui.panels import new_console

    console = new_console()
    draw_local(console, local, local_cells(local), 0, 0, 0, 0, 80, 35)
    settings = dict(
        frozen=False, sun_strength=0.0, hours_after_sunrise=8.0, weather_mist=0.0, wind_speed=0.1, raining=False
    )
    settings.update(weather)
    paint_water(console, local, 0, 0, 0, 0, 80, 35, seconds=seconds, moving=moving, **settings)
    return console.rgb[:80, :35].copy()


def river_in_view(world):
    for here, _, _ in river_regions(world):
        local = generate_forest(world, *here)
        if (local.current[:80, :35] != 0).any():
            return local
    raise AssertionError("no river in the corner of a map")


def test_the_waves_drift_and_the_still_picture_stands_still(world):
    local = river_in_view(world)
    flowing = (local.current[:80, :35] != 0).any(axis=-1)
    first, later = painted(local, 10.0), painted(local, 11.0)
    assert (first["ch"][flowing] != later["ch"][flowing]).any()
    assert (first["ch"][~flowing] == later["ch"][~flowing]).all()
    assert (painted(local, 10.0, moving=False)["ch"] == painted(local, 11.0, moving=False)["ch"]).all()


def test_mist_rises_from_the_water_at_dawn_and_is_gone_by_mid_morning(world):
    from pyreheart.render.local_water import dawn_mist

    assert dawn_mist(-3.0) == 0.0 and dawn_mist(1.0) == 1.0 and dawn_mist(5.0) == 0.0
    local = river_in_view(world)
    local.explored[:] = True
    water = np.isin(local.ground[:80, :35], list(WATER))
    clear = painted(local, 0.0, moving=False)
    misty = painted(local, 0.0, moving=False, hours_after_sunrise=1.0)
    grey = np.abs(misty["bg"].astype(int) - clear["bg"].astype(int)).sum(axis=-1)
    assert grey[water].mean() > 20
    # No mist in wind or rain, and none on ground the player has not explored.
    assert (painted(local, 0.0, moving=False, hours_after_sunrise=1.0, wind_speed=0.9)["bg"] == clear["bg"]).all()
    local.explored[:] = False
    assert (painted(local, 0.0, moving=False, hours_after_sunrise=1.0)["bg"] == clear["bg"]).all()
