"""Plant & Equipment vendor upload: extract, review pages and blocks, then create the quotation.

The extraction result is kept server-side under the uploader's id (never sent back
for re-posting), so the quotation is always built from what the server extracted.
"""
from __future__ import annotations

import copy
import json
import re
import uuid
from pathlib import Path
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field

from ..bootstrap import ROOT
from ..security import current_user, requires

router = APIRouter(prefix="/api/vendor-uploads", tags=["vendor"])
STAGING = ROOT / "storage_data" / "api_uploads"
MAX_BYTES = 25 * 1024 * 1024


def _path(user, token: str) -> Path:
    if not re.fullmatch(r"[0-9a-f]{32}", token):
        raise HTTPException(404, "Upload not found.")
    return STAGING / str(user.id) / f"{token}.json"


def _load(user, token: str) -> dict:
    path = _path(user, token)
    if not path.is_file():
        raise HTTPException(404, "Upload not found or expired. Upload the vendor file again.")
    return json.loads(path.read_text())


def _summary(token: str, document: dict) -> dict:
    from services.pe_vendor_blocks import block_title, is_locked

    blocks = [b for b in document["blocks"] if b["kind"] != "spacer"]
    return {
        "token": token, "source_file": document["source_file"], "method": document["method"],
        "warnings": document.get("warnings", []), "page_count": len(document.get("pages", [])),
        "block_count": len(blocks), "locked_count": sum(is_locked(b) for b in blocks),
        "blocks": [{"id": b["id"], "kind": b["kind"], "title": block_title(b), "text": b.get("text", "")[:400],
                    "locked": is_locked(b)} for b in blocks],
    }


@router.post("", status_code=201)
async def upload(file: UploadFile = File(...), user=Depends(requires("quotation.create"))):
    from extraction.pe_pipeline import run_extraction_pipeline

    data = await file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "Vendor file is larger than 25 MB.")
    result = run_extraction_pipeline(Path(file.filename or "vendor").name, data)
    if not result.get("success"):
        raise HTTPException(400, result.get("error") or "Extraction failed.")
    token = uuid.uuid4().hex
    path = _path(user, token)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(result["pe_vendor_document"], default=str))
    return _summary(token, result["pe_vendor_document"])


@router.get("/{token}")
def get(token: str, user=Depends(current_user)):
    return _summary(token, _load(user, token))


@router.get("/{token}/pages/{page}")
def page(token: str, page: int, user=Depends(current_user)):
    pages = _load(user, token).get("pages", [])
    if not 1 <= page <= len(pages) or not Path(pages[page - 1]["path"]).is_file():
        raise HTTPException(404, "Page not found.")
    return FileResponse(pages[page - 1]["path"], media_type="image/png")


class Create(BaseModel):
    city: Literal["mumbai", "ahmedabad"]
    serial: Optional[int] = Field(None, ge=1)


@router.post("/{token}/quotation", status_code=201)
def create(token: str, body: Create, user=Depends(requires("quotation.create"))):
    from quotation_formats.plant_equipment import PlantEquipmentFormat
    from services.quotations import create_new_quotation

    document = _load(user, token)
    snapshot = PlantEquipmentFormat.default_snapshot()
    snapshot.update(pe_vendor_document=copy.deepcopy(document), source_reference=document["source_path"],
                    source_sha256=document["source_sha256"], equipment=[], pricing_items=[])
    try:
        q, _ = create_new_quotation(user, quotation_format="plant_equipment", city=body.city,
                                    initial_snapshot=snapshot, serial=body.serial)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    _path(user, token).unlink(missing_ok=True)
    return {"id": q.id, "quotation_number": q.quotation_number}
