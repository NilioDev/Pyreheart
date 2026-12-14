"""Makes the preview pictures of generated worlds for docs/screenshots/.

Run from the repository root:  python tools/world_previews.py

It writes these pictures:
- Overview: whole worlds for several seeds.
- Layouts: one world in the game screen, inside two sketches of the future
  interface.
- Sizes: one seed in several world sizes, both as whole worlds side by side
  and as they sit in the game screen.
- Climate: height, temperature and rainfall of the same worlds side by side,
  as whole worlds and in the game screen.
- Map screen: the real world map screen of the game, at the start of a
  journey and some days later.
- Relief: one world without slope shading, with it, and with stronger shading.
- Mountain passes: the map screen in front of a wall of mountains, and in a
  pass through it.
- Calendar and sun: the map screen at dusk in the south, and looking at the
  far north, where the winter day is short.
- Day and night: the map screen at six moments of one day, and whole worlds
  at sunrise in summer and in winter.
- Seasons: a whole world halfway through each season, and the map screen in
  the north at noon in each season.
"""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import tcod.console
from PIL import Image

from pyreheart.game.clock import MINUTES_PER_YEAR, Clock
from pyreheart.game.seasons import frozen_lakes, world_in_season
from pyreheart.game.weather import weather_at
from pyreheart.render import world_view
from pyreheart.render.light import light_the_map
from pyreheart.render.screenshot import console_to_pixels
from pyreheart.render.weather_look import FRAMES_PER_SECOND as WEATHER_FRAMES_PER_SECOND
from pyreheart.render.weather_look import flash_of
from pyreheart.render.world_view import VIEWS, camera_for, draw_world, terrain_cells
from pyreheart.game.travel import can_enter, is_mountain_wall
from pyreheart.ui.map_screen import MAP_AREA, MapScreen
from pyreheart.ui.mockup import BACKGROUND, DIM, TEXT, TITLE, draw_mockup, new_screen
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.biomes import BIOME_NAMES, Biome
from pyreheart.worldgen.climate import east_wind_share
from pyreheart.worldgen.grid import STEPS, area_sizes
from pyreheart.worldgen.generator import DEFAULT_HEIGHT, DEFAULT_WIDTH

OUTPUT = Path(__file__).resolve().parent.parent / "docs" / "screenshots"
OVERVIEW_SEEDS = [1, 2, 3, 4, 5, 6]
SCREEN_SEED = 4
WEATHER_NUMBER = 1  # fixed weather, so the pictures are the same every time
PASS_SEED = 15  # a world with several passes close together
DELTA_SEED = 5  # a world whose great river is long and runs south
SIZE_CANDIDATES = [(48, 96), (64, 64), (64, 88), (80, 80)]
CLIMATE_SEEDS = [2, 4, 5]
WIND = (150, 200, 235)


def save(pixels: np.ndarray, name: str, scale: int = 2) -> None:
    """Save pixels as a PNG, enlarged by a whole number so it stays sharp."""
    pixels = pixels.repeat(scale, axis=0).repeat(scale, axis=1)
    OUTPUT.mkdir(parents=True, exist_ok=True)
    Image.fromarray(pixels, mode="RGB").save(OUTPUT / name)
    print(f"Saved {OUTPUT / name}")


