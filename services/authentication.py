from __future__ import annotations

import secrets
import hashlib
from datetime import datetime, timedelta
from typing import Optional

import bcrypt
from sqlalchemy import insert, select, update

from config.settings import (
    APP_ENV,
    LOCKOUT_MINUTES,
    MAX_FAILED_LOGINS,
    MIN_PASSWORD_LENGTH,
)
from database.connection import transaction
from database.repositories import audit_log, users as users_repo
from database.tables import password_reset_tokens
from models.user import User


class AuthError(Exception):
    """Message is safe to show to the user."""


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode(), bcrypt.gensalt()).decode()


def _check(password: str, hashed: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode(), hashed.encode())
    except (ValueError, TypeError):
        return False


def validate_new_password(password: str) -> None:
    if len(password.encode()) > 72:
        raise AuthError("Password must be at most 72 UTF-8 bytes.")
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AuthError(f"Password must be at least {MIN_PASSWORD_LENGTH} characters.")
    if password.isalpha() or password.isdigit():
        raise AuthError("Use a mix of letters and numbers.")


def authenticate(identifier: str, password: str) -> User:
    """Login by email or employee ID. Returns the user or raises AuthError."""
    generic = AuthError("Invalid login or password.")
    user = users_repo.get_by_login(identifier)
    if user is None or not user.is_active:
        raise generic

    now = datetime.utcnow()
    if user.locked_until and user.locked_until > now:
        mins = int((user.locked_until - now).total_seconds() // 60) + 1
        raise AuthError(f"Account locked. Try again in {mins} minute(s).")

    if user.password_hash is None:
        raise AuthError("Use verified email recovery to set your initial password.")

    if not _check(password, user.password_hash):
        attempts = user.failed_attempts + 1
        locked = now + timedelta(minutes=LOCKOUT_MINUTES) if attempts >= MAX_FAILED_LOGINS else None
        users_repo.record_failure(user.id, 0 if locked else attempts, locked)
        audit_log.record("login_failed", user.id)
        raise generic

    users_repo.reset_failures(user.id)
    audit_log.record("login", user.id)
    return user


def set_initial_password(identifier: str, password: str) -> User:
    """First-time setup, only allowed while the account has no password."""
    return reset_password_with_token(identifier, password)


def change_password(user: User, old: str, new: str) -> None:
    if not user.password_hash or not _check(old, user.password_hash):
        raise AuthError("Current password is incorrect.")
    validate_new_password(new)
    users_repo.set_password_hash(user.id, hash_password(new))
    audit_log.record("password_changed", user.id)


def create_reset_token(identifier: str, expiry_hours: int = 2) -> tuple[Optional[str], Optional[User]]:
    user = users_repo.get_by_login(identifier)
    if user is None or not user.is_active:
        return None, None
    with transaction() as conn:
        recent = conn.execute(select(password_reset_tokens.c.id).where(
            password_reset_tokens.c.user_id == user.id,
            password_reset_tokens.c.created_at > datetime.utcnow() - timedelta(minutes=1))).first()
    if recent:
        return None, None
    token = secrets.token_urlsafe(32)
    expires_at = datetime.utcnow() + timedelta(hours=expiry_hours)
    with transaction() as conn:
        conn.execute(
            insert(password_reset_tokens).values(
                user_id=user.id,
                token=hashlib.sha256(token.encode()).hexdigest(),
                expires_at=expires_at,
                is_used=False,
            )
        )
    audit_log.record("password_reset_requested", user.id)
    return token, user


def reset_password_with_token(token: str, new_password: str) -> User:
    validate_new_password(new_password)
    with transaction() as conn:
        row = conn.execute(
            select(password_reset_tokens).where(
                password_reset_tokens.c.token == hashlib.sha256(token.strip().encode()).hexdigest(),
                password_reset_tokens.c.is_used == False,
                password_reset_tokens.c.expires_at > datetime.utcnow(),
            )
        ).first()
        if not row:
            raise AuthError("Invalid or expired password reset link.")
        user_id = row._mapping["user_id"]
        token_id = row._mapping["id"]
        user = users_repo.get_by_id(user_id)
        if not user or not user.is_active:
            raise AuthError("Invalid or expired password reset link.")
        claimed = conn.execute(
            update(password_reset_tokens)
            .where(password_reset_tokens.c.id == token_id, password_reset_tokens.c.is_used == False)
            .values(is_used=True)
        )
        if claimed.rowcount != 1:
            raise AuthError("Invalid or expired password reset link.")
        from database.tables import users
        conn.execute(update(users).where(users.c.id == user_id).values(
            password_hash=hash_password(new_password), must_set_password=False,
            failed_attempts=0, locked_until=None))

    audit_log.record("password_reset_completed", user_id)
    return users_repo.get_by_id(user_id)


def request_password_recovery(identifier: str) -> None:
    """Send a single-use secret only to the account's registered email."""
    import smtplib
    from email.message import EmailMessage
    from config import settings
    if not settings.SMTP_HOST:
        raise AuthError("Email recovery is not configured. Contact your administrator.")
    token, user = create_reset_token(identifier)
    if not token or not user:
        return
    msg = EmailMessage()
    msg["Subject"] = "Nirmaan password setup / recovery"
    msg["From"] = settings.SMTP_FROM
    msg["To"] = user.email
    msg.set_content(f"Enter this single-use token in Password Recovery within two hours:\n{token}")
    try:
        with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=20) as smtp:
            smtp.starttls()
            if settings.SMTP_USERNAME:
                smtp.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
            smtp.send_message(msg)
    except Exception as exc:
        raise AuthError("Recovery email could not be sent. Contact your administrator.") from exc
