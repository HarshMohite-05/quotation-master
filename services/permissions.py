from __future__ import annotations

from config.settings import roles
from models.user import User


def has_permission(user: User | None, permission: str) -> bool:
    if user is None or not user.is_active:
        return False
    role = roles().get(user.role)
    return bool(role) and permission in role["permissions"]


def require(user: User | None, permission: str) -> None:
    if not has_permission(user, permission):
        raise PermissionError(f"Missing permission: {permission}")


def require_quotation(user: User, quotation, *, edit: bool = False) -> None:
    from database.repositories import users
    current = users.get_by_id(user.id) if user else None
    if not current or not current.is_active:
        raise PermissionError("Active account required.")
    action = "edit" if edit else "view"
    if has_permission(current, f"quotation.{action}_all"):
        return
    if quotation.created_by == current.id and has_permission(current, f"quotation.{action}_own"):
        return
    raise PermissionError("Quotation access denied.")
