"""CLI script to import employees from CSV."""
import sys
from pathlib import Path

from database.repositories import users as users_repo
from services.employees import import_employees_from_csv

if __name__ == "__main__":
    csv_path = sys.argv[1] if len(sys.argv) > 1 else "data/employee_import_template.csv"
    admin = users_repo.get_by_login("admin@nirmaanwatertech.com") or users_repo.list_all()[0]
    content = Path(csv_path).read_bytes()
    count, errs = import_employees_from_csv(admin, content)
    print(f"Imported {count} employee(s).")
    if errs:
        print("Errors:", errs)
