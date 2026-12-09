"""The clock and the calendar of the game world.

Time only moves when the player does something. Every step and every wait
costs time, and the clock adds it up.

The calendar is simple on purpose: a year has four seasons of 30 days. A
journey from the jungle to the pole takes about 20 days, so the season turns
once or twice on the way without changing every few days.
"""

from dataclasses import dataclass

MINUTES_PER_HOUR = 60
HOURS_PER_DAY = 24
MINUTES_PER_DAY = MINUTES_PER_HOUR * HOURS_PER_DAY
START_HOUR = 8  # a new game starts on day 1 at eight in the morning

SEASONS = ("Spring", "Summer", "Autumn", "Winter")  # a new game starts in spring
DAYS_PER_SEASON = 30
DAYS_PER_YEAR = DAYS_PER_SEASON * len(SEASONS)
MINUTES_PER_YEAR = MINUTES_PER_DAY * DAYS_PER_YEAR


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
    def year(self) -> int:
        """The year of the journey; the first year is year 1."""
        return (self.day - 1) // DAYS_PER_YEAR + 1

    @property
    def season(self) -> str:
        """The name of the season: one of SEASONS."""
        return SEASONS[(self.day - 1) % DAYS_PER_YEAR // DAYS_PER_SEASON]

    @property
    def day_of_season(self) -> int:
        """The day within the season, from 1 to DAYS_PER_SEASON."""
        return (self.day - 1) % DAYS_PER_SEASON + 1

    @property
    def day_of_year(self) -> int:
        """The day within the year, from 1 to DAYS_PER_YEAR."""
        return (self.day - 1) % DAYS_PER_YEAR + 1

    @property
    def year_phase(self) -> float:
        """How far the year is: 0.0 on the first morning of spring, almost 1.0 at the end of winter."""
        return self.minutes % MINUTES_PER_YEAR / MINUTES_PER_YEAR

    @property
    def year_phase_today(self) -> float:
        """How far the year is at noon today.

        The seasons change the map and the water once a day, not every
        minute: everything that follows the season uses this number.
        """
        return (self.day_of_year - 0.5) / DAYS_PER_YEAR

    @property
    def hours(self) -> float:
        """The time of day in hours, with the minutes as a fraction: 14:30 is 14.5."""
        return self.minutes % MINUTES_PER_DAY / MINUTES_PER_HOUR

    @property
    def hour(self) -> int:
        """The hour of the day, from 0 to 23."""
        return self.minutes % MINUTES_PER_DAY // MINUTES_PER_HOUR

    @property
    def minute(self) -> int:
        """The minute of the hour, from 0 to 59."""
        return self.minutes % MINUTES_PER_HOUR

    def describe_date(self) -> str:
        """Return the date as text, for example "Spring, day 12"."""
        return f"{self.season}, day {self.day_of_season}"

    def describe_time(self) -> str:
        """Return the time of day as text, for example "14:30"."""
        return f"{self.hour:02d}:{self.minute:02d}"

    def describe(self) -> str:
        """Return date and time as text, for example "Spring, day 12, 14:30"."""
        return f"{self.describe_date()}, {self.describe_time()}"


def describe_hour(hours: float) -> str:
    """Return a time of day given in hours as text: 6.5 becomes "06:30"."""
    minutes = round(hours * MINUTES_PER_HOUR) % MINUTES_PER_DAY
    return f"{minutes // MINUTES_PER_HOUR:02d}:{minutes % MINUTES_PER_HOUR:02d}"


def describe_duration(minutes: int) -> str:
    """Return a length of time as text, for example "4 h" or "4 h 10 min"."""
    hours, rest = divmod(minutes, MINUTES_PER_HOUR)
    if hours and rest:
        return f"{hours} h {rest} min"
    return f"{hours} h" if hours else f"{rest} min"
