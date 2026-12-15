"""One game in progress: the world, where the player is and what time it is."""

from dataclasses import dataclass, field

import numpy as np
import tcod.path

from pyreheart.game.clock import MINUTES_PER_HOUR, Clock
from pyreheart.game.creatures import (
    AROUND,
    BLEED_TAKES,
    BURN_TAKES,
    BURNS_FOR,
    CHANT_BROKEN_TICKS,
    PLAYER,
    Chant,
    Corpse,
    Creature,
    Fire,
    Fireball,
    HeavyBlow,
    Mood,
    RaisedBlow,
    Shot,
    Speed,
    Spell,
    Sweep,
    WearsOff,
    cells_of_blast,
    cells_of_blow,
)
from pyreheart.game.encounters import monsters_of
from pyreheart.game.events import (
    ArrivedOnLocalMap,
    Bled,
    BlowLanded,
    Burned,
    ChantBegan,
    ChantBroken,
    CombatEnded,
    CombatStarted,
    DayBroke,
    EventBus,
    FireballBurst,
    GasFlared,
    HeavyBlowLanded,
    LandscapeChanged,
    NightFell,
    PotionDrunk,
    SpellWoreOff,
    SpellWorked,
    SweepMade,
    WeatherChanged,
)
from pyreheart.game.minds import NOTICE_TICKS, sees, take_turn
from pyreheart.game.seasons import season_weights, world_in_season
from pyreheart.game.sun import Daylight, daylight_now, sunlight, warmth_of_year
from pyreheart.game.timeline import TICKS_PER_BEAT, Rank, Timeline, actions_before
from pyreheart.game.tide import TIDE_MOVES, tide_level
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
from pyreheart.game.wildlife import HEARD_WITHIN, Moment, Wildlife, birds_fly_up, way_from, wildlife_of
from pyreheart.local import LocalMap, can_be_entered, generate_forest
from pyreheart.local.landscape import SWAMP_CHARACTERS, Character, landscape_of
from pyreheart.local.local_map import GROUND_RULES, WATER, Ground, walking_graph
from pyreheart.local.mangrove import at_tide
from pyreheart.local.sight import (
    DAY_SIGHT, FIRE_SEEN_FROM, FIRE_SHOWS_BELOW_DAYLIGHT, NOTICE_SIGHT, field_of_view, line_of_fire, sight_radius, weather_sight,
)
from pyreheart.worldgen import World, generate_world
from pyreheart.worldgen.biomes import BIOME_NAMES, Biome
from pyreheart.worldgen.noise import derive_seed

