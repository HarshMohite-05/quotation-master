"""End-to-end API tests on an isolated temporary database and storage folder."""
import io

import pytest
from fastapi.testclient import TestClient

H = {"X-Requested-With": "nirmaan"}


@pytest.fixture()
def api(tmp_path, monkeypatch):
    import backend.app.bootstrap  # noqa: F401
    import database.connection as connection
    from storage.local import default_storage

    monkeypatch.setattr(connection, "DATABASE_URL", f"sqlite:///{tmp_path / 'api.db'}")
    monkeypatch.setattr(connection, "_engine", None)
    monkeypatch.setattr(default_storage, "root", tmp_path / "storage")
    monkeypatch.setenv("APP_SECRET_KEY", "test-secret")
    import backend.app.routers.vendor as vendor
    monkeypatch.setattr(vendor, "STAGING", tmp_path / "staging")
    from backend.app.main import app

    connection.init_schema()
    from database.repositories import users
    from services.authentication import hash_password

    users.create(employee_id="ADM1", email="admin@example.test", full_name="Admin", role="admin",
                 password_hash=hash_password("admin12345"))
    users.create(employee_id="EMP1", email="emp@example.test", full_name="Employee", role="employee",
                 password_hash=hash_password("employee123"))
    users.create(employee_id="EMP2", email="emp2@example.test", full_name="Other", role="employee",
                 password_hash=hash_password("employee123"))
    with TestClient(app) as client:
        yield client
    connection._engine = None


def login(client, identifier, password):
    r = client.post("/api/auth/login", json={"identifier": identifier, "password": password}, headers=H)
    assert r.status_code == 200, r.text
    return r.json()


def test_requires_sign_in_and_csrf_header(api):
    assert api.get("/api/auth/me").status_code == 401
    assert api.post("/api/auth/login", json={"identifier": "ADM1", "password": "admin12345"}).status_code == 403
    assert api.post("/api/auth/login", json={"identifier": "ADM1", "password": "wrong-pass1"}, headers=H).status_code == 401
    me = login(api, "ADM1", "admin12345")
    assert me["role"] == "admin" and "quotation.create" in me["permissions"]
    assert "password_hash" not in me
    assert api.get("/api/auth/me").json()["employee_id"] == "ADM1"
    # Mutations without the header are refused even with a valid session.
    assert api.post("/api/quotations", json={"quotation_format": "commercial", "city": "mumbai"}).status_code == 403
    api.post("/api/auth/logout", headers=H)
    assert api.get("/api/auth/me").status_code == 401


def test_password_change_ends_other_sessions(api):
    login(api, "EMP1", "employee123")
    stolen = dict(api.cookies)
    r = api.post("/api/auth/change-password", json={"current_password": "employee123", "new_password": "newpass456"}, headers=H)
    assert r.status_code == 200
    assert api.get("/api/auth/me").status_code == 200  # this browser was re-issued a session
    api.cookies.clear()
    for k, v in stolen.items():
        api.cookies.set(k, v)
    assert api.get("/api/auth/me").status_code == 401


def test_create_edit_revise_and_delete(api):
    login(api, "ADM1", "admin12345")
    customer = api.post("/api/customers", json={"company_name": "LJ Hospital", "contact_person": "Manish Shah", "address": "SG Highway, Ahmedabad"}, headers=H).json()
    created = api.post("/api/quotations", json={"quotation_format": "plant_equipment", "city": "mumbai"}, headers=H)
    assert created.status_code == 201, created.text
    qid = created.json()["id"]
    view = api.get(f"/api/quotations/{qid}").json()
    assert view["can_edit"] and view["revision"]["revision_number"] == 0

    snapshot = view["snapshot"]
    snapshot["quotation_number"] = "FORGED/1"  # server-owned; must be ignored
    snapshot["subject"] = "Quotation for MBBR STP (50 m³/day)"
    r = api.put(f"/api/quotations/{qid}/draft", json={
        "revision_id": view["revision"]["id"], "expected_version": view["quotation"]["version"],
        "snapshot": snapshot, "customer_id": customer["id"]}, headers=H)
    assert r.status_code == 200, r.text
    saved = r.json()
    assert saved["snapshot"]["quotation_number"] == view["quotation"]["quotation_number"]
    assert saved["snapshot"]["customer"]["company_name"] == "LJ Hospital"
    assert saved["quotation"]["customer_id"] == customer["id"]
    assert saved["snapshot"]["subject"] == "Quotation for MBBR STP (50 m³/day)"

    # A stale version is rejected instead of overwriting.
    stale = api.put(f"/api/quotations/{qid}/draft", json={
        "revision_id": view["revision"]["id"], "expected_version": view["quotation"]["version"], "snapshot": snapshot}, headers=H)
    assert stale.status_code == 409

    assert api.post(f"/api/quotations/{qid}/revisions", headers=H).status_code == 201
    assert len(api.get(f"/api/quotations/{qid}").json()["revisions"]) >= 2

    listing = api.get("/api/quotations", params={"search": "LJ"}).json()
    assert [row["id"] for row in listing] == [qid]
    summary = api.get("/api/quotations/summary").json()
    assert summary["total"] == 1

    version = api.get(f"/api/quotations/{qid}").json()["quotation"]["version"]
    assert api.delete(f"/api/quotations/{qid}", params={"expected_version": version}, headers=H).status_code == 200
    assert api.get(f"/api/quotations/{qid}").status_code == 404