def overview(columns: int = 3) -> np.ndarray:
    """Draw whole worlds in a grid, one per seed, with a caption each."""
    width, height = DEFAULT_WIDTH, DEFAULT_HEIGHT
    gap = 2
    cell_height = height + 4  # the world plus two caption lines and spacing
    rows = -(-len(OVERVIEW_SEEDS) // columns)  # divide, rounding up
    console = tcod.console.Console(
        gap + columns * (width + gap), 1 + rows * cell_height, order="F"
    )
    console.clear(bg=BACKGROUND)
    for index, seed in enumerate(OVERVIEW_SEEDS):
        world = generate_world(seed, width, height)
        x = gap + (index % columns) * (width + gap)
        y = 1 + (index // columns) * cell_height
        draw_world(console, world, 0, 0, x, y, width, height)
        land = round(100 * float(world.land.mean()))
        console.print(x, y + height + 1, f"seed {seed}  {width} x {height}", fg=TEXT)
        rivers = round(100 * float(world.river.sum()) / float(world.land.sum()))
        console.print(
            x, y + height + 2, f"land {land}%  rivers on {rivers}% of it", fg=DIM
        )
    return console_to_pixels(console)


def game_screens() -> np.ndarray:
    """Draw one world in the game screen, in both interface sketches."""
    world = generate_world(SCREEN_SEED)
    screens = []
    for layout in ("bottom", "sidebar"):
        console = new_screen()
        draw_mockup(console, world, world.width // 2, world.height // 2, layout)
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=1)


def water_in_game_screen() -> np.ndarray:
    """Draw two parts of one world in the game screen: a lake and a large river."""
    world = generate_world(SCREEN_SEED)
    lake_sizes = area_sizes(world.lake)
    lake_x, lake_y = (int(v) for v in np.unravel_index(lake_sizes.argmax(), lake_sizes.shape))
    # The largest river in a different part of the world than that lake.
    rows = np.arange(world.height)[np.newaxis, :]
    elsewhere = world.river & (np.abs(rows - lake_y) >= 30)
    river_flow = np.where(elsewhere, world.flow, 0.0)
    river_x, river_y = (int(v) for v in np.unravel_index(river_flow.argmax(), river_flow.shape))
    screens = []
    for focus_x, focus_y in ((lake_x, lake_y), (river_x, river_y)):
        console = new_screen()
        draw_mockup(console, world, focus_x, focus_y, "bottom")
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=0)


# The biomes in the order of the legend, each with a line on where it is found.
LEGEND = [
    ("POLAR: FROZEN ALL YEAR", [
        (Biome.ICE_SHEET, "the coldest lowland"),
        (Biome.GLACIER, "ice on polar hills and peaks"),
        (Biome.PACK_ICE, "frozen sea"),
        (Biome.TUNDRA, "moss and low shrubs"),
        (Biome.POLAR_BARRENS, "tundra country, too dry"),
        (Biome.FROZEN_BOG, "tundra soaked by water"),
        (Biome.FROZEN_LAKE, "a lake under ice"),
    ]),
    ("COLD: LONG WINTERS", [
        (Biome.TAIGA, "dark needle forest"),
        (Biome.COLD_STEPPE, "taiga country, too dry"),
        (Biome.BOG, "taiga soaked by water"),
        (Biome.ALPINE_MEADOW, "cold because it lies high"),
    ]),
    ("TEMPERATE", [
        (Biome.GRASSLAND, "open green land"),
        (Biome.STEPPE, "dry grass"),
        (Biome.FOREST, "leaf forest"),
        (Biome.DEEP_FOREST, "the wettest, oldest forest"),
        (Biome.MARSH, "lowland soaked by water"),
        (Biome.HEATH, "heather on poor, windy land"),
        (Biome.MAQUIS, "dry summers, wet winters"),
    ]),
    ("WARM", [
        (Biome.DESERT, "hardly any rain"),
        (Biome.SCRUBLAND, "dry, thorny bush"),
        (Biome.SAVANNA, "grass with scattered trees"),
        (Biome.JUNGLE, "hot and very wet"),
        (Biome.SWAMP, "warm lowland under water"),
        (Biome.MANGROVE, "trees standing in the sea"),
    ]),
    ("HIGH GROUND AND WATER", [
        (Biome.MOUNTAINS, "bare rock"),
        (Biome.SNOW_PEAKS, "mountains under snow"),
        (Biome.LAKE, "open water"),
    ]),
]  # fmt: skip
LEGEND_SEEDS = range(1, 21)


def biome_legend() -> np.ndarray:
    """Draw every biome as a small sample, with its name and its share of the land."""
    # How much of the land each biome covers, on average over a number of worlds.
    share = dict.fromkeys(Biome, 0.0)
    for seed in LEGEND_SEEDS:
        world = generate_world(seed)
        for biome in Biome:
            cells = world.biome == int(biome)
            whole = ~world.land if biome == Biome.PACK_ICE else world.land
            share[biome] += float((cells & whole).sum()) / float(whole.sum()) / len(LEGEND_SEEDS)

    sample_width, sample_height = 8, 2
    column_width = 50
    columns = [LEGEND[:2], LEGEND[2:]]  # polar and cold on the left, the rest on the right
    tallest = max(sum(2 + 3 * len(biomes) for _, biomes in column) for column in columns)
    console = tcod.console.Console(2 + column_width * len(columns), tallest + 1, order="F")
    console.clear(bg=BACKGROUND)
    for number, column in enumerate(columns):
        x, y = 2 + number * column_width, 1
        for title, biomes in column:
            console.print(x, y, title, fg=TITLE)
            y += 2
            y = _legend_entries(console, x, y, biomes, share, sample_width, sample_height)
    note = f"Share of the land, average of {len(LEGEND_SEEDS)} worlds."
    console.print(2, console.height - 2, note, fg=DIM)
    return console_to_pixels(console)


def _legend_entries(console, x, y, biomes, share, sample_width, sample_height) -> int:
    """Draw the entries of one group of the legend; return the row below them."""
    for biome, where in biomes:
        # A tiny flat world of one biome, drawn the same way as the real map.
        sample = SimpleNamespace(
            width=sample_width,
            height=sample_height,
            elevation=np.full((sample_width, sample_height), 0.1, dtype=np.float32),
            biome=np.full((sample_width, sample_height), int(biome), dtype=np.int8),
            lake=np.full((sample_width, sample_height), biome == Biome.LAKE),
            river=np.zeros((sample_width, sample_height), dtype=bool),
            downstream=np.full((sample_width, sample_height), -1, dtype=np.int8),
            flow=np.zeros((sample_width, sample_height), dtype=np.float32),
            land=np.ones((sample_width, sample_height), dtype=bool),
            mountain_pass=np.zeros((sample_width, sample_height), dtype=bool),
        )
        if biome in (Biome.MOUNTAINS, Biome.SNOW_PEAKS):
            sample.elevation[:] = 0.7
        characters, foreground, background = terrain_cells(sample, "biome")
        cells = console.rgb[x : x + sample_width, y : y + sample_height]
        cells["ch"], cells["fg"], cells["bg"] = characters, foreground, background
        unit = "of the sea" if biome == Biome.PACK_ICE else ""
        percent = round(100 * share[biome])
        amount = f"{percent}%" if percent >= 1 else "under 1%"
        console.print(x + sample_width + 2, y, BIOME_NAMES[biome], fg=TEXT)
        console.print(x + sample_width + 2, y + 1, f"{where} · {amount} {unit}".rstrip(), fg=DIM)
        y += 3
    return y


def sizes_whole() -> np.ndarray:
    """Draw one seed in every candidate size, side by side at the same scale."""
    gap = 2
    tallest = max(height for _, height in SIZE_CANDIDATES)
    total_width = gap + sum(width + gap for width, _ in SIZE_CANDIDATES)
    console = tcod.console.Console(total_width, tallest + 6, order="F")
    console.clear(bg=BACKGROUND)
    x = gap
    for width, height in SIZE_CANDIDATES:
        world = generate_world(SCREEN_SEED, width, height)
        draw_world(console, world, 0, 0, x, 1, width, height)
        land_regions = int(world.land.sum())
        console.print(x, tallest + 2, f"{width} x {height}", fg=TEXT)
        console.print(x, tallest + 3, f"{width * height} regions", fg=DIM)
        console.print(x, tallest + 4, f"{land_regions} of them land", fg=DIM)
        x += width + gap
    return console_to_pixels(console)


def sizes_in_game_screen() -> np.ndarray:
    """Draw the candidate sizes in the game screen with the bar at the bottom."""
    screens = []
    for width, height in SIZE_CANDIDATES:
        world = generate_world(SCREEN_SEED, width, height)
        console = new_screen()
        draw_mockup(console, world, width // 2, height // 2, "bottom")
        screens.append(console_to_pixels(console))
    top = np.concatenate(screens[:2], axis=1)
    bottom = np.concatenate(screens[2:], axis=1)
    return np.concatenate([top, bottom], axis=0)


def climate_overview() -> np.ndarray:
    """Draw height, temperature and rainfall side by side for a few seeds.

    Arrows beside the rainfall map show which way the wind blows there.
    """
    width, height = DEFAULT_WIDTH, DEFAULT_HEIGHT
    gap = 3
    cell_height = height + 4
    console = tcod.console.Console(
        gap + len(VIEWS) * (width + gap), 1 + len(CLIMATE_SEEDS) * cell_height, order="F"
    )
    console.clear(bg=BACKGROUND)
    for row, seed in enumerate(CLIMATE_SEEDS):
        world = generate_world(seed)
        y = 1 + row * cell_height
        for column, view in enumerate(VIEWS):
            x = gap + column * (width + gap)
            draw_world(console, world, 0, 0, x, y, width, height, view)
            console.print(x, y + height + 1, f"seed {seed}  {view}", fg=TEXT)
            if view == "rainfall":
                console.print(x, y + height + 2, "arrows: wind", fg=DIM)
                east = east_wind_share(world.latitude[0, :])
                for world_y in range(1, height, 3):
                    arrow = "←" if east[world_y] > 0.6 else "→" if east[world_y] < 0.4 else "·"
                    console.print(x - 2, y + world_y, arrow, fg=WIND)
    return console_to_pixels(console)


def climate_in_game_screen() -> np.ndarray:
    """Draw one world in the game screen in each of the three views."""
    world = generate_world(SCREEN_SEED)
    screens = []
    for view in VIEWS:
        console = new_screen()
        draw_mockup(console, world, world.width // 2, world.height // 2, "bottom", view)
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=0)


def map_screen() -> np.ndarray:
    """Draw the real map screen twice: at the start of a journey and some days in."""
    screen = MapScreen(seed=SCREEN_SEED, weather_number=WEATHER_NUMBER)
    screens = []
    for steps in (0, 30):
        for _ in range(steps):
            screen.walk(0, -1)  # north; a step into water simply does nothing
            screen.walk(1, -1)
        console = new_screen()
        screen.draw(console)
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=0)


def mountain_passes() -> np.ndarray:
    """Draw the map screen twice: stopped by the mountains, and inside a pass."""
    screen = MapScreen(seed=PASS_SEED, weather_number=WEATHER_NUMBER)
    world, game = screen.world, screen.game
    # Find a place to stand: beside a pass, with a wall of mountains next to it.
    straight = STEPS[:4]
    for pass_x, pass_y in np.argwhere(world.mountain_pass):
        for step_x, step_y in straight:
            x, y = int(pass_x) - step_x, int(pass_y) - step_y
            walls = [
                (wall_x, wall_y) for wall_x, wall_y in straight
                if is_mountain_wall(world, x + wall_x, y + wall_y)
            ]  # fmt: skip
            if can_enter(world, x, y) and not world.mountain_pass[x, y] and walls:
                break
        else:
            continue
        break
    game.player_x, game.player_y = x, y
    screen.camera_y = camera_for(world.height, MAP_AREA.height, y)
    screens = []
    for walk in (walls[0], (step_x, step_y)):
        screen.walk(*walk)  # first into the wall, then into the pass
        console = new_screen()
        screen.draw(console)
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=0)


