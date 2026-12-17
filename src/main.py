"""Command line interface of CodeRoutine.

Start the interactive menu with::

    python3 -m src.main                 # uses data/coderoutine.sqlite3
    python3 -m src.main --db my.sqlite3 # uses another database file

On the very first start (when the database file does not exist yet) the five
predefined habits with four weeks of example data are added, so every
feature can be tried at once. They can be deleted like any other habit.

This module only talks to the user. It delegates storage to
:class:`src.storage.HabitStore` and all calculations to :mod:`src.analytics`.
"""

import argparse
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import List, Optional

from src import analytics
from src.habit import Habit
from src.sample_data import predefined_habits
from src.storage import HabitStore

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "coderoutine.sqlite3"

MENU = """
 1  Create a habit               6  List daily or weekly habits
 2  List all habits              7  Streaks of one habit
 3  Check off a habit            8  Longest streak of all habits
 4  Delete a habit               9  Struggle report for a month
 5  Show a habit's history       0  Exit"""


# --------------------------------------------------------------------------
# Small input helpers
# --------------------------------------------------------------------------
def ask_periodicity() -> str:
    """Ask for a periodicity; accept ``1``/``daily`` or ``2``/``weekly``."""
    answer = input("Periodicity - 1 daily, 2 weekly: ").strip().lower()
    periodicity = {"1": "daily", "2": "weekly"}.get(answer, answer)
    if periodicity not in ("daily", "weekly"):
        raise ValueError("Please choose 1 (daily) or 2 (weekly).")
    return periodicity


def ask_habit(habits: List[Habit]) -> Habit:
    """Show the habits and return the one whose ID the user types."""
    if not habits:
        raise ValueError("There are no habits yet. Choose 1 to create one.")
    for habit in habits:
        print(" ", habit)
    answer = input("Habit ID: ").strip()
    for habit in habits:
        if str(habit.id) == answer:
            return habit
    raise ValueError("Please type one of the listed IDs.")


def ask_completion_time(now: datetime) -> datetime:
    """Ask when the task was done. Enter means *now*; past times may be typed.

    Accepted formats: ``YYYY-MM-DD HH:MM`` or ``YYYY-MM-DD`` (counted as 12:00).
    """
    answer = input("Completed when? Enter = now, or YYYY-MM-DD [HH:MM]: ").strip()
    if not answer:
        return now
    for pattern in ("%Y-%m-%d %H:%M", "%Y-%m-%d"):
        try:
            when = datetime.strptime(answer, pattern)
        except ValueError:
            continue
        if pattern == "%Y-%m-%d":
            when = when.replace(hour=12)
        if when > now:
            raise ValueError("A habit cannot be completed in the future.")
        return when
    raise ValueError("Please use the format YYYY-MM-DD or YYYY-MM-DD HH:MM.")


def ask_month(today: date) -> date:
    """Ask for a finished month (``YYYY-MM``); Enter selects the previous month."""
    default = (today.replace(day=1) - timedelta(days=1)).strftime("%Y-%m")
    answer = input(f"Month YYYY-MM [Enter = {default}]: ").strip() or default
    try:
        month = datetime.strptime(answer, "%Y-%m").date()
    except ValueError:
        raise ValueError("Please use the format YYYY-MM, e.g. 2021-02.") from None
    if month >= today.replace(day=1):
        raise ValueError("Please choose a month that has already ended.")
    return month


def plural(count: int, unit: str) -> str:
    """Return e.g. ``1 day`` or ``14 days``."""
    return f"{count} {unit}{'' if count == 1 else 's'}"


# --------------------------------------------------------------------------
# Output helpers
# --------------------------------------------------------------------------
def print_table(habits: List[Habit], today: date) -> None:
    """Print habits with their creation date, check-offs and streaks."""
    if not habits:
        print("No habits to show.")
        return
    print(f"{'ID':>3}  {'Habit':<38}{'Period':<8}{'Created':<12}{'Done':>5}{'Current':>9}{'Best':>6}")
    for habit in habits:
        print(f"{habit.id:>3}  {habit.name[:37]:<38}{habit.periodicity:<8}"
              f"{habit.created_at:%Y-%m-%d}  {len(habit.completions):>5}"
              f"{analytics.current_streak(habit, today):>9}{analytics.longest_streak(habit):>6}")
    print("Current/Best = streak length in days (daily) or weeks (weekly).")


