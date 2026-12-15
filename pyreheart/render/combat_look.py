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
- **A ball of fire.** A bright point flies to its target, with light of
  its own and hot air behind it. Where it lands it bursts: a front of
  strokes, a boiling cloud, embers. The ground burns on: flames flicker
  on every cell and light the dark around them. Whoever is alight
  flickers in the colours of fire, with a flame over their head. A
  monster that dies by fire burns bright and falls to ash. Where the fire
  was, the ground stays black.
- **A sweep.** The blade goes once round the player, cell after cell,
  and leaves a streak of steel that fades. Everyone it passes is hit at
  the moment it passes them. Whoever bleeds pulses red like a heartbeat
  and leaves drops of blood where they go. A monster that bleeds to death
  sinks down in a pool of its own blood.

- **A chant.** The eight cells around whoever chants fill one after the
  other, with the clock, like a clock: when the ring is round the spell
  works. Points of light are drawn in from all sides, and one cell of the
  ring shows how many actions the player has left to break it. A chant
  that is broken flies apart and leaves its caster grey for a moment.
- **A spell that works.** Eight points close in on whoever comes under
  it. After that it is quiet. Whoever is hasted stands on ground that
  breathes, and leaves their shape behind where they were. Whoever is
  slowed loses the colour of their letter in a slow pulse, and leaves cold
  footprints. In its last two beats a spell stutters, and it leaves with
  a small puff.

Blood and pieces stay where they land for as long as the player is on the
local map. They are *stains*: marks on the ground, lit like the ground.

