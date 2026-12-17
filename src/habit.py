"""Object-oriented model of a single habit.

A habit is a clearly defined task (``name``) that has to be checked off at
least once per period (``periodicity``). The class keeps the habit's own
state together: when it was created and every moment it was completed.
Analysing that state (streaks, reports) is deliberately *not* done here but
in the functional module :mod:`src.analytics`.

Example::

    >>> from datetime import datetime
    >>> h = Habit("Review earlier code", "daily", created_at=datetime(2021, 2, 1, 8))
    >>> h.complete(datetime(2021, 2, 1, 18))
    datetime.datetime(2021, 2, 1, 18, 0)
    >>> h.period_unit
    'day'
"""

from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

DAILY = "daily"
WEEKLY = "weekly"
PERIODICITIES = (DAILY, WEEKLY)
MAX_NAME_LENGTH = 80


@dataclass
class Habit:
    """A named task with a periodicity and its completion history.

    Attributes:
        name: The task specification, e.g. ``"Solve an exercise independently"``.
        periodicity: Either ``"daily"`` or ``"weekly"``.
        created_at: Local date and time the habit was created. Defaults to now.
        id: Database identifier. ``None`` until :class:`src.storage.HabitStore`
            saves the habit.
        completions: Local timestamps of every check-off, oldest first.

    Raises:
        ValueError: If the name is blank or longer than 80 characters, or the
            periodicity is unknown.
    """

    name: str
    periodicity: str
    created_at: datetime = field(default_factory=datetime.now)
    id: Optional[int] = None
    completions: List[datetime] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Normalise the input and reject incomplete habit definitions."""
        self.name = self.name.strip()
        self.periodicity = self.periodicity.strip().lower()
        if not self.name:
            raise ValueError("The habit needs a non-empty task name.")
        if len(self.name) > MAX_NAME_LENGTH:
            raise ValueError(f"The task name can have at most {MAX_NAME_LENGTH} characters.")
        if self.periodicity not in PERIODICITIES:
            raise ValueError("Periodicity must be 'daily' or 'weekly'.")

    @property
    def period_unit(self) -> str:
        """Return ``"day"`` for daily and ``"week"`` for weekly habits."""
        return "day" if self.periodicity == DAILY else "week"

    def complete(self, when: Optional[datetime] = None) -> datetime:
        """Check the habit off in memory and return the recorded timestamp.

        Args:
            when: Local completion time. ``None`` means "now".

        Raises:
            ValueError: If ``when`` lies before the habit was created.

        Use :meth:`storage.HabitStore.check_off` to record *and* save a
        completion for a habit that is stored in the database.
        """
        when = when or datetime.now()
        if when < self.created_at:
            raise ValueError("A habit cannot be completed before it was created.")
        self.completions.append(when)
        return when

    def __str__(self) -> str:
        """Return the one-line form used in menus, e.g. ``3. Read docs (weekly)``."""
        return f"{self.id}. {self.name} ({self.periodicity})"
