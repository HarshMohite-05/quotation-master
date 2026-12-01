"""Synthetic acceptance cases; never reads or writes production quotation data."""

import copy
from types import SimpleNamespace
import pytest
from extraction.field_mapper import map_raw_content_to_plant_equipment
from extraction.plant_records import normalize_notation
from services.plant_review import (
    initialize,
    sync,
    decide,
    pending,
    issues,
    resolve_issue,
)


@pytest.fixture
def source():
    return map_raw_content_to_plant_equipment(
        "synthetic.docx",
        "Sub: STP MBBR 130 m3/day\nTechnical Details\nEffluent treatment system proposed for sewage treatment.\nScope of Supply:\nPump ratings depend on site; additional cost under client scope.\nBattery limits 4-6ft radius of control panel.\nClient Scope:\nList of Exclusions\nCivil work excluded\nPrice:\nFreight: Extra As Actual\nTaxes: 18% Extra\nTerms and Conditions\nWarranty 12 months from dispatch.",
        [
            [
                ["", "", "", ""],
                ["", "Raw Sewage Water", "Treated Water", "Treated Water After UF"],
                ["TN", "90 to 10 ppm", "-----", "≤ 10 ppm"],
            ],
            [
                ["No", "Equipment Specification", "Quantity"],
                [
                    "2",
                    "Feed pump\nCI/CI, Non clog submersible; Make: Kirloskar,Flow-6.5m3/hr@10 mtr head",
                    "1W + 1S",
                ],
                ["4", "Control panel\nMS Power Coating 1.6mm housing & RR Cable", "1"],
                ["16", "Dosing System\n0-6 lph with 100 Ltr tank", "1 Lot"],
            ],
            [
                ["No", "Civil Work Description", "Quantity"],
                ["2", "Oil & Grease Trap", "2"],
            ],
            [["No", "System", "Price (INR)"], ["1", "STP", "14,35,000/-"]],
        ],
    )


def draft(source):
    return initialize(
        {
            k: copy.deepcopy(source[k])
            for k in ["technical", "equipment", "client_rows", "scope"]
        },
        source,
    )


def test_combined_equipment_multistage_and_skipped_serials(source):
    assert len(source["equipment"]) == 3
    assert [r["vendor_sr_no"] for r in source["equipment"]] == ["2", "4", "16"]
    pump = source["equipment"][0]
    assert pump["item_name"] == "Feed pump" and pump["quantity"] == "1W + 1S"
    assert pump["flow"] == "6.5m3/hr" and pump["head"] == "10 mtr head"
    assert source["technical"]["water_characteristics"][1] == [
        "TN",
        "90 to 10 ppm",
        "-----",
        "≤ 10 ppm",
    ]
    assert source["client_rows"][0]["quantity"] == "2"
    assert source["vendor_costs"][0]["tax_basis"] == "Unconfirmed"
    assert not source.get("pricing_items")
    assert "4-6ft" in source["scope"]["supplier_notes"]


def test_notation_preserves_models_numbers_and_relationships():
    assert (
        normalize_notation("Model X6m3; 6.5m3/hr @ 10 m head; 1W + 1S")
        == "Model X6m3; 6.5 m³/hr @ 10 m head; 1W + 1S"
    )
    assert normalize_notation("10 mm2 and 2 kg/cm2") == "10 mm² and 2 kg/cm²"


def test_language_acceptance_is_not_technical_approval(source):
    d = draft(source)
    uid = d["equipment"][0]["uid"]
    path = f"equipment.{uid}.description"
    original = d["plant_review"]["records"][path]["vendor_original"]
    decide(d, path, "Accept language correction", 7, revision=1)
    rec = d["plant_review"]["records"][path]
    assert rec["status"] == "Language corrected" and rec["approved_by"] is None
    assert rec["vendor_original"] == original
    assert any(path in error for error in pending(d))
    decide(d, path, "Approve final value", 7, revision=1)
    assert rec["status"] == "Approved"


