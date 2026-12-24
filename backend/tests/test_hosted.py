"""The hosted server must never answer visitors as the database owner."""

import pytest

from app.hosted import database_urls, newest_revision


def test_neon_address_becomes_a_direct_owner_and_a_restricted_app_address():
    owner, app = database_urls(
        "postgresql://neondb_owner:p%40ss@ep-x-1-pooler.ap-southeast-1.aws.neon.tech"
        "/neondb?sslmode=require&channel_binding=require",
        "a/b+c=",
    )
    tail = "@ep-x-1.ap-southeast-1.aws.neon.tech:5432/neondb?ssl=require"
    assert owner == "postgresql://neondb_owner:p%40ss" + tail
    assert app == "postgresql://gummy_app:a%2Fb%2Bc%3D" + tail


def test_half_an_address_is_refused():
    with pytest.raises(SystemExit):
        database_urls("ep-x-1.neon.tech/neondb", "x")


def test_newest_revision_matches_what_alembic_would_run():
    from alembic.config import Config
    from alembic.script import ScriptDirectory

    head = ScriptDirectory.from_config(Config("alembic.ini")).get_current_head()
    assert newest_revision() == head
