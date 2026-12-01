from __future__ import annotations

from pathlib import Path
from typing import Any

from extraction.docx_reader import extract_docx_content
from extraction.field_mapper import map_raw_content_to_plant_equipment
from extraction.file_validation import validate_vendor_file
from extraction.ocr_reader import perform_ocr_on_file
from extraction.pdf_reader import extract_pdf_content
from storage.uploads import save_vendor_file


def run_extraction_pipeline(filename: str, file_bytes: bytes) -> dict[str, Any]:
    """Orchestrates vendor document validation, direct extraction, OCR fallback, and structured field mapping.

    Returns:
        {
            "success": bool,
            "error": str | None,
            "extraction_method": str,
            "confidence": float,
            "stored_path": str,
            "extracted_data": dict, # reviewable payload
        }
    """
    # 1. Validation
    is_valid, err_msg = validate_vendor_file(filename, file_bytes)
    if not is_valid:
        return {
            "success": False,
            "error": err_msg,
            "extraction_method": "none",
            "confidence": 0.0,
            "stored_path": "",
            "extracted_data": {},
        }

    # 2. Save file
    try:
        import uuid
        stored_path = save_vendor_file(uuid.uuid4().hex + "_" + filename, file_bytes)
    except Exception as e:
        return {"success": False, "error": "Unable to retain the original vendor file. Check storage permissions.", "extracted_data": {}}

    ext = Path(filename).suffix.lower()
    full_text = ""
    tables: list[list[list[str]]] = []
    method = "direct_text"
    confidence = 0.95

    # 3. Direct extraction
    if ext == ".pdf":
        pdf_res = extract_pdf_content(file_bytes)
        pages = pdf_res.get("pages_text", {})
        if pdf_res.get("error") or not pages:
            return {"success": False, "error": "Unable to read PDF pages. Supply a readable PDF or DOCX.", "stored_path": stored_path, "extracted_data": {}}
        scanned = [number for number, text in pages.items() if len(text.strip()) < 30]
        for number in scanned:
            import pypdfium2 as pdfium
            pdf = pdfium.PdfDocument(file_bytes)
            page = pdf[number - 1]
            bitmap = page.render(scale=2)
            import io
            buffer = io.BytesIO()
            bitmap.to_pil().save(buffer, format="PNG")
            ocr = perform_ocr_on_file(buffer.getvalue(), "page.png")
            bitmap.close(); page.close(); pdf.close()
            if not ocr.get("success"):
                return {"success": False, "error": ocr.get("text", "OCR failed"),
                        "stored_path": stored_path, "extracted_data": {}, "extraction_method": "ocr_failed"}
            pages[number] = ocr.get("text", "")
            confidence = min(confidence, ocr.get("confidence", 0))
        full_text = "\n\n".join(pages.values())
        for p_tables in pdf_res.get("pages_tables", {}).values(): tables.extend(p_tables)
        method = "hybrid_pdf" if scanned and len(scanned) < len(pages) else "ocr_pdf" if scanned else "direct_pdf"

    elif ext in (".docx", ".doc"):
        docx_res = extract_docx_content(file_bytes)
        if docx_res.get("error"):
            return {"success": False, "error": "Unable to read DOCX. Supply a valid DOCX or PDF.", "stored_path": stored_path, "extracted_data": {}}
        full_text = docx_res.get("full_text", "")
        tables = docx_res.get("tables", [])
        method = "direct_docx"

    elif ext in (".png", ".jpg", ".jpeg", ".webp"):
        ocr_res = perform_ocr_on_file(file_bytes, filename)
        if not ocr_res.get("success"):
            return {"success": False, "error": ocr_res.get("text", "OCR failed"), "stored_path": stored_path, "extracted_data": {}}
        full_text = ocr_res.get("text", "")
        confidence = ocr_res.get("confidence", 0.7)
        method = "ocr_image"

    # 4. Field Mapping
    extracted_data = map_raw_content_to_plant_equipment(
        filename=filename,
        full_text=full_text,
        tables=tables,
        method=method,
        base_confidence=confidence,
    )

    import hashlib
    if ext == ".docx":
        extracted_data["source_paragraphs"] = docx_res.get("paragraph_sources", [])
        for trace in extracted_data.get("source_locations", {}).values():
            excerpt = trace.get("raw_snippet", "")
            if trace.get("table_number") is None:
                refs = [p["paragraph_number"] for p in extracted_data["source_paragraphs"] if p["text"] in excerpt or (excerpt and excerpt in p["text"])]
                if refs:
                    trace["paragraph_numbers"] = refs
                    trace.pop("paragraph_reference", None)
    if ext == ".pdf":
        extracted_data["source_pages"] = pages
        table_pages = [page for page, page_tables in pdf_res.get("pages_tables", {}).items() for _ in page_tables]
        for trace in extracted_data.get("source_locations", {}).values():
            ti = trace.get("table_number")
            if ti and ti <= len(table_pages):trace["page_number"] = table_pages[ti-1]
    extracted_data["source_file"] = filename
    extracted_data["source_sha256"] = hashlib.sha256(file_bytes).hexdigest()
    extracted_data["extraction_method"] = method
    return {
        "success": True,
        "error": None,
        "extraction_method": method,
        "confidence": confidence,
        "stored_path": stored_path,
        "extracted_data": extracted_data,
        "source_text": full_text,
        "source_tables": tables,
        "full_text_snippet": full_text[:500] if full_text else "",
    }