def river_delta() -> np.ndarray:
    """Draw the map screen with the player standing where the great river meets the sea."""
    screen = MapScreen(seed=DELTA_SEED, weather_number=WEATHER_NUMBER)
    world, game = screen.world, screen.game
    game.player_x, game.player_y = (int(value) for value in np.argwhere(world.delta)[0])
    screen.camera_y = camera_for(world.height, MAP_AREA.height, game.player_y)
    console = new_screen()
    screen.draw(console)
    return console_to_pixels(console)


def calendar_and_sun() -> np.ndarray:
    """Draw the map screen twice: at dusk in the south, and looking at the far north."""
    screen = MapScreen(seed=SCREEN_SEED, weather_number=WEATHER_NUMBER)
    game, world = screen.game, screen.world
    while game.part_of_day != "dusk":
        screen.wait()
    console = new_screen()
    screen.draw(console)
    screens = [console_to_pixels(console)]
    # Wait until night has fallen, scroll to the pole and point at land there.
    screen.wait()
    screen.wait()
    screen.scroll(-world.height)
    polar_x, polar_y = next(
        (x, y) for y in range(2, MAP_AREA.height) for x in range(world.width) if world.land[x, y]
    )
    screen.point_at(MAP_AREA.x + polar_x - screen.camera_x, MAP_AREA.y + polar_y - screen.camera_y)
    console = new_screen()
    screen.draw(console)
    screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=0)