def test_quantity_override_requires_reason_and_audit(source):
    d = draft(source)
    path = f"client_rows.{d['client_rows'][0]['uid']}.quantity"
    with pytest.raises(ValueError):
        decide(d, path, "Approve final value", 7, final="1")
    decide(
        d,
        path,
        "Approve final value",
        7,
        "Client confirmed one trap",
        final="1",
        revision=3,
    )
    rec = d["plant_review"]["records"][path]
    assert rec["vendor_original"] == "2" and rec["final_value"] == "1"
    assert rec["origin"] == "User override"
    assert rec["history"][-1]["user"] == 7 and rec["history"][-1]["revision"] == 3


def test_issues_require_decision_and_invalidate_when_related_values_change(source):
    d = draft(source)
    ids = {i["id"] for i in issues(d)}
    assert {
        "tn-range",
        "uf-stage",
        "plant-type",
        "supplier-limits",
        "vendor-commercial",
        "vendor-agreement",
    } <= ids
    resolve_issue(
        d, "uf-stage", 7, "UF remains a separate stage; include source qualification"
    )
    assert not any(error.startswith("Decide whether UF") for error in pending(d))
    grid = d["technical"]["water_grid"]
    grid["rows"][0]["cells"][grid["columns"][3]["uid"]] = "≤ 20 ppm"
    assert any(error.startswith("Decide whether UF") for error in pending(d))


def test_reorder_stable_identity_and_omission_decision(source):
    d = draft(source)
    original = copy.deepcopy(d["plant_review"]["original_extraction"])
    uid = d["equipment"][0]["uid"]
    path = f"equipment.{uid}.quantity"
    decide(d, path, "Approve final value", 7)
    d["equipment"].reverse()
    sync(d, 7, 2)
    assert d["plant_review"]["records"][path]["status"] == "Approved"
    d["equipment"] = [r for r in d["equipment"] if r["uid"] != uid]
    sync(d, 7, 3)
    assert d["plant_review"]["records"][path]["status"] == "Review required"
    with pytest.raises(ValueError):
        decide(d, path, "Exclude", 7)
    for p in list(d["plant_review"]["records"]):
        if p.startswith(f"equipment.{uid}."):
            decide(d, p, "Exclude", 7, "Removed by client instruction", revision=3)
    assert d["plant_review"]["original_extraction"] == original
    assert not any(f"equipment.{uid}" in error for error in pending(d))


def test_approved_value_edited_again_requires_new_approval(source):
    d = draft(source)
    path = "technical.capacity"
    decide(d, path, "Approve final value", 7)
    d["technical"]["capacity"] = "140 m3/day"
    sync(d, 8, 4)
    rec = d["plant_review"]["records"][path]
    assert rec["approved_by"] is None and rec["status"] == "User modified"
    assert any(i["id"] == "capacity-sizing" for i in issues(d))


def test_warranty_and_optional_offer_are_project_specific(source):
    d = draft(source)
    d["terms"] = [
        {
            "uid": "w1",
            "title": "Standard Warranty",
            "text": "12 months from installation",
        }
    ]
    d["agreement_terms"] = [
        {
            "uid": "w2",
            "title": "Warranty of Equipment",
            "text": "12 months from commissioning or dispatch, whichever earlier",
        }
    ]
    d["optional_offer_text"] = (
        "Additional 2 years warranty ₹1,08,000 with continuous operation and Nirmaan O&M"
    )
    assert {"warranty-consistency", "optional-warranty"} <= {i["id"] for i in issues(d)}


def test_stable_water_rows_and_columns_survive_changes(source):
    from services.plant_review import water_matrix

    d = draft(source)
    grid = d["technical"]["water_grid"]
    row = grid["rows"][0]
    column = grid["columns"][1]
    path = f"technical.water_grid.rows.{row['uid']}.cells.{column['uid']}"
    decide(
        d,
        path,
        "Approve final value",
        7,
        "Vendor confirmed corrected TN range",
        final="90 to 100 ppm",
    )
    grid["columns"][1], grid["columns"][2] = grid["columns"][2], grid["columns"][1]
    sync(d, 7, 2)
    assert d["plant_review"]["records"][path]["status"] == "Approved"
    assert water_matrix(d["technical"])[1][2] == "90 to 100 ppm"
    assert source["technical"]["water_characteristics"][1][1] == "90 to 10 ppm"


