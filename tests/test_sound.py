"""Tests for sound: the events of the game, the director, and the Klankwerk host."""

import json
import subprocess
import time
import wave

import numpy as np
import pytest
import tcod.console

from pyreheart.config import GRID_HEIGHT, GRID_WIDTH
from pyreheart.game import Game
from pyreheart.game.clock import MINUTES_PER_DAY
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
from pyreheart.game.travel import HOURS_TO_CROSS
from pyreheart.sound import SilentSoundscape, SoundDirector, open_soundscape
from pyreheart.sound.director import MOOD_OF_BIOME, PASS_MOOD, WEATHER_SOUND, mood_of
from pyreheart.sound.klankwerk import (
    KlankwerkSoundscape,
    find_host,
    host_surroundings,
    look_for_host,
    sound_check,
)
from pyreheart.ui.map_screen import MapScreen
from pyreheart.worldgen.biomes import Biome

HOST = find_host()
needs_klankwerk = pytest.mark.skipif(
    HOST is None, reason="the Klankwerk engine or Node is not here (see sound/README.md)"
)


def directed():
    """A director with a silent soundscape and a bus to publish events on."""
    soundscape, events = SilentSoundscape(), EventBus()
    director = SoundDirector(soundscape)
    director.listen_to(events)
    return soundscape, events, director


# ----- The event system -----


def test_events_reach_only_the_subscribers_of_their_kind():
    events, heard = EventBus(), []
    events.subscribe(NightFell, lambda event: heard.append("night"))
    events.subscribe(NightFell, lambda event: heard.append("night again"))
    events.subscribe(DayBroke, lambda event: heard.append("day"))
    events.publish(NightFell())
    assert heard == ["night", "night again"]
    events.publish(CombatStarted())  # nobody listens: nothing happens
    assert heard == ["night", "night again"]


def test_the_game_publishes_every_change_of_landscape():
    game, heard = Game.new(1), []
    game.events.subscribe(LandscapeChanged, heard.append)
    announced = len(game.messages)
    for _ in range(40):
        game.step(0, -1)  # north
        game.step(1, -1)
    assert heard, "forty steps north should cross into another landscape"
    # Exactly one event for every "You enter ..." message.
    entered = [message for message in game.messages[announced:] if message.startswith("You ")]
    assert len(heard) == len(entered)
    x, y = game.player_x, game.player_y
    assert heard[-1].biome == Biome(int(game.world.biome[x, y]))


# ----- The director -----


def test_every_walkable_biome_has_a_mood():
    for biome in HOURS_TO_CROSS:
        assert biome in MOOD_OF_BIOME, f"{biome.name} has no mood"
    assert mood_of(Biome.FOREST, mountain_pass=True) == PASS_MOOD


def test_director_starts_with_the_mood_of_the_place_and_follows_the_player():
    soundscape = SilentSoundscape()
    game = Game.new(1)
    SoundDirector(soundscape).follow(game)
    start = Biome(int(game.world.biome[game.player_x, game.player_y]))
    assert soundscape.sent[0] == {"do": "play", "mood": mood_of(start), "variation": 1}
    assert all(command["do"] == "weather" for command in soundscape.sent[1:])  # see the test below
    game.events.publish(LandscapeChanged(Biome.MOUNTAINS, mountain_pass=True))
    assert soundscape.sent[-1] == {"do": "play", "mood": PASS_MOOD, "variation": 1}


def test_director_starts_with_the_night_and_the_weather_of_the_moment():
    # With weather number 1, a thunderstorm stands over the start of seed 4 on the evening of day 15.
    game = Game.new(4, weather_number=1)
    game.clock.minutes = 15 * MINUTES_PER_DAY + 19 * 60
    assert not game.sun_is_up and game.weather_in_words == "Thunderstorm"
    soundscape = SilentSoundscape()
    SoundDirector(soundscape).follow(game)
    assert soundscape.sent[0]["do"] == "play"
    assert soundscape.sent[1] == {"do": "night", "on": True}
    weather = {command["id"]: command["amount"] for command in soundscape.sent[2:]}
    assert len(weather) == len(soundscape.sent) - 2  # the rest is weather, each kind once
    strengths = game.weather_strengths
    assert weather == {
        WEATHER_SOUND[kind]: strength for kind, strength in strengths.items() if strength > 0.0
    }
    assert weather["thunder"] == 1.0 and weather["rain"] > 0.0


def test_the_weather_of_the_game_is_heard_as_it_changes():
    game = Game.new(4, weather_number=1)
    soundscape = SilentSoundscape()
    SoundDirector(soundscape).follow(game)
    heard = {sound: 0.0 for sound in WEATHER_SOUND.values()}
    for _ in range(3 * 24):  # three days of waiting, an hour at a time
        game.wait()
        for command in soundscape.sent:
            if command["do"] == "weather":
                heard[command["id"]] = command["amount"]
        soundscape.sent.clear()
        wanted = {WEATHER_SOUND[kind]: strength for kind, strength in game.weather_strengths.items()}
        assert heard == wanted


