# Architecture

How the code of Pyreheart is organised. `DESIGN.md` says *what* we are
building and why; this file says *where* things live in the code.

## The main idea

The rules of the game and the drawing of the game are kept strictly apart.
The game can run without a window at all ("headless"), which is how tests
and bots check it and how screenshots are made.

## Folders

| Folder | Job | Status |
| --- | --- | --- |
| `pyreheart/render/` | Draws: the font tiles, screenshots, later the map layers (terrain, light, weather, effects, interface). | started |
| `pyreheart/ui/` | The window, input, later menus and panels. | started |
| `pyreheart/worldgen/` | Builds the world from a seed. Never draws. | started (layers 1 to 6: height, climate, water, biomes, the great river, mountain passes) |
| `pyreheart/game/` | The rules: turns, entities, weather, time. Never draws. | started (the player on the world map, travel time, the clock, events) |
| `pyreheart/sound/` | Turns the events of the game into a soundscape. The game works without it. | started (the framework; the pieces come later) |
| `sound/` | The sound host that runs the Klankwerk engine beside the game (see `sound/README.md`). | started |
| `assets/fonts/` | The font, PxPlus IBM CGA. | done |
| `tests/` | Automatic tests, run with `pytest`. | started |
| `docs/screenshots/` | Screenshots that show each visual step. | started |
| `tools/` | Helper scripts for development, such as making preview pictures. | started |

## Files so far