def day_and_night() -> np.ndarray:
    """Draw the map screen at six moments of the first day, three by two."""
    screen = MapScreen(seed=SCREEN_SEED, weather_number=WEATHER_NUMBER)
    for _ in range(12):
        screen.walk(0, -1)  # walk north first, so there is more land than sea in view
    start = screen.game.clock.minutes // (24 * 60) * 24 * 60 + 24 * 60  # the next midnight
    screens = []
    for hour in (5.5, 7, 12, 17.5, 19, 0):
        screen.game.clock.minutes = start + round(hour * 60)
        console = new_screen()
        screen.draw(console)
        screens.append(console_to_pixels(console))
    rows = [np.concatenate(screens[index : index + 3], axis=1) for index in (0, 3)]
    return np.concatenate(rows, axis=0)


def sunrise_over_the_world() -> np.ndarray:
    """Draw a whole world at 06:00 at midsummer and at midwinter, side by side."""
    world = generate_world(SCREEN_SEED)
    cells = terrain_cells(world)
    gap = 2
    moments = [("Midsummer, 06:00", 0.375), ("Midwinter, 06:00", 0.875)]
    console = tcod.console.Console(
        gap + len(moments) * (world.width + gap), world.height + 4, order="F"
    )
    console.clear(bg=BACKGROUND)
    for index, (label, year_phase) in enumerate(moments):
        x = gap + index * (world.width + gap)
        clock = Clock(round(year_phase * MINUTES_PER_YEAR) + 6 * 60)
        draw_world(console, world, 0, 0, x, 1, world.width, world.height, cells=cells)
        light_the_map(console, world, 0, 0, x, 1, world.width, world.height, clock)
        console.print(x, world.height + 2, label, fg=TEXT)
    return console_to_pixels(console)


