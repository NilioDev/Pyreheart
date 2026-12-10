"""One game in progress: the world, where the player is and what time it is."""

from dataclasses import dataclass, field

import numpy as np

from pyreheart.game.clock import MINUTES_PER_HOUR, Clock
from pyreheart.game.events import DayBroke, EventBus, LandscapeChanged, NightFell, WeatherChanged
from pyreheart.game.seasons import world_in_season
from pyreheart.game.sun import Daylight, daylight_now, sunlight, warmth_of_year
from pyreheart.game.travel import (
    can_enter,
    minutes_to_cross,
    nearest_open_region,
    starting_region,
    step_blocked_because,
)
from pyreheart.game.weather import (
    Weather,
    describe_weather,
    new_weather_number,
    weather_now,
    weather_strengths,
)
from pyreheart.game.wetness import wetness_at
from pyreheart.local import LocalMap, can_be_entered, generate_forest
from pyreheart.local.local_map import Ground
from pyreheart.local.sight import field_of_view, sight_radius
from pyreheart.worldgen import World, generate_world
from pyreheart.worldgen.biomes import BIOME_NAMES, Biome

MESSAGES_KEPT = 50  # older messages are forgotten
SUN_RISES = "The sun rises."
NIGHT_FALLS = "Night falls."
ICE_BREAKS = "The ice breaks! You swim ashore."
# A step on a local map is a few metres and takes a few seconds. How fast
# time should go there is still open; this is a first guess, to be felt in
# play. The energy system of the combat trial decides it for real.
LOCAL_STEP_SECONDS = 10
WETNESS_EVERY_MINUTES = 10  # how often the wetness of the ground is worked out again
SECONDS_PER_MINUTE = 60
ENTER_KEY_HINT = "Enter: go into the forest."
BLOCKED_BY = {
    Ground.LOG: "A fallen tree lies in the way.",
    Ground.WALL: "A wall blocks the way.",
    Ground.PILLAR: "A pillar blocks the way.",
}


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
    # The number that the weather of this game follows from (see weather.py).
    # Every new game picks its own at random, so the same world never has the
    # same weather twice. It belongs to the game, like the clock: a saved
    # game keeps its weather.
    weather_number: int = field(default_factory=new_weather_number)
    # The world of today and the day of the year it belongs to (see ``world_now``).
    _world_now: World | None = field(default=None, init=False, repr=False, compare=False)
    _world_now_day: int = field(default=0, init=False, repr=False, compare=False)
    # The weather where the player stands, and the moment and place it belongs to.
    _weather_here: Weather | None = field(default=None, init=False, repr=False, compare=False)
    _weather_here_of: tuple | None = field(default=None, init=False, repr=False, compare=False)
    # How wet the ground is where the player is, and the moment and place it belongs to.
    _wetness_here: float = field(default=0.0, init=False, repr=False, compare=False)
    _wetness_here_of: tuple | None = field(default=None, init=False, repr=False, compare=False)
    # The local map the player walks on, or None while on the world map.
    # A local map is one region of the world up close (see local/).
    local: LocalMap | None = field(default=None, repr=False, compare=False)
    local_x: int = 0  # where the player stands on the local map
    local_y: int = 0
    # The cells of the local map the player sees right now (see local/sight.py).
    local_visible: np.ndarray | None = field(default=None, repr=False, compare=False)
    # Seconds that passed on a local map but do not make a whole minute yet.
    _seconds: int = field(default=0, repr=False, compare=False)

    @classmethod
    def new(cls, seed: int, weather_number: int | None = None) -> "Game":
        """Start a new game in the world of this seed.

        The weather number is picked at random. Giving one is for tests and
        pictures, which want the same weather every time.
        """
        world = generate_world(seed)
        x, y = starting_region(world)
        game = cls(world, x, y)
        if weather_number is not None:
            game.weather_number = weather_number
        game._tell(f"Your journey begins in the {_biome_name(world, x, y)}.")
        return game

    def step(self, step_x: int, step_y: int) -> Step:
        """Try to walk one region. A step that succeeds is one turn.

        ``step_x`` and ``step_y`` are -1, 0 or 1: one region west or east,
        north or south. Walking into water or into mountains without a pass
        does nothing and costs no time. The water counts as it is today:
        a frozen lake can be walked, an open lake cannot.
        """
        if self.local is not None:
            return self._step_on_local_map(step_x, step_y)
        world = self.world_now
        x, y = self.player_x + step_x, self.player_y + step_y
        reason = step_blocked_because(world, self.player_x, self.player_y, step_x, step_y)
        if reason is not None:
            self._tell(reason)
            return Step(moved=False, minutes=0, message=reason)

        diagonal = step_x != 0 and step_y != 0
        minutes = minutes_to_cross(world, x, y, diagonal)
        before = _landscape(world, self.player_x, self.player_y)
        sun_was_up = self.sun_is_up
        weather_was = self.weather_strengths
        self.player_x, self.player_y = x, y
        self._pass_turn(minutes)
        message = self._notice_the_land(before)
        self._notice_the_sun(sun_was_up)
        self._notice_the_weather(weather_was)
        return Step(moved=True, minutes=minutes, message=message)

    def wait(self) -> Step:
        """Stay where you are for a turn.

        On the world map that is an hour; on a local map it is as long as a step.
        """
        if self.local is not None:
            sun_was_up, weather_was = self.sun_is_up, self.weather_strengths
            self._pass_local_turn(LOCAL_STEP_SECONDS)
            self._look_around()
            self._notice_the_sun(sun_was_up)
            self._notice_the_weather(weather_was)
            return Step(moved=False, minutes=0, message=None)
        before = _landscape(self.world_now, self.player_x, self.player_y)
        sun_was_up = self.sun_is_up
        weather_was = self.weather_strengths
        self._pass_turn(MINUTES_PER_HOUR)
        message = self._notice_the_land(before)
        self._notice_the_sun(sun_was_up)
        self._notice_the_weather(weather_was)
        return Step(moved=False, minutes=MINUTES_PER_HOUR, message=message)

    @property
    def on_local_map(self) -> bool:
        """True while the player walks on a local map, not on the world map."""
        return self.local is not None

    def enter_region(self) -> str:
        """Go from the world map into the region the player stands in.

        For the combat trial only forests have a local map. The player
        arrives in the clearing closest to the middle of the region.
        """
        if self.local is not None:
            message = "You are already in the forest."
        elif not can_be_entered(self.world, self.player_x, self.player_y):
            name = _biome_name(self.world_now, self.player_x, self.player_y)
            message = f"No way into the {name} yet. Find a forest."
        else:
            self.local = generate_forest(self.world, self.player_x, self.player_y)
            self.local_x, self.local_y = self.local.arrival
            self._look_around()
            message = f"You walk into the {_biome_name(self.world, self.player_x, self.player_y)}."
        self._tell(message)
        return message

    def leave_region(self) -> str:
        """Go back from the local map to the world map, in the same region."""
        self.local = None
        self.local_visible = None
        message = "You leave the forest."
        self._tell(message)
        return message

    def _step_on_local_map(self, step_x: int, step_y: int) -> Step:
        """Walk one cell on the local map. Walking off its edge leaves the region.

        Tree trunks, fallen trees, walls and pillars stop the player, and
        cost no time. Under the crown of a tree the player walks on.
        """
        local = self.local
        x, y = self.local_x + step_x, self.local_y + step_y
        if not local.inside(x, y):
            message = self.leave_region()
            return Step(moved=True, minutes=0, message=message)
        if not local.can_stand(x, y):
            tree = local.tree_at(x, y)
            if tree is not None:
                article = "An" if tree.name[0] in "AEIOU" else "A"
                message = f"{article} {tree.name.lower()} stands in the way."
            else:
                message = BLOCKED_BY.get(local.ground_at(x, y), "Something is in the way.")
            self._tell(message)
            return Step(moved=False, minutes=0, message=message)
        sun_was_up, weather_was = self.sun_is_up, self.weather_strengths
        self.local_x, self.local_y = x, y
        minutes = self._pass_local_turn(LOCAL_STEP_SECONDS)
        self._look_around()
        self._notice_the_sun(sun_was_up)
        self._notice_the_weather(weather_was)
        return Step(moved=True, minutes=minutes, message=None)

    @property
    def daylight_here(self) -> float:
        """How light it is where the player is: 1.0 in full day, 0.0 in full night."""
        world = self.world
        latitude = world.latitude[self.player_x, self.player_y]
        eastness = (self.player_x + 0.5) / world.width
        warmth = warmth_of_year(self.clock.year_phase)
        daylight, _ = sunlight(self.clock.hours, latitude, eastness, warmth)
        return float(daylight)

    def _look_around(self) -> None:
        """Work out what the player sees on the local map, and remember it."""
        radius = sight_radius(self.daylight_here)
        self.local_visible = field_of_view(self.local, self.local_x, self.local_y, radius)
        self.local.explored |= self.local_visible

    def _pass_local_turn(self, seconds: int) -> int:
        """One turn on a local map: a few seconds pass. Returns the whole minutes that passed.

        The clock counts whole minutes, so the seconds are saved up until
        they make a minute.
        """
        self._seconds += seconds
        minutes, self._seconds = divmod(self._seconds, SECONDS_PER_MINUTE)
        self._pass_turn(minutes)
        return minutes

    @property
    def world_now(self) -> World:
        """The world as it is today: the same land, with the water of this season.

        ``world`` is the world as it was generated, on an average day. Here
        the lakes and rivers are frozen or open and the pack ice has grown
        or shrunk, as the time of year has it (see ``world_in_season``).
        Working that out takes a moment, so the answer is kept for the day.
        """
        day = self.clock.day_of_year
        if self._world_now is None or self._world_now_day != day:
            self._world_now = world_in_season(self.world, self.clock.year_phase_today)
            self._world_now_day = day
        return self._world_now

    @property
    def weather_here(self) -> Weather:
        """The weather of this moment in the region where the player stands.

        It is a ``Weather`` of one region: ask for ``weather_here.rain[0, 0]``.
        Working it out takes a moment, so the answer is kept until the clock
        or the player moves.
        """
        moment = (self.clock.minutes, self.player_x, self.player_y, self.weather_number)
        if self._weather_here_of != moment:
            self._weather_here = weather_now(
                self.world_now, self.weather_number, self.clock,
                first_column=self.player_x, first_row=self.player_y, width=1, height=1,
            )  # fmt: skip
            self._weather_here_of = moment
        return self._weather_here

    @property
    def wetness_here(self) -> float:
        """How wet the ground is where the player is: 0.0 dry to 1.0 soaked (see wetness.py).

        Working it out looks back over the weather of a day, so the answer
        is kept for WETNESS_EVERY_MINUTES.
        """
        minutes = self.clock.minutes // WETNESS_EVERY_MINUTES * WETNESS_EVERY_MINUTES
        moment = (minutes, self.player_x, self.player_y, self.weather_number)
        if self._wetness_here_of != moment:
            self._wetness_here = wetness_at(
                self.world_now, self.weather_number, Clock(minutes), self.player_x, self.player_y
            )
            self._wetness_here_of = moment
        return self._wetness_here

    @property
    def weather_in_words(self) -> str:
        """The weather where the player stands in a word or two, such as "Light rain"."""
        return describe_weather(self.weather_here)

    @property
    def weather_strengths(self) -> dict[str, float]:
        """How strong every kind of weather is where the player stands, from 0.0 to 1.0.

        The kinds are those of ``WEATHER_KINDS`` in events.py (see
        ``weather_strengths`` in weather.py).
        """
        return weather_strengths(self.weather_here)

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

    def _notice_the_land(self, before: tuple[int, bool]) -> str | None:
        """Tell the player, and whoever listens, about the land after a turn.

        ``before`` is the landscape the player stood in before the turn.
        Returns the message about entering another landscape, if there is one.

        A new day can thaw the lake the player stands on. Nobody can stay
        on open water, so the player then swims to the nearest shore.
        """
        world = self.world_now
        if not can_enter(world, self.player_x, self.player_y):
            self.player_x, self.player_y = nearest_open_region(world, self.player_x, self.player_y)
            self._tell(ICE_BREAKS)
        x, y = self.player_x, self.player_y
        if _landscape(world, x, y) == before:
            return None  # only a change of landscape is worth a message
        message = _entering(world, x, y)
        self._tell(message)
        biome, mountain_pass = _landscape(world, x, y)
        self.events.publish(LandscapeChanged(Biome(biome), mountain_pass))
        return message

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

    def _notice_the_weather(self, weather_was: dict[str, float]) -> None:
        """Tell whoever listens which kinds of weather changed during a turn.

        ``weather_was`` is the weather around the player before the turn.
        Every kind that is stronger or weaker now, has started or has
        stopped, is one ``WeatherChanged``. The player is not sent a
        message: the weather is on the map and in the journey panel.
        """
        for kind, strength in self.weather_strengths.items():
            if strength != weather_was[kind]:
                self.events.publish(WeatherChanged(kind, strength))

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
