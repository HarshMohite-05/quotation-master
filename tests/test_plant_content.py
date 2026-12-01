import copy
from types import SimpleNamespace
import pytest
from services.plant_content import repair_candidates, repair_vendor_terms, final_content_errors, customer_label
from services.plant_review import initialize, sync, pending
from quotation_formats.plant_equipment import PlantEquipmentFormat
from services.text_formatting import format_engineering_units
from tests.test_revisions import setup_db


def contaminated():
    return initialize({
        "agreement_terms": [
            {"uid": "v1", "title": "Vendor agreement — review", "text": "For Aquawholly Water Solution"},
            {"uid": "c1", "id": "custom_1", "title": "Project custom clause", "text": "Keep exactly.", "selected": True},
            {"uid": "n1", "id": "commissioning", "title": "Commissioning", "text": "User-edited Nirmaan commissioning.", "selected": True},
        ],
        "terms": [{"uid": "v2", "title": "Vendor condition — review", "text": "Freight extra"}],
    }, {"vendor_agreement": [{"text": "For Aquawholly Water Solution"}]})


def test_targeted_repair_preserves_custom_and_originals():
    original = contaminated()
    frozen = copy.deepcopy(original)
    repaired = repair_vendor_terms(original, 7, "Reviewed source separation")
    assert original == frozen
    assert not repair_candidates(repaired)
    clauses = {row['id']: row for row in repaired['agreement_terms']}
    assert len(clauses) == 11
    assert clauses['custom_1']['text'] == 'Keep exactly.'
    assert clauses['commissioning']['text'] == 'User-edited Nirmaan commissioning.'
    assert repaired['vendor_reference']['agreement'][0]['text'] == 'For Aquawholly Water Solution'
    assert repaired['plant_review']['original_extraction'] == frozen['plant_review']['original_extraction']
    sync(repaired)
    assert repaired['plant_review']['records']['agreement_terms.v1.text']['status'] == 'Excluded by user'
    assert repair_vendor_terms(repaired, 7, 'Repeat') == repaired


def test_repair_preserves_edits_to_known_imported_rows_as_unselected_custom():
    original = contaminated()
    original['plant_review']['records']['agreement_terms.v1.text']['vendor_original'] = 'Vendor original'
    original['agreement_terms'][0]['text'] = 'User edited text that needs a customer heading.'
    repaired = repair_vendor_terms(original, 7, 'Review edited clause')
    custom = next(row for row in repaired['agreement_terms'] if row['text'] == original['agreement_terms'][0]['text'])
    assert custom['selected'] is False
    assert custom['title'] == 'Custom clause'


def test_new_defaults_are_nirmaan_and_transport_requires_choice():
    snapshot = PlantEquipmentFormat.default_snapshot()
    assert len(snapshot['agreement_terms']) == 10
    assert not repair_candidates(snapshot)
    transport = next(t for t in snapshot['terms'] if t['id'] == 'transportation')
    assert transport['text'] == ''
    assert transport['options'] == ['Included in quoted price', 'Extra as Actual']
    initialize(snapshot, {'vendor_agreement': [{'text': 'Vendor condition'}]})
    assert all(r['vendor_original'] is None for p, r in snapshot['plant_review']['records'].items() if p.startswith('agreement_terms.'))


def test_final_validation_site_pricing_and_alternatives():
    snapshot = {'customer': {}, 'pricing_items': [{'item_name': 'Industrial Water Treatment Solution'}],
                'terms': [{'title': 'Transportation', 'text': 'Included in quoted price / Extra as Actual'}]}
    errors = final_content_errors(snapshot)
    assert any('Site' in error or 'site' in error for error in errors)
    assert any('description' in error for error in errors)
    assert any('alternatives' in error for error in errors)
    snapshot.update(customer={'omit_site': True}, pricing_items=[{'item_name': 'Project pump supply'}], terms=[{'title': 'Transportation', 'text': 'Included in quoted price'}])
    assert not final_content_errors(snapshot)


def test_section_omissions_require_reason():
    snapshot = {'customer': {'omit_site': True}, 'section_selection': {'water': {'included': False, 'reason': ''}}}
    assert any('exclusion' in error for error in final_content_errors(snapshot))
    snapshot['section_selection']['water']['reason'] = 'Separate water report supplied and reviewed.'
    assert not final_content_errors(snapshot)


def test_units_preserve_identifiers_and_quantities():
    assert format_engineering_units('130 m^3/day; 6.5m3/hr; m2; mm2; kg/cm2; Model X6m3; 1W + 1S') == '130 m³/day; 6.5m³/hr; m²; mm²; kg/cm²; Model X6m3; 1W + 1S'
    assert customer_label('Raw Sewage Water\n(At inlet of AWS - MBBR system)') == 'Raw Sewage Water — Inlet'
    assert customer_label('Treated Water After UF (AWS)') == 'Treated Water After UF'
    assert customer_label('Make: AWS-123') == 'Make: AWS-123'


def test_repair_saves_new_revision_without_touching_history(setup_db):
    sq, actor = setup_db
    old = contaminated()
    q, rev = sq.create_new_quotation(actor, quotation_format='plant_equipment', city='mumbai', initial_snapshot=old)
    bundle = sq.get_quotation_bundle(q.id, actor=actor)
    repaired = repair_vendor_terms(bundle['snapshot'], actor.id, 'Reviewed repair')
    assert sq.save_quotation_draft(actor, q.id, rev.id, snapshot_data=repaired, items=[], expected_version=q.version)
    assert sq.get_quotation_bundle(q.id, rev.revision_number, actor=actor)['snapshot']['agreement_terms'][0]['title'] == 'Vendor agreement — review'
    latest = sq.get_quotation_bundle(q.id, actor=actor)
    assert latest['revision'].revision_number == rev.revision_number + 1
    assert not repair_candidates(latest['snapshot'])
    assert latest['snapshot']['content_repairs'][0]['user'] == actor.id


def test_language_proposals_preserve_ambiguous_technical_values():
    from extraction.plant_records import normalize_notation
    assert normalize_notation('Lightening protection; Schneider equipments; Pabbles, Gravels & Send Media') == 'Lightning protection; Schneider equipment; Pebbles, gravel and sand media'
    assert normalize_notation('MS Power Coating; TN 90 to 10 ppm; 1W + 1S') == 'MS Power Coating; TN 90 to 10 ppm; 1W + 1S'


def test_zero_pricing_stays_pending_even_when_review_records_approved():
    from services.plant_review import decide
    snapshot = initialize({'customer': {'omit_site': True}, 'subject': 'Project STP',
                          'technical': {'capacity': '130 KLD'}, 'pricing_items': [{'uid': 'p', 'item_name': 'Project STP', 'quantity': '1', 'rate': '0'}]})
    for path in list(snapshot['plant_review']['records']):
        decide(snapshot, path, 'Approve final value', 1, 'Synthetic confirmation')
    assert any('positive numeric' in error for error in pending(snapshot))


def test_legacy_plant_zero_rate_is_blocked_without_review_metadata():
    from services.validation import validate_quotation_for_generation
    errors = validate_quotation_for_generation({
        "quotation": SimpleNamespace(quotation_number="QA/999", city="mumbai", quotation_format="plant_equipment"),
        "revision": SimpleNamespace(total_amount="100"),
        "snapshot": {"customer": {"company_name": "Synthetic", "omit_site": True}, "subject": "Project STP", "add_commercial_terms": False},
        "items": [{"item_type": "pricing", "quantity": "1", "rate": "0"}],
    })
    assert any("Rate must be greater than zero" in error for error in errors)
