from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel

from .. import serializers
from ..security import COOKIE, current_user, set_session

router = APIRouter(prefix="/api/auth", tags=["auth"])


class Login(BaseModel):
    identifier: str
    password: str


class ChangePassword(BaseModel):
    current_password: str
    new_password: str


class RecoveryRequest(BaseModel):
    identifier: str


class Reset(BaseModel):
    token: str
    new_password: str


def _guard(request: Request) -> None:
    if request.headers.get("x-requested-with") != "nirmaan":
        raise HTTPException(403, "Missing request header.")


@router.post("/login")
def login(body: Login, request: Request, response: Response):
    from services.authentication import AuthError, authenticate

    _guard(request)
    if not body.identifier.strip():
        raise HTTPException(400, "Enter your email or employee ID.")
    try:
        user = authenticate(body.identifier.strip(), body.password)
    except AuthError as exc:
        raise HTTPException(401, str(exc)) from exc
    if user.must_set_password:
        # Same rule as the Streamlit app: a temporary password must be replaced first.
        raise HTTPException(409, "You must set a new password. Use 'Forgot password?' to receive a setup token.")
    set_session(response, user, request)
    return serializers.user(user)


@router.post("/logout")
def logout(request: Request, response: Response):
    _guard(request)
    response.delete_cookie(COOKIE, path="/")
    return {"ok": True}


@router.get("/me")
def me(user=Depends(current_user)):
    return serializers.user(user)


@router.post("/change-password")
def change_password(body: ChangePassword, request: Request, response: Response, user=Depends(current_user)):
    from database.repositories import users as users_repo
    from services.authentication import AuthError, change_password as change

    try:
        change(user, body.current_password, body.new_password)
    except AuthError as exc:
        raise HTTPException(400, str(exc)) from exc
    # The fingerprint changed; reissue so this browser stays signed in while others are signed out.
    set_session(response, users_repo.get_by_id(user.id), request)
    return {"ok": True}


@router.post("/recover")
def recover(body: RecoveryRequest, request: Request):
    from services.authentication import AuthError, request_password_recovery

    _guard(request)
    try:
        request_password_recovery(body.identifier.strip())
    except AuthError as exc:
        raise HTTPException(400, str(exc)) from exc
    # Same answer whether or not the account exists.
    return {"ok": True, "message": "If the account exists, a token was sent to its registered email."}


@router.post("/reset")
def reset(body: Reset, request: Request):
    from services.authentication import AuthError, reset_password_with_token

    _guard(request)
    try:
        reset_password_with_token(body.token.strip(), body.new_password)
    except (AuthError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}
