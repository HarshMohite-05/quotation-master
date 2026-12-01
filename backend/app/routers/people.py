"""Customers and employee administration."""
from __future__ import annotations

from typing import Literal, Optional

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel, Field

from .. import serializers
from ..security import current_user, requires

router = APIRouter(prefix="/api", tags=["people"])


class CustomerIn(BaseModel):
    company_name: str = Field(min_length=1, max_length=255)
    contact_person: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    address: Optional[str] = None
    city: Optional[str] = None
    state: Optional[str] = None
    pincode: Optional[str] = None
    gstin: Optional[str] = None
    notes: Optional[str] = None


@router.get("/customers")
def customers(search: Optional[str] = None, user=Depends(current_user)):
    from services.customers import list_customers

    return [serializers.customer(c) for c in list_customers(search)]


@router.post("/customers", status_code=201)
def create_customer(body: CustomerIn, user=Depends(requires("quotation.create"))):
    from services.customers import create_customer as create, get_customer

    try:
        cid = create(user, **body.model_dump())
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return serializers.customer(get_customer(cid))


@router.put("/customers/{customer_id}")
def update_customer(customer_id: int, body: CustomerIn, user=Depends(requires("quotation.create"))):
    from services.customers import get_customer, update_customer as update

    if not get_customer(customer_id):
        raise HTTPException(404, "Customer not found.")
    try:
        update(user, customer_id, **body.model_dump())
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return serializers.customer(get_customer(customer_id))


class EmployeeIn(BaseModel):
    employee_id: str = Field(min_length=1, max_length=50)
    email: str = Field(min_length=3, max_length=255)
    full_name: str = Field(min_length=1, max_length=255)
    role: Literal["employee", "director", "admin"] = "employee"
    city: Optional[Literal["mumbai", "ahmedabad"]] = None
    password: Optional[str] = None


class Status(BaseModel):
    active: bool


class PasswordIn(BaseModel):
    new_password: str


@router.get("/employees")
def employees(user=Depends(requires("admin.employees"))):
    from services.employees import list_employees

    return [serializers.user(u) for u in list_employees()]


@router.post("/employees", status_code=201)
def create_employee(body: EmployeeIn, user=Depends(requires("admin.employees"))):
    from services.authentication import AuthError
    from services.employees import create_employee as create

    try:
        uid = create(user, **body.model_dump())
    except (AuthError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc
    except Exception as exc:  # unique employee id / email
        if "UNIQUE" in str(exc).upper() or "DUPLICATE" in str(exc).upper():
            raise HTTPException(409, "An employee with this ID or email already exists.") from exc
        raise
    from database.repositories import users as users_repo
    return serializers.user(users_repo.get_by_id(uid))


@router.patch("/employees/{user_id}")
def set_status(user_id: int, body: Status, user=Depends(requires("admin.employees"))):
    from services.employees import set_employee_status

    if user_id == user.id and not body.active:
        raise HTTPException(400, "You cannot deactivate your own account.")
    try:
        set_employee_status(user, user_id, body.active)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}


@router.post("/employees/{user_id}/password")
def reset_password(user_id: int, body: PasswordIn, user=Depends(requires("admin.employees"))):
    from services.authentication import AuthError
    from services.employees import reset_employee_password

    try:
        reset_employee_password(user, user_id, body.new_password)
    except (AuthError, ValueError) as exc:
        raise HTTPException(400, str(exc)) from exc
    return {"ok": True}
