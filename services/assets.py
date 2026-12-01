from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Any, Optional

from config.settings import BASE_DIR, cities
from database.repositories import assets as assets_repo
from models.asset import Asset
from storage.uploads import save_plant_image, save_seal_image, save_signature_image

CATALOG_PATH = BASE_DIR / "assets" / "plant_image_catalog.json"


def get_plant_images_catalog() -> list[dict[str, Any]]:
    if CATALOG_PATH.exists():
        try:
            with open(CATALOG_PATH, "r", encoding="utf-8") as f:
                items = json.load(f)
            for item in items:
                path = Path(item.get('file_path') or '')
                if item.get('file_path') and not path.is_absolute():
                    item['file_path'] = str(BASE_DIR / path)
            return items
        except Exception:
            return []
    return []


def save_plant_images_catalog(items: list[dict[str, Any]]) -> None:
    CATALOG_PATH.parent.mkdir(parents=True, exist_ok=True)
    with open(CATALOG_PATH, "w", encoding="utf-8") as f:
        json.dump(items, f, indent=2)


def search_plant_images(
    query: Optional[str] = None, category: Optional[str] = None
) -> list[dict[str, Any]]:
    catalog = get_plant_images_catalog()
    results = []
    q_str = query.strip().lower() if query else None

    for item in catalog:
        if category and category.lower() != "all" and item.get("category") != category:
            continue
        if q_str:
            name = item.get("name", "").lower()
            desc = item.get("description", "").lower()
            tags = " ".join(item.get("tags", [])).lower()
            if q_str not in name and q_str not in desc and q_str not in tags:
                continue
        results.append(item)
    return results


def add_plant_image_to_catalog(
    name: str,
    category: str,
    file_bytes: bytes,
    original_filename: str,
    capacity_range: Optional[str] = None,
    description: Optional[str] = None,
    tags: Optional[list[str]] = None,
) -> dict[str, Any]:
    file_path = save_plant_image(original_filename, file_bytes)
    catalog = get_plant_images_catalog()
    new_entry = {
        "id": "plant_" + __import__("uuid").uuid4().hex,
        "name": name.strip(),
        "category": category.strip(),
        "plant_type": category.strip(),
        "capacity_range": capacity_range or "",
        "description": description or "",
        "tags": tags or [category.lower()],
        "file_path": file_path,
    }
    catalog.append(new_entry)
    save_plant_images_catalog(catalog)

    # Also record in assets repository
    assets_repo.create(
        asset_type="plant_image",
        name=name.strip(),
        file_path=file_path,
        category=category,
        metadata_dict=new_entry,
    )
    return new_entry


def get_city_seal(city: str) -> str | None:
    all_cities = cities()
    c = all_cities.get(city.lower(), {})
    seal_path = c.get("seal")
    if seal_path and os.path.exists(seal_path):
        return seal_path
    # check fallback
    direct = BASE_DIR / "assets" / "seals" / f"{city.lower()}.png"
    if direct.exists():
        return str(direct)
    return None


def get_signatories() -> list[dict[str, str]]:
    """Returns list of registered authorized signatories."""
    db_sigs = assets_repo.list_by_type("signature")
    if db_sigs:
        res = []
        seen = set()
        for s in sorted(db_sigs, key=lambda item: item.id, reverse=True):
            if s.name in seen: continue
            seen.add(s.name)
            meta = s.get_metadata()
            res.append({
                "name": s.name,
                "designation": meta.get("designation", "Authorized Signatory"),
                "email": meta.get("email", ""),
                "file_path": s.file_path,
            })
        return res

    return []
