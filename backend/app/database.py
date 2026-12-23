from sqlalchemy import URL, create_engine, text

from app.config import settings

engine = create_engine(
    URL.create(
        "postgresql+psycopg",
        username=settings.postgres_user,
        password=settings.postgres_password.get_secret_value(),
        host=settings.postgres_host,
        database=settings.postgres_db,
    ),
    pool_pre_ping=True,
    connect_args={"connect_timeout": 3},
)


def database_is_up() -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except Exception:
        return False
