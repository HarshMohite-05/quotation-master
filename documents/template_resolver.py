from __future__ import annotations

import os
from pathlib import Path
from typing import Any

import yaml

from config.settings import BASE_DIR, cities


def resolve_city_template(city: str) -> dict[str, Any]:
    """Resolves template file, seal path, and city metadata.

    Never hard-codes mappings; reads from config/cities.yaml and template directories.
    """
    c_key = city.lower().strip()
    all_cities = cities()
    city_cfg = all_cities.get(c_key, {})

    # Template path resolution: the city's own letterhead in templates/<city>/
    tpl_path = BASE_DIR / f"assets/templates/Letterhead - {city.strip().title()}.docx"
    if not tpl_path.exists():
        tpl_path = BASE_DIR / f"templates/{c_key}/Letterhead - {city.strip().title()}.docx"
    if not tpl_path.exists():
        tpl_path = BASE_DIR / city_cfg.get("template", f"templates/{c_key}/base.docx")

    # Seal path resolution
    seal_rel = city_cfg.get("seal", f"assets/seals/{c_key}.png")
    seal_path = BASE_DIR / seal_rel
    if not seal_path.exists():
        alt_seal = BASE_DIR / f"templates/{c_key}/nirmaan_stamp_{'ahmedabad_' if c_key == 'ahmedabad' else ''}transparent.png"
        if alt_seal.exists():
            seal_path = alt_seal

    # Manifest resolution
    manifest_data = {}
    manifest_rel = city_cfg.get("manifest", f"templates/{c_key}/manifest.yaml")
    manifest_path = BASE_DIR / manifest_rel
    if manifest_path.exists():
        try:
            with open(manifest_path, "r", encoding="utf-8") as f:
                manifest_data = yaml.safe_load(f) or {}
        except Exception:
            pass

    return {
        "city_key": c_key,
        "label": city_cfg.get("label", city.title()),
        "template_path": str(tpl_path),
        "template_exists": tpl_path.exists(),
        "seal_path": str(seal_path),
        "seal_exists": seal_path.exists(),
        "office_address": city_cfg.get("office_address", manifest_data.get("office_address", "")),
        "phone": city_cfg.get("phone", manifest_data.get("phone", "")),
        "email": city_cfg.get("email", manifest_data.get("email", "")),
        "gstin": city_cfg.get("gstin", manifest_data.get("gstin", "")),
        "manifest": manifest_data,
    }
