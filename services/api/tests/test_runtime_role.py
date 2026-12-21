"""Re-run end-to-end flows with the API on the runtime role, which has only the grants the service
gets. The rest of the suite connects as the migrator, so it cannot catch a missing privilege.

Synthetic users are committed by the migrator, because the runtime role may not create accounts,
and deleted again after each test. Everything the API writes stays in one rolled-back transaction.
"""

import pytest
from sqlalchemy import create_engine, delete
from sqlalchemy.orm import Session

from app import auth, database, main
from app.core import POLICY
from app.models import AccountGrant, Appearance, AuthIdentity, User

# Collected here, so they use this module's db and make_user fixtures.
from tests.test_case_reviews import (  # noqa: F401
    review_data, test_approval_requires_current_confirmation_and_preserves_history,
    test_baseline_change_closes_queue_and_prevents_stale_approval,
)
from tests.test_impact import (  # noqa: F401
    test_activation_compares_each_assertion_and_holds_unmapped_clauses,
    test_mapping_a_changed_criterion_rule_recomputes_an_equivalent_outcome,
    test_reconciliation_recomputes_truth_and_only_a_rebase_moves_the_case, test_removed_clause_and_superseded_baseline,
)
from tests.test_trace import test_a_new_baseline_makes_cases_stale_and_old_approval_historical  # noqa: F401


@pytest.fixture(scope="module")
def runtime_engine():
    url = database.database_url()
    if url.database != "qualivern_test" or url.username != "qualivern_test_runtime":
        pytest.fail("The runtime-role tests need the qualivern_test runtime URL from python scripts/m01.py test.")
    engine = create_engine(url, hide_parameters=True,
                           connect_args={"options": "-csearch_path=public -clock_timeout=4000"})
    yield engine
    engine.dispose()


@pytest.fixture
def seeded(test_engine):
    """User IDs committed by the migrator for this test. Always removed afterwards."""
    ids = []
    yield ids
    if ids:
        with Session(test_engine) as admin, admin.begin():
            for model in (AccountGrant, Appearance, AuthIdentity):
                admin.execute(delete(model).where(model.user_id.in_(ids)))
            admin.execute(delete(User).where(User.id.in_(ids)))


@pytest.fixture
def db(runtime_engine, seeded, monkeypatch):
    with runtime_engine.connect() as conn:
        outer = conn.begin()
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


@pytest.fixture
def make_user(test_engine, seeded, password_hash):
    def create(name, creator=False):
        with Session(test_engine, expire_on_commit=False) as admin, admin.begin():
            item = User(display_name=name)
            admin.add(item)
            admin.flush()
            admin.add_all([Appearance(user_id=item.id),
                           AuthIdentity(user_id=item.id, email_normalized=f"{name.casefold()}@example.com",
                                        password_hash=password_hash)])
            if creator:
                admin.add(AccountGrant(user_id=item.id, capability="create_project", policy_version=POLICY))
        seeded.append(item.id)
        return item
    return create
