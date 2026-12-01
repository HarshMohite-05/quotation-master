"""Replace staff from the supplied workbook, retaining historical user identities.

Run from the project root: .venv312/bin/python -m scripts.replace_employee_data
The workbook stays private: passwords are only persisted as bcrypt hashes.
"""
from pathlib import Path
import csv
import sqlite3
import zipfile
import xml.etree.ElementTree as ET
from datetime import datetime

from sqlalchemy import insert, select, update
from database.connection import get_engine, transaction
from database.tables import users
from services.authentication import hash_password, _check

ROOT = Path(__file__).resolve().parent.parent
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
ROLE_MAP = {"director": "director", "admin": "admin", "technicion": "employee",
            "technician": "employee", "sales executive": "employee", "employee": "employee"}


def read_employees(path):
    with zipfile.ZipFile(path) as archive:
        strings = []
        if "xl/sharedStrings.xml" in archive.namelist():
            strings = ["".join(node.itertext()) for node in
                       ET.fromstring(archive.read("xl/sharedStrings.xml")).findall("m:si", NS)]
        sheet = ET.fromstring(archive.read("xl/worksheets/sheet1.xml"))
        records = []
        headers = None
        for row in sheet.findall(".//m:sheetData/m:row", NS):
            values = {}
            for cell in row:
                column = "".join(c for c in cell.attrib["r"] if c.isalpha())
                value = cell.find("m:v", NS)
                inline = cell.find("m:is", NS)
                text = value.text if value is not None else "".join(inline.itertext()) if inline is not None else ""
                values[column] = (strings[int(text)] if cell.get("t") == "s" else text or "").strip()
            if headers is None:
                headers = {column: text.lower() for column, text in values.items()}
                required = {"employee id", "employee name", "role", "email id", "password"}
                if not required.issubset(set(headers.values())):
                    raise ValueError("Workbook is missing required employee columns.")
                continue
            data = {headers[col]: value for col, value in values.items() if col in headers}
            if not any(data.values()):
                continue
            if any(not data.get(key) for key in ("employee id", "employee name", "role", "email id", "password")):
                raise ValueError(f"Incomplete employee row {row.get('r')}.")
            role = ROLE_MAP.get(data["role"].lower())
            if not role:
                raise ValueError(f"Unsupported role at row {row.get('r')}.")
            password = data["password"]
            if not 8 <= len(password.encode()) <= 72:
                raise ValueError(f"Invalid password length at row {row.get('r')}.")
            records.append(dict(employee_id=data["employee id"].upper(), full_name=data["employee name"],
                                email=data["email id"].lower(), role=role, password=password))
    if not records or len({r['employee_id'] for r in records}) != len(records) or len({r['email'] for r in records}) != len(records):
        raise ValueError("Workbook has no staff or contains duplicate employee IDs/emails.")
    return records


def main():
    records = read_employees(ROOT / "Employee Data.xlsx")
    engine = get_engine()
    if engine.dialect.name != "sqlite":
        raise ValueError("This replacement requires a SQLite backup.")
    backup = ROOT / "backups" / f"before_employee_replacement_{datetime.now():%Y%m%d_%H%M%S}.db"
    backup.parent.mkdir(exist_ok=True)
    with sqlite3.connect(engine.url.database) as source, sqlite3.connect(backup) as destination:
        source.backup(destination)
    incoming_ids = {r['employee_id'] for r in records}
    incoming_emails = {r['email'] for r in records}
    hashes = {r['employee_id']: hash_password(r['password']) for r in records}
    created = updated = archived = 0
    with transaction() as conn:
        old = [dict(r._mapping) for r in conn.execute(select(users))]
        if any(r['employee_id'] == 'ADMIN001' or r['email'] in {u['email'] for u in old if u['employee_id'] == 'ADMIN001'} for r in records):
            raise ValueError("Workbook conflicts with the main administrator account.")
        matched = {r['employee_id']: next((u for u in old if u['email'] == r['email']
                   and u['full_name'].strip().casefold() == r['full_name'].casefold()), None) for r in records}
        matched_ids = {u['id'] for u in matched.values() if u}
        for user in old:
            if user['employee_id'] == 'ADMIN001' or user['id'] in matched_ids:
                continue
            changes = {'is_active': False}
            if user['employee_id'] in incoming_ids:
                changes['employee_id'] = f"ARCHIVED_{user['id']}_{user['employee_id']}"
            if user['email'] in incoming_emails:
                changes['email'] = f"archived-{user['id']}@employee-history.invalid"
            conn.execute(update(users).where(users.c.id == user['id']).values(**changes))
            archived += 1
        for record in records:
            values = {k: record[k] for k in ('employee_id', 'email', 'full_name', 'role')}
            values.update(password_hash=hashes[record['employee_id']], must_set_password=False,
                          is_active=True, failed_attempts=0, locked_until=None)
            existing = matched[record['employee_id']]
            if existing:
                conn.execute(update(users).where(users.c.id == existing['id']).values(**values))
                updated += 1
            else:
                conn.execute(insert(users).values(**values))
                created += 1
        for record in records:
            stored = conn.execute(select(users).where(users.c.employee_id == record['employee_id'])).one()._mapping
            assert stored['email'] == record['email'] and stored['role'] == record['role'] and stored['is_active']
            assert _check(record['password'], stored['password_hash'])
    with (ROOT / 'data/employee_import_template.csv').open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=['employee_id', 'email', 'full_name', 'role', 'city'])
        writer.writeheader()
        writer.writerows({**{k: r[k] for k in ('employee_id', 'email', 'full_name', 'role')}, 'city': ''} for r in records)
    print(f"Created {created}, updated {updated}, archived {archived}. Verified all {len(records)} accounts and password hashes.")
    print(f"Backup: {backup}")


if __name__ == '__main__':
    main()
