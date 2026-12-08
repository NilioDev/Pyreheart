"""Layer 1 of the world: the height of the land and the depth of the sea.

The shape we want (see DESIGN.md): one long continent, like Westeros, with
islands along the coast. It runs from a warm end to a polar end.

How it is built:

1. A *spine*: a wandering line from the warm end to the pole. The continent
   lies around it, wider in some places and narrower in others.
2. *Coast noise* pushes the coast in and out, which makes bays, peninsulas
   and islands.
3. *Mountain ranges* are drawn as long lines that follow the continent, the
   way real ranges run along a coast. Height falls off to the sides, which
   gives foothills and then plains.
4. The sea is raised or lowered until every world has the same share of
   land, and specks of land too small to be worth a visit sink into the sea.
5. The sea gets deeper the further it is from land.
"""

import numpy as np

from pyreheart.worldgen.grid import area_sizes, connected_to_edge, distance_from
from pyreheart.worldgen.noise import (
    derive_seed,
    fractal_noise,
    gradient_noise,
    hash01,
    smoothstep,
)
from pyreheart.worldgen.world import latitude_grid

# --- Settings. Change these to change the character of every world. ---

# The continent is as wide as fits both rules: a share of the map's width
# (leaving room for sea and islands) and a share of its length (so it stays
# long and narrow).
CONTINENT_WIDTH_SHARE = 0.56
CONTINENT_LENGTH_SHARE = 0.42

# Every world gets this share of the map as land, so no world is short of
# room to play in. The sea is raised or lowered until it fits.
LAND_SHARE = 0.47

BAY_SIZE = 1.25  # how deep the large bays and peninsulas are, 0 = none
COAST_ROUGHNESS = 0.55  # how ragged the coast is in the small, 0 = smooth
ARCHIPELAGO_AMOUNT = 0.05  # lower = more islands along the coast
ARCHIPELAGO_ISLAND_SIZE = 8.0  # larger = fewer but bigger islands in a group
# An island must be worth a visit: smaller specks of land sink into the sea.
MIN_ISLAND_SIZE = 10  # regions
SEA_MARGIN = 3  # cells at the map edge that are always sea

RANGE_WIDTH = 2.1  # how many cells wide the core of a mountain range is


def generate_elevation(seed: int, width: int, height: int, pole: str) -> np.ndarray:
    """Return the height of every region, indexed [x, y], from -1.0 to 1.0."""
    xs = np.arange(width, dtype=np.float64)[:, np.newaxis] + 0.5
    ys = np.arange(height, dtype=np.float64)[np.newaxis, :] + 0.5
    latitude = latitude_grid(width, height, pole)

    spine = _Spine(seed, width, height)
    land = _land_mask(seed, xs, ys, latitude, spine, width, height, pole)

    distance_to_sea = distance_from(~land)
    distance_to_land = distance_from(land)

    mountains = _mountain_ranges(seed, xs, ys, latitude, spine, height, pole)
    # Mountains get lower right at the coast, so most coasts are lowland.
    mountains = mountains * (0.45 + 0.55 * smoothstep(0.0, 2.5, distance_to_sea))

    # Uplands: large areas of hill country, apart from the mountain ranges.
    uplands = fractal_noise(xs / 12.0, ys / 12.0, derive_seed(seed, "uplands"), octaves=3)
    hills = 0.3 * smoothstep(0.1, 0.5, uplands) * smoothstep(0.0, 3.0, distance_to_sea)
    inland = smoothstep(0.0, 8.0, distance_to_sea)
    plains = 0.05 + 0.10 * inland + 0.03 * (uplands * 0.5 + 0.5)

    land_height = plains + hills * (1.0 - mountains) + 0.95 * mountains
    land_height = np.clip(land_height, 0.02, 1.0)

    sea_depth = -np.clip(0.05 + distance_to_land / 9.0, 0.05, 1.0)

    return np.where(land, land_height, sea_depth).astype(np.float32)


