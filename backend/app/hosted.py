"""Start GUMMY on a free host, where nobody can log in to set up the database.

The host supplies the database owner's address (DIRECT_DATABASE_URL) and a random
APP_DB_PASSWORD. The owner skips row-level security, so serving visitors with it
would let one account's rows reach another. This creates the restricted
``gummy_app`` login, brings the tables up to date, and serves as that login.
"""

from __future__ import annotations

import asyncio
import os
import re
import sys
from pathlib import Path
from urllib.parse import quote, urlsplit

import asyncpg

VERSIONS = Path(__file__).parent / "database/migrations/versions"

SETUP = """
CREATE EXTENSION IF NOT EXISTS vector;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
DO $$ BEGIN
  IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'gummy_app') THEN
    CREATE ROLE gummy_app LOGIN;
  END IF;
END $$;
ALTER ROLE gummy_app PASSWORD '{password}';
GRANT USAGE ON SCHEMA public TO gummy_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO gummy_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public
  GRANT USAGE, SELECT ON SEQUENCES TO gummy_app;
"""


def database_urls(owner_url: str, app_password: str) -> tuple[str, str]:
    """(owner, app) addresses in the form asyncpg accepts.

    Drops ``-pooler`` because migrations need a direct connection, and swaps
    libpq's ``sslmode`` options, which asyncpg rejects, for its own.
    """
    url = urlsplit(owner_url.strip())
    if not (url.hostname and url.username and url.password):
        raise SystemExit("DIRECT_DATABASE_URL must be a full postgresql:// address.")
    host = url.hostname.replace("-pooler.", ".", 1)
    ssl = "" if "sslmode=disable" in url.query else "?ssl=require"
    tail = f"@{host}:{url.port or 5432}{url.path}{ssl}"
    owner = f"postgresql://{url.username}:{url.password}{tail}"
    return owner, f"postgresql://gummy_app:{quote(app_password, safe='')}{tail}"


def newest_revision() -> str:
    text = max(VERSIONS.glob("[0-9]*.py")).read_text(encoding="utf-8")
    match = re.search(r'^revision(?:: str)? = "([^"]+)"', text, re.M)
    if match is None:
        raise SystemExit("The newest migration has no revision id.")
    return match[1]


async def prepare(owner_url: str, app_password: str) -> bool:
    """Set up the restricted login. True when the tables need migrating."""
    connection = await asyncpg.connect(owner_url.replace("?ssl=", "?sslmode="))
    try:
        # A password cannot be a bound parameter in ALTER ROLE.
        await connection.execute(
            SETUP.replace("{password}", app_password.replace("'", "''"))
        )
        # Checked on every start: privacy between accounts depends on it.
        if await connection.fetchval(
            "SELECT rolsuper OR rolbypassrls FROM pg_roles WHERE rolname='gummy_app'"
        ):
            raise SystemExit("gummy_app must not be able to skip row-level security.")
        if not await connection.fetchval("SELECT to_regclass('alembic_version')"):
            return True
        current = await connection.fetchval("SELECT version_num FROM alembic_version")
        return current != newest_revision()
    finally:
        await connection.close()


def main() -> None:
    password = os.environ["APP_DB_PASSWORD"]
    owner, app = database_urls(os.environ["DIRECT_DATABASE_URL"], password)
    os.environ["DIRECT_DATABASE_URL"], os.environ["DATABASE_URL"] = owner, app
    if asyncio.run(prepare(owner, password)):
        from alembic import command
        from alembic.config import Config

        command.upgrade(Config("alembic.ini"), "head")
    # A fresh process, so the settings are read with the addresses set above.
    os.execv(
        sys.executable,
        [sys.executable, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0"]
        + ["--port", os.environ.get("PORT", "8000")],
    )


if __name__ == "__main__":
    main()
