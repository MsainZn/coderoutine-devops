"""Unit tests for the functional analytics module.

25 tests. Most of them use the four week example data (fixture) from
sample_data.py, whose correct answers were counted by hand in advance:

===================================  ===========  ==============
Habit                                Periodicity  Longest streak
===================================  ===========  ==============
Solve an exercise independently      daily        28 days
Explain a concept in your own words  daily        14 days
Review earlier code                  daily        1 day
Refactor an older solution           weekly       4 weeks
Revisit and fix a previous error     weekly       2 weeks
===================================  ===========  ==============

Other tests build small habits by hand to check edge cases such as the
turn of the year, a leap day and check-offs twice on the same day.

Run only this file from the project folder::

    python3 -m unittest tests.test_analytics -v
"""
import unittest
from copy import deepcopy
from datetime import date, datetime

from src import analytics
from src.habit import Habit
from src.sample_data import FIXTURE_MONTH, predefined_habits


def make_habit(periodicity, *timestamps, created="2019-01-01"):
    """Return an unsaved habit with completions at the given ISO timestamps."""
    habit = Habit("Practise SQL", periodicity, datetime.fromisoformat(created))
    for stamp in timestamps:
        habit.complete(datetime.fromisoformat(stamp))
    return habit


class ListAndFilterTests(unittest.TestCase):
    """Mandatory analytics 1 and 2."""

    def test_list_habits_returns_all_tracked_habits(self):
        """All five tracked habits are returned."""
        habits = predefined_habits()
        self.assertEqual(analytics.list_habits(habits), habits)

    def test_filter_by_periodicity(self):
        """Daily and weekly habits are separated correctly."""
        habits = predefined_habits()
        self.assertEqual(analytics.filter_by_periodicity(habits, "daily"), habits[:3])
        self.assertEqual(analytics.filter_by_periodicity(habits, "weekly"), habits[3:])
        self.assertEqual(analytics.filter_by_periodicity([], "daily"), [])


class LongestStreakTests(unittest.TestCase):
    """Mandatory analytics 3 and 4, including calendar edge cases."""

    def test_fixture_longest_streak_per_habit(self):
        """Known answers: 28 days, 14 days, 1 day, 4 weeks, 2 weeks."""
        self.assertEqual(list(map(analytics.longest_streak, predefined_habits())),
                         [28, 14, 1, 4, 2])

    def test_fixture_longest_streak_overall(self):
        """Solve an exercise independently wins with 28 days."""
        habits = predefined_habits()
        self.assertEqual(analytics.longest_streak_overall(habits), [(habits[0], 28)])

    def test_empty_history_has_no_streak(self):
        """A habit that was never done has a streak of 0."""
        habit = make_habit("daily")
        self.assertEqual(analytics.longest_streak(habit), 0)
        self.assertEqual(analytics.longest_streak_overall([habit]), [])
        self.assertEqual(analytics.longest_streak_overall([]), [])

    def test_single_completion_is_a_streak_of_one(self):
        """One check-off gives a streak of 1."""
        self.assertEqual(analytics.longest_streak(make_habit("weekly", "2020-05-02")), 1)

    def test_duplicates_in_one_day_count_once_and_order_does_not_matter(self):
        """Two check-offs on one day count once, the order of input does not matter."""
        habit = make_habit("daily", "2021-01-04", "2020-12-31", "2021-01-01",
                           "2021-01-01T17:20", "2021-01-02")
        self.assertEqual(analytics.streak_lengths(habit), (3, 1))
        self.assertEqual(analytics.longest_streak(habit), 3)

    def test_weeks_run_monday_to_sunday_across_new_year(self):
        """Thu 31 Dec and Sun 3 Jan are the same week; Mon 4 Jan is the next."""
        habit = make_habit("weekly", "2020-12-31", "2021-01-03", "2021-01-04")
        self.assertEqual(analytics.longest_streak(habit), 2)

    def test_leap_day(self):
        """28 Feb, 29 Feb and 1 Mar 2020 form one streak of 3 days."""
        habit = make_habit("daily", "2020-02-28", "2020-02-29", "2020-03-01")
        self.assertEqual(analytics.longest_streak(habit), 3)

    def test_missed_week_breaks_the_streak(self):
        """A week without a check-off ends a weekly streak."""
        habit = make_habit("weekly", "2021-02-07", "2021-02-15")
        self.assertEqual(analytics.streak_lengths(habit), (1, 1))

    def test_ties_are_all_reported(self):
        """If two habits share the longest streak, both are reported."""
        daily = make_habit("daily", "2021-02-01")
        weekly = make_habit("weekly", "2021-02-01")
        self.assertEqual(analytics.longest_streak_overall([daily, weekly]),
                         [(daily, 1), (weekly, 1)])


