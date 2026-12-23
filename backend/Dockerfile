FROM python:3.12-slim AS base
WORKDIR /srv
COPY pyproject.toml alembic.ini ./
COPY app app
COPY migrations migrations
RUN pip install --no-cache-dir .

FROM base AS test
COPY tests tests
RUN pip install --no-cache-dir ".[test]"
CMD ["pytest", "-q"]

FROM base AS runtime
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
