import importlib

import pytest


@pytest.fixture()
def auth(tmp_path, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", f"sqlite:///{tmp_path/'t.db'}")
    import config.settings as s
    importlib.reload(s)
    import database.connection as c
    importlib.reload(c)
    c.init_schema()
    import database.repositories.users as ur
    importlib.reload(ur)
    import services.authentication as a
    importlib.reload(a)
    ur.create(employee_id="e1", email="A@x.com", full_name="A", password_hash=a.hash_password("secret123"))
    return a


def test_login_by_email_and_employee_id(auth):
    assert auth.authenticate("a@x.com", "secret123").employee_id == "E1"
    assert auth.authenticate("E1", "secret123").email == "a@x.com"


def test_wrong_password_and_lockout(auth):
    for _ in range(5):
        with pytest.raises(auth.AuthError):
            auth.authenticate("a@x.com", "bad")
    with pytest.raises(auth.AuthError, match="locked"):
        auth.authenticate("a@x.com", "secret123")


def test_weak_password_rejected(auth):
    with pytest.raises(auth.AuthError):
        auth.validate_new_password("short")


def test_recovery_hashed_single_use_and_expiry(auth):
    from sqlalchemy import select, update
    from database.connection import transaction
    from database.tables import password_reset_tokens
    token, user = auth.create_reset_token("e1")
    with transaction() as conn:
        stored = conn.execute(select(password_reset_tokens.c.token)).scalar()
    assert stored != token
    assert auth.reset_password_with_token(token, "replacement123").id == user.id
    with pytest.raises(auth.AuthError):
        auth.reset_password_with_token(token, "replacement456")
    with transaction() as conn:
        from datetime import datetime, timedelta
        conn.execute(update(password_reset_tokens).values(created_at=datetime.utcnow()-timedelta(minutes=2)))
    expired, _ = auth.create_reset_token("e1", expiry_hours=-1)
    with pytest.raises(auth.AuthError):
        auth.reset_password_with_token(expired, "replacement456")


def test_unset_password_requires_verified_token(auth):
    from database.repositories import users
    users.create(employee_id="invite", email="invite@example.test", full_name="Invite")
    with pytest.raises(auth.AuthError):
        auth.authenticate("invite", "anything")
    with pytest.raises(auth.AuthError):
        auth.set_initial_password("invite", "replacement123")