Every part of an effect is worked out from the seconds since it began, so
the same moment always looks the same. Nothing moves off the grid: only
characters and colours change.
"""

import math
from collections.abc import Callable, Sequence
from dataclasses import dataclass

import numpy as np
import tcod.console

from pyreheart.game.creatures import AROUND
from pyreheart.game.events import (
    ArrivedOnLocalMap,
    Bled,
    BlowLanded,
    Burned,
    ChantBroken,
    EventBus,
    FireballBurst,
    GasFlared,
    HeavyBlowLanded,
    PotionDrunk,
    SpellWoreOff,
    SpellWorked,
    SweepMade,
)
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
NUMBER_HEALED: Colour = (160.0, 244.0, 140.0)
# The colours of blood, from the bright core of a hit (0.0) to nearly black (1.0).
_BLOOD = ((0.0, (255, 150, 130)), (0.25, (226, 40, 40)), (0.5, (160, 16, 26)), (0.75, (92, 8, 18)), (1.0, (36, 4, 10)))

# The colours of fire, from its white core (0.0) to what is left when it dies out (1.0).
_FIRE = ((0.0, (255, 250, 224)), (0.25, (255, 212, 104)), (0.5, (250, 138, 44)), (0.75, (196, 58, 30)), (1.0, (58, 26, 24)))
# The colours of the two spells, each from its bright core (0.0) to the dark it dies out in (1.0):
# a spell that hastens has the colours of a storm, one that slows those of frost.
_STORM = ((0.0, (255, 255, 255)), (0.25, (226, 232, 255)), (0.5, (168, 160, 255)), (0.75, (96, 84, 210)), (1.0, (34, 28, 84)))
_FROST = ((0.0, (246, 253, 255)), (0.25, (176, 232, 255)), (0.5, (104, 172, 238)), (0.75, (52, 96, 170)), (1.0, (20, 34, 66)))
# The colours of healing: the green of new leaves, from its bright core to the dark it dies out in.
_BALM = ((0.0, (240, 255, 228)), (0.3, (168, 240, 140)), (0.6, (84, 190, 96)), (1.0, (22, 70, 40)))
NUMB: Colour = (96.0, 128.0, 170.0)  # the dull blue the letter of whoever is slowed fades to
SPENT: Colour = (150.0, 150.0, 150.0)  # a chant that is broken, or finds nobody
SOOT: Colour = (16.0, 13.0, 12.0)  # ground that was burnt
ASH: Colour = (124.0, 116.0, 110.0)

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
# A ball of fire.
FIREBALL_SPEED = 30.0  # cells a second
TRAIL_SECONDS = 0.34  # how long the air behind it stays hot
BALL_LIGHT = (5.0, 0.8)  # the light it carries: how many cells far, and how strong (1.0 is as light as day)
BLAST_FRONT = 0.07  # for this long the front of the blast shows as strokes pointing outward
BLAST_BOILS = 0.5  # ... and for this long the cloud boils
BLAST_SECONDS = 1.5
GAS_AFTER = 0.25  # swamp gas flares up this many seconds after the fire that lit it
BLAST_LIGHT = (9.0, 1.0)
# The ground that burns.
FIRE_GROWS = 0.3  # a fire spreads from its middle in this many seconds
FIRE_DIES = 0.6  # ... and when its time is up it dies down this long
FIRE_LIGHT = (7.5, 0.85)
SOOT_AFTER = 0.5  # the ground under a fire starts to blacken
SOOT_SECONDS = 0.8
# Whoever is alight.
BURNING_LIGHT = (3.5, 0.55)
# A campfire: it burns for as long as anyone looks, a little calmer than ground that was set on fire.
CAMPFIRE_LIGHT = (8.0, 0.8)
# A healing potion.
POTION_SECONDS = 0.9  # how long whoever drank it glows
POTION_SPREADS = 0.3  # for this long the glow also lies on the ground around them
MOTE_RISES = 3  # how many cells a mote of the potion climbs
BURNS_AFTER_BLAST = 0.3  # what the fire takes while the ball still flies shows this long after it landed
# A death by fire, in seconds after the fire took the last life.
BURNS_UP = 0.9  # for this long the monster burns bright
ASH_FALLS = 1.3  # until here it is a cloud of ash; then the heap lies there
EMBER_UNTIL = 3.5  # an ember keeps rising from the heap
BURNT_SECONDS = 3.5
SWEEP_STEP = 0.035  # the blade of a sweep passes a cell in this many seconds
SWEEP_TRAIL = 0.3  # the streak of steel it leaves on a cell fades in this long
SWEEP_SECONDS = SWEEP_STEP * len(AROUND) + SWEEP_TRAIL
HEARTBEAT = 1.1  # whoever bleeds pulses twice in this many seconds, like a heart
SINKS_AFTER = 0.45  # a monster that bleeds to death is red until here; then it lies there
BLED_OUT_SECONDS = 2.0
# A chant.
MOTES_REACH = 4  # the points of light that are drawn in start this many cells from the caster
CHANT_BREAKS = 0.8  # a broken chant: its pieces fly off, and its caster is grey for this long
PIECE_OF_CHANT_STEP = 0.07  # a piece of a broken ring flies a cell in this time
CHANT_GOES_OFF = 0.35  # the ring flashes this long when the chant is done
# A spell that works.
CLOSES_IN = 0.8  # eight points close in on whoever comes under it, then their ground flashes
HASTE_BREATHES = (0.9, 0.4)  # the ground under whoever is hasted: seconds a breath, and how strong
SLOW_PULSES = (1.6, 0.8)  # the letter of whoever is slowed: seconds a pulse, and how strong
SPELL_STUTTERS = 2.0  # with this many beats left or fewer, a spell stutters
STUTTER = 0.15  # ... on and off, this many seconds each
ECHO_SECONDS = 0.36  # the shape whoever is hasted leaves behind fades in this long
FOOTPRINT_SECONDS = 1.6  # ... and the cold footprint of whoever is slowed in this long
PUFF_SECONDS = 0.3  # a spell that wears off leaves with a small puff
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


def fire(depth: float) -> Colour:
    """A colour of fire: 0.0 is its white core, 1.0 the dark red it dies out in."""
    return _ramp(_FIRE, depth)


def storm(depth: float) -> Colour:
    """A colour of a storm, the colours of haste: 0.0 is its white core, 1.0 its darkest blue."""
    return _ramp(_STORM, depth)


def frost(depth: float) -> Colour:
    """A colour of frost, the colours of slowness: 0.0 is its white core, 1.0 its darkest blue."""
    return _ramp(_FROST, depth)


def balm(depth: float) -> Colour:
    """A colour of healing: 0.0 is its white core, 1.0 its darkest green."""
    return _ramp(_BALM, depth)


def spell_colours(spell_name: str) -> Callable[[float], Colour]:
    """The run of colours a spell is drawn in."""
    return storm if spell_name == "haste" else frost


def _ramp(stops: tuple, depth: float) -> Colour:
    depth = min(max(depth, 0.0), 1.0)
    for (low, first), (high, second) in zip(stops, stops[1:]):
        if depth <= high:
            return _mix(first, second, (depth - low) / (high - low))
    return tuple(float(part) for part in stops[-1][1])


def _chance(*numbers: int) -> float:
    """A number from 0.0 to 1.0 that is always the same for the same whole numbers."""
    mixed = 0x9E3779B9
    for number in numbers:
        mixed = ((mixed ^ (int(number) & 0xFFFFFFFF)) * 668265263) & 0xFFFFFFFF
        mixed = ((mixed ^ (mixed >> 13)) * 1274126177) & 0xFFFFFFFF
    return (mixed ^ (mixed >> 16)) / 0xFFFFFFFF


def flicker(seed: int, x: float, y: float, seconds: float) -> float:
    """A number from 0.0 to 1.0 that changes smoothly from place to place and from moment to moment."""
    corner_x, corner_y, corner_t = math.floor(x), math.floor(y), math.floor(seconds)
    part_x, part_y, part_t = ((part * part * (3 - 2 * part)) for part in (x - corner_x, y - corner_y, seconds - corner_t))
    total = 0.0
    for step_x, weight_x in ((0, 1 - part_x), (1, part_x)):
        for step_y, weight_y in ((0, 1 - part_y), (1, part_y)):
            for step_t, weight_t in ((0, 1 - part_t), (1, part_t)):
                corner = _chance(seed, corner_x + step_x, corner_y + step_y, corner_t + step_t)
                total += weight_x * weight_y * weight_t * corner
    return total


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


@dataclass
class _Flames:
    """The flames of a fire on the ground, as they are drawn."""

    cells: tuple[tuple[int, int], ...]
    born: float  # the moment of real time the flames came up
    out: float | None = None  # the moment the fire went out, once it has

    def live(self, now: float) -> float:
        """How high the flames stand: 0.0 before they come up and after they died down, 1.0 in between."""
        if now < self.born:
            return 0.0
        grown = min(1.0, (now - self.born) / FIRE_GROWS)
        return grown if self.out is None else grown * max(0.0, 1.0 - (now - self.out) / FIRE_DIES)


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
        # The cells that show a count: of a heavy blow, or of a chant. No other number rises right beside one.
        self.counts: set[tuple[int, int]] = set()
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
        # The moment the ball of fire that was thrown last lands, and the cells of its blast.
        self._ball_lands = 0.0
        self._ball_cells: frozenset[tuple[int, int]] = frozenset()
        # Whoever the blast of that ball struck, and where they stood: until it lands they are shown there.
        self._held: dict[object, tuple[int, int]] = {}
        # The flames of every fire on the ground, by the cell in the middle of it.
        self._flames: dict[tuple[int, int], _Flames] = {}
        # The lights of the effects that play: when each began, how long it lasts, and
        # what tells where it is, how far it shines and how strong it is after so many seconds.
        self._lights: list[tuple[float, float, Callable[[float], tuple[float, float, float, float]]]] = []
        # Where everyone who is under a spell stood when they were last drawn.
        self._was_at: dict[object, tuple[int, int]] = {}
        # For whoever was hit last: the moment of real time at which the hit is seen to land.
        # An arrow has to fly first, and the blade of a sweep has to come round.
        self._hit_shows_at: dict[object, float] = {}
        # The chants as they were last drawn, by the place of the caster.
        self._chants_shown: dict[tuple[int, int], tuple] = {}

    def listen_to(self, events: EventBus) -> None:
        """Subscribe to what happens in a fight."""
        events.subscribe(BlowLanded, self.blow_landed)
        events.subscribe(HeavyBlowLanded, self.heavy_blow_landed)
        events.subscribe(FireballBurst, self.fireball_burst)
        events.subscribe(GasFlared, self.gas_flared)
        events.subscribe(Burned, self.burned)
        events.subscribe(SweepMade, self.sweep_made)
        events.subscribe(Bled, self.bled)
        events.subscribe(ChantBroken, self.chant_broken)
        events.subscribe(SpellWorked, self.spell_worked)
        events.subscribe(SpellWoreOff, self.spell_wore_off)
        events.subscribe(PotionDrunk, self.potion_drunk)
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
        elif event.sweep:
            # The blade is on its way round: this blow lands when it passes whoever is hit.
            passes = SWEEP_STEP * AROUND.index(_towards(event.from_place, event.at_place))
            if event.killed:
                self._stands(event.target.kind, event.at_place, now, now + passes)
            now += passes
        self._hit_shows_at[event.target] = now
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

    def sweep_made(self, event: SweepMade) -> None:
        """Someone swung all the way round: the blade passes the eight cells around them."""
        now, centre = self._real_time(), event.from_place
        self._forget_what_is_over(now)
        self._playing.append((now, SWEEP_SECONDS, lambda canvas, seconds: _sweep(canvas, seconds, centre)))

    def bled(self, event: Bled) -> None:
        """Someone who bleeds lost life: a drop falls where they stand, and a monster may sink down dead."""
        now = self._real_time()
        self._forget_what_is_over(now)
        target, place, kind = event.target, event.at_place, event.target.kind
        x, y = place
        self._stain(Stain(x, y, "," if _chance(x, y, 7) < 0.5 else "'", blood(0.4), now))
        if self.numbers:
            colour = NUMBER_TAKEN if target.is_player else NUMBER_DEALT
            number = _RisingNumber(str(event.damage), colour, place)
            self._playing.append((self._number_starts(place, now), NUMBER_SECONDS, number))
        if target.is_player:
            self._hurt_at.append(now)
        if not event.killed:
            return
        self._playing.append((now, BLED_OUT_SECONDS, lambda canvas, seconds: _bled_out(canvas, seconds, kind, place)))
        self._falling.append((place, now + SINKS_AFTER))
        # The pool spreads from under the corpse to the cells beside it.
        for number, (off_x, off_y) in enumerate(((0, 0), (1, 0), (0, 1), (-1, 0))):
            since = now + POOL_SECONDS * number / 4
            self._stain(Stain(x + off_x, y + off_y, None, blood(0.68), since, POOL_STRENGTH, POOL_SECONDS / 3))

    def paint_bleeding(self, canvas: Canvas, bleeding: list[tuple[int, int]]) -> None:
        """Draw whoever bleeds, on these places, as bleeding. Call this after the figures are drawn."""
        now = self._real_time()
        for place in bleeding:
            _bleeding(canvas, now, place)

    def paint_chants(self, canvas: Canvas, chants: list[tuple[tuple[int, int], str, float, int]]) -> None:
        """Draw the chants that are going on. Call this after the figures are drawn.

        Each chant is where its caster stands, the name of the spell, how
        far the chant is (0.0 to 1.0), and how many actions the player
        has left before it is done.
        """
        now = self._real_time()
        self._chants_shown = {chant[0]: chant for chant in chants}
        for place, spell_name, part_done, actions in chants:
            _chant(canvas, now, place, spell_colours(spell_name), part_done, actions)

    def chant_broken(self, event: ChantBroken) -> None:
        """A chant was broken: what there was of its ring flies apart, and its caster turns grey for a moment.

        By the rules the chant is broken at once. It is seen to break when
        what broke it is seen to hit: an arrow has to arrive first. Until
        then the ring stands as it stood.
        """
        real_now = self._real_time()
        self._forget_what_is_over(real_now)
        caster, place, colours = event.caster, event.at_place, spell_colours(event.spell.name)
        now = max(real_now, self._hit_shows_at.get(caster, real_now))
        shown = self._chants_shown.get(place)
        if now > real_now and shown is not None:
            _, _, part_done, actions = shown
            self._playing.append(
                (real_now, now - real_now, lambda canvas, seconds: _chant(canvas, real_now + seconds, place, colours, part_done, actions))
            )
        lit = event.part_done * len(AROUND)
        self._playing.append(
            (now, CHANT_BREAKS, lambda canvas, seconds: _chant_breaks(canvas, seconds, caster, place, colours, lit))
        )

    def spell_worked(self, event: SpellWorked) -> None:
        """A chant was done: its ring flashes, and points of light close in on everyone the spell works on."""
        now = self._real_time()
        self._forget_what_is_over(now)
        place, colours = event.at_place, spell_colours(event.spell.name)
        found = bool(event.targets)
        self._playing.append(
            (now, CHANT_GOES_OFF, lambda canvas, seconds: _chant_goes_off(canvas, seconds, place, colours, found))
        )
        for target in event.targets:
            self._playing.append(
                (now, CLOSES_IN, lambda canvas, seconds, target=target: _closes_in(canvas, seconds, target, colours))
            )

    def spell_wore_off(self, event: SpellWoreOff) -> None:
        """A spell wore off: it leaves whoever was under it with a small puff."""
        now = self._real_time()
        self._forget_what_is_over(now)
        place, colour = event.at_place, spell_colours(event.spell.name)(0.35)
        self._playing.append((now, PUFF_SECONDS, lambda canvas, seconds: _puff(canvas, seconds, place, colour)))

    def potion_drunk(self, event: PotionDrunk) -> None:
        """Someone drank a healing potion: they glow green for a moment, and motes rise around them."""
        now = self._real_time()
        self._forget_what_is_over(now)
        drinker = event.drinker
        self._playing.append((now, POTION_SECONDS, lambda canvas, seconds: _potion(canvas, seconds, drinker.place)))
        if self.numbers:
            number = _RisingNumber(f"+{event.healed}", NUMBER_HEALED, event.at_place)
            self._playing.append((self._number_starts(event.at_place, now), NUMBER_SECONDS, number))

    def paint_spelled(self, canvas: Canvas, spelled: list[tuple[object, str, float]]) -> None:
        """Draw everyone who is under a spell. Call this after the figures are drawn.

        Each is the creature, the name of the spell, and how many beats
        the spell still works. Whoever moved since they were last drawn
        leaves something behind where they were: whoever is hasted their
        shape, whoever is slowed a cold footprint.
        """
        now = self._real_time()
        stands_at = {}
        for creature, spell_name, beats_left in spelled:
            place, kind = creature.place, creature.kind
            was = self._was_at.get(creature)
            if was is not None and was != place:
                if spell_name == "haste":
                    left = lambda canvas, seconds, was=was, kind=kind: _echo(canvas, seconds, was, kind)  # noqa: E731
                    self._playing.append((now, ECHO_SECONDS, left))
                else:
                    left = lambda canvas, seconds, was=was: _footprint(canvas, seconds, was)  # noqa: E731
                    self._playing.append((now, FOOTPRINT_SECONDS, left))
            stands_at[creature] = place
            # In its last beats a spell stutters: it is about to go.
            steady = 1.0 if beats_left > SPELL_STUTTERS or int(now / STUTTER) % 2 else 0.12
            if spell_name == "haste":
                seconds, strength = HASTE_BREATHES
                breath = 0.5 - 0.5 * math.cos(now * math.tau / seconds)
                canvas.wash(*place, storm(0.35), strength * (0.25 + 0.75 * breath) * steady)
            else:
                seconds, strength = SLOW_PULSES
                pulse = 0.5 - 0.5 * math.cos(now * math.tau / seconds)
                canvas.tint(*place, NUMB, strength * (0.4 + 0.6 * pulse) * steady)
        self._was_at = stands_at

    def heavy_blow_landed(self, event: HeavyBlowLanded) -> None:
        """A heavy blow came down: its cells burst into dust."""
        cells = event.cells
        self._playing.append((self._real_time(), SLAM_SECONDS, lambda canvas, seconds: _slam(canvas, seconds, cells)))

    def fireball_burst(self, event: FireballBurst) -> None:
        """A ball of fire was thrown: it flies, bursts where it lands, and the ground there burns on."""
        now = self._real_time()
        self._forget_what_is_over(now)
        start, centre, cells = event.from_place, event.at_place, event.cells
        way = cells_between(start, centre)
        flight = len(way) / FIREBALL_SPEED
        lands = now + flight
        self._playing.append(
            (now, flight + TRAIL_SECONDS, lambda canvas, seconds: _fireball(canvas, seconds, start, way))
        )
        self._lights.append(
            (now, flight, lambda seconds: (*way[min(int(seconds * FIREBALL_SPEED), len(way) - 1)], *BALL_LIGHT))
        )
        self._playing.append((lands, BLAST_SECONDS, lambda canvas, seconds: _blast(canvas, seconds, centre, cells)))
        reach, strength = BLAST_LIGHT
        self._lights.append(
            (lands, 0.7, lambda seconds: (*centre, reach, strength * envelope(seconds, 0.02, 0.07, 0.6)))
        )
        self._ball_lands, self._ball_cells, self._held = lands, frozenset(cells), {}
        if event.burning:
            self._flames[centre] = _Flames(event.burning, lands)
        for x, y in event.burning:
            # The ground under the fire turns black, and stays black.
            soot = 0.6 * (0.6 + 0.4 * _chance(1, x, y))
            self._stain(Stain(x, y, None, SOOT, lands + SOOT_AFTER, soot, SOOT_SECONDS))

    def gas_flared(self, event: GasFlared) -> None:
        """Swamp gas caught fire: a blast like that of a ball of fire, a moment after the fire that lit it."""
        now = self._real_time()
        self._forget_what_is_over(now)
        bursts = max(now, self._ball_lands) + GAS_AFTER
        centre, cells = event.vent, event.cells
        self._playing.append((bursts, BLAST_SECONDS, lambda canvas, seconds: _blast(canvas, seconds, centre, cells)))
        reach, strength = BLAST_LIGHT
        self._lights.append(
            (bursts, 0.9, lambda seconds: (*centre, reach + 1, strength * envelope(seconds, 0.02, 0.1, 0.8)))
        )
        if event.burning:
            self._flames[centre] = _Flames(event.burning, bursts)

    def burned(self, event: Burned) -> None:
        """Fire took life from someone: the blast of a ball of fire, or the flames they are in."""
        real_now = self._real_time()
        self._forget_what_is_over(real_now)
        target, place, kind = event.target, event.at_place, event.target.kind
        # The blast hits at the moment the ball lands, though by the rules it has hit already. And
        # what the fire takes while the ball is still in flight shows a moment after it has landed.
        in_flight = real_now < self._ball_lands
        now = real_now if not in_flight else self._ball_lands + (0.0 if event.blast else BURNS_AFTER_BLAST)
        stands_since = real_now
        if in_flight and event.blast and not target.is_player:
            # Until the ball lands whoever it strikes stands where they stood, whatever they did since.
            self._held[target] = place
            self._stands(kind, place, real_now, self._ball_lands)
        elif in_flight and target in self._held:
            stands_since = self._ball_lands
        self._hit_shows_at[target] = now
        if event.blast and not event.killed:
            self._playing.append(
                (now, BLOW_SECONDS, lambda canvas, seconds: _struck(canvas, target.place, seconds, fire))
            )
        if self.numbers:
            colour = NUMBER_TAKEN if target.is_player else NUMBER_DEALT
            number = _RisingNumber(str(event.damage), colour, place)
            self._playing.append((self._number_starts(place, now), NUMBER_SECONDS, number))
        if target.is_player:
            self._hurt_at.append(now)
        if not event.killed:
            return
        # Until the fire shows, the monster stands there as it did, though by the rules it is dead already.
        self._stands(kind, place, stands_since, now)
        self._playing.append(
            (now, BURNT_SECONDS, lambda canvas, seconds: _death_by_fire(canvas, seconds, kind, place))
        )
        self._lights.append((now, BURNS_UP, lambda seconds: (*place, 5.0, 0.8 * (1.0 - seconds / BURNS_UP))))
        self._falling.append((place, now + ASH_FALLS))
        # The heap of ash lies on blackened ground.
        x, y = place
        for off_x, off_y, soot in ((0, 0, 0.6), (-1, 0, 0.35), (1, 0, 0.35), (0, 1, 0.35)):
            self._stain(Stain(x + off_x, y + off_y, None, SOOT, now + BURNS_UP, soot))

    def _stands(self, kind: object, place: tuple[int, int], since: float, until: float) -> None:
        """Show a monster of this kind on a place for a while, whatever the rules say about it by now."""
        if until > since:
            self._playing.append(
                (since, until - since, lambda canvas, seconds: canvas.put(*place, kind.letter, kind.colour, over=True))
            )

    def held(self) -> dict[object, tuple[int, int]]:
        """The monsters a ball of fire is on its way to, and where each stood when it was thrown.

        By the rules the ball has burst already and they may have moved
        since. Until it is seen to land they are shown where they stood,
        and not where they are.
        """
        if self._real_time() >= self._ball_lands:
            self._held = {}
        return dict(self._held)

    def lights(
        self,
        fires: list[tuple[tuple[int, int], tuple]],
        alight: list[tuple[int, int]],
        campfires: Sequence[tuple[int, int]] = (),
    ) -> list[tuple[float, float, float, float]]:
        """Everything that gives light like a fire at this moment, for ``light_local``.

        ``fires`` are the fires that burn on the ground, each as the cell
        in its middle and its cells; ``alight`` are the places of the
        creatures in sight that show as alight (see ``held``);
        ``campfires`` are the places of the campfires of the map. Every
        light is where it is, how many cells far it shines, and how strong it is.
        """
        now = self._real_time()
        self._forget_what_is_over(now)
        self._keep_flames(fires, now)
        lights = [light(now - began) for began, lasts, light in self._lights if 0 <= now - began < lasts]
        reach, strength = FIRE_LIGHT
        for (x, y), flames in self._flames.items():
            live = flames.live(now)
            if live > 0:
                wavers = 0.82 + 0.3 * flicker(21, x, y, (now - flames.born) * 3.4)
                lights.append((x, y, reach, min(1.0, strength * wavers * live)))
        reach, strength = BURNING_LIGHT
        for x, y in alight:
            lights.append((x, y, reach, strength * (0.75 + 0.5 * flicker(201, x, y, now * 6))))
        reach, strength = CAMPFIRE_LIGHT
        for x, y in campfires:
            lights.append((x, y, reach, min(1.0, strength * (0.86 + 0.28 * flicker(21, x, y, now * 2.6)))))
        return lights

    def paint_fires(
        self,
        canvas: Canvas,
        fires: list[tuple[tuple[int, int], tuple]],
        alight: list[tuple[int, int]],
        campfires: Sequence[tuple[int, int]] = (),
    ) -> None:
        """Draw the flames on the ground that burns, on whoever is alight, and of the campfires.

        The arguments are those of ``lights``. Call this after the figures are drawn.
        """
        now = self._real_time()
        self._keep_flames(fires, now)
        for flames in self._flames.values():
            _fire_on_the_ground(canvas, now - flames.born, flames.cells, flames.live(now))
        for place in alight:
            _alight(canvas, now, place)
        for place in campfires:
            _campfire(canvas, now, place)

    def _keep_flames(self, fires: list[tuple[tuple[int, int], tuple]], now: float) -> None:
        """Bring the flames in line with the fires that burn: a fire that is gone dies down, and is forgotten."""
        burning = {centre for centre, _ in fires}
        for centre, cells in fires:
            if centre not in self._flames or self._flames[centre].out is not None:
                self._flames[centre] = _Flames(cells, now)  # a fire nobody saw being lit
        for centre, flames in list(self._flames.items()):
            if centre not in burning and flames.out is None and now >= flames.born:
                flames.out = now
            if flames.out is not None and now - flames.out >= FIRE_DIES:
                del self._flames[centre]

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
        spread twice. Another character takes the place of the old one,
        and so does a pool of another colour: soot over blood, blood over soot.
        """
        key = (stain.x, stain.y, stain.character is None)
        lying = self._stains.get(key)
        if lying is None or lying.character != stain.character or lying.colour != stain.colour:
            self._stains[key] = stain

    def _forget_what_is_over(self, now: float) -> None:
        self._playing = [effect for effect in self._playing if now - effect[0] < effect[1]]
        self._number_free_at = {place: moment for place, moment in self._number_free_at.items() if moment > now}
        self._falling = [(place, lies) for place, lies in self._falling if now < lies]
        self._hurt_at = [moment for moment in self._hurt_at if now - moment < GLOW_SECONDS]
        self._hit_shows_at = {who: moment for who, moment in self._hit_shows_at.items() if moment > now}
        self._lights = [light for light in self._lights if now - light[0] < light[1]]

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


