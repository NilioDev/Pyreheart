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
| `pyreheart/worldgen/` | Builds the world from a seed. Never draws. | planned |
| `pyreheart/game/` | The rules: turns, entities, weather, time. Never draws. | planned |
| `assets/fonts/` | The font, PxPlus IBM CGA. | done |
| `tests/` | Automatic tests, run with `pytest`. | started |
| `docs/screenshots/` | Screenshots that show each visual step. | started |

## Files so far

- `pyreheart/config.py`: the fixed numbers everyone shares (grid of 80 x 45 cells, 8 x 8 pixels per cell).
- `pyreheart/render/tileset.py`: turns the font into pixel-exact 8 x 8 tiles.
- `pyreheart/render/screenshot.py`: turns a console into a picture or a PNG file, without a window.
- `pyreheart/ui/window.py`: opens the window, whole-number scaling (also with desktop scaling such as 125%), fullscreen, quit.
- `pyreheart/ui/test_screen.py`: a temporary screen that shows the font and colours. The world map will replace it.
- `pyreheart/__main__.py`: the starting point of the program.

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
```

Keys in the window: `F11` or `Alt+Enter` for fullscreen, `Esc` to quit.
