"""Quotation register, creation, drafts, revisions, vendor-block picking and downloads."""
from __future__ import annotations

import copy
import tempfile
from pathlib import Path
from typing import Any, Literal, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse, Response
from pydantic import BaseModel, Field

from .. import serializers
from ..security import current_user, requires

router = APIRouter(prefix="/api/quotations", tags=["quotations"])

FORMATS = {"plant_equipment", "miscellaneous", "commercial"}
CITIES = {"mumbai", "ahmedabad"}


def _bad(exc: Exception) -> HTTPException:
    return HTTPException(400, str(exc))


def _bundle(user, quotation_id: int, revision: Optional[int] = None) -> dict:
    from services.quotations import get_quotation_bundle

    try:
        return get_quotation_bundle(quotation_id, revision, actor=user)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(404, str(exc)) from exc


def _view(user, bundle: dict) -> dict:
    from database.repositories import revisions as revisions_repo
    from services.permissions import has_permission

    q = bundle["quotation"]
    own = q.created_by == user.id
    can_edit = has_permission(user, "quotation.edit_all") or (own and has_permission(user, "quotation.edit_own"))
    snapshot = copy.deepcopy(bundle["snapshot"])
    if q.quotation_format == "plant_equipment":
        _prepare_plant(snapshot)
    vendor = snapshot.get("pe_vendor_document")
    return {
        "quotation": serializers.quotation(q),
        "revision": {"id": bundle["revision"].id, "revision_number": bundle["revision"].revision_number,
                     "created_at": serializers.jsonable(bundle["revision"].created_at)},
        "revisions": [{"revision_number": r.revision_number, "created_at": serializers.jsonable(r.created_at)}
                      for r in revisions_repo.list_for_quotation(q.id)],
        "customer": serializers.customer(bundle["customer"]),
        "snapshot": serializers.jsonable(snapshot),
        "items": [serializers.jsonable(i.to_dict() if hasattr(i, "to_dict") else i) for i in bundle["items"]],
        "can_edit": can_edit,
        "is_latest": bundle["revision"].revision_number == q.current_revision_number,
        "vendor": _vendor_summary(vendor) if vendor else None,
    }


def _prepare_plant(snapshot: dict) -> None:
    """Plant cover-letter defaults (date, greeting, standard passage), as the Streamlit editor set on load."""
    from services.pe_cover import initialize_cover, update_standard

    initialize_cover(snapshot)
    update_standard(snapshot)


def _vendor_summary(document: dict) -> dict:
    from services.pe_vendor_blocks import block_title, is_locked

    return {
        "source_file": document.get("source_file"),
        "method": document.get("method"),
        "warnings": document.get("warnings", []),
        "page_count": len(document.get("pages", [])),
        "use_selected_blocks": bool(document.get("use_selected_blocks")),
        "confirmed": _confirmed(document),
        "blocks": [{"id": b["id"], "kind": b["kind"], "title": block_title(b), "text": b.get("text", "")[:600],
                    "locked": is_locked(b), "level": b.get("level"),
                    "rows": len(b.get("rows", [])) if b["kind"] == "table" else None}
                   for b in document.get("blocks", []) if b["kind"] != "spacer"],
        "picked": [{"id": b["id"], "kind": b["kind"], "title": block_title(b), "text": b.get("text", "")[:600],
                    "editor_format": b.get("editor_format") or {},
                    "rows": [[c.get("text", "") for c in r["cells"] if c.get("vmerge") != "continue"] for r in b.get("rows", [])]
                    if b["kind"] == "table" else None}
                   for b in document.get("picked_blocks", [])],
    }


def _confirmed(document: dict) -> bool:
    from services.pe_selected_validation import selection_fingerprint

    return bool(document.get("picked_blocks")) and document.get("reviewed_fingerprint") == selection_fingerprint(document)


# ---------------------------------------------------------------- register

