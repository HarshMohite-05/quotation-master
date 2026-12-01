"""Content-addressed private copies make saved revisions reproducible."""
import hashlib
from pathlib import Path
from config.settings import STORAGE_ROOT, company, agreement_terms


def freeze_assets(city, snapshot):
    from documents.template_resolver import resolve_city_template
    selected = resolve_city_template(city)
    for key in ("template_path", "seal_path"):
        source = Path(selected[key])
        if source.is_file():
            content = source.read_bytes()
            digest = hashlib.sha256(content).hexdigest()
            target = STORAGE_ROOT / "asset_versions" / (digest + source.suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists():
                target.write_bytes(content)
            selected[key] = str(target)
            selected[key + "_sha256"] = digest
    snapshot["asset_versions"] = selected
    snapshot["company_version"] = company().copy()
    snapshot.setdefault("agreement_terms", [] if snapshot.get("quotation_format") == "commercial" else agreement_terms())
    for field in ("plant_image", "signatory"):
        value = snapshot.get(field) or {}
        if field == "plant_image" and (value.get("id") == "uploaded_custom" or value.get("origin") == "User-entered"):
            continue
        path = value.get("path") or value.get("file_path")
        if path and Path(path).is_file():
            content = Path(path).read_bytes()
            target = STORAGE_ROOT / "asset_versions" / (hashlib.sha256(content).hexdigest() + Path(path).suffix)
            target.parent.mkdir(parents=True, exist_ok=True)
            if not target.exists(): target.write_bytes(content)
            value["path" if field == "plant_image" else "file_path"] = str(target)
    return snapshot
