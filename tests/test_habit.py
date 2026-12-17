"""Unit tests for the Habit class (object-oriented model).

10 tests: a new habit is checked (name, periodicity, creation time) and
check-offs are recorded correctly. No database is needed.

Run only this file from the project folder::

    python3 -m unittest tests.test_habit -v
"""
import unittest
from datetime import datetime

from src.habit import Habit


class HabitCreationTests(unittest.TestCase):
    """Creating habits and validating their definition."""

    def test_name_and_periodicity_are_normalised(self):
        """Surrounding spaces are removed and the periodicity is lower-cased."""
        habit = Habit("  Review code ", " WEEKLY ")
        self.assertEqual((habit.name, habit.periodicity), ("Review code", "weekly"))

    def test_creation_time_is_recorded_automatically(self):
        """A habit created without a timestamp gets the current time."""
        before = datetime.now()
        habit = Habit("Read docs", "daily")
        self.assertTrue(before <= habit.created_at <= datetime.now())

    def test_blank_name_is_rejected(self):
        """A task needs a name."""
        with self.assertRaises(ValueError):
            Habit("   ", "daily")

    def test_overlong_name_is_rejected(self):
        """A task name may have 80 characters but not 81."""
        self.assertEqual(len(Habit("x" * 80, "daily").name), 80)
        with self.assertRaises(ValueError):
            Habit("x" * 81, "daily")

    def test_unknown_periodicity_is_rejected(self):
        """Only daily and weekly are supported."""
        with self.assertRaises(ValueError):
            Habit("Practise SQL", "yearly")

    def test_period_unit(self):
        """The unit is used to print streak lengths."""
        self.assertEqual(Habit("A", "daily").period_unit, "day")
        self.assertEqual(Habit("B", "weekly").period_unit, "week")


class HabitCompletionTests(unittest.TestCase):
    """Checking habits off."""

    def test_complete_records_and_returns_the_timestamp(self):
        """complete() stores the given time and returns it."""
        habit = Habit("Read", "daily", datetime(2021, 1, 1, 8))
        stamp = habit.complete(datetime(2021, 1, 1, 9))
        self.assertEqual(habit.completions, [stamp])

    def test_complete_without_argument_uses_now(self):
        """Without a timestamp the current time is used."""
        habit = Habit("Read", "daily")
        stamp = habit.complete()
        self.assertLessEqual(stamp, datetime.now())

    def test_histories_are_independent(self):
        """Each habit owns its own completion list."""
        first, second = Habit("A", "daily"), Habit("B", "daily")
        first.complete()
        self.assertEqual(len(first.completions), 1)
        self.assertEqual(second.completions, [])

    def test_completion_before_creation_is_rejected(self):
        """A habit cannot be done before it exists; nothing is stored."""
        habit = Habit("Read", "weekly", datetime(2021, 1, 2))
        with self.assertRaises(ValueError):
            habit.complete(datetime(2021, 1, 1))
        self.assertEqual(habit.completions, [])


if __name__ == "__main__":
    unittest.main()
