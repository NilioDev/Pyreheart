"""Starts Pyreheart.

Run the game:                 python -m pyreheart
Start with another world:     python -m pyreheart --seed 7
Save a screenshot, no window: python -m pyreheart --screenshot shot.png
Play with fixed weather:      python -m pyreheart --weather 7
Show the font test screen:    python -m pyreheart --test-screen
Play with sound:              python -m pyreheart --sound
Find out why there is none:   python -m pyreheart --sound-check
"""

import argparse

from pyreheart.render.world_view import VIEWS


def main() -> None:
    parser = argparse.ArgumentParser(prog="pyreheart", description="Pyreheart")
    parser.add_argument(
        "--seed",
        type=int,
        default=1,
        help="the number the world is generated from (default: 1)",
    )
    parser.add_argument(
        "--weather",
        type=int,
        metavar="NUMBER",
        help="the number the weather follows from (default: another one for every "
        "new game; a screenshot uses 1, so it is the same picture every time)",
    )
    parser.add_argument(
        "--view",
        choices=VIEWS,
        default="biome",
        help="the map view to start in (default: biome)",
    )
    parser.add_argument(
        "--test-screen",
        action="store_true",
        help="show the font and colour test screen instead of the world map",
    )
    parser.add_argument(
        "--screenshot",
        metavar="FILE",
        help="save a screenshot as a PNG file and exit, without opening a window",
    )
    parser.add_argument(
        "--scale",
        type=int,
        default=2,
        help="whole-number zoom for the screenshot (default: 2, which is 1280 x 720)",
    )
    parser.add_argument(
        "--sound",
        action="store_true",
        help="play with sound; it is off until the music is worked on further",
    )
    parser.add_argument(
        "--sound-check",
        action="store_true",
        help="try the sound, report what works and what does not, and exit",
    )
    args = parser.parse_args()

    if args.sound_check:
        from pyreheart.sound.klankwerk import sound_check

        for line in sound_check():
            print(line, flush=True)
        return

    from pyreheart.sound import SilentSoundscape, open_soundscape

    # The sound is built in but waits for its turn: it only plays when asked
    # for, and only in the window; a screenshot and the test screen are silent.
    with_sound = args.sound and not (args.screenshot or args.test_screen)
    soundscape = open_soundscape() if with_sound else SilentSoundscape()

    writing = None
    if args.test_screen:
        from pyreheart.ui.test_screen import draw_test_screen

        draw, handle_event = draw_test_screen, None
    else:
        from pyreheart.ui.clipboard import copy_to_clipboard
        from pyreheart.ui.map_screen import MapScreen

        # In the window the light glides; a screenshot shows the moment itself.
        weather_number = 1 if args.screenshot and args.weather is None else args.weather

        screen = MapScreen(
            seed=args.seed, view=args.view, soundscape=soundscape,
            animate=not args.screenshot, weather_number=weather_number,
            copy_text=copy_to_clipboard,
        )  # fmt: skip
        draw, handle_event = screen.draw, screen.handle_event
        writing = screen.is_written_in

    if args.screenshot:
        # Imported here so that taking a screenshot never needs a display.
        from pyreheart.render.screenshot import save_screenshot
        from pyreheart.ui.panels import new_console

        console = new_console()
        draw(console)
        path = save_screenshot(console, args.screenshot, scale=args.scale)
        print(f"Saved screenshot to {path}")
        return

    from pyreheart.ui.window import run_window

    try:
        run_window(draw, handle_event, writing=writing)
    finally:
        soundscape.close()  # the sound stops with the game, also after an error


if __name__ == "__main__":
    main()
