import asyncio
import json
from pathlib import Path

import httpx
import pytest
from openapi_spec_validator import OpenAPIV31SpecValidator
from sqlalchemy import create_engine
from sqlalchemy.engine import URL

from app.database import database_url
from app.main import app


@pytest.fixture(autouse=True)
def isolated_test_environment(monkeypatch):
    for key in ("PGHOSTADDR", "PGSERVICE", "DATABASE_URL", "MIGRATION_DATABASE_URL"):
        monkeypatch.delenv(key, raising=False)


def test_m01_route_inventory_matches_contract():
    spec = json.loads((Path(__file__).resolve().parents[3] / "docs/api/openapi.json").read_bytes())
    expected = {(verb.upper(), "/api/v1" + path, spec_op["operationId"])
                for path, operations in spec["paths"].items()
                for verb, spec_op in operations.items()}
    implemented = {(verb.upper(), path, op["operationId"])
                   for path, operations in app.openapi()["paths"].items()
                   for verb, op in operations.items()}
    assert implemented == expected

    async def smoke():
        transport = httpx.ASGITransport(app=app)
        async with app.router.lifespan_context(app), httpx.AsyncClient(
            transport=transport, base_url="https://localhost:8443"
        ) as client:
            assert (await client.get("/openapi.json")).status_code == 404

    asyncio.run(smoke())


def test_m01_design_contract_is_valid_openapi_31():
    path = Path(__file__).resolve().parents[3] / "docs/api/openapi.json"
    spec = json.loads(path.read_bytes())
    assert spec["openapi"].startswith("3.1.")
    OpenAPIV31SpecValidator(spec).validate()


def local_url(target: str, role: str) -> URL:
    # Synthetic input for configuration checks only. Never opened.
    return URL.create(
        "postgresql+psycopg",
        username=f"qualivern_{target}_{role}",
        password="synthetic",
        host="127.0.0.1",
        port=55432,
        database=f"qualivern_{target}",
    )


@pytest.mark.parametrize("target", ["dev", "test"])
@pytest.mark.parametrize("migration", [True, False])
def test_driver_and_separate_roles(monkeypatch, target, migration):
    key = "MIGRATION_DATABASE_URL" if migration else "DATABASE_URL"
    url = local_url(target, "migrator" if migration else "runtime")
    monkeypatch.setenv(key, url.render_as_string(hide_password=False))
    configured = database_url(migration=migration)
    assert configured == url
    engine = create_engine(configured)
    try:
        assert engine.dialect.driver == "psycopg"
    finally:
        engine.dispose()
    monkeypatch.delenv(key)
    with pytest.raises(RuntimeError):
        database_url(migration=migration)


@pytest.mark.parametrize(
    "change",
    [
        {"username": "qualivern_dev_runtime"},
        {"database": "qualivern_test"},
        {"host": "example.invalid"},
        {"port": 5432},
        {"query": {"host": "example.invalid"}},
    ],
)
def test_migrations_reject_wrong_targets_without_disclosing_url(monkeypatch, change):
    url = local_url("dev", "migrator").set(**change)
    monkeypatch.setenv("MIGRATION_DATABASE_URL", url.render_as_string(hide_password=False))
    with pytest.raises(RuntimeError) as error:
        database_url(migration=True)
    assert "synthetic" not in str(error.value)


@pytest.mark.parametrize("key", ["PGHOSTADDR", "PGSERVICE"])
def test_reject_destination_overrides(monkeypatch, key):
    url = local_url("dev", "runtime")
    monkeypatch.setenv("DATABASE_URL", url.render_as_string(hide_password=False))
    monkeypatch.setenv(key, "test-override")
    with pytest.raises(RuntimeError, match="destination overrides"):
        database_url()
