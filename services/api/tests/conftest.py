"""Integration tests use one rollback-only outer transaction per test."""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, delete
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


def pytest_addoption(parser):
    parser.addoption("--runtime-role", action="store_true",
                     help="Run the API on qualivern_test_runtime, with only the grants the service has.")


def pytest_configure(config):
    config.addinivalue_line("markers", "migrator_only(reason): the test sets up or reads data the runtime role "
                                       "may not, so --runtime-role skips it")


def pytest_collection_modifyitems(config, items):
    if not config.getoption("--runtime-role"):
        return
    for item in items:
        if marker := item.get_closest_marker("migrator_only"):
            item.add_marker(pytest.mark.skip(reason="migrator only: " + marker.args[0]))


@pytest.fixture(scope="session")
def runtime(request):
    return request.config.getoption("--runtime-role")


@pytest.fixture(scope="session")
def api_engine(runtime, test_engine):
    """The engine the API runs on. The migrator by default, the service's runtime role with --runtime-role."""
    if not runtime:
        yield test_engine
        return
    url = database.database_url()
    if url.database != "qualivern_test" or url.username != "qualivern_test_runtime":
        pytest.fail("--runtime-role needs the qualivern_test runtime URL from python scripts/m01.py test.")
    engine = create_engine(url, hide_parameters=True,
                           connect_args={"options": "-csearch_path=public -clock_timeout=4000"})
    yield engine
    engine.dispose()


@pytest.fixture
def seeded(runtime, test_engine):
    """Users the migrator committed for a runtime-role test. Always removed afterwards."""
    ids = []
    yield ids
    if ids:
        with Session(test_engine) as admin, admin.begin():
            for model in (AccountGrant, Appearance, AuthIdentity):
                admin.execute(delete(model).where(model.user_id.in_(ids)))
            admin.execute(delete(User).where(User.id.in_(ids)))


@pytest.fixture
def db(api_engine, runtime, seeded, monkeypatch):
    with api_engine.connect() as conn:
        outer = conn.begin()
        if runtime:
            assert conn.exec_driver_sql("SELECT current_user").scalar() == "qualivern_test_runtime"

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
def make_user(db, runtime, test_engine, seeded, password_hash):
    def rows(target, name, creator):
        item = User(display_name=name)
        target.add(item)
        target.flush()
        target.add_all([Appearance(user_id=item.id),
                        AuthIdentity(user_id=item.id, email_normalized=f"{name.casefold()}@example.com",
                                     password_hash=password_hash)])
        if creator:
            target.add(AccountGrant(user_id=item.id, capability="create_project", policy_version=POLICY))
        return item

    def create(name, creator=False):
        if not runtime:
            item = rows(db, name, creator)
            db.commit()
            return item
        # The runtime role cannot create accounts, so the migrator commits them.
        with Session(test_engine, expire_on_commit=False) as admin, admin.begin():
            item = rows(admin, name, creator)
        seeded.append(item.id)
        return item
    return create


@pytest.fixture
def user(make_user):
    return make_user("Morgan", creator=True)


@pytest.fixture
def client(db, user):
    with TestClient(main.app, base_url="https://localhost:8443") as api:
        yield api
