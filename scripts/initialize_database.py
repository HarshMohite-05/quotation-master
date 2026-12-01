"""Create tables, directories, initial admin, and assets.

Usage:  python scripts/initialize_database.py
"""
import os
import shutil
import sys
from pathlib import Path

# Ensure project root is in sys.path
BASE_DIR = Path(__file__).resolve().parent.parent
if str(BASE_DIR) not in sys.path:
    sys.path.insert(0, str(BASE_DIR))

from config.settings import (
    INITIAL_ADMIN_EMAIL,
    INITIAL_ADMIN_NAME,
    INITIAL_ADMIN_PASSWORD,
    STORAGE_ROOT,
    cities,
    commercial_terms,
)
from database.connection import init_schema
from database.repositories import users as users_repo
from services.authentication import hash_password, validate_new_password


def register_assets():
    """Ensure base.docx templates, seals, and catalog exist."""
    # Mumbai
    m_dir = BASE_DIR / "templates" / "mumbai"
    m_letter = m_dir / "Letterhead - Mumbai.docx"
    m_base = m_dir / "base.docx"
    if m_letter.exists() and not m_base.exists():
        shutil.copyfile(m_letter, m_base)

    # Ahmedabad
    a_dir = BASE_DIR / "templates" / "ahmedabad"
    a_letter = a_dir / "Letterhead - Ahmedabad.docx"
    a_base = a_dir / "base.docx"
    if a_letter.exists() and not a_base.exists():
        shutil.copyfile(a_letter, a_base)

    # Seals
    seals_dir = BASE_DIR / "assets" / "seals"
    seals_dir.mkdir(parents=True, exist_ok=True)
    m_stamp = m_dir / "nirmaan_stamp_transparent.png"
    if m_stamp.exists() and not (seals_dir / "mumbai.png").exists():
        shutil.copyfile(m_stamp, seals_dir / "mumbai.png")

    a_stamp = a_dir / "nirmaan_stamp_ahmedabad_transparent.png"
    if a_stamp.exists() and not (seals_dir / "ahmedabad.png").exists():
        shutil.copyfile(a_stamp, seals_dir / "ahmedabad.png")

    # Logos
    logos_dir = BASE_DIR / "assets" / "logos"
    logos_dir.mkdir(parents=True, exist_ok=True)

    # Storage Root
    STORAGE_ROOT.mkdir(parents=True, exist_ok=True)
    print("Assets, templates, and storage directories verified.")


def main() -> int:
    init_schema()
    register_assets()

    email = INITIAL_ADMIN_EMAIL
    password = INITIAL_ADMIN_PASSWORD
    name = INITIAL_ADMIN_NAME
    if not email or not password:
        print("Schema ready. Set INITIAL_ADMIN_EMAIL and INITIAL_ADMIN_PASSWORD to bootstrap an admin.")
        return 0
    existing = users_repo.get_by_login(email) or users_repo.get_by_login("ADMIN001")
    if existing:
        print("Admin already exists; password unchanged.")
        return 0

    validate_new_password(password)
    users_repo.create(
        employee_id="ADMIN001",
        email=email,
        full_name=name,
        role="admin",
        city="mumbai",
        password_hash=hash_password(password),
    )
    print(f"Admin user created successfully:\n  Email: {email}\n  Role: Administrator")
    return 0


if __name__ == "__main__":
    sys.exit(main())
