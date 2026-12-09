"""One game in progress: the world, where the player is and what time it is."""

from dataclasses import dataclass, field

from pyreheart.game.clock import MINUTES_PER_HOUR, Clock
from pyreheart.game.events import DayBroke, EventBus, LandscapeChanged, NightFell
from pyreheart.game.sun import Daylight, daylight_now
from pyreheart.game.travel import (
    minutes_to_cross,
    starting_region,
    step_blocked_because,
)
from pyreheart.worldgen import World, generate_world
from pyreheart.worldgen.biomes import BIOME_NAMES, Biome

MESSAGES_KEPT = 50  # older messages are forgotten
SUN_RISES = "The sun rises."
NIGHT_FALLS = "Night falls."


@dataclass(frozen=True)
class Step:
    """What happened when the player tried to do something."""

    moved: bool  # did the player end up in another region?
    minutes: int  # how much time passed
    message: str | None  # what the player is told, if anything


@dataclass
class Game:
    """The whole state of one game. The rules change it, the screens show it."""

    world: World
    player_x: int
    player_y: int
    clock: Clock = field(default_factory=Clock)
    turn: int = 0  # how many turns the player has taken
    messages: list[str] = field(default_factory=list)  # the newest message is last
    # What happens in the game is published here, for sound and others (see events.py).
    events: EventBus = field(default_factory=EventBus)

    @classmethod
    def new(cls, seed: int) -> "Game":
        """Start a new game in the world of this seed."""
        world = generate_world(seed)
        x, y = starting_region(world)
        game = cls(world, x, y)
        game._tell(f"Your journey begins in the {_biome_name(world, x, y)}.")
        return game

    def step(self, step_x: int, step_y: int) -> Step:
        """Try to walk one region. A step that succeeds is one turn.

        ``step_x`` and ``step_y`` are -1, 0 or 1: one region west or east,
        north or south. Walking into water or into mountains without a pass
        does nothing and costs no time.
        """
        x, y = self.player_x + step_x, self.player_y + step_y
        reason = step_blocked_because(self.world, self.player_x, self.player_y, step_x, step_y)
        if reason is not None:
            self._tell(reason)
            return Step(moved=False, minutes=0, message=reason)

        diagonal = step_x != 0 and step_y != 0
        minutes = minutes_to_cross(self.world, x, y, diagonal)
        before = _landscape(self.world, self.player_x, self.player_y)
        sun_was_up = self.sun_is_up
        self.player_x, self.player_y = x, y
        self._pass_turn(minutes)
        message = None
        if _landscape(self.world, x, y) != before:
            # Only a change of landscape is worth a message.
            message = _entering(self.world, x, y)
            self._tell(message)
            biome, mountain_pass = _landscape(self.world, x, y)
            self.events.publish(LandscapeChanged(Biome(biome), mountain_pass))
        self._notice_the_sun(sun_was_up)
        return Step(moved=True, minutes=minutes, message=message)

    def wait(self) -> Step:
        """Stay where you are for an hour. Waiting is one turn too."""
        sun_was_up = self.sun_is_up
        self._pass_turn(MINUTES_PER_HOUR)
        self._notice_the_sun(sun_was_up)
        return Step(moved=False, minutes=MINUTES_PER_HOUR, message=None)

    @property
    def daylight(self) -> Daylight:
        """Sunrise and sunset where the player stands, on this day."""
        return daylight_now(self.world, self.player_x, self.player_y, self.clock)

    @property
    def sun_is_up(self) -> bool:
        """True when it is day where the player stands."""
        return self.daylight.sun_is_up(self.clock.hours)

    @property
    def part_of_day(self) -> str:
        """Dawn, day, dusk or night where the player stands (see sun.py)."""
        return self.daylight.part_of_day(self.clock.hours)

    def tell(self, message: str) -> None:
        """Show the player a message that does not come from the rules of the game."""
        self._tell(message)

    def _pass_turn(self, minutes: int) -> None:
        self.clock.advance(minutes)
        self.turn += 1

    def _notice_the_sun(self, sun_was_up: bool) -> None:
        """Tell the player, and whoever listens, when day turned into night or back.

        Only the moment before and the moment after a turn are compared. A
        long step in the far north can pass a whole short winter day; then
        it was night before and night after, and nothing is said.
        """
        if self.sun_is_up == sun_was_up:
            return
        self._tell(NIGHT_FALLS if sun_was_up else SUN_RISES)
        self.events.publish(NightFell() if sun_was_up else DayBroke())

    def _tell(self, message: str) -> None:
        if self.messages and self.messages[-1] == message:
            return  # do not say the same thing twice in a row
        self.messages.append(message)
        del self.messages[:-MESSAGES_KEPT]


def _landscape(world: World, x: int, y: int) -> tuple[int, bool]:
    """What kind of land a region is: its biome, and whether it is a pass."""
    return int(world.biome[x, y]), bool(world.mountain_pass[x, y])


def _biome_name(world: World, x: int, y: int) -> str:
    """The name of the biome of a region, in small letters."""
    return BIOME_NAMES[Biome(int(world.biome[x, y]))].lower()


def _entering(world: World, x: int, y: int) -> str:
    """The message for walking into another kind of landscape."""
    if world.mountain_pass[x, y]:
        return "You climb into a mountain pass."
    if world.biome[x, y] == Biome.FROZEN_LAKE:
        return "You step onto the frozen lake."
    return f"You enter the {_biome_name(world, x, y)}."