def test_transportation_override_preserves_extra_as_actual(source):
    d = draft(source)
    d["terms"] = [
        {"uid": "freight", "title": "Transportation", "text": "Extra as actual"}
    ]
    sync(d, 7, 1)
    path = "terms.freight.text"
    # Explicitly bind synthetic vendor clause as in extraction snapshot creation.
    d["plant_review"]["records"][path]["vendor_original"] = "Extra as actual"
    decide(
        d,
        path,
        "Approve final value",
        7,
        "Nirmaan has approved freight inclusion",
        final="Included in quoted price",
        revision=2,
    )
    rec = d["plant_review"]["records"][path]
    assert (
        rec["vendor_original"] == "Extra as actual"
        and rec["final_value"] == "Included in quoted price"
    )
    assert rec["approved_by"] == 7 and rec["reason"]


def test_source_file_retained_unchanged_with_docx_locators(tmp_path, monkeypatch):
    import io
    from docx import Document
    from extraction.pipeline import run_extraction_pipeline

    doc = Document()
    doc.add_paragraph("Scope of Supply:")
    doc.add_paragraph("Battery limit 4-6ft of control panel.")
    doc.add_paragraph("Client Scope:")
    t = doc.add_table(rows=2, cols=3)
    for c, v in zip(t.rows[0].cells, ["No", "Equipment Specification", "Quantity"]):
        c.text = v
    for c, v in zip(
        t.rows[1].cells, ["2", "Feed pump\n6.5m3/hr@10 mtr head", "1W + 1S"]
    ):
        c.text = v
    b = io.BytesIO()
    doc.save(b)
    original = b.getvalue()
    path = tmp_path / "original.docx"

    def store(name, data):
        path.write_bytes(data)
        return str(path)

    monkeypatch.setattr("extraction.pipeline.save_vendor_file", store)
    res = run_extraction_pipeline("synthetic.docx", original)
    assert res["success"] and path.read_bytes() == original
    trace = res["extracted_data"]["source_locations"]["scope.supplier_notes"]
    assert trace["page_number"] is None and trace["paragraph_numbers"] == [2]
    equipment = res["extracted_data"]["equipment"][0]
    assert (
        equipment["source_reference"]["table_number"] == 1
        and equipment["source_reference"]["row_number"] == 2
    )


def test_ai_failures_and_malformed_results_leave_manual_draft(monkeypatch, source):
    from ai.plant_review import analyze_plant_quotation

    calls = []

    class Fake:
        is_available = True

        def chat_completion(self, *args, **kwargs):
            calls.append(1)
            return True, '{"score":8,"critical_warnings":42}', None

    monkeypatch.setattr("ai.plant_review.default_ai_client", Fake())
    d = draft(source)
    before = copy.deepcopy(d)
    result = analyze_plant_quotation({"snapshot": d})
    assert not result["success"] and len(calls) == 2 and d == before

    class Auth:
        is_available = True

        def chat_completion(self, *args, **kwargs):
            calls.append(1)
            return False, "AI authentication failed.", "invalid_api_key"

    calls.clear()
    monkeypatch.setattr("ai.plant_review.default_ai_client", Auth())
    result = analyze_plant_quotation({"snapshot": d})
    assert not result["success"] and len(calls) == 1 and d == before