MESSAGES_KEPT = 200  # older messages are forgotten; the message log shows all that are kept
SUN_RISES = "The sun rises."
NIGHT_FALLS = "Night falls."
ICE_BREAKS = "The ice breaks! You swim ashore."
# Every message is one row of the messages panel: 34 characters at most, also
# with the longest name of a landscape, a tree or a monster in it.
YOUR_JOURNEY_BEGINS = "Your journey begins."
YOU_ENTER = "You enter the {biome}."
YOU_WALK_INTO = "You walk into the {biome}."
YOU_LEAVE = "You leave the {biome}."
NO_WAY_IN_YET = "No way in here yet. Find a wood."
# A step on a local map is a few metres and takes a few seconds: one beat
# of the timeline (see timeline.py). How many seconds of the clock a beat
# is, is still open; this is a first guess, to be felt in play.
LOCAL_STEP_SECONDS = 10
TICKS_PER_MINUTE = TICKS_PER_BEAT * 60 // LOCAL_STEP_SECONDS
# How many monsters ahead the forecast of who is next looks, at most.
FORECAST_AHEAD = 60
NO_WAY = np.iinfo(np.int32).max  # in ``steps_to_hero``: from here there is no way to the player
WETNESS_EVERY_MINUTES = 10  # how often the wetness of the ground is worked out again
ENTER_KEY_HINT = "Enter: go into the forest."
YOU_FALL = "You fall."
NO_WAY_DOWN = "The ground drops away there."
WATCH_STEPS = 60  # turns the watch key waits at most: ten minutes
YOU_WATCH = "You keep still and watch."
WATCH_BROKEN = "You stop watching."
NOT_NOW = "Not with danger in sight."
# Brambles: now and then their thorns tear at you as you push through.
THORNS_CHANCE = 0.15  # the chance per step into brambles
THORNS_TAKE = 1  # the life a scratch costs
THORNS_TEAR = "Thorns tear at you."
# Leeches: in the water and mud of a swamp they may cling to the player's legs. They drink a
# little life now and then, never the last of it, until the player takes a turn on firm ground
# to pull them off: felt, and fair (choice 7B of the swamp design).
LEECH_CHANCE = 0.08  # the chance per step into the water or mud of a swamp
LEECH_GROUND = frozenset({Ground.SHALLOWS, Ground.BROOK, Ground.SUCKING_MUD})
LEECHES_DRINK_EVERY = 4 * TICKS_PER_BEAT
LEECHES_TAKE = 1
LEECHES_CLING = "Leeches cling to your legs."
LEECHES_DRINK = "The leeches drink your blood."
LEECHES_OFF = "You pull the leeches off."
YOU_RELOAD = "You reload your crossbow."
NOTHING_TO_SHOOT = "You see nothing to shoot at."
NO_CLEAR_SHOT = "You have no clear shot."
BOLT_HITS_NOTHING = "Your bolt hits nothing."
NOTHING_TO_AIM_AT = "You see nothing to aim at."
FIREBALL_NOT_READY = "Your fireball is not ready yet."
NOTHING_TO_THROW_AT = "You see nothing to throw at."
NO_CLEAR_THROW = "You have no clear throw."
YOU_CATCH_FIRE = "You are on fire!"
NOBODY_TO_SWEEP = "Nobody is close enough to sweep."
YOU_GROW_HEAVY = "Your limbs grow heavy."
YOU_ARE_LIGHT_AGAIN = "Your limbs are light again."
YOU_QUICKEN = "You feel quick."
YOU_SLOW_DOWN_AGAIN = "You slow down again."
NO_POTIONS_LEFT = "You have no potions left."
YOU_ARE_NOT_HURT = "You are not hurt."
NO_MONSTER_LEFT = "No monster is left in this forest."
# How many cells around it a fire lights up in the dark, and someone who is alight.
FIRE_LIGHTS = 5.0
BURNING_LIGHTS = 2.0
CAMPFIRE_LIGHTS = 6.0
BACK_WHERE_YOU_CAME_IN = "You are back where you came in."
# The swamp. Duckweed hides how deep the water under it is, from further off than this many cells.
# Once seen from close by, the depth is remembered for the rest of the visit (Niels: fair, not frustrating).
DUCKWEED_HIDES_BEYOND = 3
# Where someone waded through duckweed, the carpet is torn open; it closes again over this many ticks.
DUCKWEED_CLOSES_TICKS = 40 * TICKS_PER_BEAT
WAKE_TICKS = 16 * TICKS_PER_BEAT  # a wake in the water of a mangrove glows for this long behind whoever waded
NEVER = -(10**9)  # in ``waded``: nobody waded here this visit
TOO_DEEP = "The water is too deep there."
# Swamp gas that catches fire bursts like a ball of fire. On land the ground burns on;
# over the water the gas burns for a short while on the surface.
GAS_DAMAGE = (3, 5)
GAS_BURNS_TICKS = 400
GAS_BURNS_ON_WATER_TICKS = 150
GAS_FLARES = "Swamp gas flares up!"
BLOCKED_BY = {
    Ground.LOG: "A fallen tree lies in the way.",
    Ground.WALL: "A wall blocks the way.",
    Ground.PILLAR: "A pillar blocks the way.",
    Ground.CAMPFIRE: "A campfire burns in the way.",
    Ground.BOULDER: "A rock blocks the way.",
    Ground.DROP: "A steep drop blocks the way.",
    Ground.DEEP_WATER: "The water is too deep there.",
    Ground.TERMITE_MOUND: "A termite mound blocks the way.",
    Ground.STILT_ROOTS: "Stilt roots block the way.",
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
    # The player on the local map, as one of its creatures (see creatures.py).
    hero: Creature | None = field(default=None, repr=False, compare=False)
    # The monsters on the local map that are alive.
    monsters: list[Creature] = field(default_factory=list, repr=False, compare=False)
    # What is left of the monsters that died there.
    corpses: list[Corpse] = field(default_factory=list, repr=False, compare=False)
    # The heavy blows that are on their way: raised, and not landed yet.
    raised: list[RaisedBlow] = field(default_factory=list, repr=False, compare=False)
    # The spells that are being chanted: begun, and not done or broken yet.
    chants: list[Chant] = field(default_factory=list, repr=False, compare=False)
    # The ground that burns, where balls of fire burst.
    fires: list[Fire] = field(default_factory=list, repr=False, compare=False)
    # True while the fire is on the timeline to take its toll (see ``fire_burns``).
    _fire_ticks: bool = field(default=False, repr=False, compare=False)
    # True when the last look around had the light of a fire in it.
    _fire_lit: bool = field(default=False, repr=False, compare=False)
    # True while the bleeding is on the timeline to take its toll (see ``blood_runs``).
    _blood_ticks: bool = field(default=False, repr=False, compare=False)
    # True while leeches cling to the player (see ``leeches_drink``).
    leeches: bool = field(default=False, repr=False, compare=False)
    # The level of the tide the mangrove under the player was last laid at (see ``_retide``).
    _tide_was: float | None = field(default=None, repr=False, compare=False)
    # The monster the player aims at, while it lives: the one they picked, or else the one
    # they struck or shot last. The bar shows how it is doing, and the crossbow shoots at it.
    target: Creature | None = field(default=None, repr=False, compare=False)
    # True when the player has lost all life. The game then waits for ``try_again``.
    fallen: bool = False
    # The animals of the local map and the birds above it (see wildlife.py).
    wildlife: Wildlife | None = field(default=None, repr=False, compare=False)
    # Who is next on the local map (see timeline.py). While the game waits
    # for the player, the player is not on it: it is the player's turn.
    timeline: Timeline | None = field(default=None, repr=False, compare=False)
    # The dice of the local map: every choice a monster leaves to chance.
    # They start from the seed of the map, so the same game goes the same way.
    dice: np.random.Generator | None = field(default=None, repr=False, compare=False)
    # The cells of the local map the player sees right now (see local/sight.py).
    local_visible: np.ndarray | None = field(default=None, repr=False, compare=False)
    # Ticks that passed on a local map but do not make a whole minute yet.
    _ticks: int = field(default=0, repr=False, compare=False)
    # For every cell how far it is to walk to the player, kept for as long
    # as the player stands in the same place (see ``steps_to_hero``).
    _steps_to_hero: dict = field(default_factory=dict, repr=False, compare=False)
    _wild_dice: np.random.Generator | None = field(default=None, repr=False, compare=False)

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
        game._tell(YOUR_JOURNEY_BEGINS)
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
        if self.fallen:
            return Step(moved=False, minutes=0, message=None)
        if self.local is not None:
            self._pull_off_leeches()
            self._hero_acted(self.hero.step_ticks)
            return Step(moved=False, minutes=0, message=None)
        before = _landscape(self.world_now, self.player_x, self.player_y)
        sun_was_up = self.sun_is_up
        weather_was = self.weather_strengths
        self._pass_turn(MINUTES_PER_HOUR)
        message = self._notice_the_land(before)
        self._notice_the_sun(sun_was_up)
        self._notice_the_weather(weather_was)
        return Step(moved=False, minutes=MINUTES_PER_HOUR, message=message)

    def can_watch(self) -> bool:
        """True when the player may keep still and watch: on a local map, with no danger in sight."""
        if self.local is None or self.fallen:
            return False
        if self.monsters_in_sight or self.in_a_fight:
            self._tell(NOT_NOW)
            return False
        return True

    def watch_step(self) -> bool:
        """One turn of watching: the player waits. Returns False when the watch must end.

        It ends when a monster comes into sight, a fight starts or the player is hurt.
        """
        life = self.hero.life
        self._pull_off_leeches()
        self._hero_acted(self.hero.step_ticks)
        if self.fallen or self.monsters_in_sight or self.in_a_fight or self.hero.life < life:
            self._tell(WATCH_BROKEN)
            return False
        return True

    def watch(self, turns: int = WATCH_STEPS) -> int:
        """Keep still and watch for up to ``turns`` turns at once. Returns how many turns were waited."""
        if not self.can_watch():
            return 0
        for turn in range(1, turns + 1):
            if not self.watch_step():
                return turn
        return turns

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
            message = NO_WAY_IN_YET
        else:
            self.arrive_on(generate_forest(self.world, self.player_x, self.player_y))
            message = YOU_WALK_INTO.format(biome=_biome_name(self.world, self.player_x, self.player_y))
        self._tell(message)
        return message

    def leave_region(self) -> str:
        """Go back from the local map to the world map, in the same region."""
        if self.in_a_fight:
            self.events.publish(CombatEnded())
        self.local = None
        self.local_visible = None
        self.hero = None
        self.monsters = []
        self.corpses = []
        self.raised = []
        self.chants = []
        self.fires = []
        self._fire_ticks = False
        self._blood_ticks = False
        self.leeches = False
        self.target = None
        self.fallen = False
        self.timeline = None
        self.dice = None
        self._steps_to_hero = {}
        message = YOU_LEAVE.format(biome=_biome_name(self.world, self.player_x, self.player_y))
        self._tell(message)
        return message

    def _step_on_local_map(self, step_x: int, step_y: int) -> Step:
        """Walk one cell on the local map. Walking off its edge leaves the region.

        Tree trunks, fallen trees, walls and pillars stop the player, and
        that costs no time. Under the crown of a tree the player walks on.
        Walking into a monster strikes it. A step takes one beat; then the
        monsters act.
        """
        if self.fallen:
            return Step(moved=False, minutes=0, message=None)
        local = self.local
        x, y = self.local_x + step_x, self.local_y + step_y
        if not local.inside(x, y):
            message = self.leave_region()
            return Step(moved=True, minutes=0, message=message)
        if not local.can_stand(x, y) and not self._wades_out(x, y):
            tree = local.tree_at(x, y)
            if tree is not None:
                article = "An" if tree.name[0] in "AEIOU" else "A"
                message = f"{article} {tree.name.lower()} stands in the way."
            else:
                message = BLOCKED_BY.get(local.ground_at(x, y), "Something is in the way.")
            self._tell(message)
            return Step(moved=False, minutes=0, message=message)
        if local.squeezes(self.local_x, self.local_y, x, y):
            self._tell(NO_WAY_DOWN)
            return Step(moved=False, minutes=0, message=NO_WAY_DOWN)
        monster = self.creature_at(x, y)
        if monster is not None:
            return self._strike(monster)
        self.local_x, self.local_y = x, y
        self._wades((x, y))
        self._steps_to_hero = {}  # the player moved: the ways to them are others now
        # Wading through water takes longer than a step on dry ground.
        if local.ground_at(x, y) == Ground.BRAMBLES and self.dice is not None and self.dice.random() < THORNS_CHANCE:
            self._thorns_scratch()
        self._leeches_may_cling(x, y)
        # Wading out of water the tide made deep is as slow as wading.
        cost = GROUND_RULES[Ground.SHALLOWS].step if local.ground[x, y] == Ground.DEEP_WATER else local.step_cost_at(x, y)
        minutes = self._hero_acted(round(self.hero.step_ticks * cost))
        return Step(moved=True, minutes=minutes, message=None)

    def _thorns_scratch(self) -> None:
        """The thorns of the brambles tear at the player: a scratch that costs a little life."""
        hero = self.hero
        hero.life -= THORNS_TAKE
        self.events.publish(Bled(hero, hero.place, THORNS_TAKE, False))
        self._tell(THORNS_TEAR)
        if not hero.is_alive and not self.fallen:
            self.fallen = True
            self._tell(YOU_FALL)

    # ----- Leeches, in the swamp -----

    def _leeches_may_cling(self, x: int, y: int) -> None:
        """The player stepped onto (x, y): in the water or mud of a swamp leeches may cling to them."""
        local = self.local
        if self.leeches or self.dice is None or Character(local.character) not in SWAMP_CHARACTERS:
            return
        if local.ground_at(x, y) in LEECH_GROUND and self.dice.random() < LEECH_CHANCE:
            self.leeches = True
            self._tell(LEECHES_CLING)
            self.timeline.put(_the_leeches_drink, LEECHES_DRINK_EVERY, Rank.HAPPENING)

    def _pull_off_leeches(self) -> None:
        """The player takes a turn where they stand: on firm ground that is time to pull the leeches off."""
        if self.leeches and self.local.ground_at(*self.hero.place) not in LEECH_GROUND:
            self.leeches = False
            self._tell(LEECHES_OFF)

    def leeches_drink(self) -> None:
        """The leeches drink a little life, though never the last of it, and come back to drink again."""
        hero = self.hero
        if not self.leeches or hero is None:
            return
        if hero.life > LEECHES_TAKE and not self.fallen:
            hero.life -= LEECHES_TAKE
            self.events.publish(Bled(hero, hero.place, LEECHES_TAKE, False))
            self._tell_again(LEECHES_DRINK)
        self.timeline.put(_the_leeches_drink, LEECHES_DRINK_EVERY, Rank.HAPPENING)

    # ----- Who is next on the local map (see timeline.py) -----

    @property
    def local_x(self) -> int:
        """Where the player stands on the local map."""
        return self.hero.x if self.hero is not None else 0

    @local_x.setter
    def local_x(self, x: int) -> None:
        self.hero.x = x

    @property
    def local_y(self) -> int:
        return self.hero.y if self.hero is not None else 0

    @local_y.setter
    def local_y(self, y: int) -> None:
        self.hero.y = y

    def arrive_on(self, local: LocalMap, monsters: list[Creature] | None = None) -> None:
        """Put the player on a local map, with its monsters and a fresh timeline.

        ``monsters`` are the monsters to meet there; left out, they are the
        ones that live on the map (see encounters.py). Tests give their own.
        """
        self.local = local
        self._tide_was = None
        self._retide()  # a mangrove: the water stands as high as the tide is now
        self.hero = Creature(PLAYER, *local.arrival)
        self.timeline = Timeline()
        self.dice = np.random.default_rng(derive_seed(local.seed, "creatures"))
        self.monsters = []
        self.corpses = []
        self.raised = []
        self.chants = []
        self.fires = []
        self._fire_ticks = False
        self._blood_ticks = False
        self.leeches = False
        self.target = None
        self.fallen = False
        self._steps_to_hero = {}
        # The swamp: which depths under the duckweed the player knows, where someone waded
        # (the tick of the timeline), and the vents of swamp gas that have not burnt yet.
        self.depth_known = np.zeros(local.ground.shape, dtype=bool)
        self.waded = np.full(local.ground.shape, NEVER, dtype=np.int64)
        self.vents_left = set(local.vents)
        for monster in monsters_of(local, self.dice) if monsters is None else monsters:
            self.add_monster(monster)
        weights = season_weights(self.clock.year_phase)
        season = max(range(4), key=lambda number: weights[number])
        wild_dice = np.random.default_rng(derive_seed(local.seed, "wildlife"))
        self.wildlife = wildlife_of(local, self.monsters, season, wild_dice)
        self._wild_dice = wild_dice
        self.wildlife.pass_time(local, self._movers(), 0, self._moment, wild_dice)
        self._look_around()
        self.events.publish(ArrivedOnLocalMap())

    def add_monster(self, monster: Creature, ticks_from_now: int | None = None) -> None:
        """Put a monster on the local map; it acts for the first time ``ticks_from_now`` from now.

        Left out, that moment is picked by the dice, somewhere within the
        monster's first step: not all monsters move at the same moment.
        """
        if ticks_from_now is None:
            ticks_from_now = int(self.dice.integers(monster.step_ticks)) + 1
        self.monsters.append(monster)
        self.timeline.put(monster, ticks_from_now, Rank.MONSTER)

    def _monster_turn(self, monster: Creature) -> int:
        """Let a monster do one thing; returns how many ticks it takes. A step into water takes longer."""
        was = monster.place
        ticks = take_turn(self, monster)
        if monster.place != was:
            ticks = round(ticks * self.local.step_cost_at(*monster.place))
            self._wades(monster.place)
        return ticks

    def _wades(self, place: tuple[int, int]) -> None:
        """Someone stepped onto ``place``: in duckweed that tears the carpet open, and it closes again slowly.

        In the water of a mangrove it leaves a wake, which glows at night (the sea sparkle).
        """
        local = self.local
        if local.duckweed[place] or (local.tide_height is not None and local.ground[place] in WATER):
            self.waded[place] = self.timeline.now

    def wakes(self) -> np.ndarray:
        """How fresh the wake in every cell of a mangrove is: 1.0 where someone waded just now, 0.0 where none is."""
        since = self.timeline.now - self.waded
        return np.clip(1.0 - since / WAKE_TICKS, 0.0, 1.0)

    def torn_open(self) -> np.ndarray:
        """How far the duckweed is torn open in every cell: 1.0 where someone waded just now, 0.0 where it is whole."""
        since = self.timeline.now - self.waded
        return np.clip(1.0 - since / DUCKWEED_CLOSES_TICKS, 0.0, 1.0)

    def _hero_acted(self, ticks: int) -> int:
        """The player did something that takes ``ticks`` ticks: now the others act.

        What the player did has happened already. The player is busy for
        ``ticks`` ticks; everyone whose moment comes in that time acts, in
        the order of the timeline, until it is the player's turn again.
        Returns the whole minutes that passed on the clock.
        """
        sun_was_up, weather_was = self.sun_is_up, self.weather_strengths
        hero, timeline = self.hero, self.timeline
        if self.burns_at(hero.place):
            self._set_alight(hero)  # the player walked into a fire, or stayed in one
        self._look_around()
        timeline.put(hero, ticks, Rank.PLAYER)
        while True:
            next_up = timeline.take_next()
            if next_up is hero:
                break
            if isinstance(next_up, Creature):
                timeline.put(next_up, self._monster_turn(next_up), Rank.MONSTER)
                if self.burns_at(next_up.place):
                    self._set_alight(next_up)
            else:
                next_up(self)  # a happening: something that takes place at this moment
            if self.fallen:
                break  # the player fell: nothing more happens until they try again
        if self._fire_lit or self.fire_lights:
            self._look_around()  # fires went out and whoever is alight moved: the dark is lit differently
        if not self.fallen:
            self._the_wild_lives(ticks)
        self._ticks += ticks
        minutes, self._ticks = divmod(self._ticks, TICKS_PER_MINUTE)
        self._pass_turn(minutes)
        self._retide()
        self._notice_the_sun(sun_was_up)
        self._notice_the_weather(weather_was)
        return minutes

    # ----- The tide, in a mangrove -----

    @property
    def tide_level(self) -> float:
        """How high the tide stands now: 0.0 at low tide, 1.0 at high tide (see tide.py)."""
        return tide_level(self.clock.minutes, self.world.seed)

    def _retide(self) -> None:
        """In a mangrove, let the water stand as high as the tide is now, once it rose or fell enough to see.

        Only the water moves. Whoever stands where it turns deep may wade out (see ``_wades_out``).
        """
        local = self.local
        if local is None or local.tide_height is None:
            return
        level = self.tide_level
        if self._tide_was is not None and abs(level - self._tide_was) < TIDE_MOVES:
            return
        local.ground[:] = at_tide(local.dry_ground, local.tide_height, level)
        self._tide_was = level
        self._steps_to_hero = {}

    def _wades_out(self, x: int, y: int) -> bool:
        """True when the player stands in water the tide made deep and steps to (x, y), no deeper in.

        Nobody drowns: from water that turned deep you may wade out, not further in.
        """
        local, here = self.local, self.hero.place
        if local.tide_height is None or local.ground[here] != Ground.DEEP_WATER:
            return False
        return local.ground[x, y] == Ground.DEEP_WATER and local.tide_height[x, y] >= local.tide_height[here]

    def _movers(self) -> dict:
        """Who the animals keep away from: the player and the monsters, by where they stand."""
        return {id(creature): creature.place for creature in (self.hero, *self.monsters)}

    @property
    def _moment(self) -> Moment:
        """The part of the day, the hour and the day, for the animals."""
        return Moment(self.part_of_day, self.clock.hours, self.clock.day)

    def _the_wild_lives(self, ticks: int) -> None:
        """The animals move on, and birds fly up where someone walks. Birds out of sight warn the player."""
        flights = self.wildlife.pass_time(self.local, self._movers(), ticks, self._moment, self._wild_dice)
        hero = self.hero.place
        for flight in flights:
            start = (flight.x, flight.y)
            far = max(abs(start[0] - hero[0]), abs(start[1] - hero[1]))
            if not self.local_visible[start] and far <= HEARD_WITHIN:
                self._tell(birds_fly_up(way_from(hero, start), self.wildlife.alarm))
                break

    # ----- Fighting from close by -----

    def _strike(self, monster: Creature) -> Step:
        """The player strikes the monster they walked into. That takes as long as a blow of the sword."""
        self.target = monster
        self.blow(self.hero, monster)
        minutes = self._hero_acted(self.hero.blow_ticks)
        return Step(moved=False, minutes=minutes, message=None)

    def blow(
        self,
        attacker: Creature,
        target: Creature,
        heavy: HeavyBlow | None = None,
        shot: Shot | None = None,
        sweep: Sweep | None = None,
    ) -> int:
        """A blow lands: the target loses life. Returns how much.

        Every blow lands; how hard is up to the dice, within what the kind
        of the attacker can do from close by, or within what its heavy blow,
        its shot or its sweep does when it is one. Whoever has no life left
        dies of it. Whoever lives through a sweep bleeds (see ``blood_runs``).
        """
        least, most = attacker.kind.damage
        word = attacker.kind.blow
        if heavy is not None:
            (least, most), word = heavy.damage, heavy.blow
        elif shot is not None:
            (least, most), word = shot.damage, "shoot" if attacker.is_player else "shoots"
        elif sweep is not None:
            least, most = sweep.damage
        damage = int(self.dice.integers(least, most + 1))
        target.life -= damage
        killed = not target.is_alive and not target.is_player
        # Told before anything else changes: whoever shows the blow sees both where they stood.
        self.events.publish(
            BlowLanded(
                attacker, target, attacker.place, target.place, damage, killed,
                shot=shot is not None, sweep=sweep is not None,
            )
        )  # fmt: skip
        who = "You" if attacker.is_player else f"The {attacker.kind.name.lower()}"
        whom = "you" if target.is_player else f"the {target.kind.name.lower()}"
        if killed:
            # "kill" after "You", "kills" after "The troll"
            self._tell_again(f"{who} kill{'' if attacker.is_player else 's'} {whom}.")
            self._dies(target)
            return damage
        if sweep is None:
            self._tell_again(f"{who} {word} {whom}.")  # a sweep is told once, for everyone it hits
        else:
            target.bleeding = sweep.bleeds_for
            self._keep_the_blood_running()
        self._loses_its_chant(target)
        if target.is_player:
            if not target.is_alive:
                self.fallen = True
                self._tell(YOU_FALL)
        elif attacker.is_player:
            self._turns_on_the_player(target)
        return damage

    # ----- The sweep, and bleeding -----

    def next_to_hero(self) -> list[Creature]:
        """The monsters on the eight cells around the player, in the order a sweep passes them."""
        hero = self.hero
        around = [self.creature_at(hero.x + step_x, hero.y + step_y) for step_x, step_y in AROUND]
        return [monster for monster in around if monster is not None]

    def drink(self) -> Step:
        """The player drinks a healing potion: it gives life back at once, and drinking takes a beat.

        There are only as many as the player set out with, and nothing
        else heals. Whoever is not hurt keeps the potion: then no time
        passes. A potion does not stop bleeding, and it puts out no fire.
        """
        hero, potions = self.hero, self.hero.kind.potions
        if self.fallen:
            return Step(moved=False, minutes=0, message=None)
        if hero.potions == 0 or hero.life >= hero.kind.life:
            message = NO_POTIONS_LEFT if hero.potions == 0 else YOU_ARE_NOT_HURT
            self._tell(message)
            return Step(moved=False, minutes=0, message=message)
        healed = min(potions.heals, hero.kind.life - hero.life)
        hero.life += healed
        hero.potions -= 1
        self.events.publish(PotionDrunk(hero, hero.place, healed))
        left = "None left" if hero.potions == 0 else f"{hero.potions} left"
        message = f"You drink a potion. {left}."
        self._tell_again(message)
        minutes = self._hero_acted(hero.ticks_for(potions.ticks, Speed.MOVE))
        return Step(moved=False, minutes=minutes, message=message)

    def sweep(self) -> Step:
        """The player swings the sword all the way round: it hits every monster next to them.

        Everyone it hits and does not kill bleeds for a while. With nobody
        next to the player there is no sweep, and no time passes.
        """
        hero, sweep = self.hero, self.hero.kind.sweep
        if self.fallen:
            return Step(moved=False, minutes=0, message=None)
        struck = self.next_to_hero()
        if not struck:
            self._tell(NOBODY_TO_SWEEP)
            return Step(moved=False, minutes=0, message=NOBODY_TO_SWEEP)
        if self.target not in struck:
            self.target = struck[0]
        self.events.publish(SweepMade(hero, hero.place))
        told = f"{len(struck)} monsters" if len(struck) != 1 else f"the {struck[0].kind.name.lower()}"
        self._tell_again(f"Your sweep hits {told}.")
        for monster in struck:
            self.blow(hero, monster, sweep=sweep)
        minutes = self._hero_acted(hero.ticks_for(sweep.ticks, Speed.ATTACK))
        return Step(moved=False, minutes=minutes, message=None)

    def _keep_the_blood_running(self) -> None:
        """See to it that the bleeding takes its toll a beat from now, if it is not on the timeline already."""
        if not self._blood_ticks:
            self._blood_ticks = True
            self.timeline.put(_the_blood_runs, TICKS_PER_BEAT, Rank.HAPPENING)

    def blood_runs(self) -> None:
        """A beat has passed: whoever bleeds loses a little life, and bleeds one beat less long.

        This comes back every beat for as long as anyone bleeds.
        """
        for creature in [self.hero, *self.monsters]:
            if creature.bleeding and creature.is_alive:
                creature.bleeding -= 1
                creature.life -= BLEED_TAKES
                killed = not creature.is_alive and not creature.is_player
                self.events.publish(Bled(creature, creature.place, BLEED_TAKES, killed))
                if killed:
                    self._tell_again(f"The {creature.kind.name.lower()} bleeds to death.")
                    self._dies(creature)
                elif creature.is_player and not creature.is_alive and not self.fallen:
                    self.fallen = True
                    self._tell(YOU_FALL)
                else:
                    self._loses_its_chant(creature)
        self._blood_ticks = False
        if any(creature.bleeding for creature in (self.hero, *self.monsters)):
            self._keep_the_blood_running()

    # ----- Shooting: the crossbow of the player and the bows of the archers -----

    def line_of_fire(
        self, shot: Shot | Fireball, from_place: tuple[int, int], at_place: tuple[int, int]
    ) -> list | None:
        """The cells a shot or a ball of fire flies through from the one place to the other, the target last.

        None when the target is out of reach, or when a trunk, a wall or a
        pillar is in the way (see ``local.sight.line_of_fire``).
        """
        if from_place == at_place or np.hypot(at_place[0] - from_place[0], at_place[1] - from_place[1]) > shot.reach:
            return None
        return line_of_fire(self.local, from_place, at_place)

    def shoot(self, shooter: Creature, at_place: tuple[int, int]) -> Creature | None:
        """A creature shoots at a place it has a line of fire to. Its weapon is empty afterwards.

        The shot hits the first creature on its way. That is whoever stands
        on the place, unless someone else stood in between. Returns who was
        hit, or None when the shot flew into the ground.
        """
        shot = shooter.kind.shot
        shooter.loaded = False
        for cell in self.line_of_fire(shot, shooter.place, at_place) or []:
            creature = self.creature_at(*cell)
            if creature is not None:
                self.blow(shooter, creature, shot=shot)
                return creature
        return None

    def reloaded(self, monster: Creature) -> None:
        """A monster made its weapon ready again. The player is told when they see it: the next shot is coming."""
        if self.local_visible[monster.x, monster.y]:
            self._tell_again(f"The {monster.kind.name.lower()} {monster.kind.shot.reloads}.")

    @property
    def can_be_shot(self) -> list[Creature]:
        """The monsters the player sees and has a line of fire to, the nearest first."""
        return self._within_reach_of(self.hero.kind.shot)

    def _within_reach_of(self, shot: Shot | Fireball) -> list[Creature]:
        """The monsters the player sees and can hit from afar with this, the nearest first."""
        hero = self.hero
        within = [
            monster for monster in self.monsters_in_sight
            if self.line_of_fire(shot, hero.place, monster.place) is not None
        ]  # fmt: skip
        return sorted(within, key=lambda monster: np.hypot(monster.x - hero.x, monster.y - hero.y))

    def fire(self, at: tuple[int, int] | None = None) -> Step:
        """The player pulls the trigger of the crossbow: a shot, or a reload when it is empty.

        With ``at`` the shot goes to that cell, where the player aimed
        themselves; it hits the first creature on its way, or nothing.
        Without it the shot goes to the monster the player aims at, if there
        is a line of fire to it, and else to the nearest monster there is
        one to. A shot is quick; the reload after it is what takes the time.
        """
        hero, shot = self.hero, self.hero.kind.shot
        if self.fallen:
            return Step(moved=False, minutes=0, message=None)
        if not hero.loaded:
            hero.loaded = True
            self._tell_again(YOU_RELOAD)
            minutes = self._hero_acted(hero.ticks_for(shot.reload_ticks, Speed.ATTACK))
            return Step(moved=False, minutes=minutes, message=YOU_RELOAD)
        if at is not None:
            if self.line_of_fire(shot, hero.place, at) is None:
                self._tell(NO_CLEAR_SHOT)
                return Step(moved=False, minutes=0, message=NO_CLEAR_SHOT)
            hit = self.shoot(hero, at)
            if hit is None:
                self._tell_again(BOLT_HITS_NOTHING)
            minutes = self._hero_acted(hero.ticks_for(shot.shoot_ticks, Speed.ATTACK))
            return Step(moved=False, minutes=minutes, message=None)
        within = self.can_be_shot
        if not within:
            message = NO_CLEAR_SHOT if self.monsters_in_sight else NOTHING_TO_SHOOT
            self._tell(message)
            return Step(moved=False, minutes=0, message=message)
        if self.target not in within:
            self.target = within[0]
        self.shoot(hero, self.target.place)
        minutes = self._hero_acted(hero.ticks_for(shot.shoot_ticks, Speed.ATTACK))
        return Step(moved=False, minutes=minutes, message=None)

    def aim_next(self) -> Creature | None:
        """Aim at the next monster in sight: the nearest first, then the ones further off, and around again.

        Aiming takes no time. Returns the monster the player now aims at.
        """
        hero = self.hero
        seen = sorted(self.monsters_in_sight, key=lambda monster: np.hypot(monster.x - hero.x, monster.y - hero.y))
        if not seen or self.fallen:
            if not self.fallen:
                self._tell(NOTHING_TO_AIM_AT)
            return None
        after = seen.index(self.target) + 1 if self.target in seen else 0
        self.target = seen[after % len(seen)]
        return self.target

    # ----- Fire: the ball of fire, the ground that burns, and whoever is alight -----

    @property
    def fireball_ready_in(self) -> int:
        """In how many ticks the player can throw the next ball of fire. 0 when it is ready."""
        return max(0, self.hero.fireball_ready_at - self.timeline.now)

    def throw_fireball(self, at: tuple[int, int] | None = None) -> Step:
        """The player throws a ball of fire at the monster they aim at, or at the cell ``at``.

        Like a shot it goes to the monster the player aims at, if there is
        a line of fire to it, and else to the nearest monster there is one
        to. It bursts there (see ``burst``). After a throw it takes a while
        before the next ball is ready.
        """
        hero, fireball = self.hero, self.hero.kind.fireball
        if self.fallen:
            return Step(moved=False, minutes=0, message=None)
        if self.fireball_ready_in > 0:
            self._tell(FIREBALL_NOT_READY)
            return Step(moved=False, minutes=0, message=FIREBALL_NOT_READY)
        if at is not None:
            if self.line_of_fire(fireball, hero.place, at) is None:
                self._tell(NO_CLEAR_THROW)
                return Step(moved=False, minutes=0, message=NO_CLEAR_THROW)
        else:
            within = self._within_reach_of(fireball)
            if not within:
                message = NO_CLEAR_THROW if self.monsters_in_sight else NOTHING_TO_THROW_AT
                self._tell(message)
                return Step(moved=False, minutes=0, message=message)
            if self.target not in within:
                self.target = within[0]
            at = self.target.place
        hero.fireball_ready_at = self.timeline.now + fireball.recover_ticks
        self.burst(hero, at)
        if self.fallen:
            return Step(moved=False, minutes=0, message=None)  # the player stood in their own blast
        minutes = self._hero_acted(hero.ticks_for(fireball.cast_ticks, Speed.CAST))
        return Step(moved=False, minutes=minutes, message=None)

    def lands_at(self, weapon: Shot | Fireball, at_place: tuple[int, int]) -> tuple[int, int] | None:
        """Where a shot or ball of the player aimed at a cell ends: on the first creature on its way, else on the cell.

        None when there is no line of fire to the cell.
        """
        cells = self.line_of_fire(weapon, self.hero.place, at_place)
        if cells is None:
            return None
        return next((cell for cell in cells if self.creature_at(*cell) is not None), at_place)

    def burst(self, thrower: Creature, at_place: tuple[int, int]) -> None:
        """A ball of fire flies from its thrower to a place and bursts.

        It bursts on the first creature on its way: that is whoever stands
        on the place, unless someone else stood in between. The blast takes
        life from everyone on that cell and the eight around it, the
        thrower too, and sets them alight. The ground of those cells burns
        on for a while, except where it is water.
        """
        fireball = thrower.kind.fireball
        centre = at_place
        for cell in self.line_of_fire(fireball, thrower.place, at_place) or []:
            if self.creature_at(*cell) is not None:
                centre = cell
                break
        cells = tuple(cell for cell in cells_of_blast(centre) if self.local.can_stand(*cell))
        burning = tuple(cell for cell in cells if self.local.ground_at(*cell) not in WATER)
        self.events.publish(FireballBurst(thrower, thrower.place, centre, cells, burning))
        if burning:
            self.fires.append(Fire(centre, burning, self.timeline.now + fireball.burns_ticks))
        struck = [creature for creature in map(self.creature_at_place, cells) if creature is not None]
        monsters = [creature for creature in struck if not creature.is_player]
        told = f"{len(monsters)} monsters" if len(monsters) != 1 else f"the {monsters[0].kind.name.lower()}"
        who = "Your fireball" if thrower.is_player else f"The {thrower.kind.name.lower()}'s fireball"
        if monsters and self.hero in struck:
            self._tell_again(f"You and {told} burn.")
        elif monsters:
            self._tell_again(f"{who} burns {told}.")
        elif self.hero in struck:
            self._tell_again(f"{who} burns you.")
        least, most = fireball.damage
        for creature in struck:
            self._set_alight(creature, told=False)
            self._fire_takes(creature, int(self.dice.integers(least, most + 1)), blast=True)
        self._keep_the_fire_burning()
        self._gas_catches_fire(cells_of_blast(centre))

    # ----- Swamp gas: fire sets it alight -----

    def _gas_catches_fire(self, cells) -> None:
        """Every vent of swamp gas in ``cells`` or right next to them flares up; a flare can set off the next."""
        cells = set(cells)
        near = {(x + dx, y + dy) for x, y in cells for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
        lit = [vent for vent in self.vents_left if vent in near]
        while lit:
            vent = lit.pop()
            if vent not in self.vents_left:
                continue
            self.vents_left.discard(vent)
            blast = self._gas_flares(vent)
            near = {(x + dx, y + dy) for x, y in blast for dx in (-1, 0, 1) for dy in (-1, 0, 1)}
            lit += [other for other in self.vents_left if other in near]

    def _gas_flares(self, vent: tuple[int, int]) -> tuple[tuple[int, int], ...]:
        """The gas at ``vent`` bursts into flame: three by three cells. Returns the cells of the blast."""
        cells = tuple(cell for cell in cells_of_blast(vent) if self.local.inside(*cell) and self.local.can_stand(*cell))
        on_land = tuple(cell for cell in cells if self.local.ground_at(*cell) not in WATER)
        on_water = tuple(cell for cell in cells if self.local.ground_at(*cell) in WATER)
        self.events.publish(GasFlared(vent, cells, cells))
        now = self.timeline.now
        if on_land:
            self.fires.append(Fire(vent, on_land, now + GAS_BURNS_TICKS))
        if on_water:
            self.fires.append(Fire(vent, on_water, now + GAS_BURNS_ON_WATER_TICKS))
        if self.local_visible[vent] or max(abs(vent[0] - self.local_x), abs(vent[1] - self.local_y)) <= HEARD_WITHIN:
            self._tell_again(GAS_FLARES)
        least, most = GAS_DAMAGE
        for creature in [creature for creature in map(self.creature_at_place, cells) if creature is not None]:
            self._set_alight(creature, told=False)
            self._fire_takes(creature, int(self.dice.integers(least, most + 1)), blast=True)
        self._keep_the_fire_burning()
        return cells

    def burns_at(self, place: tuple[int, int]) -> bool:
        """True when the ground of this cell burns."""
        return any(place in fire.cells for fire in self.fires)

    @property
    def burning_cells(self) -> frozenset[tuple[int, int]]:
        """Every cell whose ground burns."""
        return frozenset(cell for fire in self.fires for cell in fire.cells)

    @property
    def fire_lights(self) -> list[tuple[int, int, float]]:
        """Everything that lights the dark like a fire: where it is, and how many cells far it shines."""
        if self.hero is None:
            return []
        lights = [(*fire.centre, FIRE_LIGHTS) for fire in self.fires]
        if self.local.camp is not None:
            lights.append((*self.local.camp, CAMPFIRE_LIGHTS))
        return lights + [(*creature.place, BURNING_LIGHTS) for creature in (self.hero, *self.monsters) if creature.burning]

    def _set_alight(self, creature: Creature, told: bool = True) -> None:
        """A creature catches fire, or the fire it is in keeps it burning."""
        newly, creature.burning = creature.burning == 0, BURNS_FOR
        if newly and told:
            if creature.is_player:
                self._tell(YOU_CATCH_FIRE)
            elif self.local_visible[creature.x, creature.y]:
                self._tell_again(f"The {creature.kind.name.lower()} catches fire.")
        self._keep_the_fire_burning()

    def _fire_takes(self, creature: Creature, damage: int, blast: bool) -> None:
        """Fire takes life from a creature: the blast of a ball of fire, or the flames it is in."""
        creature.life -= damage
        killed = not creature.is_alive and not creature.is_player
        self.events.publish(Burned(creature, creature.place, damage, killed, blast))
        if killed:
            self._tell_again(f"The {creature.kind.name.lower()} burns to death.")
            self._dies(creature, burnt=True)
        elif creature.is_player:
            if not creature.is_alive and not self.fallen:
                self.fallen = True
                self._tell(YOU_FALL)
        elif blast:
            self._turns_on_the_player(creature)
        if not killed:
            self._loses_its_chant(creature)

    def _keep_the_fire_burning(self) -> None:
        """See to it that the fire takes its toll a beat from now, if it is not on the timeline already."""
        if not self._fire_ticks:
            self._fire_ticks = True
            self.timeline.put(_the_fire_burns, TICKS_PER_BEAT, Rank.HAPPENING)

    def fire_burns(self) -> None:
        """A beat has passed: the fire takes its toll.

        Whoever stands on burning ground is alight. Whoever is alight
        loses a little life. Out of the fire they burn one beat less long
        every time; on burning ground they keep burning. A fire whose time
        is up goes out. This comes back every beat for as long as anything
        burns.
        """
        for creature in [self.hero, *self.monsters]:
            in_a_fire = self.burns_at(creature.place)
            if in_a_fire:
                self._set_alight(creature)
            if creature.burning and creature.is_alive:
                if not in_a_fire:
                    creature.burning -= 1
                self._fire_takes(creature, BURN_TAKES, blast=False)
        self.fires = [fire for fire in self.fires if fire.out_at > self.timeline.now]
        if self.vents_left and self.fires:
            # Burning ground next to a vent sets the gas alight.
            self._gas_catches_fire(self.burning_cells)
        self._fire_ticks = False
        if self.fires or any(creature.burning for creature in (self.hero, *self.monsters)):
            self._keep_the_fire_burning()

    # ----- The heavy blow: seen coming, and landing later -----

    def raise_blow(self, monster: Creature, at_place: tuple[int, int]) -> int:
        """A monster raises its weapon for its heavy blow, aimed at a cell next to it.

        The blow lands when its wind-up is over, on the cell it was aimed
        at and the two beside it (see ``cells_of_blow``), whoever stands
        there by then. Returns how many ticks the monster is busy: until
        the blow has landed and it has recovered from it.
        """
        heavy = monster.kind.heavy_blow
        cells = tuple(cell for cell in cells_of_blow(monster.place, at_place) if self.local.can_stand(*cell))
        blow = RaisedBlow(monster, heavy, cells)
        self.raised.append(blow)
        self.timeline.put(blow, heavy.wind_up_ticks, Rank.HAPPENING)
        if self.local_visible[monster.x, monster.y]:
            self._tell_again(f"The {monster.kind.name.lower()} raises its {heavy.weapon}.")
        return heavy.wind_up_ticks + heavy.recover_ticks

    def heavy_blow_lands(self, blow: RaisedBlow) -> None:
        """The moment of a raised blow has come: it hits everyone on its cells, except whoever struck it."""
        self.raised.remove(blow)
        attacker = blow.attacker
        self.events.publish(HeavyBlowLanded(attacker, blow.cells))
        struck = [self.creature_at(*cell) for cell in blow.cells]
        struck = [creature for creature in struck if creature is not None and creature is not attacker]
        for creature in struck:
            self.blow(attacker, creature, blow.heavy)
        seen = self.local_visible[attacker.x, attacker.y] or any(self.local_visible[cell] for cell in blow.cells)
        if not struck and seen:
            self._tell_again(f"The {attacker.kind.name.lower()}'s {blow.heavy.weapon} misses.")

    def actions_before(self, coming: RaisedBlow | Chant) -> int:
        """How many ordinary actions the player still has before a raised blow lands, or a chant is done.

        This is the number the ground shows. An ordinary action takes the
        player as long as a step. The last of these actions is the last
        chance to step off the cells, or to break the chant.
        """
        return actions_before(self.timeline.ticks_until(coming), self.hero.step_ticks)

    def raised_by(self, monster: Creature) -> RaisedBlow | None:
        """The heavy blow this monster has raised and that has not landed yet."""
        return next((blow for blow in self.raised if blow.attacker is monster), None)

    @property
    def raised_in_sight(self) -> list[RaisedBlow]:
        """The raised blows the player can see coming: they see who raised it, or a cell it will land on."""
        visible = self.local_visible
        return [
            blow for blow in self.raised
            if visible[blow.attacker.x, blow.attacker.y] or any(visible[cell] for cell in blow.cells)
        ]  # fmt: skip

    # ----- Spells: the chant that is seen and can be broken, and what a spell does -----

    def chant(self, monster: Creature, spell: Spell) -> int:
        """A monster begins to chant a spell. Returns how many ticks the chant takes it.

        The spell works when the chant is done (see ``chant_is_done``), and
        not at all when the monster loses life before that.
        """
        ticks = monster.ticks_for(spell.chant_ticks, Speed.CAST)
        chant = Chant(monster, spell, self.timeline.now, self.timeline.now + ticks)
        self.chants.append(chant)
        self.timeline.put(chant, ticks, Rank.HAPPENING)
        self.events.publish(ChantBegan(monster, spell, monster.place))
        if self.local_visible[monster.x, monster.y]:
            whom = "to its pack" if spell.on_its_pack else "at you"
            self._tell_again(f"The {monster.kind.name.lower()} chants {whom}.")
        return ticks

    def chant_is_done(self, chant: Chant) -> None:
        """The moment of a chant has come: its spell works on everyone it reaches.

        A spell for the pack reaches every pack mate of the caster within
        its reach. A spell for the player reaches them when they are
        within its reach and the caster sees them at this moment: whoever
        steps out of sight in time, is not found.
        """
        self.chants.remove(chant)
        caster, spell = chant.caster, chant.spell
        if spell.on_its_pack:
            reached = [mate for mate in caster.pack_mates if self._within(caster, mate, spell.reach)]
        else:
            hero = self.hero
            reached = [hero] if self._within(caster, hero, spell.reach) and sees(self, caster, hero) else []
        self.events.publish(SpellWorked(caster, spell, caster.place, tuple(reached)))
        for creature in reached:
            self._comes_under(creature, spell)
        if not reached and self.local_visible[caster.x, caster.y]:
            self._tell_again(f"The {caster.kind.name.lower()}'s chant finds nobody.")

    @staticmethod
    def _within(first: Creature, second: Creature, reach: int) -> bool:
        """True when two creatures are no more than ``reach`` cells apart."""
        return bool(np.hypot(first.x - second.x, first.y - second.y) <= reach)

    def chant_of(self, monster: Creature) -> Chant | None:
        """The chant this monster is in the middle of."""
        return next((chant for chant in self.chants if chant.caster is monster), None)

    @property
    def chants_in_sight(self) -> list[Chant]:
        """The chants of the monsters the player sees."""
        return [chant for chant in self.chants if self.local_visible[chant.caster.x, chant.caster.y]]

    def _loses_its_chant(self, creature: Creature) -> None:
        """A creature lost life. When it was chanting, the chant is broken and the spell is lost.

        It needs a moment to collect itself before it can do anything else.
        """
        chant = self.chant_of(creature)
        if chant is None or not creature.is_alive:
            return
        self.chants.remove(chant)
        self.timeline.remove(chant)
        self.timeline.remove(creature)
        self.timeline.put(creature, CHANT_BROKEN_TICKS, Rank.MONSTER)
        part_done = chant.part_done(self.timeline.now)
        self.events.publish(ChantBroken(creature, chant.spell, creature.place, part_done))
        if self.local_visible[creature.x, creature.y]:
            self._tell_again(f"The {creature.kind.name.lower()}'s chant breaks.")

    def _comes_under(self, creature: Creature, spell: Spell) -> None:
        """A spell starts to work on a creature. One that worked on it already starts again."""
        creature.under[spell] = self.timeline.now + spell.lasts_ticks
        self._set_speeds(creature)
        self.timeline.put(WearsOff(creature, spell), spell.lasts_ticks, Rank.HAPPENING)
        quick = spell.speed > 100
        if creature.is_player:
            self._tell(YOU_QUICKEN if quick else YOU_GROW_HEAVY)
        elif self.local_visible[creature.x, creature.y]:
            # Told once for a whole pack: the same words are not said twice in a row.
            self._tell(f"The {creature.kind.name.lower()} {'quickens' if quick else 'slows down'}.")

    def spell_wears_off(self, worn: WearsOff) -> None:
        """The time of a spell on a creature is up: it is as fast as it was again."""
        creature, spell = worn.creature, worn.spell
        if creature.under.get(spell) != self.timeline.now:
            return  # the spell was cast on it again since: this is not its end
        del creature.under[spell]
        self._set_speeds(creature)
        if creature is not self.hero and creature not in self.monsters:
            return  # it died under the spell
        self.events.publish(SpellWoreOff(creature, spell, creature.place))
        quick = spell.speed > 100
        if creature.is_player:
            self._tell(YOU_SLOW_DOWN_AGAIN if quick else YOU_ARE_LIGHT_AGAIN)
        elif self.local_visible[creature.x, creature.y]:
            name = creature.kind.name.lower()
            self._tell(f"The {name} slows down again." if quick else f"The {name} moves freely again.")

    @staticmethod
    def _set_speeds(creature: Creature) -> None:
        """Work out how fast a creature is from the spells it is under."""
        percent = 100.0
        for spell in creature.under:
            percent *= spell.speed / 100
        creature.speed = {speed: round(percent) for speed in Speed}

    def spell_left(self, creature: Creature, spell: Spell) -> int:
        """For how many more ticks a spell works on a creature. 0 when it is not under it."""
        return max(0, creature.under.get(spell, 0) - self.timeline.now)

    def _turns_on_the_player(self, monster: Creature) -> None:
        """A monster that was struck while it was not hunting turns on the player.

        It needs half a beat for that, as when it sees the player: whoever
        strikes first has a head start.
        """
        if monster.mood is Mood.HUNTING:
            return
        fight_was_on = self.in_a_fight
        monster.mood = Mood.HUNTING
        monster.last_seen = self.hero.place
        monster.path = []
        self.timeline.remove(monster)
        self.timeline.put(monster, NOTICE_TICKS, Rank.MONSTER)
        if not fight_was_on:
            self.events.publish(CombatStarted())
        self._calls_its_pack(monster)

    def _dies(self, monster: Creature, burnt: bool = False) -> None:
        """A monster dies: it is gone from the map and the timeline, and its corpse stays."""
        fight_was_on = self.in_a_fight
        self.monsters.remove(monster)
        self.timeline.remove(monster)
        for blow in [blow for blow in self.raised if blow.attacker is monster]:
            # Whoever dies with its weapon up never brings it down.
            self.raised.remove(blow)
            self.timeline.remove(blow)
        for chant in [chant for chant in self.chants if chant.caster is monster]:
            # Whoever dies in the middle of a chant never finishes it.
            self.chants.remove(chant)
            self.timeline.remove(chant)
        self.corpses.append(Corpse(monster.kind, monster.x, monster.y, burnt))
        if self.wildlife is not None:
            self.wildlife.carrion(monster.place)
        if self.target is monster:
            self.target = None
        if fight_was_on and not self.in_a_fight:
            self.events.publish(CombatEnded())
        if not self.monsters:
            self._tell(NO_MONSTER_LEFT)

    def try_again(self) -> None:
        """After the player fell: start again on the same map, unhurt, with every potion and every monster back."""
        if not self.fallen:
            return
        if self.in_a_fight:
            self.events.publish(CombatEnded())
        self.arrive_on(self.local)
        self._tell(BACK_WHERE_YOU_CAME_IN)

    def corpse_at(self, x: int, y: int) -> Corpse | None:
        """The corpse that lies in the cell (x, y), the newest if there are more."""
        for corpse in reversed(self.corpses):
            if corpse.place == (x, y):
                return corpse
        return None

    @property
    def target_in_sight(self) -> Creature | None:
        """The monster the player struck last, if the player sees it right now."""
        target = self.target
        if target is None or not self.local_visible[target.x, target.y]:
            return None
        return target

    def creature_at(self, x: int, y: int) -> Creature | None:
        """The creature that stands in the cell (x, y) of the local map: a monster or the player."""
        for creature in (self.hero, *self.monsters):
            if creature.place == (x, y):
                return creature
        return None

    def creature_at_place(self, place: tuple[int, int]) -> Creature | None:
        """The creature that stands on a place."""
        return self.creature_at(*place)

    def monster_in_sight_at(self, x: int, y: int) -> Creature | None:
        """The monster in the cell (x, y), if the player sees it right now."""
        creature = self.creature_at(x, y)
        if creature is None or creature.is_player or not self.local_visible[x, y]:
            return None
        return creature

    @property
    def monsters_in_sight(self) -> list[Creature]:
        """The monsters the player sees right now."""
        return [monster for monster in self.monsters if self.local_visible[monster.x, monster.y]]

    def who_is_next(self, count: int) -> list[Creature | RaisedBlow | Chant]:
        """Forecast who acts next, the player first: the player and the monsters that hunt them.

        A heavy blow that is on its way is in it too, at the moment it
        lands, and so is a chant, at the moment it is done.

        It assumes that everyone keeps doing what they do now at their own
        speed: a monster next to the player keeps striking, the others keep
        taking ordinary steps (see ``Timeline.order_ahead``). A monster the
        player does not see is left out: the forecast gives nothing away.
        So is a monster that only wanders: nobody can tell when it will take
        its next stroll.
        """
        if self.fallen:
            return []
        hero, timeline = self.hero, self.timeline
        timeline.put(hero, 0, Rank.PLAYER)  # only for the forecast: it is the player's turn now
        ahead = timeline.order_ahead(FORECAST_AHEAD, self._pace_of)
        timeline.remove(hero)
        in_sight, coming = self.monsters_in_sight, [*self.raised_in_sight, *self.chants_in_sight]
        shown = [
            who for who in ahead
            if who is hero or who in coming or (who in in_sight and who.mood is Mood.HUNTING)
        ]  # fmt: skip
        return shown[:count]

    def _pace_of(self, who: object) -> int | None:
        """How many ticks lie between two turns of this creature, as far as anyone can tell."""
        if not isinstance(who, Creature):
            return None  # a happening takes place only once
        if not who.is_player and who.mood is Mood.HUNTING and who.next_to(*self.hero.place):
            heavy = who.kind.heavy_blow
            return who.blow_ticks if heavy is None else heavy.wind_up_ticks + heavy.recover_ticks
        return who.step_ticks

    def beats_until(self, monster: Creature) -> float:
        """In how many beats from now this monster acts."""
        return self.timeline.ticks_until(monster) / TICKS_PER_BEAT

    @property
    def in_a_fight(self) -> bool:
        """True while a monster is after the player: it hunts them or searches for them."""
        return any(monster.mood is not Mood.WANDERING for monster in self.monsters)

    def monster_noticed(self, monster: Creature) -> None:
        """A monster saw the player and starts to hunt (its mood has changed already)."""
        others = [other for other in self.monsters if other is not monster]
        if all(other.mood is Mood.WANDERING for other in others):
            self.events.publish(CombatStarted())
        if self.local_visible[monster.x, monster.y]:
            name = monster.kind.name.lower()
            self._tell(f"{'An' if name[0] in 'aeiou' else 'A'} {name} has seen you.")
        self._calls_its_pack(monster)

    def _calls_its_pack(self, monster: Creature) -> None:
        """A monster that found the player calls the rest of its pack: they come to where the player is.

        Each of them needs half a beat to prick up its ears, as when it
        sees the player itself. Whoever of them was after the player
        already carries on as it was.
        """
        called = [mate for mate in monster.pack_mates if mate.mood is Mood.WANDERING]
        for mate in called:
            mate.mood = Mood.SEARCHING
            mate.last_seen = self.hero.place
            mate.path = self.way_between(mate.place, self.hero.place)
            self.timeline.remove(mate)
            self.timeline.put(mate, NOTICE_TICKS, Rank.MONSTER)
        if called:
            self._tell(f"The {monster.kind.name.lower()} {monster.kind.call}")

    def monster_gave_up(self, monster: Creature) -> None:
        """A monster lost the player for good and wanders again (its mood has changed already)."""
        if not self.in_a_fight:
            self.events.publish(CombatEnded())

    def steps_to_hero(self, through_the_ring: bool = False, through_fire: bool = False) -> np.ndarray:
        """For every cell of the local map how far it is to walk to the player.

        A straight step counts 2 and a diagonal step 3, so the shortest way
        is also the straightest. A hunting monster walks "downhill" on this
        map: to the cell around it with the lowest number.

        The monsters that stand next to the player already will not move
        aside, so their cells count as closed: the numbers lead the others
        around them, to a free cell next to the player. From a cell with
        NO_WAY there is no such way. ``through_the_ring`` gives the map
        without closed cells: the way to walk up behind the others.

        Ground that burns is closed too: nobody walks into a fire, the
        numbers lead around it. ``through_fire`` gives the map for whoever
        stands in a fire already: to them the way out through it is open.

        The maps are kept until the player or the ring around them moves or
        the fires change, and serve all monsters together.
        """
        ring = frozenset() if through_the_ring else frozenset(
            monster.place for monster in self.monsters if monster.next_to(*self.hero.place)
        )  # fmt: skip
        closed = ring if through_fire else ring | self.burning_cells
        key = (self.hero.place, closed)
        if key not in self._steps_to_hero:
            cost = self.local.step_costs
            for place in closed:
                cost[place] = 0
            finder = tcod.path.Pathfinder(walking_graph(self.local.ground, cost))
            finder.add_root(self.hero.place)
            finder.resolve()
            distance = finder.distance
            steps = np.where(distance == np.iinfo(distance.dtype).max, NO_WAY, distance).astype(np.int32)
            self._steps_to_hero[key] = steps
        return self._steps_to_hero[key]

    def way_between(self, start: tuple[int, int], goal: tuple[int, int]) -> list[tuple[int, int]]:
        """The cells of the shortest way to walk from ``start`` to ``goal``, without ``start``.

        Empty when there is no way, or when ``start`` is the goal. The way
        leads around ground that burns, unless ``start`` burns itself:
        whoever stands in a fire may walk out through it.
        """
        cost = self.local.step_costs
        if not self.burns_at(tuple(start)):
            for place in self.burning_cells:
                cost[place] = 0
        finder = tcod.path.Pathfinder(walking_graph(self.local.ground, cost))
        finder.add_root(start)
        way = [tuple(cell) for cell in finder.path_to(goal).tolist()]
        return way[1:] if way and way[0] == tuple(start) else []

    @property
    def daylight_here(self) -> float:
        """How light it is where the player is: 1.0 in full day, 0.0 in full night."""
        world = self.world
        latitude = world.latitude[self.player_x, self.player_y]
        eastness = (self.player_x + 0.5) / world.width
        warmth = warmth_of_year(self.clock.year_phase)
        daylight, _ = sunlight(self.clock.hours, latitude, eastness, warmth)
        return float(daylight)

    @property
    def weather_sight_here(self) -> float:
        """The share of sight the weather leaves where the player is: 1.0 clear, down to a half (see sight.py)."""
        weather = self.weather_here
        storm = max(float(weather.sandstorm[0, 0]), float(weather.blizzard[0, 0]))
        mist = float(weather.mist[0, 0])
        if self.on_local_map:
            mist = max(mist, landscape_of(Character(self.local.character)).mist)  # a cloud forest lies in the cloud
        return weather_sight(mist, float(weather.rain[0, 0]), storm)

    @property
    def sight_here(self) -> int:
        """How many cells far the player sees now: by the daylight and the weather. The same under trees."""
        return sight_radius(self.daylight_here, self.weather_sight_here)

    def sight_of(self, monster: Creature) -> float:
        """How many cells far a monster sees the player now.

        Never further than the player sees: who keeps their eyes open sees
        a monster as soon as it can see them. A calm monster that is not
        looking for anyone notices the player only closer, at NOTICE_SIGHT
        in full day: so the player sees it first.
        """
        sight = min(monster.sight_in(self.daylight_here) * self.weather_sight_here, self.sight_here)
        if monster.mood is Mood.WANDERING:
            sight = min(sight, self.sight_here * NOTICE_SIGHT / DAY_SIGHT)
        return sight

    def _look_around(self) -> None:
        """Work out what the player sees on the local map, and remember it."""
        radius = self.sight_here
        visible = field_of_view(self.local, self.local_x, self.local_y, radius)
        lights = self.fire_lights
        self._fire_lit = bool(lights)
        if lights and self.daylight_here < FIRE_SHOWS_BELOW_DAYLIGHT:
            # Out of full day a fire is seen from afar, with everything in its light.
            far = field_of_view(self.local, self.local_x, self.local_y, FIRE_SEEN_FROM)
            xs, ys = np.indices(visible.shape)
            lit = np.zeros(visible.shape, dtype=bool)
            for x, y, reach in lights:
                lit |= np.hypot(xs - x, ys - y) <= reach
            visible |= far & lit
        self.local_visible = visible
        self.local.explored |= self.local_visible
        # Close by, the player sees how deep the water under the duckweed is, and remembers it.
        if self.local.duckweed.any():
            reach = DUCKWEED_HIDES_BEYOND
            x0, y0 = max(self.local_x - reach, 0), max(self.local_y - reach, 0)
            near = (slice(x0, self.local_x + reach + 1), slice(y0, self.local_y + reach + 1))
            self.depth_known[near] |= visible[near]

    def depth_shows(self) -> np.ndarray:
        """True in every cell where the player can tell how deep the water is: everywhere but unknown duckweed."""
        return ~self.local.duckweed | self.depth_known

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
        self._tell_again(message)

    def _tell_again(self, message: str) -> None:
        """Tell something that may well happen twice in a row, such as a blow that lands."""
        self.messages.append(message)
        del self.messages[:-MESSAGES_KEPT]


def _the_blood_runs(game: Game) -> None:
    """The happening on the timeline that lets the bleeding take its toll (see ``Game.blood_runs``)."""
    game.blood_runs()


def _the_leeches_drink(game: Game) -> None:
    """The happening on the timeline that lets the leeches drink (see ``Game.leeches_drink``)."""
    game.leeches_drink()


def _the_fire_burns(game: Game) -> None:
    """The happening on the timeline that lets the fire take its toll (see ``Game.fire_burns``)."""
    game.fire_burns()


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
    return YOU_ENTER.format(biome=_biome_name(world, x, y))
