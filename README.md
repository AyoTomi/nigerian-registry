# Nigerian Registry (M0)

    cp .env.example .env        # set a password
    docker compose up --build
    docker compose run --rm worker

- Frontend: http://localhost:5173
- Health: http://localhost:8000/api/v1/health
- API docs: http://localhost:8000/docs

Backend tests (Python 3.12+), from `backend/`:

    pip install -e ".[test]" && pytest

Start version control with `git init`.
