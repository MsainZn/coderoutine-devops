"""Tests of the Flask web interface (src/web.py).

Each test starts the app on a new temporary SQLite file and sends requests
with Flask's test client, so no server or network is needed.

Run only this file from the project folder::

    python3 -m unittest tests.test_web -v
"""
import os
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.web import create_app


class WebTests(unittest.TestCase):
    """Pages, the JSON API and the health check."""

    def setUp(self):
        self.folder = TemporaryDirectory()
        self.db = Path(self.folder.name) / "web.sqlite3"
        env = {"APP_ENV": "test", "APP_VERSION": "abc1234def"}
        with patch.dict(os.environ, env):
            self.app = create_app(self.db)
        self.client = self.app.test_client()

    def tearDown(self):
        self.folder.cleanup()

    def habits(self):
        return self.client.get("/api/habits").get_json()

    def test_health_reports_version_and_environment(self):
        """/health returns status ok with the build version and the environment name."""
        response = self.client.get("/health")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.get_json(),
                         {"status": "ok", "environment": "test", "version": "abc1234def"})

    def test_first_start_shows_the_five_predefined_habits(self):
        """An empty database is filled with the five example habits on the first start."""
        page = self.client.get("/").get_data(as_text=True)
        self.assertIn("Solve an exercise independently", page)
        self.assertIn("environment: test", page)
        self.assertEqual(len(self.habits()), 5)

    def test_second_start_does_not_add_the_examples_again(self):
        """Restarting the app on the same database keeps five habits, not ten."""
        create_app(self.db)
        self.assertEqual(len(self.habits()), 5)

    def test_create_habit(self):
        """A habit created with the form is saved and listed."""
        response = self.client.post("/habits", data={"name": "Practise SQL", "periodicity": "weekly"})
        self.assertEqual(response.status_code, 303)
        created = self.habits()[-1]
        self.assertEqual((created["name"], created["periodicity"]), ("Practise SQL", "weekly"))

    def test_invalid_habit_is_explained(self):
        """A blank name is rejected and the reason is shown on the page."""
        response = self.client.post("/habits", data={"name": "  ", "periodicity": "daily"},
                                    follow_redirects=True)
        self.assertIn("non-empty task name", response.get_data(as_text=True))
        self.assertEqual(len(self.habits()), 5)

    def test_overlong_name_is_explained(self):
        """A name over 80 characters is rejected with a message instead of breaking the table."""
        response = self.client.post("/habits", data={"name": "x" * 81, "periodicity": "daily"},
                                    follow_redirects=True)
        self.assertIn("at most 80 characters", response.get_data(as_text=True))
        self.assertEqual(len(self.habits()), 5)

    def test_check_off_counts_and_starts_a_streak(self):
        """Checking off a habit adds one completion and gives a current streak of 1."""
        self.client.post("/habits", data={"name": "Read docs", "periodicity": "daily"})
        habit_id = self.habits()[-1]["id"]
        self.client.post(f"/habits/{habit_id}/check")
        habit = self.habits()[-1]
        self.assertEqual((habit["check_offs"], habit["current_streak"]), (1, 1))

    def test_page_shows_whether_a_habit_is_done_this_period(self):
        """A new habit is open; after a check-off it is done for the current period."""
        self.client.post("/habits", data={"name": "Read docs", "periodicity": "daily"})
        self.assertFalse(self.habits()[-1]["done_this_period"])
        self.client.post(f"/habits/{self.habits()[-1]['id']}/check")
        self.assertTrue(self.habits()[-1]["done_this_period"])

    def test_unknown_habit_returns_404(self):
        """Checking off a habit ID that does not exist returns 404."""
        self.assertEqual(self.client.post("/habits/999/check").status_code, 404)

    def test_delete_habit(self):
        """Deleting a habit removes it together with its history."""
        response = self.client.post("/habits/1/delete")
        self.assertEqual(response.status_code, 303)
        self.assertNotIn(1, [h["id"] for h in self.habits()])
        self.assertEqual(len(self.habits()), 4)

    def test_delete_unknown_habit_returns_404(self):
        """Deleting a habit ID that does not exist returns 404 and changes nothing."""
        self.assertEqual(self.client.post("/habits/999/delete").status_code, 404)
        self.assertEqual(len(self.habits()), 5)

    def test_api_contains_streaks(self):
        """The JSON API reports the longest streak from the example data."""
        best = {h["name"]: h["longest_streak"] for h in self.habits()}
        self.assertEqual(best["Solve an exercise independently"], 28)

    def test_every_request_is_logged_with_status_and_duration(self):
        """A page request writes one log line with method, path, status and duration."""
        with self.assertLogs(self.app.logger, "INFO") as logs:
            self.client.get("/api/habits")
        line = logs.output[-1]
        for text in ("request method=GET", "path=/api/habits", "status=200", "duration_ms="):
            self.assertIn(text, line)

    def test_successful_health_checks_are_not_logged_at_info_level(self):
        """The platform calls /health often, so successful checks stay out of the normal log."""
        with self.assertLogs(self.app.logger, "INFO") as logs:
            self.client.get("/health")
            self.app.logger.info("marker")
        self.assertEqual(logs.output, ["INFO:src.web:marker"])

    def test_health_fails_when_the_database_cannot_be_opened(self):
        """/health returns 503 when the database is not reachable."""
        self.app.config["DB_PATH"] = str(Path(self.folder.name) / "missing" / "x.sqlite3")
        self.assertEqual(self.client.get("/health").status_code, 503)


if __name__ == "__main__":
    unittest.main()
