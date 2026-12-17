"""The five predefined habits with four weeks of example tracking data.

The data covers Monday 1 to Sunday 28 February 2021 (exactly four
Monday-Sunday weeks). Fixed dates make the expected results known in
advance, so the same data serves as demo content in the app and as the
test fixture in ``tests/``.

==========================================  ========  ==========================  =============
Habit                                        Period    Completed                   Longest streak
==========================================  ========  ==========================  =============
Solve an exercise independently              daily     every day                   28 days
Explain a concept in your own words          daily     every day except 15 Feb     14 days
Review earlier code                          daily     odd dates (+2nd on 1 Feb)   1 day
Refactor an older solution                   weekly    all 4 weeks                 4 weeks
Revisit and fix a previous error             weekly    weeks 1, 2 and 4            2 weeks
==========================================  ========  ==========================  =============
"""

from datetime import datetime
from typing import List

from src.habit import Habit

FIXTURE_MONTH = datetime(2021, 2, 1).date()

_PATTERNS = [
    ("Solve an exercise independently", "daily", list(range(1, 29))),
    ("Explain a concept in your own words", "daily", [d for d in range(1, 29) if d != 15]),
    ("Review earlier code", "daily", list(range(1, 29, 2))),
    ("Refactor an older solution", "weekly", [4, 11, 18, 25]),
    ("Revisit and fix a previous error", "weekly", [3, 14, 27]),
]


def predefined_habits() -> List[Habit]:
    """Return five new, unsaved habits with their four-week example histories.

    "Review earlier code" gets a second check-off on 1 February to show that
    two completions in one period still count as one successful period.
    """
    habits = []
    for name, periodicity, days in _PATTERNS:
        habit = Habit(name, periodicity, created_at=datetime(2021, 2, 1, 8, 0))
        for day in days:
            habit.complete(datetime(2021, 2, day, 18, 0))
        habits.append(habit)
    habits[2].complete(datetime(2021, 2, 1, 20, 30))
    return habits
