"""Integration tests use one rollback-only outer transaction per test."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session

from app import auth, database, main
from app.core import POLICY
from app.models import AccountGrant, Appearance, AuthIdentity, User
from app.security import hash_password


@pytest.fixture(scope="session")
def test_engine():
    url = database.database_url(migration=True)
    if url.database != "qualivern_test":
        pytest.fail("Use python scripts/m01.py test against the disposable target only.")
    engine = create_engine(url, hide_parameters=True)
    with engine.connect() as conn:
        row = conn.exec_driver_sql(
            "SELECT current_database(), current_user, inet_server_port(), host(inet_server_addr())"
        ).one()
        assert tuple(row) == ("qualivern_test", "qualivern_test_migrator", 55432, "127.0.0.1")
    yield engine
    engine.dispose()


@pytest.fixture
def db(test_engine, monkeypatch):
    with test_engine.connect() as conn:
        outer = conn.begin()

        def session():
            return Session(conn, join_transaction_mode="create_savepoint", expire_on_commit=False)

        def transaction():
            with session() as nested, nested.begin():
                yield nested

        monkeypatch.setattr(auth, "limits", auth.LoginLimits())
        monkeypatch.setattr(main, "runtime_engine", lambda: conn)
        main.app.dependency_overrides[database.get_db] = transaction
        try:
            with session() as db:
                yield db
        finally:
            main.app.dependency_overrides.clear()
            outer.rollback()


@pytest.fixture(scope="session")
def password_hash():
    return hash_password("correct synthetic password")


@pytest.fixture
def make_user(db, password_hash):
    def create(name, creator=False):
        item = User(display_name=name)
        db.add(item)
        db.flush()
        db.add_all([Appearance(user_id=item.id),
                    AuthIdentity(user_id=item.id, email_normalized=f"{name.casefold()}@example.com",
                                 password_hash=password_hash)])
        if creator:
            db.add(AccountGrant(user_id=item.id, capability="create_project", policy_version=POLICY))
        db.commit()
        return item
    return create


@pytest.fixture
def user(make_user):
    return make_user("Morgan", creator=True)


@pytest.fixture
def client(db, user):
    with TestClient(main.app, base_url="https://localhost:8443") as api:
        yield api
