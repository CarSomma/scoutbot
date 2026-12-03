"""Connect to the pgvector Postgres started by compose.yaml.

Run a quick check with:  uv run python -m scoutbot.db.connection
"""

import psycopg
from pgvector.psycopg import register_vector
from pydantic import ValidationError

from scoutbot.config import PostgresSettings
from scoutbot.interfaces import DatabaseUnavailableError


def connect() -> psycopg.Connection:
    """Open a connection using the values from .env, or raise DatabaseUnavailableError."""
    try:
        settings = PostgresSettings()
    except ValidationError as e:
        raise DatabaseUnavailableError(
            f"Postgres settings are missing or invalid. Check the POSTGRES_* values in .env.\n{e}"
        ) from e
    try:
        conn = psycopg.connect(
            host=settings.postgres_host,
            port=settings.postgres_port,
            user=settings.postgres_user,
            password=settings.postgres_password.get_secret_value(),
            dbname=settings.postgres_db,
        )
    except psycopg.OperationalError as e:
        raise DatabaseUnavailableError(
            f"Cannot reach Postgres at {settings.postgres_host}:{settings.postgres_port}."
            f" Is it running (docker compose up -d)?\n{e}"
        ) from e
    try:
        # ensure the pgvector extension is available, and commit it so the
        # connection is handed out with no transaction left open
        conn.execute("CREATE EXTENSION IF NOT EXISTS vector")
        register_vector(conn)  # register the vector type with psycopg
        conn.commit()
    except psycopg.Error as e:
        conn.close()
        raise DatabaseUnavailableError(
            f"Connected to Postgres, but could not enable pgvector.\n{e}"
        ) from e
    return conn


if __name__ == "__main__":
    with connect() as conn:
        print(conn.execute("SELECT version()").fetchone())
        print(
            "pgvector:",
            conn.execute(
                "SELECT extversion FROM pg_extension WHERE extname = 'vector'"
            ).fetchone(),
        )
