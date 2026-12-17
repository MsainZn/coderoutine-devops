"""Functional analytics for habits.

Every function in this module is *pure*: it only reads the arguments it
receives and returns a new result. Nothing here touches the database, asks
for input, prints, or changes a :class:`src.habit.Habit`. This makes each
calculation easy to test with fixed data and easy to reuse.

Functional techniques used: ``filter`` and ``map`` with lambdas, set and
generator comprehensions, ``sorted`` with a key function, and
``functools.reduce`` to fold sorted periods into streak lengths.

Counting rules
--------------
* Daily habits use local calendar days; weekly habits use Monday-Sunday weeks.
* One or more check-offs inside a period make that period successful;
  extra check-offs in the same period do not count twice.
* A missed period *breaks* the habit and ends the streak.
* The period that is still running is not yet a miss (see :func:`current_streak`).

Mandatory analytics (assignment) and where they live:

=====================================  ==============================
Return all currently tracked habits     :func:`list_habits`
Return habits with the same periodicity :func:`filter_by_periodicity`
Longest streak of all defined habits    :func:`longest_streak_overall`
Longest streak of a given habit         :func:`longest_streak`
=====================================  ==============================
"""

from calendar import monthrange
from datetime import date, timedelta
from functools import reduce
from typing import Iterable, List, Set, Tuple

from src.habit import Habit, WEEKLY


# --------------------------------------------------------------------------
# 1. Listing and filtering
# --------------------------------------------------------------------------
def list_habits(habits: Iterable[Habit]) -> List[Habit]:
    """Return a new list with all currently tracked habits, in input order."""
    return list(habits)


def filter_by_periodicity(habits: Iterable[Habit], periodicity: str) -> List[Habit]:
    """Return only the habits whose periodicity equals ``"daily"`` or ``"weekly"``."""
    return list(filter(lambda habit: habit.periodicity == periodicity, habits))


# --------------------------------------------------------------------------
# 2. Periods
# --------------------------------------------------------------------------
def period_length(periodicity: str) -> timedelta:
    """Return the length of one period: 1 day or 7 days."""
    return timedelta(days=7 if periodicity == WEEKLY else 1)


def period_start(day: date, periodicity: str) -> date:
    """Return the date itself for a daily habit or the Monday of that week for a weekly habit."""
    return day - timedelta(days=day.weekday()) if periodicity == WEEKLY else day


def completed_periods(habit: Habit) -> Set[date]:
    """Find the days or weeks with at least one check-off. Two check-offs in the same period count once."""
    return {period_start(stamp.date(), habit.periodicity) for stamp in habit.completions}


# --------------------------------------------------------------------------
# 3. Streaks
# --------------------------------------------------------------------------
def streak_lengths(habit: Habit) -> Tuple[int, ...]:
    """Return the length of every streak in chronological order.

    Example: completions on Mon, Tue, Wed, Fri for a daily habit give
    ``(3, 1)`` because Thursday was missed. An empty history gives ``()``.
    """
    ordered = sorted(completed_periods(habit))

    if not ordered:
        return ()

    step = period_length(habit.periodicity)

    def extend_or_restart(runs: Tuple[int, ...], pair: Tuple[date, date]) -> Tuple[int, ...]:
        previous, current = pair
        if current - previous == step:
            return runs[:-1] + (runs[-1] + 1,)
        return runs + (1,)

    return reduce(extend_or_restart, zip(ordered, ordered[1:]), (1,))


def longest_streak(habit: Habit) -> int:
    """Return the longest run streak ever reached by ``habit`` (0 if never completed)."""
    return max(streak_lengths(habit), default=0)


def current_streak(habit: Habit, today: date) -> int:
    """Return the streak that is still alive on ``today``.

    The streak counts if the habit was completed in the current period or,
    because the current period is not over yet, in the period just before.
    Otherwise the habit is broken and the result is 0.
    """
    runs = streak_lengths(habit)
    if not runs:
        return 0
    last_done = max(completed_periods(habit))
    this_period = period_start(today, habit.periodicity)
    alive = last_done >= this_period - period_length(habit.periodicity)
    return runs[-1] if alive else 0


def done_in_current_period(habit: Habit, today: date) -> bool:
    """Return ``True`` if the habit was already checked off in the period that contains ``today``."""
    return period_start(today, habit.periodicity) in completed_periods(habit)


def longest_streak_overall(habits: Iterable[Habit]) -> List[Tuple[Habit, int]]:
    """Return the habit(s) with the longest streak of all, as ``(habit, length)`` pairs.

    Several pairs are returned when habits tie. The list is empty when no
    habit has ever been completed. Lengths are counted in periods, so the
    caller should show the unit (days or weeks) of each habit.
    """
    scored = list(map(lambda habit: (habit, longest_streak(habit)), habits))
    best = max((length for _, length in scored), default=0)
    return [pair for pair in scored if best > 0 and pair[1] == best]


# --------------------------------------------------------------------------
# 4. "With which habits did I struggle most last month?"
# --------------------------------------------------------------------------
def monthly_counts(habit: Habit, month: date) -> Tuple[int, int]:
    """Return ``(completed, expected)`` periods of ``habit`` in the month of ``month``.

    * A daily habit is expected on every day from its creation date on.
    * A weekly habit is expected in every week whose Sunday lies in the
      month; a week that started before the habit was created is skipped.
    """
    first = month.replace(day=1)
    days = (first + timedelta(days=offset)
            for offset in range(monthrange(first.year, first.month)[1]))
    period_ends = (day for day in days
                   if habit.periodicity != WEEKLY or day.weekday() == 6)
    expected = {period_start(day, habit.periodicity) for day in period_ends
                if period_start(day, habit.periodicity) >= habit.created_at.date()}
    return len(expected & completed_periods(habit)), len(expected)


def completion_rate(completed: int, expected: int) -> float:
    """Return ``completed / expected`` or ``float('inf')`` when nothing was expected."""
    return completed / expected if expected else float("inf")


def struggle_ranking(habits: Iterable[Habit], month: date) -> List[Tuple[Habit, int, int]]:
    """Rank habits by completion rate in a month, the most-struggled-with first.

    Returns ``(habit, completed, expected)`` rows sorted by ascending rate.
    Habits with nothing expected that month come last. Ties keep input order.
    """
    rows = map(lambda habit: (habit, *monthly_counts(habit, month)), habits)
    return sorted(rows, key=lambda row: completion_rate(row[1], row[2]))