def _struck(canvas: Canvas, place: tuple[int, int], seconds: float, colours: Callable[[float], Colour] = blood) -> None:
    """Whoever stands on the place was hit: a white flash, then red that fades. Hit by fire, the colours are those of fire."""
    if seconds < 0:
        return
    if seconds < FLASH_SECONDS:
        canvas.tint(*place, WHITE, 1.0)
        canvas.wash(*place, colours(0.3), 0.7)
    else:
        fading = envelope(seconds - FLASH_SECONDS, 0.0, 0.05, 0.35)
        canvas.tint(*place, colours(0.3), 0.85 * fading)
        canvas.wash(*place, colours(0.6), 0.45 * fading)


def _blow(canvas: Canvas, seconds: float, event: BlowLanded) -> None:
    """Draw a blow, ``seconds`` after it landed."""
    step_x, step_y = _towards(event.from_place, event.at_place)
    side_x, side_y = -step_y, step_x
    from_x, from_y = event.from_place
    if event.attacker.is_player and not event.shot and not event.sweep and seconds < SWING_SECONDS:
        # The arc of the sword: the cell left of the blow, the blow itself, the cell right of it.
        arc = ((step_x - side_x, step_y - side_y), (step_x, step_y), (step_x + side_x, step_y + side_y))
        part = int(seconds / (SWING_SECONDS / 3))
        off_x, off_y = arc[part]
        if part != 1:  # in the middle the sword is on the target: the flash shows it
            canvas.put(from_x + off_x, from_y + off_y, stroke(-off_y, off_x), STEEL)
    if not event.killed:
        # The flash follows whoever was hit, also when they have walked on since.
        _struck(canvas, event.target.place, seconds - STRUCK_AFTER)