def test_a_mood_that_already_plays_is_not_asked_for_again():
    soundscape, events, _ = directed()
    events.publish(LandscapeChanged(Biome.FOREST))
    events.publish(LandscapeChanged(Biome.DEEP_FOREST))  # another biome, the same mood
    assert [command["do"] for command in soundscape.sent] == ["play"]


def test_night_weather_and_combat_become_wishes():
    soundscape, events, _ = directed()
    events.publish(NightFell())
    events.publish(WeatherChanged("wind", 0.4))
    events.publish(WeatherChanged("rain", 7.0))  # too much: kept between 0 and 1
    events.publish(CombatStarted())
    events.publish(CombatEnded())
    events.publish(DayBroke())
    assert soundscape.sent == [
        {"do": "night", "on": True},
        {"do": "weather", "id": "gale", "amount": 0.4},
        {"do": "weather", "id": "rain", "amount": 1.0},
        {"do": "tension", "level": "danger"},
        {"do": "tension", "level": None},
        {"do": "night", "on": False},
    ]


def test_a_boss_phase_changes_the_music_until_the_fight_ends():
    soundscape, events, _ = directed()
    events.publish(LandscapeChanged(Biome.TAIGA))
    events.publish(BossPhaseChanged("warden", 2))
    assert soundscape.sent[-2:] == [
        {"do": "tension", "level": "danger"},
        {"do": "play", "mood": "dark-forest", "variation": 2},
    ]
    events.publish(CombatEnded())
    assert soundscape.sent[-1] == {"do": "play", "mood": "dark-forest", "variation": 1}


def test_the_map_screen_works_without_any_sound_engine():
    screen = MapScreen(seed=1, weather_number=1)  # no soundscape given: a silent one
    screen.walk(0, -1)
    screen.new_game(2)
    plays = [command for command in screen.sound.soundscape.sent if command["do"] == "play"]
    assert plays, "the director should have asked for the mood of the start"
    assert isinstance(open_soundscape(enabled=False), SilentSoundscape)


def test_find_host_says_none_when_the_engine_is_missing(tmp_path):
    assert find_host(tmp_path) is None
    files, parts = look_for_host(tmp_path)
    assert files is None
    assert any("Klankwerk: MISSING" in part for part in parts)


def test_a_silence_that_is_on_purpose_is_no_problem():
    assert SilentSoundscape().problem is None
    assert open_soundscape(enabled=False).problem is None


def test_the_map_screen_tells_once_why_there_is_no_sound():
    screen = MapScreen(seed=1, weather_number=1, soundscape=SilentSoundscape(because="engine not found"))
    console = tcod.console.Console(GRID_WIDTH, GRID_HEIGHT, order="F")
    screen.draw(console)
    screen.draw(console)
    told = [message for message in screen.game.messages if message.startswith("No sound")]
    assert told == ["No sound: engine not found."]


def test_the_host_uses_the_libraries_of_this_computer_not_of_the_package():
    # A packaged game points every program it starts at its own libraries.
    # The host needs the sound libraries of the computer it runs on.
    packaged = {"LD_LIBRARY_PATH": "/game/_internal", "HOME": "/home/player"}
    assert host_surroundings(packaged, packaged=True) == {"HOME": "/home/player"}

    had_its_own = dict(packaged, LD_LIBRARY_PATH_ORIG="/opt/lib")
    assert host_surroundings(had_its_own, packaged=True) == {
        "LD_LIBRARY_PATH": "/opt/lib",
        "HOME": "/home/player",
    }

    # Started from the source code nothing is changed.
    assert host_surroundings(packaged, packaged=False) == packaged


# ----- The real engine (skipped where Klankwerk or Node is missing) -----


def wait_for_mood(soundscape, mood, seconds=12.0):
    """Ask the host what plays until it is ``mood``; return that state."""
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        state = soundscape.ask_state()
        if state["mood"] == mood:
            return state
        time.sleep(0.1)
    raise AssertionError(f"the host never changed to {mood}; it plays {state['mood']}")