@router.get("")
def list_quotations(search: Optional[str] = None, quotation_format: Optional[str] = None,
                    city: Optional[str] = None, status: Optional[str] = None,
                    limit: int = Query(100, le=500), offset: int = 0,
                    user=Depends(requires("quotation.history"))):
    from database.repositories import quotations as repo
    from services.permissions import has_permission

    mine = None if has_permission(user, "quotation.view_all") else user.id
    rows = repo.list_quotations(search=search, quotation_format=quotation_format, city=city, status=status,
                                user_id=mine, limit=limit, offset=offset)
    return [serializers.jsonable(r) for r in rows]


@router.get("/summary")
def summary(user=Depends(current_user)):
    from database.repositories import quotations as repo
    from services.permissions import has_permission

    mine = None if has_permission(user, "quotation.view_all") else user.id
    statuses = ["Draft", "Under Review", "Approved", "Generated", "Sent", "Revised", "Cancelled"]
    return {
        "total": repo.count_quotations(user_id=mine),
        "by_status": {s: repo.count_quotations(status=s, user_id=mine) for s in statuses},
        "by_format": {f: repo.count_quotations(quotation_format=f, user_id=mine) for f in sorted(FORMATS)},
        "recent": [serializers.jsonable(r) for r in repo.list_quotations(user_id=mine, limit=8)],
    }


# ---------------------------------------------------------------- create

class Create(BaseModel):
    quotation_format: Literal["plant_equipment", "miscellaneous", "commercial"]
    city: Literal["mumbai", "ahmedabad"]
    serial: Optional[int] = Field(None, ge=1)
    customer_id: Optional[int] = None


@router.post("", status_code=201)
def create(body: Create, user=Depends(requires("quotation.create"))):
    from quotation_formats.registry import get_format_handler
    from services.quotations import create_new_quotation

    handler = get_format_handler(body.quotation_format)
    snapshot = handler.default_snapshot()
    if body.quotation_format == "plant_equipment":
        snapshot["equipment"] = handler.default_equipment()
        snapshot["pricing_items"] = handler.default_pricing()
    else:
        snapshot["pricing_items"] = handler.default_items() if hasattr(handler, "default_items") else []
    try:
        q, _ = create_new_quotation(user, quotation_format=body.quotation_format, city=body.city,
                                    customer_id=body.customer_id, initial_snapshot=snapshot, serial=body.serial)
    except ValueError as exc:
        raise _bad(exc) from exc
    return {"id": q.id, "quotation_number": q.quotation_number}


# ---------------------------------------------------------------- one quotation

@router.get("/{quotation_id}")
def get(quotation_id: int, revision: Optional[int] = None, user=Depends(current_user)):
    return _view(user, _bundle(user, quotation_id, revision))


class Draft(BaseModel):
    revision_id: int
    expected_version: int
    snapshot: dict[str, Any]
    items: Optional[list[dict[str, Any]]] = None
    customer_id: Optional[int] = None


def _save(user, bundle: dict, snapshot: dict, items: Optional[list] = None) -> None:
    q = bundle["quotation"]
    if q.quotation_format == "plant_equipment":
        from services.pe_quotations import save_quotation_draft
        _prepare_plant(snapshot)
        items = items if items is not None else list(snapshot.get("equipment", [])) + list(snapshot.get("pricing_items", []))
    else:
        from services.quotations import save_quotation_draft
        items = items if items is not None else list(snapshot.get("pricing_items", []))
    try:
        saved = save_quotation_draft(user, q.id, bundle["revision"].id, snapshot_data=snapshot,
                                     items=items, expected_version=q.version)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise _bad(exc) from exc
    if not saved:
        raise HTTPException(409, "Someone else saved this quotation. Reload it before saving again.")