def _sweep(canvas: Canvas, seconds: float, centre: tuple[int, int]) -> None:
    """Draw a sweep, ``seconds`` after it began: the blade goes once round ``centre`` and leaves a streak."""
    for number, (off_x, off_y) in enumerate(AROUND):
        age = seconds - number * SWEEP_STEP
        if age < 0:
            continue
        x, y = centre[0] + off_x, centre[1] + off_y
        if age < SWEEP_STEP * 1.6:
            canvas.put(x, y, stroke(-off_y, off_x), WHITE)  # the blade itself, across the way it looks
        if age < SWEEP_TRAIL:
            canvas.wash(x, y, STEEL, 0.72 * (1.0 - age / SWEEP_TRAIL) ** 1.4)


def _bleeding(canvas: Canvas, now: float, place: tuple[int, int]) -> None:
    """Draw whoever stands on the place as bleeding: they pulse red, twice in a row, like a heart beats.

    Between the beats only the figure stays a little red: its ground is left
    alone, so that bleeding is never taken for the mark of the monster aimed at.
    """
    phase = now % HEARTBEAT
    beat = max(envelope(phase, 0.03, 0.03, 0.2), envelope(phase - 0.28, 0.03, 0.03, 0.2))
    canvas.tint(*place, blood(0.25), 0.35 + 0.5 * beat)
    canvas.wash(*place, blood(0.6), 0.45 * beat)


