"""Starts Pyreheart.

Run the game:                 python -m pyreheart
Save a screenshot, no window: python -m pyreheart --screenshot shot.png
"""

import argparse

from pyreheart.ui.test_screen import draw_test_screen, new_console


def main() -> None:
    parser = argparse.ArgumentParser(prog="pyreheart", description="Pyreheart")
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
    args = parser.parse_args()

    if args.screenshot:
        # Imported here so that taking a screenshot never needs a display.
        from pyreheart.render.screenshot import save_screenshot

        console = new_console()
        draw_test_screen(console)
        path = save_screenshot(console, args.screenshot, scale=args.scale)
        print(f"Saved screenshot to {path}")
        return

    from pyreheart.ui.window import run_window

    run_window(draw_test_screen)


if __name__ == "__main__":
    main()
