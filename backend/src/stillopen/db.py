"""Database connection and schema migrations."""

from pathlib import Path

import psycopg

MIGRATIONS_DIR = Path(__file__).parent / "migrations"


def connect(url: str) -> psycopg.Connection:
    # autocommit makes every transaction explicit: `with conn.transaction():`.
    return psycopg.connect(url, autocommit=True, connect_timeout=5)


def migrate(conn: psycopg.Connection) -> list[str]:
    """Apply migrations that have not run yet and return their names."""
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS schema_migrations (
            name        text PRIMARY KEY,
            applied_at  timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    applied = {row[0] for row in conn.execute("SELECT name FROM schema_migrations")}

    new = []
    for path in sorted(MIGRATIONS_DIR.glob("*.sql")):
        if path.name in applied:
            continue
        # The migration and its record succeed or fail together.
        with conn.transaction():
            conn.execute(path.read_text(encoding="utf-8"))
            conn.execute("INSERT INTO schema_migrations (name) VALUES (%s)", (path.name,))
        new.append(path.name)
    return new
