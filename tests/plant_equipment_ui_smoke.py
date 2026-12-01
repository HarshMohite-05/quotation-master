import os, sys, tempfile
from pathlib import Path

project = Path(__file__).resolve().parents[1]
root = Path(tempfile.mkdtemp(prefix="plant-ui-"))
os.chdir(root)
sys.path.insert(0, str(project))
os.environ["DATABASE_URL"] = "sqlite:///" + str(root / "test.sqlite")
os.environ["STORAGE_ROOT"] = str(root / "storage")
from database.connection import init_schema

init_schema()
from database.repositories import users
from services.authentication import hash_password
from services.quotations import create_new_quotation, get_quotation_bundle
from services.plant_review import initialize
from streamlit.testing.v1 import AppTest

uid = users.create(
    employee_id="TEST",
    email="test@example.test",
    full_name="Test",
    role="admin",
    password_hash=hash_password("test-password"),
)
actor = users.get_by_id(uid)
snapshot = initialize(
    {
        "subject": "Synthetic STP",
        "customer": {"company_name": "Synthetic Customer"},
        "technical": {"capacity": "130 m3/day"},
        "equipment": [
            {
                "uid": "pump-a",
                "item_type": "equipment",
                "item_name": "Feed pump",
                "description": "6.5 m3/hr @ 10 m head",
                "quantity": "1W + 1S",
                "unit": "",
            },
            {
                "uid": "pump-b",
                "item_type": "equipment",
                "item_name": "Permeate pump",
                "description": "6.5 m3/hr @ 25 m head",
                "quantity": "1",
                "unit": "",
            },
        ],
        "pricing_items": [
            {
                "uid": "price-a",
                "item_type": "pricing",
                "item_name": "Synthetic STP",
                "rate": "1593000",
                "quantity": "1",
                "tax_percent": "18",
            }
        ],
        "terms": [{"uid": "t1", "title": "Freight", "text": "Extra as actual"}],
        "plant_image": None,
    }
)
q, rev = create_new_quotation(
    actor, quotation_format="plant_equipment", city="mumbai", initial_snapshot=snapshot
)
a = AppTest.from_file(str(project / "app.py"), default_timeout=60)
a.session_state["user_id"] = uid
a.session_state["page"] = "quotation_editor"
a.session_state["edit_quotation_id"] = q.id
a.session_state["pe_auto_preview"] = False
a.run()
assert not a.exception, a.exception
assert not any("No authorized signatory registered" in message.value for message in a.info)
assert any(element.proto.label == "📥 Download Draft DOCX" for element in a.get("download_button"))
print("Editor rendered", len(a.button), "buttons")
a.text_input(key="pe_cost_vendor_cost").set_value("1435000")
a.selectbox(key="pe_cost_tax").set_value("Exclusive")
a.selectbox(key="pe_cost_basis").set_value("Markup on cost").run()
a.text_input(key="pe_cost_percent").set_value("10").run()
a.button(key="pe_cost_apply").click().run()
assert not a.exception, a.exception
assert a.text_input(key="pe_pi_price-a_rate").value == "1578500.00"

a.text_input(key="pe_equipment_pump-a_item_name").set_value("Edited feed pump")
a.button(key="pe_down_pump-a").click().run()
assert not a.exception, a.exception
assert a.text_input(key="pe_equipment_pump-a_item_name").value == "Edited feed pump"
next(b for b in a.button if b.label == "💾 Save Quotation Draft").click().run()
assert not a.exception, a.exception
b = get_quotation_bundle(q.id, actor=actor)
assert [r["uid"] for r in b["snapshot"]["equipment"]] == ["pump-b", "pump-a"]
assert b["snapshot"]["equipment"][1]["item_name"] == "Edited feed pump"
assert b["snapshot"]["terms"][0]["text"] == "Extra as actual"
next(b for b in a.button if b.label == "👁️ View Preview & Export").click().run()
assert not a.exception, a.exception
assert a.button(key="pe_preview_edit").disabled is False
assert a.button(key="pe_preview_docx").disabled is True
assert a.button(key="pe_preview_pdf").disabled is True
assert any(element.proto.label == "Download Draft DOCX" for element in a.get("download_button"))
print(
    "PASS: editing/reorder/save/reopen, source terms retained, incomplete draft preview, Edit Draft and export blocking"
)

