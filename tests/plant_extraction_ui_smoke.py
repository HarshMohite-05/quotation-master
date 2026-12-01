import os, sys, tempfile, copy
from pathlib import Path

p = Path(__file__).resolve().parents[1]
root = Path(tempfile.mkdtemp(prefix="plant-extraction-ui-"))
os.chdir(root)
sys.path.insert(0, str(p))
os.environ["DATABASE_URL"] = "sqlite:///" + str(root / "test.sqlite")
os.environ["STORAGE_ROOT"] = str(root / "storage")
from database.connection import init_schema

init_schema()
from database.repositories import users
from services.authentication import hash_password
from streamlit.testing.v1 import AppTest
from tests.test_plant_review import source
from services.quotations import get_quotation_bundle
from services.plant_review import pending

uid = users.create(
    employee_id="TEST",
    email="test@example.test",
    full_name="Test",
    role="admin",
    password_hash=hash_password("test-password"),
)
actor = users.get_by_id(uid)
d = source.__wrapped__()
original = copy.deepcopy(d)
a = AppTest.from_file(str(p / "app.py"), default_timeout=60)
a.session_state["user_id"] = uid
a.session_state["page"] = "extraction_review"
a.session_state["new_q_format"] = "plant_equipment"
a.session_state["new_q_city"] = "mumbai"
a.session_state["extraction_result"] = {
    "success": True,
    "extracted_data": d,
    "extraction_method": "direct_docx",
    "stored_path": "",
    "source_text": d["source_text"],
}
a.run()
assert not a.exception, a.exception
a.text_input(key="rev_c_name").set_value("Entered Customer")
next(b for b in a.button if b.label == "Continue to Draft & Review").click().run()
assert not a.exception, a.exception
qid = a.session_state["edit_quotation_id"]
snap = get_quotation_bundle(qid, actor=actor)["snapshot"]
assert snap["plant_review"]["original_extraction"] == original
assert (
    snap["plant_review"]["records"]["customer.company_name"]["vendor_original"] is None
)
assert snap["client_rows"][0]["quantity"] == "2"
assert snap["technical"]["water_grid"]
assert not any(
    r["final_value"] is None
    for path, r in snap["plant_review"]["records"].items()
    if "water_grid" in path
)
print(
    "PASS: extraction review preserves immutable source, entered customer origin, source quantity and stable water grid"
)
assert len(snap['agreement_terms']) == 10
assert not any('Vendor agreement' in row.get('title', '') for row in snap['agreement_terms'])
assert snap['vendor_reference']['agreement'] == original.get('vendor_agreement', [])
assert snap['vendor_reference']['commercial'] == original.get('vendor_commercial', [])
assert snap['plant_review']['original_extraction'] == original
print('PASS: vendor conditions remain internal; customer agreement uses ten Nirmaan clauses')