def test_renderer_excludes_internal_cost_and_uses_reference_structure(source):
    from documents.plant_equipment import render
    from services.calculations import calculate_quotation_totals

    d = draft(source)
    prices = [
        {
            "quantity": "1",
            "rate": "1593000",
            "item_name": "Synthetic STP",
            "description": "130 KLD",
        }
    ]
    context = SimpleNamespace(
        template_path=None,
        plant_data=d,
        technical=d["technical"],
        scope=d["scope"],
        equipment=d["equipment"],
        quotation_number="NWTS/26_27/999",
        quotation_date="08/10/2026",
        customer={"company_name": "Synthetic Customer", "omit_site": True},
        subject="MBBR STP",
        introduction="Synthetic introduction",
        plant_image=None,
        custom_sections=[],
        pricing_items=prices,
        financials=calculate_quotation_totals(prices),
        commercial_terms=[{"title": "Taxes", "text": "GST extra"}],
        agreement_terms=[],
        company_name="Nirmaan",
        seal_path=None,
        signatory={},
        office_email="",
    )
    d["internal_costing"] = {
        "vendor_cost": "1435000",
        "margin": "158000",
        "vendor_costs": source["vendor_costs"],
    }
    doc = render(context)
    text = (
        "\n".join(p.text for p in doc.paragraphs)
        + "\n"
        + "\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
    )
    assert "1435000" not in text and "14,35,000" not in text and "158000" not in text
    assert (
        text.index("Design Description")
        < text.index("Technical Information")
        < text.index("Scope of Supply")
        < text.index("Price Schedule")
    )
    equipment_table = next(
        t
        for t in doc.tables
        if "Equipment Technical Specifications" in t.cell(0, 1).text
    )
    assert len(equipment_table.columns) == 3
    assert equipment_table.cell(1, 1).paragraphs[0].runs[0].bold is False
    assert equipment_table.rows[0]._tr.xpath("./w:trPr/w:tblHeader")
    assert equipment_table.rows[1]._tr.xpath("./w:trPr/w:cantSplit")
    from docx.oxml.ns import qn
    assert equipment_table.cell(0, 0)._tc.xpath("./w:tcPr/w:shd")[0].get(qn("w:fill")) == "D9D9D9"
    height = equipment_table.rows[1]._tr.xpath("./w:trPr/w:trHeight")[0]
    assert height.get(qn("w:val")) == "437"
    assert height.get(qn("w:hRule")) == "atLeast"
    heading = next(p for p in doc.paragraphs if p.text == "Scope of Supply").runs[0]
    assert heading.font.size.pt == 16 and heading.bold and heading.underline
    assert len(doc.element.xpath('.//w:pPr/w:pageBreakBefore')) == 3
    assert doc.core_properties.identifier == "nirmaan-plant-reference-173-v2"


from tests.test_revisions import setup_db as setup_db


def test_service_blocks_pending_export_and_keeps_approved_costs_private(
    setup_db, source, tmp_path, monkeypatch
):
    from storage.local import default_storage
    from documents.docx_export import export_quotation_docx
    from docx import Document
    import io

    monkeypatch.setattr(default_storage, "root", tmp_path / "storage")
    sq, actor = setup_db
    d = draft(source)
    d.update(
        customer={"company_name": "Synthetic Customer", "omit_site": True},
        signatory={"name": "Synthetic Signatory"},
        terms=[{"uid": "tax", "title": "Taxes", "text": "18% GST extra"}],
        pricing_items=[
            {
                "uid": "price",
                "item_type": "pricing",
                "item_name": "Synthetic STP",
                "quantity": "1",
                "rate": "1593000",
                "tax_percent": "0",
            }
        ],
        internal_costing={"vendor_cost": "1435000", "tax_basis": "Exclusive"},
    )
    q, r = sq.create_new_quotation(
        actor, quotation_format="plant_equipment", city="mumbai", initial_snapshot=d
    )
    with pytest.raises(ValueError, match="Final export blocked"):
        export_quotation_docx(actor, q.id)
    saved = sq.get_quotation_bundle(q.id, actor=actor)["snapshot"]
    sync(saved, actor.id, 1)
    for path in list(saved["plant_review"]["records"]):
        decide(
            saved,
            path,
            "Approve final value",
            actor.id,
            "Synthetic test approval",
            revision=1,
        )
    for issue in issues(saved):
        resolve_issue(
            saved,
            issue["id"],
            actor.id,
            "Synthetic decision: retain all vendor facts and separate UF stage.",
            revision=1,
        )
    assert not pending(saved)
    assert sq.save_quotation_draft(
        actor,
        q.id,
        r.id,
        snapshot_data=saved,
        items=saved["equipment"] + saved["pricing_items"],
        expected_version=q.version,
    )
    result = export_quotation_docx(actor, q.id)
    doc = Document(io.BytesIO(result["bytes"]))
    visible = (
        "\n".join(p.text for p in doc.paragraphs)
        + "\n"
        + "\n".join(c.text for t in doc.tables for row in t.rows for c in row.cells)
    )
    assert "14,35,000" not in visible and "1435000" not in visible
    assert doc.core_properties.identifier == "nirmaan-plant-reference-173-v2"
