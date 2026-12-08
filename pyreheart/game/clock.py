"""The clock of the game world: days, hours and minutes.

Time only moves when the player does something. Every step and every wait
costs time, and the clock adds it up.
"""

from dataclasses import dataclass

MINUTES_PER_HOUR = 60
HOURS_PER_DAY = 24
MINUTES_PER_DAY = MINUTES_PER_HOUR * HOURS_PER_DAY
START_HOUR = 8  # a new game starts on day 1 at eight in the morning


@dataclass
class Clock:
    """Counts the minutes since midnight before day 1."""

    minutes: int = START_HOUR * MINUTES_PER_HOUR

    def advance(self, minutes: int) -> None:
        """Let time pass."""
        self.minutes += minutes

    @property
    def day(self) -> int:
        """The day of the journey; the first day is day 1."""
        return self.minutes // MINUTES_PER_DAY + 1

    @property
    def hour(self) -> int:
        """The hour of the day, from 0 to 23."""
        return self.minutes % MINUTES_PER_DAY // MINUTES_PER_HOUR

    @property
    def minute(self) -> int:
        """The minute of the hour, from 0 to 59."""
        return self.minutes % MINUTES_PER_HOUR

    def describe(self) -> str:
        """Return the time as text, for example "Day 3, 14:30"."""
        return f"Day {self.day}, {self.hour:02d}:{self.minute:02d}"


def describe_duration(minutes: int) -> str:
    """Return a length of time as text, for example "4 h" or "4 h 10 min"."""
    hours, rest = divmod(minutes, MINUTES_PER_HOUR)
    if hours and rest:
        return f"{hours} h {rest} min"
    return f"{hours} h" if hours else f"{rest} min"
