# CodeRoutine DevOps

CodeRoutine is a habit tracker for programming practice written in Python with a SQLite database. This repository takes the command-line version from [MsainZn/CodeRoutine](https://github.com/MsainZn/CodeRoutine) and turns it into a small web application that is tested, packaged and deployed automatically.

| Environment | URL | Deployed when |
|---|---|---|
| dev | https://coderoutine-dev.onrender.com | automatically after every merge to `main` |
| staging | https://coderoutine-staging.onrender.com | after the dev smoke test passed and a reviewer approved |

Both environments run on the Render free tier. A free service sleeps after 15 minutes without traffic, so the first request can take about a minute. The SQLite file lives inside the container and is reset with every deployment; the five example habits are added again on start.

## How a change reaches staging

1. Create a short-lived branch from `main` and open a pull request (GitHub Flow).
2. The `test` job runs all unit tests and fails if coverage drops below 80 %. `main` is protected by a ruleset, so a pull request can only be merged when this check is green.
3. After the merge the pipeline builds one Docker image, tags it with the commit SHA and pushes it to `ghcr.io/msainzn/coderoutine-devops`.
4. `deploy-dev` asks Render to run exactly this image and calls `/health` until the service reports the new commit SHA.
5. `deploy-staging` waits for a required reviewer in the `staging` environment. After the approval the same image is promoted to staging and checked in the same way.

The workflow is in [.github/workflows/pipeline.yml](.github/workflows/pipeline.yml) and the deploy step in [scripts/deploy.sh](scripts/deploy.sh).

## Feedback

* Every request and every change of data is written as one log line to standard output, including the environment and version, and can be read in the Render log view.
* Each job writes a summary with the date, image and health answer to the workflow run page.
* The **Delivery metrics** workflow (started by hand from the Actions tab) measures the change lead time of every merged pull request with [scripts/delivery_metrics.py](scripts/delivery_metrics.py).

## Run it locally

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements-dev.txt
flask --app src.web run            # web app on http://127.0.0.1:5000
python3 -m src.main                # original command-line menu
coverage run -m unittest discover -s tests -v && coverage report
```

With Docker:

```bash
docker build -t coderoutine .
docker run -p 8000:8000 -e APP_ENV=local coderoutine
```

## Layout

| Path | Content |
|---|---|
| `src/habit.py`, `src/storage.py`, `src/analytics.py` | Habit model, SQLite storage and streak calculations |
| `src/main.py` | Command-line menu |
| `src/web.py`, `src/templates/` | Flask web interface, JSON API and `/health` |
| `tests/` | Unit tests for every module |
| `Dockerfile` | Container image run by gunicorn |
| `.github/workflows/` | CI/CD pipeline and delivery metrics |
| `scripts/` | Deploy-and-verify script and the lead time script |
