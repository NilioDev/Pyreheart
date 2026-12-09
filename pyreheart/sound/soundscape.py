"""What the game can ask of whatever makes the sound.

A soundscape is the sound of the world around the player: one *mood* at a
time (a place and how it feels), plus things that belong to the whole world
and stay when the mood changes: day or night, the weather, the tension.

Every wish becomes a small *command*, a dictionary such as
``{"do": "night", "on": True}``. ``Soundscape`` builds the commands;
what happens to them differs: ``SilentSoundscape`` only remembers them, the
Klankwerk soundscape sends them to the sound engine.
"""

TENSION_LEVELS = ("calm", "uneasy", "danger")


class Soundscape:
    """The wishes the game can have. Subclasses decide where commands go."""

    @property
    def problem(self) -> str | None:
        """Why nothing can be heard, in a few words, or None when all is well."""
        return None

    def send(self, command: dict) -> None:
        """Carry out one command. Each kind of soundscape does this its own way."""
        raise NotImplementedError

    def play(self, mood: str, variation: int = 1) -> None:
        """Change to a mood; the one that was playing fades out as it fades in.

        ``variation`` 1 is the mood as it was written; higher numbers are
        variants of it with their own character.
        """
        self.send({"do": "play", "mood": mood, "variation": variation})

    def set_tension(self, level: str | None) -> None:
        """Set the tension: "calm", "uneasy", "danger", or None to let the mood decide."""
        if level is not None and level not in TENSION_LEVELS:
            raise ValueError(f"unknown tension level {level!r}")
        self.send({"do": "tension", "level": level})

    def set_night(self, night: bool) -> None:
        """Night (True) or day. It changes slowly, like a sunset."""
        self.send({"do": "night", "on": bool(night)})

    def set_inside(self, inside: bool) -> None:
        """Inside a building (True) or outside, for moods that have an inside."""
        self.send({"do": "inside", "on": bool(inside)})

    def set_weather(self, sound: str, amount: float) -> None:
        """Set how strong one kind of weather is: 0.0 is off, 1.0 as hard as it gets."""
        amount = min(max(float(amount), 0.0), 1.0)
        self.send({"do": "weather", "id": sound, "amount": amount})

    def trigger(self, sound: str) -> None:
        """Play one sound of the mood right now, such as a clap of thunder."""
        self.send({"do": "trigger", "id": sound})

    def set_volume(self, volume: float) -> None:
        """Set how loud everything is, from 0.0 (silent) to 1.0."""
        self.send({"do": "volume", "value": min(max(float(volume), 0.0), 1.0)})

    def stop(self, fade_seconds: float = 3.0) -> None:
        """Fade everything out."""
        self.send({"do": "stop", "fade": fade_seconds})

    def close(self) -> None:
        """The game ends: stop for good. Safe to call more than once."""


class SilentSoundscape(Soundscape):
    """Makes no sound; it only remembers what was asked.

    The game uses it when there is no sound engine, and tests use it to check
    what the game asked for.
    """

    def __init__(self, because: str | None = None) -> None:
        """``because`` says why the game is silent, when that is not on purpose."""
        self.sent: list[dict] = []
        self._because = because

    @property
    def problem(self) -> str | None:
        return self._because

    def send(self, command: dict) -> None:
        self.sent.append(command)