SEASON_MIDDLES = [("Spring", 0.125), ("Summer", 0.375), ("Autumn", 0.625), ("Winter", 0.875)]


def seasons_whole() -> np.ndarray:
    """Draw a whole world halfway through each of the four seasons, side by side."""
    world = generate_world(SCREEN_SEED)
    gap = 2
    console = tcod.console.Console(
        gap + len(SEASON_MIDDLES) * (world.width + gap), world.height + 4, order="F"
    )
    console.clear(bg=BACKGROUND)
    for index, (label, year_phase) in enumerate(SEASON_MIDDLES):
        x = gap + index * (world.width + gap)
        cells = terrain_cells(world, "biome", year_phase)
        draw_world(console, world, 0, 0, x, 1, world.width, world.height, cells=cells)
        console.print(x, world.height + 2, label, fg=TEXT)
    return console_to_pixels(console)


def seasons_in_game_screen() -> np.ndarray:
    """Draw the map screen in the north at noon, halfway through each season, two by two."""
    screen = MapScreen(seed=SCREEN_SEED, weather_number=WEATHER_NUMBER)
    world, game = screen.world, screen.game
    # Stand in the north, on the first land that can be walked there.
    game.player_x, game.player_y = next(
        (x, y) for y in range(22, world.height) for x in range(20, world.width) if can_enter(world, x, y)
    )
    screen.camera_y = camera_for(world.height, MAP_AREA.height, game.player_y)
    screens = []
    for _, year_phase in SEASON_MIDDLES:
        game.clock.minutes = round(year_phase * MINUTES_PER_YEAR) + 12 * 60
        console = new_screen()
        screen.draw(console)
        screens.append(console_to_pixels(console))
    rows = [np.concatenate(screens[index : index + 2], axis=1) for index in (0, 2)]
    return np.concatenate(rows, axis=0)


