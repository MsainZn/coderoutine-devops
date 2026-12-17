"""End-to-end tests of the command line menu with scripted keyboard input.

5 tests. ``unittest.mock.patch`` replaces ``input()`` with a fixed list of
answers, so whole sessions run without a person typing. The printed text
is captured and checked.

Run only this file from the project folder::

    python3 -m unittest tests.test_menu -v
"""
import unittest
from contextlib import redirect_stdout
from io import StringIO
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src import main


def session(db_path, *keys, add_examples=False):
    """Run the menu with the given inputs and return everything it printed."""
    output = StringIO()
    with patch("builtins.input", side_effect=keys), redirect_stdout(output):
        main.run(db_path, add_examples=add_examples)
    return output.getvalue()


class MenuTests(unittest.TestCase):
    """The user flows described in the README."""

    def test_create_check_off_inspect_and_delete_persist_between_sessions(self):
        """Create, check off, inspect and delete a habit over several app sessions."""
        with TemporaryDirectory() as folder:
            db = Path(folder) / "test.sqlite3"
            session(db, "1", "Practise SQL", "1", "3", "1", "", "0")
            out = session(db, "2", "5", "1", "7", "1", "4", "1", "no", "0")
            for text in ("Practise SQL", "1 check-offs", "longest streak 1 day", "Nothing deleted"):
                self.assertIn(text, out)
            session(db, "4", "1", "YES", "0")
            self.assertIn("No habits to show", session(db, "2", "0"))

    def test_predefined_habits_and_analytics(self):
        """The five example habits are loaded and options 2, 6, 8 and 9 answer correctly."""
        out = session(":memory:", "2", "6", "2", "8", "9", "2021-02", "0", add_examples=True)
        for text in ("5 predefined habits", "Refactor an older solution",
                     "'Solve an exercise independently' with 28 days",
                     "Struggled most with: Review earlier code", "50.0%"):
            self.assertIn(text, out)

    def test_check_off_in_the_past(self):
        """A forgotten check-off can be entered with an earlier date and time."""
        out = session(":memory:", "3", "4", "2021-03-01 09:30", "0", add_examples=True)
        self.assertIn("at 2021-03-01 09:30", out)

    def test_invalid_input_is_explained_and_the_menu_continues(self):
        """Wrong input is explained and the menu keeps running."""
        out = session(":memory:", "x", "1", "Bad", "yearly", "5", "99",
                      "9", "9999-01", "3", "1", "tomorrow", "6", "2", "0", add_examples=True)
        for text in ("choose a number", "1 (daily) or 2 (weekly)", "listed IDs",
                     "already ended", "YYYY-MM-DD", "Refactor an older solution"):
            self.assertIn(text, out)

    def test_empty_database(self):
        """Analytics on an empty database print a clear message instead of failing."""
        out = session(":memory:", "8", "9", "2021-02", "3", "0")
        for text in ("No habit has been checked off", "No habit was due", "no habits yet"):
            self.assertIn(text, out)


if __name__ == "__main__":
    unittest.main()
