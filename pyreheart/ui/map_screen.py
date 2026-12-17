"""The world map screen: the first real screen of the game.

The map fills the full width of the screen, with a bar of three panels along
the bottom. The player is the "@" on the map. The arrow keys walk one region
at a time; every step is one turn and costs time. The map scrolls along when
the player comes close to its edge. Moving the mouse over the map looks at a
region without walking there.

In a forest, Enter walks into the region: the map then shows its local map,
the region up close, cell by cell. Walking off the edge of the local map
leads back to the world map.

The layout of the bar is a first version; the real interface is designed later.
"""

import math
import textwrap
import time
from collections.abc import Callable
from pathlib import Path

import numpy as np
import tcod.console
import tcod.event

from pyreheart.game import Game
from pyreheart.game.game import WATCH_STEPS, YOU_WATCH
from pyreheart.game.clock import (
    MINUTES_PER_DAY,
    MINUTES_PER_HOUR,
    Clock,
    describe_duration,
    describe_hour,
)
from pyreheart.game.creatures import Chant, Creature, RaisedBlow, Spell, cells_of_blast
from pyreheart.game.seasons import temperature_now
from pyreheart.game.sun import daylight_now
from pyreheart.game.timeline import beats
from pyreheart.game.travel import can_enter, minutes_to_cross
from pyreheart.game.weather import Weather, weather_at
from pyreheart.game.wildlife import IN_A_TREE
from pyreheart.local import can_be_entered
from pyreheart.local.brief import brief_of
from pyreheart.game.tide import tide_line
from pyreheart.local.landscape import (
    CHARACTER_NAMES, MANGROVE_CHARACTERS, SWAMP_CHARACTERS, TROPICAL_CHARACTERS, Character,
)  # fmt: skip
from pyreheart.local import descriptions as about
from pyreheart.local.local_map import Ground
from pyreheart.local.sight import cells_between
from pyreheart.render.combat_look import DANGER_RIM, Canvas, CombatLook, blood, fire, spell_colours
from pyreheart.render.light import light_the_map
from pyreheart.render.local_jungle import drips_only, paint_cloud, paint_night_life
from pyreheart.render.local_mangrove import paint_crabs, paint_fireflies, paint_sea_sparkle
from pyreheart.render.local_swamp import (
    RING_SECONDS, paint_duckweed, paint_frogs, paint_gas, paint_wisps, quake_mat, sway_papyrus, wisps_of,
)  # fmt: skip
from pyreheart.render.local_season import season_of_region
from pyreheart.render.local_sun import sun_at
from pyreheart.render.local_water import paint_water
from pyreheart.render.local_wildlife import FLIGHT_SECONDS, STILL_AT, paint_wildlife
from pyreheart.render.local_weather import paint_local_sky_lights, paint_local_weather
from pyreheart.render.local_view import (
    draw_corpses, draw_creatures, draw_local, ground_shows, light_local, local_cells,
)  # fmt: skip
from pyreheart.render.weather_look import FRAMES_PER_SECOND as WEATHER_FRAMES_PER_SECOND
from pyreheart.render.weather_look import paint_aurora, paint_lightning, paint_weather
from pyreheart.render.world_view import VIEWS, camera_for, describe_terrain, draw_world, terrain_cells
from pyreheart.sound import SilentSoundscape, SoundDirector, Soundscape
from pyreheart.ui import help_screen, hud
from pyreheart.ui.message_log import MessageLog, print_message
from pyreheart.ui.panels import BACKGROUND, DIM, FRAME, TEXT, TITLE, Rect, draw_panel
from pyreheart.ui.playtest_screen import PlaytestScreen
from pyreheart.worldgen.biomes import Biome
from pyreheart.worldgen.world import World

MAP_AREA = Rect(0, 0, 80, 35)  # the world map
LOCAL_MAP_AREA = Rect(0, 0, 80, 36)  # a local map: the bar below it is nine rows high
JOURNEY_PANEL = Rect(0, 35, 20, 10)
KEYS_PANEL = Rect(20, 35, 38, 10)
# The messages stand loose over the top of the map, in the middle, the newest at the bottom.
MESSAGES_AREA = Rect(20, 0, 40, 4)
MESSAGE_WIDTH = 34  # every message of the game fits on one row of this many characters
NEWEST_MARK = "►"
NEWEST_MARK_COLOUR = (255, 200, 90)
# The colour of a message by its age in rows: the newest is light, the older ones fade step by step.
MESSAGE_FADE = ((236, 232, 206), (170, 170, 185), (128, 128, 146), (98, 98, 118))
MESSAGE_SHADE = 0.5  # the map behind a message keeps this much of its colour, so the text can be read
LOCATION_PANEL = Rect(58, 35, 22, 10)

# The player keeps at least this many regions between themselves and the edge
# of the map area, so there is always something to see in the direction of travel.
SCROLL_MARGIN = 6
# On a local map the view looks further ahead: one cell is only a few steps.
LOCAL_SCROLL_MARGIN = 12
WHEEL_STEP = 3  # regions per notch of the mouse wheel
MESSAGES_SHOWN = 3
LOCAL_MESSAGES_SHOWN = 4  # in a fight a lot is told in a short time
WHO_IS_NEXT_SHOWN = 8  # how many letters the row of who is next holds
BLOW_LANDS = "!"  # in that row: the moment a heavy blow lands
CHANT_IS_DONE = "*"  # ... and the moment a chant is done
# The bar that shows how much life someone has left.
LIFE = (204, 52, 52)
LIFE_LOST = (62, 28, 36)
# While the player is alight, their life is shown in the colour of fire.
ON_FIRE = tuple(int(part) for part in fire(0.45))
ON_FIRE_LOST = (70, 36, 22)
BLEEDS = tuple(int(part) for part in blood(0.25))
# Day and night show on the normal map. The other views are charts of the
# world (height, temperature, rainfall) and keep their colours at any hour.
LIT_VIEW = "biome"
# A step on the world map takes hours. In the window the light does not jump
# to the new hour: it glides there. After this many seconds of real time it
# has covered about two thirds of the way; after three times as long it is there.
LIGHT_GLIDE_SECONDS = 0.25
# The light never moves faster than this many hours of the game in a second
# of real time. A player who runs over the map lets days go by in a second;
# without this limit day and night would flash like a stroboscope. With it,
# a whole day takes about five seconds to pass over the map.
LIGHT_HOURS_PER_SECOND = 5.0
# The weather on the map belongs to the same moment as the light, so clouds
# and showers move along while the hours glide by. Working the weather out
# takes a moment; it is done again for every half hour of the game that
# passes on screen, not for every minute.
WEATHER_EVERY_MINUTES = 30

# The "@" stands on the ground of its region. It is white, except on light
# ground such as snow and ice, where a white "@" would be invisible.
PLAYER_TEXT = (255, 255, 255)
PLAYER_TEXT_ON_LIGHT = (16, 16, 28)
LIGHT_GROUND = 140  # ground brighter than this (0 to 255) counts as light
LOOK_TEXT = (24, 10, 0)
LOOK_BACK = (255, 128, 40)

KEY_HELP = [
    "Arrows walk  . wait  Enter walk in",
    "Tab map view  N new world  M log",
    "? help  F1 tests  F3 dev info",
    "F11 fullscreen  Esc quit",
]
# On a local map the keys are not listed on the screen: they are in the help (see help_screen.py).
SKILLS_EDGE = " ? help  M log "  # in the bottom edge of the panel of the skills
YOU_STATES_SHOWN = 3  # what the player suffers from: this many lines fit under the bars
WHO_IS_NEXT = "Next"
# The signs of the skills on their tiles have the colour of their look.
FIREBALL_COLOUR = (255, 140, 50)
SWEEP_COLOUR = (210, 215, 230)
SHOT_COLOUR = (220, 200, 150)
POTION = "δ"  # a potion the player still has, next to the bar of their life
POTION_FULL = (150, 232, 132)
POTION_DRUNK = (52, 70, 56)
TARGET_TEXT = (255, 255, 255)
TARGET_BACK = (140, 30, 36)  # the ground under the monster the player aims at
GLOW_ON = "Red glow when you are hurt: on."
GLOW_OFF = "Red glow when you are hurt: off."
NUMBERS_ON = "Numbers at every blow: on."
NUMBERS_OFF = "Numbers at every blow: off."
COLOURS_ON = "Colours in messages: on."
COLOURS_OFF = "Colours in messages: off."
NO_LEAVING_IN_A_FIGHT = "You cannot leave during a fight."
# Aiming: the player moves a crosshair over the map and then shoots or throws at it.
CROSSBOW, FIREBALL = "crossbow", "fireball"
AIM_CROSSBOW = "Aim: arrows or Tab. F shoots."
AIM_FIREBALL = "Aim: arrows or Tab. 1 throws."
AIM_NO_MORE = "You lower your aim."
CROSSHAIR = "+"
AIM_CLEAR = (255, 226, 110)  # the crosshair and its line when the shot can be made
AIM_BLOCKED = (214, 60, 52)  # ... and when something is in the way or it is too far
AIM_BLAST = (255, 140, 40)  # the cells a ball of fire would burst on
AIM_LINE_STRENGTH, AIM_BLAST_STRENGTH = 0.3, 0.4
# How strongly the haze of a chant's reach colours the ground: next to the caster, and more at its edge.
REACH_HAZE, REACH_HAZE_EDGE = 0.07, 0.10
# The shadows of the trees follow the sun in this many steps of its way and its strength.
SUN_STEPS = 12
SUN_STAYS_MINUTES = 5  # and the look stays at least this many game minutes
PLAYTEST_HINT = "F1 opens the test list."
# Looking closer: the player moves a mark over the map and reads what lies there, without losing time.
LOOK_START = "Look: arrows or mouse. Esc stops."
LOOK_KEYS = " Arrows look  L/Esc stops "
LOOK_TEXT_COLOUR = (196, 192, 170)
LOOK_WIDTH, LOOK_ROWS = 32, 4  # the words about a cell fit in this many rows of this many characters
# Open ground that, inside a place with a story, tells the story of the place.
PLAIN_GROUND = frozenset(
    (Ground.GRASS, Ground.UNDERGROWTH, Ground.MOSS, Ground.FERNS, Ground.HEATHER, Ground.TALL_GRASS, Ground.PATH)
)
YOU_HAVE_FALLEN = ["You have fallen", "", "Enter: try again"]