@router.put("/{quotation_id}/draft")
def save_draft(quotation_id: int, body: Draft, user=Depends(current_user)):
    from database.repositories import customers as customers_repo

    bundle = _bundle(user, quotation_id)
    q = bundle["quotation"]
    if body.revision_id != bundle["revision"].id or body.expected_version != q.version:
        raise HTTPException(409, "This quotation changed since you opened it. Reload before saving.")
    snapshot = copy.deepcopy(body.snapshot)
    # Server-owned fields are never taken from the browser.
    for key in ("quotation_number", "quotation_format", "city", "pe_vendor_document", "asset_versions", "revision_number"):
        if key in bundle["snapshot"]:
            snapshot[key] = copy.deepcopy(bundle["snapshot"][key])
        else:
            snapshot.pop(key, None)
    if body.customer_id:
        cust = customers_repo.get_by_id(body.customer_id)
        if not cust:
            raise HTTPException(400, "Customer not found.")
        snapshot["customer"] = {**snapshot.get("customer", {}), **{k: getattr(cust, k) for k in (
            "id", "company_name", "contact_person", "email", "phone", "address", "city", "state", "pincode", "gstin")}}
        from database.repositories import quotations as quotations_repo
        quotations_repo.update_quotation(q.id, customer_id=cust.id)
        bundle = _bundle(user, quotation_id)
    _save(user, bundle, snapshot, body.items)
    return _view(user, _bundle(user, quotation_id))


@router.post("/{quotation_id}/revisions", status_code=201)
def new_revision(quotation_id: int, user=Depends(requires("quotation.revision"))):
    from services.quotations import create_new_revision

    try:
        q, rev = create_new_revision(user, quotation_id)
    except ValueError as exc:
        raise _bad(exc) from exc
    return {"id": q.id, "revision_number": rev.revision_number}


class Duplicate(BaseModel):
    city: Optional[Literal["mumbai", "ahmedabad"]] = None


@router.post("/{quotation_id}/duplicate", status_code=201)
def duplicate(quotation_id: int, body: Duplicate, user=Depends(requires("quotation.create"))):
    from services.quotations import duplicate_quotation

    try:
        q, _ = duplicate_quotation(user, quotation_id, body.city)
    except ValueError as exc:
        raise _bad(exc) from exc
    return {"id": q.id, "quotation_number": q.quotation_number}


@router.delete("/{quotation_id}")
def delete(quotation_id: int, expected_version: int, user=Depends(current_user)):
    from services.quotations import delete_quotation

    try:
        delete_quotation(user, quotation_id, expected_version=expected_version)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise HTTPException(409, str(exc)) from exc
    return {"ok": True}


# ---------------------------------------------------------------- vendor blocks (plant)

class BlockOp(BaseModel):
    action: Literal["add", "remove", "reorder", "format", "use_selected", "confirm"]
    block_ids: list[str] = []
    list_style: Optional[Literal["Bullets", "Numbered"]] = None
    enabled: Optional[bool] = None


@router.post("/{quotation_id}/vendor/blocks")
def vendor_blocks(quotation_id: int, body: BlockOp, user=Depends(current_user)):
    from services.pe_block_editor import reorder
    from services.pe_vendor_selection import add_blocks, remove_block

    bundle = _bundle(user, quotation_id)
    snapshot = copy.deepcopy(bundle["snapshot"])
    document = snapshot.get("pe_vendor_document")
    if not document:
        raise HTTPException(400, "This quotation has no vendor document.")
    try:
        if body.action == "add":
            add_blocks(document, body.block_ids)
            document["use_selected_blocks"] = True
        elif body.action == "remove":
            for block_id in body.block_ids:
                remove_block(document, block_id)
        elif body.action == "reorder":
            reorder(document, body.block_ids)
        elif body.action == "format":
            for block in document.get("picked_blocks", []):
                if block["id"] in body.block_ids and block["kind"] in {"paragraph", "list"}:
                    block["kind"] = "list" if body.list_style else "paragraph"
                    block.setdefault("editor_format", {})["list"] = body.list_style
        elif body.action == "use_selected":
            document["use_selected_blocks"] = bool(body.enabled)
        elif body.action == "confirm":
            # Ties the confirmation to this exact selection; any later change voids it.
            from services.pe_selected_validation import selection_fingerprint
            if body.enabled:
                document["reviewed_fingerprint"] = selection_fingerprint(document)
            else:
                document.pop("reviewed_fingerprint", None)
    except ValueError as exc:
        raise _bad(exc) from exc
    _save(user, bundle, snapshot)
    return _view(user, _bundle(user, quotation_id))