from services.quotations import create_new_revision

old = get_quotation_bundle(q.id, actor=actor)["snapshot"]
_, newrev = create_new_revision(actor, q.id)
new = get_quotation_bundle(q.id, actor=actor)["snapshot"]
assert [r["uid"] for r in new["equipment"]] == [r["uid"] for r in old["equipment"]]
assert (
    new["plant_review"]["original_extraction"]
    == old["plant_review"]["original_extraction"]
)
print("PASS: new revision preserves stable equipment IDs and original extraction")

# Opening another quotation resets its draft and pricing widget state.
second = initialize({
    "subject": "Second Plant", "customer": {"company_name": "Second Customer"},
    "pricing_items": [
        {"uid": "second-a", "item_type": "pricing", "item_name": "Line A", "rate": "100", "quantity": 1},
        {"uid": "second-b", "item_type": "pricing", "item_name": "Line B", "rate": "200", "quantity": 1},
    ],
    "terms": [{"uid": "preset-term", "title": "Freight", "text": "Included", "options": ["Included", "Extra"]}],
})
q2, _ = create_new_quotation(actor, quotation_format="plant_equipment", city="mumbai", initial_snapshot=second)
a.session_state["edit_quotation_id"] = q2.id
a.session_state["page"] = "quotation_editor"
a.session_state["edit_revision_number"] = None
a.run()
assert not a.exception, a.exception
assert a.text_input(key="pe_pi_second-a_rate").value == "100"
import hashlib, json
assert a.session_state["pe_preview_cache"]["fingerprint"] == hashlib.sha256(
    json.dumps(a.session_state["pe_draft"], sort_keys=True, default=str).encode()
).hexdigest()
a.checkbox(key="pe_auto_preview").uncheck().run()
# Deleting A must retain B's amount, including unsaved edits.
a.text_input(key="pe_pi_second-b_rate").set_value("250.75")
a.button(key="pe_pi_second-a_del").click().run()
assert not a.exception, a.exception
assert a.text_input(key="pe_pi_second-b_rate").value == "250.75"
a.selectbox(key="pe_ct_pre_preset-term").set_value("Extra").run()
assert not a.exception, a.exception
assert a.text_area(key="pe_ct_txt_preset-term").value == "Extra"
a.text_area(key="pe_ct_txt_preset-term").set_value("Extra at actual cost").run()
assert a.session_state["pe_draft"]["terms"][0]["text"] == "Extra at actual cost"
# Accepted language suggestions must update the scope widget on the next rerun.
a.session_state["pe_ai_supply_result"] = {"success": True, "original": "", "suggested": "Supply of reviewed equipment."}
a.run()
a.button(key="pe_ai_supply_accept").click().run()
assert not a.exception, a.exception
assert a.text_area(key="pe_scope_supply").value == "Supply of reviewed equipment."
print("PASS: quotation isolation, stable pricing after deletion, preset application, custom text and AI acceptance")

a.text_input(key="pe_pi_second-b_qty").set_value("2")
a.text_input(key="pe_pi_second-b_discount").set_value("10").run()
assert a.session_state["pe_draft"]["pricing_items"][0]["quantity"] == "2"
assert a.session_state["pe_draft"]["pricing_items"][0]["amount"] == "451.35"
print("PASS: quantities and discounts preserved and calculated without silently forcing quantity one")

from unittest.mock import patch
with patch("ui.editors.plant_equipment._live_plant_pdf_preview", return_value=(None, [])) as renderer:
    a.button(key="pe_refresh_live_prev").click().run()
    assert not a.exception, a.exception
    assert renderer.call_count == 1
    a.text_input(key="pe_pi_second-b_rate").set_value("260").run()
    assert not a.exception, a.exception
    assert renderer.call_count == 1
    assert any("draft has changed" in message.value for message in a.info)
