"""Web interface of CodeRoutine (Flask).

The web layer is a thin shell around the existing modules: storage stays in
:class:`src.storage.HabitStore` and every calculation stays in
:mod:`src.analytics`. It adds three things that a deployed service needs:

* ``GET /`` shows all habits with their streaks and lets a user create,
  check off or delete a habit.
* ``GET /api/habits`` returns the same data as JSON.
* ``GET /health`` reports the running version (the Git commit the image was
  built from) and the environment name, so the pipeline can check that the
  right build is live after a deployment.

Configuration comes from environment variables, so the same container image
runs unchanged in every environment:

==============  ==============================  ===========================
Variable        Meaning                         Default
==============  ==============================  ===========================
``APP_ENV``     Name of the environment         ``local``
``APP_VERSION`` Git commit SHA of the build     ``local``
``DB_PATH``     SQLite database file            ``data/web.sqlite3``
==============  ==============================  ===========================

Run it locally with::

    flask --app src.web run          # development server
    gunicorn "src.web:create_app()"  # as in the container
"""

import logging
import os
import sqlite3
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Optional

from flask import Flask, abort, g, jsonify, redirect, render_template, request, url_for

from src import analytics
from src.habit import Habit
from src.sample_data import predefined_habits
from src.storage import HabitStore

DEFAULT_DB = Path(__file__).resolve().parents[1] / "data" / "web.sqlite3"


def _configure_logging(app: Flask) -> None:
    """Write one log line per event to standard output, where the platform collects it."""
    handler = logging.StreamHandler(sys.stdout)
    handler.setFormatter(logging.Formatter(
        "%(asctime)s %(levelname)s env=%(env)s version=%(version)s %(message)s"))
    handler.addFilter(_ContextFilter(app.config["ENVIRONMENT"], app.config["VERSION"]))
    app.logger.handlers = [handler]
    app.logger.setLevel(logging.INFO)
    app.logger.propagate = False


class _ContextFilter(logging.Filter):
    """Add the environment and version to every log record."""

    def __init__(self, env: str, version: str) -> None:
        super().__init__()
        self.env, self.version = env, version[:7]

    def filter(self, record: logging.LogRecord) -> bool:
        record.env, record.version = self.env, self.version
        return True


def create_app(db_path: Optional[str] = None) -> Flask:
    """Create the Flask application.

    Args:
        db_path: SQLite file to use. ``None`` reads ``DB_PATH`` from the
            environment. The tests pass a temporary file.

    On the first start (empty database) the five predefined habits are
    saved, so a fresh environment always shows example data.
    """
    app = Flask(__name__)
    app.config["DB_PATH"] = str(db_path or os.environ.get("DB_PATH", DEFAULT_DB))
    app.config["ENVIRONMENT"] = os.environ.get("APP_ENV", "local")
    app.config["VERSION"] = os.environ.get("APP_VERSION", "local")
    _configure_logging(app)

    Path(app.config["DB_PATH"]).parent.mkdir(parents=True, exist_ok=True)
    with HabitStore(app.config["DB_PATH"]) as store:
        if store.is_empty():
            for habit in predefined_habits():
                store.add(habit)
            app.logger.info("database_seeded habits=5 path=%s", app.config["DB_PATH"])
    app.logger.info("app_started")

    @app.before_request
    def start_timer() -> None:
        g.started = time.perf_counter()

    @app.after_request
    def log_request(response):
        """Write one line per request with status and duration (health checks only at debug level)."""
        duration_ms = (time.perf_counter() - g.get("started", time.perf_counter())) * 1000
        level = logging.DEBUG if request.path == "/health" and response.status_code == 200 else logging.INFO
        app.logger.log(level, "request method=%s path=%s status=%s duration_ms=%.1f",
                       request.method, request.path, response.status_code, duration_ms)
        return response

    def open_store() -> HabitStore:
        return HabitStore(app.config["DB_PATH"])

    def find(habits, habit_id: int) -> Habit:
        for habit in habits:
            if habit.id == habit_id:
                return habit
        abort(404, description=f"There is no habit with ID {habit_id}.")

    def summary(habit: Habit) -> dict:
        today = datetime.now().date()
        return {
            "id": habit.id,
            "name": habit.name,
            "periodicity": habit.periodicity,
            "created_at": habit.created_at.isoformat(timespec="minutes"),
            "check_offs": len(habit.completions),
            "current_streak": analytics.current_streak(habit, today),
            "longest_streak": analytics.longest_streak(habit),
            "done_this_period": analytics.done_in_current_period(habit, today),
            "unit": habit.period_unit,
        }

    @app.get("/")
    def index():
        with open_store() as store:
            habits = [summary(h) for h in analytics.list_habits(store.load_all())]
        habits.sort(key=lambda h: h["current_streak"], reverse=True)
        return render_template("index.html", habits=habits, error=request.args.get("error"),
                               env=app.config["ENVIRONMENT"], version=app.config["VERSION"])

    @app.post("/habits")
    def create_habit():
        try:
            habit = Habit(request.form.get("name", ""), request.form.get("periodicity", ""))
        except ValueError as error:
            app.logger.warning("habit_rejected reason=%r", str(error))
            return redirect(url_for("index", error=str(error)), code=303)
        with open_store() as store:
            store.add(habit)
        app.logger.info("habit_created id=%s periodicity=%s", habit.id, habit.periodicity)
        return redirect(url_for("index"), code=303)

    @app.post("/habits/<int:habit_id>/check")
    def check_off(habit_id: int):
        with open_store() as store:
            habit = find(store.load_all(), habit_id)
            store.check_off(habit)
        app.logger.info("habit_checked_off id=%s", habit_id)
        return redirect(url_for("index"), code=303)

    @app.post("/habits/<int:habit_id>/delete")
    def delete_habit(habit_id: int):
        with open_store() as store:
            if not store.delete(habit_id):
                abort(404, description=f"There is no habit with ID {habit_id}.")
        app.logger.info("habit_deleted id=%s", habit_id)
        return redirect(url_for("index"), code=303)

    @app.get("/api/habits")
    def api_habits():
        with open_store() as store:
            return jsonify([summary(h) for h in store.load_all()])

    @app.get("/health")
    def health():
        try:
            with open_store() as store:
                store.is_empty()
        except sqlite3.Error as error:
            app.logger.error("health_failed error=%r", str(error))
            return jsonify(status="error", detail=str(error)), 503
        return jsonify(status="ok", environment=app.config["ENVIRONMENT"],
                       version=app.config["VERSION"])

    return app