def _vendor_document(user, quotation_id: int) -> dict:
    document = _bundle(user, quotation_id)["snapshot"].get("pe_vendor_document")
    if not document:
        raise HTTPException(404, "No vendor document.")
    return document


@router.get("/{quotation_id}/vendor/pages/{page}")
def vendor_page(quotation_id: int, page: int, user=Depends(current_user)):
    pages = _vendor_document(user, quotation_id).get("pages", [])
    if not 1 <= page <= len(pages) or not Path(pages[page - 1]["path"]).is_file():
        raise HTTPException(404, "Page not found.")
    return FileResponse(pages[page - 1]["path"], media_type="image/png")


# ---------------------------------------------------------------- documents

def _context(bundle):
    from documents.context import DocumentContext

    return DocumentContext.from_quotation_and_revision(bundle["quotation"], bundle["revision"], bundle["items"], bundle["customer"])


@router.get("/{quotation_id}/checks")
def checks(quotation_id: int, revision: Optional[int] = None, user=Depends(current_user)):
    """Everything that would block the final download, listed before the user tries."""
    from services.validation import validate_quotation_for_generation

    bundle = _bundle(user, quotation_id, revision)
    if bundle["snapshot"].get("pe_vendor_document", {}).get("use_selected_blocks"):
        from services.pe_selected_validation import validate_selected
        problems = validate_selected(bundle)
    else:
        problems = validate_quotation_for_generation(bundle)
    return {"ready": not problems, "problems": [str(p) for p in problems]}


@router.get("/{quotation_id}/preview.pdf")
def preview_pdf(quotation_id: int, revision: Optional[int] = None, user=Depends(current_user)):
    """Unrecorded preview of the saved draft, rendered exactly like the final document."""
    from documents.builder import generate_docx_bytes
    from documents.pdf_export import convert_docx_to_pdf_libreoffice

    bundle = _bundle(user, quotation_id, revision)
    with tempfile.TemporaryDirectory(prefix="nirmaan-preview-") as folder:
        docx = Path(folder) / "preview.docx"
        docx.write_bytes(generate_docx_bytes(_context(bundle)))
        pdf = convert_docx_to_pdf_libreoffice(str(docx), folder)
        if not pdf:
            raise HTTPException(503, "PDF preview needs LibreOffice. Download the Word file instead.")
        data = Path(pdf).read_bytes()
    return Response(data, media_type="application/pdf", headers={"Cache-Control": "no-store"})


@router.get("/{quotation_id}/download")
def download(quotation_id: int, kind: Literal["docx", "pdf"] = "docx", revision: Optional[int] = None,
             user=Depends(requires("quotation.download"))):
    bundle = _bundle(user, quotation_id, revision)
    snapshot = bundle["snapshot"]
    try:
        if snapshot.get("pe_vendor_document", {}).get("use_selected_blocks"):
            from documents.pe_selected_export import export_selected
            result = export_selected(user, quotation_id, revision, kind=kind)
        elif kind == "pdf":
            from documents.pdf_export import export_quotation_pdf
            result = export_quotation_pdf(user, quotation_id, revision)
            if not result.get("success", True):
                raise ValueError(result.get("error") or "PDF generation failed.")
        else:
            from documents.docx_export import export_quotation_docx
            result = export_quotation_docx(user, quotation_id, revision)
    except PermissionError as exc:
        raise HTTPException(403, str(exc)) from exc
    except ValueError as exc:
        raise _bad(exc) from exc
    data = result.get("bytes") or Path(result["file_path"]).read_bytes()
    media = "application/pdf" if kind == "pdf" else "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    from urllib.parse import quote
    return Response(data, media_type=media, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(result['filename'])}"})
