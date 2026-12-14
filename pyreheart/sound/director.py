"""The sound director: decides what the world should sound like.

It listens to the events of the game (see ``pyreheart/game/events.py``) and
turns each one into a wish for the soundscape. The game rules never call
sound themselves.

The tables below say which mood belongs to which landscape. They use the
moods that Klankwerk has today as stand-ins: the real pieces for Pyreheart
are still to be made, and then only these tables change.
"""

from pyreheart.game.events import (
    BossPhaseChanged,
    CombatEnded,
    CombatStarted,
    DayBroke,
    EventBus,
    LandscapeChanged,
    NightFell,
    WeatherChanged,
)
from pyreheart.game.game import Game
from pyreheart.sound.soundscape import Soundscape
from pyreheart.worldgen.biomes import Biome

FOREST, HILLS, SAVANNAH, MOUNTAINS = "dark-forest", "rolling-hills", "golden-savannah", "high-mountains"

# The mood of every biome that can be walked. Stand-ins, see above.
MOOD_OF_BIOME = {
    Biome.FOREST: FOREST, Biome.DEEP_FOREST: FOREST, Biome.TAIGA: FOREST, Biome.JUNGLE: FOREST,
    Biome.SWAMP: FOREST, Biome.MANGROVE: FOREST, Biome.MARSH: FOREST, Biome.BOG: FOREST, Biome.FROZEN_BOG: FOREST,
    Biome.GRASSLAND: HILLS, Biome.STEPPE: HILLS, Biome.COLD_STEPPE: HILLS, Biome.ALPINE_MEADOW: HILLS,
    Biome.HEATH: HILLS,
    Biome.SAVANNA: SAVANNAH, Biome.SCRUBLAND: SAVANNAH, Biome.MAQUIS: SAVANNAH, Biome.DESERT: SAVANNAH,
    Biome.MOUNTAINS: MOUNTAINS, Biome.SNOW_PEAKS: MOUNTAINS, Biome.GLACIER: MOUNTAINS,
    Biome.TUNDRA: MOUNTAINS, Biome.POLAR_BARRENS: MOUNTAINS, Biome.ICE_SHEET: MOUNTAINS,
    Biome.FROZEN_LAKE: MOUNTAINS,
}  # fmt: skip
PASS_MOOD = MOUNTAINS  # in a mountain pass, whatever biome it runs through
DEFAULT_MOOD = HILLS  # for a biome that is missing from the table

# The name Klankwerk has for every kind of weather the game knows.
WEATHER_SOUND = {
    "rain": "rain", "snow": "snow", "hail": "hail", "wind": "gale",
    "mist": "mist", "sandstorm": "sand", "thunder": "thunder",
}  # fmt: skip

COMBAT_TENSION = "danger"
BOSS_TENSION = "danger"


def mood_of(biome: Biome, mountain_pass: bool = False) -> str:
    """Return the mood that belongs to a landscape."""
    if mountain_pass:
        return PASS_MOOD
    return MOOD_OF_BIOME.get(biome, DEFAULT_MOOD)


class SoundDirector:
    """Keeps the soundscape in step with the game."""

    def __init__(self, soundscape: Soundscape) -> None:
        self.soundscape = soundscape
        self.mood: str | None = None  # the mood that plays now
        self.variation = 1
        self.in_combat = False
        self.boss_phase: int | None = None

    def follow(self, game: Game) -> None:
        """Start following a game: play the place and the moment of the player, then listen.

        A game does not have to begin on a dry morning: one that is picked
        up again later can start at night, or in the rain.
        """
        x, y = game.player_x, game.player_y
        world = game.world_now
        biome = Biome(int(world.biome[x, y]))
        self._play(mood_of(biome, bool(world.mountain_pass[x, y])))
        if not game.sun_is_up:
            self.soundscape.set_night(True)
        for kind, strength in game.weather_strengths.items():
            if strength > 0.0:
                self._weather_changed(WeatherChanged(kind, strength))
        self.listen_to(game.events)

    def listen_to(self, events: EventBus) -> None:
        """Subscribe to every event that changes how the world sounds."""
        events.subscribe(LandscapeChanged, self._landscape_changed)
        events.subscribe(NightFell, lambda event: self.soundscape.set_night(True))
        events.subscribe(DayBroke, lambda event: self.soundscape.set_night(False))
        events.subscribe(WeatherChanged, self._weather_changed)
        events.subscribe(CombatStarted, self._combat_started)
        events.subscribe(CombatEnded, self._combat_ended)
        events.subscribe(BossPhaseChanged, self._boss_phase_changed)

    def _play(self, mood: str, variation: int = 1) -> None:
        if (mood, variation) == (self.mood, self.variation):
            return  # this already plays; asking again would only restart it
        self.mood, self.variation = mood, variation
        self.soundscape.play(mood, variation)

    def _landscape_changed(self, event: LandscapeChanged) -> None:
        # A boss fight keeps its own music, wherever the fight moves.
        variation = self.variation if self.boss_phase else 1
        self._play(mood_of(event.biome, event.mountain_pass), variation)

    def _weather_changed(self, event: WeatherChanged) -> None:
        sound = WEATHER_SOUND.get(event.kind)
        if sound is not None:
            self.soundscape.set_weather(sound, event.strength)

    def _combat_started(self, event: CombatStarted) -> None:
        self.in_combat = True
        self.soundscape.set_tension(COMBAT_TENSION)

    def _combat_ended(self, event: CombatEnded) -> None:
        self.in_combat = False
        self.boss_phase = None
        self.soundscape.set_tension(None)  # back to the mood's own rise and fall
        if self.mood is not None:
            self._play(self.mood, 1)

    def _boss_phase_changed(self, event: BossPhaseChanged) -> None:
        # Until bosses have music of their own, every phase is another
        # variation of the mood of the place, under full tension.
        self.boss_phase = event.phase
        self.soundscape.set_tension(BOSS_TENSION)
        if self.mood is not None:
            self._play(self.mood, max(1, event.phase))
