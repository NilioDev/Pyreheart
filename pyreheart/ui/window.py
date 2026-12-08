"""Opens the game window and keeps it running.

The window always shows the full 80 x 45 grid. It is scaled by whole numbers
only (2x, 3x, ...), so the font stays sharp. Any space that is left over, for
example on an ultra-wide monitor, becomes a black border.

Desktop scaling: many desktops enlarge everything, for example to 125%. The
window then has two sizes: the size the desktop talks about ("desktop units")
and the number of real pixels on the monitor. At 125% a window of 1280 units
is 1600 real pixels wide. If we ignored this, the desktop would stretch our
picture by 1.25 and the font would turn blurry. So we ask for the real pixels
(the "high DPI" flag below) and do our whole-number scaling on those.
"""

import math
from collections.abc import Callable

import tcod.console
import tcod.context
import tcod.event

from pyreheart import config
from pyreheart.render.tileset import load_tileset

# How many times per second the screen is redrawn while waiting for input.
# The game is turn-based, but later the screen keeps moving (rain, water).
FRAMES_PER_SECOND = 30


def run_window(
    draw: Callable[[tcod.console.Console], None],
    handle_event: Callable[[tcod.event.Event], None] | None = None,
    max_frames: int | None = None,
) -> None:
    """Open the window and keep drawing until the player quits.

    ``draw`` is a function that fills the console; it is called every frame.
    ``handle_event`` is a function that gets every key press and mouse action
    the window does not use itself. Mouse positions are given in grid cells.
    ``max_frames`` closes the window by itself after that many frames. Only
    automated checks use it; the game leaves it at None (run until quit).
    """
    console = tcod.console.Console(config.GRID_WIDTH, config.GRID_HEIGHT, order="F")
    with tcod.context.new(
        width=config.BASE_PIXEL_WIDTH * config.DEFAULT_WINDOW_SCALE,
        height=config.BASE_PIXEL_HEIGHT * config.DEFAULT_WINDOW_SCALE,
        tileset=load_tileset(),
        title=config.WINDOW_TITLE,
        vsync=True,
        # ALLOW_HIGHDPI: give us the real pixels of the monitor (see the top
        # of this file), instead of letting the desktop stretch the picture.
        sdl_window_flags=(
            tcod.context.SDL_WINDOW_RESIZABLE | tcod.context.SDL_WINDOW_ALLOW_HIGHDPI
        ),
    ) as context:
        _fit_window_to_real_pixels(context)
        frames = 0
        while max_frames is None or frames < max_frames:
            draw(console)
            # keep_aspect + integer_scaling: never stretch, only whole-number zoom.
            context.present(
                console, keep_aspect=True, integer_scaling=True, clear_color=(0, 0, 0)
            )
            frames += 1
            for event in tcod.event.wait(timeout=1 / FRAMES_PER_SECOND):
                if _wants_to_quit(event):
                    return
                if _wants_fullscreen_toggle(event):
                    window = context.sdl_window
                    if window is not None:
                        window.fullscreen = not window.fullscreen
                    continue
                if handle_event is not None:
                    # convert_event turns mouse positions from pixels into grid cells.
                    handle_event(context.convert_event(event))


def window_size_for_density(density: float) -> tuple[int, int]:
    """Return the window size, in desktop units, that gives a sharp picture.

    ``density`` is how many real pixels fit in one desktop unit: 1.0 without
    desktop scaling, 1.25 at 125%, 2.0 at 200%.

    We first pick the whole-number zoom in real pixels (never bigger than the
    default would look), then work back to the desktop units that hold exactly
    that many pixels. Rounding up keeps the window from ending up one pixel
    too small, which would make the zoom drop a step.
    """
    zoom = max(1, math.floor(config.DEFAULT_WINDOW_SCALE * density))
    width = math.ceil(config.BASE_PIXEL_WIDTH * zoom / density)
    height = math.ceil(config.BASE_PIXEL_HEIGHT * zoom / density)
    return width, height


def _fit_window_to_real_pixels(context: tcod.context.Context) -> None:
    """Resize the new window so the grid fills it at a whole-number zoom."""
    window, renderer = context.sdl_window, context.sdl_renderer
    if window is None or renderer is None:
        return
    tcod.event.get()  # let the desktop tell us about the window first
    # Compare the two sizes of the window to find the desktop scaling.
    density = renderer.output_size[0] / window.size[0]
    wanted = window_size_for_density(density)
    if window.size != wanted:
        window.size = wanted


def _wants_to_quit(event: tcod.event.Event) -> bool:
    """True when the window is closed or Esc is pressed."""
    if isinstance(event, tcod.event.Quit):
        return True
    return isinstance(event, tcod.event.KeyDown) and event.sym == tcod.event.KeySym.ESCAPE


def _wants_fullscreen_toggle(event: tcod.event.Event) -> bool:
    """True when F11 or Alt+Enter is pressed (not while the key is held down)."""
    if not isinstance(event, tcod.event.KeyDown) or event.repeat:
        return False
    if event.sym == tcod.event.KeySym.F11:
        return True
    alt_held = bool(event.mod & tcod.event.Modifier.ALT)
    return alt_held and event.sym == tcod.event.KeySym.RETURN
