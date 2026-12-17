# CodeRoutine DevOps

CodeRoutine is a habit tracker for programming practice written in Python with a SQLite database. This repository takes the command-line version from [MsainZn/CodeRoutine](https://github.com/MsainZn/CodeRoutine) and turns it into a small web application that is tested, packaged and deployed automatically.

## Run it locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
flask --app src.web run            # web app on http://127.0.0.1:5000
python3 -m src.main                # original command-line menu
coverage run -m unittest discover -s tests -v && coverage report
```

The web app shows all habits with their streaks, lets you create a habit and check one off, offers the same data as JSON under `/api/habits`, and reports its version under `/health`. On the first start the five example habits are added.

## Container image

Every merge to `main` builds one Docker image, tags it with the commit SHA and pushes it to `ghcr.io/msainzn/coderoutine-devops`. The image runs the web app with gunicorn on the port given in `PORT` (default 8000).

```bash
docker run -p 8000:8000 -e APP_ENV=local ghcr.io/msainzn/coderoutine-devops:latest
```