- `pyreheart/config.py`: the fixed numbers everyone shares (grid of 80 x 45 cells, 8 x 8 pixels per cell).
- `pyreheart/render/tileset.py`: turns the font into pixel-exact 8 x 8 tiles.
- `pyreheart/render/screenshot.py`: turns a console into a picture or a PNG file, without a window.
- `pyreheart/ui/window.py`: opens the window, whole-number scaling (also with desktop scaling such as 125%), fullscreen, quit; hands key presses and mouse actions to the screen that is shown.
- `pyreheart/ui/panels.py`: small building blocks every screen shares (rectangles, framed panels, the empty screen).
- `pyreheart/ui/map_screen.py`: the world map screen: the map with the player on it, walking, scrolling, looking with the mouse, the map views and the panels with the time, the messages and the location.
- `pyreheart/game/game.py`: one game in progress: the world, where the player is, the clock, the turn counter and the messages. Walking and waiting are turns.
- `pyreheart/game/travel.py`: where the player can walk (not into water, and through mountains only by a pass), how long crossing a region takes per biome, and where a journey starts.
- `pyreheart/game/clock.py`: the clock of the game world (days, hours, minutes).
- `pyreheart/game/events.py`: the one place where the rules tell what happens (the landscape changed, night fell), for sound and whatever else wants to react.
- `pyreheart/sound/director.py`: listens to those events and decides the mood, day or night, the weather and the tension of the soundscape.
- `pyreheart/sound/soundscape.py`: the wishes the game can have of the sound, and a silent stand-in.
- `pyreheart/sound/klankwerk.py`: starts the sound host and sends it the wishes; without it the game is silent.
- `sound/host/host.mjs`: the sound host, a Node program that runs the Klankwerk engine unchanged.
- `tools/import_klankwerk.py`: copies the Klankwerk engine into `sound/klankwerk/`.
- `pyreheart/ui/test_screen.py`: a screen that shows the font and colours, for checking (`python -m pyreheart --test-screen`).
- `pyreheart/playtest.py`: the test list of this build: what the tester should try, what they marked and wrote, the list as plain text, and the small file that keeps it.
- `pyreheart/ui/message_log.py`: the message log (`M`): all messages the game has kept, to scroll back through.
- `pyreheart/ui/hud.py`: the bar below a local map (you, the tiles of the skills, the target) and the words loose over the map.
- `pyreheart/ui/help_screen.py`: the help (`?`): every key, and what every skill does.
- `pyreheart/ui/playtest_screen.py`: the test list in the game (`F1`): mark a test, write what you found, copy the whole list.
- `pyreheart/ui/clipboard.py`: puts a text on the clipboard of the desktop.
- `pyreheart/__main__.py`: the starting point of the program.
- `pyreheart/worldgen/noise.py`: random numbers and smooth noise that are the same on every computer.
- `pyreheart/worldgen/world.py`: the `World`, which holds everything known about one generated world.
- `pyreheart/worldgen/elevation.py`: layer 1, the height of the land and the depth of the sea.
- `pyreheart/worldgen/climate.py`: layer 2, temperature and rainfall (wind, sea and rain shadow).
- `pyreheart/worldgen/water.py`: layer 3, rivers and lakes (where the rain flows to).
- `pyreheart/worldgen/biomes.py`: layer 4, the biome of every region (from temperature, rain, height and water).
- `pyreheart/worldgen/delta.py`: layer 5, the great river of the jungle and its delta (picks the stream with the most water that reaches the sea in the jungle on a south coast, and remembers the region where it meets the sea).
- `pyreheart/worldgen/passes.py`: layer 6, the passes through the mountains (where a range closes land off, and as a shortcut through a long range).
- `pyreheart/worldgen/grid.py`: helpers for distances, connected areas and walking steps on a grid.
- `pyreheart/worldgen/generator.py`: builds a world from a seed and checks that it is sound.
- `pyreheart/render/world_view.py`: draws the world map in four views (biome, height, temperature, rainfall), with slope shading, a little colour variation per region, and a last step that softens the colours and lets the characters fade into their ground so the map stays calm.
- `pyreheart/local/forest.py`: the recipe of a local map, layer by layer: height, water, (later: what people built), places, trees, fallen trees and bushes; last it opens a way to every open cell.
- `pyreheart/local/brief.py`: what the world says about a region (height, rise above its neighbours, rain, river, the landscapes around it), and the character that follows from it.
- `pyreheart/local/landscape.py`: the ingredients of every character of a forest (pine ridge, wet hollow, open wood, ancient forest, mixed forest): which trees, how close, how hilly and rocky.
- `pyreheart/local/height.py`: the height of a local map, worked out at the place of a cell in the whole world so neighbouring regions run on; drops where the land is steep, loose rocks on steep slopes and at the foot of a drop.
- `pyreheart/local/water.py`: the water of a local map. A river of the world map comes in where the river of the neighbour leaves (a crossing point from both regions), takes the lowest way and digs a valley; deep in its middle, with fords of stepping stones that wander from bank to bank; the way the water flows in every cell. Brooks where enough water flows, pools in a wet hollow, muddy banks and reeds.
- `pyreheart/local/plants.py`: the plants on the forest floor (moss, ferns, brambles, heather, tall grass), placed by the shade of the crowns, the damp and the height, in patches that run on over the border.
- `pyreheart/local/places.py`: places with a story (gallows tree, stone circle, old graves, burnt hut, cave mouth, old battlefield, drowned chapel, witch's totems, plague pit, fallen statue, old well, struck tree, dolmen), one to three per region by its character, and bones near the camp as a warning. Each place levels its ground, keeps it free of trees and remembers its builder.
- `pyreheart/local/paths.py`: game trails that join the arrival, the camp, the ruin and the places, cross water at a ford and run over the edge into the next region (where, comes from both regions). Laid as a network that forks and meets.
- `pyreheart/local/descriptions.py`: a few words about every kind of ground, tree, place with a story and monster, and what a kind of ground does in the game, for the look key (L) on a local map.
- `pyreheart/game/wildlife.py`: the wild life of a local map: deer, boars, hares and foxes by the character of the region, the season and the hour; they keep away from the monsters and flee from whoever comes close. Small birds fly up from the crowns and crows circle places with a story. Not on the timeline; nobody hunts them.
- `pyreheart/render/local_wildlife.py`: draws the animals, the circling crows and the birds that fly up, in real time.
- `pyreheart/local/local_map.py`: the `LocalMap`, the kinds of ground and the one table of what each kind of ground does (walk, sight, cover, time of a step).
- `pyreheart/render/local_sun.py`: where the sun stands over a local map and the shadows the trees throw: west in the morning, short and towards the pole at noon, east in the evening, faint under cloud and by the moon.
- `pyreheart/render/local_water.py`: the life of the water on a local map: waves that drift with the current, foam around stepping stones and rocks, glints in the sun, and mist that rises from the water at dawn and lies in the low ground.
- `pyreheart/ui/mockup.py`: outlines of the future interface, to judge the world inside it. Temporary.
- `tools/world_previews.py`: makes the world pictures in `docs/screenshots/`.

## The world

The world map is a grid of *regions*. Everything known about the world is
stored as grids of numbers (numpy arrays) indexed `[x, y]`: x from west to
east, y from north to south, the same order the screen uses.

The world is built in layers, each using the ones before it: height first,
then climate, water, biomes and mountain passes. Height runs from -1.0 (deepest sea) through
0.0 (sea level) to 1.0 (highest peak). Temperature is the yearly average in
degrees Celsius, rainfall is in millimetres per year. Water flows from every
region to one of its four neighbours (north, east, south or west), which is
why a river can be drawn as an unbroken line. The biome of a region is
stored as a number; `worldgen/biomes.py` lists the biomes and the rules that
choose between them, `render/world_view.py` holds how each one looks.

Mountains are a wall on the world map. The only way through is a mountain
pass, stored as a grid that is True where a pass runs. The generator opens a
pass where mountains close a piece of land off completely, and where a thin,
low place in a range saves a long way around. A small valley with no way in
stays hidden. The settings are in `worldgen/passes.py`.

Every world has the same share of land (47% of the map), and the continent
and every island are at least 10 regions large, so there is always the same
room to play in. Both numbers are settings in `worldgen/elevation.py`.

Rules that keep worlds the same on every computer:

- Random numbers come from a hash of the seed and a position, never from a
  generator that depends on the order of the calls.
- Every part of the generator gets its own seed (`derive_seed`), so changing
  one part does not shift the randomness of another.
- The maths only uses plus, minus, times, divide and square root. Functions
  like sine can differ in the last digit between computers.
- A test holds the fingerprint of a known world, so worlds never change by
  accident.

## Sound

The rules of the game never make sound. They publish events
(`game/events.py`); the sound director subscribes to them and tells the
soundscape what the world should sound like. The soundscape is played by
Klankwerk, a soundscape engine made for web browsers, which runs unchanged
in a separate program beside the game (the sound host). `sound/README.md`
has the whole picture and how to set it up. Without the host the game runs
in silence; nothing else changes.

## The screen

Everything is drawn on a *console*: a grid of 80 x 45 cells. Each cell holds
one character, a foreground colour and a background colour. The window shows
that console enlarged by a whole number (2x, 3x, ...) and never stretches it,
so the font always stays sharp. Leftover space becomes black borders.

## Running it

```
python -m venv .venv
.venv/bin/pip install -e ".[dev]"

.venv/bin/python -m pyreheart                            # open the game window
.venv/bin/python -m pyreheart --screenshot shot.png      # save a screenshot, no window
.venv/bin/pytest                                         # run the tests
.venv/bin/python tools/world_previews.py                 # remake the world pictures
```

Keys in the window: `F11` or `Alt+Enter` for fullscreen, `F1` for the test list of the build, `?` for the help with all keys, `F3` for developer info, `Esc` to quit.
