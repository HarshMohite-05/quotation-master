"""Hosted account initialization must be private, atomic and non-destructive."""
import sys
from types import SimpleNamespace

import pytest
from sqlalchemy import create_engine, select


@pytest.fixture()
def bootstrap(tmp_path, monkeypatch):
    import database.connection as connection
    from services import account_bootstrap
    from services.authentication import hash_password

    engine = create_engine(f"sqlite:///{tmp_path / 'bootstrap.db'}")
    monkeypatch.setattr(connection, "_engine", engine)
    connection.init_schema()
    records = []
    monkeypatch.setattr(account_bootstrap, "get_secret", lambda key, default=None: records)
    hashed = hash_password("ExamplePass123")

    def employee(identifier, role="employee"):
        return dict(employee_id=identifier, email=f"{identifier}@example.test",
                    full_name=f"Test {identifier}", role=role, password_hash=hashed)

    yield account_bootstrap.bootstrap_accounts, records, employee, engine
    engine.dispose()


def test_empty_secrets_do_not_create_a_default_login(bootstrap):
    initialize, _, _, _ = bootstrap
    assert initialize() == 0


def test_seed_accounts_once_and_preserve_changed_passwords(bootstrap):
    from database.tables import users
    from services.authentication import _check, hash_password

    initialize, records, employee, engine = bootstrap
    records.extend([employee("admin1", "admin"), employee("staff1")])
    assert initialize() == 2
    with engine.begin() as conn:
        rows = conn.execute(select(users)).mappings().all()
        assert {r["employee_id"] for r in rows} == {"ADMIN1", "STAFF1"}
        assert all(r["is_active"] and not r["must_set_password"] for r in rows)
        assert all(_check("ExamplePass123", r["password_hash"]) for r in rows)
        changed = hash_password("ChangedPass456")
        conn.execute(users.update().where(users.c.employee_id == "STAFF1").values(password_hash=changed))
    records.append(employee("extra1"))
    assert initialize() == 0
    with engine.connect() as conn:
        rows = conn.execute(select(users)).mappings().all()
        assert len(rows) == 2
        assert next(r for r in rows if r["employee_id"] == "STAFF1")["password_hash"] == changed


@pytest.mark.parametrize("problem", ["plaintext", "duplicate", "no_admin", "missing_field"])
def test_invalid_configuration_never_imports_partial_accounts(bootstrap, problem):
    from database.tables import users

    initialize, records, employee, engine = bootstrap
    records.extend([employee("admin1", "admin"), employee("staff1")])
    if problem == "plaintext":
        records[1]["password_hash"] = "ExamplePass123"
    elif problem == "duplicate":
        records[1]["employee_id"] = "ADMIN1"
    elif problem == "no_admin":
        records[0]["role"] = "employee"
    else:
        del records[1]["email"]
    with pytest.raises(ValueError):
        initialize()
    with engine.connect() as conn:
        assert not conn.execute(select(users)).all()


def test_managed_streamlit_secrets_and_environment_precedence(monkeypatch):
    import config.settings as settings

    monkeypatch.setattr(settings, "_local_secrets", lambda: {})
    monkeypatch.setitem(sys.modules, "streamlit", SimpleNamespace(secrets={"TEST_DEPLOY_SECRET": "managed"}))
    monkeypatch.delenv("TEST_DEPLOY_SECRET", raising=False)
    assert settings.get_secret("TEST_DEPLOY_SECRET") == "managed"
    assert settings.get_secret("MISSING_DEPLOY_SECRET", "fallback") == "fallback"
    monkeypatch.setenv("TEST_DEPLOY_SECRET", "environment")
    assert settings.get_secret("TEST_DEPLOY_SECRET") == "environment"
