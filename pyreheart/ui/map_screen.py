"""The world map screen: the first real screen of the game.

The map fills the full width of the screen, with a bar of three panels along
the bottom. A cursor marks one region; the LOCATION panel tells what lies
there. The cursor moves with the arrow keys or the mouse, and the map scrolls
along when the cursor comes close to its edge.

The layout of the bar is a first version; the real interface is designed later.
"""

import tcod.console
import tcod.event

from pyreheart.render.world_view import VIEWS, camera_for, describe_terrain, draw_world, terrain_cells
from pyreheart.ui.panels import BACKGROUND, DIM, TEXT, TITLE, Rect, draw_panel
from pyreheart.worldgen import generate_world
from pyreheart.worldgen.world import World

MAP_AREA = Rect(0, 0, 80, 35)
WORLD_PANEL = Rect(0, 35, 20, 10)
KEYS_PANEL = Rect(20, 35, 38, 10)
LOCATION_PANEL = Rect(58, 35, 22, 10)

# The cursor keeps at least this many regions between itself and the edge of
# the map area, so there is always something to see in the direction it moves.
SCROLL_MARGIN = 6
FAST_STEP = 5  # regions per key press while Shift is held down
WHEEL_STEP = 3  # regions per notch of the mouse wheel

CURSOR_TEXT = (24, 10, 0)
CURSOR_BACK = (255, 128, 40)

KEY_HELP = [
    ("Arrows or mouse", "look around"),
    ("Shift + arrows", "move faster"),
    ("Tab", "next map view"),
    ("N", "new world"),
    ("F11", "fullscreen"),
    ("Esc", "quit"),
]

# Which way each key moves the cursor, as (step east, step south).
_KEY = tcod.event.KeySym
MOVE_KEYS = {
    _KEY.UP: (0, -1), _KEY.DOWN: (0, 1), _KEY.LEFT: (-1, 0), _KEY.RIGHT: (1, 0),
    _KEY.KP_8: (0, -1), _KEY.KP_2: (0, 1), _KEY.KP_4: (-1, 0), _KEY.KP_6: (1, 0),
    _KEY.KP_7: (-1, -1), _KEY.KP_9: (1, -1), _KEY.KP_1: (-1, 1), _KEY.KP_3: (1, 1),
}  # fmt: skip


