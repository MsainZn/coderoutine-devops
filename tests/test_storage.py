"""Unit tests for SQLite persistence (HabitStore).

7 tests: habits and check-offs are written to a SQLite file in a temporary
folder, the store is closed and opened again, and the data is compared.
Deleting and a failed write are tested as well.

Run only this file from the project folder::

    python3 -m unittest tests.test_storage -v
"""
import sqlite3
import unittest
from datetime import datetime
from pathlib import Path
from tempfile import TemporaryDirectory

from src.habit import Habit
from src.sample_data import predefined_habits
from src.storage import HabitStore


class HabitStoreTests(unittest.TestCase):
    """Saving, loading, checking off and deleting habits."""

    def test_data_survives_closing_and_reopening(self):
        """Habits and check-offs persist between sessions in a real file."""
        with TemporaryDirectory() as folder:
            path = Path(folder) / "habits.sqlite3"
            habit = Habit("Review a friend's code", "daily")
            with HabitStore(path) as store:
                store.add(habit)
                store.check_off(habit)
                store.check_off(habit)
            with HabitStore(path) as store:
                self.assertEqual(store.load_all(), [habit])

    def test_new_store_is_empty(self):
        """A fresh database has no habits."""
        with HabitStore(":memory:") as store:
            self.assertTrue(store.is_empty())
            store.add(Habit("SQL", "daily"))
            self.assertFalse(store.is_empty())

    def test_add_assigns_ids(self):
        """add() sets a unique database ID on each habit."""
        with HabitStore(":memory:") as store:
            first = store.add(Habit("A", "daily"))
            second = store.add(Habit("B", "weekly"))
            self.assertNotEqual(first.id, second.id)

    def test_delete_removes_only_the_selected_habit_and_its_history(self):
        """Deleting cascades to completions but leaves other habits intact."""
        with HabitStore(":memory:") as store:
            daily, weekly = Habit("SQL", "daily"), Habit("SQL", "weekly")
            for habit in (daily, weekly):
                store.add(habit)
                store.check_off(habit)
            self.assertTrue(store.delete(daily.id))
            self.assertEqual(store.load_all(), [weekly])
            self.assertEqual(store._db.execute("SELECT COUNT(*) FROM completions").fetchone()[0], 1)

    def test_delete_unknown_id_returns_false(self):
        """Deleting a missing ID changes nothing."""
        with HabitStore(":memory:") as store:
            self.assertFalse(store.delete(42))

    def test_failed_write_keeps_object_and_database_in_sync(self):
        """A check-off for an unsaved habit fails and is not kept in memory."""
        with HabitStore(":memory:") as store:
            ghost = Habit("SQL", "weekly", datetime(2020, 1, 1), id=999)
            with self.assertRaises(sqlite3.IntegrityError):
                store.check_off(ghost)
            self.assertEqual(ghost.completions, [])

    def test_predefined_habits_round_trip(self):
        """All 5 example habits and 77 check-offs are stored and reloaded."""
        with HabitStore(":memory:") as store:
            for habit in predefined_habits():
                store.add(habit)
            loaded = store.load_all()
            self.assertEqual([h.name for h in loaded], [h.name for h in predefined_habits()])
            self.assertEqual(len(loaded), 5)
            self.assertEqual(sum(len(h.completions) for h in loaded), 77)


if __name__ == "__main__":
    unittest.main()