def print_struggle_report(habits: List[Habit], month: date) -> None:
    """Print the monthly completion rate of every habit, weakest first."""
    rows = analytics.struggle_ranking(habits, month)
    print(f"Completion in {month:%B %Y} (most struggled-with first)")
    ranked = [(h, done, total) for h, done, total in rows if total]
    for habit, done, total in ranked:
        print(f"  {done:>2}/{total:<2} {done / total:7.1%}  {habit.name} ({habit.periodicity})")
    for habit, _, _ in rows:
        if habit not in [row[0] for row in ranked]:
            print(f"  not due  {habit.name} (created after this month)")
    if not ranked:
        print("No habit was due in that month.")
        return
    lowest = analytics.completion_rate(ranked[0][1], ranked[0][2])
    weakest = [h.name for h, d, t in ranked if analytics.completion_rate(d, t) == lowest]
    print("Struggled most with: " + ", ".join(weakest))


# --------------------------------------------------------------------------
# Menu actions
# --------------------------------------------------------------------------
def handle(store: HabitStore, choice: str, now: Optional[datetime] = None) -> None:
    """Carry out one menu option. Data is reloaded so every action sees saved state."""
    now = now or datetime.now()
    habits = store.load_all()
    if choice == "1":
        habit = store.add(Habit(input("Task name: "), ask_periodicity()))
        print(f"Created habit {habit}. Check it off with option 3.")
    elif choice == "2":
        print_table(analytics.list_habits(habits), now.date())
    elif choice == "3":
        habit = ask_habit(habits)
        stamp = store.check_off(habit, ask_completion_time(now))
        print(f"Checked off '{habit.name}' at {stamp:%Y-%m-%d %H:%M}. "
              f"Current streak: {plural(analytics.current_streak(habit, now.date()), habit.period_unit)}.")
    elif choice == "4":
        habit = ask_habit(habits)
        if input(f"Delete '{habit.name}' and its history? Type YES to confirm: ").strip() == "YES":
            store.delete(habit.id)
            print("Deleted.")
        else:
            print("Nothing deleted.")
    elif choice == "5":
        habit = ask_habit(habits)
        print(f"'{habit.name}' ({habit.periodicity}), created {habit.created_at:%Y-%m-%d %H:%M}, "
              f"{len(habit.completions)} check-offs:")
        for stamp in habit.completions:
            print(f"  {stamp:%Y-%m-%d %H:%M}  ({stamp:%A})")
    elif choice == "6":
        print_table(analytics.filter_by_periodicity(habits, ask_periodicity()), now.date())
    elif choice == "7":
        habit = ask_habit(habits)
        print(f"'{habit.name}': longest streak "
              f"{plural(analytics.longest_streak(habit), habit.period_unit)}, current streak "
              f"{plural(analytics.current_streak(habit, now.date()), habit.period_unit)}.")
    elif choice == "8":
        winners = analytics.longest_streak_overall(habits)
        if not winners:
            print("No habit has been checked off yet.")
        for habit, length in winners:
            print(f"Longest streak of all habits: '{habit.name}' with {plural(length, habit.period_unit)}.")
    elif choice == "9":
        print_struggle_report(habits, ask_month(now.date()))
    else:
        print("Please choose a number from 0 to 9.")


def run(db_path, add_examples: bool = False) -> None:
    """Show the menu in a loop until the user chooses 0.

    Args:
        db_path: Database file (or ``":memory:"``).
        add_examples: Save the five predefined habits first (used on first start).
    """
    with HabitStore(db_path) as store:
        if add_examples:
            for habit in predefined_habits():
                store.add(habit)
            print("First start: 5 predefined habits with 4 weeks of example data (Feb 2021)")
            print("were added. You can delete them any time with option 4.")
        while True:
            print("\n=== CodeRoutine - programming habit tracker ===" + MENU)
            choice = input("Choose an option: ").strip()
            if choice == "0":
                print("Goodbye. All changes are saved.")
                return
            try:
                handle(store, choice)
            except (ValueError, sqlite3.Error) as error:
                print("Sorry:", error)


def main() -> None:
    """Parse the command line and start the menu."""
    parser = argparse.ArgumentParser(description="CodeRoutine habit tracker")
    parser.add_argument("--db", type=Path, default=DEFAULT_DB,
                        help=f"SQLite database file (default: {DEFAULT_DB})")
    args = parser.parse_args()
    try:
        args.db.parent.mkdir(parents=True, exist_ok=True)
        run(args.db, add_examples=not args.db.exists())
    except (EOFError, KeyboardInterrupt):
        print("\nGoodbye. All changes are saved.")
    except (OSError, sqlite3.Error) as error:
        raise SystemExit(f"Cannot open the database {args.db}: {error}")


if __name__ == "__main__":
    main()