def freezing_water() -> np.ndarray:
    """Draw the map screen beside a lake in the north, in summer and in winter.

    The mouse points at the lake, so the panel tells what it is that day.
    """
    screen = MapScreen(seed=SCREEN_SEED, weather_number=WEATHER_NUMBER)
    world, game = screen.world, screen.game
    # The northernmost lake that is open in summer and frozen in winter.
    changes = frozen_lakes(world, 0.875) & ~frozen_lakes(world, 0.375)
    lake_x, lake_y = min(zip(*np.nonzero(changes)), key=lambda region: (region[1], region[0]))
    game.player_x, game.player_y = next(
        (int(x), int(y))
        for x, y in ((lake_x - 1, lake_y), (lake_x, lake_y - 1), (lake_x + 1, lake_y))
        if can_enter(world, x, y) and not world.lake[x, y]
    )
    screen.camera_y = camera_for(world.height, MAP_AREA.height, game.player_y)
    screen.look = (int(lake_x), int(lake_y))
    screens = []
    for year_phase in (0.375, 0.875):
        game.clock.minutes = round(year_phase * MINUTES_PER_YEAR) + 12 * 60
        console = new_screen()
        screen.draw(console)
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=0)


def weather_on_the_map() -> np.ndarray:
    """Draw the map screen under rain in summer and under snow in winter.

    A picture stands still; in the window the rain and the snow fall.
    """
    screen = MapScreen(seed=SCREEN_SEED, weather_number=WEATHER_NUMBER)
    world, game = screen.world, screen.game
    screens = []
    # (the row to stand near, the day of the game, the hour)
    for row, day, hour in ((38, 46, 14), (26, 95, 14)):
        game.player_x, game.player_y = next(
            (x, y) for y in range(row, world.height) for x in range(26, world.width) if can_enter(world, x, y)
        )
        screen.camera_y = camera_for(world.height, MAP_AREA.height, game.player_y)
        game.clock.minutes = (day * 24 + hour) * 60
        console = new_screen()
        screen.draw(console)
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=0)


def _stand_at(screen: MapScreen, row: int, day: int, hour: float) -> None:
    """Put the player near a row of the world at a moment of the game, with the view around them."""
    world, game = screen.world, screen.game
    game.player_x, game.player_y = next(
        (x, y) for y in range(row, world.height) for x in range(26, world.width) if can_enter(world, x, y)
    )
    screen.camera_y = camera_for(world.height, MAP_AREA.height, game.player_y)
    game.clock.minutes = round((day * 24 + hour) * 60)
    screen._lit_minutes = float(game.clock.minutes)  # no gliding: the light of this very moment


def thunder_hail_mist() -> np.ndarray:
    """Draw the map screen in morning mist, under a thunderstorm by day and by night, and in hail."""
    seconds = [0.0]
    screen = MapScreen(
        seed=SCREEN_SEED, weather_number=WEATHER_NUMBER, animate=True, real_time=lambda: seconds[0]
    )
    screens = []
    # (the row to stand near, the day of the game, the hour, wait for a flash of lightning)
    moments = ((72, 47, 6.0, False), (72, 48, 17.0, True), (72, 48, 20.5, True), (36, 46, 15.0, False))
    for row, day, hour, flash in moments:
        _stand_at(screen, row, day, hour)
        if flash:
            # Let real time run on to the next frame in which a bolt strikes.
            weather = screen._weather(screen.game.clock)
            while flash_of(weather, screen._weather_frame())[0] < 1.0:
                seconds[0] += 1.0 / WEATHER_FRAMES_PER_SECOND
        console = new_screen()
        screen.draw(console)
        screens.append(console_to_pixels(console))
    rows = [np.concatenate(screens[index : index + 2], axis=1) for index in (0, 2)]
    return np.concatenate(rows, axis=0)


