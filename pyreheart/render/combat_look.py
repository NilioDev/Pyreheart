"""How a fight looks: what a blow and a death do on the screen.

The rules of a fight take no time of the real world: a blow lands and the
game goes on (see game/game.py). The look of a blow does take a moment, a
few tenths of a second. It never makes the player wait: the next key works
at once, while the flash of the last blow still fades.

The style is light first, plus a few orderly characters. Three things show:

- **A blow.** The sword of the player draws an arc through the cells in
  front of them. Whoever is hit flashes white for a moment and then red,
  and drops of blood land behind them.
- **A death.** The monster flashes, turns red and falls apart: three small
  pieces fly off, a pool of blood spreads, and a last breath rises.
- **The player is hurt.** A red glow creeps in from the edges of the map.
- **A number**, when they are switched on: how much life the blow took. It
  rises above whoever was hit, a cell at a time, and fades.
- **A shot.** An arrow or a bolt flies from the one who shoots to the one
  who is hit: a point, a shaft of two cells and a faint streak behind it.
  It carries no light of its own. Whoever is hit flashes when it arrives.
- **A heavy blow that is on its way.** The cells it will land on glow red
  and breathe, and one of them shows how many actions the player has left.
  With one action left it breathes fast. Whoever raised the blow glows
  with it. When it lands, the cells burst into dust.

Blood and pieces stay where they land for as long as the player is on the
local map. They are *stains*: marks on the ground, lit like the ground.

Every part of an effect is worked out from the seconds since it began, so
the same moment always looks the same. Nothing moves off the grid: only
characters and colours change.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

import numpy as np
import tcod.console

from pyreheart.game.events import ArrivedOnLocalMap, BlowLanded, EventBus, HeavyBlowLanded
from pyreheart.local.local_map import LocalMap
from pyreheart.local.sight import cells_between
from pyreheart.render.local_view import SEE_THROUGH_OUTER

Colour = tuple[float, float, float]

WHITE: Colour = (255.0, 255.0, 255.0)
STEEL: Colour = (236.0, 240.0, 248.0)  # the arc of the sword
PIECE_FLYING: Colour = (236.0, 226.0, 204.0)  # what flies off a dying monster ...
PIECE: Colour = (190.0, 176.0, 150.0)  # ... and how it lies there afterwards
BREATH: Colour = (200.0, 210.0, 220.0)
NUMBER_DEALT: Colour = (255.0, 255.0, 255.0)
NUMBER_TAKEN: Colour = (255.0, 150.0, 130.0)
# The colours of blood, from the bright core of a hit (0.0) to nearly black (1.0).
_BLOOD = ((0.0, (255, 150, 130)), (0.25, (226, 40, 40)), (0.5, (160, 16, 26)), (0.75, (92, 8, 18)), (1.0, (36, 4, 10)))

# The moments of a blow, in seconds after it landed.
SWING_SECONDS = 0.15  # the arc of the sword: three cells, one after the other
STRUCK_AFTER = 0.05  # the one who is hit starts to flash
FLASH_SECONDS = 0.07  # ... white for this long, then red, fading
DROPS_AFTER = 0.08  # the drops of blood lie on the ground
BLOW_SECONDS = 0.8
# A number rises above whoever was hit: it starts a cell above them and
# climbs a cell at a time. On its last cell it fades.
NUMBER_STEP_SECONDS = 0.22  # how long a number stays on one cell
NUMBER_RISES = 4  # how many cells it climbs through
NUMBER_SECONDS = NUMBER_STEP_SECONDS * NUMBER_RISES
NUMBER_FADES_TO = 0.45  # how much of its colour is left on its last cell
NUMBERS_APART = 2  # numbers on one row this many columns apart or closer never rise side by side
# The moments of a death.
DEATH_FLASH = 0.1  # white until here ...
FALLS_AFTER = 0.3  # ... red until here; then the corpse lies there
POOL_AFTER = 0.25  # the pool of blood starts to spread
POOL_SECONDS = 0.7  # ... and has spread over its four cells after this long
POOL_STRENGTH = 0.75
PIECE_STEP_SECONDS = 0.07  # a flying piece moves a cell in this time
BREATH_AFTER = 0.5  # the last breath rises: three cells, each for BREATH_STEP_SECONDS
BREATH_STEP_SECONDS = 0.4
DEATH_SECONDS = 2.0
# Each piece that flies off: to which side of the blow, how many cells far, and its character.
PIECES = ((-1, 2, ","), (0, 3, "'"), (1, 2, "."))
# The red glow along the edge of the map when the player is hurt.
# An arrow or a bolt in flight.
ARROW_SPEED = 46.0  # cells a second
ARROW_HEADS = {(1, 0): "►", (-1, 0): "◄", (0, -1): "▲", (0, 1): "▼"}
WOOD: Colour = (214.0, 190.0, 140.0)  # its shaft
STREAK: Colour = (200.0, 200.0, 210.0)  # the air behind it
# The ground under a heavy blow that is on its way.
DANGER: Colour = (236.0, 44.0, 52.0)
DANGER_RIM: Colour = (255.0, 132.0, 96.0)
DANGER_HOT: Colour = (255.0, 150.0, 90.0)  # behind the number, with one action left
COUNT: Colour = (255.0, 232.0, 204.0)  # the number itself, while there is time
WARNING_BREATHES = 0.75  # how many times a second the ground breathes ...
WARNING_HURRIES = 1.7  # ... and with one action left
WARNING_LIGHT = 2.6  # how many cells around the blow the red light reaches
# The moment it lands: the cells burst into dust.
DUST_BRIGHT: Colour = (255.0, 240.0, 210.0)
DUST: Colour = (150.0, 124.0, 96.0)
SLAM_SECONDS = 0.9
DUST_HANGS = 0.45  # for this part of it, dust hangs over the cells
GLOW_STRENGTH = 0.5
GLOW_REACH = 4.0  # how many cells it creeps in from the edge
GLOW_SECONDS = 0.7


def blood(depth: float) -> Colour:
    """The colour of blood: 0.0 is the bright core of a hit, 1.0 nearly black."""
    depth = min(max(depth, 0.0), 1.0)
    for (low, first), (high, second) in zip(_BLOOD, _BLOOD[1:]):
        if depth <= high:
            return _mix(first, second, (depth - low) / (high - low))
    return _BLOOD[-1][1]


def envelope(seconds: float, rise: float, hold: float, fall: float) -> float:
    """From 0 to 1 in ``rise`` seconds, stay for ``hold``, back to 0 in ``fall``."""
    if seconds < 0:
        return 0.0
    if seconds < rise:
        return seconds / rise
    if seconds < rise + hold:
        return 1.0
    return max(0.0, 1.0 - (seconds - rise - hold) / fall)


def stroke(step_x: int, step_y: int) -> str:
    """The line character that best follows a direction."""
    angle = math.degrees(math.atan2(-step_y, step_x)) % 180
    if angle < 22.5 or angle >= 157.5:
        return "─"
    if angle < 67.5:
        return "/"
    if angle < 112.5:
        return "│"
    return "\\"


def _mix(first: Colour, second: Colour, amount: float) -> Colour:
    return tuple(a + (b - a) * amount for a, b in zip(first, second))


def _towards(from_place: tuple[int, int], at_place: tuple[int, int]) -> tuple[int, int]:
    """The direction of a blow, as a step of -1, 0 or 1 east and south."""
    (from_x, from_y), (at_x, at_y) = from_place, at_place
    return (at_x > from_x) - (at_x < from_x), (at_y > from_y) - (at_y < from_y)


@dataclass(frozen=True)
class Stain:
    """A mark that stays on the ground: a drop of blood, a piece, or a pool of blood."""

    x: int
    y: int
    character: str | None  # None is a pool: it colours the ground
    colour: Colour
    since: float  # the moment of real time from which it lies there
    strength: float = 1.0  # how much a pool colours the ground
    spreads: float = 0.0  # how many seconds a pool takes to reach that strength


class Canvas:
    """The piece of local map on the screen, for effects to draw on.

    Places are cells of the local map. Whatever is out of view or out of
    the player's sight is not drawn. A character never hides a figure,
    unless it is put there ``over`` it.
    """

    def __init__(
        self,
        console: tcod.console.Console,
        visible: np.ndarray,
        figures: set[tuple[int, int]],
        camera_x: int,
        camera_y: int,
        x: int,
        y: int,
        width: int,
        height: int,
    ) -> None:
        self.console, self.visible, self.figures = console, visible, figures
        # The cells that warn of a heavy blow. One of them shows a count, so no other number is written there.
        self.warned: set[tuple[int, int]] = set()
        self.camera_x, self.camera_y = camera_x, camera_y
        self.x, self.y, self.width, self.height = x, y, width, height

    def cell(self, x: int, y: int) -> tuple[int, int] | None:
        """The cell of the screen that shows a place, if the player sees that place right now."""
        if not (0 <= x < self.visible.shape[0] and 0 <= y < self.visible.shape[1]) or not self.visible[x, y]:
            return None
        cell_x, cell_y = self.x + x - self.camera_x, self.y + y - self.camera_y
        if not (self.x <= cell_x < self.x + self.width and self.y <= cell_y < self.y + self.height):
            return None
        return cell_x, cell_y

    def put(self, x: int, y: int, character: str, colour: Colour, over: bool = False) -> None:
        """Put a character on a place."""
        cell = self.cell(x, y)
        if cell is None or ((x, y) in self.figures and not over):
            return
        self.console.rgb["ch"][cell] = ord(character)
        self.console.rgb["fg"][cell][:3] = _bytes(colour)

    def mark(self, x: int, y: int, character: str, colour: Colour, ground: Colour) -> None:
        """Put a character on a place on a ground of its own colour: a sign that has to be read."""
        cell = self.cell(x, y)
        if cell is None or (x, y) in self.figures:
            return
        self.console.rgb["ch"][cell] = ord(character)
        self.console.rgb["fg"][cell][:3] = _bytes(colour)
        self.console.rgb["bg"][cell][:3] = _bytes(ground)

    def write(self, x: int, y: int, text: str, colour: Colour) -> None:
        """Write a short text from a place to the east.

        Like any character, it hides no figure. It also keeps off the cells
        that warn of a heavy blow: a number there would read as its count.
        """
        for number, character in enumerate(text):
            if (x + number, y) not in self.warned:
                self.put(x + number, y, character, colour)

    def tint(self, x: int, y: int, colour: Colour, amount: float) -> None:
        """Pull the colour of the character on a place towards a colour (0 nothing, 1 fully)."""
        self._pull("fg", x, y, colour, amount)

    def wash(self, x: int, y: int, colour: Colour, amount: float) -> None:
        """Pull the ground of a place towards a colour."""
        self._pull("bg", x, y, colour, amount)

    def _pull(self, layer: str, x: int, y: int, colour: Colour, amount: float) -> None:
        cell = self.cell(x, y)
        if cell is None or amount <= 0:
            return
        now = tuple(float(part) for part in self.console.rgb[layer][cell][:3])
        self.console.rgb[layer][cell][:3] = _bytes(_mix(now, colour, min(amount, 1.0)))


def _bytes(colour: Colour) -> tuple[int, int, int]:
    return tuple(int(min(max(round(part), 0), 255)) for part in colour)


class CombatLook:
    """Keeps what a fight leaves to be seen: the effects that are playing and the stains that stay.

    It listens to the game (see ``listen_to``) and is asked to paint by the
    screen, in three goes: the stains before the light, the effects after
    the figures, and the glow last of all.
    """

    def __init__(self, real_time: Callable[[], float]) -> None:
        self._real_time = real_time
        self.glow = True  # the red glow along the edge when the player is hurt
        self.numbers = False  # how much life a blow took, as a number next to whoever was hit
        self.clear()

    def clear(self) -> None:
        """Forget every effect and every stain: the player is on a fresh local map."""
        # Every effect that plays: when it began, how long it lasts, and what draws it.
        self._playing: list[tuple[float, float, Callable[[Canvas, float], None]]] = []
        self._stains: dict[tuple[int, int, bool], Stain] = {}
        # Where a monster is dying, and the moment its corpse lies there.
        self._falling: list[tuple[tuple[int, int], float]] = []
        self._hurt_at: list[float] = []  # the moments the player was hurt
        # For each place where a number rose: the moment from which the next one can start.
        self._number_free_at: dict[tuple[int, int], float] = {}

    def listen_to(self, events: EventBus) -> None:
        """Subscribe to what happens in a fight."""
        events.subscribe(BlowLanded, self.blow_landed)
        events.subscribe(HeavyBlowLanded, self.heavy_blow_landed)
        events.subscribe(ArrivedOnLocalMap, lambda event: self.clear())

    @property
    def stains(self) -> list[Stain]:
        return list(self._stains.values())

    def blow_landed(self, event: BlowLanded) -> None:
        """A blow landed: start its look, and lay down what it leaves on the ground."""
        now = self._real_time()
        self._forget_what_is_over(now)
        step_x, step_y = _towards(event.from_place, event.at_place)
        side_x, side_y = -step_y, step_x
        at_x, at_y = event.at_place
        if event.shot:
            # First the arrow flies. Everything that follows starts when it arrives.
            way = cells_between(event.from_place, event.at_place)
            flight = len(way) / ARROW_SPEED
            start = event.from_place
            self._playing.append((now, flight, lambda canvas, seconds: _arrow(canvas, seconds, start, way)))
            if event.killed:
                # Until the arrow arrives the monster stands there as it did, though by the rules it is dead already.
                kind = event.target.kind
                self._playing.append(
                    (now, flight, lambda canvas, seconds: canvas.put(at_x, at_y, kind.letter, kind.colour, over=True))
                )
            now += flight
        self._playing.append((now, BLOW_SECONDS, lambda canvas, seconds: _blow(canvas, seconds, event)))
        if self.numbers:
            colour = NUMBER_TAKEN if event.target.is_player else NUMBER_DEALT
            number = _RisingNumber(str(event.damage), colour, event.at_place)
            self._playing.append((self._number_starts(event.at_place, now), NUMBER_SECONDS, number))
        # Two drops of blood land behind whoever is hit.
        for number, (off_x, off_y) in enumerate(((step_x, step_y), (2 * step_x + side_x, 2 * step_y + side_y))):
            self._stain(Stain(at_x + off_x, at_y + off_y, "," if number % 2 else "'", blood(0.35), now + DROPS_AFTER))
        if event.target.is_player:
            self._hurt_at.append(now)
        if not event.killed:
            return
        kind = event.target.kind
        self._playing.append(
            (now, DEATH_SECONDS, lambda canvas, seconds: _death(canvas, seconds, kind, event.at_place, (step_x, step_y)))
        )
        self._falling.append((event.at_place, now + FALLS_AFTER))
        # The pool of blood: under the corpse first, then three cells on, away from the blow.
        pool = ((0, 0), (step_x, step_y), (step_x + side_x, step_y + side_y), (2 * step_x, 2 * step_y))
        for number, (off_x, off_y) in enumerate(pool):
            since = now + POOL_AFTER + POOL_SECONDS * number / 4
            self._stain(Stain(at_x + off_x, at_y + off_y, None, blood(0.68), since, POOL_STRENGTH, POOL_SECONDS / 3))
        # The pieces lie where their flight ends (see ``_death``).
        for side, reach, character in PIECES:
            x, y = _piece_at(event.at_place, (step_x, step_y), side, reach)
            lands = now + DEATH_FLASH + PIECE_STEP_SECONDS * (reach - 1)
            self._stain(Stain(x, y, character, PIECE, lands))

    def heavy_blow_landed(self, event: HeavyBlowLanded) -> None:
        """A heavy blow came down: its cells burst into dust."""
        cells = event.cells
        self._playing.append((self._real_time(), SLAM_SECONDS, lambda canvas, seconds: _slam(canvas, seconds, cells)))

    def paint_warnings(self, canvas: Canvas, warnings: list[tuple[tuple, int, tuple[int, int]]]) -> None:
        """Draw the heavy blows that are on their way.

        Each warning is the cells the blow will land on (the one it is
        aimed at first), how many actions the player has left before it
        lands, and where whoever raised it stands.
        """
        now = self._real_time()
        for cells, actions, attacker_place in warnings:
            canvas.warned.update(cells)
            _warning(canvas, now, cells, actions, attacker_place)

    def _number_starts(self, place: tuple[int, int], now: float) -> float:
        """The moment the number of a blow on a place starts to rise.

        The player and a monster often hit each other in the same moment.
        Their numbers side by side would read as one number: a 6 beside an
        8 as 68. So a number waits one step for a number that has just
        started on the same place or right beside it, and rises a cell
        behind it.
        """
        x, y = place
        starts = now + DROPS_AFTER
        for (other_x, other_y), free_at in self._number_free_at.items():
            if other_y == y and abs(other_x - x) <= NUMBERS_APART:
                starts = max(starts, free_at)
        self._number_free_at[place] = starts + NUMBER_STEP_SECONDS
        return starts

    def _stain(self, stain: Stain) -> None:
        """Lay a stain down. A cell holds one pool and one character at most.

        Where the same lies already, it stays as it is: a pool does not
        spread twice. Another character takes the place of the old one.
        """
        key = (stain.x, stain.y, stain.character is None)
        lying = self._stains.get(key)
        if lying is None or lying.character != stain.character:
            self._stains[key] = stain

    def _forget_what_is_over(self, now: float) -> None:
        self._playing = [effect for effect in self._playing if now - effect[0] < effect[1]]
        self._number_free_at = {place: moment for place, moment in self._number_free_at.items() if moment > now}
        self._falling = [(place, lies) for place, lies in self._falling if now < lies]
        self._hurt_at = [moment for moment in self._hurt_at if now - moment < GLOW_SECONDS]

    def still_falling(self) -> set[tuple[int, int]]:
        """The places where a monster is dying right now: its corpse does not lie there yet."""
        now = self._real_time()
        return {place for place, lies in self._falling if now < lies}

    def paint_stains(
        self,
        console: tcod.console.Console,
        local: LocalMap,
        player: tuple[int, int],
        camera_x: int,
        camera_y: int,
        x: int,
        y: int,
        width: int,
        height: int,
    ) -> None:
        """Paint the stains on a drawn piece of local map. Call this before the light is put on.

        A stain lies on ground one can stand on. Under the crown of a tree
        it shows only close to the player, where the crown is see-through.
        """
        now = self._real_time()
        # Pools first, so that a drop or a piece on a pool still shows.
        for stain in sorted(self._stains.values(), key=lambda stain: stain.character is not None):
            age = now - stain.since
            cell_x, cell_y = x + stain.x - camera_x, y + stain.y - camera_y
            if age < 0 or not (x <= cell_x < x + width and y <= cell_y < y + height):
                continue
            if not local.inside(stain.x, stain.y) or not local.walkable[stain.x, stain.y]:
                continue
            far = math.hypot(stain.x - player[0], stain.y - player[1]) > SEE_THROUGH_OUTER
            if local.canopy[stain.x, stain.y] >= 0 and far:
                continue
            text, ground = console.rgb["fg"][cell_x, cell_y, :3], console.rgb["bg"][cell_x, cell_y, :3]
            if stain.character is None:
                amount = stain.strength * (1.0 if stain.spreads <= 0 else min(1.0, age / stain.spreads))
                ground[:] = _bytes(_mix(tuple(float(part) for part in ground), stain.colour, amount))
                text[:] = _bytes(_mix(tuple(float(part) for part in text), stain.colour, 0.6 * amount))
            else:
                console.rgb["ch"][cell_x, cell_y] = ord(stain.character)
                text[:] = _bytes(stain.colour)

    def paint(self, canvas: Canvas) -> None:
        """Paint every effect that is playing. Call this after the figures are drawn."""
        now = self._real_time()
        self._forget_what_is_over(now)
        for began, _, draw in self._playing:
            if now >= began:  # a number can be waiting for the one before it
                draw(canvas, now - began)

    def paint_glow(self, console: tcod.console.Console, x: int, y: int, width: int, height: int) -> None:
        """Let red creep in from the edges of the map for a moment after the player is hurt."""
        if not self.glow:
            return
        now = self._real_time()
        amount = GLOW_STRENGTH * max(
            (envelope(now - moment - STRUCK_AFTER, 0.02, 0.1, 0.5) for moment in self._hurt_at), default=0.0
        )
        if amount <= 0:
            return
        columns, rows = np.meshgrid(np.arange(width), np.arange(height), indexing="ij")
        edge = np.minimum(np.minimum(columns, width - 1 - columns), np.minimum(rows, height - 1 - rows))
        creep = (np.clip(1.0 - edge / GLOW_REACH, 0.0, 1.0) ** 2.4 * amount * 0.7)[..., np.newaxis]
        colour = np.array(blood(0.3))
        area = console.rgb[x : x + width, y : y + height]
        ground = area["bg"][..., :3] * (1.0 - 0.6 * creep) + colour * creep
        text = area["fg"][..., :3] * (1.0 - 0.4 * creep) + colour * creep * 0.6
        area["bg"][..., :3] = np.clip(np.round(ground), 0, 255).astype(np.uint8)
        area["fg"][..., :3] = np.clip(np.round(text), 0, 255).astype(np.uint8)


def _piece_at(place: tuple[int, int], towards: tuple[int, int], side: int, step: int) -> tuple[int, int]:
    """Where a piece that flies off a dying monster is after ``step`` cells of flight."""
    (x, y), (step_x, step_y) = place, towards
    side_x, side_y = -step_y, step_x
    sideways = side * (step // 2 + step % 2)
    return x + step_x * step + side_x * sideways, y + step_y * step + side_y * sideways


def _struck(canvas: Canvas, place: tuple[int, int], seconds: float) -> None:
    """Whoever stands on the place was hit: a white flash, then red that fades."""
    if seconds < 0:
        return
    if seconds < FLASH_SECONDS:
        canvas.tint(*place, WHITE, 1.0)
        canvas.wash(*place, blood(0.3), 0.7)
    else:
        fading = envelope(seconds - FLASH_SECONDS, 0.0, 0.05, 0.35)
        canvas.tint(*place, blood(0.3), 0.85 * fading)
        canvas.wash(*place, blood(0.6), 0.45 * fading)


def _blow(canvas: Canvas, seconds: float, event: BlowLanded) -> None:
    """Draw a blow, ``seconds`` after it landed."""
    step_x, step_y = _towards(event.from_place, event.at_place)
    side_x, side_y = -step_y, step_x
    from_x, from_y = event.from_place
    if event.attacker.is_player and not event.shot and seconds < SWING_SECONDS:
        # The arc of the sword: the cell left of the blow, the blow itself, the cell right of it.
        arc = ((step_x - side_x, step_y - side_y), (step_x, step_y), (step_x + side_x, step_y + side_y))
        part = int(seconds / (SWING_SECONDS / 3))
        off_x, off_y = arc[part]
        if part != 1:  # in the middle the sword is on the target: the flash shows it
            canvas.put(from_x + off_x, from_y + off_y, stroke(-off_y, off_x), STEEL)
    if not event.killed:
        # The flash follows whoever was hit, also when they have walked on since.
        _struck(canvas, event.target.place, seconds - STRUCK_AFTER)


def _arrow(canvas: Canvas, seconds: float, start: tuple[int, int], way: list[tuple[int, int]]) -> None:
    """Draw an arrow in flight, ``seconds`` after it left ``start``. ``way`` is the cells it flies through."""
    at = int(seconds * ARROW_SPEED)
    if not 0 <= at < len(way):
        return
    step_x, step_y = way[-1][0] - start[0], way[-1][1] - start[1]
    if abs(step_x) >= abs(step_y):
        facing = ((step_x > 0) - (step_x < 0), 0)
    else:
        facing = (0, (step_y > 0) - (step_y < 0))
    for back in range(3, 7):
        if at - back >= 0:
            canvas.wash(*way[at - back], STREAK, 0.22 * (1 - back / 7))
    for back in (1, 2):
        if at - back >= 0:
            canvas.put(*way[at - back], stroke(step_x, step_y), WOOD)
    canvas.put(*way[at], ARROW_HEADS[facing], WHITE)


def _warning(canvas: Canvas, now: float, cells: tuple, actions: int, attacker_place: tuple[int, int]) -> None:
    """Draw the ground under a heavy blow that is on its way, at this moment of real time."""
    if not cells:
        return
    hot = actions <= 1
    breath = 0.5 + 0.5 * math.sin(now * math.tau * (WARNING_HURRIES if hot else WARNING_BREATHES))
    aim_x, aim_y = cells[0]
    # A red light on the ground around it: also seen from the corner of the eye.
    reach = int(WARNING_LIGHT) + 1
    for x in range(aim_x - reach, aim_x + reach + 1):
        for y in range(aim_y - reach, aim_y + reach + 1):
            near = 1.0 - math.hypot(x - aim_x, y - aim_y) / WARNING_LIGHT
            if near > 0 and (x, y) not in cells:
                canvas.wash(x, y, DANGER, (0.1 + 0.1 * breath) * near)
    for x, y in cells:
        canvas.wash(x, y, DANGER_RIM, 0.58 + 0.24 * breath)
    # Whoever raised the blow glows with it: it is clear whose blow it is.
    canvas.tint(*attacker_place, DANGER_RIM, 0.25 + 0.45 * breath)
    # The number: on a cell of the blow where nobody stands, or else above the blow.
    place = next((cell for cell in cells if cell not in canvas.figures), None)
    if place is None:
        place = (aim_x, min(y for _, y in cells) - 1)
        while place in canvas.figures:
            place = (place[0], place[1] - 1)
    ground = _mix(DANGER, DANGER_HOT, breath) if hot else _mix(DANGER, (0.0, 0.0, 0.0), 0.35)
    canvas.mark(*place, str(actions), WHITE if hot else COUNT, ground)


def _slam(canvas: Canvas, seconds: float, cells: tuple) -> None:
    """Draw a heavy blow coming down, ``seconds`` after it landed: a flash, and dust that thins out."""
    for number, (x, y) in enumerate(cells):
        part = seconds / SLAM_SECONDS + 0.06 * number  # the cells do not all fade at the same moment
        if part >= 1:
            continue
        canvas.wash(x, y, _mix(DUST_BRIGHT, DUST, part), 0.95 * (1 - part) ** 0.8)
        if part < DUST_HANGS:
            thick = 1 - part / DUST_HANGS
            character = "▓" if thick > 0.66 else ("▒" if thick > 0.33 else "░")
            canvas.put(x, y, character, _mix(DUST_BRIGHT, DUST, 0.3 + part))


class _RisingNumber:
    """The number of a blow, rising above the place where the blow landed.

    It climbs straight up, a cell at a time. Where a figure stands in its
    way when it starts, or the ground warns of a heavy blow, it climbs one
    column to the east or the west of that. It keeps to that column, and
    it hides nobody: whoever steps into its way afterwards, it passes behind.
    """

    def __init__(self, text: str, colour: Colour, place: tuple[int, int]) -> None:
        self.text, self.colour, self.place = text, colour, place
        self._first: int | None = None  # the column of its first digit, once it has started

    def __call__(self, canvas: Canvas, seconds: float) -> None:
        """Draw the number, ``seconds`` after it started to rise."""
        step = int(seconds / NUMBER_STEP_SECONDS)
        if not 0 <= step < NUMBER_RISES:
            return
        x, y = self.place
        if self._first is None:
            self._first = x - (len(self.text) - 1) // 2 + self._free_way(canvas)
        colour = self.colour
        if step == NUMBER_RISES - 1:
            colour = tuple(part * NUMBER_FADES_TO for part in colour)
        canvas.write(self._first, y - 1 - step, self.text, colour)

    def _free_way(self, canvas: Canvas) -> int:
        """How many columns aside the number rises: 0 where nobody stands above the place."""
        x, y = self.place
        first = x - (len(self.text) - 1) // 2
        for shift in (0, 1, -1):
            columns = range(first + shift, first + shift + len(self.text))
            way = {(column, y - 1 - up) for column in columns for up in range(NUMBER_RISES)}
            if not way & (canvas.figures | canvas.warned):
                return shift
        return 0


def _death(canvas: Canvas, seconds: float, kind: object, place: tuple[int, int], towards: tuple[int, int]) -> None:
    """Draw the death of a monster of this kind, ``seconds`` after the blow that killed it."""
    x, y = place
    if seconds < DEATH_FLASH:
        canvas.put(x, y, kind.letter, WHITE, over=True)
        return
    if seconds < FALLS_AFTER:
        canvas.put(x, y, kind.letter, blood(0.2), over=True)
    for side, reach, character in PIECES:
        step = int((seconds - DEATH_FLASH) / PIECE_STEP_SECONDS) + 1
        if step < reach:  # still flying; where it lands it lies as a stain
            canvas.put(*_piece_at(place, towards, side, step), character, PIECE_FLYING)
    rise = (seconds - BREATH_AFTER) / BREATH_STEP_SECONDS
    if 0 <= rise < 3:
        canvas.put(x, y - 1 - int(rise), "°˚˙"[int(rise)], BREATH)