print("PASS: preview rendering is explicit and cached; editing marks it stale without another PDF conversion")
with patch("ui.editors.plant_equipment._live_plant_pdf_preview", return_value=(None, [])) as renderer:
    a.checkbox(key="pe_auto_preview").check().run()
    assert not a.exception, a.exception
    assert renderer.call_count == 1
    a.text_input(key="pe_pi_second-b_rate").set_value("270").run()
    assert not a.exception, a.exception
    assert renderer.call_count == 2
    a.run()
    assert renderer.call_count == 2
    a.checkbox(key="pe_auto_preview").uncheck().run()
print("PASS: automatic preview follows edits and reuses unchanged renders")


# Repair uses an isolated draft and leaves the saved source revision intact.
from tests.test_plant_content import contaminated
q3, r3 = create_new_quotation(actor, quotation_format="plant_equipment", city="mumbai", initial_snapshot=contaminated())
a.session_state["edit_quotation_id"] = q3.id
a.session_state["page"] = "quotation_editor"
a.session_state["edit_revision_number"] = None
a.run()
assert not a.exception, a.exception
assert not a.button(key="pe_repair_apply").disabled
a.button(key="pe_repair_apply").click().run()
assert not a.exception, a.exception
from services.plant_content import repair_candidates
assert not repair_candidates(a.session_state["pe_draft"])
assert repair_candidates(get_quotation_bundle(q3.id, actor=actor)["snapshot"])
next(b for b in a.button if b.label == "💾 Save Quotation Draft").click().run()
assert not a.exception, a.exception
assert not repair_candidates(get_quotation_bundle(q3.id, actor=actor)["snapshot"])
assert repair_candidates(get_quotation_bundle(q3.id, r3.revision_number, actor=actor)["snapshot"])
print("PASS: repair is reviewable before save; saved repair preserves the original revision")

from PIL import Image
image_path = root / "uploaded.png"
Image.new("RGB", (600, 300), "blue").save(image_path)
a.run()
a.session_state["pe_draft"]["plant_image"] = {"id": "uploaded_custom", "path": str(image_path), "name": "uploaded.png", "origin": "User-entered"}
a.radio(key="pe_add_image_radio").set_value("Yes").run()
assert not a.exception, a.exception
next(b for b in a.button if b.label == "💾 Save Quotation Draft").click().run()
saved = get_quotation_bundle(q3.id, actor=actor)["snapshot"]
assert saved["add_image"] is True and saved["plant_image"]["path"] == str(image_path)
reopened = AppTest.from_file(str(project / "app.py"), default_timeout=60)
reopened.session_state["user_id"] = uid
reopened.session_state["page"] = "quotation_editor"
reopened.session_state["edit_quotation_id"] = q3.id
reopened.run()
assert not reopened.exception, reopened.exception
assert reopened.radio(key="pe_add_image_radio").value == "Yes"
assert reopened.session_state["pe_draft"]["plant_image"]["path"] == str(image_path)
reopened.button(key="pe_image_remove").click().run()
assert not reopened.exception, reopened.exception
assert reopened.radio(key="pe_add_image_radio").value == "No"
assert reopened.session_state["pe_draft"]["plant_image"] is None
print("PASS: opening image selection survives save/reopen and removal resets Add Image to No")

# Page navigation does not render again; shortening a draft resets invalid pages.
page_image = image_path.read_bytes()
with patch("ui.editors.plant_equipment._live_plant_pdf_preview", return_value=(b"preview-pdf", [page_image, page_image])) as renderer:
    reopened.checkbox(key="pe_auto_preview").check().run()
    reopened.button(key="pe_refresh_live_prev").click().run()
    assert not reopened.exception, reopened.exception
    calls = renderer.call_count
    reopened.selectbox(key="pe_preview_page").set_value(2).run()
    assert not reopened.exception, reopened.exception
    assert renderer.call_count == calls
    assert reopened.selectbox(key="pe_preview_page").value == 2
    renderer.return_value = (b"preview-pdf", [page_image])
    reopened.text_input(key="pe_manual_subject_input").set_value("Updated preview plant").run()
    assert not reopened.exception, reopened.exception
    assert reopened.selectbox(key="pe_preview_page").value == 1
print("PASS: live preview page navigation uses cache and resets after page count shrinks")