def storm_on_the_map() -> np.ndarray:
    """Draw the map screen in a blizzard by day and at dusk, in a sandstorm and by a rough sea."""
    seconds = [1.0]
    screen = MapScreen(
        seed=SCREEN_SEED, weather_number=WEATHER_NUMBER, animate=True, real_time=lambda: seconds[0]
    )
    screens = []
    # (the row to stand near, the day of the game, the hour)
    for row, day, hour in ((19, 107, 12.0), (19, 107, 15.5), (44, 100, 12.0), (33, 118, 12.0)):
        _stand_at(screen, row, day, hour)
        console = new_screen()
        screen.draw(console)
        screens.append(console_to_pixels(console))
    rows = [np.concatenate(screens[index : index + 2], axis=1) for index in (0, 2)]
    return np.concatenate(rows, axis=0)


def storm_wind_on_the_map() -> np.ndarray:
    """Draw the map screen in a storm that blows over green land and over the sea, in two places."""
    seconds = [1.0]
    screen = MapScreen(
        seed=SCREEN_SEED, weather_number=WEATHER_NUMBER, animate=True, real_time=lambda: seconds[0]
    )
    screens = []
    # (the row to stand near, the day of the game, the hour)
    for row, day, hour in ((36, 4, 15.0), (29, 119, 9.0)):
        _stand_at(screen, row, day, hour)
        console = new_screen()
        screen.draw(console)
        screens.append(console_to_pixels(console))
    return np.concatenate(screens, axis=1)


def northern_lights() -> np.ndarray:
    """Draw the map screen in the far north on a winter night full of northern lights."""
    screen = MapScreen(seed=SCREEN_SEED, weather_number=WEATHER_NUMBER)
    _stand_at(screen, 10, 93, 22.0)
    console = new_screen()
    screen.draw(console)
    return console_to_pixels(console)


# The colours of the weather chart: what it shows, and in which colour.
WEATHER_CHART = [
    ("cloud", (150, 154, 162)),
    ("rain", (60, 120, 230)),
    ("snow", (240, 244, 255)),
    ("thunder", (250, 220, 60)),
    ("hail", (190, 120, 240)),
    ("mist", (150, 200, 170)),
    ("sandstorm", (220, 170, 90)),
    ("blizzard", (130, 220, 240)),
    ("whitecaps", (40, 190, 190)),
]


