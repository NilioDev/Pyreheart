"""Outlines of the future interface, to judge how the world looks inside it.

Nothing here works yet: the panels are empty frames with a title. Two
layouts are sketched so they can be compared:

- "bottom": the map over the full width of the screen with one bar along the
  bottom, closer to Diablo. This is the direction Nilio prefers.
- "sidebar": a panel on the right and a message log below the map, the
  classic roguelike layout.

The real interface is designed later; this file will be replaced then.
"""

import tcod.console

from pyreheart.render.world_view import camera_for, describe_terrain, draw_world
from pyreheart.ui.panels import BACKGROUND, DIM, TEXT, TITLE, Rect, draw_panel, new_console
from pyreheart.worldgen.world import World

PLAYER = (255, 255, 255)


# For each layout: where the map goes, whether it has a frame, and the other
# panels with their titles.
LAYOUTS = {
    "bottom": {
        "map": Rect(0, 0, 80, 35),
        "map_frame": False,
        "panels": [
            (Rect(0, 35, 20, 10), "CHARACTER"),
            (Rect(20, 35, 38, 10), "MESSAGES"),
            (Rect(58, 35, 22, 10), "LOCATION"),
        ],
    },
    "sidebar": {
        "map": Rect(0, 0, 58, 38),
        "map_frame": True,
        "panels": [
            (Rect(58, 0, 22, 14), "CHARACTER"),
            (Rect(58, 14, 22, 12), "LOCATION"),
            (Rect(58, 26, 22, 12), "TIME & WEATHER"),
            (Rect(0, 38, 80, 7), "MESSAGES"),
        ],
    },
}


def _map_view(layout: str) -> Rect:
    """Return the part of the screen where the world itself is drawn."""
    map_rect = LAYOUTS[layout]["map"]
    return map_rect.inner if LAYOUTS[layout]["map_frame"] else map_rect


def map_view_size(layout: str) -> tuple[int, int]:
    """Return how many regions of the world fit in the map panel (width, height)."""
    view = _map_view(layout)
    return view.width, view.height


def draw_mockup(
    console: tcod.console.Console,
    world: World,
    focus_x: int,
    focus_y: int,
    layout: str,
    view: str = "biome",
) -> None:
    """Draw the world inside the outlines of a layout.

    ``focus_x`` and ``focus_y`` are the region the view follows; an "@" marks
    it, where the player would stand.
    """
    console.clear(bg=BACKGROUND)
    if LAYOUTS[layout]["map_frame"]:
        draw_panel(console, LAYOUTS[layout]["map"], "WORLD MAP")
    area = _map_view(layout)
    camera_x = camera_for(world.width, area.width, focus_x)
    camera_y = camera_for(world.height, area.height, focus_y)
    draw_world(
        console, world, camera_x, camera_y, area.x, area.y, area.width, area.height, view
    )
    console.print(area.x + focus_x - camera_x, area.y + focus_y - camera_y, "@", fg=PLAYER)

    for rect, title in LAYOUTS[layout]["panels"]:
        draw_panel(console, rect, title)
        inner = rect.inner
        if title == "LOCATION":
            # The one panel that already shows something real.
            lines = [
                f"Region {focus_x}, {focus_y}",
                describe_terrain(world, focus_x, focus_y),
                f"Height {float(world.elevation[focus_x, focus_y]):+.2f}",
                f"Temp   {round(float(world.temperature[focus_x, focus_y]))}°C",
                f"Rain   {round(float(world.rainfall[focus_x, focus_y]))} mm",
                f"Seed {world.seed}   {world.width} x {world.height}",
                f"Pole: {world.pole}",
            ]
            for row, line in enumerate(lines[: inner.height - 1]):
                console.print(inner.x + 1, inner.y + 1 + row, line, fg=TEXT)
        else:
            console.print(inner.x + 1, inner.y + 1, "(later)", fg=DIM)


def new_screen() -> tcod.console.Console:
    """Create an empty console of the game's fixed grid size."""
    return new_console()