def test_employees_only_see_their_own_quotations(api):
    login(api, "EMP1", "employee123")
    qid = api.post("/api/quotations", json={"quotation_format": "commercial", "city": "ahmedabad"}, headers=H).json()["id"]
    api.post("/api/auth/logout", headers=H)
    login(api, "EMP2", "employee123")
    assert api.get(f"/api/quotations/{qid}").status_code == 403
    assert api.get("/api/quotations").json() == []
    assert api.get("/api/employees").status_code == 403
    api.post("/api/auth/logout", headers=H)
    login(api, "ADM1", "admin12345")
    assert [row["id"] for row in api.get("/api/quotations").json()] == [qid]


def test_plant_vendor_upload_pick_blocks_and_download(api):
    from docx import Document

    login(api, "ADM1", "admin12345")
    doc = Document()
    doc.add_heading("Technical Details", level=1)
    doc.add_paragraph("The system is preferred for various reasons like:")
    doc.add_paragraph("Less area requirement.")
    doc.add_paragraph("No costly replacements")
    table = doc.add_table(rows=2, cols=3)
    for ci, text in enumerate(["No", "Equipment Specification", "Quantity"]):
        table.cell(0, ci).text = text
    for ci, text in enumerate(["1", "Feed pump\nMake: Kirloskar", "1W + 1S"]):
        table.cell(1, ci).text = text
    buf = io.BytesIO()
    doc.save(buf)

    up = api.post("/api/vendor-uploads", files={"file": ("vendor.docx", buf.getvalue(),
                  "application/vnd.openxmlformats-officedocument.wordprocessingml.document")}, headers=H)
    assert up.status_code == 201, up.text
    upload = up.json()
    assert upload["block_count"] >= 4
    created = api.post(f"/api/vendor-uploads/{upload['token']}/quotation", json={"city": "mumbai"}, headers=H)
    assert created.status_code == 201, created.text
    qid = created.json()["id"]
    # The staged upload is consumed.
    assert api.get(f"/api/vendor-uploads/{upload['token']}").status_code == 404

    view = api.get(f"/api/quotations/{qid}").json()
    blocks = [b["id"] for b in view["vendor"]["blocks"] if not b["locked"]]
    r = api.post(f"/api/quotations/{qid}/vendor/blocks", json={"action": "add", "block_ids": blocks}, headers=H)
    assert r.status_code == 200, r.text
    picked = r.json()["vendor"]["picked"]
    assert picked and r.json()["vendor"]["use_selected_blocks"]
    order = [b["id"] for b in picked][::-1]
    r = api.post(f"/api/quotations/{qid}/vendor/blocks", json={"action": "reorder", "block_ids": order}, headers=H)
    assert [b["id"] for b in r.json()["vendor"]["picked"]] == order

    # Plant cover defaults are present for API-created quotations.
    assert r.json()["snapshot"]["pe_greeting"] == "Dear Sir,"
    checks = api.get(f"/api/quotations/{qid}/checks").json()
    assert not checks["ready"]
    assert any("Confirm the selected content" in p for p in checks["problems"])
    r = api.post(f"/api/quotations/{qid}/vendor/blocks", json={"action": "confirm", "enabled": True}, headers=H)
    assert r.json()["vendor"]["confirmed"]
    assert not any("Confirm the selected content" in p for p in api.get(f"/api/quotations/{qid}/checks").json()["problems"])
    # Changing the selection voids the confirmation.
    r = api.post(f"/api/quotations/{qid}/vendor/blocks", json={"action": "remove", "block_ids": [order[0]]}, headers=H)
    assert not r.json()["vendor"]["confirmed"]

    # Another user cannot read this upload's pages or the quotation.
    api.post("/api/auth/logout", headers=H)
    login(api, "EMP2", "employee123")
    assert api.get(f"/api/quotations/{qid}/vendor/pages/1").status_code == 403


def test_meta_lists_offices_and_formats(api):
    login(api, "EMP1", "employee123")
    meta = api.get("/api/meta").json()
    assert {c["id"] for c in meta["cities"]} == {"mumbai", "ahmedabad"}
    assert {f["key"] for f in meta["formats"]} == {"plant_equipment", "miscellaneous", "commercial"}