def weather_model() -> np.ndarray:
    """Chart the weather of a whole world at six moments of two summer days.

    This is not how the weather will look in the game. It is a chart, like
    the temperature and rainfall views: it shows where the model puts the
    clouds, the rain and the storms, in flat colours over a dimmed map.
    """
    world = world_in_season(generate_world(SCREEN_SEED), 0.375)
    cells = terrain_cells(world, "biome", 0.375)
    gap = 2
    moments = [(day, hour) for day in (46, 47) for hour in (6, 12, 18)]
    console = tcod.console.Console(
        gap + len(moments) // 2 * (world.width + gap), 2 * (world.height + 4) + 2, order="F"
    )
    console.clear(bg=BACKGROUND)
    colours = dict(WEATHER_CHART)
    for index, (day, hour) in enumerate(moments):
        x = gap + index % 3 * (world.width + gap)
        y = 1 + index // 3 * (world.height + 4)
        draw_world(console, world, 0, 0, x, y, world.width, world.height, cells=cells)
        weather = weather_at(world, WEATHER_NUMBER, day * 24.0 + hour, 0.375)
        view = console.rgb[x : x + world.width, y : y + world.height]
        ground = view["bg"] * 0.45  # the map dimmed, so the weather stands out
        falling = weather.rain > 0.0
        layers = [
            ("cloud", weather.cloud * 0.75),
            ("rain", np.where(falling & ~weather.snowing, 0.35 + 0.65 * weather.rain, 0.0)),
            ("snow", np.where(falling & weather.snowing, 0.35 + 0.65 * weather.rain, 0.0)),
            ("mist", weather.mist),
            ("whitecaps", weather.whitecaps * 0.8),
            ("sandstorm", weather.sandstorm),
            ("blizzard", weather.blizzard),
            ("hail", weather.hail * 1.0),
            ("thunder", weather.thunder * 1.0),
        ]
        for name, strength in layers:
            ground += (np.array(colours[name]) - ground) * strength[..., np.newaxis]
        view["bg"] = np.clip(ground, 0, 255).astype(np.uint8)
        view["fg"] = (view["bg"] * 0.85).astype(np.uint8)
        console.print(x, y + world.height + 1, f"Summer day {day - 30}, {hour:02d}:00", fg=TEXT)
    legend_x = gap
    for name, colour in WEATHER_CHART:
        console.print(legend_x, console.height - 1, "  ", bg=colour)
        console.print(legend_x + 3, console.height - 1, name, fg=DIM)
        legend_x += len(name) + 6
    return console_to_pixels(console)


def relief() -> np.ndarray:
    """Draw one world three times: no slope shading, as built, and stronger."""
    world = generate_world(SCREEN_SEED)
    built = world_view.SHADE_PER_RISE
    choices = [("no shading", 0.0), ("shading as built", built), ("strong shading", built * 2)]
    gap = 2
    console = tcod.console.Console(
        gap + len(choices) * (world.width + gap), world.height + 4, order="F"
    )
    console.clear(bg=BACKGROUND)
    for index, (label, strength) in enumerate(choices):
        x = gap + index * (world.width + gap)
        # The strength is a fixed setting of the game; it is only changed
        # here, for the length of one drawing, to show the difference.
        world_view.SHADE_PER_RISE = strength
        draw_world(console, world, 0, 0, x, 1, world.width, world.height)
        console.print(x, world.height + 2, label, fg=TEXT)
    world_view.SHADE_PER_RISE = built
    return console_to_pixels(console)


def main() -> None:
    save(overview(), "worlds.png")
    save(game_screens(), "world-in-game-screen.png")
    save(sizes_whole(), "world-sizes-whole.png")
    save(sizes_in_game_screen(), "world-sizes-in-game-screen.png")
    save(climate_overview(), "climate.png")
    save(climate_in_game_screen(), "climate-in-game-screen.png")
    save(water_in_game_screen(), "water-in-game-screen.png")
    save(biome_legend(), "biome-legend.png")
    save(map_screen(), "map-screen.png")
    save(relief(), "relief.png")
    save(mountain_passes(), "mountain-passes.png")
    save(river_delta(), "river-delta.png")
    save(calendar_and_sun(), "calendar-and-sun.png")
    save(day_and_night(), "day-and-night.png", scale=1)
    save(sunrise_over_the_world(), "sunrise-over-the-world.png")
    save(seasons_whole(), "seasons-whole-world.png")
    save(seasons_in_game_screen(), "seasons-in-game-screen.png", scale=1)
    save(freezing_water(), "freezing-water.png")
    save(weather_model(), "weather-model.png")
    save(weather_on_the_map(), "weather-on-the-map.png")
    save(thunder_hail_mist(), "thunder-hail-mist.png", scale=1)
    save(storm_on_the_map(), "storm-on-the-map.png", scale=1)
    save(storm_wind_on_the_map(), "storm-wind-on-the-map.png", scale=1)
    save(northern_lights(), "northern-lights.png")


if __name__ == "__main__":
    main()
