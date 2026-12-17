"""Unit tests of CodeRoutine (62 tests in 5 files).

What has to be installed
------------------------
The web tests need Flask (``pip install -r requirements-dev.txt``). All
other tests use only ``unittest`` from the Python standard library. Check Python on macOS
in Terminal with::

    python3 --version
    python3 -m unittest --help

Run the tests from the project root (the folder containing src/ and tests/)
-------------------------------------------------------------------------
All tests, with one line per test::

    python3 -m unittest discover -s tests -v

One file, one class or one single test::

    python3 -m unittest tests.test_habit -v
    python3 -m unittest tests.test_analytics.LongestStreakTests -v
    python3 -m unittest tests.test_analytics.LongestStreakTests.test_leap_day -v

The last lines must read ``Ran 62 tests`` and ``OK``. Every test prints a
one-line description of what it checks, for example
``28 Feb, 29 Feb and 1 Mar 2020 form one streak of 3 days. ... ok``.

What is tested
--------------
* test_habit.py (10 tests): creating a Habit, input checks, check-offs.
* test_storage.py (7 tests): saving and reloading with SQLite, delete,
  error handling. A temporary database file is used.
* test_analytics.py (25 tests): the four required analyses on the four week
  example data, current streaks, calendar edge cases, the monthly report and
  that no function changes its input.
* test_menu.py (5 tests): whole menu sessions with typed input that is
  simulated, including wrong input.
* test_web.py (15 tests): the web pages, the JSON API and the health check,
  using Flask's test client and a temporary database.

The tests never touch the real database ``data/coderoutine.sqlite3``. They use
an in-memory database or a temporary folder that is removed afterwards.
"""
