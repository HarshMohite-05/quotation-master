"""Final checks for explicit vendor-block Plant quotations."""
import copy,hashlib,json
from services.pe_cover import cover_errors
from services.pe_picked_cleanup import suspicious_ranges


def selection_fingerprint(document):
    return hashlib.sha256(json.dumps({'source':document['source_sha256'],'picked':document.get('picked_blocks',[])},sort_keys=True,default=str).encode()).hexdigest()


def output_fingerprint(snapshot):
    from documents.renderer_version import plant_renderer_version
    fields=['date','pe_quote_no','subject','customer','introduction','pe_greeting','add_image','plant_image','pricing_items','pricing','commercial_terms','agreement_terms','add_commercial_terms','add_agreement_terms','signatory','project_notes','optional_offer_text','final_professional_review']
    data={k:snapshot.get(k) for k in fields}
    data['installation_commissioning'] = snapshot.get('scope', {}).get('installation_commissioning')
    if 'commercial_terms' not in snapshot:
        data['commercial_terms'] = snapshot.get('terms')
    data['renderer_version']=plant_renderer_version()
    data['selection']=selection_fingerprint(snapshot['pe_vendor_document'])
    return hashlib.sha256(json.dumps(data,sort_keys=True,default=str).encode()).hexdigest()


def validate_selected(bundle):
    snapshot=bundle.get('snapshot',{});document=snapshot.get('pe_vendor_document',{})
    errors=list(cover_errors(snapshot).values())
    reviewed=copy.deepcopy(snapshot)
    reviewed.pop('plant_review',None)
    # Unselected legacy extraction is retained internally, and is not output by this renderer.
    reviewed['equipment']=[];reviewed['client_rows']=[]
    reviewed.setdefault('customer',{})['omit_site']=True
    if not reviewed.get('add_commercial_terms',True):reviewed['commercial_terms']=[];reviewed['terms']=[]
    if not reviewed.get('add_agreement_terms',True):reviewed['agreement_terms']=[]
    from services.validation import validate_quotation_for_generation
    errors.extend(validate_quotation_for_generation({**bundle,'snapshot':reviewed}))
    if not document.get('picked_blocks'):errors.append('Pick at least one technical block from the vendor quotation.')
    if document.get('reviewed_fingerprint')!=selection_fingerprint(document):errors.append('Confirm the selected content against the vendor source before final download.')
    return list(dict.fromkeys(errors))
