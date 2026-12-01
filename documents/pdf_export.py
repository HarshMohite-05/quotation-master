from __future__ import annotations

import hashlib
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Any, Optional

from config.settings import LIBREOFFICE_PATH
from database.repositories import (
    audit_log,
    generated_documents as docs_repo,
    quotations as quotations_repo,
)
from documents.docx_export import export_quotation_docx
from documents.filenames import generate_quotation_filename
from models.user import User
from storage.local import default_storage
from storage.paths import generated_document_path


def convert_docx_to_pdf_libreoffice(docx_path: str, output_dir: str) -> Optional[str]:
    """Invokes headless LibreOffice to convert DOCX into PDF."""
    if not LIBREOFFICE_PATH or not os.path.exists(LIBREOFFICE_PATH):
        return None

    try:
        cmd = [
            LIBREOFFICE_PATH,
            "-env:UserInstallation=" + (Path(output_dir).resolve() / "lo-profile").as_uri(),
            "--headless",
            "--convert-to",
            "pdf",
            "--outdir",
            output_dir,
            docx_path,
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=60)
        if res.returncode == 0:
            stem = Path(docx_path).stem
            pdf_path = Path(output_dir) / f"{stem}.pdf"
            if pdf_path.exists():
                return str(pdf_path)
    except Exception:
        pass
    return None


def export_quotation_pdf(
    actor: User,
    quotation_id: int,
    revision_number: Optional[int] = None,
) -> dict[str, Any]:
    """Generates PDF via LibreOffice conversion. Gracefully falls back if LibreOffice is missing."""
    # First ensure DOCX is generated
    docx_res = export_quotation_docx(actor, quotation_id, revision_number)
    docx_path = docx_res["file_path"]

    if not LIBREOFFICE_PATH or not os.path.exists(LIBREOFFICE_PATH):
        return {
            "success": False,
            "error": "PDF generation requires LibreOffice (soffice) installed on the system. You can download and edit the generated DOCX version.",
            "docx_result": docx_res,
            "filename": "",
            "file_path": "",
            "bytes": b"",
        }

    with tempfile.TemporaryDirectory() as tmp_dir:
        pdf_out = convert_docx_to_pdf_libreoffice(docx_path, tmp_dir)
        if not pdf_out or not os.path.exists(pdf_out):
            return {
                "success": False,
                "error": "LibreOffice conversion failed. Please download the DOCX version.",
                "docx_result": docx_res,
                "filename": "",
                "file_path": "",
                "bytes": b"",
            }

        pdf_bytes = Path(pdf_out).read_bytes()

    context = docx_res["context"]
    filename = generate_quotation_filename(
        context.quotation_number,
        context.customer.get("company_name", "Client"),
        context.revision_number,
        "pdf",
        subject=context.subject, quotation_date=context.quotation_date,
    )
    from storage.paths import quotation_outward_path, quotation_master_path
    rel_path = quotation_outward_path(context, filename)
    stored_path = default_storage.save(rel_path, pdf_bytes)
    default_storage.save(quotation_master_path(context, filename), pdf_bytes)

    file_size = len(pdf_bytes)
    checksum = hashlib.sha256(pdf_bytes).hexdigest()

    doc_id = docs_repo.record_document(
        quotation_id=quotation_id,
        revision_id=docx_res["revision_id"],
        doc_type="pdf",
        file_name=filename,
        file_path=stored_path,
        file_size=file_size,
        checksum=checksum,
        generated_by=actor.id,
    )

    audit_log.record(
        "quotation_generated_pdf",
        actor.id,
        entity="quotation",
        entity_id=quotation_id,
        details={"filename": filename},
    )

    return {
        "success": True,
        "error": None,
        "document_id": doc_id,
        "filename": filename,
        "file_path": stored_path,
        "file_size": file_size,
        "checksum": checksum,
        "bytes": pdf_bytes,
        "docx_result": docx_res,
    }
