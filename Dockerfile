# Container image of the CodeRoutine web application.
# The pipeline builds it once per commit on main and promotes the same image
# from dev to staging, so only configuration differs between environments.
FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DB_PATH=/tmp/coderoutine.sqlite3

WORKDIR /app
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY src ./src

# The commit SHA is passed in by the pipeline and shown by /health.
ARG APP_VERSION=local
ENV APP_VERSION=${APP_VERSION}

RUN useradd --create-home appuser
USER appuser

EXPOSE 8000
CMD ["sh", "-c", "exec gunicorn --bind 0.0.0.0:${PORT:-8000} --workers 1 --threads 4 --access-logfile - 'src.web:create_app()'"]
