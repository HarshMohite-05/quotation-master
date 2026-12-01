"""Process setup shared by the API: database location and schema.

The API reuses the existing core packages (services, documents, extraction,
database) from the project root, so it must run with the root on sys.path.
"""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

# Both interfaces use config.settings, including the existing local TOML file.
# Do not override DATABASE_URL here: doing so would bypass local configuration.


def init() -> None:
    from database.connection import init_schema

    init_schema()
    from services.account_bootstrap import bootstrap_accounts
    bootstrap_accounts()