class CurrentStreakTests(unittest.TestCase):
    """Detecting whether a habit is still alive or broken."""

    def test_running_period_is_not_yet_a_miss(self):
        """Done yesterday and the day before: streak 2 is still alive today."""
        habit = make_habit("daily", "2021-03-08", "2021-03-09")
        self.assertEqual(analytics.current_streak(habit, date(2021, 3, 10)), 2)

    def test_missed_period_breaks_the_habit(self):
        """A whole missed day breaks the habit, the current streak is 0."""
        habit = make_habit("daily", "2021-03-08", "2021-03-09")
        self.assertEqual(analytics.current_streak(habit, date(2021, 3, 11)), 0)

    def test_weekly_current_streak(self):
        """Fixture weekly habit, checked in the week after February 2021."""
        refactor = predefined_habits()[3]
        self.assertEqual(analytics.current_streak(refactor, date(2021, 3, 3)), 4)
        self.assertEqual(analytics.current_streak(refactor, date(2021, 3, 8)), 0)

    def test_never_completed(self):
        """A habit without check-offs has a current streak of 0."""
        self.assertEqual(analytics.current_streak(make_habit("daily"), date(2021, 1, 1)), 0)


class CurrentPeriodTests(unittest.TestCase):
    """Whether a habit is already done in the running day or week."""

    def test_daily_done_today(self):
        """A daily habit checked off today is done for the current period."""
        self.assertTrue(analytics.done_in_current_period(
            make_habit("daily", "2021-02-10T09:00"), date(2021, 2, 10)))

    def test_daily_done_yesterday_is_open_today(self):
        """A daily habit checked off yesterday is still open today."""
        self.assertFalse(analytics.done_in_current_period(
            make_habit("daily", "2021-02-09T23:30"), date(2021, 2, 10)))

    def test_weekly_done_on_monday_counts_for_the_whole_week(self):
        """A weekly habit checked off on Monday is done until Sunday of that week."""
        self.assertTrue(analytics.done_in_current_period(
            make_habit("weekly", "2021-02-08T09:00"), date(2021, 2, 11)))

    def test_weekly_done_last_week_is_open(self):
        """A weekly habit checked off on Sunday is open again on Monday."""
        self.assertFalse(analytics.done_in_current_period(
            make_habit("weekly", "2021-02-07T20:00"), date(2021, 2, 8)))


class MonthlyStruggleTests(unittest.TestCase):
    """'With which habits did I struggle most last month?'"""

    def test_fixture_month_counts(self):
        """February 2021 counts are 28/28, 27/28, 14/28, 4/4 and 3/4."""
        self.assertEqual([analytics.monthly_counts(h, FIXTURE_MONTH) for h in predefined_habits()],
                         [(28, 28), (27, 28), (14, 28), (4, 4), (3, 4)])

    def test_fixture_weakest_habit_is_ranked_first(self):
        """Review earlier code (50 %) is the habit struggled with most."""
        habits = predefined_habits()
        ranking = analytics.struggle_ranking(habits, FIXTURE_MONTH)
        self.assertIs(ranking[0][0], habits[2])  # Review earlier code, 50 %

    def test_week_belongs_to_the_month_of_its_sunday(self):
        """The week of 29 Mar to 4 Apr 2021 is counted in April."""
        habit = make_habit("weekly", "2021-03-30")
        self.assertEqual(analytics.monthly_counts(habit, date(2021, 4, 1)), (1, 4))
        self.assertEqual(analytics.monthly_counts(habit, date(2021, 3, 1)), (0, 4))

    def test_week_started_before_creation_is_not_expected(self):
        """A week that began before the habit existed is not due."""
        habit = make_habit("weekly", "2021-02-03", "2021-02-08", created="2021-02-03")
        self.assertEqual(analytics.monthly_counts(habit, FIXTURE_MONTH), (1, 3))

    def test_habits_not_yet_due_come_last(self):
        """A habit created after the month is ranked last, not first."""
        due = make_habit("daily", "2021-02-28", created="2021-02-28")
        later = make_habit("weekly", created="2021-03-01")
        self.assertEqual(analytics.struggle_ranking([later, due], FIXTURE_MONTH),
                         [(due, 1, 1), (later, 0, 0)])


class PurityTests(unittest.TestCase):
    """Functional programming: analytics never change their input."""

    def test_inputs_are_unchanged(self):
        """No analytics function changes the habits it receives."""
        habits = predefined_habits()
        before = deepcopy(habits)
        analytics.list_habits(habits)
        analytics.filter_by_periodicity(habits, "weekly")
        analytics.longest_streak_overall(habits)
        analytics.current_streak(habits[0], date(2021, 3, 1))
        analytics.struggle_ranking(habits, FIXTURE_MONTH)
        self.assertEqual(habits, before)


if __name__ == "__main__":
    unittest.main()
