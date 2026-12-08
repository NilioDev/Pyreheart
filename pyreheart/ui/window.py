"""Opens the game window and keeps it running.

The window always shows the full 80 x 45 grid. It is scaled by whole numbers
only (2x, 3x, ...), so the font stays sharp. Any space that is left over, for
example on an ultra-wide monitor, becomes a black border.
"""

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
    max_frames: int | None = None,
) -> None:
    """Open the window and keep drawing until the player quits.

    ``draw`` is a function that fills the console; it is called every frame.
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
        sdl_window_flags=tcod.context.SDL_WINDOW_RESIZABLE,
    ) as context:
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