class _Spine:
    """The wandering centre line of the continent and its width along the way.

    Positions along the spine are given as latitude: 0.0 at the warm end and
    1.0 at the pole.
    """

    def __init__(self, seed: int, width: int, height: int) -> None:
        self._seed_drift = derive_seed(seed, "spine drift")
        self._seed_width = derive_seed(seed, "spine width")
        self._map_centre = width / 2.0
        continent_width = min(CONTINENT_WIDTH_SHARE * width, CONTINENT_LENGTH_SHARE * height)
        self._half_width = continent_width / 2.0
        # How far the spine may wander sideways without the coast touching
        # the edge of the map.
        room = (width - continent_width) / 2.0 - SEA_MARGIN - 1.0
        self._drift = max(0.0, room) * 0.8

    def centre(self, latitude) -> np.ndarray:
        """The x position of the spine at this latitude."""
        wander = gradient_noise(np.asarray(latitude) * 2.3, 0.37, self._seed_drift)
        return self._map_centre + self._drift * wander

    def half_width(self, latitude) -> np.ndarray:
        """Half the width of the continent at this latitude, in cells."""
        latitude = np.asarray(latitude, dtype=np.float64)
        variation = 0.85 + 0.6 * gradient_noise(latitude * 3.2, 0.61, self._seed_width)
        variation = np.clip(variation, 0.45, 1.4)
        # The warm end narrows to a rounded cape (the square root makes it round).
        warm_tip = np.sqrt(smoothstep(0.02, 0.22, latitude))
        polar_bulge = 1.0 + 0.3 * smoothstep(0.7, 1.0, latitude)  # widens towards the pole
        return self._half_width * variation * warm_tip * polar_bulge


def _land_mask(seed, xs, ys, latitude, spine, width, height, pole) -> np.ndarray:
    """Decide for every region whether it is land (True) or sea (False)."""
    half_width = np.maximum(spine.half_width(latitude), 0.01)
    # "Inside-ness": 1 on the spine, 0 on the ideal coast, negative out at sea.
    inside = 1.0 - np.abs(xs - spine.centre(latitude)) / half_width
    inside = np.maximum(inside, -3.0)

    bays = fractal_noise(xs / 19.0, ys / 19.0, derive_seed(seed, "bays"), octaves=2)
    coast = fractal_noise(xs / 8.0, ys / 8.0, derive_seed(seed, "coast"), octaves=4)
    score = inside + BAY_SIZE * bays + COAST_ROUGHNESS * coast

    # The map ends in open sea on three sides, so land is pushed away from
    # those edges. The push is gradual, which keeps the coast there curved
    # instead of cut off straight. The polar side may end in land: the ice
    # simply goes on beyond the edge of the map.
    edge_x = np.minimum(xs - 0.5, width - 0.5 - xs)
    warm_edge = (height - 0.5 - ys) if pole == "north" else (ys - 0.5)
    edge = np.minimum(edge_x, warm_edge)
    score = score - 2.5 * (1.0 - smoothstep(SEA_MARGIN, SEA_MARGIN + 6.0, edge))

    large_islands = _large_islands(seed, xs, ys, spine, width, height, pole)
    # Archipelagos: groups of islands, in a belt just off the coast and only
    # along some stretches of it.
    size = ARCHIPELAGO_ISLAND_SIZE
    bumps = fractal_noise(xs / size, ys / size, derive_seed(seed, "islets"), octaves=3)
    stretches = fractal_noise(xs / 15.0, ys / 15.0, derive_seed(seed, "archipelagos"), octaves=2)
    in_archipelago = (stretches > 0.0) & (bumps > ARCHIPELAGO_AMOUNT)

    def land_at(sea_level: float) -> np.ndarray:
        """Return the land when the sea stands this high against the score."""
        above = score - sea_level
        land = above > 0.0
        land |= large_islands
        land |= (above > -1.1) & (above < -0.2) & in_archipelago
        land &= edge >= SEA_MARGIN  # the outermost cells are always sea
        # Water that is closed in by land is filled up. Lakes are made
        # later, together with the rivers.
        land = ~connected_to_edge(~land)
        return land & (area_sizes(land) >= MIN_ISLAND_SIZE)

    # Raise or lower the sea until the right share of the map is land. Each
    # round halves the range in which the right sea level must lie. We keep
    # the best try, because the land can change in jumps: an island appears,
    # or a bay closes and fills up.
    too_low, too_high = -1.5, 1.5
    best = land_at(0.0)
    for _ in range(12):
        middle = (too_low + too_high) / 2.0
        land = land_at(middle)
        if abs(land.mean() - LAND_SHARE) < abs(best.mean() - LAND_SHARE):
            best = land
        if land.mean() > LAND_SHARE:
            too_low = middle
        else:
            too_high = middle
    return best


