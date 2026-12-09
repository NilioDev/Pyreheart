"""Sound: turns what happens in the game into a living soundscape.

The parts, from the game outwards:

- ``director.py`` listens to the events of the game and decides what the
  world should sound like: which mood, day or night, the weather, the tension.
- ``soundscape.py`` is what the director talks to: a small list of wishes
  ("play this mood", "night falls"), and a silent stand-in that only
  remembers them.
- ``klankwerk.py`` carries those wishes to the Klankwerk engine, which runs
  as a separate program beside the game (see ``sound/README.md``).

The game never depends on sound: without the engine everything works the
same, in silence.
"""

from pyreheart.sound.director import SoundDirector
from pyreheart.sound.klankwerk import open_soundscape
from pyreheart.sound.soundscape import SilentSoundscape, Soundscape

__all__ = ["SilentSoundscape", "SoundDirector", "Soundscape", "open_soundscape"]