def render(script, tmp_path):
    """Let the host play a script of timed commands; return the sound, one row per sample."""
    script_file, sound_file = tmp_path / "script.json", tmp_path / "sound.wav"
    script_file.write_text(json.dumps(script))
    command = [str(HOST.node), str(HOST.host), str(HOST.klankwerk), "--seed", "3"]
    command += ["--render", str(script_file), str(sound_file)]
    done = subprocess.run(command, capture_output=True, text=True, timeout=120, check=False)
    assert done.returncode == 0, done.stdout + done.stderr
    with wave.open(str(sound_file)) as sound:
        assert sound.getframerate() == 44100 and sound.getnchannels() == 2
        samples = np.frombuffer(sound.readframes(sound.getnframes()), dtype="<i2")
    return samples.reshape(-1, 2) / 32768.0


@needs_klankwerk
def test_the_host_plays_what_the_game_asks():
    soundscape = KlankwerkSoundscape(HOST, silent=True)
    try:
        ready = soundscape.wait_until_ready()
        assert ready is not None, "the host did not start"
        known = {mood["id"] for mood in ready["moods"]}
        assert set(MOOD_OF_BIOME.values()) <= known, "the director names a mood Klankwerk lacks"
        director, events = SoundDirector(soundscape), EventBus()
        director.listen_to(events)
        events.publish(LandscapeChanged(Biome.FOREST))
        events.publish(NightFell())
        events.publish(WeatherChanged("rain", 0.5))
        events.publish(CombatStarted())
        state = soundscape.ask_state()
        assert state["mood"] == "dark-forest" and state["night"] is True
        assert state["tension"] == "danger" and state["weather"] == {"rain": 0.5}
        events.publish(LandscapeChanged(Biome.GRASSLAND))
        state = soundscape.ask_state()
        # The forest has barely faded in: it is allowed to arrive first.
        assert state["mood"] == "dark-forest" and state["wanted"] == "rolling-hills"
        state = wait_for_mood(soundscape, "rolling-hills")
        assert state["wanted"] is None
        assert state["sessions"] == 2  # the forest still fades out under the hills
        assert state["weather"] == {"rain": 0.5}  # the weather belongs to the world
        soundscape.send({"do": "play", "mood": "no-such-mood"})
        soundscape.ask_state()
        assert any(report["event"] == "error" for report in soundscape.reports)
        assert soundscape.alive, "a wrong command must not stop the host"
    finally:
        soundscape.close()
    assert not soundscape.alive


@needs_klankwerk
def test_a_host_without_a_sound_device_says_so():
    soundscape = KlankwerkSoundscape(HOST, silent=True)
    try:
        assert soundscape.wait_until_ready() is not None
        assert soundscape.problem == "no sound device found"
    finally:
        soundscape.close()
    assert soundscape.problem == "no sound device found"  # closing is not "stopped"


@needs_klankwerk
def test_the_sound_check_reports_every_part_and_a_result():
    report = list(sound_check(listen_seconds=0.5))
    assert any(line.startswith("Node: found") for line in report)
    assert any(line.startswith("Result:") for line in report)


@needs_klankwerk
def test_the_host_stops_when_the_game_is_gone():
    soundscape = KlankwerkSoundscape(HOST, silent=True)
    assert soundscape.wait_until_ready() is not None
    soundscape._process.stdin.close()  # as if the game crashed
    soundscape._process.wait(timeout=5)
    assert not soundscape.alive


@needs_klankwerk
def test_a_script_renders_to_a_file_with_sound_in_it(tmp_path):
    script = {
        "seconds": 6,
        "commands": [
            {"at": 0, "do": "play", "mood": "rolling-hills", "fade": 1},
            {"at": 3, "do": "play", "mood": "dark-forest", "fade": 2},
        ],
    }
    samples = render(script, tmp_path)
    assert len(samples) == 6 * 44100
    loudness = np.sqrt(np.mean(samples**2))
    assert 0.005 < loudness < 0.5, f"loudness {loudness:.4f} is not that of music"


@needs_klankwerk
def test_the_music_does_not_sink_away_under_a_fast_walker(tmp_path):
    # A player who runs across the map enters another landscape every second
    # or so. Each new mood used to start from nothing while the one before it
    # was cut off, and the music all but fell silent.
    moods = ["rolling-hills", "dark-forest", "golden-savannah", "high-mountains"]
    walk = [{"at": 12 + 1.5 * step, "do": "play", "mood": moods[step % 4]} for step in range(9)]
    script = {"seconds": 28, "commands": [{"at": 0, "do": "play", "mood": "dark-forest"}, *walk]}
    samples = render(script, tmp_path).mean(axis=1)
    quietest = 0.0
    for second in range(12, 28):
        heard = samples[second * 44100 : (second + 1) * 44100]
        loudness = 20 * np.log10(max(np.sqrt(np.mean(heard**2)), 1e-9))
        quietest = min(quietest, loudness)
    # Measured: about -20 dB at the quietest now, -36 dB before the host took one change at a time.
    assert quietest > -25, f"the music sank to {quietest:.1f} dB while the player walked fast"
