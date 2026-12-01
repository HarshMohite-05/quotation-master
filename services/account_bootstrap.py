"""Initialize employee accounts from private deployment secrets on an empty DB."""
from collections.abc import Mapping
import re

from sqlalchemy import func, insert, select

from config.settings import get_secret
from database.connection import transaction
from database.tables import users


def bootstrap_accounts() -> int:
    """Seed a fresh database once; never replace existing accounts or passwords."""
    with transaction() as conn:
        if conn.execute(select(func.count()).select_from(users)).scalar_one():
            return 0
        records = get_secret("BOOTSTRAP_EMPLOYEES", [])
        if not records:
            return 0
        if not isinstance(records, (list, tuple)):
            raise ValueError("BOOTSTRAP_EMPLOYEES must be an array of employee tables.")
        rows = []
        for record in records:
            if not isinstance(record, Mapping):
                raise ValueError("Each bootstrap employee must be a table.")
            fields = ("employee_id", "email", "full_name", "role", "password_hash")
            if any(not isinstance(record.get(k), str) or not record[k].strip() for k in fields):
                raise ValueError("Bootstrap employees require employee_id, email, full_name, role and password_hash.")
            row = {k: record[k].strip() for k in fields}
            row["employee_id"] = row["employee_id"].upper()
            row["email"] = row["email"].lower()
            row["role"] = row["role"].lower()
            if row["role"] not in {"admin", "director", "employee"}:
                raise ValueError("Unsupported bootstrap employee role.")
            if not re.fullmatch(r"\$2[aby]\$(?:0[4-9]|[12][0-9]|3[01])\$[./A-Za-z0-9]{53}", row["password_hash"]):
                raise ValueError("Bootstrap accounts require bcrypt hashes; do not supply plaintext passwords.")
            row.update(is_active=True, must_set_password=False, failed_attempts=0)
            rows.append(row)
        if len({r["employee_id"] for r in rows}) != len(rows) or len({r["email"] for r in rows}) != len(rows):
            raise ValueError("Duplicate bootstrap employee IDs or emails.")
        if not any(r["role"] == "admin" for r in rows):
            raise ValueError("Bootstrap employees must include an administrator.")
        conn.execute(insert(users), rows)
        return len(rows)