# Which way each key walks, as (step east, step south).
_KEY = tcod.event.KeySym
MOVE_KEYS = {
    _KEY.UP: (0, -1), _KEY.DOWN: (0, 1), _KEY.LEFT: (-1, 0), _KEY.RIGHT: (1, 0),
    _KEY.KP_8: (0, -1), _KEY.KP_2: (0, 1), _KEY.KP_4: (-1, 0), _KEY.KP_6: (1, 0),
    _KEY.KP_7: (-1, -1), _KEY.KP_9: (1, -1), _KEY.KP_1: (-1, 1), _KEY.KP_3: (1, 1),
    # The same four diagonals for a keyboard without a number pad.
    _KEY.HOME: (-1, -1), _KEY.PAGEUP: (1, -1), _KEY.END: (-1, 1), _KEY.PAGEDOWN: (1, 1),
}  # fmt: skip
WAIT_KEYS = (_KEY.PERIOD, _KEY.KP_5)
ENTER_KEYS = (_KEY.RETURN, _KEY.KP_ENTER)
LEAVE_KEYS = (_KEY.BACKSPACE,)  # from a local map back to the world map
LOOK_UNDER_TREES_KEY = _KEY.V  # held down: the crowns of the trees are not drawn


class MapScreen:
    """Shows the game on the world map and passes on what the player does."""

    def __init__(
        self,
        seed: int = 1,
        view: str = "biome",
        soundscape: Soundscape | None = None,
        animate: bool = False,
        real_time: Callable[[], float] = time.monotonic,
        weather_number: int | None = None,
        copy_text: Callable[[str], bool] | None = None,
        playtest_folder: Path | None = None,
    ) -> None:
        """``soundscape`` is what makes the sound; left out, the screen is silent.

        ``animate`` is for the window, where the screen is drawn many times a
        second: the light then glides to a new hour. A screenshot is drawn
        once and shows the light of the moment at once. ``real_time`` tells
        the seconds that passed outside the game; tests pass their own.

        ``weather_number`` gives the first game fixed weather, for tests and
        pictures. Left out, every game has weather of its own (see weather.py).

        ``copy_text`` and ``playtest_folder`` are for the test list of the
        build (F1, see playtest_screen.py): how to put a text on the
        clipboard, and where its progress is kept.
        """
        self.view = view
        self.animate = animate
        self._real_time = real_time
        self.sound = SoundDirector(soundscape or SilentSoundscape())
        # The look of a fight on a local map: effects and what stays on the ground.
        self.combat_look = CombatLook(real_time)
        self._sound_problem_told: str | None = None
        # The test list of this build, and whether it is shown over the game.
        self.playtest = PlaytestScreen(folder=playtest_folder, copy_text=copy_text)
        self.playtest_open = False
        # The log of all messages, to read back (see message_log.py), and whether it is open.
        self.message_log = MessageLog()
        self.log_open = False
        self.message_colours = True  # a word that names a kind of harm has the colour of that kind
        self.help_open = False  # the help with all keys and skills (see help_screen.py), over the game
        self.dev_info = False  # F3: what a developer wants to know, loose over the map
        self.pointed_tile: int | None = None  # the tile of a skill the mouse is on, by its place (see hud.py)
        self.new_game(seed, weather_number)

    def new_game(self, seed: int, weather_number: int | None = None) -> None:
        """Start a new game in the world of a seed."""
        self.game = Game.new(seed, weather_number)
        self.game.tell(PLAYTEST_HINT)
        # The moment whose light is on the map, in minutes on the game clock.
        # It follows the real clock of the game (see ``_light_clock``).
        self._lit_minutes = float(self.game.clock.minutes)
        self._lit_at = self._real_time()
        self.sound.follow(self.game)  # the sound of where the journey begins
        self.combat_look.clear()
        self.combat_look.listen_to(self.game.events)
        # The look of the world that was drawn last, and what it was the look
        # of: the view and the day of the year (see ``_cells``).
        self._cells_drawn: tuple | None = None
        self._cells_are_of: tuple | None = None
        # The weather that was painted last, and the moment and piece of map
        # it belongs to (see ``_weather``).
        self._weather_painted: Weather | None = None
        self._weather_is_of: tuple | None = None
        # The region (or, on a local map, the cell) the mouse points at,
        # or None while the player walks.
        self.look: tuple[int, int] | None = None
        # What the player aims with (CROSSBOW or FIREBALL, None when not aiming) and the cell the crosshair is on.
        self.aiming: str | None = None
        self.crosshair: tuple[int, int] = (0, 0)
        # The birds that flew up and are still in the air, with the moment they began, and the map they belong to.
        self._flights: list = []
        self._flights_of = None
        # How many turns of watching are left (see ``watch``); 0 while the player does not watch.
        self.watching = 0
        # True while the player looks closer with L: ``look`` is then the cell they look at.
        self.looking = False
        # While the player holds V the crowns of the trees are not drawn: they look at the ground under them.
        self.crowns_hidden = False
        # Steps on a floating mat, as (x, y, real time): a ring runs out from each (see local_swamp.py).
        self._mat_steps: list[tuple[int, int, float]] = []
        self._mat_steps_seen: dict[int, tuple[int, int]] = {}
        # The local map whose look was worked out last, and that look (see ``_local_cells``).
        self._local_cells_of = None
        self._local_cells_drawn: tuple | None = None
        self.local_camera_x = 0
        self.local_camera_y = 0
        self.camera_x = camera_for(self.world.width, self.map_area.width, self.game.player_x)
        self.camera_y = camera_for(self.world.height, self.map_area.height, self.game.player_y)

    @property
    def world(self) -> World:
        return self.game.world

    @property
    def map_area(self) -> Rect:
        """The part of the screen that shows the map: on a local map it is one row higher than on the world map."""
        return LOCAL_MAP_AREA if self.game.on_local_map else MAP_AREA

    # ----- What the player can do -----

    def walk(self, step_x: int, step_y: int) -> None:
        """Try to walk one region (or one cell of a local map); the map scrolls along."""
        was_local = self.game.on_local_map
        self.game.step(step_x, step_y)
        self.look = None  # back to showing where the player stands
        if was_local and not self.game.on_local_map:
            self._back_on_world_map()
        self._follow_player()

    def enter(self) -> None:
        """Walk from the world map into the region the player stands in, if it can be entered."""
        if self.game.on_local_map:
            return
        self.game.enter_region()
        if self.game.on_local_map:
            local = self.game.local
            self.look = None
            self.local_camera_x = camera_for(local.width, self.map_area.width, self.game.local_x)
            self.local_camera_y = camera_for(local.height, self.map_area.height, self.game.local_y)

    def leave(self) -> None:
        """Go from the local map back to the world map, from wherever the player stands.

        It is the same as walking off the edge of the local map, without the
        walk. So it does not work in a fight: whoever wants to get away from
        a monster has to walk away from it.
        """
        if not self.game.on_local_map:
            return
        if self.game.in_a_fight:
            self.game.tell(NO_LEAVING_IN_A_FIGHT)
            return
        self.game.leave_region()
        self.look = None
        self._back_on_world_map()
        self._follow_player()

    def fire(self) -> None:
        """Shoot the crossbow at the monster the player aims at, or reload it when it is empty."""
        if not self.game.on_local_map:
            return
        self.look = None
        self.game.fire()
        self._follow_player()

    def throw_fireball(self) -> None:
        """Throw a ball of fire at the monster the player aims at."""
        if not self.game.on_local_map:
            return
        self.look = None
        self.game.throw_fireball()
        self._follow_player()

    def trigger(self, weapon: str) -> None:
        """The key of the crossbow or the ball of fire: first it raises the aim, then it shoots at the crosshair.

        The crosshair starts on the monster the player aimed at last, or on
        the nearest one that can be hit, so pressing the key twice shoots
        at once. An empty crossbow is reloaded and a ball that is not ready
        is told, without aiming.
        """
        game = self.game
        if not game.on_local_map or game.fallen:
            return
        self.look = None
        if (weapon == CROSSBOW and not game.hero.loaded) or (weapon == FIREBALL and game.fireball_ready_in > 0):
            self.aiming = None
            self.fire() if weapon == CROSSBOW else self.throw_fireball()
            return
        if self.aiming == weapon:
            self.aiming = None
            game.fire(self.crosshair) if weapon == CROSSBOW else game.throw_fireball(self.crosshair)
            self._follow_player()
            return
        if self.aiming is None:
            kind = game.hero.kind.shot if weapon == CROSSBOW else game.hero.kind.fireball
            within = game._within_reach_of(kind)
            seen = game.monsters_in_sight
            first = game.target if game.target in within else (within[0] if within else (seen[0] if seen else None))
            self.crosshair = first.place if first is not None else (game.local_x, game.local_y)
            if first is not None:
                game.target = first
        self.aiming = weapon
        game.tell(AIM_CROSSBOW if weapon == CROSSBOW else AIM_FIREBALL)

    def move_crosshair(self, step_x: int, step_y: int) -> None:
        """Move the crosshair one cell; it stays on the part of the map that is on the screen."""
        local = self.game.local
        area = self.map_area
        x = _keep_between(self.crosshair[0] + step_x, self.local_camera_x, self.local_camera_x + area.width - 1)
        y = _keep_between(self.crosshair[1] + step_y, self.local_camera_y, self.local_camera_y + area.height - 1)
        self.put_crosshair(_keep_between(x, 0, local.width - 1), _keep_between(y, 0, local.height - 1))

    def put_crosshair(self, x: int, y: int) -> None:
        """Put the crosshair on a cell. A monster in sight there is the one the player aims at."""
        self.crosshair = (x, y)
        there = [monster for monster in self.game.monsters_in_sight if monster.place == (x, y)]
        if there:
            self.game.target = there[0]

    def watch(self) -> None:
        """Keep still and watch: the turns go by one per frame, so the player sees the forest live.

        Up to WATCH_STEPS turns (ten minutes); any key stops it, and so does danger.
        """
        if self.game.can_watch():
            self.watching = WATCH_STEPS
            self.game.tell(YOU_WATCH)
            self.look = None

    def _watch_on(self) -> None:
        """One turn of the watch, if the player watches."""
        if self.watching <= 0:
            return
        self.watching -= 1
        if not self.game.watch_step():
            self.watching = 0
        self._follow_player()

    def start_looking(self) -> None:
        """Put the look mark on the player's own cell; the arrows and the mouse then move it."""
        game = self.game
        if not game.on_local_map or game.fallen:
            return
        self.aiming = None
        self.looking = True
        self.look = (game.local_x, game.local_y)
        game.tell(LOOK_START)

    def move_look(self, step_x: int, step_y: int) -> None:
        """Move the look mark one cell; it stays on the part of the map that is on the screen."""
        local = self.game.local
        x, y = self.look or (self.game.local_x, self.game.local_y)
        x = _keep_between(x + step_x, self.local_camera_x, self.local_camera_x + self.map_area.width - 1)
        y = _keep_between(y + step_y, self.local_camera_y, self.local_camera_y + self.map_area.height - 1)
        self.look = (_keep_between(x, 0, local.width - 1), _keep_between(y, 0, local.height - 1))

    def stop_looking(self) -> None:
        """Take the look mark away."""
        self.looking = False
        self.look = None

    def lower_aim(self) -> None:
        """Stop aiming without a shot."""
        if self.aiming is not None:
            self.aiming = None
            self.game.tell(AIM_NO_MORE)

    def sweep(self) -> None:
        """Swing the sword all the way round: it hits every monster next to the player."""
        if not self.game.on_local_map:
            return
        self.look = None
        self.game.sweep()
        self._follow_player()

    def drink(self) -> None:
        """Drink a healing potion, if there is one left and the player is hurt."""
        if not self.game.on_local_map:
            return
        self.look = None
        self.game.drink()
        self._follow_player()

    def aim_next(self) -> None:
        """Aim at the next monster in sight. The last panel shows it, and the map marks it."""
        if not self.game.on_local_map:
            return
        self.look = None
        target = self.game.aim_next()
        if self.aiming is not None and target is not None:
            self.crosshair = target.place

    def try_again(self) -> None:
        """After the player fell: start again on the same local map."""
        self.game.try_again()
        self.look = None
        local = self.game.local
        self.local_camera_x = camera_for(local.width, self.map_area.width, self.game.local_x)
        self.local_camera_y = camera_for(local.height, self.map_area.height, self.game.local_y)

    def switch_glow(self) -> None:
        """Turn the red glow along the edge of the map, when the player is hurt, on or off."""
        self.combat_look.glow = not self.combat_look.glow
        self.game.tell(GLOW_ON if self.combat_look.glow else GLOW_OFF)

    def switch_numbers(self) -> None:
        """Turn the numbers that show how much life a blow took on or off."""
        self.combat_look.numbers = not self.combat_look.numbers
        self.game.tell(NUMBERS_ON if self.combat_look.numbers else NUMBERS_OFF)

    def switch_colours(self) -> None:
        """Turn the colours of fire, blood and chants in the messages on or off."""
        self.message_colours = not self.message_colours
        self.game.tell(COLOURS_ON if self.message_colours else COLOURS_OFF)

    def _back_on_world_map(self) -> None:
        """After leaving a local map: the light jumps to the hour of now, no glide."""
        self._lit_minutes = float(self.game.clock.minutes)

    def wait(self) -> None:
        """Let an hour pass."""
        self.game.wait()
        self.look = None
        self._follow_player()

    def point_at(self, screen_x: int, screen_y: int) -> None:
        """Look at the region shown at a cell of the screen.

        Looking never scrolls the map: it would slide away under the mouse.
        """
        if not self.map_area.contains(screen_x, screen_y):
            self.look = None
            return
        local = self.game.local
        if local is not None:
            cell_x = screen_x - self.map_area.x + self.local_camera_x
            cell_y = screen_y - self.map_area.y + self.local_camera_y
            self.look = (cell_x, cell_y) if local.inside(cell_x, cell_y) else None
            return
        world_x = screen_x - self.map_area.x + self.camera_x
        world_y = screen_y - self.map_area.y + self.camera_y
        self.look = (
            _keep_between(world_x, 0, self.world.width - 1),
            _keep_between(world_y, 0, self.world.height - 1),
        )

    def scroll(self, step_y: int) -> None:
        """Slide the map north (negative) or south, to look further away.

        The next step brings the view back to the player.
        """
        if self.game.on_local_map:
            local = self.game.local
            last_camera = max(0, local.height - self.map_area.height)
            self.local_camera_y = _keep_between(self.local_camera_y + step_y, 0, last_camera)
            self.look = None
            return
        if self.world.height <= self.map_area.height:
            return  # the whole world is in view already
        last_camera = self.world.height - self.map_area.height
        self.camera_y = _keep_between(self.camera_y + step_y, 0, last_camera)
        self.look = None

    def next_view(self) -> None:
        """Switch to the next map view; after the last one comes the first."""
        self.view = VIEWS[(VIEWS.index(self.view) + 1) % len(VIEWS)]

    def is_written_in(self) -> bool:
        """True while the test list is open: what is typed then is text, and Esc closes the list.

        True while the player aims or reads the message log too, so that Esc
        lowers the aim or closes the log and does not close the game.
        """
        return self.playtest_open or self.log_open or self.help_open or self.aiming is not None or self.looking

    def handle_event(self, event: tcod.event.Event) -> None:
        """React to one key press or mouse action."""
        if self.watching and isinstance(event, tcod.event.KeyDown):
            self.watching = 0  # any key ends the watch
            return
        if self.playtest_open:
            # The test list is over the game: everything goes to the list until it closes.
            self.playtest_open = self.playtest.handle_event(event)
            return
        if isinstance(event, tcod.event.KeyDown) and event.sym == _KEY.F1:
            self.playtest_open = not event.repeat
            return
        if self.log_open:
            # The message log is over the game: the keys scroll it until it closes.
            self.log_open = self.message_log.handle_event(event, self.game.messages)
            return
        if self.help_open:
            self.help_open = help_screen.handle_event(event)
            return
        if help_screen.is_help_key(event):
            self.lower_aim()
            if self.looking:
                self.stop_looking()
            self.help_open = True
            return
        if isinstance(event, tcod.event.KeyDown) and event.sym == _KEY.F3 and not event.repeat:
            self.dev_info = not self.dev_info
            return
        if self._uses_tiles(event):
            return
        if isinstance(event, (tcod.event.KeyDown, tcod.event.KeyUp)) and event.sym == LOOK_UNDER_TREES_KEY:
            # Held, not switched: it takes no time, and the crowns are back the moment the key is let go.
            self.crowns_hidden = isinstance(event, tcod.event.KeyDown)
            return
        if isinstance(event, tcod.event.WindowEvent) and event.type == "WindowFocusLost":
            self.crowns_hidden = False  # the key may be let go while another window has it
        if isinstance(event, tcod.event.KeyDown) and event.sym == _KEY.M and not event.repeat:
            self.lower_aim()
            self.message_log.open()
            self.log_open = True
            return
        if self.aiming is not None and self._aims(event):
            return
        if self.looking and self._looks(event):
            return
        if isinstance(event, tcod.event.KeyDown):
            if self.game.fallen:
                # The player fell: the game waits until they choose to try again.
                if event.sym in ENTER_KEYS and not event.repeat:
                    self.try_again()
            elif event.sym in MOVE_KEYS:
                self.walk(*MOVE_KEYS[event.sym])
            elif event.sym in WAIT_KEYS:
                self.wait()
            elif event.repeat:
                return  # the keys below act once, not while they are held down
            elif event.sym in ENTER_KEYS:
                self.enter()
            elif self.game.on_local_map:
                # Leaving, and the two switches of the combat trial; the other keys below belong to the world map.
                if event.sym in LEAVE_KEYS:
                    self.leave()
                elif event.sym == _KEY.F:
                    self.trigger(CROSSBOW)
                elif event.sym == _KEY.TAB:
                    self.aim_next()
                elif event.sym == _KEY.N1:
                    self.trigger(FIREBALL)
                elif event.sym == _KEY.N2:
                    self.sweep()
                elif event.sym == _KEY.Q:
                    self.drink()
                elif event.sym == _KEY.G:
                    self.switch_glow()
                elif event.sym == _KEY.H:
                    self.switch_numbers()
                elif event.sym == _KEY.C:
                    self.switch_colours()
                elif event.sym == _KEY.L:
                    self.start_looking()
                elif event.sym == _KEY.W:
                    self.watch()
            elif event.sym == _KEY.TAB:
                self.next_view()
            elif event.sym == _KEY.N:
                self.new_game(self.world.seed + 1)
        elif isinstance(event, tcod.event.MouseMotion):
            # The window has already turned the mouse position into grid cells.
            self.point_at(int(event.position[0]), int(event.position[1]))
        elif isinstance(event, tcod.event.MouseWheel):
            self.scroll(-event.y * WHEEL_STEP)

    def _uses_tiles(self, event: tcod.event.Event) -> bool:
        """The mouse on the tiles of the skills: pointing at one tells what it does, a click uses it.

        Returns True when the event was used.
        """
        if not self.game.on_local_map:
            self.pointed_tile = None
            return False
        if isinstance(event, tcod.event.MouseMotion):
            self.pointed_tile = hud.tile_at(int(event.position[0]), int(event.position[1]))
            return False  # the map still hears of it: the look and the crosshair leave the map
        if isinstance(event, tcod.event.MouseButtonDown):
            index = hud.tile_at(int(event.position[0]), int(event.position[1]))
            if index is None:
                return False
            if event.button == tcod.event.MouseButton.LEFT:
                self.use_tile(index)
            return True
        return False

    def use_tile(self, index: int) -> None:
        """Do what the key of a tile does, as if it were pressed."""
        if self.game.fallen:
            return
        key = hud.TILE_KEYS[index]
        if self.looking:
            self.stop_looking()
        if key == "F":
            self.trigger(CROSSBOW)
        elif key == "1":
            self.trigger(FIREBALL)
        elif key == "2":
            self.lower_aim()
            self.sweep()

    def _aims(self, event: tcod.event.Event) -> bool:
        """While the player aims: the keys and the mouse move the crosshair. Returns True when the event was used."""
        if not self.game.on_local_map or self.game.fallen:
            self.aiming = None
            return False
        if isinstance(event, tcod.event.KeyDown):
            if event.sym in MOVE_KEYS:
                self.move_crosshair(*MOVE_KEYS[event.sym])
            elif event.sym in ENTER_KEYS and not event.repeat:
                self.trigger(self.aiming)
            elif event.sym in (_KEY.ESCAPE, *LEAVE_KEYS) and not event.repeat:
                self.lower_aim()
            elif event.sym in (_KEY.F, _KEY.N1, _KEY.TAB, _KEY.G, _KEY.H, _KEY.F1):
                return False  # these keep their own work while aiming
            else:
                self.lower_aim()  # any other act ends the aim, and is then done
                return False
            return True
        if isinstance(event, tcod.event.MouseMotion):
            cell_x = int(event.position[0]) - self.map_area.x + self.local_camera_x
            cell_y = int(event.position[1]) - self.map_area.y + self.local_camera_y
            on_map = self.map_area.contains(int(event.position[0]), int(event.position[1]))
            if on_map and self.game.local.inside(cell_x, cell_y):
                self.put_crosshair(cell_x, cell_y)
            return True
        if isinstance(event, tcod.event.MouseButtonDown):
            if event.button == tcod.event.MouseButton.LEFT:
                self.trigger(self.aiming)
            else:
                self.lower_aim()
            return True
        return False

    def _looks(self, event: tcod.event.Event) -> bool:
        """While the player looks closer: the keys and the mouse move the mark. Returns True when the event was used."""
        if not self.game.on_local_map or self.game.fallen:
            self.stop_looking()
            return False
        if isinstance(event, tcod.event.KeyDown):
            if event.sym in MOVE_KEYS:
                self.move_look(*MOVE_KEYS[event.sym])
            elif event.sym in (_KEY.L, _KEY.ESCAPE, *LEAVE_KEYS):
                if not event.repeat:
                    self.stop_looking()
            elif event.sym in (_KEY.F1, _KEY.F11):
                return False
            else:
                self.stop_looking()  # any other act ends the look, and is then done
                return False
            return True
        if isinstance(event, tcod.event.MouseMotion):
            screen_x, screen_y = int(event.position[0]), int(event.position[1])
            cell_x = screen_x - self.map_area.x + self.local_camera_x
            cell_y = screen_y - self.map_area.y + self.local_camera_y
            if self.map_area.contains(screen_x, screen_y) and self.game.local.inside(cell_x, cell_y):
                self.look = (cell_x, cell_y)
            return True
        if isinstance(event, tcod.event.MouseButtonDown):
            if event.button != tcod.event.MouseButton.LEFT:
                self.stop_looking()
            return True
        return False

    def _follow_player(self) -> None:
        game = self.game
        if game.local is not None:
            local = game.local
            self.local_camera_x = _scrolled(
                self.local_camera_x, game.local_x, local.width, self.map_area.width, LOCAL_SCROLL_MARGIN
            )
            self.local_camera_y = _scrolled(
                self.local_camera_y, game.local_y, local.height, self.map_area.height, LOCAL_SCROLL_MARGIN
            )
            return
        self.camera_x = _scrolled(self.camera_x, game.player_x, self.world.width, self.map_area.width)
        self.camera_y = _scrolled(self.camera_y, game.player_y, self.world.height, self.map_area.height)

    # ----- Drawing -----

    def draw(self, console: tcod.console.Console) -> None:
        """Fill the console with the map and the bar below it."""
        if self.playtest_open:
            self.playtest.draw(console)
            return
        self._watch_on()
        console.clear(bg=BACKGROUND)
        self._tell_sound_problem()
        if self.game.on_local_map:
            self._draw_local_map(console)
            self._draw_messages(console)
            self._draw_corner(console)
            self._draw_who_is_next(console)
            self._draw_you(console)
            self._draw_skills(console)
            self._draw_right_panel(console)
        else:
            self._draw_world_map(console)
            self._draw_messages(console)
            self._draw_lines(console, JOURNEY_PANEL, "JOURNEY", self._journey_lines())
            draw_panel(console, KEYS_PANEL, "KEYS")
            inner = KEYS_PANEL.inner
            for row, line in enumerate(KEY_HELP):
                console.print(inner.x + 1, inner.y + 1 + row, line[: inner.width - 2], fg=DIM)
            title = "LOOKING AT" if self.look is not None else "LOCATION"
            self._draw_lines(console, LOCATION_PANEL, title, self._location_lines())
        if self.game.fallen:
            self._draw_fallen(console)
        if self.dev_info:
            self._draw_dev_info(console)
        if self.log_open:
            self.message_log.draw(console, self.game.messages, self.message_colours)
        if self.help_open:
            help_screen.draw(console, self.game.on_local_map, self._skills_for_help())

    def _draw_local_map(self, console: tcod.console.Console) -> None:
        """Draw the region the player walks in, up close: its season, weather, light and sight."""
        game, area = self.game, self.map_area
        local = game.local
        draw_local(
            console, local, self._local_cells(), self.local_camera_x, self.local_camera_y,
            area.x, area.y, area.width, area.height, see_through_at=(game.local_x, game.local_y),
            no_crowns=self.crowns_hidden,
        )  # fmt: skip
        swamp = local.character in SWAMP_CHARACTERS
        covered = self._paint_swamp(console) if swamp else None
        self._paint_water(console, covered)
        # Blood belongs to the ground: it gets the weather and the light of the ground.
        self.combat_look.paint_stains(
            console, local, (game.local_x, game.local_y), self.local_camera_x, self.local_camera_y,
            area.x, area.y, area.width, area.height,
        )  # fmt: skip
        # First the weather, then the light: at night the rain is dark too.
        frame = self._weather_frame()
        jungle = local.character in TROPICAL_CHARACTERS  # the swamp has the drips and the night lights too
        before_the_rain = console.rgb.copy() if jungle else None
        weather = paint_local_weather(
            console, self.world, local, game.weather_here, self.local_camera_x,
            self.local_camera_y, area.x, area.y, area.width, area.height, frame,
            wetness=game.wetness_here,
        )  # fmt: skip
        if jungle:
            # Under the roof of a jungle the rain only drips; in a cloud forest the cloud hangs in the trees.
            drips_only(
                console, before_the_rain, local, self.local_camera_x, self.local_camera_y,
                area.x, area.y, area.width, area.height,
            )  # fmt: skip
            paint_cloud(console, local, self.local_camera_x, self.local_camera_y, area.x, area.y, area.width, area.height)
        # A monster a ball of fire is still flying to is shown where the ball will find it, by the look of the ball.
        held = self.combat_look.held()
        monsters = [monster for monster in game.monsters_in_sight if monster not in held]
        # The fires that burn, and whoever in sight is alight: they light the dark, and get their flames below.
        fires = [(fire.centre, fire.cells) for fire in game.fires]
        alight = [creature.place for creature in (game.hero, *monsters) if creature.burning]
        campfires = [local.camp] if local.camp is not None else []
        light_local(
            console, self.world, local, game.local_visible, (game.local_x, game.local_y),
            self.local_camera_x, self.local_camera_y, area.x, area.y, area.width, area.height,
            game.clock, self.combat_look.lights(fires, alight, campfires), sight=game.sight_here,
        )  # fmt: skip
        if jungle:
            # At night the fungi glow and the fireflies blink: they show in the dark.
            paint_night_life(
                console, local, game.local_visible, game.daylight_here, self.local_camera_x, self.local_camera_y,
                area.x, area.y, area.width, area.height, self._real_time() if self.animate else 0.0,
            )  # fmt: skip
        if local.character in MANGROVE_CHARACTERS:
            # At night the water of a mangrove glows where it is stirred, and fireflies blink along the creeks.
            seconds = self._real_time() if self.animate else 0.0
            for paint, *more in ((paint_sea_sparkle, game.wakes()), (paint_fireflies,)):
                paint(
                    console, local, *more, game.local_visible, game.daylight_here, self.local_camera_x,
                    self.local_camera_y, area.x, area.y, area.width, area.height, seconds,
                )  # fmt: skip
        if swamp:
            # Over the water of a swamp pale wisps wander at night; they shun the player and seek the dead.
            seconds = self._real_time() if self.animate else 0.0
            bodies = [corpse.place for corpse in game.corpses if local.explored[corpse.place]]
            paint_wisps(
                console, local, wisps_of(local, game.hero.place, bodies, seconds), game.hero.place,
                game.daylight_here, self.local_camera_x, self.local_camera_y, area.x, area.y, area.width, area.height,
            )  # fmt: skip
        paint_local_sky_lights(
            console, self.world, weather, self.local_camera_x, self.local_camera_y,
            area.x, area.y, frame, flashes=self.animate,
        )  # fmt: skip
        # A monster that is dying right now is still drawn by the look of its death.
        falling = self.combat_look.still_falling()
        draw_corpses(
            console, [corpse for corpse in game.corpses if corpse.place not in falling],
            game.local.explored, game.local_visible,
            self.local_camera_x, self.local_camera_y, area.x, area.y, area.width, area.height,
        )  # fmt: skip
        self._paint_wildlife(console)
        draw_creatures(
            console, monsters, self.local_camera_x, self.local_camera_y,
            area.x, area.y, area.width, area.height,
        )  # fmt: skip
        target = game.target_in_sight
        if target is not None and target not in held:
            # The monster the player aims at stands on a ground of its own.
            cell = self._on_local_screen(*target.place)
            if cell is not None:
                console.rgb["bg"][cell][:3] = TARGET_BACK
        if self.look is not None:
            self._mark_look(console, self._on_local_screen(*self.look))
        if self.aiming is not None:
            self._draw_aim(console)
        self._put_player(console, self._on_local_screen(game.local_x, game.local_y))
        figures = {game.hero.place} | {monster.place for monster in monsters} | set(held.values())
        canvas = Canvas(
            console, game.local_visible, figures, self.local_camera_x, self.local_camera_y,
            area.x, area.y, area.width, area.height,
        )  # fmt: skip
        self.combat_look.paint_fires(canvas, fires, alight, campfires)
        self.combat_look.paint_bleeding(
            canvas, [creature.place for creature in (game.hero, *monsters) if creature.bleeding]
        )
        # The ground warns of every heavy blow that is on its way.
        self.combat_look.paint_warnings(
            canvas, [(blow.cells, game.actions_before(blow), blow.attacker.place) for blow in game.raised]
        )
        # A ring around whoever chants shows how far the chant is.
        now = game.timeline.now
        for chant in game.chants_in_sight:
            if chant.caster not in held:
                self._draw_reach(console, chant.caster.place, chant.spell.reach, spell_colours(chant.spell.name)(0.6))
        self.combat_look.paint_chants(
            canvas,
            [
                (chant.caster.place, chant.spell.name, chant.part_done(now), game.actions_before(chant))
                for chant in game.chants_in_sight
                if chant.caster not in held
            ],
        )
        self.combat_look.paint_spelled(
            canvas,
            [
                (creature, spell.name, beats(game.spell_left(creature, spell)))
                for creature in (game.hero, *monsters)
                for spell in creature.under
            ],
        )
        self.combat_look.paint(canvas)
        self.combat_look.paint_glow(console, area.x, area.y, area.width, area.height)

    def _paint_wildlife(self, console: tcod.console.Console) -> None:
        """The animals in sight, the crows that circle and the birds that fly up (see local_wildlife.py)."""
        game, area, wild = self.game, self.map_area, self.game.wildlife
        if wild is None:
            return
        seconds = self._real_time()
        if self._flights_of is not wild:
            self._flights_of, self._flights = wild, []
        known = {flight.number for flight, _ in self._flights}
        for flight in wild.flights:
            if flight.number not in known:
                # In a picture that does not move, the birds are shown just after they flew up.
                self._flights.append((flight, seconds if self.animate else seconds - STILL_AT))
        self._flights = [(flight, began) for flight, began in self._flights if seconds - began <= FLIGHT_SECONDS]
        if wild.crabs:
            # The fiddler crabs that are still out, on the bare mud; where anything moved, the mud lies empty.
            paint_crabs(
                console, game.local, wild.roosts, game.local_visible, self.local_camera_x, self.local_camera_y,
                area.x, area.y, area.width, area.height,
            )  # fmt: skip
        if wild.frogs:
            # The frogs do not fly up: they fall silent. Those still calling are heard and shown.
            paint_frogs(
                console, game.local, wild.roosts, game.local_visible, self.local_camera_x, self.local_camera_y,
                area.x, area.y, area.width, area.height, seconds if self.animate else 0.0,
            )  # fmt: skip
        paint_wildlife(
            console, wild.animals, wild.circles_now(game.part_of_day), wild.carcasses, game.part_of_day,
            [] if wild.frogs or wild.crabs else self._flights, game.local_visible,
            self.local_camera_x, self.local_camera_y, area.x, area.y, area.width, area.height, seconds,
        )  # fmt: skip

    def _paint_swamp(self, console: tcod.console.Console) -> np.ndarray:
        """What moves in a swamp, under the light: duckweed, gas, papyrus, the mat (see local_swamp.py).

        Returns where duckweed lies on the screen: the water there does not ripple.
        """
        game, area = self.game, self.map_area
        local = game.local
        seconds = self._real_time() if self.animate else 0.0
        place = (self.local_camera_x, self.local_camera_y, area.x, area.y, area.width, area.height)
        shows = ground_shows(
            local, self._local_cells(), self.local_camera_x, self.local_camera_y, area.width, area.height,
            see_through_at=(game.local_x, game.local_y), no_crowns=self.crowns_hidden,
        )  # fmt: skip
        covered = paint_duckweed(console, local, shows, game.depth_shows(), game.torn_open(), *place, seconds)
        sway_papyrus(console, local, shows, float(game.weather_here.wind_speed[0, 0]), *place, seconds)
        # Every step on a floating mat sends a ring out over it.
        now = self._real_time()
        for creature in (game.hero, *game.monsters_in_sight):
            if self._mat_steps_seen.get(id(creature)) != creature.place:
                self._mat_steps_seen[id(creature)] = creature.place
                self._mat_steps.append((*creature.place, now))
        self._mat_steps = [step for step in self._mat_steps if now - step[2] < RING_SECONDS]
        quake_mat(console, local, shows, self._mat_steps if self.animate else [], *place, now)
        paint_gas(console, local, game.vents_left, game.local_visible, *place, seconds)
        return covered

    def _paint_water(self, console: tcod.console.Console, covered: np.ndarray | None = None) -> None:
        """The water flows, foams and glints, and mist rises from it at dawn (see local_water.py)."""
        game, area = self.game, self.map_area
        local = game.local
        weather = game.weather_here
        day = daylight_now(self.world, local.region_x, local.region_y, game.clock)
        paint_water(
            console, local, self.local_camera_x, self.local_camera_y, area.x, area.y, area.width, area.height,
            seconds=self._real_time(), moving=self.animate, frozen=self._local_season.frozen,
            sun_strength=self._local_sun.strength * (1.0 - float(weather.cloud[0, 0])),
            hours_after_sunrise=game.clock.hours - day.sunrise, weather_mist=float(weather.mist[0, 0]),
            wind_speed=float(weather.wind_speed[0, 0]), raining=float(weather.rain[0, 0]) > 0.05,
            wind_east=bool(weather.wind_east[0, 0]), visible=game.local_visible, covered=covered,
        )  # fmt: skip

    def _local_cells(self) -> tuple:
        """The look of the whole local map in this season and this light, worked out once and kept.

        It is worked out again for another map, when the season has changed
        enough to see (see ``season_of_region``), or when the sun has moved
        enough to see: working it out takes a moment, so not at every step.
        """
        game = self.game
        local = game.local
        season = season_of_region(self.world, local.region_x, local.region_y, game.clock.year_phase_today)
        sun = sun_at(
            self.world, local.region_x, local.region_y, game.clock, float(game.weather_here.cloud[0, 0])
        )
        # The sun in steps too small to see: the look stays until it is a step further.
        light = (
            round(sun.away[0] * SUN_STEPS), round(sun.away[1] * SUN_STEPS), round(sun.length * 4.0),
            round(sun.strength * SUN_STEPS), round(sun.moon * SUN_STEPS),
        )  # fmt: skip
        self._local_season, self._local_sun = season, sun  # the water needs them too (see _paint_water)
        kept = self._local_cells_of
        minutes = game.clock.minutes
        moved = kept is not None and kept[2] != light and abs(minutes - kept[3]) >= SUN_STAYS_MINUTES
        if kept is None or kept[0] is not local or kept[1] != season or moved:
            self._local_cells_drawn = local_cells(local, season, sun)
            self._local_cells_of = (local, season, light, minutes)
        return self._local_cells_drawn

    def _draw_reach(self, console: tcod.console.Console, centre: tuple[int, int], reach: int, colour: tuple) -> None:
        """Show how far a chant carries: a soft haze over the ground within its reach, on the cells the player sees.

        The haze is a little stronger towards its edge, so the end of the reach can be told.
        """
        game, area = self.game, self.map_area
        xs = (np.arange(area.width) + self.local_camera_x)[:, np.newaxis]
        ys = (np.arange(area.height) + self.local_camera_y)[np.newaxis, :]
        distance = np.hypot(xs - centre[0], ys - centre[1])
        within = distance <= reach + 0.5
        inside = (xs < game.local.width) & (ys < game.local.height)
        seen = np.zeros(within.shape, dtype=bool)
        width = min(area.width, game.local.width - self.local_camera_x)
        height = min(area.height, game.local.height - self.local_camera_y)
        seen[:width, :height] = game.local_visible[
            self.local_camera_x : self.local_camera_x + width, self.local_camera_y : self.local_camera_y + height
        ]
        haze = REACH_HAZE + REACH_HAZE_EDGE * np.clip(distance / reach, 0.0, 1.0) ** 3
        strength = (within & inside & seen) * haze
        back = console.rgb["bg"][area.x : area.x + area.width, area.y : area.y + area.height]
        tinted = back[..., :3].astype(float)
        tinted += (np.array(colour[:3], dtype=float) - tinted) * strength[..., np.newaxis]
        back[..., :3] = np.round(tinted)

    def _draw_aim(self, console: tcod.console.Console) -> None:
        """Show where the player aims: the line of the shot, where it lands, and the crosshair."""
        game = self.game
        weapon = game.hero.kind.shot if self.aiming == CROSSBOW else game.hero.kind.fireball
        lands = game.lands_at(weapon, self.crosshair)
        colour = np.array(AIM_CLEAR if lands is not None else AIM_BLOCKED, dtype=float)

        def tint(place: tuple[int, int], towards: np.ndarray, strength: float) -> None:
            cell = self._on_local_screen(*place)
            if cell is not None:
                back = console.rgb["bg"][cell][:3].astype(float)
                console.rgb["bg"][cell][:3] = np.round(back + (towards - back) * strength)

        if lands is not None and self.aiming == FIREBALL:
            for place in cells_of_blast(lands):
                if game.local.inside(*place) and game.local.can_stand(*place):
                    tint(place, np.array(AIM_BLAST, dtype=float), AIM_BLAST_STRENGTH)
        for place in cells_between(game.hero.place, self.crosshair)[:-1]:
            tint(place, colour, AIM_LINE_STRENGTH)
            if lands == place:
                break  # someone stands in the way: the shot ends there
        cell = self._on_local_screen(*self.crosshair)
        if cell is not None:
            console.rgb["bg"][cell][:3] = colour
            if game.creature_at(*self.crosshair) is None or not game.local_visible[self.crosshair]:
                console.rgb["ch"][cell] = ord(CROSSHAIR)
            console.rgb["fg"][cell][:3] = LOOK_TEXT

    def _on_local_screen(self, cell_x: int, cell_y: int) -> tuple[int, int] | None:
        """Return the cell of the screen that shows a cell of the local map, if it is in view."""
        screen_x = self.map_area.x + cell_x - self.local_camera_x
        screen_y = self.map_area.y + cell_y - self.local_camera_y
        return (screen_x, screen_y) if self.map_area.contains(screen_x, screen_y) else None

    def _draw_world_map(self, console: tcod.console.Console) -> None:
        """Draw the world map, with its season, weather and the light of the moment."""
        area = self.map_area
        # The season shows in the normal map only, also in the ice beyond its edge.
        season = self.game.clock.year_phase_today if self.view == LIT_VIEW else None
        draw_world(
            console, self.world, self.camera_x, self.camera_y,
            area.x, area.y, area.width, area.height, self.view, self._cells(), season,
        )  # fmt: skip
        if self.view == LIT_VIEW:
            moment = self._light_clock()
            weather, frame = self._weather(moment), self._weather_frame()
            # First the weather, then the light: at night the rain is dark too.
            paint_weather(
                console, self.world, weather, self.camera_x, self.camera_y,
                area.x, area.y, area.width, area.height, frame,
            )  # fmt: skip
            light_the_map(
                console, self.world, self.camera_x, self.camera_y,
                area.x, area.y, area.width, area.height, moment,
            )  # fmt: skip
            # The northern lights and lightning are lights of their own: they
            # come after the light of day and night, and are bright in the dark.
            paint_aurora(
                console, self.world, weather, self.camera_x, self.camera_y,
                area.x, area.y, area.width, area.height, frame,
            )  # fmt: skip
            if self.animate:
                # A screenshot is one moment and shows a thunderstorm without a flash.
                paint_lightning(
                    console, weather, area.x, area.y, area.width, area.height, frame
                )
        self._draw_look(console)
        self._draw_player(console)

    def _tell_sound_problem(self) -> None:
        """Say once, in the messages, why there is no sound (if there should be)."""
        problem = self.sound.soundscape.problem
        if problem and problem != self._sound_problem_told:
            self._sound_problem_told = problem
            self.game.tell(f"No sound: {problem}.")

    def _light_clock(self) -> Clock:
        """Return the moment whose light the map shows now.

        That is the time of the game, except just after a turn in the window:
        then the light is still on its way from the hour it was to the hour
        it has become. Every frame it covers a share of what is left, so it
        starts fast and arrives gently.

        The light only moves forward and has a top speed. When the player
        runs over the map and days go by in a second, it does not flash
        through every one of them: whole days that it is behind are skipped,
        and what is left passes as one calm, speeded-up day.
        """
        now = self._real_time()
        passed, self._lit_at = now - self._lit_at, now
        clock = self.game.clock.minutes
        behind = clock - self._lit_minutes
        if not self.animate or behind < 1.0:
            self._lit_minutes = float(clock)
        else:
            behind %= MINUTES_PER_DAY  # the same hour of an earlier day looks the same
            glide = behind * (1.0 - math.exp(-passed / LIGHT_GLIDE_SECONDS))
            top_speed = LIGHT_HOURS_PER_SECOND * MINUTES_PER_HOUR * passed
            self._lit_minutes = clock - behind + min(glide, top_speed)
        return Clock(round(self._lit_minutes))

    def _weather(self, moment: Clock) -> Weather:
        """Return the weather over the piece of map in view, at the moment the map shows.

        Like the look of the world, the answer is kept until it is another
        moment or another piece of map.
        """
        game = self.game
        minutes = moment.minutes // WEATHER_EVERY_MINUTES * WEATHER_EVERY_MINUTES
        asked = (minutes, self.camera_x, self.camera_y, game.clock.day_of_year, game.weather_number)
        if self._weather_is_of != asked:
            self._weather_painted = weather_at(
                game.world_now, game.weather_number, minutes / MINUTES_PER_HOUR,
                game.clock.year_phase_today,
                self.camera_x, self.camera_y, self.map_area.width, self.map_area.height,
            )  # fmt: skip
            self._weather_is_of = asked
        return self._weather_painted

    def _weather_frame(self) -> int:
        """Return how far the animation of the weather is: rain falls in real time.

        A screenshot is one moment: its rain always stands still at frame 0.
        """
        if not self.animate:
            return 0
        return int(self._real_time() * WEATHER_FRAMES_PER_SECOND)

    def _cells(self) -> tuple:
        """Return the look of the whole world in the current view, in this season.

        Working it out takes a moment, and the screen is drawn 30 times a
        second, so the answer is kept. The normal map changes with the
        season, a little every day; the chart views never change.
        """
        day = self.game.clock.day_of_year if self.view == LIT_VIEW else None
        if self._cells_are_of != (self.view, day):
            year_phase = None if day is None else self.game.clock.year_phase_today
            self._cells_drawn = terrain_cells(self.world, self.view, year_phase)
            self._cells_are_of = (self.view, day)
        return self._cells_drawn

    def _on_screen(self, world_x: int, world_y: int) -> tuple[int, int] | None:
        """Return the cell of the screen that shows a region, if it is in view."""
        screen_x = self.map_area.x + world_x - self.camera_x
        screen_y = self.map_area.y + world_y - self.camera_y
        return (screen_x, screen_y) if self.map_area.contains(screen_x, screen_y) else None

    def _draw_player(self, console: tcod.console.Console) -> None:
        self._put_player(console, self._on_screen(self.game.player_x, self.game.player_y))

    @staticmethod
    def _put_player(console: tcod.console.Console, cell: tuple[int, int] | None) -> None:
        """Put the "@" in a cell of the screen, in the colour that shows best on its ground."""
        if cell is None:
            return
        # Leave the ground as it is and pick the colour that shows best on it.
        red, green, blue = (int(value) for value in console.rgb["bg"][cell])
        brightness = 0.30 * red + 0.59 * green + 0.11 * blue
        colour = PLAYER_TEXT_ON_LIGHT if brightness > LIGHT_GROUND else PLAYER_TEXT
        console.rgb["ch"][cell] = ord("@")
        console.rgb["fg"][cell] = colour

    def _draw_look(self, console: tcod.console.Console) -> None:
        """Mark the region the mouse points at, keeping its character readable."""
        if self.look is not None:
            self._mark_look(console, self._on_screen(*self.look))

    @staticmethod
    def _mark_look(console: tcod.console.Console, cell: tuple[int, int] | None) -> None:
        if cell is not None:
            console.rgb["fg"][cell] = LOOK_TEXT
            console.rgb["bg"][cell] = LOOK_BACK

    def _journey_lines(self) -> list[str]:
        """The first panel of the world map: the day, the hour and the weather. The rest is behind F3."""
        game = self.game
        return [
            game.clock.describe_date(),
            f"{game.clock.describe_time()}  {game.part_of_day}",
            game.weather_in_words,
        ]

    def _dev_lines(self) -> list[str]:
        """What a developer wants to know and a player does not need: shown with F3."""
        game, world = self.game, self.world
        lines = [f"Seed {world.seed}", f"Turn {game.turn}"]
        if game.on_local_map:
            local = game.local
            x, y = self.look or (game.local_x, game.local_y)
            return lines + [f"Region {local.region_x}, {local.region_y}", f"Cell {x}, {y}"]
        x, y = self.look or (game.player_x, game.player_y)
        return lines + [
            f"{world.width} x {world.height} regions",
            f"View: {self.view}",
            f"Region {x}, {y}",
            f"Height {float(game.world_now.elevation[x, y]):+.2f}",
        ]

    def _draw_dev_info(self, console: tcod.console.Console) -> None:
        """The developer lines, loose over the top left of the map."""
        lines = [(line, DIM) for line in self._dev_lines()]
        width = max(len(line) for line, _ in lines) + 2
        hud.draw_loose_lines(console, self.map_area.x + width, self.map_area.y, lines, left_aligned=True)

    def _draw_you(self, console: tcod.console.Console) -> None:
        """The first panel of a local map is about the player: their life, their potions and what they suffer from.

        The row under the bar of their life is kept for a second bar, such as
        mana, once the game has one.
        """
        hero = self.game.hero
        part = max(0, hero.life) / hero.kind.life
        frame_colour, title_colour = FRAME, TITLE
        full, lost = (ON_FIRE, ON_FIRE_LOST) if hero.burning else (LIFE, LIFE_LOST)
        if 0 < part < hud.LOW_LIFE and not hero.burning:
            # Little life left: the bar and the frame of the panel beat slowly between dark and light red.
            light = hud.pulse(self._real_time())
            full = hud.mix(hud.LOW_LIFE_DARK, hud.LOW_LIFE_LIGHT, light)
            frame_colour = hud.mix(FRAME, hud.LOW_LIFE_FRAME, light)
            title_colour = hud.mix(TITLE, hud.LOW_LIFE_LIGHT, light)
        rect = hud.YOU_PANEL
        console.draw_frame(rect.x, rect.y, rect.width, rect.height, fg=frame_colour, bg=BACKGROUND)
        console.print(rect.x + 2, rect.y, " YOU ", fg=title_colour, bg=BACKGROUND)
        x, y = rect.x + 1, rect.y + 2
        # Next to the bar of their life stand the potions that can fill it again: one sign for each
        # the player set out with, bright while it is still there.
        carried = hero.kind.potions.carried if hero.kind.potions else 0
        width = rect.width - 2 - (carried + 1 if carried else 0)
        amount = f"{max(0, hero.life)}/{hero.kind.life}"
        hud.draw_bar_with_words(console, x, y, width, part, full, lost, "Life", amount)
        for number in range(carried):
            colour = POTION_FULL if number < hero.potions else POTION_DRUNK
            console.print(x + width + 1 + number, y, POTION, fg=colour)
        for row, (line, colour) in enumerate(self._states_of_you()[:YOU_STATES_SHOWN]):
            console.print(x + 1, y + 3 + row, line[: rect.width - 4], fg=colour)

    def _states_of_you(self) -> list[tuple[str, tuple[int, int, int]]]:
        """What the player suffers from or is under, each with its colour: "Burning", "Bleeding 3", "Slowed 2.5"."""
        game, hero = self.game, self.game.hero
        states = [(self._under(hero, spell), _spell_colour(spell)) for spell in hero.under]
        if hero.burning:
            states.append(("Burning", ON_FIRE))
        if hero.bleeding:
            states.append((f"Bleeding {hero.bleeding}", BLEEDS))
        if game.leeches:
            states.append(("Leeches", BLEEDS))
        return states

    def _skill_tiles(self) -> list[hud.Tile]:
        """The ten tiles of the skills: 1 to 9, and F for the weapon the player shoots with."""
        game, hero = self.game, self.game.hero
        tiles = {key: hud.Tile(key) for key in hud.TILE_KEYS}
        fireball, sweep, shot = hero.kind.fireball, hero.kind.sweep, hero.kind.shot
        if fireball is not None:
            tiles["1"] = hud.Tile(
                "1", "Fireball", "☼", FIREBALL_COLOUR,
                left=beats(game.fireball_ready_in), takes=beats(fireball.recover_ticks),
                about=(
                    f"Bursts on 3x3 cells: {fireball.damage[0]}-{fireball.damage[1]} harm,"
                    f" and the ground burns {beats(fireball.burns_ticks):g} beats."
                ),
                facts=[
                    f"Costs {beats(fireball.cast_ticks):g}  Reach {fireball.reach}",
                    f"Back after {beats(fireball.recover_ticks):g} beats",
                ],
            )  # fmt: skip
        if sweep is not None:
            tiles["2"] = hud.Tile(
                "2", "Sweep", "Θ", SWEEP_COLOUR,
                about=(
                    f"Hits everyone next to you: {sweep.damage[0]}-{sweep.damage[1]} harm,"
                    f" and they bleed {sweep.bleeds_for} beats."
                ),
                facts=[f"Costs {beats(sweep.ticks):g}"],
            )  # fmt: skip
        if shot is not None:
            tiles["F"] = hud.Tile(
                "F", shot.weapon.capitalize(), "→", SHOT_COLOUR, word="" if hero.loaded else "Reload",
                about=(
                    f"Shoots: {shot.damage[0]}-{shot.damage[1]} harm. Then it is empty,"
                    f" and F reloads it in {beats(shot.reload_ticks):g} beats."
                ),
                facts=[f"Costs {beats(shot.shoot_ticks):g}  Reach {shot.reach}"],
            )  # fmt: skip
        return [tiles[key] for key in hud.TILE_KEYS]

    def _skills_for_help(self) -> list[help_screen.Skill]:
        """The skills for the help screen: key, name and what it does."""
        if not self.game.on_local_map:
            return []
        return [(tile.key, tile.name, tile.about, tile.facts) for tile in self._skill_tiles() if not tile.empty]

    def _draw_skills(self, console: tcod.console.Console) -> None:
        """The middle panel: the tiles of the skills. While the player looks closer it tells what lies there."""
        if self.looking and self.look is not None:
            self._draw_look_closer(console)
            return
        draw_panel(console, hud.SKILLS_PANEL, "SKILLS")
        aims_with = {FIREBALL: "1", CROSSBOW: "F"}.get(self.aiming)
        for index, tile in enumerate(self._skill_tiles()):
            pointed_at = index == self.pointed_tile and not tile.empty
            hud.draw_tile(console, index, tile, aiming=tile.key == aims_with, pointed_at=pointed_at)
        hud.print_in_edge(console, hud.SKILLS_PANEL, SKILLS_EDGE)

    def _draw_right_panel(self, console: tcod.console.Console) -> None:
        """The last panel: what a skill does while the mouse is on its tile; else the monster or the cell shown."""
        tiles = self._skill_tiles()
        if self.pointed_tile is not None and self.aiming is None and not tiles[self.pointed_tile].empty:
            tile = tiles[self.pointed_tile]
            draw_panel(console, hud.TARGET_PANEL, tile.name.upper())
            inner = hud.TARGET_PANEL.inner
            lines = [(line, TEXT) for line in textwrap.wrap(tile.about, inner.width - 2)]
            lines += [(fact, hud.BEATS_COLOUR if fact.startswith("Back after") else DIM) for fact in tile.facts]
            for row, (line, colour) in enumerate(lines[: inner.height - 1]):
                console.print(inner.x + 1, inner.y + 1 + row, line[: inner.width - 2], fg=colour)
            return
        monster = self._monster_shown()
        if monster is not None:
            self._draw_monster(console, "LOOKING AT" if self.look is not None else "TARGET", monster)
            return
        title = "LOOKING AT" if self.look is not None else "LOCATION"
        self._draw_lines(console, hud.TARGET_PANEL, title, self._location_lines())

    def _draw_corner(self, console: tcod.console.Console) -> None:
        """Loose over the top right of a local map: the kind of land, the date, the hour and the weather.

        When the player stands under it, it moves to the bottom right.
        """
        game, area = self.game, self.map_area
        lines = [
            (CHARACTER_NAMES[Character(game.local.character)], TITLE),
            (game.clock.describe_date(), DIM),
            (f"{game.clock.describe_time()}  {game.part_of_day}", TEXT),
            (game.weather_in_words, DIM),
        ]
        width = max(len(line) for line, _ in lines) + 2
        y = area.y
        if self._player_is_under(Rect(area.x + area.width - width, area.y, width, len(lines))):
            y = area.y + area.height - len(lines) - 1
        hud.draw_loose_lines(console, area.x + area.width, y, lines)

    def _under(self, creature: Creature, spell: Spell) -> str:
        """What a panel says of a creature under a spell, and for how many more beats: "Slowed 4.5"."""
        return f"{spell.state} {beats(self.game.spell_left(creature, spell)):.1f}"

    def _draw_who_is_next(self, console: tcod.console.Console) -> None:
        """Show who acts next while a monster the player sees is after them, loose over the bottom of the map.

        A row of letters, the player first: "@ w w @ w T" means you, the
        wolf twice, you, the wolf, the troll. It is a forecast that assumes
        everyone keeps taking ordinary steps (see ``Game.who_is_next``).
        A "!" is the moment a heavy blow lands: in "@ @ ! @ T" the player
        has two actions before it does. A "*" is the moment a chant is done.
        """
        order = self.game.who_is_next(WHO_IS_NEXT_SHOWN)
        if all(isinstance(who, Creature) and who.is_player for who in order):
            return  # nobody is after the player
        area = self.map_area
        width = len(WHO_IS_NEXT) + 2 * len(order) + 2
        x, row = area.x + (area.width - width) // 2, area.y + area.height - 1
        hud.shade(console, Rect(x, row, width, 1))
        console.print(x + 1, row, WHO_IS_NEXT, fg=DIM)
        for place, who in enumerate(order):
            if isinstance(who, RaisedBlow):
                letter, colour = BLOW_LANDS, tuple(int(part) for part in DANGER_RIM)
            elif isinstance(who, Chant):
                letter, colour = CHANT_IS_DONE, _spell_colour(who.spell)
            else:
                letter, colour = who.kind.letter, who.kind.colour
            console.print(x + 1 + len(WHO_IS_NEXT) + 1 + 2 * place, row, letter, fg=colour)

    def _location_lines(self) -> list[str]:
        """Tell about the region under the mouse, or else where the player stands."""
        if self.game.on_local_map:
            return self._local_location_lines()
        world = self.game.world_now  # with the ice of today
        x, y = self.look or (self.game.player_x, self.game.player_y)
        if can_enter(world, x, y):
            travel = f"Cross  {describe_duration(minutes_to_cross(world, x, y))}"
        else:
            travel = "No way through"
        sun = daylight_now(world, x, y, self.game.clock)
        # The temperature of this time of year, not the average of the region.
        temperature = float(temperature_now(world, self.game.clock.year_phase)[x, y])
        terrain = describe_terrain(world, x, y)
        if can_be_entered(self.game.world, x, y):
            # A forest or a jungle says what kind it is.
            terrain = CHARACTER_NAMES[brief_of(self.game.world, x, y).character]
        lines = [
            terrain,
            f"Temp   {round(temperature)}°C",
            f"Rain   {round(float(world.rainfall[x, y]))} mm",
            f"Sun    {describe_hour(sun.sunrise)}-{describe_hour(sun.sunset)}",
            travel,
        ]
        if world.biome[x, y] == Biome.MANGROVE:
            lines.append(tide_line(self.game.clock.minutes, self.game.world.seed))  # the tide decides the way in
        return lines

    def _local_location_lines(self) -> list[str]:
        """Tell about the cell under the mouse on a local map, or else where the player stands."""
        game = self.game
        local = game.local
        x, y = self.look or (game.local_x, game.local_y)
        tree, crown = local.tree_at(x, y), local.crown_over(x, y)
        monster = game.monster_in_sight_at(x, y)
        corpse = game.corpse_at(x, y) if local.explored[x, y] else None
        if monster is not None:
            return self._monster_lines(monster)
        if tree is not None:
            first, second = tree.name, "Trunk"
        elif corpse is not None:
            what = "Burnt" if corpse.burnt else "Dead"
            first, second = f"{what} {corpse.kind.name.lower()}", self._ground_name(x, y)
        else:
            first = self._ground_name(x, y)
            second = ""
            if game.burns_at((x, y)) and game.local_visible[x, y]:
                second = "On fire"
            elif crown is not None:
                article = "an" if crown.name[0] in "AEIOU" else "a"
                name = crown.name.lower()
                # As much as fits in the panel: a long name loses its article, and then the "Under".
                fits = LOCATION_PANEL.inner.width - 2
                second = next(
                    (line for line in (f"Under {article} {name}", f"Under {name}") if len(line) <= fits),
                    crown.name,
                )
        return [
            first,
            second,
            "You are here" if (x, y) == (game.local_x, game.local_y) else "",
        ] + ([tide_line(game.clock.minutes, game.world.seed)] if local.tide_height is not None else [])

    def _monster_shown(self) -> Creature | None:
        """The monster the last panel is about: the one the mouse points at, or else the one struck last."""
        game = self.game
        if self.look is not None:
            return game.monster_in_sight_at(*self.look)
        return game.target_in_sight

    def _monster_lines(self, monster: Creature) -> list[str]:
        """What the player can tell about a monster in sight. The first line is its name."""
        game, heavy = self.game, monster.kind.heavy_blow
        blow = f"A blow: {beats(monster.blow_ticks):.1f} beats"
        if heavy is not None:
            blow = f"{heavy.weapon.capitalize()}: {beats(heavy.wind_up_ticks):.1f} beats"
        shot = monster.kind.shot
        if shot is not None:
            blow = f"{shot.weapon.capitalize()}: {'ready' if monster.loaded else 'not ready'}"
        # What it suffers from, on one line: "Burning", "Bleeding" or "Burning, bleeding".
        suffers = [name for name, on in (("burning", monster.burning), ("bleeding", monster.bleeding)) if on]
        burning = [", ".join(suffers).capitalize()] if suffers else []
        # The spells it is under come first, each on a line of its own: "Hasted 4.5".
        burning = [*(self._under(monster, spell) for spell in monster.under), *burning]
        chant = game.chant_of(monster)
        if chant is not None:
            actions = game.actions_before(chant)
            return [
                monster.kind.name,
                f"Chants {chant.spell.name}",
                f"Done in {actions} action{'' if actions == 1 else 's'}",
                f"A step: {beats(monster.step_ticks):.1f} beats",
                blow,
                *burning,
            ]
        raised = game.raised_by(monster)
        if raised is not None:
            actions = game.actions_before(raised)
            return [
                monster.kind.name,
                f"Raises its {heavy.weapon}",
                f"Lands in {actions} action{'' if actions == 1 else 's'}",
                f"A step: {beats(monster.step_ticks):.1f} beats",
                blow,
                *burning,
            ]
        return [
            monster.kind.name,
            monster.mood.value.capitalize(),
            f"Acts in {game.beats_until(monster):.1f} beats",
            f"A step: {beats(monster.step_ticks):.1f} beats",
            blow,
            *burning,
        ]

    def _draw_monster(self, console: tcod.console.Console, title: str, monster: Creature) -> None:
        """Fill the last panel with a monster: its name, a bar of its life, and what it is up to.

        The row under the bar is kept for a second bar, as in the panel of the player.
        """
        rect = hud.TARGET_PANEL
        draw_panel(console, rect, title)
        inner = rect.inner
        x, y, width = inner.x + 1, inner.y + 1, inner.width - 2
        name, *lines = self._monster_lines(monster)
        console.print(x, y, name, fg=TITLE)
        amount = f"{max(0, monster.life)}/{monster.kind.life}"
        part = monster.life / monster.kind.life
        hud.draw_bar_with_words(console, inner.x, y + 1, inner.width, part, LIFE, LIFE_LOST, "Life", amount)
        # What it is up to, when it acts, and then what it suffers from (or, if nothing, its weapon).
        # Three rows: under two spells or more, when it acts gives way (the row of who is next tells it too).
        doing, when, _, weapon, *states = lines
        shown = ([doing] + ([when] if len(states) < 2 else []) + (states or [weapon]))[:3]
        spells = {spell.state: spell for spell in monster.under}
        chant = self.game.chant_of(monster)
        for row, line in enumerate(shown):
            colour = ON_FIRE if line.startswith("Burning") else BLEEDS if line == "Bleeding" else TEXT
            if line.split(" ")[0] in spells:
                colour = _spell_colour(spells[line.split(" ")[0]])
            elif chant is not None and line.startswith("Chants"):
                colour = _spell_colour(chant.spell)
            console.print(x, y + 3 + row, line[:width], fg=colour)

    def _draw_fallen(self, console: tcod.console.Console) -> None:
        """Tell in the middle of the map that the player fell, and how to go on."""
        width, height = max(len(line) for line in YOU_HAVE_FALLEN) + 8, len(YOU_HAVE_FALLEN) + 4
        x = self.map_area.x + (self.map_area.width - width) // 2
        y = self.map_area.y + (self.map_area.height - height) // 2
        console.draw_frame(x, y, width, height, fg=FRAME, bg=BACKGROUND)
        for row, line in enumerate(YOU_HAVE_FALLEN):
            colour = TITLE if row == 0 else TEXT
            console.print(x + (width - len(line)) // 2, y + 2 + row, line, fg=colour)

    def _draw_messages(self, console: tcod.console.Console) -> None:
        """Show the newest messages loose over the top middle of the map.

        The newest message stands at the bottom, light and with a mark; the
        older ones fade with their age. The map behind them is darkened, so
        the text can be read on any ground. When the player stands under
        them, at the top of the map, they move to its bottom (on a local map
        above the row of who is next).
        """
        area, map_area = MESSAGES_AREA, self.map_area
        if self._player_is_under(area):
            bottom = map_area.y + map_area.height - (1 if self.game.on_local_map else 0)
            area = Rect(area.x, bottom - area.height, area.width, area.height)
        shown = LOCAL_MESSAGES_SHOWN if self.game.on_local_map else MESSAGES_SHOWN
        rows = rows_of_messages(self.game.messages, MESSAGE_WIDTH, min(shown, area.height))
        for row, (text, is_newest) in enumerate(rows):
            age = len(rows) - 1 - row
            y = area.y + row
            behind = console.rgb[area.x : area.x + area.width, y]
            # The shade ends softly on the right.
            keep = np.full(area.width, MESSAGE_SHADE)
            keep[-3:] = MESSAGE_SHADE + (1.0 - MESSAGE_SHADE) * np.array((0.25, 0.5, 0.75))
            keep[:1] = keep[-2]
            behind["bg"][:, :3] = np.round(behind["bg"][:, :3] * keep[:, np.newaxis])
            behind["fg"][:, :3] = np.round(behind["fg"][:, :3] * keep[:, np.newaxis])
            behind["ch"][1:-3] = ord(" ")  # a calm band: no grass or trees between the letters
            if is_newest and (row == 0 or not rows[row - 1][1]):
                console.print(area.x + 1, y, NEWEST_MARK, fg=NEWEST_MARK_COLOUR)
            colour = MESSAGE_FADE[min(age, len(MESSAGE_FADE) - 1)] if not is_newest else MESSAGE_FADE[0]
            # A word of harm keeps its colour, fading along with the row.
            strength = colour[0] / MESSAGE_FADE[0][0]
            print_message(console, area.x + 3, y, text, colour, self.message_colours, strength)

    def _draw_look_closer(self, console: tcod.console.Console) -> None:
        """Tell in the middle panel what lies at the look mark, and what it does."""
        name, words, does = self._look_words(*self.look)
        rect = hud.SKILLS_PANEL
        draw_panel(console, rect, "LOOK")
        inner = rect.inner
        x, top = inner.x + 1, inner.y + 1
        console.print(x, top, name[:LOOK_WIDTH], fg=TITLE)
        for row, line in enumerate(textwrap.wrap(words, LOOK_WIDTH)[:LOOK_ROWS]):
            console.print(x, top + 1 + row, line, fg=LOOK_TEXT_COLOUR)
        console.print(x, top + 1 + LOOK_ROWS, does[:LOOK_WIDTH], fg=TEXT)
        hud.print_in_edge(console, rect, LOOK_KEYS)

    def _ground_name(self, x: int, y: int) -> str:
        """The name of the ground of a cell of the local map, as far as the player can tell it."""
        game, local = self.game, self.game.local
        ground = local.ground_at(x, y)
        if local.duckweed[x, y]:
            return about.duckweed_name(ground, bool(game.depth_known[x, y]))
        return about.ground_name(local, ground)

    def _look_words(self, x: int, y: int) -> tuple[str, str, str]:
        """What the player can tell about a cell: its name, a few words about it, and what it does."""
        game, local = self.game, self.game.local
        if not local.explored[x, y]:
            return "Unknown", about.NOT_SEEN, ""
        ground = local.ground_at(x, y)
        in_sight = bool(game.local_visible[x, y])
        monster = game.monster_in_sight_at(x, y)
        if monster is not None:
            return monster.kind.name, about.MONSTER_WORDS.get(monster.kind.name, ""), ""
        wild = game.wildlife if in_sight else None
        animal = wild.animal_at(x, y) if wild is not None else None
        if animal is not None and (animal.kind.likes != IN_A_TREE or game.part_of_day in animal.kind.about):
            return f"{animal.kind.name}, {animal.doing}", about.ANIMAL_WORDS[animal.kind.name], ""
        carcass = wild.carcass_at(x, y) if wild is not None else None
        if carcass is not None:
            words = about.CARCASS_WORDS.format(hunter=carcass.hunter.lower(), prey=carcass.prey.lower())
            return "Remains", words, ""
        if (x, y) == (game.local_x, game.local_y):
            name, words = "You", "You stand on " + self._ground_name(x, y).lower() + "."
            return name, words, about.what_it_does(ground)
        corpse = game.corpse_at(x, y)
        if corpse is not None:
            what = "Burnt" if corpse.burnt else "Dead"
            return f"{what} {corpse.kind.name.lower()}", about.CORPSE, ""
        tree = local.tree_at(x, y) or local.crown_over(x, y)
        if tree is not None:
            name, words = tree.name, about.TREE_WORDS[tree.kind]
            if ground == Ground.TRUNK:
                return name, words, about.what_it_does(ground)
            return name, words, f"{about.UNDER_A_CROWN} {self._ground_name(x, y).lower()}."
        name, words = self._ground_name(x, y), about.ground_words(local, ground)
        if local.duckweed[x, y]:
            # Duckweed hides how deep the water is, until the player has seen it from close by.
            known = bool(game.depth_known[x, y])
            words = about.duckweed_words(ground, known)
            if not known:
                return (name if in_sight else f"{name} {about.REMEMBERED}"), words, about.DUCKWEED_DOES
        place = about.place_at(local.places, x, y)
        if place is not None and ground in PLAIN_GROUND:
            # Open ground inside a place with a story tells the story of the place.
            name, words = place.kind.capitalize(), about.PLACE_WORDS[place.kind]
        if not in_sight:
            name = f"{name} {about.REMEMBERED}"
        return name, words, about.what_it_does(ground)

    def _player_is_under(self, area: Rect) -> bool:
        """True when the player is drawn in this part of the screen, or right next to it."""
        game = self.game
        if game.on_local_map:
            cell = self._on_local_screen(game.local_x, game.local_y)
        else:
            cell = (self.map_area.x + game.player_x - self.camera_x, self.map_area.y + game.player_y - self.camera_y)
        if cell is None:
            return False
        return area.x - 2 <= cell[0] < area.x + area.width + 2 and cell[1] < area.y + area.height + 2

    @staticmethod
    def _draw_lines(
        console: tcod.console.Console, rect: Rect, title: str, lines: list[str]
    ) -> None:
        """Draw a panel with lines of text; the first line stands out."""
        draw_panel(console, rect, title)
        inner = rect.inner
        for row, line in enumerate(lines[: inner.height - 1]):
            colour = TITLE if row == 0 else TEXT
            console.print(inner.x + 1, inner.y + 1 + row, line[: inner.width - 2], fg=colour)


def rows_of_messages(messages: list[str], width: int, rows: int) -> list[tuple[str, bool]]:
    """The newest messages as rows of text for a panel, the oldest on top.

    Every message of the game fits on one row. Should one be too long all
    the same, it goes on over the next row, one cell to the right, so that
    nothing is ever cut off. A message is shown whole or not at all; only
    the newest is cut short when it does not fit the panel on its own.
    Returns for every row its text and whether it is of the newest message.
    """
    shown: list[tuple[str, bool]] = []
    for age, message in enumerate(reversed(messages)):
        lines = textwrap.wrap(message, width, subsequent_indent=" ") or [""]
        if age == 0:
            lines = lines[:rows]
        if len(shown) + len(lines) > rows:
            break
        shown[:0] = [(line, age == 0) for line in lines]
    return shown


def _spell_colour(spell: Spell) -> tuple[int, int, int]:
    """The colour a panel names a spell in: that of its look on the map."""
    return tuple(int(part) for part in spell_colours(spell.name)(0.4))


def _draw_bar(
    console: tcod.console.Console,
    x: int,
    y: int,
    width: int,
    part: float,
    full: tuple[int, int, int] = LIFE,
    empty: tuple[int, int, int] = LIFE_LOST,
) -> None:
    """Draw a bar of ``width`` cells of which ``part`` (0.0 to 1.0) is full.

    Half a cell is the smallest step. Whoever has any life left shows at
    least that half cell.
    """
    part = min(max(part, 0.0), 1.0)
    halves = round(width * 2 * part)
    if part > 0:
        halves = max(1, halves)
    for cell in range(width):
        character = "█" if 2 * cell + 2 <= halves else ("▌" if 2 * cell + 1 <= halves else " ")
        console.print(x + cell, y, character, fg=full, bg=empty)


def _keep_between(value: int, lowest: int, highest: int) -> int:
    """Return ``value``, but never below ``lowest`` or above ``highest``."""
    return max(lowest, min(value, highest))


def _scrolled(
    camera: int, focus: int, world_size: int, view_size: int, margin: int = SCROLL_MARGIN
) -> int:
    """Return where the view starts along one direction after the player moved.

    The view only moves when the player comes closer than ``margin`` to
    its edge, and it never slides past the edge of the world.
    """
    if world_size <= view_size:
        return camera_for(world_size, view_size, focus)  # all in view: stay centred
    camera = min(camera, focus - margin)
    camera = max(camera, focus + margin + 1 - view_size)
    return _keep_between(camera, 0, world_size - view_size)
