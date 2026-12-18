"""Explicit, loopback-only configuration for local development and tests."""

import os
from functools import cache

from sqlalchemy import create_engine
from sqlalchemy.engine import URL, make_url
from sqlalchemy.exc import ArgumentError
from sqlalchemy.orm import Session


def database_url(*, migration: bool = False) -> URL:
    key, role = ("MIGRATION_DATABASE_URL", "migrator") if migration else ("DATABASE_URL", "runtime")
    # libpq can otherwise connect to an address supplied outside the URL.
    if os.getenv("PGHOSTADDR") or os.getenv("PGSERVICE"):
        raise RuntimeError("Unset inherited PostgreSQL destination overrides")
    try:
        url = make_url(os.environ[key])
    except (KeyError, ArgumentError, ValueError):
        raise RuntimeError(f"Missing or invalid {key}") from None

    if (
        url.drivername != "postgresql+psycopg"
        or url.host != "127.0.0.1"
        or url.port != 55432
        or url.database not in {"qualivern_dev", "qualivern_test"}
        or url.username != f"{url.database}_{role}"
        or not url.password
        or url.query
    ):
        raise RuntimeError(f"Unexpected local target or role in {key}")
    return url


@cache
def runtime_engine():
    return create_engine(
        database_url(), pool_pre_ping=True, hide_parameters=True,
        connect_args={"options": "-csearch_path=public -clock_timeout=4000",
                      "connect_timeout": 5, "require_auth": "scram-sha-256"},
    )


def get_db():
    # Function-scoped dependencies commit before the response is sent.
    with Session(runtime_engine(), expire_on_commit=False) as db, db.begin():
        yield db