def _bled_out(canvas: Canvas, seconds: float, kind: object, place: tuple[int, int]) -> None:
    """Draw the death of a monster that bled to death: it turns red and sinks down, and its last breath rises."""
    x, y = place
    if seconds < SINKS_AFTER:
        canvas.put(x, y, kind.letter, _mix(kind.colour, blood(0.3), min(1.0, seconds / (SINKS_AFTER * 0.6))), over=True)
    rise = (seconds - BREATH_AFTER) / BREATH_STEP_SECONDS
    if 0 <= rise < 3:
        canvas.put(x, y - 1 - int(rise), "°˚˙"[int(rise)], BREATH)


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


def _fireball(canvas: Canvas, seconds: float, start: tuple[int, int], way: list[tuple[int, int]]) -> None:
    """Draw a ball of fire in flight, ``seconds`` after it left ``start``, and the hot air it leaves behind."""
    tail = stroke(way[-1][0] - start[0], way[-1][1] - start[1])
    for number, (x, y) in enumerate(way[:-1]):
        age = seconds - (number + 1) / FIREBALL_SPEED  # how long ago the ball left this cell
        if not 0 <= age < TRAIL_SECONDS:
            continue
        heat = (1 - age / TRAIL_SECONDS) ** 1.6
        canvas.wash(x, y, fire(0.3 + 0.55 * (1 - heat)), 0.62 * heat)
        if age < 0.1:
            canvas.put(x, y, tail, fire(0.12 + 3 * age))
        if number % 3 == 1 and age > 0.08:
            # An ember peels off, drifts aside and dies.
            side = -1 if (number // 3) % 2 else 1
            far = 1 if age < 0.24 else 2
            canvas.put(x, y + side * far, "'" if age < 0.24 else "·", fire(0.3 + 1.4 * age))
    at = int(seconds * FIREBALL_SPEED)
    if at < len(way):
        canvas.wash(*way[at], fire(0.22), 0.95)
        canvas.put(*way[at], "●", fire(0.0))


def _blast(canvas: Canvas, seconds: float, centre: tuple[int, int], cells: tuple) -> None:
    """Draw a ball of fire bursting, ``seconds`` after it landed: a front, a boiling cloud, embers."""
    centre_x, centre_y = centre
    for x, y in cells:
        far = math.hypot(x - centre_x, y - centre_y)
        age = seconds - 0.05 * far  # the blast reaches the cells around the middle a moment later
        if age < 0:
            continue
        part = age / 1.3
        if part < 1:
            canvas.wash(x, y, fire(min(1.0, 0.9 * part + 0.15 * far)), 0.95 * (1 - part) ** 1.5)
            if (x, y) not in canvas.figures:
                canvas.tint(x, y, fire(min(1.0, 0.7 * part + 0.15 * far)), 0.95 * (1 - part) ** 1.5)
        if age < BLAST_FRONT and far > 0:
            canvas.put(x, y, stroke(x - centre_x, y - centre_y), fire(0.0))
        elif age < BLAST_BOILS:
            thick = (1 - age / BLAST_BOILS) * (1.15 - far / 2.2) + 0.25 * (flicker(5, x * 0.9, y * 0.9, seconds * 6) - 0.5)
            if thick > 0.3:
                character = "▓" if thick > 0.8 else ("▒" if thick > 0.55 else "░")
                canvas.put(x, y, character, fire(0.02 + 0.3 * age / BLAST_BOILS))
        if (x + 2 * y) % 3 == 0 and 0.45 < age < BLAST_SECONDS:
            # An ember rises from the cloud and cools.
            lift = 1 + int((age - 0.45) / 0.3)
            canvas.put(x, y - lift, "'" if age < 0.9 else "·", fire(0.25 + 0.5 * (age - 0.45)))


def _fire_on_the_ground(canvas: Canvas, seconds: float, cells: tuple, live: float) -> None:
    """Draw the flames on ground that burns, ``seconds`` after they came up. ``live`` is how high they stand."""
    if live <= 0:
        return
    burning = set(cells)
    for x, y in cells:
        heat = flicker(41, x * 0.7, y * 0.7 + seconds * 1.5, seconds * 1.4)
        canvas.wash(x, y, fire(0.78 - 0.5 * heat), (0.5 + 0.45 * heat) * live)
        if (x, y) not in canvas.figures:
            # What grows or lies there glows in the fire: a shade hotter than the flames around it.
            canvas.tint(x, y, fire(0.6 - 0.5 * heat), (0.5 + 0.45 * heat) * live)
        first, second = _chance(31, x, y), _chance(32, x, y)
        phase = (seconds * (0.9 + 0.5 * first) + second) % 1.0
        if heat > 0.42 and phase < 0.7 * live:
            # A flame leaps up and sinks back: every cell in its own time.
            character = "▲" if phase < 0.3 else ("^" if phase < 0.55 else "'")
            canvas.put(x, y, character, fire(0.05 + 0.5 * phase))
        if (x, y - 1) not in burning and (x + y) % 2 == 0:
            # Embers leave the top of the fire.
            rise = (seconds * 1.6 + first * 3) % 3.0
            if rise < 2.0 * live:
                canvas.put(x, y - 1 - int(rise), "'" if rise < 1 else "·", fire(0.3 + 0.25 * rise))


def _campfire(canvas: Canvas, now: float, place: tuple[int, int]) -> None:
    """Draw a campfire: flames that leap over its wood, and sparks that rise from it."""
    x, y = place
    heat = flicker(41, x * 0.7, y * 0.7 + now * 1.5, now * 1.4)
    canvas.wash(x, y, fire(0.8 - 0.4 * heat), 0.5 + 0.4 * heat)
    # The flame leaps and sinks back; it is never gone.
    phase = (now * 1.3 + _chance(32, x, y)) % 1.0
    canvas.put(x, y, "▲" if phase < 0.55 else "^", fire(0.08 + 0.34 * phase + 0.2 * (1.0 - heat)))
    # Two sparks, each in its own time, drift up and go out.
    for number, sideways in enumerate((0, 1)):
        rise = (now * (1.1 + 0.5 * number) + number * 1.7 + _chance(31, x, y) * 3) % 4.0
        if rise < 3.0:
            drift = sideways if rise >= 1.5 else 0
            canvas.put(x + drift, y - 1 - int(rise), "'" if rise < 1.2 else "·", fire(0.3 + 0.2 * rise))


def _potion(canvas: Canvas, seconds: float, place: tuple[int, int]) -> None:
    """Draw whoever drank a healing potion, ``seconds`` after they did.

    They glow in the green of new leaves and fade back to themselves. For
    a moment the glow lies on the ground around them too. Motes rise
    beside them, one after the other, and go out.
    """
    x, y = place
    part = min(max(seconds / POTION_SECONDS, 0.0), 1.0)
    canvas.wash(x, y, balm(0.55), 0.7 * (1.0 - part))
    canvas.tint(x, y, balm(0.15), 0.95 * (1.0 - part) ** 0.6)
    if seconds < POTION_SPREADS:
        around = 0.32 * (1.0 - seconds / POTION_SPREADS)
        for step_x, step_y in AROUND:
            canvas.wash(x + step_x, y + step_y, balm(0.6), around)
    # Three motes: beside them to the west, over their head, beside them to the east.
    for number, column in enumerate((-1, 0, 1)):
        began = number * 0.16
        rise = (seconds - began) / (POTION_SECONDS - 0.32) * MOTE_RISES
        if 0 <= rise < MOTE_RISES:
            row = y - int(rise) - (1 if column == 0 else 0)
            canvas.put(x + column, row, "+" if rise < 1 else ("'" if rise < 2 else "·"), balm(0.1 + 0.2 * rise))


def _alight(canvas: Canvas, now: float, place: tuple[int, int]) -> None:
    """Draw whoever stands on the place as alight: they flicker in the colours of fire, a flame over their head."""
    x, y = place
    wavers = flicker(201, x, y, now * 6)
    canvas.tint(x, y, _mix(fire(0.45), fire(0.12), wavers), 0.8)
    canvas.wash(x, y, fire(0.72), 0.4 + 0.3 * wavers)
    phase = (now * 2.4) % 1.0
    canvas.put(x, y - 1, "^" if phase < 0.5 else "'", fire(0.15 + 0.6 * phase))


def _death_by_fire(canvas: Canvas, seconds: float, kind: object, place: tuple[int, int]) -> None:
    """Draw the death of a monster by fire, ``seconds`` after the fire took its last life."""
    x, y = place
    if seconds < BURNS_UP:
        # It burns bright, and darker as it burns up.
        part = seconds / BURNS_UP
        wavers = flicker(301, x, y, seconds * 9)
        canvas.put(x, y, kind.letter, _mix(fire(0.15), fire(0.6), part * (0.6 + 0.4 * wavers)), over=True)
        canvas.wash(x, y, fire(0.55 + 0.3 * seconds), 0.8 * (1 - part))
        canvas.put(x, y - 1, "^" if (seconds * 6) % 1 < 0.5 else "'", fire(0.2 + 0.6 * seconds))
        return
    if seconds < ASH_FALLS:
        canvas.put(x, y, "░", ASH, over=True)
    if seconds < EMBER_UNTIL:
        # An ember keeps rising from the heap, greyer every time.
        rise = ((seconds - BURNS_UP) * 1.4) % 3
        cooled = min(1.0, (seconds - BURNS_UP) / (EMBER_UNTIL - BURNS_UP))
        canvas.put(x, y - 1 - int(rise), "'" if rise < 1.5 else "·", _mix(fire(0.5), ASH, cooled))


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
    canvas.counts.add(place)
    canvas.mark(*place, str(actions), WHITE if hot else COUNT, ground)


def _chant(
    canvas: Canvas,
    now: float,
    place: tuple[int, int],
    colours: Callable[[float], Colour],
    part_done: float,
    actions: int,
) -> None:
    """Draw a chant at this moment of real time: the ring around its caster, as full as the chant is far."""
    x, y = place
    lit = part_done * len(AROUND)
    pulse = 0.5 + 0.5 * math.sin(now * (5 + 6 * part_done))  # it beats faster as it fills
    for number, (step_x, step_y) in enumerate(AROUND):
        amount = min(max(lit - number, 0.0), 1.0)
        glow = _mix(colours(0.85), colours(0.4 + 0.12 * pulse), amount)
        canvas.wash(x + step_x, y + step_y, glow, 0.12 + 0.4 * amount)
        if amount >= 1:
            canvas.put(x + step_x, y + step_y, "∙", colours(0.0))
    for number, (step_x, step_y) in enumerate(AROUND):
        # Points of light are drawn in from eight sides, each in its own time.
        way = (now * 3.5 + number * 0.375) % 3.0
        far = MOTES_REACH - int(way)
        canvas.put(x + step_x * far, y + step_y * far, "·" if way < 2 else "∙", colours(0.55 - 0.15 * way))
    canvas.tint(x, y, colours(0.1), 0.25 + 0.45 * part_done * pulse)
    # The number: under the caster, so that it is never in the way of a number that rises above them.
    # Where someone stands there, it takes the next cell of the ring where nobody stands.
    ring = [(x + step_x, y + step_y) for step_x, step_y in AROUND[4:] + AROUND[:4]]
    spot = next((cell for cell in ring if cell not in canvas.figures), None)
    if spot is not None:
        hot = actions <= 1
        canvas.warned.add(spot)
        canvas.counts.add(spot)
        canvas.mark(*spot, str(actions), WHITE if hot else COUNT, colours(0.6 if hot else 0.8))


def _chant_breaks(
    canvas: Canvas,
    seconds: float,
    caster: object,
    place: tuple[int, int],
    colours: Callable[[float], Colour],
    lit: float,
) -> None:
    """Draw a chant that was broken ``seconds`` ago: the lit part of its ring flies off and goes out."""
    x, y = place
    step = 1 + int(seconds / PIECE_OF_CHANT_STEP)
    for number, (step_x, step_y) in enumerate(AROUND):
        if number < lit and step <= MOTES_REACH:
            colour = _mix(colours(0.3), SPENT, step / MOTES_REACH)
            canvas.put(x + step_x * step, y + step_y * step, "∙" if step < 3 else "·", colour)
    # Its caster stands there grey: for a moment it can do nothing.
    canvas.tint(*caster.place, SPENT, 0.7 * max(0.0, 1.0 - seconds / CHANT_BREAKS))


def _chant_goes_off(
    canvas: Canvas, seconds: float, place: tuple[int, int], colours: Callable[[float], Colour], found: bool
) -> None:
    """Draw the moment a chant is done: the whole ring flashes, and fades. Grey when the spell found nobody."""
    x, y = place
    fading = max(0.0, 1.0 - seconds / CHANT_GOES_OFF)
    for step_x, step_y in AROUND:
        canvas.wash(x + step_x, y + step_y, colours(0.2) if found else SPENT, 0.85 * fading**1.5)
        if seconds < CHANT_GOES_OFF / 2:
            canvas.put(x + step_x, y + step_y, "∙", colours(0.0) if found else SPENT)


def _closes_in(canvas: Canvas, seconds: float, target: object, colours: Callable[[float], Colour]) -> None:
    """Draw a spell coming over a creature: eight points close in on it, and its ground takes their colour."""
    x, y = target.place
    if seconds < 0.36:
        far = 3 - int(seconds / 0.12)
        for step_x, step_y in AROUND:
            canvas.put(x + step_x * far, y + step_y * far, "·" if far > 1 else "∙", colours(0.2))
    if 0.3 < seconds < CLOSES_IN:
        canvas.wash(x, y, colours(0.2), 0.85 * (1.0 - (seconds - 0.3) / (CLOSES_IN - 0.3)))


def _puff(canvas: Canvas, seconds: float, place: tuple[int, int], colour: Colour) -> None:
    """Draw a spell leaving: four points drift off and go out."""
    x, y = place
    far = 1 + int(seconds / (PUFF_SECONDS / 3))
    for step_x, step_y in AROUND[1::2]:
        canvas.put(x + step_x * far, y + step_y * far, "·", _mix(colour, (90.0, 90.0, 90.0), seconds / PUFF_SECONDS))


def _echo(canvas: Canvas, seconds: float, place: tuple[int, int], kind: object) -> None:
    """Draw the shape whoever is hasted left behind where they stood: it fades."""
    part = seconds / ECHO_SECONDS
    canvas.put(*place, kind.letter, _mix((200.0, 214.0, 255.0), (44.0, 50.0, 84.0), part))
    canvas.wash(*place, (150.0, 170.0, 220.0), 0.3 * (1.0 - part))


def _footprint(canvas: Canvas, seconds: float, place: tuple[int, int]) -> None:
    """Draw the cold footprint whoever is slowed left where they stood: it fades."""
    canvas.wash(*place, frost(0.3), 0.35 * max(0.0, 1.0 - seconds / FOOTPRINT_SECONDS))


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
    column to the east or the west of that. It never climbs right beside
    a count either: a 6 beside the 2 of a count would read as 26. It keeps
    to its column, and it hides nobody: whoever steps into its way
    afterwards, it passes behind.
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
        beside_a_count = {(count_x + side, count_y) for count_x, count_y in canvas.counts for side in (-1, 1)}
        for shift in (0, 1, -1):
            columns = range(first + shift, first + shift + len(self.text))
            way = {(column, y - 1 - up) for column in columns for up in range(NUMBER_RISES)}
            if not way & (canvas.figures | canvas.warned | beside_a_count):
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
