"""Cookie sessions: an HMAC-signed token naming the user, its expiry and a password fingerprint.

Changing a password (fingerprint) or deactivating the account ends every session,
matching the Streamlit app's behaviour. Mutating requests must carry the
X-Requested-With header, which a cross-site HTML form cannot set (CSRF guard).
"""
from __future__ import annotations

import base64
import hashlib
import hmac
import json
import os
import secrets
import time
from pathlib import Path

from fastapi import Depends, HTTPException, Request, status

from .bootstrap import ROOT

COOKIE = "nirmaan_session"
IDLE_SECONDS = 30 * 60  # same 30-minute inactivity timeout as the Streamlit app
SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def _secret() -> bytes:
    value = os.environ.get("APP_SECRET_KEY")
    if value:
        return value.encode()
    path = ROOT / "backend" / ".secret_key"
    if not path.exists():
        path.write_text(secrets.token_hex(32))
        path.chmod(0o600)
    return path.read_text().strip().encode()


def _b64(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def _unb64(text: str) -> bytes:
    return base64.urlsafe_b64decode(text + "=" * (-len(text) % 4))


def fingerprint(user) -> str:
    return hashlib.sha256((user.password_hash or "").encode()).hexdigest()[:24]


def issue(user) -> str:
    payload = _b64(json.dumps({"uid": user.id, "exp": int(time.time()) + IDLE_SECONDS, "fp": fingerprint(user)}).encode())
    sig = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
    return f"{payload}.{sig}"


def read(token: str) -> dict | None:
    try:
        payload, sig = token.split(".", 1)
        expected = _b64(hmac.new(_secret(), payload.encode(), hashlib.sha256).digest())
        if not hmac.compare_digest(sig, expected):
            return None
        data = json.loads(_unb64(payload))
        return data if data.get("exp", 0) > time.time() else None
    except (ValueError, json.JSONDecodeError):
        return None


def set_session(response, user, request: Request) -> None:
    response.set_cookie(COOKIE, issue(user), max_age=IDLE_SECONDS, httponly=True, samesite="lax",
                        secure=request.url.scheme == "https", path="/")


def current_user(request: Request):
    from database.repositories import users as users_repo

    if request.method not in SAFE_METHODS and request.headers.get("x-requested-with") != "nirmaan":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "Missing request header.")
    data = read(request.cookies.get(COOKIE, ""))
    user = users_repo.get_by_id(data["uid"]) if data else None
    if not user or not user.is_active or data["fp"] != fingerprint(user):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Please sign in.")
    request.state.user = user  # lets the middleware slide the session expiry
    return user


def requires(permission: str):
    def check(user=Depends(current_user)):
        from services.permissions import has_permission

        if not has_permission(user, permission):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "You do not have permission for this action.")
        return user

    return check
