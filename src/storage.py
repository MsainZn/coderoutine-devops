"""SQLite persistence for habits and their check-offs.

The database has two tables in a one-to-many relationship::

    habits(id, name, periodicity, created_at)
    completions(id, habit_id -> habits.id ON DELETE CASCADE, completed_at)

Timestamps are stored as ISO 8601 text in local time. Only Python's built-in
:mod:`sqlite3` module is used, so no database server or extra package is
needed.

Example::

    >>> with HabitStore(":memory:") as store:
    ...     habit = store.add(Habit("Practise SQL", "weekly"))
    ...     _ = store.check_off(habit)
    ...     len(store.load_all()[0].completions)
    1
"""
import sqlite3
from datetime import datetime
from pathlib import Path
from typing import List, Optional, Union

from src.habit import Habit

_SCHEMA = """
CREATE TABLE IF NOT EXISTS habits (
    id          INTEGER PRIMARY KEY,
    name        TEXT NOT NULL,
    periodicity TEXT NOT NULL CHECK (periodicity IN ('daily', 'weekly')),
    created_at  TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS completions (
    id           INTEGER PRIMARY KEY,
    habit_id     INTEGER NOT NULL REFERENCES habits(id) ON DELETE CASCADE,
    completed_at TEXT NOT NULL
);
"""


class HabitStore:
    """Save, load, check off and delete habits in one SQLite database file.

    Args:
        path: File path of the database, or ``":memory:"`` for a temporary
            database (used by the tests). The file and tables are created
            automatically on first use.

    The store can be used as a context manager so the connection is always
    closed: ``with HabitStore("habits.db") as store: ...``.
    """

    def __init__(self, path: Union[str, Path]) -> None:
        """Open (or create) the database and make sure both tables exist."""
        self._db = sqlite3.connect(str(path))
        self._db.execute("PRAGMA foreign_keys = ON")
        self._db.executescript(_SCHEMA)

    def __enter__(self) -> "HabitStore":
        """Return the open store for use in a ``with`` block."""
        return self

    def __exit__(self, *exc_info) -> None:
        """Close the connection when the ``with`` block ends."""
        self.close()

    def close(self) -> None:
        """Close the database connection. Saved data stays in the file."""
        self._db.close()

    def is_empty(self) -> bool:
        """Return ``True`` if no habit has been saved yet."""
        return self._db.execute("SELECT COUNT(*) FROM habits").fetchone()[0] == 0

    def add(self, habit: Habit) -> Habit:
        """Insert a new habit together with any completions it already has.

        Sets ``habit.id`` to the new database key and returns the habit.
        """
        with self._db:  # one transaction: all rows or none
            cursor = self._db.execute(
                "INSERT INTO habits (name, periodicity, created_at) VALUES (?, ?, ?)",
                (habit.name, habit.periodicity, habit.created_at.isoformat()))
            habit.id = cursor.lastrowid
            self._db.executemany(
                "INSERT INTO completions (habit_id, completed_at) VALUES (?, ?)",
                [(habit.id, stamp.isoformat()) for stamp in habit.completions])
        return habit

    def load_all(self) -> List[Habit]:
        """Return every saved habit, ordered by ID, with its completions in time order."""
        habits = {}
        for key, name, periodicity, created in self._db.execute(
                "SELECT id, name, periodicity, created_at FROM habits ORDER BY id"):
            habits[key] = Habit(name, periodicity, datetime.fromisoformat(created), key)
        for key, stamp in self._db.execute(
                "SELECT habit_id, completed_at FROM completions ORDER BY completed_at"):
            habits[key].completions.append(datetime.fromisoformat(stamp))
        return list(habits.values())

    def check_off(self, habit: Habit, when: Optional[datetime] = None) -> datetime:
        """Record one completion of a saved habit and commit it immediately.

        Args:
            habit: A habit previously returned by :meth:`add` or :meth:`load_all`.
            when: Local completion time; ``None`` means "now".

        Returns:
            The stored timestamp.

        If the database write fails, the in-memory completion is removed
        again before the error is raised, so object and database stay equal.
        """
        stamp = habit.complete(when)
        try:
            with self._db:
                self._db.execute(
                    "INSERT INTO completions (habit_id, completed_at) VALUES (?, ?)",
                    (habit.id, stamp.isoformat()))
        except sqlite3.Error:
            habit.completions.pop()
            raise
        return stamp

    def delete(self, habit_id: int) -> bool:
        """Permanently delete a habit and all its completions.

        Returns ``True`` if a habit with this ID existed.
        """
        with self._db:
            cursor = self._db.execute("DELETE FROM habits WHERE id = ?", (habit_id,))
        return cursor.rowcount > 0
