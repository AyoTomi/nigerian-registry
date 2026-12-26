# FROM python:3.12-slim AS base
# WORKDIR /srv
# COPY pyproject.toml alembic.ini ./
# COPY app app
# COPY migrations migrations
# RUN pip install --no-cache-dir .

# FROM base AS test
# COPY tests tests
# RUN pip install --no-cache-dir ".[test]"
# CMD ["pytest", "-q"]

# FROM base AS runtime
# CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]

FROM python:3.12-slim AS base
WORKDIR /srv

# Libraries: rebuilt only when pyproject.toml changes
COPY pyproject.toml alembic.ini ./
RUN mkdir app && touch app/__init__.py \
 && pip install --no-cache-dir setuptools ".[test]" \
 && rm -rf app build *.egg-info

# Application code: rebuilt when the code changes
COPY app app
COPY migrations migrations
RUN pip install --no-cache-dir --no-deps --no-build-isolation --force-reinstall .

FROM base AS test
COPY tests tests
CMD ["pytest", "-q"]

FROM base AS runtime
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