class MapScreen:
    """Shows one world and remembers where the player is looking."""

    def __init__(self, seed: int = 1, view: str = "biome") -> None:
        self.view = view
        self.new_world(seed)

    def new_world(self, seed: int) -> None:
        """Generate the world of a seed and look at its middle."""
        self.world: World = generate_world(seed)
        # The look of the world per view, worked out once (see ``_cells``).
        self._cells_per_view: dict[str, tuple] = {}
        self.cursor_x = self.world.width // 2
        self.cursor_y = self.world.height // 2
        self.camera_x = camera_for(self.world.width, MAP_AREA.width, self.cursor_x)
        self.camera_y = camera_for(self.world.height, MAP_AREA.height, self.cursor_y)

    # ----- What the player can do -----

    def move_cursor(self, step_x: int, step_y: int) -> None:
        """Move the cursor, staying inside the world, and scroll the map along."""
        self.cursor_x = _keep_between(self.cursor_x + step_x, 0, self.world.width - 1)
        self.cursor_y = _keep_between(self.cursor_y + step_y, 0, self.world.height - 1)
        self.camera_x = _scrolled(self.camera_x, self.cursor_x, self.world.width, MAP_AREA.width)
        self.camera_y = _scrolled(self.camera_y, self.cursor_y, self.world.height, MAP_AREA.height)

    def point_at(self, screen_x: int, screen_y: int) -> None:
        """Put the cursor on the region shown at a cell of the screen.

        Pointing never scrolls the map: it would slide away under the mouse.
        """
        if not MAP_AREA.contains(screen_x, screen_y):
            return
        world_x = screen_x - MAP_AREA.x + self.camera_x
        world_y = screen_y - MAP_AREA.y + self.camera_y
        self.cursor_x = _keep_between(world_x, 0, self.world.width - 1)
        self.cursor_y = _keep_between(world_y, 0, self.world.height - 1)

    def scroll(self, step_y: int) -> None:
        """Slide the map north (negative) or south, and keep the cursor in view."""
        if self.world.height <= MAP_AREA.height:
            return  # the whole world is in view already
        last_camera = self.world.height - MAP_AREA.height
        self.camera_y = _keep_between(self.camera_y + step_y, 0, last_camera)
        last_row_in_view = self.camera_y + MAP_AREA.height - 1
        self.cursor_y = _keep_between(self.cursor_y, self.camera_y, last_row_in_view)

    def next_view(self) -> None:
        """Switch to the next map view; after the last one comes the first."""
        self.view = VIEWS[(VIEWS.index(self.view) + 1) % len(VIEWS)]

    def handle_event(self, event: tcod.event.Event) -> None:
        """React to one key press or mouse action."""
        if isinstance(event, tcod.event.KeyDown):
            if event.sym in MOVE_KEYS:
                step_x, step_y = MOVE_KEYS[event.sym]
                step = FAST_STEP if event.mod & tcod.event.Modifier.SHIFT else 1
                self.move_cursor(step_x * step, step_y * step)
            elif event.repeat:
                return  # the keys below act once, not while they are held down
            elif event.sym == _KEY.TAB:
                self.next_view()
            elif event.sym == _KEY.N:
                self.new_world(self.world.seed + 1)
        elif isinstance(event, tcod.event.MouseMotion):
            # The window has already turned the mouse position into grid cells.
            self.point_at(int(event.position[0]), int(event.position[1]))
        elif isinstance(event, tcod.event.MouseWheel):
            self.scroll(-event.y * WHEEL_STEP)

    # ----- Drawing -----

    def draw(self, console: tcod.console.Console) -> None:
        """Fill the console with the map and the bar below it."""
        console.clear(bg=BACKGROUND)
        area = MAP_AREA
        draw_world(
            console, self.world, self.camera_x, self.camera_y,
            area.x, area.y, area.width, area.height, self.view, cells=self._cells(),
        )  # fmt: skip
        self._draw_cursor(console)
        self._draw_panel(console, WORLD_PANEL, "WORLD", self._world_lines())
        self._draw_panel(console, LOCATION_PANEL, "LOCATION", self._location_lines())
        draw_panel(console, KEYS_PANEL, "KEYS")
        inner = KEYS_PANEL.inner
        for row, (key, what) in enumerate(KEY_HELP):
            console.print(inner.x + 1, inner.y + 1 + row, key, fg=TEXT)
            console.print(inner.x + 19, inner.y + 1 + row, what, fg=DIM)

    def _cells(self) -> tuple:
        """Return the look of the whole world in the current view.

        Working it out takes a moment, and the screen is drawn 30 times a
        second, so the answer is kept until the world changes.
        """
        if self.view not in self._cells_per_view:
            self._cells_per_view[self.view] = terrain_cells(self.world, self.view)
        return self._cells_per_view[self.view]

    def _draw_cursor(self, console: tcod.console.Console) -> None:
        """Mark the region under the cursor, keeping its character readable."""
        screen_x = MAP_AREA.x + self.cursor_x - self.camera_x
        screen_y = MAP_AREA.y + self.cursor_y - self.camera_y
        if MAP_AREA.contains(screen_x, screen_y):
            console.rgb["fg"][screen_x, screen_y] = CURSOR_TEXT
            console.rgb["bg"][screen_x, screen_y] = CURSOR_BACK

    def _world_lines(self) -> list[str]:
        world = self.world
        return [
            f"Seed {world.seed}",
            f"{world.width} x {world.height} regions",
            f"Pole: {world.pole}",
            "",
            f"View: {self.view}",
        ]

    def _location_lines(self) -> list[str]:
        world, x, y = self.world, self.cursor_x, self.cursor_y
        return [
            describe_terrain(world, x, y),
            "",
            f"Region {x}, {y}",
            f"Height {float(world.elevation[x, y]):+.2f}",
            f"Temp   {round(float(world.temperature[x, y]))}°C",
            f"Rain   {round(float(world.rainfall[x, y]))} mm",
        ]

    @staticmethod
    def _draw_panel(
        console: tcod.console.Console, rect: Rect, title: str, lines: list[str]
    ) -> None:
        """Draw a panel with lines of text; the first line stands out."""
        draw_panel(console, rect, title)
        inner = rect.inner
        for row, line in enumerate(lines[: inner.height - 1]):
            colour = TITLE if row == 0 else TEXT
            console.print(inner.x + 1, inner.y + 1 + row, line[: inner.width - 2], fg=colour)


def _keep_between(value: int, lowest: int, highest: int) -> int:
    """Return ``value``, but never below ``lowest`` or above ``highest``."""
    return max(lowest, min(value, highest))


def _scrolled(camera: int, cursor: int, world_size: int, view_size: int) -> int:
    """Return where the view starts along one direction after the cursor moved.

    The view only moves when the cursor comes closer than SCROLL_MARGIN to
    its edge, and it never slides past the edge of the world.
    """
    if world_size <= view_size:
        return camera_for(world_size, view_size, cursor)  # all in view: stay centred
    camera = min(camera, cursor - SCROLL_MARGIN)
    camera = max(camera, cursor + SCROLL_MARGIN + 1 - view_size)
    return _keep_between(camera, 0, world_size - view_size)
