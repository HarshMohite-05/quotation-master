"""Plant-only cover validation layered over the unchanged existing review checks."""
from services.validation import validate_quotation_for_generation as existing_validation
from services.pe_cover import cover_errors


def validate_quotation_for_generation(bundle):
    snapshot = bundle.get('snapshot',{})
    if snapshot.get('pe_vendor_document',{}).get('use_selected_blocks'):
        from services.pe_selected_validation import validate_selected
        return validate_selected(bundle)
    return list(cover_errors(snapshot).values()) + existing_validation(bundle) if snapshot.get('pe_cover_version') else existing_validation(bundle)
