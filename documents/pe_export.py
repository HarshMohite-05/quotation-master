"""Plant-only validation wrapper around the existing export methods."""
from services.quotations import get_quotation_bundle
from services.pe_validation import validate_quotation_for_generation
from documents.docx_export import export_quotation_docx as existing_docx
from documents.pdf_export import export_quotation_pdf as existing_pdf


def _check(actor, quotation_id, revision_number):
    bundle=get_quotation_bundle(quotation_id,revision_number,actor=actor)
    if bundle['quotation'].quotation_format != 'plant_equipment':
        raise ValueError('Plant & Equipment quotation required.')
    if errors:=validate_quotation_for_generation(bundle):
        raise ValueError('Final export blocked: '+'; '.join(errors[:15]))
    return bundle


def export_quotation_docx(actor, quotation_id, revision_number=None):
    bundle=_check(actor,quotation_id,revision_number)
    if bundle['snapshot'].get('pe_vendor_document',{}).get('use_selected_blocks'):
        from documents.pe_selected_export import export_selected
        return export_selected(actor,quotation_id,revision_number,'docx')
    return existing_docx(actor,quotation_id,revision_number)


def export_quotation_pdf(actor, quotation_id, revision_number=None):
    bundle=_check(actor,quotation_id,revision_number)
    if bundle['snapshot'].get('pe_vendor_document',{}).get('use_selected_blocks'):
        from documents.pe_selected_export import export_selected
        return export_selected(actor,quotation_id,revision_number,'pdf')
    return existing_pdf(actor,quotation_id,revision_number)