def _large_islands(seed, xs, ys, spine, width, height, pole) -> np.ndarray:
    """Return a few larger islands that lie off the coast of the continent."""
    island_seed = derive_seed(seed, "large islands")
    count = 1 + int(hash01(island_seed, 0)[0] * 3)  # 1, 2 or 3 islands
    ragged = fractal_noise(xs / 3.0, ys / 3.0, island_seed + 1, octaves=3)
    islands = np.zeros(np.broadcast_shapes(xs.shape, ys.shape), dtype=bool)
    for number in range(count):
        dice = hash01(island_seed, number + 1, np.arange(5))
        at_latitude = 0.12 + 0.76 * dice[0]
        side = 1.0 if dice[1] < 0.5 else -1.0
        radius = 2.4 + 2.6 * dice[2]
        # Place it out at sea, well clear of the continent's ideal coast.
        offshore = float(spine.half_width(at_latitude).item()) * (1.35 + 0.45 * dice[3]) + radius
        centre_x = float(spine.centre(at_latitude).item()) + side * offshore
        centre_x = min(max(centre_x, SEA_MARGIN + radius), width - SEA_MARGIN - radius)
        row = at_latitude if pole == "south" else 1.0 - at_latitude
        centre_y = row * height
        dx = xs - centre_x
        dy = (ys - centre_y) * (0.55 + 0.4 * dice[4])  # longer from north to south
        islands |= (1.0 - np.sqrt(dx * dx + dy * dy) / radius + 0.9 * ragged) > 0.0
    return islands


def _mountain_ranges(seed, xs, ys, latitude, spine, height, pole) -> np.ndarray:
    """Return how mountainous every region is, from 0.0 (flat) to 1.0 (a peak)."""
    range_seed = derive_seed(seed, "ranges")
    count = 3 + int(hash01(range_seed, 0)[0] * 3)  # 3, 4 or 5 ranges
    result = np.zeros(np.broadcast_shapes(xs.shape, ys.shape))

    for number in range(count):
        dice = hash01(range_seed, number + 1, np.arange(6))
        main_range = number == 0
        # Length of the range, as a share of the length of the continent.
        length = (0.4 + 0.25 * dice[0]) if main_range else (0.12 + 0.22 * dice[0])
        start = 0.1 + (0.85 - length) * dice[1]
        # Where the range lies across the continent: -1 west coast, 1 east
        # coast. The main range lies off-centre, like the Andes or the
        # Rockies, which leaves wide lowlands on the other side.
        direction = 1.0 if dice[5] < 0.5 else -1.0
        side = direction * ((0.25 + 0.4 * dice[2]) if main_range else (0.1 + 0.75 * dice[2]))
        slant = (dice[3] * 2.0 - 1.0) * (0.35 if main_range else 0.9)
        peak = (0.85 + 0.15 * dice[4]) if main_range else (0.55 + 0.35 * dice[4])

        # Walk along the range in steps of half a cell.
        steps = max(2, int(length * height * 2))
        progress = np.arange(steps) / (steps - 1)  # 0.0 at the start, 1.0 at the end
        at_latitude = start + length * progress
        wiggle = gradient_noise(progress * 4.0, number + 0.5, range_seed + 77)
        across = side + slant * progress + 0.3 * wiggle
        point_x = spine.centre(at_latitude) + across * spine.half_width(at_latitude)
        rows = at_latitude if pole == "south" else 1.0 - at_latitude
        point_y = rows * height
        # Lower at both ends, and uneven along the way: passes and peaks.
        ends = smoothstep(0.0, 0.18, progress) * smoothstep(0.0, 0.18, 1.0 - progress)
        bumpy = 0.8 + 0.2 * gradient_noise(progress * 9.0, number + 9.5, range_seed + 78)
        point_height = peak * ends * bumpy

        # Every region takes the strongest pull of any point on the range.
        dx = xs[:, :, np.newaxis] - point_x
        dy = ys[:, :, np.newaxis] - point_y
        closeness = 1.0 + (dx * dx + dy * dy) / (RANGE_WIDTH * RANGE_WIDTH)
        pull = point_height / (closeness * closeness)
        result = np.maximum(result, pull.max(axis=2))

    # Break up the smooth ridges a little, so they look craggy.
    crags = fractal_noise(xs / 2.5, ys / 2.5, derive_seed(seed, "crags"), octaves=2)
    return np.clip(result * (0.9 + 0.25 * crags), 0.0, 1.0)
