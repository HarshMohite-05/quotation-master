from __future__ import annotations

import json
from typing import Any, Optional

from sqlalchemy import delete, insert, or_, select, update

from database.connection import transaction
from database.tables import assets
from models.asset import Asset


def get_by_id(asset_id: int) -> Optional[Asset]:
    with transaction() as conn:
        row = conn.execute(select(assets).where(assets.c.id == asset_id)).first()
    return Asset.from_row(row) if row else None


def list_by_type(
    asset_type: str, city: Optional[str] = None, category: Optional[str] = None
) -> list[Asset]:
    stmt = select(assets).where(assets.c.asset_type == asset_type, assets.c.is_active == True)
    if city:
        stmt = stmt.where(or_(assets.c.city == city.lower(), assets.c.city.is_(None)))
    if category:
        stmt = stmt.where(assets.c.category == category)
    stmt = stmt.order_by(assets.c.name)
    with transaction() as conn:
        rows = conn.execute(stmt).all()
    return [Asset.from_row(r) for r in rows]


def list_all() -> list[Asset]:
    with transaction() as conn:
        rows = conn.execute(select(assets).order_by(assets.c.asset_type, assets.c.name)).all()
    return [Asset.from_row(r) for r in rows]


def create(
    *,
    asset_type: str,
    name: str,
    file_path: str,
    city: Optional[str] = None,
    category: Optional[str] = None,
    metadata_dict: Optional[dict] = None,
) -> int:
    with transaction() as conn:
        res = conn.execute(
            insert(assets).values(
                asset_type=asset_type,
                name=name.strip(),
                file_path=file_path.strip(),
                city=city.lower() if city else None,
                category=category,
                metadata_json=json.dumps(metadata_dict) if metadata_dict else None,
                is_active=True,
            )
        )
    return res.inserted_primary_key[0]


def update_asset(asset_id: int, **values: Any) -> None:
    if "metadata_dict" in values:
        values["metadata_json"] = json.dumps(values.pop("metadata_dict"))
    with transaction() as conn:
        conn.execute(update(assets).where(assets.c.id == asset_id).values(**values))


def delete_asset(asset_id: int) -> None:
    with transaction() as conn:
        conn.execute(delete(assets).where(assets.c.id == asset_id))
